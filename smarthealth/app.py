"""Racine de composition (composition root) du monolithe modulaire SmartHealth.

C'est le SEUL endroit qui connaît les implémentations concrètes : il branche adaptateurs et ports.
Chaque module (consultations, cqrs, iot, ai) n'expose qu'une façade ; les dépendances vont
toujours vers le domaine (inversion de dépendance).
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from .ai.agent import PreDiagnosisAgent
from .ai.mcp import McpClient, McpServer
from .ai.rag import RagPipeline
from .consultations.adapters.inbound import authorize, build_router, principal_from
from .consultations.adapters.outbound import RecordingNotifier, SqliteConsultationRepository, SystemClock
from .consultations.application.service import ConsultationService
from .cqrs.read_model import HistoryReadModel
from .iot.ingestion import IngestionService, Reading
from .records import PatientRecordStore
from .shared.events import Event, InMemoryEventBus
from .shared.observability import METRICS, SPAN_EXPORTER, get_logger
from .shared.security import AUDIT, FieldCipher, Principal, issue_token

log = get_logger("smarthealth")


class ReadingIn(BaseModel):
    device_id: str
    patient_id: str
    metric: str
    value: float


class AskIn(BaseModel):
    patient_id: str
    question: str


class Container:
    def __init__(self, repo=None, clock=None, notifier=None) -> None:
        self.bus = InMemoryEventBus()
        self.notifier = notifier or RecordingNotifier()
        self.repo = repo or SqliteConsultationRepository()
        self.consultations = ConsultationService(self.repo, self.bus, clock or SystemClock())
        self.read_model = HistoryReadModel()
        self.read_model.register(self.bus)
        self.iot = IngestionService(self.bus)
        self.records = PatientRecordStore(FieldCipher())
        self.records.put("pat-1", {"allergies": ["pénicilline"], "antecedents": ["hypertension"], "traitements": ["amlodipine 5 mg"]})
        self.records.put("pat-2", {"allergies": [], "antecedents": ["diabète type 2"], "traitements": ["metformine"]})
        self.rag = RagPipeline()
        self.mcp = McpServer()
        self._register_tools()
        self.bus.subscribe("ConsultationValidated", self._notify_validated, "notifier")
        self.bus.subscribe("VitalAlertRaised", self._notify_alert, "alert-notifier")

    # --- consommateurs asynchrones : leur panne n'impacte pas l'émetteur ---
    def _notify_validated(self, e: Event) -> None:
        p = e.payload
        self.notifier.send("sms", p["patient_id"], f"Consultation {p['consultation_id']} confirmée le {p['start']}")
        self.notifier.send("email", p["patient_id"], f"Confirmation de la consultation {p['consultation_id']}")

    def _notify_alert(self, e: Event) -> None:
        p = e.payload
        self.notifier.send("sms", "doc-1", f"ALERTE {p['severity']} {p['metric']}={p['value']} patient {p['patient_id']}")

    def _register_tools(self) -> None:
        @self.mcp.tool("get_patient_record", "Dossier médical structuré (allergies, antécédents, traitements)",
                       {"type": "object", "properties": {"patient_id": {"type": "string"}}, "required": ["patient_id"]},
                       action="record:read")
        def get_patient_record(patient_id: str) -> dict:
            return self.records.get(patient_id) or {}

        @self.mcp.tool("search_history", "Historique de consultations d'un patient (modèle de lecture CQRS)",
                       {"type": "object", "properties": {"patient_id": {"type": "string"}, "q": {"type": "string"}},
                        "required": ["patient_id"]}, action="record:search")
        def search_history(patient_id: str, q: str | None = None) -> list:
            return self.read_model.history(patient_id, q)


def create_app(container: Container | None = None, *, demo_tokens: bool = True) -> FastAPI:
    c = container or Container()
    app = FastAPI(title="SmartHealth 2026 — monolithe modulaire", version="1.0.0")
    app.state.container = c
    app.include_router(build_router(c.consultations))

    @app.middleware("http")
    async def metrics_mw(request: Request, call_next):
        import time
        t0 = time.perf_counter()
        resp = await call_next(request)
        METRICS.observe("http_request_duration_seconds", time.perf_counter() - t0, route=request.url.path.split("/")[1] or "root")
        METRICS.inc("http_requests_total", status=str(resp.status_code))
        return resp

    # ---------- CQRS : côté requêtes ----------
    @app.get("/patients/{patient_id}/history", tags=["historique (requêtes)"])
    def history(patient_id: str, q: str | None = None, p: Principal = Depends(principal_from)):
        authorize(p, "history:read", patient_id, owner=patient_id)
        return c.read_model.history(patient_id, q)

    # ---------- IoT ----------
    @app.post("/iot/readings", status_code=202, tags=["iot"])
    def ingest(r: ReadingIn, p: Principal = Depends(principal_from)):
        authorize(p, "iot:ingest", r.device_id)
        return {"severity": c.iot.ingest(Reading(**r.model_dump()))}

    # ---------- Assistant IA (MCP + RAG) ----------
    @app.post("/assistant/ask", tags=["assistant ia"])
    def ask(body: AskIn, p: Principal = Depends(principal_from)):
        authorize(p, "assistant:ask", body.patient_id)
        # l'agent agit AVEC une identité propre, scopée au strict nécessaire (moindre privilège)
        agent_id = Principal("agent-preDiag", "agent_ia", p.mfa, True, ["record:read", "record:search"])
        out = PreDiagnosisAgent(McpClient(c.mcp, agent_id), c.rag).run(body.patient_id, body.question)
        if "error" in out:
            raise HTTPException(403, out["error"])
        return out

    # ---------- Bus & observabilité ----------
    @app.get("/events", tags=["eda"])
    def events():
        return {"pending": c.bus.pending(), "log": c.bus.log[-50:], "dead_letters": c.bus.dead_letters}

    @app.post("/events/drain", tags=["eda"])
    def drain():
        n = c.bus.drain()
        return {"delivered": n, "pending": c.bus.pending(), "dead_letters": len(c.bus.dead_letters)}

    @app.get("/metrics", response_class=PlainTextResponse, tags=["observabilité"])
    def metrics():
        return METRICS.prometheus()

    @app.get("/traces", tags=["observabilité"])
    def traces():
        spans = SPAN_EXPORTER.get_finished_spans()[-40:]
        return [{"name": s.name, "trace_id": format(s.context.trace_id, "032x")[:12],
                 "ms": round((s.end_time - s.start_time) / 1e6, 3)} for s in spans]

    @app.get("/audit", tags=["sécurité"])
    def audit(p: Principal = Depends(principal_from)):
        authorize(p, "audit:read")
        return AUDIT.entries[-60:]

    @app.get("/sent-notifications", tags=["eda"])
    def sent():
        return c.notifier.sent

    @app.get("/health", tags=["observabilité"])
    def health():
        return {"status": "ok", "time": datetime.now(timezone.utc).isoformat()}

    if demo_tokens:  # DEV uniquement : en production l'émetteur est l'IdP (OIDC)
        @app.get("/demo/token", tags=["démo"])
        def demo_token(sub: str, role: str, mfa: bool = True, device_trusted: bool = True):
            return {"token": issue_token(sub, role, mfa=mfa, device_trusted=device_trusted)}

        @app.post("/demo/notifier", tags=["démo"])
        def demo_notifier(down: bool):
            c.notifier.down = down
            return {"notifier_down": down}

        @app.get("/", response_class=HTMLResponse, include_in_schema=False)
        def dashboard():
            return (Path(__file__).parent / "web" / "dashboard.html").read_text(encoding="utf-8")

    return app


app = create_app()
