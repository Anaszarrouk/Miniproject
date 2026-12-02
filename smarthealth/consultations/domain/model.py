"""Domaine métier pur « Gestion des Consultations » — aucune dépendance technique."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum


class DomainError(Exception):
    """Violation d'une règle métier."""


class Status(str, Enum):
    REQUESTED = "REQUESTED"
    VALIDATED = "VALIDATED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


@dataclass(frozen=True)
class TimeSlot:
    """Objet valeur : créneau [start, start+duration)."""
    start: datetime
    duration_min: int

    MIN, MAX = 15, 60

    def __post_init__(self) -> None:
        if not (self.MIN <= self.duration_min <= self.MAX):
            raise DomainError(f"durée {self.duration_min} min hors bornes [{self.MIN};{self.MAX}]")

    @property
    def end(self) -> datetime:
        return self.start + timedelta(minutes=self.duration_min)

    def overlaps(self, other: "TimeSlot") -> bool:
        return self.start < other.end and other.start < self.end


@dataclass
class Consultation:
    """Entité racine d'agrégat."""
    id: str
    patient_id: str
    practitioner_id: str
    slot: TimeSlot
    reason: str
    status: Status = Status.REQUESTED
    events: list[tuple[str, dict]] = field(default_factory=list, repr=False)

    @classmethod
    def schedule(cls, id: str, patient_id: str, practitioner_id: str, slot: TimeSlot,
                 reason: str, now: datetime, existing: list["Consultation"]) -> "Consultation":
        if slot.start <= now:
            raise DomainError("le créneau doit être dans le futur")
        if not reason.strip():
            raise DomainError("le motif de consultation est obligatoire")
        for c in existing:  # règle : un praticien ne peut pas être double-réservé
            if c.practitioner_id == practitioner_id and c.status in (Status.REQUESTED, Status.VALIDATED) \
                    and c.slot.overlaps(slot):
                raise DomainError("praticien indisponible sur ce créneau")
        c = cls(id, patient_id, practitioner_id, slot, reason)
        c._raise("ConsultationRequested")
        return c

    def validate(self, by_practitioner: str) -> None:
        if self.status is not Status.REQUESTED:
            raise DomainError(f"transition invalide {self.status.value} -> VALIDATED")
        if by_practitioner != self.practitioner_id:
            raise DomainError("seul le praticien assigné peut valider")
        self.status = Status.VALIDATED
        self._raise("ConsultationValidated")

    def cancel(self, now: datetime) -> None:
        if self.status in (Status.CANCELLED, Status.COMPLETED):
            raise DomainError(f"annulation impossible depuis {self.status.value}")
        if self.slot.start - now < timedelta(hours=2):  # règle : annulation ≥ 2 h avant
            raise DomainError("annulation impossible à moins de 2 h du début")
        self.status = Status.CANCELLED
        self._raise("ConsultationCancelled")

    def _raise(self, name: str) -> None:
        self.events.append((name, {
            "consultation_id": self.id, "patient_id": self.patient_id,
            "practitioner_id": self.practitioner_id, "start": self.slot.start.isoformat(),
            "duration_min": self.slot.duration_min, "reason": self.reason,
            "status": self.status.value}))
