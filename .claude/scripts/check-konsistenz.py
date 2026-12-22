#!/usr/bin/env python3
"""Findet Widersprüche ZWISCHEN Seiten und veraltete Angaben.

Hintergrund (22.12.2026): Die übrigen Prüfungen sehen immer nur eine Seite. Deshalb blieb
unbemerkt, dass Startseite und Über-mich-Seite verschiedene Analyse-Zahlen nannten, llms.txt
ein anderes Startjahr hatte und die Blogliste sieben Wochen alt war.

Geprüft wird:
  1. Startjahr als Investor: Über-mich-Seite = llms.txt
  2. „N+ Aktien-Analysen" nennt überall dieselbe Zahl
  3. „Neueste Beiträge" im Blog enthält den jüngsten Artikel
  4. <title> ist nicht mitten im Satz abgeschnitten (kürzer als die H1, endet auf Funktionswort)
  5. „Stand"/„Text aktualisiert" oben auf Bestenlisten ist höchstens MAX_TAGE alt

Aufruf im Repo-Root: python3 .claude/scripts/check-konsistenz.py [--strict]
Meldet Warnungen; mit --strict Exit 1 bei Befunden.
"""
import datetime
import glob
import html
import importlib.util
import os
import re
import sys

MAX_TAGE = 120
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
          "Oktober", "November", "Dezember"]
ABGESCHNITTEN = re.compile(r"\b(ein|eine|der|die|das|den|dem|und|oder|aber|ist|is|mit|von|für|zu|im|in)$")

_spec = importlib.util.spec_from_file_location(
    "build_neueste", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build-neueste.py"))
neueste = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(neueste)


def lies(f):
    return open(f, encoding="utf-8", errors="replace").read()


def text(s):
    s = re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1>", " ", s, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))


def pruefe():
    ueber = text(lies("ueber-marco-bozem/index.html"))
    llms = lies("llms.txt")
    a = re.search(r"Investor seit (\d{4})", ueber)
    b = re.search(r"Aktiv seit:\*\* (\d{4})", llms)
    if a and b and a[1] != b[1]:
        yield f"Startjahr als Investor: Über-mich-Seite {a[1]}, llms.txt {b[1]}"

    zahlen = {}
    for f in ("index.html", "blog/index.html", "ueber-marco-bozem/index.html"):
        for n in re.findall(r"(\d+)\+ Aktien-? ?[Aa]nalysen", text(lies(f))):
            zahlen.setdefault(n, set()).add(f)
    if len(zahlen) > 1:
        yield "Verschiedene Zahlen für Aktien-Analysen: " + "; ".join(
            f"{n}+ in {', '.join(sorted(fs))}" for n, fs in sorted(zahlen.items()))

    s = lies("blog/index.html")
    bereich = s[s.find(neueste.START):s.find(neueste.ENDE)]
    for d, u, _ in neueste.neueste(1):
        if u not in bereich:
            yield f"Neueste Beiträge im Blog: jüngster Artikel fehlt ({d}, {u})"

    for f in sorted(glob.glob("blog/*.html")):
        s = lies(f)
        if re.search(r'name="robots" content="[^"]*noindex', s):
            continue
        t, h = re.search(r"<title>([^<]*)", s), re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
        if t and h:
            titel, h1 = html.unescape(t[1]).split(" | MB")[0].strip(), text(h[1]).strip()
            if len(titel) < len(h1) and ABGESCHNITTEN.search(titel):
                yield f"Titel abgeschnitten: {f} ({titel})"

    for f in sorted(glob.glob("bestenlisten/*.html")):
        s = lies(f)
        if "noindex" in s[:6000]:
            continue
        t = text(s)
        m = re.search(r"(?:Stand|Text aktualisiert): (\d{1,2})\. (" + "|".join(MONATE) + r") (\d{4})", t)
        if m:
            tag = datetime.date(int(m[3]), MONATE.index(m[2]) + 1, int(m[1]))
            alter = (datetime.date.today() - tag).days
            if alter > MAX_TAGE:
                yield f"Stand-Datum {alter} Tage alt: {f} ({m[0]})"


def main():
    befunde = list(pruefe())
    for b in befunde:
        print(f"::warning::Konsistenz: {b}")
    print(f"Konsistenz-Prüfung: {len(befunde)} Befund(e)")
    if befunde and "--strict" in sys.argv:
        sys.exit(1)


if __name__ == "__main__":
    main()
