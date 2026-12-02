"""Adaptateurs SORTANTS : base de données (écriture), notifications SMTP/SMS, horloge."""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone

from ..domain.model import Consultation, Status, TimeSlot


class SqliteConsultationRepository:
    """Modèle d'ÉCRITURE : table normalisée, transactionnelle (ACID)."""

    def __init__(self, path: str = ":memory:") -> None:
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self._db.execute("""CREATE TABLE IF NOT EXISTS consultations(
            id TEXT PRIMARY KEY, patient_id TEXT NOT NULL, practitioner_id TEXT NOT NULL,
            start TEXT NOT NULL, duration_min INTEGER NOT NULL, reason TEXT NOT NULL,
            status TEXT NOT NULL)""")
        self._db.execute("CREATE INDEX IF NOT EXISTS ix_prac ON consultations(practitioner_id)")
        self._seq = 0

    def next_id(self) -> str:
        with self._lock:
            self._seq += 1
            return f"C{self._seq:06d}"

    def save(self, c: Consultation) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO consultations VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status",
                (c.id, c.patient_id, c.practitioner_id, c.slot.start.isoformat(),
                 c.slot.duration_min, c.reason, c.status.value))

    def get(self, consultation_id: str) -> Consultation | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM consultations WHERE id=?", (consultation_id,)).fetchone()
        return self._hydrate(row) if row else None

    def for_practitioner(self, practitioner_id: str) -> list[Consultation]:
        with self._lock:
            rows = self._db.execute("SELECT * FROM consultations WHERE practitioner_id=?",
                                    (practitioner_id,)).fetchall()
        return [self._hydrate(r) for r in rows]

    @staticmethod
    def _hydrate(r: tuple) -> Consultation:
        return Consultation(r[0], r[1], r[2], TimeSlot(datetime.fromisoformat(r[3]), r[4]), r[5], Status(r[6]))


class InMemoryConsultationRepository:
    """Double de test : prouve que le domaine ne dépend pas de la base."""

    def __init__(self) -> None:
        self._items: dict[str, Consultation] = {}

    def next_id(self) -> str:
        return f"M{len(self._items) + 1:06d}"

    def save(self, c: Consultation) -> None:
        self._items[c.id] = c

    def get(self, consultation_id: str) -> Consultation | None:
        return self._items.get(consultation_id)

    def for_practitioner(self, practitioner_id: str) -> list[Consultation]:
        return [c for c in self._items.values() if c.practitioner_id == practitioner_id]


class RecordingNotifier:
    """Adaptateur client SMTP/SMS simulé (enregistre les envois). Peut simuler une panne."""

    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.down = False

    def send(self, channel: str, recipient: str, message: str) -> None:
        if self.down:
            raise ConnectionError(f"passerelle {channel} indisponible")
        self.sent.append({"channel": channel, "to": recipient, "message": message})


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)
