"""Génère les schémas d'architecture (SVG -> PNG via Playwright). Usage: python3 scripts/diagrams.py"""
import html, pathlib, subprocess, textwrap
OUT = pathlib.Path("docs/images"); TMP = pathlib.Path(".scratch"); TMP.mkdir(exist_ok=True)
C = dict(core="#dff0f8", dom="#fff1c9", port="#e3f5ea", adp="#fde5df", ext="#eceff4", sec="#efe3fa", ai="#e1ecff", st="#ffffff")
BR = dict(core="#0b6e99", dom="#c27c0e", port="#1b8a5a", adp="#c0392b", ext="#6b7a90", sec="#7b3fb0", ai="#2f5fd0", st="#475569")

class D:
    def __init__(s, w, h, title): s.w, s.h, s.t, s.e = w, h, title, []
    def box(s, x, y, w, h, text, k="core", sub=None, bold=True, r=10):
        s.e.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{C[k]}" stroke="{BR[k]}" stroke-width="2"/>')
        lines = text.split("\n"); ty = y + h / 2 - (len(lines) - 1) * 9 - (8 if sub else 0) + 5
        for i, l in enumerate(lines):
            s.e.append(f'<text x="{x+w/2}" y="{ty+i*18}" text-anchor="middle" font-size="14" font-weight="{700 if bold else 400}" fill="#14243b">{html.escape(l)}</text>')
        if sub:
            for i, l in enumerate(sub.split("\n")):
                s.e.append(f'<text x="{x+w/2}" y="{ty+len(lines)*18+i*14-4}" text-anchor="middle" font-size="11.5" fill="#475569">{html.escape(l)}</text>')
    def zone(s, x, y, w, h, label, k="core"):
        s.e.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="none" stroke="{BR[k]}" stroke-width="2" stroke-dasharray="8 5"/>')
        s.e.append(f'<text x="{x+12}" y="{y+20}" font-size="13" font-weight="700" fill="{BR[k]}">{html.escape(label)}</text>')
    def arrow(s, x1, y1, x2, y2, label=None, dash=False, color="#334155", lx=0, ly=-6, head=True):
        d = ' stroke-dasharray="6 4"' if dash else ""
        mk = ' marker-end="url(#a)"' if head else ''
        s.e.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2"{d}{mk}/>')
        if label: s.e.append(f'<text x="{(x1+x2)/2+lx}" y="{(y1+y2)/2+ly}" text-anchor="middle" font-size="11.5" fill="{color}" font-style="italic">{html.escape(label)}</text>')
    def text(s, x, y, t, size=13, color="#14243b", anchor="start", bold=False):
        s.e.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}" font-weight="{700 if bold else 400}">{html.escape(t)}</text>')
    def save(s, name):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{s.w}" height="{s.h}" font-family="Segoe UI,DejaVu Sans,sans-serif">'
               f'<defs><marker id="a" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="#334155"/></marker></defs>'
               f'<rect width="100%" height="100%" fill="#fff"/><text x="{s.w/2}" y="28" text-anchor="middle" font-size="19" font-weight="700" fill="#0b3b5a">{html.escape(s.t)}</text>' + "".join(s.e) + "</svg>")
        (TMP / f"{name}.svg").write_text(svg, encoding="utf-8")

# 1. Architecture globale
d = D(1400, 800, "Architecture globale — SmartHealth 2026 (monolithe modulaire + services périphériques)")
d.box(40, 70, 150, 50, "Patients\n(app mobile/web)", "ext"); d.box(40, 140, 150, 50, "Praticiens\n(portail web)", "ext"); d.box(40, 210, 150, 50, "Capteurs IoT\n(cardiaque, glycémie)", "ext")
d.box(260, 120, 190, 110, "API Gateway + IAM\n(OIDC, MFA, mTLS)", "sec", "Zero-Trust : PEP\nrate-limit, WAF")
for y in (95, 165, 235): d.arrow(190, y, 260, 175)
d.zone(500, 60, 560, 470, "MONOLITHE MODULAIRE (1 déploiement, frontières étanches)", "core")
for i, (n, sub) in enumerate([("Consultations\n(hexagonal)", "domaine + ports + adaptateurs"), ("Dossiers médicaux", "champs chiffrés AES-GCM"), ("Ingestion IoT", "seuils → alertes"), ("Assistant IA\n(agent + RAG)", "MCP client"), ("Notifications", "SMS / email"), ("Lecture CQRS\n(projections)", "vues dénormalisées")]):
    x, y = 530 + (i % 3) * 175, 100 + (i // 3) * 150
    d.box(x, y, 160, 110, n, "ai" if "IA" in n else "core", sub)
d.box(530, 410, 505, 85, "Bus d'événements (EDA) — at-least-once, idempotence, retries, DLQ", "port", "ConsultationRequested/Validated · VitalAlertRaised · ImageAnalysisRequested")
d.arrow(450, 175, 500, 175)
d.box(1130, 90, 230, 90, "Serveur MCP\n(outils dossiers)", "ai", "tools/list · tools/call · scopes")
d.arrow(1060, 170, 1130, 140, dash=True)
d.box(1130, 230, 230, 100, "Microservice / Serverless\nAnalyse d'images médicales", "adp", "GPU à l'usage, scale-to-zero")
d.arrow(1060, 450, 1130, 300, dash=True)
d.box(1130, 380, 230, 70, "Base vectorielle / LLM\n(RAG, région HDS)", "ai")
d.box(130, 580, 230, 80, "Write DB (PostgreSQL HDS)\nnormalisée, ACID", "st"); d.box(430, 580, 230, 80, "Read DB (dénormalisée /\nElasticsearch)", "st"); d.box(730, 580, 230, 80, "Stockage objets chiffré\n(imagerie, froid/chaud)", "st"); d.box(1030, 580, 330, 80, "Observabilité OpenTelemetry\n(traces · métriques · logs) + FinOps", "sec")
d.arrow(600, 530, 245, 580); d.arrow(700, 530, 545, 580); d.arrow(900, 530, 845, 580)
d.text(700, 730, "Légende : bleu = modules métier · vert = intégration asynchrone · violet = sécurité/observabilité · rouge = composant isolé (charge atypique)", 12, "#475569", "middle")
d.save("diag_architecture_globale")

# 2. Hexagonal
d = D(1300, 800, "Architecture hexagonale — sous-système « Gestion des Consultations »")
d.box(60, 160, 200, 80, "Adaptateur REST\n(FastAPI + Zero-Trust)", "adp", "entrant"); d.box(60, 300, 200, 80, "Adaptateur CLI / file\nd'événements entrants", "adp", "entrant"); d.box(60, 440, 200, 80, "Tests (pilote)", "adp", "entrant")
d.zone(320, 90, 660, 640, "APPLICATION + DOMAINE (aucune dépendance technique)", "dom")
d.box(350, 150, 200, 90, "Ports ENTRANTS\nConsultationUseCases", "port", "schedule · validate · cancel")
d.box(350, 290, 200, 80, "Services applicatifs\nConsultationService", "core", "orchestre, publie les événements")
d.e.append('<rect x="600" y="130" width="350" height="320" rx="10" fill="#fff1c9" stroke="#c27c0e" stroke-width="2"/>'); d.text(775, 152, "DOMAINE MÉTIER", 14, anchor="middle", bold=True)
d.text(625, 190, "Entité racine : Consultation", 13, bold=True); d.text(625, 212, "Objets valeurs : TimeSlot, ConsultationId, PatientId", 12)
d.text(625, 245, "Règles métier :", 13, bold=True)
for i, t in enumerate(["• créneau dans le futur", "• durée 15–60 min", "• praticien jamais double-réservé", "• seul le praticien assigné valide", "• annulation ≥ 2 h avant", "• machine à états REQUESTED → VALIDATED"]): d.text(630, 268 + i * 22, t, 12)
d.text(625, 425, "Événements : Requested · Validated · Cancelled", 12, bold=True)
d.box(350, 490, 200, 130, "Ports SORTANTS", "port", "ConsultationRepository\nNotificationPort · Clock\nEventBus")
d.arrow(260, 200, 350, 195, "appelle"); d.arrow(260, 340, 350, 330); d.arrow(260, 480, 350, 340)
d.arrow(450, 240, 450, 290); d.arrow(550, 330, 600, 300); d.arrow(450, 370, 450, 490, "dépend de l'interface")
d.box(1040, 160, 210, 80, "Adaptateur REST... ", "adp") if False else None
ad=[("Adaptateur SQLite/PostgreSQL\n(write model)",),("Client SMTP / SMS\n(RecordingNotifier)",),("Publisher d'événements\n(Kafka / bus mémoire)",),("Horloge système / fixe",)]
for i,(t,) in enumerate(ad):
    d.box(1040, 490+i*58, 220, 50, t if i==3 else t, "adp")
    d.arrow(550, 515+i*25, 1040, 515+i*58, dash=True)
d.text(650, 770, "Règle de dépendance : adaptateurs → ports → domaine (jamais l'inverse). Le domaine se teste sans base ni réseau.", 12.5, "#475569", "middle")
d.save("diag_hexagonale")

# 3. EDA vs sync
d = D(1400, 620, "EDA vs REST synchrone — validation de consultation")
d.text(60, 70, "A. Synchrone (couplage temporel)", 16, "#c0392b", bold=True)
xs = [60, 300, 540, 780]
for x, n, k in zip(xs, ["Praticien\n(client)", "Service\nConsultations", "Service\nNotification", "Service\nDossier/Agenda"], ["ext", "core", "adp", "core"]): d.box(x, 90, 180, 70, n, k)
for x in (150,390,630,870): d.arrow(x,160,x,275,dash=True,head=False)
d.arrow(150, 190, 390, 190, "1. valider"); d.arrow(390, 215, 630, 215, "2. notifier (attend)"); d.arrow(630, 240, 870, 240, "3. maj agenda (attend)")
d.text(60, 305, "✗ latence = somme des maillons · ✗ panne notification ⇒ validation en échec/timeout · ✗ cascade de défaillances", 12.5, "#c0392b")
d.text(60, 360, "B. Événementiel (découplage temporel)", 16, "#1b8a5a", bold=True)
d.box(60, 380, 160, 70, "Praticien\n(client)", "ext"); d.box(270, 380, 170, 70, "Service\nConsultations", "core"); d.box(490, 380, 230, 70, "BUS D'ÉVÉNEMENTS\nConsultationValidated", "port")
d.box(790, 360, 170, 50, "Notification", "adp"); d.box(790, 420, 170, 50, "Agenda", "core"); d.box(790, 480, 170, 50, "Projecteur CQRS", "core"); d.box(1020, 360, 170, 50, "DLQ + retries", "sec")
d.arrow(220, 415, 270, 415, "1. valider"); d.arrow(440, 415, 490, 415, "2. publie"); d.arrow(720, 400, 790, 385); d.arrow(720, 415, 790, 445); d.arrow(720, 430, 790, 505); d.arrow(960, 385, 1020, 385, "échec ×3", dash=True)
d.arrow(270, 440, 220, 440, "← 200 OK immédiat", color="#1b8a5a", ly=22)
d.text(60, 575, "✓ réponse indépendante des consommateurs · ✓ panne isolée (retry, DLQ) · ✓ ajout d'un consommateur sans toucher l'émetteur · ✗ cohérence à terme, idempotence requise", 12.5, "#1b8a5a")
d.save("diag_eda_vs_sync")

# 4. CQRS
d = D(1300, 640, "CQRS — séparation écriture / lecture")
d.box(40, 250, 160, 70, "Client", "ext")
d.zone(260, 70, 420, 250, "CÔTÉ COMMANDES (intégrité, transactions)", "dom")
d.box(285, 110, 170, 70, "API commandes\nPOST /consultations", "adp"); d.box(285, 215, 170, 70, "Agrégat Consultation\n(règles métier)", "dom"); d.box(490, 150, 170, 90, "Write DB\nnormalisée, ACID", "st", "source de vérité")
d.arrow(370, 180, 370, 215); d.arrow(455, 250, 490, 215, "save")
d.zone(260, 380, 420, 230, "CÔTÉ REQUÊTES (vitesse, dénormalisé)", "port")
d.box(285, 420, 170, 70, "API requêtes\nGET /patients/{id}/history", "adp"); d.box(490, 420, 170, 90, "Read DB\nvue dénormalisée", "st", "index (patient, date)\nrecherche plein texte")
d.arrow(455, 455, 490, 455, "SELECT", ly=-8)
d.box(740, 235, 270, 100, "BUS D'ÉVÉNEMENTS\nConsultationRequested/Validated", "port")
d.box(1050, 250, 220, 70, "Projecteur\n(idempotent)", "core")
d.arrow(660, 195, 740, 270, "publie"); d.arrow(1010, 285, 1050, 285)
d.arrow(1150, 320, 660, 470, "UPSERT dans la vue (cohérence à terme)", dash=True, lx=60, ly=-30)
d.arrow(200, 270, 285, 150, "écrit"); d.arrow(200, 305, 285, 450, "lit")
d.text(40, 625, "Rejeu possible : la vue est reconstruite depuis le journal d'événements (read_model.rebuild).", 12.5, "#475569")
d.save("diag_cqrs")

# 5. RAG + MCP
d = D(1400, 700, "Assistant IA « AI-Ready » — pipeline RAG + protocole MCP")
d.zone(30, 60, 1340, 180, "PIPELINE RAG", "ai")
steps = [("1. Ingestion\nprotocoles, guides", "ext"), ("2. Chunking\n+ métadonnées", "core"), ("3. Indexation\n(TF-IDF démo)", "core"), ("4. Récupération\ntop-k + score", "core"), ("5. Prompt\ncontexte + citations", "ai"), ("6. Génération\n(LLM via port)", "ai"), ("7. Garde-fous\nPII, disclaimer, humain", "sec")]
for i, (t, k) in enumerate(steps):
    d.box(50 + i * 188, 110, 160, 90, t, k)
    if i: d.arrow(50 + i * 188 - 28, 155, 50 + i * 188, 155)
d.box(40, 330, 190, 80, "Praticien\n(question + patient)", "ext"); d.box(300, 330, 230, 100, "Agent de\npré-diagnostic", "ai", "orchestre MCP + RAG")
d.arrow(230, 370, 300, 370, "question"); d.arrow(415, 330, 415, 240, "contexte", lx=40)
d.box(620, 300, 260, 160, "Client MCP → Serveur MCP", "ai", "JSON-RPC 2.0\ntools/list  (découverte)\ntools/call  (invocation)\nautorisation par appel")
d.arrow(530, 380, 620, 380, "tools/call")
d.box(960, 290, 200, 70, "get_patient_record", "port"); d.box(960, 380, 200, 70, "search_history", "port"); d.box(1210, 330, 150, 90, "API dossiers\nSQL · REST · gRPC", "adp", "interchangeables")
d.arrow(880, 360, 960, 325); d.arrow(880, 400, 960, 415); d.arrow(1160, 325, 1210, 360, dash=True); d.arrow(1160, 415, 1210, 390, dash=True)
d.box(300, 520, 580, 100, "Sortie : orientation citée [PROTO-xx] + alertes allergies\n« Aide à l'orientation, PAS un diagnostic » · validation praticien obligatoire", "sec")
d.arrow(415, 430, 415, 520)
d.text(700, 665, "Intérêt de MCP : l'agent ne connaît que le contrat d'outils ; ajouter, retirer ou remplacer une API ne modifie pas l'agent (pas de couplage rigide).", 12.5, "#475569", "middle")
d.save("diag_rag_mcp")

# 6. Zero Trust
d = D(1300, 640, "Zero-Trust — « Never Trust, Always Verify »")
d.box(40, 120, 170, 70, "Utilisateur / agent IA\n/ capteur", "ext"); d.box(40, 230, 170, 70, "Appareil\n(posture, MDM)", "ext")
d.box(290, 140, 200, 130, "Fournisseur d'identité\nIAM (OIDC) + MFA", "sec", "jeton court (15 min)\nclaims : rôle, mfa, device\nscopes (agents IA)")
d.arrow(210, 155, 290, 180); d.arrow(210, 265, 290, 240)
d.box(580, 140, 220, 130, "PEP (Gateway)\nvérifie signature + expiration", "sec", "2. chaque requête, même interne")
d.arrow(490, 205, 580, 205, "jeton")
d.box(890, 120, 240, 170, "PDP — politiques ABAC\n(deny-by-default)", "sec", "rôle × action × appartenance\nMFA · appareil conforme\nportée de l'agent · risque")
d.arrow(800, 205, 890, 205, "3. décision")
d.box(580, 360, 220, 80, "Ressources : API, MCP,\nbus, bases", "core"); d.arrow(690, 270, 690, 360, "4. si ALLOW")
d.box(890, 360, 240, 80, "Journal d'audit immuable\n(ALLOW et DENY)", "port"); d.arrow(1010, 290, 1010, 360, "5. trace")
d.box(60, 480, 340, 110, "Chiffrement bout-en-bout\nTLS 1.3 / mTLS entre services\nAES-256-GCM au repos (champs)\nclés en KMS/HSM", "port")
d.box(450, 480, 340, 110, "Micro-segmentation & moindre privilège\nagent IA : scopes record:read uniquement\nIoT : rôle iot_device → iot:ingest seul", "core")
d.box(840, 480, 400, 110, "Détection & réponse\nanomalies d'accès, alertes SIEM\nrévocation de jetons\nconformité RGPD · NIS2 · HDS", "adp")
d.save("diag_zero_trust")
