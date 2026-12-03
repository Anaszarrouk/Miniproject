# SmartHealth 2026 — Architecture logicielle & implémentation de référence

Projet du module **Architectures Modernes : des fondations aux tendances** : conception d'une plateforme de télé-médecine connectée (patients, praticiens, IoT, assistant IA) passant de 1 000 à 1 000 000+ d'utilisateurs sous RGPD / NIS2 / HDS.

## Livrables

| Livrable | Fichier |
|---|---|
| Rapport PDF (8 pages avec page de garde, captures incluses) | [`deliverables/Rapport_SmartHealth2026.pdf`](deliverables/Rapport_SmartHealth2026.pdf) |
| Présentation (20 diapositives) | [`deliverables/Presentation_SmartHealth2026.pptx`](deliverables/Presentation_SmartHealth2026.pptx) · [`.pdf`](deliverables/Presentation_SmartHealth2026.pdf) |
| Source du rapport · version détaillée | [`RAPPORT.md`](docs/rapport/RAPPORT.md) · [`RAPPORT_complet.md`](docs/rapport/RAPPORT_complet.md) (le `.docx` du dossier correspond à la version détaillée) |
| Schémas, captures, graphiques | [`docs/images/`](docs/images) |
| Données de mesure | [`docs/data/`](docs/data) |

## Ce que couvre le projet

| Phase | Sujet | Où |
|---|---|---|
| 1 | 3 BF, 5 BNF, scénario de qualité à 6 éléments, grille d'arbitrage, **hexagonale** | rapport §2 · `smarthealth/consultations/` |
| 2 | **Monolithe modulaire** vs micro-services, **EDA** (retries, DLQ, idempotence), **CQRS** (vue dénormalisée, rebuild) | rapport §3 · `shared/events.py`, `cqrs/` |
| 3 | **RAG + MCP**, **Zero-Trust** (ABAC, MFA, AES-GCM, audit), **OpenTelemetry**, **FinOps/Green IT** | rapport §4 · `ai/`, `shared/security.py`, `shared/observability.py`, `scripts/finops_model.py` |

![Architecture globale](docs/images/diag_architecture_globale.png)

## Lancer avec Docker (recommandé)

```bash
docker compose up --build          # console + API : http://localhost:8000
docker compose --profile test run --rm tests   # 30 tests dans un conteneur
```

Sans compose : `docker build -t smarthealth . && docker run -p 8000:8000 smarthealth`.
Le conteneur tourne en utilisateur non-root, système de fichiers en lecture seule, sans capabilities Linux, avec healthcheck.
Derrière un proxy TLS d'entreprise : `docker build --secret id=cabundle,src=/chemin/ca.pem .`.
Le secret JWT par défaut est une valeur de **démonstration** : définir `SMARTHEALTH_JWT_SECRET` hors démo.

## Lancer sans Docker

```bash
pip install -r requirements.txt
pytest -v                          # 30 tests
uvicorn smarthealth.app:app        # console de démonstration : http://localhost:8000
```

Mesures reproductibles : `python3 scripts/bench_cqrs.py`, `PYTHONPATH=. python3 scripts/bench_api.py`, `python3 scripts/sim_eda_vs_sync.py`, `python3 scripts/finops_model.py`.
Régénérer les livrables : `python3 scripts/diagrams.py && node scripts/svg2png.js`, `python3 scripts/charts.py`, `node scripts/screenshots.js`, `bash scripts/build_report.sh`, `python3 scripts/build_pptx.py`.

## Résultats et limites (résumé honnête)

- EDA vs REST synchrone, service de notification en panne 2 % du temps (**simulation**) : succès 100 % vs 98,03 %, p99 62 ms vs 2 043 ms.
- CQRS : **pas de gain de vitesse** mesuré à 400 000 lignes avec des index corrects — sa justification est l'isolation de charge.
- FinOps : modèle **à hypothèses illustratives** (−67 % de coût estimé à 1 M d'utilisateurs).
- **Non démontré** : le scénario de performance à 5 000 req/s (pas de test de charge sur infrastructure cible), bus durable (outbox/Kafka), vrai LLM, TLS/KMS, certification HDS. Les protocoles médicaux de la démo sont **fictifs**.

Détails et perspectives : rapport §8.
