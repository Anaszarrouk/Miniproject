"""Ports : contrats exposés (entrants) et requis (sortants) par le domaine."""
from __future__ import annotations

from datetime import datetime
from typing import Protocol

from ..domain.model import Consultation


# ---- Ports ENTRANTS (cas d'usage offerts) -------------------------------------
class ConsultationUseCases(Protocol):
    def schedule(self, patient_id: str, practitioner_id: str, start: datetime,
                 duration_min: int, reason: str) -> Consultation: ...
    def validate(self, consultation_id: str, practitioner_id: str) -> Consultation: ...
    def cancel(self, consultation_id: str) -> Consultation: ...


# ---- Ports SORTANTS (dépendances inversées) -----------------------------------
class ConsultationRepository(Protocol):
    def next_id(self) -> str: ...
    def get(self, consultation_id: str) -> Consultation | None: ...
    def save(self, consultation: Consultation) -> None: ...
    def for_practitioner(self, practitioner_id: str) -> list[Consultation]: ...


class NotificationPort(Protocol):
    def send(self, channel: str, recipient: str, message: str) -> None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
