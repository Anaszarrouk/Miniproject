"""Observabilité : 3 piliers OpenTelemetry (traces, métriques, logs structurés)."""
from __future__ import annotations

import json
import logging
import threading
from collections import defaultdict

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

SPAN_EXPORTER = InMemorySpanExporter()  # remplacé par OTLP exporter en production
_provider = TracerProvider(resource=Resource.create({"service.name": "smarthealth-core"}))
_provider.add_span_processor(SimpleSpanProcessor(SPAN_EXPORTER))
trace.set_tracer_provider(_provider)
tracer = trace.get_tracer("smarthealth")


class Metrics:
    """Compteurs + histogrammes minimalistes, exposés au format Prometheus."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.counters: dict[str, float] = defaultdict(float)
        self.observations: dict[str, list[float]] = defaultdict(list)

    def inc(self, name: str, value: float = 1.0, **labels: str) -> None:
        with self._lock:
            self.counters[self._key(name, labels)] += value

    def observe(self, name: str, value: float, **labels: str) -> None:
        with self._lock:
            self.observations[self._key(name, labels)].append(value)

    @staticmethod
    def _key(name: str, labels: dict[str, str]) -> str:
        if not labels:
            return name
        inner = ",".join(f'{k}="{v}"' for k, v in sorted(labels.items()))
        return f"{name}{{{inner}}}"

    def percentile(self, name: str, q: float) -> float:
        data = sorted(v for k, vs in self.observations.items() if k.startswith(name) for v in vs)
        return data[min(len(data) - 1, int(q * len(data)))] if data else 0.0

    def prometheus(self) -> str:
        lines = [f"{k} {v:g}" for k, v in sorted(self.counters.items())]
        for k, vs in sorted(self.observations.items()):
            lines.append(f"{k}_count {len(vs)}")
            lines.append(f"{k}_sum {sum(vs):.6f}")
        return "\n".join(lines) + "\n"


METRICS = Metrics()


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        span = trace.get_current_span().get_span_context()
        return json.dumps({
            "level": record.levelname, "msg": record.getMessage(), "logger": record.name,
            "trace_id": format(span.trace_id, "032x") if span.is_valid else None,
        })


def get_logger(name: str) -> logging.Logger:
    log = logging.getLogger(name)
    if not log.handlers:
        h = logging.StreamHandler()
        h.setFormatter(JsonFormatter())
        log.addHandler(h)
        log.setLevel(logging.INFO)
        log.propagate = False
    return log
