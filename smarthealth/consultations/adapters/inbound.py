"""Adaptateur ENTRANT : API REST (FastAPI) -> ports entrants, avec Zero-Trust à chaque appel."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from ...shared.observability import METRICS
from ...shared.security import AUDIT, AuthError, Decision, Principal, evaluate, verify_token
from ..domain.model import Consultation, DomainError


class ScheduleIn(BaseModel):
    patient_id: str
    practitioner_id: str
    start: datetime
    duration_min: int = 30
    reason: str


def principal_from(authorization: str | None = Header(default=None)) -> Principal:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "jeton manquant")
    try:
        c = verify_token(authorization[7:])
    except AuthError as exc:
        AUDIT.record(None, "authenticate", "-", Decision(False, str(exc)))
        METRICS.inc("auth_denied_total")
        raise HTTPException(401, str(exc)) from exc
    return Principal(c["sub"], c["role"], c["mfa"], c["device_trusted"], c["scopes"])


def authorize(p: Principal, action: str, resource: str = "-", owner: str | None = None) -> None:
    d = evaluate(p, action, owner)
    AUDIT.record(p, action, resource, d)
    if not d.allow:
        METRICS.inc("policy_denied_total", action=action)
        raise HTTPException(403, d.reason)


def dto(c: Consultation) -> dict:
    return {"id": c.id, "patient_id": c.patient_id, "practitioner_id": c.practitioner_id,
            "start": c.slot.start.isoformat(), "duration_min": c.slot.duration_min,
            "reason": c.reason, "status": c.status.value}


def build_router(use_cases) -> APIRouter:
    r = APIRouter(prefix="/consultations", tags=["consultations (commandes)"])

    @r.post("", status_code=201)
    def schedule(body: ScheduleIn, p: Principal = Depends(principal_from)):
        authorize(p, "consultation:schedule", "new", owner=body.patient_id)
        try:
            return dto(use_cases.schedule(body.patient_id, body.practitioner_id, body.start,
                                          body.duration_min, body.reason))
        except DomainError as exc:
            raise HTTPException(422, str(exc)) from exc

    @r.post("/{cid}/validate")
    def validate(cid: str, p: Principal = Depends(principal_from)):
        authorize(p, "consultation:validate", cid)
        try:
            return dto(use_cases.validate(cid, p.sub))
        except DomainError as exc:
            raise HTTPException(422, str(exc)) from exc

    @r.post("/{cid}/cancel")
    def cancel(cid: str, p: Principal = Depends(principal_from)):
        authorize(p, "consultation:cancel", cid)
        try:
            return dto(use_cases.cancel(cid))
        except DomainError as exc:
            raise HTTPException(422, str(exc)) from exc

    return r
