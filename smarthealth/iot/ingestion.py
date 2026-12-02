"""Ingestion IoT : capteurs cardiaques / glycémiques -> événements (flux temps réel)."""
from __future__ import annotations

from dataclasses import dataclass

from ..shared.events import Event, EventBus
from ..shared.observability import METRICS, tracer

# Seuils pédagogiques (illustratifs, NON cliniques).
THRESHOLDS = {"heart_rate": (40, 130), "glucose_mgdl": (60, 250)}


@dataclass
class Reading:
    device_id: str
    patient_id: str
    metric: str
    value: float


class IngestionService:
    def __init__(self, bus: EventBus) -> None:
        self._bus = bus

    def ingest(self, r: Reading) -> str:
        with tracer.start_as_current_span("iot.ingest"):
            METRICS.inc("iot_readings_total", metric=r.metric)
            lo, hi = THRESHOLDS.get(r.metric, (float("-inf"), float("inf")))
            if r.value < lo or r.value > hi:
                severity = "critical" if (r.value < lo * 0.8 or r.value > hi * 1.3) else "warning"
                self._bus.publish(Event("VitalAlertRaised", {
                    "patient_id": r.patient_id, "device_id": r.device_id, "metric": r.metric,
                    "value": r.value, "severity": severity}))
                return severity
            return "normal"
