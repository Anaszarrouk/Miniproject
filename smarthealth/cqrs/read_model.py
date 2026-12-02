"""CQRS — côté LECTURE : base dénormalisée, alimentée par projection d'événements.

Le modèle d'écriture (normalisé, ACID) reste la source de vérité ; ce modèle est
optimisé pour les recherches d'historique : une ligne = une vue prête à servir,
sans jointure. Cohérence À TERME : la vue est mise à jour après consommation de l'événement.
"""
from __future__ import annotations

import sqlite3
import threading
from typing import Any

from ..shared.events import Event, InMemoryEventBus

DIRECTORY = {  # annuaire fictif (en production : service Identité / cache)
    "pat-1": "Amel Ben Salah", "pat-2": "Karim Trabelsi", "pat-3": "Sonia Gharbi",
    "doc-1": "Dr Leila Mansour (cardiologie)", "doc-2": "Dr Yassine Jlassi (médecine générale)",
}


class HistoryReadModel:
    def __init__(self) -> None:
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._lock = threading.Lock()
        self._db.executescript("""
            CREATE TABLE history_view(
              consultation_id TEXT PRIMARY KEY, patient_id TEXT, patient_name TEXT,
              practitioner_id TEXT, practitioner_name TEXT, start TEXT, duration_min INTEGER,
              reason TEXT, status TEXT, search_text TEXT);
            CREATE INDEX ix_hist_patient ON history_view(patient_id, start DESC);
            CREATE TABLE alerts_view(alert_id TEXT PRIMARY KEY, patient_id TEXT, metric TEXT,
              value REAL, severity TEXT, at TEXT);
        """)

    # ----- Projecteurs (consommateurs d'événements) -----
    def on_consultation_event(self, e: Event) -> None:
        p = e.payload
        pn, dn = DIRECTORY.get(p["patient_id"], p["patient_id"]), DIRECTORY.get(p["practitioner_id"], p["practitioner_id"])
        text = f"{pn} {dn} {p['reason']}".lower()
        with self._lock, self._db:
            self._db.execute("""INSERT INTO history_view VALUES(?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(consultation_id) DO UPDATE SET status=excluded.status""",
                (p["consultation_id"], p["patient_id"], pn, p["practitioner_id"], dn,
                 p["start"], p["duration_min"], p["reason"], p["status"], text))

    def on_alert(self, e: Event) -> None:
        p = e.payload
        with self._lock, self._db:
            self._db.execute("INSERT OR IGNORE INTO alerts_view VALUES(?,?,?,?,?,?)",
                             (e.event_id, p["patient_id"], p["metric"], p["value"], p["severity"],
                              e.occurred_at.isoformat()))

    def register(self, bus: InMemoryEventBus) -> None:
        for t in ("ConsultationRequested", "ConsultationValidated", "ConsultationCancelled"):
            bus.subscribe(t, self.on_consultation_event, "read-model-projector")
        bus.subscribe("VitalAlertRaised", self.on_alert, "alerts-projector")

    # ----- Requêtes (aucune règle métier, aucun effet de bord) -----
    def history(self, patient_id: str, q: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        sql, args = "SELECT * FROM history_view WHERE patient_id=?", [patient_id]
        if q:
            sql += " AND search_text LIKE ?"
            args.append(f"%{q.lower()}%")
        sql += " ORDER BY start DESC LIMIT ?"
        args.append(limit)
        cur = self._db.cursor()
        with self._lock:
            cur.execute(sql, args)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

    def alerts(self, patient_id: str | None = None) -> list[dict[str, Any]]:
        cur = self._db.cursor()
        with self._lock:
            if patient_id:
                cur.execute("SELECT * FROM alerts_view WHERE patient_id=? ORDER BY at DESC", (patient_id,))
            else:
                cur.execute("SELECT * FROM alerts_view ORDER BY at DESC")
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

    def rebuild(self, bus: InMemoryEventBus) -> int:
        """Reconstruit intégralement la vue en rejouant le journal d'événements."""
        with self._lock, self._db:
            self._db.execute("DELETE FROM history_view")
        n = 0
        for rec in bus.log:
            if rec["type"].startswith("Consultation"):
                self.on_consultation_event(Event(rec["type"], rec["payload"], event_id=rec["event_id"]))
                n += 1
        return n
