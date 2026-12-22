// Erzeugt die Standbilder des Hero-Kompasses (assets/compass-hero*.webp) aus dem 3D-Modell in
// assets/js/compass-3d.js. Nach jeder Aenderung am Modell ausfuehren, sonst springt das Bild beim Laden wieder.
// Aufruf im Repo-Ordner:  node .claude/scripts/render-kompass.js   (braucht Playwright und Python mit Pillow)
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs'), os = require('os'), path = require('path');
const ROOT = path.resolve(__dirname, '../..');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.webp': 'image/webp' };

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: 1920, height: 1200 }, deviceScaleFactor: 2 });
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url());
    const file = path.join(ROOT, url.pathname === '/' ? 'index.html' : decodeURIComponent(url.pathname));
    if (url.hostname !== 'kompass.test' || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return route.abort();
    return route.fulfill({ body: fs.readFileSync(file), contentType: TYPES[path.extname(file)] || 'application/octet-stream' });
  });
  await page.addInitScript(() => {
    localStorage.setItem('mbcs_consent_v1', 'denied');
    window.__kompassErzwingen = true; // hier rechnet absichtlich der Prozessor
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (type, opts) {
      return original.call(this, type, /webgl/.test(type) ? { ...opts, preserveDrawingBuffer: true, failIfMajorPerformanceCaveat: false } : opts);
    };
    // Bild 0 festhalten, sobald das Skript auf 3D umschaltet
    document.addEventListener('DOMContentLoaded', () => {
      const el = document.getElementById('compass-backdrop');
      new MutationObserver(() => {
        const c = el.querySelector('canvas');
        if (c && el.classList.contains('is-3d') && !window.__bild0) window.__bild0 = c.toDataURL('image/png');
      }).observe(el, { attributes: true, attributeFilter: ['class'] });
    });
  });
  await page.goto('http://kompass.test/', { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__bild0, null, { timeout: 120000 });
  const png = Buffer.from((await page.evaluate(() => window.__bild0)).split(',')[1], 'base64');
  await browser.close();
  const tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'kompass-')), 'bild0.png');
  fs.writeFileSync(tmp, png);
  execFileSync('python3', ['-c', `
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGBA')
for size, name in ((1200, ''), (768, '-768'), (512, '-512')):
    im.resize((size, size), Image.LANCZOS).save(f'{sys.argv[2]}/assets/compass-hero{name}.webp', quality=78, method=6)
`, tmp, ROOT], { stdio: 'inherit' });
  console.log('Standbilder geschrieben (Quelle ' + png.length + ' Bytes)');
})();
