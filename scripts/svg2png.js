const { chromium } = require('playwright'); const fs = require('fs');
(async () => { const b = await chromium.launch();
  for (const f of fs.readdirSync('.scratch').filter(f => f.endsWith('.svg'))) {
    const svg = fs.readFileSync('.scratch/' + f, 'utf8'); const [w, h] = svg.match(/width="(\d+)" height="(\d+)"/).slice(1).map(Number);
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
    await p.setContent(`<body style="margin:0">${svg}</body>`); await p.screenshot({ path: 'docs/images/' + f.replace('.svg', '.png') }); await p.close(); }
  await b.close(); })();
