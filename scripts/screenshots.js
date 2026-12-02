// Captures de la console de démonstration (Playwright). Usage : node scripts/screenshots.js http://localhost:8765
const { chromium } = require('playwright');
const base = process.argv[2] || 'http://localhost:8765';
const out = 'docs/images/';
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1500, height: 1050 }, deviceScaleFactor: 2 });
  await p.goto(base); await p.waitForTimeout(800);
  await p.screenshot({ path: out + 'shot_01_console_initiale.png' });
  const click = async (txt) => { await p.getByRole('button', { name: txt }).click(); await p.waitForTimeout(700); };
  await click(/1 · Planifier/);
  await p.screenshot({ path: out + 'shot_02_commande_modele_lecture_vide.png' });
  await click(/2 · Drainer/);
  await p.screenshot({ path: out + 'shot_03_projection_cqrs.png' });
  await click(/3 · Valider/);
  await click(/2 · Drainer/);
  await click(/4 · Panne/);
  await p.screenshot({ path: out + 'shot_04_resilience_dlq.png' });
  await click(/5 · IoT/); await click(/6 · Assistant/); await click(/7 · Accès/);
  await p.screenshot({ path: out + 'shot_05_zero_trust_refus.png' });
  await p.reload(); await p.waitForTimeout(500);
  await p.getByRole('button', { name: /Exécuter le scénario complet/ }).click(); await p.waitForTimeout(3500);
  await p.screenshot({ path: out + 'shot_06_scenario_complet.png', fullPage: true });
  // résultat assistant IA zoomé
  await b.close();
})();
