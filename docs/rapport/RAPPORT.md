# Résumé exécutif {.first}

SmartHealth déploie une plateforme de télé-médecine (patients, praticiens, capteurs IoT, assistant IA de pré-diagnostic) qui doit passer de **1 000 à plus de 1 000 000 d'utilisateurs actifs** sous **RGPD, NIS2 et HDS**. **Recommandation :** démarrer en **monolithe modulaire** à frontières étanches dont le cœur « Consultations » est **hexagonal** ; isoler dès le départ **uniquement** l'analyse d'images médicales (charge GPU atypique) ; intégrer les modules par **événements** ; adopter le schéma **CQRS** pour l'historique ; exposer les dossiers aux agents IA via **MCP** derrière un **RAG** à garde-fous ; appliquer le **Zero-Trust** à chaque appel ; instrumenter en **OpenTelemetry** avec suivi **FinOps/Green IT**.

<div class="kpis">
<div class="kpi g"><b>100 %</b><span>de validations réussies en EDA contre 98,03 % en REST synchrone, panne de notification (simulation)</span></div>
<div class="kpi g"><b>p99 62 ms</b><span>contre 2 043 ms en synchrone sous panne partielle</span></div>
<div class="kpi"><b>5,7 ms</b><span>p95 de l'API au niveau composant (local, sans réseau)</span></div>
<div class="kpi r"><b>−67 %</b><span>coût cloud estimé à 1 M d'utilisateurs (hypothèses FinOps)</span></div></div>

**Réalisé** (dépôt GitHub `Anaszarrouk/Miniproject`) : implémentation de référence exécutable (≈ 1 100 lignes Python, **30 tests qui passent**, image Docker), console de démonstration, mesures reproductibles, schémas, rapport et présentation. **Non démontré** : le scénario à 5 000 req/s (pas de test de charge sur infrastructure cible) ; les chiffres EDA et FinOps sont des **simulations à hypothèses explicites** (limites en §6).

# 1. Phase 1 — Exigences et arbitrages

**Besoins fonctionnels prioritaires.** **BF1** planifier, valider, annuler des consultations (créneau futur, pas de double réservation, validation par le praticien assigné) ; **BF2** ingérer l'IoT temps réel et alerter le praticien ; **BF3** assistant IA d'orientation s'appuyant sur le dossier et des protocoles cités, avec validation humaine.

| BNF | Attribut | Exigence mesurable |
|---|---|---|
| BNF1 | Performance / scalabilité | p95 < 300 ms à 5 000 req/s ; de 1 k à 1 M d'utilisateurs sans refonte |
| BNF2 | Disponibilité / résilience | 99,95 % ; la panne d'un service secondaire (notification) ne bloque pas le parcours |
| BNF3 | Sécurité / conformité | Zero-Trust, MFA sur actions sensibles, chiffrement transit + repos, audit complet |
| BNF4 | Évolutivité | Domaine testable sans infrastructure ; ajout d'un consommateur sans toucher l'émetteur |
| BNF5 | Observabilité / FinOps | Traçabilité bout en bout ; coût et carbone par utilisateur suivis |

**Scénario de qualité (performance sous charge).**

| Source | Stimulus | Environnement | Artefact | Réponse | Mesure |
|---|---|---|---|---|---|
| 1 M d'utilisateurs actifs (web/mobile) | Pic de 5 000 req/s (historique + planification), ×6 la moyenne | Heures de pointe, autoscaling actif, un service secondaire dégradé | Passerelle API + module Consultations + modèle de lecture | Instances autoscalées ; effets de bord traités en asynchrone | p95 ≤ 300 ms, erreurs ≤ 0,1 %, dispo ≥ 99,95 % |

*Preuve disponible :* p95 de 5,7 ms (commande) et 5,6 ms (requête) au niveau composant, en local sans réseau ; la validation à 5 000 req/s reste à réaliser (k6/Gatling).

**Grille d'arbitrage.** Une décision est *globale* si elle est difficile à inverser, traverse plusieurs modules et conditionne un attribut de qualité ; le format des identifiants, l'ORM ou la bibliothèque de sérialisation relèvent du *design local*.

| Choix | Portée | Coût de changement | Impact sur les BNF | Parties prenantes |
|---|---|---|---|---|
| A. Monolithe modulaire (vs micro-services d'emblée) | Globale | Moyen (extraction possible, fusion coûteuse) | BNF4 ↑↑, coût ↑ | Dev, Ops, direction |
| B. Intégration par événements (EDA) | Globale | Fort (style d'intégration) | BNF2 ↑↑, BNF1 ↑ ; débogage ↓ | Dev, SRE, produit |
| C. Zero-Trust + IAM central | Globale | Fort (identité partout) | BNF3 ↑↑↑ ; latence marginale | RSSI, DPO, juridique, praticiens |

**Conception hexagonale — Gestion des Consultations.** *Domaine pur* (`consultations/domain`) : entité `Consultation` (états REQUESTED → VALIDATED/CANCELLED), objet valeur `TimeSlot` (15–60 min), règles (créneau futur, praticien jamais double-réservé, seul le praticien assigné valide, annulation ≥ 2 h avant), événements de domaine. *Ports* entrants (cas d'usage) et sortants (dépôt, notification, horloge, bus) ; *adaptateurs* REST + Zero-Trust, SQLite, SMTP/SMS simulé. **Preuve :** les tests exécutent le domaine avec un dépôt en mémoire et une horloge fixe, sans base ni réseau.

![Architecture hexagonale du sous-système Consultations](../images/diag_hexagonale.png){.w80}

# 2. Phase 2 — Distribution, découplage, CQRS

**Monolithe modulaire d'abord.** (1) À 1 000 utilisateurs, les frontières métier ne sont pas stabilisées : déplacer une frontière dans un monolithe est un refactoring, entre micro-services c'est une migration réseau. (2) Un déploiement, des transactions locales, une pile d'observabilité : coût d'exploitation minimal pour une petite équipe. (3) Appels in-process entre modules couplés. (4) Réversibilité : façades de modules, communication par événements, aucun accès croisé aux tables permettent l'**extraction** ultérieure. **Isolé dès le départ : l'analyse d'images** — GPU, calcul de plusieurs secondes, rafales, cycle de vie ML propre, scale-to-zero, isolation des données d'imagerie ; invoquée par événement `ImageAnalysisRequested`. **Critères de bascule :** charge ou rythme de livraison divergents, équipe autonome, isolation de conformité, contention de déploiement mesurée.

![Architecture globale : monolithe modulaire + services périphériques](../images/diag_architecture_globale.png){.w95}

**Événementiel vs synchrone.** Le praticien valide → `ConsultationValidated` est publié → notification, projecteur CQRS et agenda réagissent indépendamment.

| Critère | REST/gRPC synchrone | Événementiel |
|---|---|---|
| Couplage temporel | Fort : tous les services disponibles *en même temps* | Faible : le consommateur rattrape après une panne |
| Résilience | Cascade de pannes, timeouts, rollback | Isolation, retries ×3, **DLQ**, consommateurs idempotents |
| Latence perçue | Somme des maillons | Cœur + publication |
| Cohérence | Immédiate | **À terme** (à assumer côté UX) |

![Validation de consultation : REST synchrone vs événementiel](../images/diag_eda_vs_sync.png){.w90}

::: pair
![Simulation Monte-Carlo, 100 000 requêtes](../images/chart_eda_vs_sync.png)

**Lecture.** Notification indisponible 2 % du temps, timeout client 2 s : le synchrone échoue pour 1,97 % des validations (p99 = 2 043 ms) ; l'événementiel répond toujours (p99 = 62 ms) et rejoue 1 966 notifications. *Limite :* simulation en temps virtuel à hypothèses explicites (`scripts/sim_eda_vs_sync.py`) ; elle illustre le mécanisme, elle ne remplace pas une mesure en production. Testé dans le code : panne du notifieur → validation 200, échec ×3 puis DLQ ; reprise → livraison ; doublon → traitement unique.
:::

**CQRS.** Écriture : agrégat `Consultation` → base normalisée ACID (source de vérité). Lecture : vue dénormalisée `history_view`, alimentée par un projecteur abonné aux événements (**cohérence à terme** démontrée par test ; vue **reconstructible** depuis le journal d'événements).

![Schéma CQRS](../images/diag_cqrs.png){.w85}

::: pair
![Benchmark CQRS, 400 000 lignes, SQLite](../images/chart_cqrs_bench.png)

**Mesure honnête.** Avec des index adaptés sur les deux modèles, les trois requêtes (historique, recherche texte, transverse) restent sous 0,13 ms (p95) : CQRS **n'apporte pas de gain de vitesse décisif** à cette échelle (sans index adapté, la requête transverse atteignait 64 ms : un faux gain). Sa justification est ailleurs : **isoler la charge de lecture**, la mettre à l'échelle séparément (réplicas, Elasticsearch), servir plusieurs vues. Décision : schéma CQRS dès le départ, **stockage de lecture séparé seulement quand les mesures l'exigent**.
:::

# 3. Phase 3 — IA agentique, Zero-Trust, FinOps

**RAG + MCP.** Pipeline : ingestion → chunking → indexation (TF-IDF en démo, embeddings en production) → top-k → prompt avec citations → génération (port `Generator`) → garde-fous (anonymisation, « pas un diagnostic », validation humaine). **MCP :** l'agent découvre les outils (`tools/list`) et les appelle (`tools/call`, JSON-RPC 2.0) sans connaître les API de dossiers ; remplacer SQL par REST ou gRPC ne modifie pas l'agent. Chaque appel est **réautorisé** avec l'identité propre de l'agent (portée `record:read`, moindre privilège) et audité. *Testé :* agent sans portée refusé (−32001), outil inconnu (−32601), protocole `PROTO-CARDIO-01` retrouvé en tête, allergie du dossier signalée. *Les protocoles de la démo sont fictifs ; MCP est une implémentation pédagogique.*

![Pipeline RAG et protocole MCP](../images/diag_rag_mcp.png){.w90}

**Zero-Trust.** Jamais de confiance implicite liée au réseau : jetons courts signés (rôle, MFA, posture de l'appareil, portées) ; moteur **ABAC deny-by-default** (rôle × action × appartenance) évalué à chaque requête ; **AES-256-GCM** au repos sur les champs sensibles (AAD = identifiant patient) ; journal d'audit des décisions **ALLOW et DENY**. *Testé :* jeton falsifié ou expiré → 401 ; patient lisant un autre patient, praticien sur appareil non conforme, action sensible sans MFA → 403. *Limites :* secret de démonstration, TLS/mTLS et KMS relèvent de l'infrastructure.

![Architecture Zero-Trust](../images/diag_zero_trust.png){.w85}

**Observabilité et FinOps/Green IT.** Les trois piliers **OpenTelemetry** sont instrumentés : traces sur chaque cas d'usage et appel MCP, métriques Prometheus (`/metrics`), logs JSON corrélés par `trace_id`. SLO proposés : disponibilité 99,95 %, p95 < 300 ms, retard de projection < 5 s, DLQ = 0.

::: pair
![Coût et carbone, naïf vs optimisé (modèle à hypothèses)](../images/chart_finops.png)

À 1 M d'utilisateurs : ≈ 15,6 k$ → 5,1 k$ par mois (−67 %), 191 → 10,8 kg CO₂e. Leviers : autoscaling, capacité spot/ARM, cache, stockage froid (80 %), **GPU serverless à l'usage**, région bas-carbone, étiquetage des coûts par module, KPI « coût par utilisateur actif ». *Lecture prudente :* hypothèses illustratives ; à petite échelle, l'économie est dominée par l'hypothèse « GPU dédié 24/7 » de la variante naïve, et le gain carbone combine moins de ressources et une région à 80 au lieu de 380 g/kWh.
:::

# 4. Démonstration (captures de la console)

La console exécute des **appels réels** à l'API (jetons signés, politique Zero-Trust, bus d'événements). `docker compose up --build` la lance sur `http://localhost:8000`.

::: shots
![① Commande acceptée, événement en attente, vue de lecture encore vide (cohérence à terme)](../images/shot_02_commande_modele_lecture_vide.png)

![② Après drainage du bus, la vue CQRS dénormalisée est à jour](../images/shot_03_projection_cqrs.png)

![③ Notification en panne : validation 200, événement en DLQ](../images/shot_04_resilience_dlq.png)

![④ Refus Zero-Trust (HTTP 403) et journal d'audit](../images/shot_05_zero_trust_refus.png)

![⑤ Scénario complet : IoT, assistant IA (MCP + RAG), traces, métriques](../images/shot_06_scenario_complet.png)

![⑥ Suite de 30 tests, tous au vert](../images/shot_07_tests_pytest.png)
:::

# 5. Validation

| Exigence | Preuve exécutable |
|---|---|
| BF1 Consultations | `test_domain.py`, `test_api_flow.py` |
| BF2 IoT temps réel | `test_iot_alert_flow` |
| BF3 Assistant IA | `test_rag_*`, `test_mcp_*`, `test_agent_without_scope_is_refused` |
| BNF2 Résilience | `test_eda_resilience.py` (panne, retry, idempotence) |
| BNF3 Sécurité | `test_security_ai.py` (401/403, MFA, appareil, audit, AES-GCM) |
| BNF5 Observabilité | `/traces`, `/metrics`, `/audit` |
| BNF1 Performance | Mesures locales : commande p95 5,73 ms, requête p95 5,57 ms, bus ≈ 111 000 événements/s |

**Risques et mesures :** cohérence à terme mal comprise → UX explicite ; dérive du monolithe → règles de dépendance en CI et ADR ; hallucination de l'IA → citations, validation humaine, jeton scopé ; fuite de données → Zero-Trust, chiffrement, audit, hébergement HDS ; dérive des coûts → budgets par module ; doublons d'événements → idempotence + DLQ supervisée.

# 6. Limites, perspectives et conclusion

**Non démontré :** scénario à 1 M d'utilisateurs (pas de test de charge sur infrastructure cible) ; bus **en mémoire** (en production : Kafka/NATS/SQS derrière le même port, avec *outbox pattern*, non implémenté) ; RAG TF-IDF sur protocoles fictifs, aucun LLM appelé ; secret de démonstration, ni TLS/KMS ni certification HDS ; seuils IoT illustratifs, non cliniques. **Perspectives :** outbox + Kafka, PostgreSQL + réplicas, Elasticsearch, embeddings + base vectorielle, SDK MCP officiel + OAuth 2.1, exporteur OTLP + tableaux de bord SLO, tests k6, tests d'architecture automatisés.

**Conclusion.** L'architecture proposée **minimise le risque au démarrage** (monolithe modulaire, un seul déploiement) tout en **préservant les options d'évolution** (ports, frontières étanches, événements) pour absorber la croissance ×1000. Deux enseignements d'arbitrage : le **découplage événementiel** apporte un gain de résilience net, alors que **CQRS ne se justifie pas par la vitesse** mais par l'isolation de charge — il se déploie progressivement. Enfin, l'IA agentique n'est acceptable en santé que **cadrée** : moindre privilège via MCP, sources citées, validation humaine, audit complet.

*Reproduire :* `docker compose up --build` · `pytest -v` · `python3 scripts/bench_cqrs.py` · `PYTHONPATH=. python3 scripts/bench_api.py` · `python3 scripts/sim_eda_vs_sync.py` · `python3 scripts/finops_model.py`. Version détaillée du rapport : `docs/rapport/RAPPORT_complet.md`.
