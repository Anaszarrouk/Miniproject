"""Mesure réelle in-process de l'API (commande vs requête) via ASGI — latences au niveau composant."""
import json, statistics, time
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from smarthealth.app import Container, create_app
from smarthealth.shared.security import issue_token

c = Container(); cl = TestClient(create_app(c))
H = lambda s, r: {"Authorization": "Bearer " + issue_token(s, r)}
base = datetime.now(timezone.utc) + timedelta(days=2)
N = 600
w, r = [], []
for i in range(N):
    t = time.perf_counter()
    resp = cl.post("/consultations", headers=H("pat-1", "patient"), json={"patient_id": "pat-1", "practitioner_id": f"doc-{i}",
         "start": (base + timedelta(minutes=i)).isoformat(), "duration_min": 30, "reason": "suivi"})
    assert resp.status_code == 201, resp.text
    w.append((time.perf_counter() - t) * 1000)
t0 = time.perf_counter(); n = c.bus.drain(); drain_ms = (time.perf_counter() - t0) * 1000
for i in range(N):
    t = time.perf_counter(); assert cl.get("/patients/pat-1/history", headers=H("pat-1", "patient")).status_code == 200
    r.append((time.perf_counter() - t) * 1000)
pct = lambda a, q: round(sorted(a)[int(q * len(a))], 2)
res = {"requests_each": N, "command_p50_ms": round(statistics.median(w), 2), "command_p95_ms": pct(w, .95),
       "query_p50_ms": round(statistics.median(r), 2), "query_p95_ms": pct(r, .95),
       "events_drained": n, "drain_total_ms": round(drain_ms, 1), "drain_events_per_s": round(n / (drain_ms / 1000))}
json.dump(res, open("docs/data/bench_api.json", "w"), indent=2); print(res)
