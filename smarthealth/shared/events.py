"""Bus d'événements (EDA) : publication asynchrone, retries, DLQ, idempotence.

Implémentation in-process pour la démonstration. En production, le même port
(`EventBus`) est servi par Kafka / NATS / SNS-SQS ; seul l'adaptateur change.
"""
from __future__ import annotations

import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Protocol


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Event:
    type: str
    payload: dict[str, Any]
    event_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    occurred_at: datetime = field(default_factory=_now)
    correlation_id: str | None = None


Handler = Callable[[Event], None]


class EventBus(Protocol):
    def publish(self, event: Event) -> None: ...
    def subscribe(self, event_type: str, handler: Handler, name: str) -> None: ...


class InMemoryEventBus:
    """File d'attente + livraison at-least-once avec retries et Dead Letter Queue.

    `publish` n'exécute jamais les consommateurs : l'émetteur est découplé dans
    le temps. `drain()` simule le worker du broker.
    """

    def __init__(self, max_attempts: int = 3) -> None:
        self._handlers: dict[str, list[tuple[str, Handler]]] = defaultdict(list)
        self._queue: deque[tuple[Event, str, Handler, int]] = deque()
        self._processed: set[tuple[str, str]] = set()  # (consumer, event_id)
        self.max_attempts = max_attempts
        self.log: list[dict[str, Any]] = []  # journal d'événements (event store léger)
        self.dead_letters: list[dict[str, Any]] = []

    def subscribe(self, event_type: str, handler: Handler, name: str) -> None:
        self._handlers[event_type].append((name, handler))

    def publish(self, event: Event) -> None:
        self.log.append({"event_id": event.event_id, "type": event.type,
                         "at": event.occurred_at.isoformat(), "payload": event.payload})
        for name, handler in self._handlers.get(event.type, []):
            self._queue.append((event, name, handler, 1))

    def pending(self) -> int:
        return len(self._queue)

    def drain(self, limit: int = 10_000) -> int:
        delivered = 0
        while self._queue and limit > 0:
            limit -= 1
            event, name, handler, attempt = self._queue.popleft()
            if (name, event.event_id) in self._processed:  # idempotence consommateur
                continue
            try:
                handler(event)
            except Exception as exc:  # noqa: BLE001 - frontière de résilience
                if attempt >= self.max_attempts:
                    self.dead_letters.append({"consumer": name, "event": event.type,
                                              "event_id": event.event_id, "error": str(exc)})
                else:
                    self._queue.append((event, name, handler, attempt + 1))
                continue
            self._processed.add((name, event.event_id))
            delivered += 1
        return delivered
