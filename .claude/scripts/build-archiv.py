#!/usr/bin/env python3
"""Trägt fehlende Blog-Artikel ins Blog-Archiv (blog/archiv.html) ein.

Hintergrund: Das Archiv wurde von Hand gepflegt und stand vom 03.09. bis 02.12.2026
still — 32 neue Artikel hatten dadurch keinen einzigen internen Link.

- Nimmt jeden indexierbaren Artikel aus blog/*.html (kein noindex, kein Redirect),
  der im Archiv noch nicht verlinkt ist
- Datum aus "datePublished" (JSON-LD), Titel aus <title> (ohne " | MB Capital …")
- Sortiert ihn absteigend nach Datum in den passenden Jahresblock ein
  (legt einen neuen Jahresblock an, z. B. für 2027)
- Räumt vorhandene Einträge auf: Weiterleitungen, fehlende Seiten und doppelte
  Einträge derselben Seite fliegen raus, geänderte Titel werden übernommen
- Aktualisiert die Zähler (pro Jahr, gesamt, "alle N Beiträge" in blog/index.html)

Idempotent. Nutzung im Repo-Root: python3 .claude/scripts/build-archiv.py
"""
import glob
import html
import os
import re

ARCHIV = "blog/archiv.html"
INDEX = "blog/index.html"
SKIP = {"blog/index.html", "blog/archiv.html"}
LI = ('<li style="display:flex;gap:12px;align-items:baseline;border-bottom:1px solid rgba(255,255,255,.06);'
      'padding:7px 0"><span style="font-family:ui-monospace,monospace;font-size:.78rem;color:#8a92a8;'
      'flex:0 0 auto;min-width:92px">{d}</span><a href="{u}" style="color:#f0f1f5;text-decoration:none;'
      'font-size:.98rem">{t}</a></li>')
YEAR_H2 = re.compile(r'(<h2[^>]*>)(\d{4}) (<span[^>]*>)(\d+) Beitr(?:äge|ag)(</span></h2>)')


def n_beitraege(n):
    return f"{n} Beitrag" if n == 1 else f"{n} Beiträge"


def articles():
    for f in sorted(glob.glob("blog/*.html")):
        if f in SKIP:
            continue
        s = open(f, encoding="utf-8").read()
        if 'http-equiv="refresh"' in s or re.search(r'name="robots" content="[^"]*noindex', s):
            continue
        dp = re.search(r'"datePublished"\s*:\s*"(\d{4})-(\d{2})-(\d{2})', s)
        t = re.search(r"<title>([^<]*)</title>", s)
        if not dp or not t:
            continue
        title = html.unescape(t.group(1)).split(" | MB Capital")[0].strip()
        yield "/" + f, dp.groups(), title


def key(li):
    d = re.search(r">(\d\d)\.(\d\d)\.(\d{4})<", li)
    return f"{d[3]}-{d[2]}-{d[1]}" if d else "0000"


def aufraeumen(a, art):
    """Entfernt Einträge auf Weiterleitungen/fehlende Seiten und Dubletten, gleicht Titel an."""
    weg = 0
    gesehen = set()
    # Dubletten: Eintrag mit dem Veröffentlichungsdatum des Artikels gewinnt
    richtig = {u for u, (dat, _) in art.items()
               if re.search(re.escape(dat) + r'</span><a href="' + re.escape(u) + '"', a)}

    def pruefe(m):
        nonlocal weg
        li = m.group(0)
        l = re.search(r'<a href="(/blog/[^"#?]+)"([^>]*)>(.*?)</a>', li, re.S)
        if not l:
            return li
        u = l.group(1)
        if u not in art:
            f = u.lstrip("/")
            if os.path.exists(f) and 'http-equiv="refresh"' not in open(f, encoding="utf-8").read():
                return li  # z. B. Artikel ohne Datum: unverändert lassen
            weg += 1
            return ""
        dat, title = art[u]
        if u in gesehen or (u in richtig and f">{dat}<" not in li):
            weg += 1
            return ""
        gesehen.add(u)
        # Bewusst gekürzte Titel behalten (R23: keine Quartalsdetails im Archiv)
        if title.startswith(html.unescape(l.group(3)).strip()):
            return li
        return li.replace(l.group(0), f'<a href="{u}"{l.group(2)}>{html.escape(title, quote=False)}</a>')

    start = YEAR_H2.search(a).start()
    kopf, rest = a[:start], a[start:]
    rest = re.sub(r"[ \t]*<li\b.*?</li>\n?", pruefe, rest, flags=re.S)
    a = kopf + rest

    def zaehle(m):
        ul_s = a.index("<ul", m.end())
        n = a.count("<li", ul_s, a.index("</ul>", ul_s))
        return f"{m.group(1)}{m.group(2)} {m.group(3)}{n_beitraege(n)}{m.group(5)}"

    return YEAR_H2.sub(zaehle, a), weg


def main():
    vorher = a = open(ARCHIV, encoding="utf-8").read()
    alle = list(articles())
    a, weg = aufraeumen(a, {u: (f"{d}.{m}.{y}", t) for u, (y, m, d), t in alle})
    if weg:
        print(f"{weg} veraltete oder doppelte Einträge entfernt")
    linked = set(re.findall(r'href="(/blog/[^"#?]+)"', a))
    new = {}
    for u, (y, m, d), title in alle:
        if u in linked:
            continue
        new.setdefault(y, []).append(LI.format(d=f"{d}.{m}.{y}", u=u, t=html.escape(title, quote=False)))
    if not new and a == vorher:
        print("Archiv ist aktuell.")
        return

    for year, items in new.items():
        h = None
        for mm in YEAR_H2.finditer(a):
            if mm.group(2) == year:
                h = mm
        if h is None:
            # neuen Jahresblock vor dem jüngsten bestehenden Jahr anlegen (Kopie seiner Struktur)
            first = YEAR_H2.search(a)
            sec_start = a.rfind("<section", 0, first.start())
            sec_end = a.index("</section>", first.end()) + len("</section>")
            tpl = a[sec_start:sec_end]
            ul_s = tpl.index("<ul")
            ul_b = tpl.index(">", ul_s) + 1
            ul_e = tpl.index("</ul>", ul_b)
            tpl = tpl[:ul_b] + "\n    " + tpl[ul_e:]
            tpl = YEAR_H2.sub(lambda x: f"{x.group(1)}{year} {x.group(3)}{n_beitraege(0)}{x.group(5)}", tpl, count=1)
            a = a[:sec_start] + tpl + "\n  " + a[sec_start:]
            h = next(mm for mm in YEAR_H2.finditer(a) if mm.group(2) == year)
        ul_s = a.index("<ul", h.end())
        ul_b = a.index(">", ul_s) + 1
        ul_e = a.index("</ul>", ul_b)
        old = re.findall(r"<li\b.*?</li>", a[ul_b:ul_e], re.S)
        allitems = sorted(old + items, key=key, reverse=True)
        body = "\n" + "\n".join("      " + li for li in allitems) + "\n    "
        a = a[:ul_b] + body + a[ul_e:]
        a = a[:h.start()] + f"{h.group(1)}{year} {h.group(3)}{n_beitraege(len(allitems))}{h.group(5)}" + a[h.end():]
        print(f"{year}: +{len(items)} Artikel")

    total = sum(int(mm.group(4)) for mm in YEAR_H2.finditer(a))
    a = re.sub(r'(<p[^>]*>)\d+ Beiträge(</p>)', lambda x: f"{x.group(1)}{total} Beiträge{x.group(2)}", a, count=1)
    open(ARCHIV, "w", encoding="utf-8").write(a)
    try:
        i = open(INDEX, encoding="utf-8").read()
        i2 = re.sub(r"alle \d+ Beiträge nach Jahr", f"alle {total} Beiträge nach Jahr", i)
        if i2 != i:
            open(INDEX, "w", encoding="utf-8").write(i2)
    except FileNotFoundError:
        pass
    print(f"Archiv gesamt: {total} Beiträge")


if __name__ == "__main__":
    main()
