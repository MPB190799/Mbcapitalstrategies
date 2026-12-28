#!/usr/bin/env python3
"""Repariert zwei Fehler im AdSense-Einbau (läuft vor jedem Deploy, post-publish.sh).

Hintergrund (28.12.2026, AdSense-Bericht 30.11.–27.12.):
  1. CSS blendete Googles Auto-Anzeigen aus. Sie wurden gezählt, waren aber nie sichtbar
     (240 von 567 Impressionen, Sichtbarkeit 0 %). Google verbietet das Ausblenden per
     display:none: https://support.google.com/adsense/answer/1354736
     Nicht gewünschte Formate (z. B. Anker) gehören im AdSense-Konto abgeschaltet.
  2. data-ad-slot="auto" ist keine Anzeigenblock-ID, der Platz bleibt immer leer.

Behebt beides in allen HTML-Seiten und warnt, wenn ein Stylesheet Anzeigen ausblendet.
Aufruf im Repo-Root: python3 .claude/scripts/fix-werbung.py [--check]
--check ändert nichts und endet mit Exit 1, wenn etwas zu reparieren ist.
"""
import glob
import re
import sys

TOP, MID = "3778191657", "1212067635"  # MB-TOP-Ad, MB-MID-Ad

ANZEIGE = r"(?:adsbygoogle|google_anchor|gad-anchor|google-auto-placed)"
# Regel, deren sämtliche Selektoren Anzeigen betreffen und die nur display:none setzt.
VERSTECKT = re.compile(
    r"(?:(?<=[}>;/])|^)[^{}<>;/]*" + ANZEIGE + r"[^{}<>;]*\{\s*display\s*:\s*none\s*(?:!important)?\s*;?\s*\}",
    re.M)
STYLE = re.compile(r"(<style\b[^>]*>)(.*?)(</style>)", re.S | re.I)
SLOT = re.compile(r'data-ad-slot="([^"]*)"')


def ohne_verstecken(css):
    # Druckansicht darf Anzeigen ausblenden, deshalb @media print unangetastet lassen.
    teile = re.split(r"(@media\s+print\s*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\})", css)
    return "".join(t if i % 2 else VERSTECKT.sub("", t) for i, t in enumerate(teile))


def repariere(s):
    s = STYLE.sub(lambda m: m[1] + ohne_verstecken(m[2]) + m[3], s)
    vergeben = set(SLOT.findall(s))

    def slot(m):
        if m[1].isdigit():
            return m[0]
        neu = MID if TOP in vergeben else TOP
        vergeben.add(neu)
        return 'data-ad-slot="%s"' % neu

    return SLOT.sub(slot, s)


def main():
    nur_pruefen = "--check" in sys.argv
    geaendert, css_fehler = [], []
    for f in sorted(glob.glob("**/*.html", recursive=True)):
        with open(f, encoding="utf-8", errors="surrogateescape", newline="") as h:
            alt = h.read()
        neu = repariere(alt)
        if neu != alt:
            geaendert.append(f)
            if not nur_pruefen:
                with open(f, "w", encoding="utf-8", errors="surrogateescape", newline="") as h:
                    h.write(neu)
    for f in sorted(glob.glob("**/*.css", recursive=True)):
        css = open(f, encoding="utf-8", errors="replace").read()
        if ohne_verstecken(css) != css:
            css_fehler.append(f)
            print("::warning::%s blendet AdSense-Anzeigen aus (Richtlinienverstoß)" % f)
    print("Werbung: %d Seiten %s, %d Stylesheets mit Fehler"
          % (len(geaendert), "zu reparieren" if nur_pruefen else "repariert", len(css_fehler)))
    return 1 if css_fehler or (nur_pruefen and geaendert) else 0


if __name__ == "__main__":
    sys.exit(main())
