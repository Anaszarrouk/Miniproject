"""Serveur/client MCP (Model Context Protocol) — implémentation minimale en JSON-RPC 2.0.

Rôle : standardiser et DÉCOUPLER l'accès des agents IA aux API de dossiers médicaux.
L'agent découvre les outils (`tools/list`) puis les appelle (`tools/call`) sans connaître
l'implémentation (REST, SQL, gRPC...). Ajouter/retirer un outil ne modifie pas l'agent.
NB : ceci reproduit la forme du protocole à des fins pédagogiques ; en production on utilise
le SDK MCP officiel sur transport streamable HTTP + OAuth 2.1.
"""
from __future__ import annotations

from typing import Any, Callable

from ..shared.observability import METRICS, tracer
from ..shared.security import AUDIT, Decision, Principal, evaluate


class McpServer:
    def __init__(self) -> None:
        self._tools: dict[str, tuple[dict, str, Callable[..., Any]]] = {}

    def tool(self, name: str, description: str, schema: dict, action: str):
        def deco(fn: Callable[..., Any]):
            self._tools[name] = ({"name": name, "description": description, "inputSchema": schema}, action, fn)
            return fn
        return deco

    def handle(self, request: dict, principal: Principal) -> dict:
        rid, method = request.get("id"), request.get("method")
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [t[0] for t in self._tools.values()]}}
        if method == "tools/call":
            name = request["params"]["name"]
            args = request["params"].get("arguments", {})
            if name not in self._tools:
                return self._err(rid, -32601, f"outil inconnu: {name}")
            _, action, fn = self._tools[name]
            with tracer.start_as_current_span(f"mcp.tools/call {name}"):
                d: Decision = evaluate(principal, action)  # Zero-Trust : re-vérification à chaque appel d'outil
                AUDIT.record(principal, f"mcp:{action}", name, d)
                METRICS.inc("mcp_calls_total", tool=name, allowed=str(d.allow).lower())
                if not d.allow:
                    return self._err(rid, -32001, f"accès refusé: {d.reason}")
                return {"jsonrpc": "2.0", "id": rid, "result": {"content": fn(**args), "isError": False}}
        return self._err(rid, -32601, f"méthode inconnue: {method}")

    @staticmethod
    def _err(rid: Any, code: int, msg: str) -> dict:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": msg}}


class McpClient:
    """Côté agent : ne connaît que le contrat MCP, pas les API sous-jacentes."""

    def __init__(self, server: McpServer, principal: Principal) -> None:
        self._s, self._p, self._id = server, principal, 0

    def _rpc(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        return self._s.handle({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}}, self._p)

    def list_tools(self) -> list[dict]:
        return self._rpc("tools/list")["result"]["tools"]

    def call(self, name: str, **arguments: Any) -> dict:
        return self._rpc("tools/call", {"name": name, "arguments": arguments})
