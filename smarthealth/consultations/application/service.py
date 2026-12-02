"""Cas d'usage (couche application) : orchestre domaine + ports sortants."""
from __future__ import annotations

from datetime import datetime

from ...shared.events import Event, EventBus
from ...shared.observability import METRICS, tracer
from ..domain.model import Consultation, DomainError, TimeSlot
from ..ports.ports import Clock, ConsultationRepository


class ConsultationService:
    def __init__(self, repo: ConsultationRepository, bus: EventBus, clock: Clock) -> None:
        self._repo, self._bus, self._clock = repo, bus, clock

    def schedule(self, patient_id: str, practitioner_id: str, start: datetime,
                 duration_min: int, reason: str) -> Consultation:
        with tracer.start_as_current_span("consultation.schedule"):
            existing = self._repo.for_practitioner(practitioner_id)
            c = Consultation.schedule(self._repo.next_id(), patient_id, practitioner_id,
                                      TimeSlot(start, duration_min), reason, self._clock.now(), existing)
            self._commit(c)
            METRICS.inc("consultations_total", action="schedule")
            return c

    def validate(self, consultation_id: str, practitioner_id: str) -> Consultation:
        with tracer.start_as_current_span("consultation.validate"):
            c = self._get(consultation_id)
            c.validate(practitioner_id)
            self._commit(c)
            METRICS.inc("consultations_total", action="validate")
            return c

    def cancel(self, consultation_id: str) -> Consultation:
        with tracer.start_as_current_span("consultation.cancel"):
            c = self._get(consultation_id)
            c.cancel(self._clock.now())
            self._commit(c)
            METRICS.inc("consultations_total", action="cancel")
            return c

    def _get(self, consultation_id: str) -> Consultation:
        c = self._repo.get(consultation_id)
        if c is None:
            raise DomainError(f"consultation {consultation_id} introuvable")
        return c

    def _commit(self, c: Consultation) -> None:
        """Persistance (write model) PUIS publication des événements de domaine."""
        self._repo.save(c)
        for name, payload in c.events:
            self._bus.publish(Event(type=name, payload=payload))
        c.events.clear()
