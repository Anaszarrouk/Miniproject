"""Rapport PDF : pandoc (MD -> HTML) + CSS + page de garde + sommaire paginé, rendu par Chromium.
Usage : python3 scripts/build_report_pdf.py
Logo : déposer le logo officiel dans docs/images/logo_insat.png (sinon un monogramme typographique est utilisé)."""
import html, pathlib, re, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; TMP = ROOT / ".scratch"; TMP.mkdir(exist_ok=True)
css = (ROOT / "scripts/report.css").read_text(encoding="utf-8")
body = subprocess.run(["pandoc", "-f", "markdown", "-t", "html5", "--wrap=none", "--no-highlight", str(ROOT / "docs/rapport/RAPPORT.md")],
                      capture_output=True, text=True, check=True, cwd=ROOT / "docs/rapport").stdout
body = body.replace('src="../images/', f'src="file://{ROOT}/docs/images/')
# l'attribut {width=..} de pandoc est ignoré : la mise en page est pilotée par le CSS
body = re.sub(r'(<img [^>]*?) style="[^"]*"', r"\1", body)
KPIS = """<div class="kpis">
<div class="kpi g"><b>100 %</b><span>de validations réussies en EDA contre 98,03 % en REST synchrone, panne notification (simulation)</span></div>
<div class="kpi g"><b>p99 62 ms</b><span>contre 2 043 ms en synchrone sous panne partielle</span></div>
<div class="kpi"><b>5,7 ms</b><span>p95 de l'API au niveau composant (local, sans réseau)</span></div>
<div class="kpi r"><b>−67 %</b><span>coût cloud estimé à 1 M d'utilisateurs (hypothèses FinOps)</span></div></div>"""
body = body.replace("<p><strong>Ce qui a été réalisé</strong>", KPIS + "<p><strong>Ce qui a été réalisé</strong>", 1)
body = body.replace("<h1", "<h1", 1)

# --- sommaire à deux passes ---
heads = [(m.group(1), re.sub(r"<[^>]+>", "", m.group(3)).strip()) for m in re.finditer(r"<h([12]) id=\"([^\"]+)\">(.*?)</h\1>", body)]
heads = [(lvl, txt) for (lvl, txt) in [(m.group(1), re.sub(r"<[^>]+>", "", m.group(3)).strip()) for m in re.finditer(r"<h([12]) id=\"([^\"]+)\">(.*?)</h\1>", body)]]
def toc_html(pages):
    items = "".join(f'<li class="l{l}"><span class="t">{html.escape(t)}</span><span class="n">{pages.get(t, "")}</span></li>' for l, t in heads)
    return f'<div class="toc"><h1 class="nobreak">Sommaire</h1><ol>{items}</ol></div>'
def page_doc(inner): return f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><style>{css}</style></head><body>{inner}</body></html>'

logo_path = ROOT / "docs/images/logo_insat.png"
logo = (f'<img src="file://{logo_path}" alt="INSAT">' if logo_path.exists() else
        '<div class="wm">INSAT<small>Institut National des Sciences Appliquées et de Technologie</small></div>')
cover = f"""<div class="cover"><div class="band"></div>
<div class="logo">{logo}</div>
<div class="kicker">Module · Architectures Modernes — des fondations aux tendances</div>
<div class="title"><h1>SmartHealth <span>2026</span></h1>
<p>Dossier d'architecture logicielle d'une plateforme de télé-médecine connectée : conception, implémentation de référence et validation.</p>
<div class="tags"><i>Hexagonale</i><i>EDA</i><i>CQRS</i><i>RAG + MCP</i><i>Zero-Trust</i><i>OpenTelemetry</i><i>FinOps / Green IT</i></div></div>
<div class="team"><h3>Réalisé par</h3><ul><li>Anas Zarrouk</li><li>Mehdi Lahouimel</li><li>Youssef Guiga</li><li>Momtez Mdimagh</li></ul></div>
<div class="foot"><div><b>INSAT</b> — Institut National des Sciences Appliquées et de Technologie<br>Décembre 2026</div><div style="text-align:right">Code &amp; données :<br><b>github.com/Anaszarrouk/Miniproject</b></div></div></div>"""

def render(name, inner, header):
    h = TMP / f"{name}.html"; h.write_text(page_doc(inner), encoding="utf-8"); out = TMP / f"{name}.pdf"
    subprocess.run(["node", str(ROOT / "scripts/html2pdf.js"), str(h), str(out)] + (["--header"] if header else []), check=True, cwd=ROOT); return out
cover_pdf = render("cover", cover, False)
# passe 1 : mesurer les pages (sommaire sans numéros, même hauteur)
first = render("body1", toc_html({}) + body, True)
def page_map(pdf, n_toc_pages=1):
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
    texts = [subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), "-layout", str(pdf), "-"], capture_output=True, text=True).stdout for i in range(1, n + 1)]
    pages, start = {}, n_toc_pages
    for _, t in heads:
        key = re.sub(r"\s+", " ", t)
        for i in range(start, n):
            if key in re.sub(r"\s+", " ", texts[i]):
                pages[t] = i + 1; start = i; break
    return pages
pages = page_map(first)
final = render("body2", toc_html(pages) + body, True)
pages2 = page_map(final)
if pages2 != pages: final = render("body3", toc_html(pages2) + body, True)
out = ROOT / "deliverables/Rapport_SmartHealth2026.pdf"
subprocess.run(["pdfunite", str(cover_pdf), str(final), str(out)], check=True)
print(out, subprocess.run(["pdfinfo", str(out)], capture_output=True, text=True).stdout.split("Pages:")[1].split()[0], "pages")
