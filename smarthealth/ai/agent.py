"""Agent de pré-diagnostic : orchestre MCP (faits structurés) + RAG (connaissances)."""
from __future__ import annotations

from ..shared.observability import tracer
from .mcp import McpClient
from .rag import RagPipeline


class PreDiagnosisAgent:
    def __init__(self, mcp: McpClient, rag: RagPipeline) -> None:
        self._mcp, self._rag = mcp, rag

    def run(self, patient_id: str, question: str) -> dict:
        with tracer.start_as_current_span("agent.pre_diagnosis"):
            tools = {t["name"] for t in self._mcp.list_tools()}  # découverte dynamique
            facts: dict = {}
            trace = []
            if "get_patient_record" in tools:
                r = self._mcp.call("get_patient_record", patient_id=patient_id)
                trace.append({"tool": "get_patient_record", "ok": "error" not in r})
                facts = r.get("result", {}).get("content", {}) or {}
            if "error" in (r if "get_patient_record" in tools else {}):
                return {"error": r["error"]["message"], "tool_trace": trace}
            out = self._rag.answer(question, facts)
            out["tool_trace"] = trace
            return out
