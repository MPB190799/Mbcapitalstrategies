#!/usr/bin/env python3
"""Aktualisiert die Depot-Tabellen (echte Positionen) aus einem Parqet-Export.

Wird wöchentlich von einer geplanten Claude-Sitzung ausgeführt, die über den
Parqet-Connector die Bestände abruft (parqet_query_portfolio, view="holdings",
nur MB Scalable und MB TR, OHNE assetType-Filter, limit 500) und das JSON speichert.

Gepflegt werden nur markierte Stellen:
    <tr data-depot="ISIN[,ISIN]" data-yahoo="TICKER"> …
      <td data-depot-field="shares|avg|yoc|gain">…</td>
    <span data-depot-field="stand|stand-en|largest-pct|largest-name">…</span>
Texte, Einschätzungen und Design bleiben unangetastet.

Berechnung:
    Gewinn  = aktueller Wert ÷ Einstand − 1 (ohne Dividenden, laut Parqet)
    YOC     = Dividenden der letzten 12 Monate je Aktie (Yahoo, in EUR umgerechnet)
              ÷ durchschnittlicher Einstand je Aktie in EUR (Parqet)
    Anteil  = Positionswert ÷ Depotwert (alle Bestände inkl. Cash)

Sicherungen: Position nicht mehr im Depot, Yahoo-Fehler, YOC > 60 % oder
Gewinn > 1000 % → Zelle bleibt unverändert, Warnung im Log.

Nutzung im DE-Repo-Root:
    python3 .claude/scripts/update-depot.py parqet.json [--dry-run]
    python3 .claude/scripts/update-depot.py --dividenden   (läuft samstags auf GitHub)
"""
import argparse
import collections
import datetime as dt
import json
import re
import sys
import time
import urllib.request

DE_PAGES = {
    "bestenlisten/tankeraktien.html": "de",
    "bestenlisten/mining-aktien.html": "de",
    "bestenlisten/beste-tanker-aktien-2026.html": "de",
}
UA = {"User-Agent": "Mozilla/5.0 (compatible; mbcs-depot/1.0)"}
SUB = {"GBp": ("GBP", 100), "ZAc": ("ZAR", 100), "ILA": ("ILS", 100)}
EN_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
warnings = []


def warn(msg):
    warnings.append(msg)
    print(f"::warning::{msg}")


def yahoo(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=13mo&interval=1d&events=div"
    for attempt in range(3):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20))
            return r["chart"]["result"][0]
        except Exception:  # noqa: BLE001
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


_fx = {"EUR": 1.0}


def fx(cur):
    """Kurs 1 EUR = x cur."""
    if cur not in _fx:
        _fx[cur] = float(yahoo(f"EUR{cur}=X")["meta"]["regularMarketPrice"])
    return _fx[cur]


DIV_FILE = ".claude/daten/dividenden-12m.json"  # schreibt der Workflow kurse-aktualisieren.yml jeden Samstag


def ttm_div_eur(ticker):
    """Dividenden der letzten 12 Monate je Aktie in EUR. Zuerst aus der Wochendatei
    (Yahoo ist in den Claude-Sitzungen gesperrt), sonst direkt von Yahoo."""
    try:
        d = json.load(open(DIV_FILE, encoding="utf-8"))
        age = (dt.date.today() - dt.date.fromisoformat(d["stand"])).days
        if age <= 14 and ticker in d["werte"]:
            return d["werte"][ticker]
        print(f"{ticker}: Wochendatei zu alt oder ohne Eintrag, frage Yahoo direkt")
    except (OSError, ValueError, KeyError):
        pass
    return ttm_div_eur_yahoo(ticker)


def ttm_div_eur_yahoo(ticker):
    r = yahoo(ticker)
    meta = r["meta"]
    ts = int(meta["regularMarketTime"])
    divs = [float(d["amount"]) for d in (r.get("events", {}).get("dividends") or {}).values()
            if d["date"] > ts - 365 * 86400]
    cur, unit = SUB.get(meta["currency"], (meta["currency"], 1))
    return sum(divs) / unit / fx(cur)


def num(x, lang, nk=1):
    s = f"{x:,.{nk}f}"
    if lang == "de":
        s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return s


def pct(x, lang, sign=False):
    v = num(abs(x), lang)
    pre = ("+" if x >= 0 else "−") if sign else ""
    return f"{pre}{v} %" if lang == "de" else f"{pre}{v}%"


def load_holdings(path):
    data = json.load(open(path, encoding="utf-8"))
    if data.get("truncated"):
        sys.exit("Parqet-Export ist abgeschnitten (truncated) – mit höherem limit erneut abrufen.")
    # Öffentlich gezeigt werden nur zwei Depots (Trade Republic + Scalable, Marco 28.12.2026)
    if len(data.get("portfolioIds", [])) != 2:
        sys.exit("Bitte nur MB Scalable und MB TR abrufen (genau zwei Depots).")
    agg = collections.defaultdict(lambda: {"shares": 0.0, "value": 0.0, "cost": 0.0, "name": ""})
    total = 0.0
    for h in data["holdings"]:
        if h.get("isSold") or not h.get("shares"):
            continue
        total += h["currentValue"] or 0
        if h.get("assetType") != "security" or not h.get("identifier"):
            continue
        a = agg[h["identifier"]]
        a["shares"] += h["shares"]
        a["value"] += h["currentValue"] or 0
        a["cost"] += h["purchaseValue"] or 0
        a["name"] = h.get("name") or a["name"]
    return agg, total


def set_cell(html, row, field, val):
    m = re.search(r'(<(td|span)[^>]*data-depot-field="%s"[^>]*>)(.*?)(</\2>)' % field, row, re.S)
    if not m or m.group(3) == val:
        return row, False
    return row.replace(m.group(0), m.group(1) + val + m.group(4), 1), True


def fix_gain_color(row, positive, has_pos_class, has_neg_class):
    """Farbe der Gewinn-Zelle an das Vorzeichen anpassen (Klasse bzw. Inline-Farbe)."""
    m = re.search(r'<td[^>]*data-depot-field="gain"[^>]*>', row)
    if not m:
        return row
    tag = m.group(0)
    new = tag
    if has_pos_class:
        new = re.sub(r'\s*class="gain-(positive|negative)"', "", tag)
    if positive and has_pos_class:
        new = new.replace("<td", '<td class="gain-positive"', 1)
    elif has_neg_class:
        new = new.replace("<td", '<td class="gain-negative"', 1)
    new = new.replace("#ef4444", "#22c55e") if positive else new.replace("#22c55e", "#ef4444")
    return row.replace(tag, new, 1)


def update_page(path, lang, agg, total, largest, today, dry):
    html = open(path, encoding="utf-8").read()
    changed = 0
    for m in re.finditer(r'<tr[^>]*data-depot="([^"]+)"[^>]*data-yahoo="([^"]+)"[^>]*>.*?</tr>', html, re.S):
        row, isins, ticker = m.group(0), m.group(1).split(","), m.group(2)
        pos = [agg[i] for i in isins if i in agg]
        if not pos:
            warn(f"{path}: {ticker} ({m.group(1)}) nicht mehr im Depot – Zeile prüfen/entfernen")
            continue
        sh = sum(p["shares"] for p in pos)
        val = sum(p["value"] for p in pos)
        cost = sum(p["cost"] for p in pos)
        avg = cost / sh if sh else 0
        gain = val / cost - 1 if cost else 0
        vals = {"shares": num(sh, lang, 0), "gain": pct(100 * gain, lang, sign=True),
                "avg": f"{num(avg, lang, 2)} €" if lang == "de" else f"€{num(avg, lang, 2)}"}
        try:
            yoc = 100 * ttm_div_eur(ticker) / avg if avg else 0
            if yoc > 60:
                warn(f"{ticker}: YOC {yoc:.1f} % unplausibel – nicht übernommen")
            else:
                vals["yoc"] = pct(yoc, lang)
        except Exception as e:  # noqa: BLE001
            warn(f"{ticker}: Dividenden-Abruf fehlgeschlagen ({e}) – YOC bleibt")
        if abs(gain) > 10:
            warn(f"{ticker}: Gewinn {100 * gain:.0f} % unplausibel – nicht übernommen")
            vals.pop("gain")
        new = row
        for f, v in vals.items():
            new, ch = set_cell(html, new, f, v)
            changed += ch
        if "gain" in vals:
            new = fix_gain_color(new, gain >= 0, ".gain-positive" in html, ".gain-negative" in html)
        if new != row:
            html = html.replace(row, new, 1)
        print(f"{path}: {ticker} {vals}")
    # Stand, größte Position
    stand_de = today.strftime("%d.%m.%Y")
    stand_en = f"{EN_MONTHS[today.month - 1]} {today.day}, {today.year}"
    lname, lval = largest
    lp = f"ca. {pct(100 * lval / total, 'de')}" if lang == "de" else f"~{pct(100 * lval / total, 'en')}"
    for field, v in (("stand", stand_de), ("stand-en", stand_en), ("largest-pct", lp), ("largest-name", lname)):
        def sub(x, v=v):
            return x.group(1) + v + x.group(3)
        html2 = re.sub(r'(<span[^>]*data-depot-field="%s"[^>]*>)(.*?)(</span>)' % field, sub, html)
        if html2 != html:
            html = html2
            changed += 1
    if changed and not dry:
        open(path, "w", encoding="utf-8").write(html)
    print(f"{path}: {changed} Änderung(en){' (dry-run)' if dry else ''}")


def write_dividends():
    """Ohne Depotdaten: Dividenden aller markierten Aktien holen und als Wochendatei ablegen."""
    tickers = sorted({t for p in DE_PAGES
                      for t in re.findall(r'data-depot="[^"]+"[^>]*data-yahoo="([^"]+)"', open(p, encoding="utf-8").read())})
    neu = {}
    for t in tickers:
        try:
            neu[t] = round(ttm_div_eur_yahoo(t), 5)
        except Exception as e:  # noqa: BLE001
            warn(f"{t}: Dividenden-Abruf fehlgeschlagen ({e})")
    if len(neu) < len(tickers):
        sys.exit("Nicht alle Dividenden geladen – alte Wochendatei bleibt unverändert.")
    with open(DIV_FILE, "w", encoding="utf-8") as f:
        json.dump({"stand": dt.date.today().isoformat(), "quelle": "Yahoo Finance, EUR je Aktie, letzte 12 Monate",
                   "werte": neu}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{len(neu)} Aktien geschrieben")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parqet_json", nargs="?")
    ap.add_argument("--dividenden", action="store_true", help="nur die Wochendatei mit den Dividenden schreiben")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.dividenden:
        return write_dividends()
    if not a.parqet_json:
        ap.error("Parqet-Export fehlt")
    agg, total = load_holdings(a.parqet_json)
    top = sorted(agg.values(), key=lambda p: -p["value"])
    largest = (top[0]["name"], top[0]["value"])
    print(f"Depotwert {total:,.0f} €, größte Position {largest[0]} ({100 * largest[1] / total:.2f} %)")
    if "CMB" not in largest[0]:
        warn(f"Größte Position ist jetzt {largest[0]} – Fließtexte, die CMB.Tech als größte Position nennen, prüfen")
    print("Top 10:", "; ".join(f"{p['name']} {100 * p['value'] / total:.1f} %" for p in top[:10]))
    today = dt.date.today()
    for p, lang in DE_PAGES.items():
        update_page(p, lang, agg, total, largest, today, a.dry_run)
    if warnings:
        print(f"\n{len(warnings)} Warnung(en):\n- " + "\n- ".join(warnings))


if __name__ == "__main__":
    main()
