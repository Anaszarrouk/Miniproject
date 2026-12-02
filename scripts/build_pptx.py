"""Génère la présentation PPTX. Usage: python3 scripts/build_pptx.py"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from PIL import Image

NAVY, BLUE, GREY, LIGHT, RED, GREEN = RGBColor(0x0b,0x3b,0x5a), RGBColor(0x0b,0x6e,0x99), RGBColor(0x47,0x55,0x69), RGBColor(0xf0,0xf6,0xfb), RGBColor(0xc0,0x39,0x2b), RGBColor(0x1b,0x8a,0x5a)
prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BL = prs.slide_layouts[6]; IMG = "docs/images/"; n = [0]

def tb(s, x, y, w, h, text, size=16, bold=False, color=NAVY, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    t = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); f = t.text_frame; f.word_wrap = True; f.vertical_anchor = anchor
    for i, line in enumerate(text if isinstance(text, list) else [text]):
        p = f.paragraphs[0] if i == 0 else f.add_paragraph(); p.alignment = align
        r = p.add_run(); r.text = line; r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = color; r.font.name = "Calibri"
    return t

def bullets(s, x, y, w, h, items, size=17, gap=8):
    t = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); f = t.text_frame; f.word_wrap = True
    for i, it in enumerate(items):
        p = f.paragraphs[0] if i == 0 else f.add_paragraph(); p.space_after = Pt(gap)
        head, _, tail = it.partition("||")
        r = p.add_run(); r.text = "▪ " + head; r.font.size = Pt(size); r.font.bold = bool(tail); r.font.color.rgb = NAVY if tail else GREY; r.font.name = "Calibri"
        if tail:
            r2 = p.add_run(); r2.text = tail; r2.font.size = Pt(size); r2.font.color.rgb = GREY; r2.font.name = "Calibri"

def slide(title, sub=None):
    s = prs.slides.add_slide(BL); n[0] += 1
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.12)); bar.fill.solid(); bar.fill.fore_color.rgb = BLUE; bar.line.fill.background()
    tb(s, 0.6, 0.3, 12.1, 0.8, title, 30, True)
    if sub: tb(s, 0.6, 1.0, 12.1, 0.5, sub, 15, False, GREY)
    tb(s, 0.6, 7.05, 9, 0.3, "SmartHealth 2026 — Architectures Modernes", 10, False, GREY); tb(s, 12.0, 7.05, 0.8, 0.3, str(n[0]), 10, False, GREY, PP_ALIGN.RIGHT)
    return s

def pic(s, path, x, y, w, h):
    iw, ih = Image.open(path).size; sc = min(w / iw, h / ih); pw, ph = iw * sc, ih * sc
    s.shapes.add_picture(path, Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph))

def table(s, x, y, w, rows, colw, size=13, rowh=0.42):
    t = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(rowh * len(rows))).table
    for j, cw in enumerate(colw): t.columns[j].width = Inches(cw)
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = t.cell(i, j); c.text = v; c.margin_left = c.margin_right = Inches(0.08)
            for p in c.text_frame.paragraphs:
                for run in p.runs: run.font.size = Pt(size); run.font.name = "Calibri"; run.font.bold = (i == 0); run.font.color.rgb = RGBColor(255,255,255) if i == 0 else NAVY
            c.fill.solid(); c.fill.fore_color.rgb = BLUE if i == 0 else (LIGHT if i % 2 else RGBColor(255,255,255))
    return t

def callout(s, x, y, w, h, text, color=BLUE, size=15):
    b = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); b.fill.solid(); b.fill.fore_color.rgb = LIGHT; b.line.color.rgb = color; b.line.width = Pt(2)
    f = b.text_frame; f.word_wrap = True; f.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, line in enumerate(text if isinstance(text, list) else [text]):
        p = f.paragraphs[0] if i == 0 else f.add_paragraph(); r = p.add_run(); r.text = line; r.font.size = Pt(size); r.font.color.rgb = NAVY; r.font.name = "Calibri"; r.font.bold = (i == 0)

# 1 titre
s = prs.slides.add_slide(BL); n[0] += 1
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height); bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
tb(s, 0.9, 2.1, 11.5, 1.2, "SmartHealth 2026", 54, True, RGBColor(255,255,255))
tb(s, 0.9, 3.3, 11.5, 1.0, "Architecture d'une plateforme de télé-médecine connectée : de 1 000 à 1 000 000 d'utilisateurs", 24, False, RGBColor(0xcf,0xe6,0xf2))
tb(s, 0.9, 5.2, 11.5, 0.9, ["Hexagonal · EDA · CQRS · IA agentique (RAG + MCP) · Zero-Trust · FinOps/Green IT", "Module « Architectures Modernes : des fondations aux tendances » — 2 décembre 2026"], 16, False, RGBColor(0xcf,0xe6,0xf2))

s = slide("Le défi : passer à l'échelle ×1000 sous contrainte de santé", "Contexte & enjeux métier")
bullets(s, 0.6, 1.7, 7.4, 5, ["Trois populations||  : patients, praticiens, capteurs IoT (cardiaque, glycémie)", "Assistant IA||  d'aide à l'orientation (dossiers + règles médicales)", "Croissance||  de 1 000 à 1 000 000+ d'utilisateurs actifs", "Régulation||  : RGPD, NIS2, HDS — la sécurité est une propriété transverse", "Question centrale||  : comment démarrer simple sans se piéger pour la croissance ?"], 19, 12)
callout(s, 8.4, 1.9, 4.3, 3.6, ["Notre réponse", "Monolithe modulaire à frontières étanches, cœur hexagonal, intégration par événements, IA cadrée, Zero-Trust partout, coût et carbone mesurés."], BLUE, 18)

s = slide("Exigences : 3 besoins fonctionnels, 5 attributs de qualité")
table(s, 0.6, 1.4, 5.7, [["BF", "Besoin prioritaire"], ["BF1", "Planifier / valider / annuler des consultations"], ["BF2", "Ingérer l'IoT temps réel et alerter"], ["BF3", "Assistant IA d'orientation, validation humaine"]], [0.8, 4.9], 14, 0.55)
table(s, 6.7, 1.4, 6.1, [["BNF", "Exigence mesurable"], ["Performance", "p95 < 300 ms à 5 000 req/s"], ["Résilience", "99,95 % ; panne d'un service secondaire sans impact"], ["Sécurité", "Zero-Trust, MFA, chiffrement, audit"], ["Évolutivité", "Domaine testable sans infra ; ajout sans toucher l'émetteur"], ["Observabilité / FinOps", "Traces bout en bout ; coût & carbone par utilisateur"]], [1.9, 4.2], 13, 0.55)
callout(s, 0.6, 5.0, 12.2, 1.4, ["Principe directeur", "Chaque choix d'architecture est rattaché à un attribut de qualité et accompagné d'une preuve exécutable (test, mesure ou simulation)."], BLUE, 16)

s = slide("Scénario de qualité mesurable — performance sous charge", "6 éléments : Source · Stimulus · Environnement · Artefact · Réponse · Mesure")
table(s, 0.6, 1.7, 12.1, [["Élément", "Valeur"], ["Source", "1 000 000 d'utilisateurs actifs (web / mobile)"], ["Stimulus", "Pic de 5 000 req/s (historique + planification), ×6 la moyenne"], ["Environnement", "Heures de pointe, autoscaling actif, un service secondaire dégradé"], ["Artefact", "Passerelle API + module Consultations + modèle de lecture CQRS"], ["Réponse", "Instances autoscalées ; effets de bord traités en asynchrone"], ["Mesure", "p95 ≤ 300 ms · erreurs ≤ 0,1 % · disponibilité ≥ 99,95 %"]], [2.4, 9.7], 15, 0.55)
callout(s, 0.6, 5.8, 12.1, 1.0, "Preuve à ce stade : p95 = 5,7 ms au niveau composant (local, sans réseau). Le test à 5 000 req/s reste à réaliser sur l'infra cible.", RED, 14)

s = slide("Grille d'arbitrage — 3 décisions d'architecture globale", "Portée · Coût de changement · Impact sur les BNF · Parties prenantes")
table(s, 0.6, 1.7, 12.1, [["Choix", "Portée", "Coût de changement", "Impact BNF", "Parties prenantes"], ["Monolithe modulaire", "Globale", "Moyen (extraction possible)", "Évolutivité ↑↑, coût ↑", "Dev, Ops, direction"], ["Intégration par événements", "Globale", "Fort (style d'intégration)", "Résilience ↑↑, perf ↑", "Dev, SRE, produit"], ["Zero-Trust + IAM central", "Globale", "Fort (identité partout)", "Sécurité ↑↑↑", "RSSI, DPO, juridique, praticiens"]], [2.7, 1.3, 2.9, 2.6, 2.6], 14, 0.7)
callout(s, 0.6, 5.0, 12.1, 1.3, ["Design local (réversible en jours)", "Format des identifiants, ORM, bibliothèque de sérialisation : aucun effet transverse, donc hors grille."], GREY, 15)

s = slide("Architecture globale", "Monolithe modulaire + services périphériques isolés pour charge atypique"); pic(s, IMG + "diag_architecture_globale.png", 0.5, 1.4, 12.3, 5.6)

s = slide("Conception hexagonale — Gestion des Consultations"); pic(s, IMG + "diag_hexagonale.png", 0.3, 1.2, 8.3, 5.8)
bullets(s, 8.8, 1.5, 4.2, 5.4, ["Domaine pur||  : entité Consultation, objet valeur TimeSlot, 6 règles métier", "Ports||  entrants (cas d'usage) et sortants (dépôt, notification, horloge, bus)", "Adaptateurs||  : REST + Zero-Trust, SQLite, SMTP/SMS simulé", "Preuve||  : 30 tests sans base ni réseau ; même service branché sur SQLite sans modification"], 15, 10)

s = slide("Monolithe modulaire d'abord, micro-service ensuite")
bullets(s, 0.6, 1.5, 6.3, 5.4, ["Domaine instable||  à 1 000 utilisateurs : déplacer une frontière = refactoring, pas migration réseau", "Coût d'exploitation||  : 1 déploiement, transactions locales, 1 pile d'observabilité", "Performance||  : appels in-process entre modules couplés", "Réversibilité||  : façades de modules, communication par événements, pas d'accès croisé aux tables"], 17, 12)
callout(s, 7.3, 1.6, 5.4, 2.5, ["Isolé dès le départ : analyse d'images", "GPU, calcul de plusieurs secondes, rafales, cycle de vie ML propre, scale-to-zero, isolation des données d'imagerie."], RED, 15)
callout(s, 7.3, 4.4, 5.4, 2.1, ["Critères de bascule mesurables", "Charge ou rythme de livraison divergents, équipe autonome, isolation de conformité, contention de déploiement."], BLUE, 15)

s = slide("Événementiel vs synchrone", "Validation de consultation : couplage temporel et résilience"); pic(s, IMG + "diag_eda_vs_sync.png", 0.4, 1.5, 12.5, 5.4)

s = slide("EDA : résultats de la simulation (100 000 requêtes)", "Service de notification indisponible 2 % du temps, timeout client 2 s"); pic(s, IMG + "chart_eda_vs_sync.png", 0.4, 1.5, 8.3, 4.5)
bullets(s, 8.9, 1.7, 4.1, 5, ["Synchrone||  : 98,03 % de succès, p99 = 2 043 ms", "EDA||  : 100 % de succès, p99 = 62 ms ; 1 966 notifications rejouées", "Implémenté||  : retries ×3, Dead Letter Queue, consommateurs idempotents (testés)"], 15, 10)
callout(s, 0.6, 6.1, 8.0, 0.8, "Simulation à hypothèses explicites : elle illustre le mécanisme, elle ne remplace pas une mesure en production.", RED, 12)

s = slide("CQRS — séparer l'écriture de la lecture"); pic(s, IMG + "diag_cqrs.png", 0.3, 1.3, 12.7, 5.6)

s = slide("CQRS : mesure honnête — pas de gain de vitesse à cette échelle", "400 000 consultations, SQLite, index sur les deux modèles"); pic(s, IMG + "chart_cqrs_bench.png", 0.4, 1.5, 7.6, 4.4)
bullets(s, 8.3, 1.6, 4.6, 5, ["Constat||  : avec de bons index, le modèle normalisé est aussi rapide (p95 < 0,13 ms)", "La vraie valeur||  : isoler la charge de lecture, scaler séparément, techno adaptée (réplicas, plein texte)", "Décision||  : schéma CQRS dès le départ ; stockage de lecture séparé seulement quand les mesures l'exigent"], 15, 12)

s = slide("IA agentique : pipeline RAG + protocole MCP"); pic(s, IMG + "diag_rag_mcp.png", 0.3, 1.2, 8.6, 5.8)
bullets(s, 9.0, 1.5, 4.0, 5.4, ["RAG||  : ingestion, chunking, indexation, top-k, prompt cité, génération, garde-fous", "MCP||  : l'agent découvre les outils (tools/list) et les appelle (tools/call) sans connaître les API", "Moindre privilège||  : jeton d'agent scopé, réautorisation à chaque appel", "Garde-fous||  : sources citées, « pas un diagnostic », validation humaine"], 14, 9)

s = slide("Sécurité Zero-Trust — Never Trust, Always Verify"); pic(s, IMG + "diag_zero_trust.png", 0.3, 1.2, 8.6, 5.8)
bullets(s, 9.0, 1.5, 4.0, 5.4, ["Identité||  : jetons 15 min, MFA, posture de l'appareil", "ABAC deny-by-default||  : rôle × action × appartenance", "Chiffrement||  : AES-256-GCM au repos, AAD = id patient", "Audit||  : ALLOW et DENY tracés", "Testé||  : jeton falsifié 401 ; patient vs autre patient 403 ; appareil non conforme 403"], 14, 9)

s = slide("Observabilité & FinOps / Green IT", "OpenTelemetry (traces, métriques, logs) + coût et carbone par module"); pic(s, IMG + "chart_finops.png", 0.4, 1.5, 7.9, 3.7)
bullets(s, 8.5, 1.6, 4.5, 4.2, ["À 1 M d'utilisateurs||  : ≈ 15,6 k$ → 5,1 k$ / mois (−67 %)", "Leviers||  : autoscaling, spot/ARM, cache, froid 80 %, GPU serverless, région bas-carbone", "KPI||  : coût par utilisateur actif"], 14, 10)
callout(s, 0.6, 5.5, 12.1, 1.2, ["Lecture prudente", "Hypothèses illustratives à recalibrer sur la facture réelle. À petite échelle, l'économie est dominée par l'hypothèse « GPU dédié 24/7 » de la variante naïve."], RED, 13)

s = slide("Démonstration : scénario complet de bout en bout", "Console réelle : API, jetons signés, politique Zero-Trust, bus d'événements"); pic(s, IMG + "shot_06_scenario_complet.png", 0.4, 1.5, 12.5, 5.4)

s = slide("Démonstration : cohérence à terme, résilience, Zero-Trust")
pic(s, IMG + "shot_02_commande_modele_lecture_vide.png", 0.3, 1.3, 4.1, 4.4); pic(s, IMG + "shot_04_resilience_dlq.png", 4.6, 1.3, 4.1, 4.4); pic(s, IMG + "shot_05_zero_trust_refus.png", 8.9, 1.3, 4.1, 4.4)
tb(s, 0.3, 5.8, 4.1, 1.1, ["Commande acceptée,", "vue de lecture encore vide"], 14, True, NAVY, PP_ALIGN.CENTER); tb(s, 4.6, 5.8, 4.1, 1.1, ["Notification en panne :", "validation OK, événement en DLQ"], 14, True, NAVY, PP_ALIGN.CENTER); tb(s, 8.9, 5.8, 4.1, 1.1, ["Accès interdit :", "403 + trace d'audit"], 14, True, NAVY, PP_ALIGN.CENTER)

s = slide("Validation : 30 tests automatisés, tous au vert"); pic(s, IMG + "shot_07_tests_pytest.png", 0.5, 1.2, 5.6, 5.7)
table(s, 6.4, 1.5, 6.4, [["Exigence", "Preuve"], ["BF1 Consultations", "test_domain, test_api_flow"], ["BF2 IoT", "test_iot_alert_flow"], ["BF3 Assistant IA", "test_rag_*, test_mcp_*"], ["BNF2 Résilience", "test_eda_resilience"], ["BNF3 Sécurité", "test_security_ai"], ["BNF5 Observabilité", "/traces /metrics /audit"]], [2.6, 3.8], 13, 0.5)
callout(s, 6.4, 5.4, 6.4, 1.3, "Mesures locales : commande p95 = 5,7 ms · requête p95 = 5,6 ms · bus ≈ 111 000 événements/s", BLUE, 14)

s = slide("Limites assumées et prochaines étapes")
bullets(s, 0.6, 1.5, 6.1, 5.4, ["Non démontré||  : scénario à 1 M d'utilisateurs (pas de test de charge sur infra cible)", "Bus en mémoire||  : pas de durabilité ; outbox pattern non implémenté", "RAG TF-IDF, protocoles fictifs, MCP pédagogique, aucun LLM appelé", "Secret de démo, pas de TLS/KMS ni certification HDS", "Simulation EDA et modèle FinOps : hypothèses illustratives"], 16, 10)
table(s, 7.0, 1.6, 5.8, [["Prochaine étape", "Objectif"], ["Outbox + Kafka", "Atomicité & durabilité"], ["PostgreSQL + réplicas", "Lecture à l'échelle"], ["Embeddings + base vectorielle", "RAG réaliste"], ["SDK MCP + OAuth 2.1", "Standard de production"], ["Tests k6 + OTLP + SLO", "Valider le scénario"]], [3.0, 2.8], 13, 0.55)

s = slide("Conclusion")
bullets(s, 0.6, 1.5, 12.1, 4.2, ["Démarrer simple, rester réversible||  : monolithe modulaire, ports/adaptateurs, événements", "Le découplage événementiel apporte un gain de résilience net||  (100 % vs 98 % de succès sous panne, p99 62 ms vs 2 043 ms)", "CQRS se justifie par l'isolation de charge, pas par la vitesse||  : on l'introduit progressivement", "L'IA agentique n'est acceptable en santé que cadrée||  : MCP à moindre privilège, sources citées, validation humaine, audit complet", "Sécurité, observabilité et FinOps sont des exigences d'architecture||  — pas des options"], 19, 14)
callout(s, 0.6, 5.7, 12.1, 1.1, "Code, tests, mesures, schémas et rapport : dépôt GitHub Anaszarrouk/Miniproject", BLUE, 16)
prs.save("deliverables/Presentation_SmartHealth2026.pptx"); print("slides:", n[0])
