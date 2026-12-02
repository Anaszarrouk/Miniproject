---
title: "SmartHealth 2026 — Dossier d'architecture logicielle"
subtitle: "Conception, implémentation de référence et validation — Module « Architectures Modernes : des fondations aux tendances »"
date: "2 décembre 2026"
lang: fr-FR
---

# Résumé exécutif

SmartHealth déploie une plateforme de télé-médecine connectée (patients, praticiens, capteurs IoT, assistant IA de pré-diagnostic) qui doit passer de **1 000 à plus de 1 000 000 d'utilisateurs actifs** sous les contraintes **RGPD, NIS2 et HDS**.

**Recommandation.** Démarrer en **monolithe modulaire** à frontières étanches, dont le cœur « Consultations » est en **architecture hexagonale** ; isoler **dès le départ uniquement** l'analyse d'images médicales (charge GPU atypique) en micro-service/serverless ; intégrer les modules par un **bus d'événements** ; introduire **CQRS** pour l'historique ; exposer les données aux agents IA via **MCP** derrière un **RAG** garde-foué ; appliquer le **Zero-Trust** à chaque appel ; instrumenter en **OpenTelemetry** avec un suivi **FinOps/Green IT**.

**Ce qui a été réalisé** (dépôt GitHub, dossier `smarthealth/`) : une implémentation de référence exécutable de ces choix (≈ 1 100 lignes Python, **30 tests automatisés qui passent**), une console de démonstration, des mesures reproductibles (`scripts/`), 6 schémas d'architecture, ce rapport et une présentation.

**Résultats clés (mesurés ou simulés, voir §8 pour les limites) :**

| Constat | Valeur |
|---|---|
| Validation de consultation quand le service de notification est en panne 2 % du temps — REST synchrone vs EDA (simulation, 100 000 requêtes) | succès **98,03 %** vs **100 %** ; p99 **2 043 ms** vs **62 ms** |
| Latence p95 de l'API en local (commande / requête) | **5,7 ms / 5,6 ms** |
| Débit de consommation du bus en mémoire | ≈ **111 000 événements/s** |
| Gain CQRS sur l'historique d'un patient (400 000 lignes, index corrects) | **aucun gain significatif** : décision à justifier par l'isolation de charge, pas par la vitesse seule |
| Coût cloud estimé à 1 M d'utilisateurs, naïf vs optimisé FinOps (hypothèses) | ≈ **15,6 k$ → 5,1 k$ / mois** (−67 %) |

# 1. Contexte et enjeux métier

La plateforme interconnecte trois populations : **patients**, **praticiens** et **équipements IoT** (capteurs cardiaques et glycémiques en temps réel), et fournit un **assistant IA** d'aide à l'orientation fondé sur l'analyse de dossiers et de règles médicales.

Trois forces structurent l'architecture :

1. **Montée en charge ×1000** en peu de temps : l'architecture doit être économe au départ et extensible ensuite.
2. **Données de santé** : confidentialité, intégrité, traçabilité, hébergement HDS — la sécurité n'est pas un module, c'est une propriété transverse.
3. **IA agentique** : un composant non déterministe accède à des données sensibles — il faut le contenir (moindre privilège, citations, validation humaine).

# 2. Phase 1 — Analyse des exigences

## 2.1 Besoins fonctionnels prioritaires (BF)

| ID | Besoin | Justification de priorité |
|---|---|---|
| **BF1** | Planifier, valider et annuler des **consultations** de télé-médecine (règles : créneau futur, pas de double réservation, validation par le praticien assigné). | Cœur de valeur, flux le plus fréquent. |
| **BF2** | **Ingérer les mesures IoT** en temps réel et lever des **alertes** vers le praticien en cas de seuil franchi. | Valeur clinique, contrainte temps réel. |
| **BF3** | Fournir un **assistant IA d'aide à l'orientation** s'appuyant sur le dossier du patient et des protocoles cités, avec validation humaine. | Différenciation produit, risque maximal à maîtriser. |

## 2.2 Besoins non fonctionnels / attributs de qualité (BNF)

| ID | Attribut | Exigence mesurable |
|---|---|---|
| **BNF1** | Performance & scalabilité | p95 < 300 ms en lecture/écriture à 5 000 req/s ; montée de 1 k à 1 M d'utilisateurs sans refonte. |
| **BNF2** | Disponibilité & résilience | 99,95 % ; la panne d'un service secondaire (notification) ne bloque pas le parcours de consultation. |
| **BNF3** | Sécurité & conformité | Zero-Trust, MFA pour actions sensibles, chiffrement en transit et au repos, audit complet (RGPD, NIS2, HDS). |
| **BNF4** | Évolutivité / maintenabilité | Domaine testable sans infrastructure ; ajout d'un consommateur sans modifier l'émetteur ; frontières de modules vérifiables. |
| **BNF5** | Observabilité & efficience (FinOps/Green) | Traçabilité bout en bout (OpenTelemetry) ; coût et carbone par utilisateur suivis et décroissants avec l'échelle. |

## 2.3 Scénario de qualité mesurable (performance sous charge)

| Élément | Valeur |
|---|---|
| **Source** | 1 000 000 d'utilisateurs actifs (patients et praticiens) via applications web/mobile |
| **Stimulus** | Pic de 5 000 requêtes/s (consultation d'historique et planification), x6 la charge moyenne |
| **Environnement** | Exploitation normale, heures de pointe (8 h–10 h), autoscaling actif, un service secondaire dégradé |
| **Artefact** | Passerelle API + module Consultations + modèle de lecture CQRS |
| **Réponse** | Les requêtes sont servies par des instances autoscalées ; les effets de bord (notifications, projections) sont traités de façon asynchrone |
| **Mesure** | p95 ≤ 300 ms, taux d'erreur ≤ 0,1 %, disponibilité ≥ 99,95 % sur la fenêtre de pic |

*Éléments de preuve disponibles* : à l'échelle du composant, l'API de référence répond avec un p95 de **5,7 ms** (commande) et **5,6 ms** (requête) en local sans réseau (§7.3) ; la marge de 50× vers le budget de 300 ms est destinée à absorber réseau, TLS, gateway et charge concurrente. La validation à 5 000 req/s demande un test de charge sur l'infrastructure cible (k6/Gatling) — non réalisé ici, voir §8.

## 2.4 Grille d'arbitrage architectural

**Décision d'architecture globale vs design local.** Une décision relève de l'architecture globale si elle est *difficile à inverser*, *traverse plusieurs modules/équipes* et *conditionne un attribut de qualité*. Le nom d'une classe, l'algorithme de tri d'une liste ou la bibliothèque de validation sont du design local ; le style de découpage, le mode d'intégration, le modèle de données partagé et le modèle de sécurité sont globaux.

Grille des quatre critères appliquée à trois choix majeurs (échelle : faible / moyen / fort) :

| Choix | Portée | Coût de changement | Impact sur les BNF | Parties prenantes |
|---|---|---|---|---|
| **A. Monolithe modulaire** (vs micro-services d'emblée) | Globale — tout le système | **Moyen** : modules étanches permettent l'extraction ultérieure ; l'inverse (fusion) est coûteux | BNF4 ↑↑, BNF5 ↑ (coût), BNF1 → (scalabilité horizontale suffisante au départ) | Équipe dev (petite), Ops, direction (budget) |
| **B. Intégration par événements (EDA)** | Globale — tous les modules | **Fort** : changer de style d'intégration après coup est une réécriture | BNF2 ↑↑, BNF1 ↑, BNF4 ↑ ; complexité de debug ↓ | Dev, Ops/SRE, produit (cohérence à terme visible) |
| **C. Zero-Trust avec IAM centralisé** | Globale — transverse | **Fort** : l'identité traverse chaque API | BNF3 ↑↑↑ ; latence marginale ↓ ; BNF1 → | RSSI, DPO, juridique (HDS), dev, praticiens (MFA) |

Choix volontairement classés « locaux » : format interne des identifiants, bibliothèque de sérialisation, ORM — réversibles en quelques jours, sans effet transverse.

## 2.5 Conception hexagonale du sous-système « Gestion des Consultations »

![Architecture hexagonale (Clean Architecture) du sous-système Consultations](../images/diag_hexagonale.png){width=100%}

**Domaine métier** (`smarthealth/consultations/domain/model.py`, sans aucune dépendance technique) :

- **Entité racine** : `Consultation` (machine à états `REQUESTED → VALIDATED | CANCELLED | COMPLETED`).
- **Objets valeurs** : `TimeSlot` (immuable, durée bornée 15–60 min, test de chevauchement), identifiants.
- **Règles métier** : créneau dans le futur ; motif obligatoire ; un praticien n'est jamais double-réservé ; seul le praticien assigné valide ; annulation au moins 2 h avant ; transitions d'état contrôlées.
- **Événements de domaine** : `ConsultationRequested`, `ConsultationValidated`, `ConsultationCancelled`.

**Ports** (`ports/ports.py`) : *entrants* `ConsultationUseCases` (schedule, validate, cancel) ; *sortants* `ConsultationRepository`, `NotificationPort`, `Clock`, `EventBus`.

**Adaptateurs** : *entrant* API REST FastAPI (`adapters/inbound.py`) qui traduit HTTP → cas d'usage et applique la politique Zero-Trust ; *sortants* dépôt SQLite (puis PostgreSQL), dépôt en mémoire pour les tests, client SMTP/SMS simulé, horloge.

**Preuve que l'hexagone fonctionne** : les 30 tests exécutent le domaine avec un dépôt en mémoire et une horloge fixe, sans base ni réseau ; le même service est ensuite branché sur SQLite en production sans modification.

# 3. Phase 2 — Distribution, découplage et CQRS

## 3.1 Monolithe modulaire d'abord, micro-service ensuite

**Pourquoi démarrer en monolithe modulaire.**

1. **Équipe et connaissance du domaine** : à 1 000 utilisateurs, les frontières métier ne sont pas encore stabilisées. Les figer en micro-services (réseau, contrats versionnés) rend chaque erreur de découpage coûteuse ; dans un monolithe, un déplacement de frontière est un refactoring.
2. **Coût opérationnel** : un déploiement, une pile d'observabilité, des transactions locales — par opposition à N pipelines, un service mesh, des transactions distribuées et du débogage réseau.
3. **Performance** : appels in-process (ns) au lieu de réseau (ms) entre modules fortement liés.
4. **Réversibilité** : des frontières étanches (modules à façade explicite, communication par événements ou interfaces, pas d'accès croisé aux tables) permettent d'**extraire** un module plus tard sans réécriture.

**Ce qui est isolé dès le départ : l'analyse d'images médicales.** Elle diffère par la nature de sa charge (GPU, secondes de calcul, pics en rafale), son cycle de vie (modèles ML mis à jour à un rythme propre), son profil de coût (scale-to-zero possible) et son risque (isolation des données d'imagerie). Elle est invoquée par événement (`ImageAnalysisRequested`) : fonction serverless ou micro-service dédié, facturé à l'usage.

![Architecture globale](../images/diag_architecture_globale.png){width=100%}

**Critères de bascule vers des micro-services** (déclencheurs mesurables) : un module dont la charge ou le rythme de livraison diverge durablement du reste ; une équipe autonome dédiée ; un besoin d'isolation de sécurité ou de conformité ; un point de contention de déploiement mesuré. Sans ces signaux, rester monolithe.

## 3.2 Architecture événementielle (EDA)

![Validation de consultation : REST synchrone vs événementiel](../images/diag_eda_vs_sync.png){width=100%}

Flux de validation : le praticien valide → le service Consultations persiste puis publie `ConsultationValidated` sur le bus → les consommateurs (notification SMS/email, projecteur CQRS, agenda) réagissent indépendamment.

| Critère | REST/gRPC synchrone | Événementiel |
|---|---|---|
| Couplage temporel | Fort : tous les services doivent être disponibles *en même temps* | Faible : le consommateur peut être indisponible, il rattrape ensuite |
| Résilience | Panne en cascade, timeouts, rollback | Isolation de panne, retries, **DLQ** |
| Latence perçue | Somme des maillons | Latence du seul cœur + publication |
| Évolutivité | Ajouter un consommateur modifie l'émetteur | Ajout sans toucher l'émetteur |
| Cohérence | Immédiate | **À terme** (à assumer côté UX) |
| Complexité | Simple à raisonner | Idempotence, ordonnancement, observabilité des flux |

**Implémentation** (`smarthealth/shared/events.py`) : file d'attente, livraison *at-least-once*, retries (3 tentatives), **Dead Letter Queue**, **consommateurs idempotents**. Testé : panne du notifieur → la validation répond 200, l'événement échoue 3 fois puis part en DLQ ; reprise du service → livraison au retry ; livraison en double → traitement unique.

![Comparaison EDA / synchrone (simulation Monte-Carlo, 100 000 requêtes)](../images/chart_eda_vs_sync.png){width=95%}

*Lecture* : avec un service de notification indisponible 2 % du temps et un timeout client de 2 s, le mode synchrone échoue pour 1,97 % des validations et son p99 explose (2 043 ms) ; le mode événementiel répond toujours (p99 62 ms) et rejoue 1 966 notifications. **Limite honnête** : c'est une simulation en temps virtuel avec hypothèses explicites (`scripts/sim_eda_vs_sync.py`), qui illustre le mécanisme ; elle ne remplace pas une mesure sur l'infrastructure réelle.

## 3.3 Pattern CQRS

![Schéma CQRS](../images/diag_cqrs.png){width=100%}

- **Écriture** : API de commandes → agrégat `Consultation` (règles métier) → base **normalisée, transactionnelle** (source de vérité).
- **Lecture** : base **dénormalisée** `history_view` (nom du patient, du praticien, spécialité, motif, statut, texte de recherche, index `(patient, date)`), alimentée par un **projecteur** abonné aux événements ; la requête n'a ni jointure ni règle métier.
- **Cohérence à terme** démontrée par test : juste après la commande, la vue est vide ; après `drain()`, elle est à jour. La vue est **reconstructible** depuis le journal d'événements (`rebuild`, testé).

**Résultat de mesure — et nuance d'arbitrage.** Sur 400 000 consultations (SQLite, mesure réelle) :

| Requête (p95) | Modèle d'écriture + jointures | Modèle de lecture CQRS |
|---|---|---|
| Historique d'un patient | 0,068 ms | 0,070 ms |
| Recherche texte dans l'historique | 0,078 ms | 0,063 ms |
| Requête transverse (spécialité + motif + période) | 0,125 ms *(64 ms sans index adapté)* | 0,078 ms |

![Benchmark CQRS](../images/chart_cqrs_bench.png){width=75%}

**Conclusion honnête** : avec des index bien choisis, le modèle normalisé est aussi rapide à cette échelle ; CQRS **n'apporte pas de gain de vitesse décisif ici**. Sa justification est ailleurs : (1) **isoler la charge de lecture** (typiquement majoritaire) pour qu'elle ne dégrade jamais l'écriture ; (2) **mettre à l'échelle séparément** et choisir une technologie adaptée (réplicas, Elasticsearch pour le plein texte) ; (3) servir des **vues multiples** sans toucher au modèle métier. Recommandation : le *schéma* CQRS est en place dès le départ (coût faible), mais le **stockage de lecture séparé** n'est déployé que lorsque les mesures de charge l'exigent — c'est exactement le type d'arbitrage que la grille du §2.4 demande.

# 4. Phase 3 — IA agentique, Zero-Trust, FinOps

## 4.1 Architecture AI-Ready : pipeline RAG et protocole MCP

![Pipeline RAG et protocole MCP](../images/diag_rag_mcp.png){width=100%}

**Pipeline RAG** (`smarthealth/ai/rag.py`) : 1) **ingestion** de protocoles ; 2) **chunking** avec métadonnées (identifiant de source) ; 3) **indexation** (TF-IDF dans la démo, remplaçable par des embeddings + base vectorielle sans changer l'interface) ; 4) **récupération** top-k avec score ; 5) **assemblage du prompt** avec contexte cité ; 6) **génération** via un port `Generator` (générateur extractif déterministe en test, adaptateur LLM en production) ; 7) **garde-fous** : anonymisation des identifiants en entrée, mention « ce n'est PAS un diagnostic », validation humaine obligatoire, sources citées.

**Rôle de MCP** (`smarthealth/ai/mcp.py`) : l'agent de pré-diagnostic ne connaît pas les API de dossiers ; il **découvre** les outils par `tools/list` et les **invoque** par `tools/call` (JSON-RPC 2.0). Ajouter, retirer ou remplacer une API (SQL, REST, gRPC) revient à modifier le serveur MCP, pas l'agent : **pas de couplage rigide**. Chaque appel d'outil est **réautorisé** (Zero-Trust) avec l'identité propre de l'agent (portée `record:read`, moindre privilège) et audité.

Vérifié par tests : un agent sans portée est refusé (code JSON-RPC −32001) ; un outil inconnu renvoie −32601 ; la question « douleur thoracique avec essoufflement » retrouve le protocole `PROTO-CARDIO-01` en tête et l'allergie à la pénicilline du dossier est signalée.

> *Avertissement.* Les protocoles de la base de connaissances sont des **données pédagogiques fictives**, pas des recommandations médicales. L'implémentation MCP reproduit la forme du protocole à des fins d'enseignement ; en production on utilise le SDK MCP officiel sur transport HTTP + OAuth 2.1.

## 4.2 Sécurité Zero-Trust

![Architecture Zero-Trust](../images/diag_zero_trust.png){width=100%}

Principe : **jamais de confiance implicite liée au réseau**, vérification explicite à chaque requête (`smarthealth/shared/security.py`).

| Pilier | Mise en œuvre | Preuve |
|---|---|---|
| **Identité (IAM)** | Jetons signés, courts (15 min), claims : rôle, MFA, appareil, portées | jeton falsifié ou expiré → 401 |
| **Politiques dynamiques (ABAC)** | Moteur *deny-by-default* : rôle × action × appartenance × MFA × posture de l'appareil | patient lisant un autre patient → 403 ; praticien sur appareil non conforme → 403 ; action sensible sans MFA → 403 |
| **Moindre privilège** | Rôles dédiés (`iot_device` ne peut qu'ingérer), jeton d'agent IA scopé | agent sans portée refusé |
| **Chiffrement bout-en-bout** | TLS 1.3/mTLS en transit (infrastructure) ; **AES-256-GCM** au repos sur les champs sensibles, contexte authentifié (AAD = identifiant patient) | donnée stockée illisible ; déchiffrement avec un autre contexte rejeté |
| **Traçabilité** | Journal d'audit de toutes les décisions (ALLOW **et** DENY) | refus visibles dans l'audit, lisible par le rôle admin seul |

**Limites assumées** : secret HS256 de démonstration (production : OIDC, clés asymétriques, rotation, KMS/HSM) ; le chiffrement TLS/mTLS relève de l'infrastructure et n'est pas simulé.

## 4.3 Observabilité

Les trois piliers **OpenTelemetry** sont instrumentés (`smarthealth/shared/observability.py`) :

- **Traces** : spans OpenTelemetry sur chaque cas d'usage, l'ingestion IoT, l'agent et chaque appel d'outil MCP (exporteur en mémoire dans la démo, OTLP en production) ;
- **Métriques** : compteurs et durées au format Prometheus (`/metrics`) — requêtes, refus de politique, appels MCP, lectures IoT ;
- **Logs** : JSON structuré, corrélé à la trace par `trace_id`.

SLI/SLO proposés : disponibilité 99,95 %, p95 < 300 ms, retard de projection CQRS < 5 s, profondeur de DLQ = 0, taux de refus Zero-Trust (détection d'anomalies).

## 4.4 FinOps et Green IT

Modèle d'estimation (`scripts/finops_model.py`) — **hypothèses illustratives à recalibrer sur la facture réelle** : 25 requêtes/utilisateur/jour, pic ×6, 120 req/s/vCPU, stockage 50 Mo/utilisateur, 0,15 image/utilisateur/mois à 6 s de GPU, intensité carbone 380 g/kWh (réseau standard) vs 80 g/kWh (région bas-carbone).

![Coût et carbone — architecture naïve vs optimisée](../images/chart_finops.png){width=95%}

| Utilisateurs | Coût naïf ($/mois) | Coût optimisé ($/mois) | Économie | kg CO₂e naïf | kg CO₂e optimisé |
|---|---|---|---|---|---|
| 1 000 | 948 | 35 | 96 % | 104,9 | 1,1 |
| 10 000 | 1 072 | 81 | 92 % | 104,9 | 1,1 |
| 100 000 | 2 319 | 537 | 77 % | 105,3 | 2,0 |
| 1 000 000 | 15 634 | 5 112 | 67 % | 191,0 | 10,8 |

*Lecture prudente* : l'économie à petite échelle est dominée par l'hypothèse d'un **GPU dédié 24/7** dans la variante naïve ; à 1 M d'utilisateurs l'écart de −67 % reflète les leviers d'échelle. Le gain carbone combine **moins de ressources** et une **région bas-carbone** (hypothèse 80 vs 380 g/kWh) ; sans ce second levier il serait nettement plus faible.

**Leviers retenus** : autoscaling et capacité réservée/spot, instances ARM ; cache et CDN (la lecture domine) ; stockage chaud/froid (80 % en froid) ; **GPU à l'usage** (serverless, scale-to-zero) ; rétention minimale des données ; placement dans des régions bas-carbone conformes HDS ; étiquetage des coûts par module pour un suivi du **coût par utilisateur actif** (indicateur FinOps clé).

# 5. Implémentation de référence

Structure du dépôt :

```
smarthealth/
  consultations/{domain,ports,application,adapters}   # hexagone
  cqrs/read_model.py                                  # vues dénormalisées + rebuild
  iot/ingestion.py                                    # seuils -> alertes
  ai/{rag,mcp,agent}.py                               # RAG, MCP, agent
  shared/{events,security,observability}.py           # EDA, Zero-Trust, OTel
  app.py                                              # racine de composition
  web/dashboard.html                                  # console de démonstration
tests/                                                # 30 tests
scripts/                                              # benchmarks, schémas, captures, livrables
docs/                                                 # rapport, schémas, données
```

Lancer la démonstration : `pip install -r requirements.txt && uvicorn smarthealth.app:app` puis ouvrir `http://localhost:8000`.

# 6. Démonstration : captures d'écran

La console exécute des **appels réels** à l'API (jeton signé, politique Zero-Trust, bus d'événements).

![Console au démarrage](../images/shot_01_console_initiale.png){width=100%}

**Commande puis cohérence à terme.** Après la commande « planifier », l'événement est en attente dans le bus et le modèle de lecture est encore vide (`vide — en attente de projection`) : c'est la cohérence à terme de CQRS.

![Commande acceptée, événement en attente, vue de lecture vide](../images/shot_02_commande_modele_lecture_vide.png){width=100%}

![Après drainage du bus, la vue dénormalisée est à jour](../images/shot_03_projection_cqrs.png){width=100%}

**Résilience.** Service de notification en panne : la validation répond 200, l'événement échoue trois fois puis part en Dead Letter Queue (compteur DLQ = 1).

![Panne du service de notification : validation OK, événement en DLQ](../images/shot_04_resilience_dlq.png){width=100%}

**Zero-Trust.** Un patient qui lit le dossier d'un autre patient et un praticien sur appareil non conforme sont refusés (HTTP 403) ; les décisions apparaissent dans le journal d'audit.

![Refus Zero-Trust (ABAC) et journal d'audit](../images/shot_05_zero_trust_refus.png){width=100%}

**Scénario complet** — IoT critique, assistant IA (MCP + RAG), refus, traces et métriques :

![Scénario complet de bout en bout](../images/shot_06_scenario_complet.png){width=100%}

**Tests automatisés** — 30 tests, tous au vert :

![Exécution de la suite de tests](../images/shot_07_tests_pytest.png){width=85%}

# 7. Analyse et validation

## 7.1 Traçabilité exigences → preuves

| Exigence | Mécanisme | Preuve |
|---|---|---|
| BF1 Consultations | Domaine + cas d'usage hexagonaux | `test_domain.py`, `test_api_flow.py` |
| BF2 IoT temps réel | Ingestion à seuils → événement → alerte | `test_iot_alert_flow` |
| BF3 Assistant IA | Agent + MCP + RAG + garde-fous | `test_rag_*`, `test_mcp_*` |
| BNF2 Résilience | EDA, retries, DLQ, idempotence | `test_eda_resilience.py`, capture DLQ |
| BNF3 Sécurité | Zero-Trust, AES-GCM, audit | `test_security_ai.py` |
| BNF4 Évolutivité | Ports/adaptateurs, bus | dépôt en mémoire vs SQLite |
| BNF5 Observabilité | Traces, métriques, logs | `/traces`, `/metrics`, `/audit` |
| BNF1 Performance | Mesures locales + CQRS | §7.3 ; test de charge à faire |

## 7.2 Risques et mesures

| Risque | Mesure |
|---|---|
| Cohérence à terme mal comprise par les utilisateurs | UX explicite (« en cours de mise à jour »), lecture après écriture via le modèle d'écriture si nécessaire |
| Dérive du monolithe en « grosse boule de boue » | Règles de dépendance vérifiées en CI, façades de modules, revue d'architecture, ADR |
| Hallucination / usage abusif de l'IA | RAG avec citations, validation humaine obligatoire, jeton d'agent scopé, anonymisation, journalisation |
| Fuite de données de santé | Zero-Trust, chiffrement, audit, hébergement HDS, minimisation des données |
| Dérive des coûts cloud | Budgets et alertes par module, suivi du coût par utilisateur actif |
| Perte d'événements / doublons | Livraison at-least-once + consommateurs idempotents + DLQ supervisée |

## 7.3 Mesures de performance (exécutées localement)

| Mesure (600 requêtes de chaque type) | Résultat |
|---|---|
| Commande `POST /consultations` — p50 / p95 | 3,55 ms / 5,73 ms |
| Requête `GET /patients/{id}/history` — p50 / p95 | 3,74 ms / 5,57 ms |
| Drainage du bus (600 événements) | 5,4 ms, ≈ 111 600 événements/s |

Ces mesures concernent **un processus unique, sans réseau, sans TLS, sans charge concurrente** (`scripts/bench_api.py`). Elles valident l'absence de goulot interne dans le code ; elles **ne prouvent pas** le scénario de qualité à 5 000 req/s.

# 8. Limites et perspectives

**Ce que ce travail ne démontre pas** :

- Le **scénario de qualité à 1 M d'utilisateurs** n'est pas validé par un test de charge sur l'infrastructure cible ; seules des mesures de composant et une simulation sont fournies.
- Le **bus d'événements est en mémoire** : pas de durabilité ni de distribution ; en production il est remplacé par Kafka/NATS/SQS derrière le même port, avec un *outbox pattern* pour garantir l'atomicité écriture + publication (point non implémenté).
- La **simulation EDA vs synchrone** et le **modèle FinOps** reposent sur des hypothèses explicites, illustratives.
- Le **RAG** utilise TF-IDF et des protocoles fictifs ; **MCP** est une implémentation pédagogique ; aucun LLM n'est appelé.
- La **sécurité** utilise un secret de démonstration ; pas de TLS/mTLS, pas de KMS, pas de certification HDS.
- Les seuils IoT sont **illustratifs, non cliniques**.

**Perspectives** : outbox + Kafka ; PostgreSQL + réplicas de lecture ; Elasticsearch pour la recherche ; embeddings + base vectorielle ; SDK MCP officiel + OAuth 2.1 ; exporteur OTLP + tableaux de bord SLO ; tests de charge k6 ; tests d'architecture automatisés (import-linter) ; revue de conformité HDS/NIS2.

# 9. Conclusion

L'architecture proposée **minimise le risque au démarrage** (monolithe modulaire, un seul déploiement) tout en **préservant les options d'évolution** (frontières étanches, ports, événements) pour absorber la croissance ×1000. Chaque choix est justifié par un attribut de qualité et accompagné de preuves exécutables. Deux enseignements d'arbitrage méritent d'être retenus : le **découplage événementiel** apporte un gain de résilience net et mesurable, alors que **CQRS ne se justifie pas par la vitesse** à cette échelle mais par l'isolation de charge — il se déploie donc progressivement. Enfin, l'IA agentique n'est acceptable en santé que **cadrée** : moindre privilège via MCP, sources citées, validation humaine, audit complet.

# Annexe A — Journal des décisions d'architecture (ADR)

| N° | Décision | Statut | Alternatives écartées | Conséquences |
|---|---|---|---|---|
| ADR-1 | Monolithe modulaire + micro-service d'imagerie | Accepté | Micro-services d'emblée | Simplicité d'exploitation ; discipline de modularité requise |
| ADR-2 | Intégration par événements (at-least-once, idempotence) | Accepté | REST synchrone en chaîne | Cohérence à terme ; outillage de supervision des flux |
| ADR-3 | Architecture hexagonale pour Consultations | Accepté | Couches classiques | Domaine testable ; un peu plus de code d'adaptation |
| ADR-4 | Schéma CQRS dès le départ, stockage de lecture séparé sur mesure | Accepté | CRUD unique | Évolutif ; complexité maîtrisée |
| ADR-5 | Zero-Trust deny-by-default, jetons courts, AES-GCM | Accepté | Périmètre réseau de confiance | Latence marginale ; conformité facilitée |
| ADR-6 | MCP entre agents et dossiers ; RAG avec citations | Accepté | Appels directs des API depuis l'agent | Découplage ; surface à auditer |
| ADR-7 | OpenTelemetry + suivi coût/carbone par module | Accepté | Outils propriétaires seuls | Portabilité ; discipline d'étiquetage |

# Annexe B — Reproduire les résultats

```
pip install -r requirements.txt
pytest -v                                   # 30 tests
python3 scripts/bench_cqrs.py               # benchmark CQRS
PYTHONPATH=. python3 scripts/bench_api.py   # latences API
python3 scripts/sim_eda_vs_sync.py          # simulation EDA vs sync
python3 scripts/finops_model.py             # modèle FinOps
uvicorn smarthealth.app:app                 # console : http://localhost:8000
```
