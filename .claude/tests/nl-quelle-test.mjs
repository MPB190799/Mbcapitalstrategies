// Regressionstest Funnel 17.12.2026: Brevo-Formulare ausserhalb /insider/ senden ueber den
// Anmelde-Worker mit Quelle (SOURCE). Aufruf: node .claude/tests/nl-quelle-test.mjs [nav.min.js]
// Braucht jsdom (NODE_PATH oder lokales node_modules).
import fs from 'fs';
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { JSDOM } = require('jsdom');
const root = new URL('../../', import.meta.url).pathname;
const navPfad = process.argv[2] || root + 'assets/js/nav.min.js';
const nav = fs.readFileSync(navPfad, 'utf8');
let ok = 0, fail = 0;
const check = (name, cond) => { cond ? ok++ : fail++; console.log((cond ? 'OK  ' : 'ROT ') + name); };

async function lauf(seite, url, antwort) {
  const html = fs.readFileSync(root + seite, 'utf8').replace(/<script[\s\S]*?<\/script>/gi, '');
  const dom = new JSDOM(html, { url, runScripts: 'outside-only' });
  const w = dom.window, calls = []; let nativ = 0;
  w.fetch = (u, o) => { calls.push({ u, body: JSON.parse(o.body) });
    return antwort === 'fehler' ? Promise.reject(new Error('netz')) : Promise.resolve({ json: () => Promise.resolve(antwort) }); };
  w.HTMLFormElement.prototype.submit = function () { nativ++; };
  try { w.eval(nav); } catch (e) { /* nav-Teile ohne DOM-API duerfen scheitern */ }
  w.document.dispatchEvent(new w.Event('DOMContentLoaded'));
  const f = w.document.querySelector('form[action*="sibforms.com/serve"]');
  f.querySelector('input[name="EMAIL"]').value = 'test@example.org';
  const ev = new w.Event('submit', { cancelable: true, bubbles: true });
  f.dispatchEvent(ev);
  await new Promise(r => setTimeout(r, 20));
  return { calls, nativ, prevented: ev.defaultPrevented, formDa: !!w.document.querySelector('form[action*="sibforms.com/serve"]'),
           status: (w.document.querySelector('[role=status]') || {}).textContent || '' };
}

let r = await lauf('glossar/kgv.html', 'https://mbcapitalstrategies.com/glossar/kgv.html?ref=yt-abc', { ok: true });
check('Glossar: Worker wird aufgerufen', r.calls.length === 1);
check('Glossar: Quelle seite-glossar-kgv-yt-abc', r.calls[0] && r.calls[0].body.source === 'seite-glossar-kgv-yt-abc');
check('Glossar: Erfolgsmeldung statt Formular', !r.formDa && /bestätige/.test(r.status));

r = await lauf('podcast/index.html', 'https://mbcapitalstrategies.com/podcast/', { ok: false, msg: 'bereits eingetragen' });
check('Podcast: Quelle seite-podcast', r.calls[0] && r.calls[0].body.source === 'seite-podcast');
check('Podcast: bereits-eingetragen-Meldung', /schon eingetragen/.test(r.status));

r = await lauf('glossar/kgv.html', 'https://mbcapitalstrategies.com/glossar/kgv.html', 'fehler');
check('Worker aus: Rueckfall auf normalen Brevo-Versand', r.nativ === 1);

r = await lauf('insider/index.html', 'https://mbcapitalstrategies.com/insider/', { ok: true });
check('/insider/ bleibt beim eigenen Block (kein zweiter Aufruf aus nav)', r.calls.length === 0);

console.log(`${ok}/${ok + fail} gruen`);
process.exit(fail ? 1 : 0);
