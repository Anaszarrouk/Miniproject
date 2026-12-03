// Usage: node scripts/html2pdf.js in.html out.pdf [--header]
const { chromium } = require('playwright'); const path = require('path');
(async () => {
  const [inp, out, hdr] = process.argv.slice(2); const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + path.resolve(inp), { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready);
  const o = { path: out, format: 'A4', printBackground: true, preferCSSPageSize: false };
  if (hdr) { o.displayHeaderFooter = true; o.margin = { top: '14mm', bottom: '12mm', left: '15mm', right: '15mm' };
    o.headerTemplate = `<div style="width:100%;font:8px Inter,sans-serif;color:#5b6b82;padding:0 15mm;display:flex;justify-content:space-between;border-bottom:1px solid #d7e0eb;padding-bottom:3px"><span><b style="color:#0b3b5a">SmartHealth 2026</b> — Dossier d'architecture logicielle</span><span>INSAT · Architectures Modernes</span></div>`;
    o.footerTemplate = `<div style="width:100%;font:8px Inter,sans-serif;color:#5b6b82;padding:0 15mm;display:flex;justify-content:space-between"><span>Anas Zarrouk · Mehdi Lahouimel · Youssef Guiga · Momtez Mdimagh</span><span>Page <span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`;
  } else { o.margin = { top: 0, bottom: 0, left: 0, right: 0 }; }
  await p.pdf(o); await b.close();
})();
