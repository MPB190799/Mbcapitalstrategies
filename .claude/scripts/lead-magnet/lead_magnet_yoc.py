#!/usr/bin/env python3
"""lead_magnet_yoc.py - baut das Gratis-PDF "N günstig bewertete Dividendenaktien" (Lead-Magnet, Datei bleibt
downloads/top-10-yoc-2026.pdf, weil die Willkommens-Mail sie verlinkt).

Filter (Marco 17.12.2026, Karte "Mix günstig bewertet, ab 6 %"): aktiv gehandelt; Rendite = kleinerer Wert aus
TTM und hochgerechneter letzter regulärer Dividende >= 6 %; keine Kürzung der regulären Dividende (annualisiert,
Shipping ausgenommen); Rendite >= 1,10 x eigener 5-Jahres-Schnitt; gedeckt (Payout Gewinn < 90 % oder Payout FCF
< 100 %); max. 3 je Branche, max. 10 gesamt. Sonderdividenden getrennt ausgewiesen.
Aufruf: lead_magnet_yoc.py daten.json STICHTAG(YYYY-MM-DD) KURSDATUM(TT.MM.JJJJ) FONTDIR LOGO.png AUS.html
"""
import base64, datetime as dt, html, json, os, re, sys

MIN_RENDITE, MIN_ABSTAND, MAX_JE_SEKTOR, MAX_GESAMT = 6.0, 1.10, 3, 10
FREQ = {"monthly": 12, "quarterly": 4, "semi-annual": 2, "annual": 1}
GOLD, IVORY, BG = "#d4af37", "#f1ecdf", "#0c0b09"
# Wie die jüngsten Dividenden gegengeprüft wurden (Handlauf: Firmenmeldungen; Quartalslauf setzt den Text der Zweitquelle).
ABGLEICH_KURZ = "jüngste Dividenden mit Unternehmensmeldungen abgeglichen"
ABGLEICH_LANG = "die jüngsten Dividenden je Aktie wurden mit den Meldungen der Unternehmen abgeglichen"


def auswerten(daten, stichtag):
    grenze = stichtag - dt.timedelta(days=365)
    out = []
    for tk, x in daten.items():
        kurs = x.get("kurs") or 0
        alle = x.get("div") or []
        divs = [v for v in alle if v.get("date") and grenze < dt.date.fromisoformat(v["date"]) <= stichtag and v.get("dividend")]
        doppelt = any(a["date"] == b["date"] and abs(a["dividend"] - b["dividend"]) <= 0.05 * max(a["dividend"], b["dividend"])
                      for i, a in enumerate(alle) for b in alle[i + 1:] if a.get("dividend") and b.get("dividend"))
        gesamt = sum(v["dividend"] for v in divs)
        sonder = sum(v["dividend"] for v in divs if (v.get("frequency") or "").lower() == "special")
        regulaer = [v for v in divs if (v.get("frequency") or "").lower() in FREQ]
        ttm = gesamt / kurs * 100 if kurs else 0
        fwd = (regulaer[0]["dividend"] * FREQ[regulaer[0]["frequency"].lower()] / kurs * 100) if regulaer and kurs else None
        rendite = min(ttm, fwd) if fwd is not None else ttm
        hy = [h["rendite"] for h in x.get("hist") or [] if h.get("rendite")]
        schnitt5 = sum(hy) / len(hy) * 100 if len(hy) >= 3 else 0
        abstand = rendite / schnitt5 if schnitt5 else 0
        pay_g = (x.get("payout") or 0) * 100
        pay_f = gesamt / x["fcf_ps"] * 100 if x.get("fcf_ps") else None
        gedeckt = 0 < pay_g < 90 or (pay_f is not None and 0 < pay_f < 100)
        gekuerzt = (x.get("sektor") != "Shipping" and len(regulaer) >= 2
                    and regulaer[0]["dividend"] * FREQ[regulaer[0]["frequency"].lower()]
                    < 0.95 * max(v["dividend"] * FREQ[v["frequency"].lower()] for v in regulaer))
        r = dict(x, ticker=tk, gesamt=gesamt, sonder=sonder, ttm=ttm, fwd=fwd, rendite=rendite, schnitt5=schnitt5,
                 abstand=abstand, pay_g=pay_g, pay_f=pay_f, divs=divs)
        r["grund"] = ("nicht aktiv gehandelt" if not x.get("aktiv") else
                      "keine Kursdaten" if not kurs else
                      "Dividendendaten uneindeutig" if doppelt else
                      f"Rendite {rendite:.1f} % unter {MIN_RENDITE:.0f} %" if rendite < MIN_RENDITE else
                      "Dividende gekürzt" if gekuerzt else
                      "keine 5-Jahres-Historie" if not schnitt5 else
                      "nicht günstiger als im 5-Jahres-Schnitt" if abstand < MIN_ABSTAND else
                      "Dividende nicht gedeckt" if not gedeckt else "")
        out.append(r)
    kandidaten = sorted([r for r in out if not r["grund"]], key=lambda r: -r["abstand"])
    drin, je = [], {}
    for r in kandidaten:
        if je.get(r["sektor"], 0) >= MAX_JE_SEKTOR or len(drin) >= MAX_GESAMT:
            r["grund"] = f"Branchen-Grenze ({MAX_JE_SEKTOR} je Branche)" if je.get(r["sektor"], 0) >= MAX_JE_SEKTOR else "Liste voll"
            continue
        je[r["sektor"]] = je.get(r["sektor"], 0) + 1
        drin.append(r)
    return sorted(drin, key=lambda r: -r["rendite"]), [r for r in out if r["grund"]]


def de(z, n=2):
    return f"{z:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def datum(s):
    return dt.date.fromisoformat(s).strftime("%d.%m.%Y") if s else "–"


def schriften(fontdir):
    css = open(os.path.join(fontdir, "fonts.css"), encoding="utf-8").read()
    blocks = re.findall(r"@font-face\s*{[^}]*}", css)
    keep = []
    for b in blocks:
        fam = re.search(r"font-family:\s*'([^']+)'", b).group(1)
        if fam not in ("Cormorant Garamond", "Outfit") or "italic" in b or "U+0000-00FF" not in b:
            continue
        f = re.search(r"url\(/fonts/([^)]+)\)", b).group(1)
        data = base64.b64encode(open(os.path.join(fontdir, f), "rb").read()).decode()
        keep.append(re.sub(r"url\([^)]+\)", f"url(data:font/woff2;base64,{data})", b))
    return "\n".join(keep)


BRANCHE_TICKER = {"LPG": "LPG-Tanker", "ZIM": "Containerschifffahrt", "SBLK": "Trockenmassengut", "FRO": "Öltanker",
                  "DHT": "Öltanker (VLCC)", "INSW": "Öl- und Produkttanker", "TRMD": "Produkttanker",
                  "VICI": "Casino-Immobilien (REIT)", "FCPT": "Restaurant-Immobilien (REIT)"}
BRANCHE = {"Marine Shipping": "Schifffahrt", "Packaged Foods": "Lebensmittel", "Food Confectioners": "Süßwaren",
           "Drug Manufacturers - General": "Pharma", "Tobacco": "Tabak", "Household & Personal Products": "Haushaltswaren",
           "REIT - Diversified": "Immobilien (REIT)", "REIT - Retail": "Handelsimmobilien (REIT)",
           "REIT - Office": "Büroimmobilien (REIT)", "REIT - Healthcare Facilities": "Gesundheitsimmobilien (REIT)",
           "REIT - Specialty": "Spezial-Immobilien (REIT)", "REIT - Industrial": "Logistikimmobilien (REIT)",
           "Oil & Gas Midstream": "Pipelines", "Oil & Gas Integrated": "Öl & Gas", "Oil & Gas E&P": "Öl- und Gasförderung",
           "Telecommunications Services": "Telekom", "Utilities - Regulated Electric": "Versorger"}


def branche(r):
    return BRANCHE_TICKER.get(r["ticker"]) or BRANCHE.get(r.get("branche"), r.get("branche") or r["sektor"])


def nur_unregelmaessig(r):
    return {d.get("frequency") or "" for d in r["divs"]} == {"Special"}


def art(r, v):
    if nur_unregelmaessig(r):
        return "unregelmäßig"
    return "Sonder" if (v.get("frequency") or "").lower() == "special" else "regulär"


def hinweis_text(r):
    t = []
    if nur_unregelmaessig(r):
        t.append("Zahlt ausschließlich unregelmäßige Dividenden (vom Unternehmen als „irregular“ erklärt).")
    elif r["sektor"] == "Shipping":
        t.append("Variable Dividende: Die Höhe richtet sich nach Gewinn bzw. Cashflow und schwankt mit den Frachtraten. "
                 "Die hohe Rendite spiegelt aktuell hohe Raten, im Abschwung sinkt sie.")
    if r["sonder"] and not nur_unregelmaessig(r):
        t.append(f"Davon {de(r['sonder'])} $ als Sonder-/Zusatzdividende (Einstufung laut FMP).")
    if "REIT" in branche(r):
        t.append("REIT: Ausschüttung wird am Cashflow gemessen, nicht am Buchgewinn (Abschreibungen drücken den Gewinn).")
    if r["abstand"] >= 1.5:
        t.append("Rendite deutlich über dem eigenen 5-Jahres-Schnitt: Kurs gefallen oder Dividende stark gestiegen. "
                 "Prüfe, warum: Günstig kann auch berechtigt sein.")
    return " ".join(t) or "Regelmäßige Dividende, gedeckt laut Payout."


def bauen(daten, stichtag, kursdatum, fontdir, logo_png):
    drin, raus = auswerten(daten, stichtag)
    n = len(drin)
    schnitt = sum(r["rendite"] for r in drin) / n if n else 0
    sektoren = sorted({r["sektor"] for r in drin})
    skala = max([r["rendite"] for r in drin] + [r["schnitt5"] for r in drin] + [1]) * 1.05
    logo = base64.b64encode(open(logo_png, "rb").read()).decode()
    e = html.escape
    SEK = {"Shipping": "Schifffahrt", "REITs": "REITs", "Konsum": "Konsum", "Pharma": "Pharma", "Pipelines": "Pipelines",
           "Energie": "Energie", "Telekom": "Telekom", "Versorger": "Versorger", "BDC": "BDCs", "Bergbau/Kohle": "Bergbau", "Öl & Gas": "Öl & Gas"}
    balken = "".join(
        f'<div class="bar"><span class="bt">{e(r["ticker"])}</span><span class="bb"><i style="width:{r["rendite"]/skala*100:.1f}%"></i>'
        f'<em style="left:{r["schnitt5"]/skala*100:.1f}%"></em></span><span class="bv">{de(r["rendite"],1)} %</span></div>' for r in drin)
    karten = []
    for i, r in enumerate(drin, 1):
        zeilen = "".join(f"<tr><td>{de(v['dividend'], 4 if v['dividend'] < 0.2 else 2)} $</td><td>{datum(v['date'])}</td><td>{datum(v.get('paymentDate'))}</td>"
                         f"<td>{art(r, v)}</td></tr>" for v in r["divs"][:6])
        mehr = f'<p class="note" style="margin-top:1.5mm">+ {len(r["divs"]) - 6} weitere Zahlungen in den letzten 12 Monaten</p>' if len(r["divs"]) > 6 else ""
        karten.append(f"""
<div class="karte">
 <div class="kkopf"><div class="nr">{i:02d}</div><div class="kname"><h3>{e(r['name'])}<span class="sektor">{e(SEK.get(r['sektor'], r['sektor']))}</span></h3>
  <div class="tick">{e(r['ticker'])} · {e(r['boerse'] or '')} · {e(branche(r))}</div></div>
  <div class="rend"><b>{de(r['rendite'],1)} %</b><span>Dividendenrendite</span></div></div>
 <div class="stats">
  <div><b>{de(r['kurs'])} $</b><span>Kurs {kursdatum}</span></div>
  <div><b>{de(r['gesamt'])} $</b><span>Dividende 12 Mon.</span></div>
  <div><b>{de(r['schnitt5'],1)} %</b><span>Ø Rendite 5 J.</span></div>
  <div><b>{de(r['pay_g'],0) + ' %' if r['pay_g'] > 0 else 'n. v.'}</b><span>Payout Gewinn</span></div>
  <div><b>{de(r['pay_f'],0) + ' %' if r['pay_f'] and r['pay_f'] > 0 else '–'}</b><span>Payout FCF</span></div>
  <div><b>{de(r['de']) if r.get('de') is not None else '–'}</b><span>Verschuldung D/E</span></div>
 </div>
 <p class="note">{hinweis_text(r)}</p>
 <table><tr><th>Betrag</th><th>Ex-Tag</th><th>Zahltag</th><th>Art</th></tr>{zeilen}</table>{mehr}
</div>""")
    seiten_karten = [karten[i:i + 2] for i in range(0, len(karten), 2)]
    vergleich = ('<div class="karte"><h3 style="font-family:Cormorant Garamond,serif;font-size:17pt;font-weight:600;margin-bottom:3mm">Alle Kandidaten im Vergleich</h3>'
                 '<table><tr><th>Aktie</th><th>Branche</th><th>Rendite</th><th>Ø 5 J.</th><th>Payout Gewinn</th><th>Payout FCF</th></tr>'
                 + "".join(f"<tr><td>{e(r['ticker'])}</td><td>{e(SEK.get(r['sektor'], r['sektor']))}</td><td>{de(r['rendite'],1)} %</td><td>{de(r['schnitt5'],1)} %</td>"
                           f"<td>{de(r['pay_g'],0) + ' %' if r['pay_g'] > 0 else 'n. v.'}</td><td>{de(r['pay_f'],0) + ' %' if r['pay_f'] and r['pay_f'] > 0 else '–'}</td></tr>" for r in drin)
                 + '</table></div>')
    if seiten_karten and len(seiten_karten[-1]) == 1:
        seiten_karten[-1].append(vergleich)
    kseiten = "".join(f'<section class="seite"><div class="kopfzeile">MB CAPITAL STRATEGIES<span>Die Kandidaten · Seite {j+3}</span></div>{"".join(k)}</section>'
                      for j, k in enumerate(seiten_karten))
    # Was nicht reinkam: je Grund bis zu 5 Beispiele aus dem Pool (nur Werte mit Rendite >= Mindestrendite)
    gruende = {}
    for r in raus:
        if r["rendite"] >= MIN_RENDITE or r["grund"].startswith("Branchen"):
            gruende.setdefault(r["grund"], []).append(r["ticker"])
    raus_html = "".join(f"<p><b>{e(g)}:</b> {', '.join(sorted(ts)[:8])}</p>" for g, ts in sorted(gruende.items(), key=lambda kv: -len(kv[1])))
    titel = f"{n} günstig bewertete Dividendenaktien"
    st = stichtag.strftime("%d.%m.%Y")
    return titel, drin, raus, f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><title>{e(titel)} – Stand {st} | MB Capital Strategies</title>
<style>{schriften(fontdir)}
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ background: {BG}; }}
body {{ font-weight: 400; color: {IVORY}; font-family: 'Outfit', Arial, sans-serif; font-size: 10.5pt; line-height: 1.55; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
.seite {{ width: 210mm; height: 297mm; padding: 16mm 16mm 14mm; position: relative; overflow: hidden; page-break-after: always;
  background: radial-gradient(120% 60% at 85% 0%, rgba(212,175,55,.10), transparent 60%), {BG}; }}
.seite:last-child {{ page-break-after: auto; }}
h1, h2 {{ font-family: 'Cormorant Garamond', Georgia, serif; font-weight: 600; color: {IVORY}; letter-spacing: .2px; }}
.marke {{ display: flex; align-items: center; gap: 10px; font-size: 8.5pt; letter-spacing: 3px; color: {GOLD}; }}
.marke img {{ width: 34px; height: 34px; }}
.cover h1 {{ font-size: 46pt; line-height: 1.02; margin: 26mm 0 6mm; }}
.cover h1 em {{ font-style: normal; color: {GOLD}; }}
.lead {{ font-size: 12.5pt; color: #cfc8b6; max-width: 150mm; }}
.kpis {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 5mm; margin: 12mm 0 10mm; }}
.kpis div {{ border: 1px solid rgba(212,175,55,.28); border-radius: 12px; padding: 5mm; background: rgba(255,255,255,.025); }}
.kpis b {{ display: block; font-family: 'Cormorant Garamond', serif; font-size: 28pt; color: {GOLD}; line-height: 1.1; }}
.kpis span {{ font-size: 8.5pt; color: #a59f90; text-transform: uppercase; letter-spacing: 1.5px; }}
.chart h2 {{ font-size: 15pt; margin-bottom: 4mm; }}
.bar {{ display: grid; grid-template-columns: 16mm 1fr 18mm; align-items: center; gap: 4mm; margin: 2.4mm 0; }}
.bt {{ font-weight: 600; letter-spacing: 1px; font-size: 9.5pt; }}
.bb {{ height: 5.5mm; background: rgba(255,255,255,.05); border-radius: 3mm; overflow: hidden; }}
.bb i {{ display: block; height: 100%; border-radius: 3mm; background: linear-gradient(90deg, #8a6d1d, {GOLD} 70%, #f0d77a); }}
.bv {{ text-align: right; font-weight: 600; color: {GOLD}; }}
.fuss {{ position: absolute; left: 16mm; right: 16mm; bottom: 10mm; font-size: 7.8pt; color: #8f897b; border-top: 1px solid rgba(212,175,55,.18); padding-top: 3mm; display: flex; justify-content: space-between; }}
.kopfzeile {{ font-size: 7.5pt; letter-spacing: 3px; color: {GOLD}; display: flex; justify-content: space-between; margin-bottom: 7mm; }}
.kopfzeile span {{ letter-spacing: 1px; color: #8f897b; }}
h2.gross {{ font-size: 26pt; margin-bottom: 5mm; }}
.regeln {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 5mm; margin: 6mm 0; }}
.regel {{ border: 1px solid rgba(212,175,55,.22); border-radius: 12px; padding: 5mm; background: rgba(255,255,255,.02); }}
.regel b {{ font-family: 'Cormorant Garamond', serif; font-size: 22pt; color: {GOLD}; line-height: 1; }}
.regel h3 {{ font-size: 11pt; margin: 2mm 0 1.5mm; color: {IVORY}; }}
.regel p, .box p {{ font-size: 9.3pt; color: #c9c2b1; }}
.box {{ border-left: 3px solid {GOLD}; background: rgba(212,175,55,.06); border-radius: 0 10px 10px 0; padding: 4.5mm 5mm; margin: 4mm 0; }}
.box h3 {{ font-size: 10.5pt; color: {GOLD}; margin-bottom: 1.5mm; letter-spacing: .5px; }}
.karte {{ border: 1px solid rgba(212,175,55,.22); border-radius: 14px; padding: 5mm 6mm; margin-bottom: 5mm; background: linear-gradient(160deg, rgba(255,255,255,.035), rgba(255,255,255,.01)); }}
.kkopf {{ display: flex; align-items: center; gap: 5mm; }}
.nr {{ font-family: 'Cormorant Garamond', serif; font-size: 26pt; color: {GOLD}; width: 13mm; }}
.kname {{ flex: 1; }}
.kname h3 {{ font-family: 'Cormorant Garamond', serif; font-size: 17pt; font-weight: 600; line-height: 1.1; }}
.tick {{ font-size: 8.3pt; color: #a59f90; letter-spacing: .5px; }}
.rend {{ text-align: right; }}
.rend b {{ display: block; font-family: 'Cormorant Garamond', serif; font-size: 25pt; color: {GOLD}; line-height: 1; }}
.rend span {{ font-size: 7.3pt; color: #a59f90; text-transform: uppercase; letter-spacing: 1px; }}
.stats {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 2.5mm; margin: 4mm 0 2.5mm; }}
.stats div {{ background: rgba(255,255,255,.035); border-radius: 8px; padding: 2.2mm 2.5mm; }}
.stats b {{ display: block; font-size: 10.5pt; }}
.stats span {{ font-size: 7pt; color: #9d978a; }}
.note {{ font-size: 8.4pt; color: #c9c2b1; margin-bottom: 2mm; }}
table {{ width: 100%; border-collapse: collapse; font-size: 8.4pt; }}
th {{ text-align: left; color: {GOLD}; font-weight: 500; font-size: 7.4pt; letter-spacing: 1px; text-transform: uppercase; padding: 1mm 0; border-bottom: 1px solid rgba(212,175,55,.25); }}
td {{ padding: .9mm 0; color: #d9d2c1; border-bottom: 1px solid rgba(255,255,255,.04); }}
.cta {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5mm; margin: 6mm 0; }}
.cta div {{ border: 1px solid rgba(212,175,55,.3); border-radius: 12px; padding: 5mm; }}
.cta h3 {{ font-family: 'Cormorant Garamond', serif; font-size: 17pt; font-weight: 600; margin-bottom: 1.5mm; }}
.cta p {{ font-size: 9.2pt; color: #c9c2b1; }}
.cta a {{ color: {GOLD}; text-decoration: none; font-weight: 600; display: inline-block; margin-top: 2mm; }}
.recht p {{ font-size: 8.4pt; color: #a59f90; margin-bottom: 2mm; }}
.recht b {{ color: {IVORY}; font-weight: 500; }}
.bar {{ position: relative; }}
.bb {{ position: relative; }}
.bb em {{ position: absolute; top: -1mm; bottom: -1mm; width: 2px; background: {IVORY}; opacity: .85; }}
.legende {{ font-size: 8pt; color: #a59f90; margin-top: 3mm; }}
.legende i {{ display: inline-block; width: 10px; height: 8px; border-radius: 2px; background: linear-gradient(90deg, #8a6d1d, {GOLD}); margin-right: 4px; }}
.legende em {{ display: inline-block; width: 2px; height: 9px; background: {IVORY}; margin: 0 4px 0 12px; vertical-align: -1px; }}
.sektor {{ display: inline-block; font-size: 7pt; letter-spacing: 1.2px; text-transform: uppercase; color: {BG}; background: {GOLD}; border-radius: 3px; padding: 0 5px; margin-left: 6px; vertical-align: 2px; }}
</style></head><body>
<section class="seite cover">
 <div class="marke"><img src="data:image/png;base64,{logo}" alt="">MB CAPITAL STRATEGIES · DIVIDENDEN &amp; SACHWERTE</div>
 <h1>{n} Dividenden&shy;aktien, die gerade <em>günstig</em> sind</h1>
 <p class="lead">Mindestens {MIN_RENDITE:.0f} % Dividendenrendite, gedeckt durch Gewinn oder Cashflow und deutlich höher als im eigenen 5-Jahres-Schnitt. Aus {len(sektoren)} Branchen, höchstens {MAX_JE_SEKTOR} je Branche. Stand {st}.</p>
 <div class="kpis"><div><b>{n}</b><span>Aktien bestehen</span></div><div><b>{de(schnitt,1)} %</b><span>Ø Dividendenrendite</span></div><div><b>{len(daten)}</b><span>Werte geprüft</span></div></div>
 <div class="chart"><h2>Rendite heute gegen den eigenen 5-Jahres-Schnitt</h2>{balken}
  <p class="legende"><i></i>Dividendenrendite heute<em></em>Ø Rendite der letzten 5 Jahre</p></div>
 <div class="fuss"><span>Kurse: Schlusskurs {kursdatum} · Daten: Financial Modeling Prep, {ABGLEICH_KURZ}</span><span>Keine Anlageberatung</span></div>
</section>
<section class="seite">
 <div class="kopfzeile">MB CAPITAL STRATEGIES<span>Methode · Seite 2</span></div>
 <h2 class="gross">So filtere ich</h2>
 <p class="lead" style="font-size:10.5pt">Ich bin Marco, kein Fondsmanager und kein Finanzberater. Ich investiere selbst, vor allem in Aktien mit hoher Ausschüttung. Dieses PDF legt offen, welche Werte mein Filter nach aktuellem Stand passieren. Es ist keine Kaufempfehlung.</p>
 <div class="regeln">
  <div class="regel"><b>1</b><h3>Rendite ≥ {MIN_RENDITE:.0f} %</h3><p>Der kleinere Wert aus: Dividenden der letzten 12 Monate / Kurs und aktuelle Dividende hochgerechnet / Kurs. So zählt eine Kürzung sofort.</p></div>
  <div class="regel"><b>2</b><h3>Günstig bewertet</h3><p>Die Rendite liegt mindestens {round((MIN_ABSTAND-1)*100)} % über dem eigenen Schnitt der letzten 5 Jahre. Höhere Rendite bei gleicher Dividende heißt: niedrigerer Preis.</p></div>
  <div class="regel"><b>3</b><h3>Gedeckt</h3><p>Ausschüttung unter 90 % des Gewinns oder unter 100 % des freien Cashflows (wichtig für REITs).</p></div>
  <div class="regel"><b>4</b><h3>Keine Kürzung</h3><p>Wer die reguläre Dividende in den letzten 12 Monaten gesenkt hat, fliegt raus. Ausnahme: Reedereien mit erklärter variabler Dividende.</p></div>
  <div class="regel"><b>5</b><h3>Max. {MAX_JE_SEKTOR} je Branche</h3><p>Bei {MAX_GESAMT} Plätzen sind das höchstens 30 % je Branche. Gegen Klumpenrisiko.</p></div>
  <div class="regel"><b>6</b><h3>Sonder&shy;zahlungen getrennt</h3><p>Sonder- und Zusatzdividenden stehen je Aktie einzeln. Bei variabler Dividende zählt der vorsichtigere Wert.</p></div>
 </div>
 <div class="box"><h3>Was nicht reinkam ({len(daten)} geprüft)</h3>{raus_html}</div>
 <div class="box"><h3>Günstig heißt nicht sicher</h3><p>Eine Rendite weit über dem eigenen Schnitt bedeutet fast immer: Der Kurs ist gefallen, weil der Markt Probleme sieht. Der Filter zeigt, wo es sich lohnt, genauer hinzuschauen. Die Prüfung, ob das Geschäft dahinter stabil bleibt, ersetzt er nicht.</p></div>
 <div class="fuss"><span>Stand {st}</span><span>mbcapitalstrategies.com</span></div>
</section>
{kseiten}
<section class="seite">
 <div class="kopfzeile">MB CAPITAL STRATEGIES<span>Wie es weitergeht</span></div>
 <h2 class="gross">Am Ball bleiben</h2>
 <div class="cta">
  <div><h3>Wochenrückblick, kostenlos</h3><p>Jeden Sonntag: was an den Märkten für Dividendenanleger wichtig war, mit meiner Einordnung. Das PDF erscheint jedes Quartal neu.</p><a href="https://mbcapitalstrategies.com/insider/?utm_source=pdf&amp;utm_medium=leadmagnet&amp;utm_campaign=div-{stichtag:%Y%m}">mbcapitalstrategies.com/insider/</a></div>
  <div><h3>Earnings Insider</h3><p>Bezahlter Newsletter: Analyse am Tag der Quartalszahlen, ob die Dividende gedeckt bleibt.</p><a href="https://mbcapitalstrategies.com/newsletter/?utm_source=pdf&amp;utm_medium=leadmagnet&amp;utm_campaign=div-{stichtag:%Y%m}">mbcapitalstrategies.com/newsletter/</a></div>
 </div>
 <div class="recht">
  <h2 style="font-size:17pt;margin:8mm 0 3mm">Wichtiger Hinweis</h2>
  <p><b>Keine Anlageberatung.</b> Dieses Dokument dient ausschließlich der Information und ist keine Kauf- oder Verkaufsempfehlung. Prüfe jede Entscheidung selbst und berücksichtige dein eigenes Risiko.</p>
  <p><b>Dividenden sind nicht garantiert.</b> Vergangene Zahlungen begründen keinen Anspruch auf künftige. Variable Dividenden aus der Schifffahrt können stark sinken oder ausfallen.</p>
  <p><b>Datenbasis.</b> Kurse: Schlusskurs {kursdatum}. Dividenden, Payout, Cashflow, Verschuldung und 5-Jahres-Renditen: Financial Modeling Prep (FMP), Stand {st}; {ABGLEICH_LANG}. Alle Beträge in US-Dollar (US-Börsennotiz). „n. v.“ beim Payout auf Gewinnbasis: Gewinn je Aktie laut Datenquelle negativ oder nicht verwertbar, dann zählt der Payout auf Cashflow-Basis. Angaben ohne Gewähr.</p>
  <p><b>Interessenkonflikt.</b> Ich kann in einzelnen der genannten Aktien investiert sein.</p>
  <p style="color:{GOLD};margin-top:5mm">© MB Capital Strategies · Marco Bozem · mbcapitalstrategies.com</p>
 </div>
</section>
</body></html>"""


if __name__ == "__main__":
    daten = json.load(open(sys.argv[1]))
    stichtag = dt.date.fromisoformat(sys.argv[2]); kursdatum = sys.argv[3]
    titel, drin, raus, h = bauen(daten, stichtag, kursdatum, sys.argv[4], sys.argv[5])
    open(sys.argv[6], "w", encoding="utf-8").write(h)
    print(titel); [print(f"  {r['ticker']:5} {r['sektor']:10} {r['rendite']:.2f}% (TTM {r['ttm']:.2f}) Ø5J {r['schnitt5']:.2f} x{r['abstand']:.2f} payG {r['pay_g']:.0f}% payF {(r['pay_f'] or 0):.0f}%") for r in drin]
    print("raus:", ", ".join(f"{r['ticker']}({r['grund']})" for r in raus))
