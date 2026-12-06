#!/usr/bin/env python3
"""
add_glass_css.py — bindet das Glass-Designsystem (/assets/css/glass.css) auf allen
Unterseiten ein und repariert den Consent-Snippet-Bug.

- Fügt <link rel="stylesheet" href="/assets/css/glass.css?v=N"> als LETZTES Stylesheet
  vor </head> ein (bzw. vor <body>, falls </head> fehlt).
- Übersprungen: index.html (Startseite hat eigenes Design), Redirect-Stubs (meta refresh),
  Google-Verifikationsdateien.
- Idempotent: vorhandener Link wird nur auf die aktuelle Version gesetzt.
- Consent-Fix: Eine Zeile `var mbcsExistingConsent = ...;` die AUSSERHALB eines <script>
  steht (direkt nach dem gtag-Loader), wird in <script>…</script> eingeschlossen. Sonst
  wirft der folgende gtag('consent','default',…)-Aufruf einen ReferenceError und die Zeile
  erscheint als sichtbarer Text.

Aufruf: python3 add_glass_css.py   (aus dem Repo-Root)
"""
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
VERSION = 3
LINK = f'<link rel="stylesheet" href="/assets/css/glass.css?v={VERSION}">'
LINK_RE = re.compile(r'<link rel="stylesheet" href="/assets/css/glass\.css\?v=\d+">')
BARE_CONSENT_LINE_RE = re.compile(r'^([ \t]*)(var mbcsExistingConsent = \(function\(\)\{.*?\}\)\(\);)[ \t]*$', re.M)
# Inline-Skripte alter Kopfzeilen, die auf entfernte Nav-Elemente zugreifen -> null-sicher
NAV_JS_RE = re.compile(r"document\.getElementById\('(navHamburger|navMobile|navToggle)'\)\.addEventListener\(")


def outside_script(html, pos):
    """True, wenn pos nicht innerhalb eines <script>…</script>-Blocks liegt."""
    last_open = html.rfind('<script', 0, pos)
    if last_open < 0:
        return True
    return html.rfind('</script>', last_open, pos) >= 0


def fix_bare_consent(html):
    out, last = [], 0
    for m in BARE_CONSENT_LINE_RE.finditer(html):
        if outside_script(html, m.start()):
            out.append(html[last:m.start()] + m.group(1) + '<script>' + m.group(2) + '</script>')
            last = m.end()
    out.append(html[last:])
    return ''.join(out)
FOOTER_HTML = """<footer class="site-footer">
  <div class="footer-inner">
    <div class="footer-col">
      <h4>MB Capital Strategies</h4>
      <a href="/">Startseite</a>
      <a href="/ueber-marco-bozem/">Über Marco Bozem</a>
      <a href="/depot-strategie/">Depot-Strategie</a>
    </div>
    <div class="footer-col">
      <h4>Inhalte &amp; Tools</h4>
      <a href="/blog/">Alle Analysen</a>
      <a href="/rechner/">Finanzrechner</a>
      <a href="/glossar/">Glossar</a>
    </div>
    <div class="footer-col">
      <h4>Rechtliches</h4>
      <a href="/impressum.html">Impressum</a>
      <a href="/datenschutz.html">Datenschutz</a>
      <a href="/affiliate-offenlegung.html">Affiliate-Offenlegung</a>
    </div>
  </div>
  <div class="footer-bottom">
    <span>&copy; 2026 MB Capital Strategies &middot; Marco Bozem</span>
    <span>Keine Anlageberatung &middot; Alle Angaben ohne Gewähr</span>
  </div>
</footer>"""

# Kühle Blau-Schwarz-Töne älterer Vorlagen -> warme Startseiten-Palette (nur dunkle Flächenfarben)
WARM_MAP = {
    '0d1117': '14120f', '0e1117': '14120f', '0f1115': '0c0b09', '1a1a2e': '1d1a15',
    '151821': '151310', '0f0f1a': '12100d', '1a1d23': '1d1a15', '080810': '0c0b09',
    '1a1f2b': '1d1a15', '050508': '0c0b09', '0c0e16': '151310', '111420': '1a1712',
    '161719': '151310', '0e0f11': '0c0b09', '1e2022': '1d1a15', '26292c': '26221b',
    '0d1127': '14120f', '0a0a14': '0c0b09', '0d0f13': '12100d', '0f1822': '151310',
}
WARM_RE = re.compile(r'#(' + '|'.join(WARM_MAP) + r')\b', re.I)

ORPHAN_EXCLUDE = ('insider/', 'newsletter/', 'earnings-archive/', 'community/', 'investingpro-', 'newsletter-sample', 'musterbericht-')
SKIP_DIRS = {'.git', 'node_modules', '.claude', '.github'}


def balanced_end(html, start, tag):
    """Index after the matching </tag> for the element starting at `start`."""
    depth = 0
    for m in re.finditer(r'<(/?)%s\b[^>]*>' % tag, html[start:], re.I):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return start + m.end()
    return -1


SKIPPABLE = re.compile(
    r'\s+|<!--.*?-->|<script\b.*?</script>|<noscript\b.*?</noscript>|<ins\b.*?</ins>'
    r'|<div[^>]*(?:reading-progress|progress-bar|scroll-progress)[^>]*>\s*</div>',
    re.S | re.I)


def is_nav_like(tag, open_tag, block):
    low = open_tag.lower()
    if 'breadcrumb' in low:
        return False
    if tag == 'nav':
        cls = re.search(r'class="([^"]*)"', open_tag)
        classes = cls.group(1).split() if cls else []
        if any(c in ('navbar', 'site-nav', 'nav', 'main-nav', 'top-nav', 'nav-main', 'nav-luxe', 'blog-nav', 'site-header') for c in classes):
            return True
        if 'id="main-nav"' in open_tag or 'id="navbar"' in open_tag:
            return True
        label = re.search(r'aria-label="([^"]*)"', open_tag)
        return bool(label and re.search(r'site|main|primary|navigation', label.group(1), re.I))
    # header
    return '<h1' not in block.lower() and block.lower().count('<a ') >= 2 and len(block) < 8000



def replace_leading_nav(html, placeholder):
    """Ersetzt den/die führenden Navigationsblöcke nach <body> durch placeholder (oder fügt ihn ein)."""
    body = re.search(r'<body[^>]*>', html)
    if not body:
        return html
    pos = body.end()
    removed = []
    while True:
        m = SKIPPABLE.match(html, pos)
        if m and m.end() > pos:
            pos = m.end(); continue
        hd = re.match(r'<div\b[^>]*display:\s*none[^>]*>', html[pos:], re.I)
        if hd:
            end = balanced_end(html, pos, 'div')
            if end > 0:
                pos = end; continue
        t = re.match(r'<(nav|header)\b[^>]*>', html[pos:], re.I)
        if not t:
            break
        tag = t.group(1).lower(); end = balanced_end(html, pos, tag)
        if end < 0:
            break
        if not is_nav_like(tag, t.group(0), html[pos:end]):
            break
        removed.append((pos, end)); pos = end
    if removed:
        for st, en in reversed(removed[1:]):
            html = html[:st] + html[en:]
        st, en = removed[0]
        return html[:st] + placeholder + html[en:]
    return html[:body.end()] + '\n' + placeholder + html[body.end():]


def should_skip(rel, html):
    if rel == 'index.html':
        return True
    if re.match(r'google[0-9a-f]+\.html$', os.path.basename(rel)):
        return True
    if 'http-equiv="refresh"' in html:
        return True
    return False


def process(path, rel):
    with open(path, encoding='utf-8') as f:
        html = f.read()
    if should_skip(rel, html):
        return None
    orig = html

    # Consent-Snippet reparieren
    html = fix_bare_consent(html)
    html = NAV_JS_RE.sub(lambda m: "(document.getElementById('%s')||{addEventListener:function(){}}).addEventListener(" % m.group(1), html)

    # Verwaiste Seiten (ohne gemeinsames Stylesheet) an das Seitensystem anhängen:
    # Basis-Stylesheet, Nav-Platzhalter und nav.js (Navigation + Cookie-Banner).
    # Funnel-/Sonderseiten mit bewusst eigenem Layout bleiben unberührt.
    if 'blog/styles' not in html and not rel.startswith(ORPHAN_EXCLUDE):
        base_link = '<link rel="stylesheet" href="/blog/styles.min.css?v=5">'
        # muss VOR glass.css stehen, damit die Glas-Schicht gewinnt
        m = LINK_RE.search(html)
        if m:
            html = html[:m.start()] + base_link + '\n' + html[m.start():]
        elif '</head>' in html:
            html = html.replace('</head>', base_link + '\n</head>', 1)
        if not re.search(r'<(nav|header)[^>]*class="nav"', html):
            html = re.sub(r'(<body[^>]*>)', r'\1\n<nav class="nav"></nav>', html, count=1)
        if not re.search(r'<script[^>]+src="[^"]*/nav(?:\.min)?\.js', html):
            html = html.replace('</body>', '<script src="/assets/js/nav.min.js" defer></script>\n</body>', 1)

    # Seiten mit eigener statischer Kopfzeile, aber ohne nav.js: kanonische Navigation,
    # Cookie-Banner und Autoren-Box fehlen dort. Kopfzeile -> Platzhalter, nav.js laden.
    # Kriterium ist das echte <script src> bzw. ein echtes nav.nav/header.nav-Element —
    # nicht das Wort "nav.js", das auch in HTML-Kommentaren vorkommt.
    if not rel.startswith(ORPHAN_EXCLUDE):
        has_navjs = re.search(r'<script[^>]+src="[^"]*/nav(?:\.min)?\.js', html)
        has_slot = re.search(r'<(nav|header)\b[^>]*class="nav"', html)
        if not has_slot:
            html = replace_leading_nav(html, '<nav class="nav"></nav>')
        if not has_navjs:
            html = html.replace('</body>', '<script src="/assets/js/nav.min.js" defer></script>\n</body>', 1)

    # Impressum muss überall leicht erreichbar sein: Seiten ohne Impressum-Link
    # bekommen den Standard-Footer (statisch, nicht per JS).
    if 'impressum' not in html.lower() and '</body>' in html:
        idx = html.rfind('</body>')
        # vor die abschließenden <script>-Tags setzen, falls vorhanden
        tail = re.search(r'(\s*<script[^>]*>(?:</script>)?\s*)*</body>', html[:idx + 7])
        pos = tail.start() if tail else idx
        html = html[:pos] + '\n' + FOOTER_HTML + '\n' + html[pos:]

    # Warme Palette auch in fest einprogrammierten Inline-/Seiten-Stilen
    html = WARM_RE.sub(lambda m: '#' + WARM_MAP[m.group(1).lower()], html)
    html = re.sub(r'rgba\(\s*5\s*,\s*5\s*,\s*8\s*,', 'rgba(12,11,9,', html)

    # Verwaiste Tags der stillgelegten Glow-Schicht entfernen (Dateien existieren nicht mehr)
    html = re.sub(r'\n?<link[^>]+/assets/css/glow\.css[^>]*>', '', html)
    html = re.sub(r'\n?<script[^>]+/assets/js/glow\.js[^>]*></script>', '', html)

    # Helle Inline-Boxen (#f8f9fa/#fff3cd) passen nicht ins dunkle Theme (heller Text auf Hell)
    html = re.sub(r'background:\s*#f8f9fa;', 'background:rgba(212,175,55,0.06);border-radius:10px;', html, flags=re.I)
    html = re.sub(r'background:\s*#fff3cd;', 'background:rgba(212,175,55,0.08);', html, flags=re.I)

    # Glass-CSS einbinden / Version aktualisieren
    if 'data-inline-von="/assets/css/glass.css' in html:
        pass  # 06.12.2026: glass.css steht inline (LCP Rechner-Seiten, MBC-88267) - kein render-blockender Link
    elif LINK_RE.search(html):
        html = LINK_RE.sub(LINK, html)
    elif '</head>' in html:
        html = html.replace('</head>', LINK + '\n</head>', 1)
    elif '<body' in html:
        html = html.replace('<body', LINK + '\n<body', 1)
    else:
        print(f'WARN kein </head>/<body>: {rel}', file=sys.stderr)

    if html != orig:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(html)
        return True
    return False


def main():
    changed = skipped = same = 0
    for root, dirs, files in os.walk(BASE):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if not name.endswith('.html'):
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, BASE)
            r = process(path, rel)
            if r is None:
                skipped += 1
            elif r:
                changed += 1
            else:
                same += 1
    print(f'geändert: {changed}, unverändert: {same}, übersprungen: {skipped}')


if __name__ == '__main__':
    main()
