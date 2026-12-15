"""KW51 Paid-Wochenziel (Auftrag a-20261213T231703Z-cfoagent):
EINEN Hinweis auf das Paid-Angebot in die 5 meistbesuchten Analyse-Artikel setzen.

Wiederverwendet den EXAKTEN, bereits freigegebenen CTA-Block aus add_premium_cta.py
(13 Seiten live) — keine Aenderung an Paid-Regeln, Preis oder Willkommens-Strecke.
Idempotent: springt ueber, wenn der Marker schon da ist.

Top-5 Analyse-Artikel (DE, GSC 28d, .html-Varianten zusammengefaellt):
  1. quellensteuer-auslandsdividenden-2026  (3 clicks / 223 imp) -> alle
  2. hidden-champions-shipping-2025         (3 clicks /  98 imp) -> shipping
  3. var-energi-analyse-2026                (3 clicks / 134 imp) -> oelgas
  4. sonderdividende-explained-2026         (3 clicks /  68 imp) -> alle
  5. torm-dividende-analyse-2026            (1 click  /  74 imp) -> shipping
(quellensteuer-kanada-australien = #1 mit 4 clicks hat den CTA bereits.)
"""

from pathlib import Path
import add_premium_cta as base  # exakter, freigegebener Block + Injektionslogik

# (relativ, Kontext, Thema) — Kontexte aus dem freigegebenen CONTEXTS-Block
TARGETS = [
    ("blog/quellensteuer-auslandsdividenden-2026.html", "alle",     "internationalen Dividenden-Aktien"),
    ("blog/hidden-champions-shipping-2025.html",         "shipping", "Shipping-Aktien"),
    ("blog/var-energi-analyse-2026.html",                "oelgas",   "Oel-Gas-Aktien"),
    ("blog/sonderdividende-explained-2026.html",         "alle",     "Dividenden-Aktien"),
    ("blog/torm-dividende-analyse-2026.html",            "shipping", "Shipping-Aktien"),
]

if __name__ == "__main__":
    for rel, ctx, topic in TARGETS:
        print(base.patch_file(rel, ctx, topic))
