"""Zero-Trust : « Never Trust, Always Verify ».

- Identité : jeton signé HS256 (démo ; production = OIDC/OAuth2, clés asymétriques, rotation).
- Politique : moteur ABAC *deny-by-default*, évalué à CHAQUE requête (pas de confiance réseau).
- Contexte : MFA, posture de l'appareil, score de risque -> décision dynamique.
- Données : chiffrement applicatif AES-256-GCM des champs sensibles (au repos) ; TLS/mTLS en transit.
- Traçabilité : journal d'audit de toutes les décisions (autorisées ET refusées).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass, field
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SECRET = os.environ.get("SMARTHEALTH_JWT_SECRET", "dev-only-secret-change-me").encode()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def issue_token(sub: str, role: str, *, mfa: bool = True, device_trusted: bool = True,
                ttl: int = 900, scopes: list[str] | None = None) -> str:
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    claims = {"sub": sub, "role": role, "mfa": mfa, "device_trusted": device_trusted,
              "scopes": scopes or [], "exp": int(time.time()) + ttl}
    body = _b64(json.dumps(claims).encode())
    sig = _b64(hmac.new(SECRET, f"{header}.{body}".encode(), hashlib.sha256).digest())
    return f"{header}.{body}.{sig}"


class AuthError(Exception):
    pass


def verify_token(token: str) -> dict[str, Any]:
    try:
        header, body, sig = token.split(".")
    except ValueError as exc:
        raise AuthError("jeton malformé") from exc
    expected = _b64(hmac.new(SECRET, f"{header}.{body}".encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        raise AuthError("signature invalide")
    claims = json.loads(_unb64(body))
    if claims["exp"] < time.time():
        raise AuthError("jeton expiré")
    return claims


@dataclass
class Principal:
    sub: str
    role: str  # patient | practitioner | agent_ia | iot_device | admin
    mfa: bool
    device_trusted: bool
    scopes: list[str]


@dataclass
class Decision:
    allow: bool
    reason: str


@dataclass
class AuditLog:
    entries: list[dict[str, Any]] = field(default_factory=list)

    def record(self, p: Principal | None, action: str, resource: str, d: Decision) -> None:
        self.entries.append({"ts": time.time(), "sub": p.sub if p else None,
                             "role": p.role if p else None, "action": action,
                             "resource": resource, "allow": d.allow, "reason": d.reason})


AUDIT = AuditLog()

SENSITIVE_ACTIONS = {"consultation:validate", "record:read", "record:search"}


def evaluate(p: Principal, action: str, resource_owner: str | None = None) -> Decision:
    """Politique dynamique ABAC. Toute règle non explicitement autorisée est refusée."""
    if action in SENSITIVE_ACTIONS and not p.mfa:
        return Decision(False, "MFA requise pour une action sensible")
    if not p.device_trusted and p.role in {"practitioner", "admin"}:
        return Decision(False, "appareil non conforme (posture de sécurité)")

    rules: dict[str, set[str]] = {
        "consultation:schedule": {"patient", "practitioner"},
        "consultation:validate": {"practitioner"},
        "consultation:cancel": {"patient", "practitioner"},
        "history:read": {"patient", "practitioner"},
        "iot:ingest": {"iot_device"},
        "record:read": {"practitioner", "agent_ia"},
        "record:search": {"practitioner", "agent_ia"},
        "assistant:ask": {"practitioner"},
        "audit:read": {"admin"},
    }
    if p.role not in rules.get(action, set()):
        return Decision(False, f"rôle '{p.role}' non autorisé pour '{action}'")
    # Contrôle d'appartenance : un patient n'accède qu'à ses propres données.
    if p.role == "patient" and resource_owner is not None and resource_owner != p.sub:
        return Decision(False, "un patient ne peut accéder qu'à ses propres données")
    # Moindre privilège pour les agents IA : portée explicite exigée (jeton scopé).
    if p.role == "agent_ia" and action not in p.scopes:
        return Decision(False, f"portée '{action}' absente du jeton de l'agent")
    return Decision(True, "ok")


class FieldCipher:
    """Chiffrement applicatif AES-256-GCM (nonce aléatoire 96 bits, AAD = contexte)."""

    def __init__(self, key: bytes | None = None) -> None:
        self._aes = AESGCM(key or AESGCM.generate_key(bit_length=256))

    def encrypt(self, plaintext: str, context: str = "") -> str:
        nonce = os.urandom(12)
        ct = self._aes.encrypt(nonce, plaintext.encode(), context.encode())
        return base64.b64encode(nonce + ct).decode()

    def decrypt(self, token: str, context: str = "") -> str:
        raw = base64.b64decode(token)
        return self._aes.decrypt(raw[:12], raw[12:], context.encode()).decode()
