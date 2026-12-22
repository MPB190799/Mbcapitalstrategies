#!/usr/bin/env python3
"""Baut die Liste „Neueste Beiträge" in blog/index.html aus den Artikeldaten.

Hintergrund: Die Liste wurde von Hand gepflegt und stand vom 02.11. bis 22.12.2026 still,
obwohl im Dezember neue Artikel erschienen. Die Startseite war dagegen aktuell.

- Nimmt die ANZAHL jüngsten indexierbaren Artikel (Logik und Titel wie build-archiv.py)
- Datum aus "datePublished"; Artikel mit Datum in der Zukunft werden übersprungen
- Ersetzt nur den Bereich zwischen den Markern NEUESTE:START und NEUESTE:ENDE

Idempotent. Nutzung im Repo-Root: python3 .claude/scripts/build-neueste.py
"""
import datetime
import html
import importlib.util
import os
import re
import sys

ANZAHL = 9
INDEX = "blog/index.html"
START, ENDE = "<!-- NEUESTE:START (build-neueste.py, nicht von Hand pflegen) -->", "<!-- NEUESTE:ENDE -->"
CARD = '''      <a href="{u}" class="neueste-card">
        <span class="neueste-meta">{k} · {d}</span>
        <span class="neueste-titel">{t}</span>
      </a>'''
KATEGORIEN = [
    ("wochenrueckblick", "Wochenrückblick"), ("marktbericht", "Wochenrückblick"),
    ("monatsrueckblick", "Monatsrückblick"), ("depot-update", "Depot-Update"),
    ("finanzfeuer", "Podcast"), ("analyse", "Analyse"),
]

_spec = importlib.util.spec_from_file_location(
    "build_archiv", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build-archiv.py"))
archiv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(archiv)


# Quartalsdetails (EPS, Umsatz, Guidance) sind bezahlte Inhalte (Regel R23) und gehören nicht auf Übersichten.
DETAIL = re.compile(r"\bH?EPS\b|Umsatz|Guidance|Gewinn je Aktie", re.I)


def kurztitel(t):
    """Entfernt den Podcast-Zusatz und kürzt Titel vor dem ersten Quartalsdetail."""
    t = t.split(" | Finanzfeuer")[0]
    m = DETAIL.search(t)
    if m:
        t = re.split(r",(?!\d)|\s[—–]\s", t[:m.start()])[0].rstrip(" :,—–") or t
    return t


def neueste(n=ANZAHL):
    heute = datetime.date.today().isoformat()
    alle = [("-".join(d), u, t) for u, d, t in archiv.articles() if "-".join(d) <= heute]
    alle = [(d, u, kurztitel(t)) for d, u, t in alle]
    return sorted(alle, key=lambda a: (a[0], a[1]), reverse=True)[:n]


def kategorie(url):
    return next((name for teil, name in KATEGORIEN if teil in url), "Artikel")


def main():
    s = open(INDEX, encoding="utf-8").read()
    if START not in s or ENDE not in s:
        sys.exit(f"Marker in {INDEX} nicht gefunden")
    karten = [CARD.format(u=u, k=kategorie(u), d=".".join(reversed(d.split("-"))),
                          t=html.escape(t, quote=False)) for d, u, t in neueste()]
    a, e = s.index(START) + len(START), s.index(ENDE)
    neu = s[:a] + "\n" + "\n".join(karten) + "\n      " + s[e:]
    if neu == s:
        print("Neueste Beiträge sind aktuell.")
        return
    open(INDEX, "w", encoding="utf-8").write(neu)
    print(f"Neueste Beiträge: {len(karten)} Einträge geschrieben.")


if __name__ == "__main__":
    main()
