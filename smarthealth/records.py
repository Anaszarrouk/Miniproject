"""Dossiers médicaux : champs sensibles chiffrés au repos (AES-256-GCM)."""
from __future__ import annotations

import json

from .shared.security import FieldCipher


class PatientRecordStore:
    def __init__(self, cipher: FieldCipher) -> None:
        self._c, self._rows = cipher, {}

    def put(self, patient_id: str, data: dict) -> None:
        self._rows[patient_id] = self._c.encrypt(json.dumps(data), context=patient_id)

    def get(self, patient_id: str) -> dict | None:
        tok = self._rows.get(patient_id)
        return json.loads(self._c.decrypt(tok, context=patient_id)) if tok else None

    def raw(self, patient_id: str) -> str | None:  # ce qui est réellement stocké
        return self._rows.get(patient_id)
