#!/usr/bin/env bash
# Génère le rapport DOCX + PDF depuis docs/rapport/RAPPORT.md
set -e
cd "$(dirname "$0")/.."
(cd docs/rapport && pandoc RAPPORT.md -o ../../deliverables/Rapport_SmartHealth2026.docx --toc --toc-depth=2 --metadata toc-title="Table des matières" --resource-path=.)
python3 scripts/style_docx.py deliverables/Rapport_SmartHealth2026.docx
(cd deliverables && soffice --headless --convert-to pdf Rapport_SmartHealth2026.docx >/dev/null 2>&1)
