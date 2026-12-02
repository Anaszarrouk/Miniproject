"""Pipeline RAG pour l'assistant de pré-diagnostic (aide à l'orientation, JAMAIS un diagnostic).

Étapes : Ingestion -> Chunking -> Indexation (TF-IDF, remplaçable par embeddings + base vectorielle)
-> Récupération top-k -> Assemblage du prompt (contexte cité) -> Génération (port) -> Garde-fous.
Les règles ci-dessous sont des données PÉDAGOGIQUES fictives, pas des recommandations médicales.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Protocol

KNOWLEDGE_BASE = [
    ("PROTO-CARDIO-01", "Douleur thoracique oppressante irradiant vers le bras ou la mâchoire, avec sueurs ou essoufflement : orientation urgente vers les urgences cardiologiques, appel du 190/SAMU."),
    ("PROTO-CARDIO-02", "Palpitations isolées sans malaise ni douleur : réaliser un ECG de repos, rechercher caféine, stress, hyperthyroïdie ; consultation de cardiologie sous 7 jours."),
    ("PROTO-DIAB-01", "Glycémie supérieure à 250 mg/dl avec soif intense et polyurie : contrôle de la cétonémie, contacter le médecin traitant le jour même ; hypoglycémie inférieure à 60 mg/dl : resucrage rapide puis avis médical."),
    ("PROTO-RESP-01", "Toux fébrile avec dyspnée ou saturation inférieure à 92 pour cent : consultation rapide, évaluer une pneumopathie ; surveiller la fréquence respiratoire."),
    ("PROTO-GEN-01", "Fièvre persistante de plus de 3 jours, frissons, altération de l'état général : bilan biologique et consultation en présentiel, chercher des signes de gravité."),
    ("PROTO-MED-01", "Avant toute prescription, vérifier allergies déclarées et traitements en cours pour détecter les interactions ; en cas d'allergie à la pénicilline, éviter les bêta-lactamines."),
]

STOP = set("de la le les des du un une et en à au aux avec sans pour sur par dans ou est que qui se sa son ses ce cette il elle".split())


def tokenize(text: str) -> list[str]:
    t = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return [w for w in re.findall(r"[a-z0-9]+", t) if w not in STOP and len(w) > 2]


@dataclass
class Chunk:
    doc_id: str
    text: str


@dataclass
class Retrieved:
    chunk: Chunk
    score: float


class TfIdfIndex:
    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self._tf: list[Counter] = []
        self._idf: dict[str, float] = {}

    def add(self, chunks: list[Chunk]) -> None:
        for c in chunks:
            self.chunks.append(c)
            self._tf.append(Counter(tokenize(c.text)))
        n = len(self.chunks)
        df = Counter(t for tf in self._tf for t in tf)
        self._idf = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}

    def _vec(self, tf: Counter) -> dict[str, float]:
        return {t: c * self._idf.get(t, 0.0) for t, c in tf.items()}

    @staticmethod
    def _cos(a: dict[str, float], b: dict[str, float]) -> float:
        dot = sum(v * b.get(k, 0.0) for k, v in a.items())
        na, nb = math.sqrt(sum(v * v for v in a.values())), math.sqrt(sum(v * v for v in b.values()))
        return dot / (na * nb) if na and nb else 0.0

    def search(self, query: str, k: int = 3) -> list[Retrieved]:
        q = self._vec(Counter(tokenize(query)))
        scored = [Retrieved(c, self._cos(q, self._vec(tf))) for c, tf in zip(self.chunks, self._tf)]
        return sorted([s for s in scored if s.score > 0], key=lambda r: -r.score)[:k]


class Generator(Protocol):
    def generate(self, question: str, facts: dict, context: list[Retrieved]) -> str: ...


class ExtractiveGenerator:
    """Générateur déterministe hors-ligne (testable). Adaptateur LLM : même interface `Generator`."""

    def generate(self, question: str, facts: dict, context: list[Retrieved]) -> str:
        if not context:
            return "Aucune règle pertinente trouvée dans la base de connaissances : avis du praticien requis."
        parts = [f"[{r.chunk.doc_id}] {r.chunk.text}" for r in context]
        warn = ""
        allergies = [a.lower() for a in facts.get("allergies", [])]
        if allergies:
            warn = f"\n⚠ Allergies déclarées au dossier : {', '.join(facts['allergies'])} — vérifier toute prescription."
        return "Éléments de protocole pertinents :\n" + "\n".join(parts) + warn


DISCLAIMER = ("Aide à l'orientation générée automatiquement : ce n'est PAS un diagnostic. "
              "Validation par un praticien obligatoire (human-in-the-loop).")
PII = re.compile(r"\b(\d{8}|\d{10,16})\b|[\w.+-]+@[\w-]+\.[\w.]+")


def scrub_pii(text: str) -> str:
    return PII.sub("[REDACTED]", text)


class RagPipeline:
    def __init__(self, generator: Generator | None = None) -> None:
        self.index = TfIdfIndex()
        self.generator = generator or ExtractiveGenerator()
        self.index.add([Chunk(d, t) for d, t in KNOWLEDGE_BASE])

    def answer(self, question: str, facts: dict | None = None, k: int = 3) -> dict:
        q = scrub_pii(question)  # garde-fou entrée : aucune donnée directement identifiante vers le modèle
        ctx = self.index.search(q, k)
        text = self.generator.generate(q, facts or {}, ctx)
        return {"answer": text, "sources": [{"id": r.chunk.doc_id, "score": round(r.score, 3)} for r in ctx],
                "disclaimer": DISCLAIMER, "requires_human_validation": True}
