// Regressionstest 17.12.2026: Die 3 Rechnerseiten ohne nav.js senden ihr Brevo-Formular ueber den
// Anmelde-Worker mit Quelle. Laedt nur die lokal eingebundenen Skripte (/assets/js/*) der Seite.
// Aufruf: node .claude/tests/nl-quelle-en-test.mjs   (jsdom via NODE_PATH)
import fs from 'fs';
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { JSDOM } = require('jsdom');
const root = new URL('../../', import.meta.url).pathname;
let ok = 0, fail = 0;
const check = (n, c) => { c ? ok++ : fail++; console.log((c ? 'OK  ' : 'ROT ') + n); };
for (const name of ['dividend-calculator', 'dividend-snowball', 'shipping-cashflow']) {
  const roh = fs.readFileSync(root + 'tools/' + name + '.html', 'utf8');
  const srcs = [...roh.matchAll(/<script[^>]*src="(\/assets\/js\/[^"?]+)/g)].map(m => m[1]);
  const html = roh.replace(/<script[\s\S]*?<\/script>/gi, '');
  const dom = new JSDOM(html, { url: 'https://mbcapitalstrategies.com/tools/' + name + '.html?ref=yt-test', runScripts: 'outside-only' });
  const w = dom.window, calls = [];
  w.fetch = (u, o) => { calls.push(JSON.parse(o.body)); return Promise.resolve({ json: () => Promise.resolve({ ok: true }) }); };
  w.HTMLFormElement.prototype.submit = function () {};
  for (const s of srcs) { try { w.eval(fs.readFileSync(root + s.slice(1), 'utf8')); } catch (e) {} }
  w.document.dispatchEvent(new w.Event('DOMContentLoaded'));
  const f = w.document.querySelector('form[action*="sibforms.com/serve"]');
  f.querySelector('input[name="EMAIL"]').value = 'test@example.org';
  f.dispatchEvent(new w.Event('submit', { cancelable: true, bubbles: true }));
  await new Promise(r => setTimeout(r, 20));
  check(name + ': genau ein Worker-Aufruf', calls.length === 1);
  check(name + ': Quelle seite-tools-' + name + '-yt-test', calls[0] && calls[0].source === 'seite-tools-' + name + '-yt-test');
}
console.log(`${ok}/${ok + fail} gruen`);
process.exit(fail ? 1 : 0);
