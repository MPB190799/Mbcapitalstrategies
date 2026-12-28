#!/usr/bin/env python3
"""Aktualisiert Kurs-/Dividenden-Tabellen auf Bestenlisten automatisch.

Datenquelle: Yahoo Finance (Chart-Schnittstelle, Kurs + Dividenden der letzten
12 Monate). Doppelcheck am 02.12.2026: TORM gegen Nasdaq-Dividendenhistorie,
Frontline gegen den eigenen Q3-Earnings-Bericht — identisch.

Markierung im HTML (Zellen, die das Skript pflegt):
    <tr data-ticker="TRMD"> …
      <td data-field="kurs">…</td>          Schlusskurs (USD)
      <td data-field="div12m">…</td>        Summe Dividenden 12 Monate (USD)
      <td data-field="rendite">…</td>       div12m / Kurs
    <tr data-mode="regular">  letzte Dividende × Zahlungsfrequenz statt 12-Monats-Summe
                              (für stetige Zahler wie Pipelines; robust gegen Datenlücken)
    <tr data-mode="delisted"> nicht mehr börsennotiert – Zeile wird nicht aktualisiert
      <span data-field="letzte">…</span>    letzte Dividende je Aktie
    <span data-field="stand">…</span>       Datum des Schlusskurses
Alles andere (Texte, Einschätzungen, Risiko) bleibt unangetastet.

Sicherungen: Bei Abruffehler, Kurssprung > 50 % gegenüber dem bisherigen Wert
oder Rendite > 40 % bleibt der alte Wert stehen (Warnung im Log).

Nutzung im Repo-Root:
    python3 .claude/scripts/update-kurstabellen.py            # alle PAGES
    python3 .claude/scripts/update-kurstabellen.py --dry-run
"""
import datetime as dt
import json
import re
import sys
import time
import urllib.request

PAGES = [
    "bestenlisten/beste-tanker-aktien-2026.html",
    "bestenlisten/beste-lng-aktien-2026.html",
    "bestenlisten/top-5-high-yield-aktien-2026.html",
    "blog/10-high-yield-dividendenaktien-2026.html",
]
# Währungen: Yahoo liefert manche Börsen in Unterwährung (ZAc = Rand-Cent, GBp = Pence)
CUR = {"USD": ("$", 1), "ZAc": ("R ", 100), "ZAR": ("R ", 1), "GBp": ("£", 100), "GBP": ("£", 1), "CAD": ("C$", 1), "EUR": ("€", 1)}
UA = {"User-Agent": "Mozilla/5.0 (compatible; mbcs-kurse/1.0)"}
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember"]


def de_num(x, nk=2):
    return f"{x:,.{nk}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fetch(ticker):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
           "?range=13mo&interval=1d&events=div")
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            r = json.load(urllib.request.urlopen(req, timeout=20))["chart"]["result"][0]
            break
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))
    meta = r["meta"]
    if meta.get("currency") not in CUR:
        raise ValueError(f"unbekannte Währung {meta.get('currency')}")
    sym, div = CUR[meta["currency"]]
    price = float(meta["regularMarketPrice"]) / div
    ts = int(meta["regularMarketTime"])
    divs = sorted((r.get("events", {}).get("dividends") or {}).values(), key=lambda d: d["date"])
    ttm = [d for d in divs if d["date"] > ts - 365 * 86400]
    # Zahlungsfrequenz aus dem Median-Abstand der Ex-Tage (für Modus "regular")
    gaps = sorted(b["date"] - a["date"] for a, b in zip(divs, divs[1:]))
    freq = None
    if gaps:
        g = gaps[len(gaps) // 2] / 86400
        freq = 12 if g < 45 else 4 if g < 135 else 2 if g < 270 else 1
    return {
        "price": price,
        "sym": sym,
        "date": dt.datetime.fromtimestamp(ts, dt.timezone.utc).date(),
        "div12m": sum(float(d["amount"]) for d in ttm) / div,
        "last": float(ttm[-1]["amount"]) / div if ttm else None,
        "freq": freq,
    }


def cell(html, ticker, field):
    """Regex für <… data-field="field">WERT</…> innerhalb der Zeile des Tickers."""
    row = re.search(r'<tr[^>]*data-ticker="%s"[^>]*>.*?</tr>' % re.escape(ticker), html, re.S)
    if not row:
        return None, None
    m = re.search(r'(<(td|span)[^>]*data-field="%s"[^>]*>)(.*?)(</\2>)' % field, row.group(0), re.S)
    return row, m


def old_price(text):
    m = re.search(r"[\d.]+,\d+|\d+", re.sub(r"[~$£€R\u00a0C]", "", text))
    if not m:
        return None
    return float(m.group(0).replace(".", "").replace(",", "."))


def update_page(path, dry):
    html = open(path, encoding="utf-8").read()
    rows = re.findall(r'<tr([^>]*data-ticker="[^"]+"[^>]*)>', html)
    tickers = [re.search(r'data-ticker="([^"]+)"', a).group(1) for a in rows]
    modes = {re.search(r'data-ticker="([^"]+)"', a).group(1): (re.search(r'data-mode="([^"]+)"', a) or [None, "ttm"])[1] for a in rows}
    newest = None
    changed = 0
    for t in tickers:
        if modes.get(t) == "delisted":
            continue  # nicht mehr börsennotiert: Zeile bleibt mit Hinweis stehen
        try:
            d = fetch(t)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::{t}: Abruf fehlgeschlagen ({e}) – alter Wert bleibt")
            continue
        if modes.get(t) == "regular" and d["last"] and d["freq"]:
            # regelmäßige Zahler: letzte Dividende × Frequenz (robust gegen Datenlücken)
            d["div12m"] = d["last"] * d["freq"]
        yld = 100 * d["div12m"] / d["price"] if d["price"] else 0
        row, m = cell(html, t, "kurs")
        prev = old_price(m.group(3)) if m else None
        if prev and abs(d["price"] / prev - 1) > 0.5:
            print(f"::warning::{t}: Kurssprung {prev} → {d['price']} (>50 %) – nicht übernommen")
            continue
        if yld > 40:
            print(f"::warning::{t}: Rendite {yld:.1f} % unplausibel – nicht übernommen")
            continue
        values = {
            "kurs": f"{d['sym']}{de_num(d['price'])}",
            "div12m": f"{d['sym']}{de_num(d['div12m'])}" if d["div12m"] else "—",
            "rendite": f"{de_num(yld, 1)} %" if d["div12m"] else "—",
            "letzte": f"{d['sym']}{de_num(d['last'])}" if d["last"] else "—",
        }
        for field, val in values.items():
            row, m = cell(html, t, field)
            if not m or m.group(3) == val:
                continue
            new_row = row.group(0).replace(m.group(0), m.group(1) + val + m.group(4), 1)
            html = html.replace(row.group(0), new_row, 1)
            changed += 1
        newest = max(newest, d["date"]) if newest else d["date"]
        print(f"{t}: Kurs {values['kurs']} | 12 M. {values['div12m']} | Rendite {values['rendite']} | letzte {values['letzte']} ({d['date']})")
    if newest:
        stand = f"{newest.day}. {MONATE[newest.month - 1]} {newest.year}"
        html2 = re.sub(r'(<span[^>]*data-field="stand"[^>]*>)(.*?)(</span>)',
                       lambda x: x.group(1) + stand + x.group(3), html)
        if html2 != html:
            html = html2
            changed += 1
    if changed and not dry:
        open(path, "w", encoding="utf-8").write(html)
    print(f"{path}: {changed} Änderung(en){' (dry-run)' if dry else ''}")
    return changed


def main():
    dry = "--dry-run" in sys.argv
    for p in PAGES:
        update_page(p, dry)


if __name__ == "__main__":
    main()
