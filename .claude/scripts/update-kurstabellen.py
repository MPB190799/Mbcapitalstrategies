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

PAGES = ["bestenlisten/beste-tanker-aktien-2026.html"]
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
    if meta.get("currency") != "USD":
        raise ValueError(f"Währung {meta.get('currency')} statt USD")
    price = float(meta["regularMarketPrice"])
    ts = int(meta["regularMarketTime"])
    divs = sorted((r.get("events", {}).get("dividends") or {}).values(), key=lambda d: d["date"])
    ttm = [d for d in divs if d["date"] > ts - 365 * 86400]
    return {
        "price": price,
        "date": dt.datetime.fromtimestamp(ts, dt.timezone.utc).date(),
        "div12m": sum(float(d["amount"]) for d in ttm),
        "last": float(ttm[-1]["amount"]) if ttm else None,
    }


def cell(html, ticker, field):
    """Regex für <… data-field="field">WERT</…> innerhalb der Zeile des Tickers."""
    row = re.search(r'<tr[^>]*data-ticker="%s"[^>]*>.*?</tr>' % re.escape(ticker), html, re.S)
    if not row:
        return None, None
    m = re.search(r'(<(td|span)[^>]*data-field="%s"[^>]*>)(.*?)(</\2>)' % field, row.group(0), re.S)
    return row, m


def old_price(text):
    m = re.search(r"[\d.]+,\d+|\d+", text.replace("~", "").replace("$", ""))
    if not m:
        return None
    return float(m.group(0).replace(".", "").replace(",", "."))


def update_page(path, dry):
    html = open(path, encoding="utf-8").read()
    tickers = re.findall(r'<tr[^>]*data-ticker="([^"]+)"', html)
    newest = None
    changed = 0
    for t in tickers:
        try:
            d = fetch(t)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::{t}: Abruf fehlgeschlagen ({e}) – alter Wert bleibt")
            continue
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
            "kurs": f"${de_num(d['price'])}",
            "div12m": f"${de_num(d['div12m'])}" if d["div12m"] else "—",
            "rendite": f"{de_num(yld, 1)} %" if d["div12m"] else "—",
            "letzte": f"${de_num(d['last'])}" if d["last"] else "—",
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
