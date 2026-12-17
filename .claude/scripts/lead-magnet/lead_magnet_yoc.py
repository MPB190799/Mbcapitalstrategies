#!/usr/bin/env python3
"""lead_magnet_yoc.py - baut das Gratis-PDF "Dividendenaktien mit >= 8 % Rendite" (Lead-Magnet) aus FMP-Daten.

Eingabe: JSON je Ticker {sektor, name, boerse, branche, waehrung, aktiv, kurs, kurs_ts, payout, icr, de, div[...]}
(Abruf siehe holen() / --holen). Filter: aktiv, Dividendenrendite TTM (gesamt, Sonderzahlungen getrennt
ausgewiesen) >= 8 %, Payout (FMP, Gewinnbasis, TTM) > 0 und < 90 %. Ausgabe: HTML (Premium-Look der Website,
Schriften eingebettet) -> PDF ohne Browser-Kopf-/Fusszeilen.
Anlass 17.12.2026: altes PDF zeigte Kurse vom 01.10., "Top 6" unter Namen "Top 10", Dateipfade auf jeder Seite.
"""
import base64, datetime as dt, html, json, os, re, sys

MIN_RENDITE, MAX_PAYOUT = 8.0, 0.90
GOLD, IVORY, BG = "#d4af37", "#f1ecdf", "#0c0b09"


def auswerten(daten, stichtag):
    grenze = stichtag - dt.timedelta(days=365)
    out = []
    for t, x in daten.items():
        kurs = x.get("kurs") or 0
        divs = [v for v in x.get("div") or [] if v.get("date") and grenze < dt.date.fromisoformat(v["date"]) <= stichtag and v.get("dividend")]
        # Datenpruefung: gleicher Ex-Tag mit fast gleichem Betrag = doppelter Eintrag bei FMP (z. B. ADR-Daten)
        doppelt = any(a["date"] == b["date"] and abs(a["dividend"] - b["dividend"]) <= 0.05 * max(a["dividend"], b["dividend"])
                      for i, a in enumerate(x.get("div") or []) for b in (x.get("div") or [])[i + 1:] if a.get("dividend") and b.get("dividend"))
        gesamt = sum(v["dividend"] for v in divs)
        sonder = sum(v["dividend"] for v in divs if (v.get("frequency") or "").lower() == "special")
        r = dict(x, ticker=t, gesamt=gesamt, sonder=sonder, rendite=(gesamt / kurs * 100 if kurs else 0), divs=divs)
        r["grund"] = ("nicht aktiv gehandelt" if not x.get("aktiv") else
                      "keine Kursdaten" if not kurs else
                      "Dividendendaten uneindeutig (doppelte Eintraege)" if doppelt else
                      f"Rendite {r['rendite']:.1f} % < {MIN_RENDITE:.0f} %" if r["rendite"] < MIN_RENDITE else
                      "Payout unbekannt" if not x.get("payout") or x["payout"] <= 0 else
                      f"Payout {x['payout']*100:.0f} % >= 90 %" if x["payout"] >= MAX_PAYOUT else "")
        out.append(r)
    drin = sorted([r for r in out if not r["grund"]], key=lambda r: -r["rendite"])
    return drin, [r for r in out if r["grund"]]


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


BRANCHE = {"LPG": "LPG-Tanker", "ZIM": "Containerschifffahrt", "SBLK": "Trockenmassengut", "FRO": "Öltanker",
           "DHT": "Öltanker (VLCC)", "INSW": "Öl- und Produkttanker", "TRMD": "Produkttanker"}


def branche(r):
    return BRANCHE.get(r["ticker"]) or {"Marine Shipping": "Schifffahrt"}.get(r.get("branche"), r.get("branche") or r["sektor"])


def nur_unregelmaessig(r):
    return {d.get("frequency") or "" for d in r["divs"]} == {"Special"}


def art(r, v):
    if nur_unregelmaessig(r):
        return "unregelmäßig"
    return "Sonder" if (v.get("frequency") or "").lower() == "special" else "regulär"


def hinweis_text(r):
    f = {d.get("frequency") or "" for d in r["divs"]}
    if f == {"Special"}:
        return "Zahlt ausschließlich unregelmäßige Dividenden (vom Unternehmen als „irregular“ erklärt)."
    if r["sonder"]:
        return f"Davon {de(r['sonder'])} $ als Sonder-/Zusatzdividende (Einstufung laut FMP)."
    return "Variable Dividende: Die Höhe richtet sich nach dem Gewinn bzw. Cashflow."


def bauen(daten, stichtag, kursdatum, fontdir, logo_png):
    drin, raus = auswerten(daten, stichtag)
    n = len(drin)
    schnitt = sum(r["rendite"] for r in drin) / n if n else 0
    sektoren = sorted({r["sektor"] for r in drin})
    maxr = max((r["rendite"] for r in drin), default=1)
    logo = base64.b64encode(open(logo_png, "rb").read()).decode()
    e = html.escape
    balken = "".join(
        f'<div class="bar"><span class="bt">{e(r["ticker"])}</span><span class="bb"><i style="width:{r["rendite"]/maxr*100:.1f}%"></i></span>'
        f'<span class="bv">{de(r["rendite"],1)} %</span></div>' for r in drin)
    karten = []
    for i, r in enumerate(drin, 1):
        zeilen = "".join(f"<tr><td>{de(v['dividend'])} $</td><td>{datum(v['date'])}</td><td>{datum(v.get('paymentDate'))}</td>"
                         f"<td>{art(r, v)}</td></tr>"
                         for v in r["divs"][:8])
        karten.append(f"""
<div class="karte">
 <div class="kkopf"><div class="nr">{i:02d}</div><div class="kname"><h3>{e(r['name'])}</h3>
  <div class="tick">{e(r['ticker'])} · {e(r['boerse'] or '')} · {e(branche(r))}</div></div>
  <div class="rend"><b>{de(r['rendite'],1)} %</b><span>Dividendenrendite TTM</span></div></div>
 <div class="stats">
  <div><b>{de(r['kurs'])} $</b><span>Kurs {kursdatum}</span></div>
  <div><b>{de(r['gesamt'])} $</b><span>Dividende 12 Mon.</span></div>
  <div><b>{de(r['payout']*100,0)} %</b><span>Payout (Gewinn)</span></div>
  <div><b>{de(r['icr'],1) if r.get('icr') else '–'}</b><span>Zinsdeckung</span></div>
  <div><b>{de(r['de']) if r.get('de') is not None else '–'}</b><span>Verschuldung (D/E)</span></div>
 </div>
 <p class="note">{hinweis_text(r)}</p>
 <table><tr><th>Betrag</th><th>Ex-Tag</th><th>Zahltag</th><th>Art</th></tr>{zeilen}</table>
</div>""")
    seiten_karten = [karten[i:i + 2] for i in range(0, len(karten), 2)]
    vergleich = ('<div class="karte"><h3 style="font-family:Cormorant Garamond,serif;font-size:17pt;font-weight:600;margin-bottom:3mm">Alle Kandidaten im Vergleich</h3>'
                 '<table><tr><th>Aktie</th><th>Rendite TTM</th><th>davon Sonder</th><th>Payout</th><th>Zinsdeckung</th><th>D/E</th></tr>'
                 + "".join(f"<tr><td>{e(r['ticker'])}</td><td>{de(r['rendite'],1)} %</td><td>{'alles unregelm.' if nur_unregelmaessig(r) else de(r['sonder']) + ' $'}</td><td>{de(r['payout']*100,0)} %</td>"
                           f"<td>{de(r['icr'],1) if r.get('icr') else '–'}</td><td>{de(r['de']) if r.get('de') is not None else '–'}</td></tr>" for r in drin)
                 + '</table></div>')
    if seiten_karten and len(seiten_karten[-1]) == 1:
        seiten_karten[-1].append(vergleich)
    kseiten = "".join(f'<section class="seite"><div class="kopfzeile">MB CAPITAL STRATEGIES<span>Die Kandidaten · Seite {j+3}</span></div>{"".join(k)}</section>'
                      for j, k in enumerate(seiten_karten))
    sektor_satz = (f"Alle {n} Kandidaten kommen diesmal aus der Schifffahrt." if sektoren == ["Shipping"]
                   else "Die Kandidaten verteilen sich auf: " + ", ".join(sektoren) + ".")
    raus_bdc = sorted(r["ticker"] for r in raus if r["sektor"] in ("BDC", "Midstream", "Öl & Gas") and ">= 90" in r["grund"])
    titel = f"{n} Dividendenaktien mit über {MIN_RENDITE:.0f} % Rendite"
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
.regeln {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5mm; margin: 6mm 0; }}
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
.stats {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 2.5mm; margin: 4mm 0 2.5mm; }}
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
</style></head><body>
<section class="seite cover">
 <div class="marke"><img src="data:image/png;base64,{logo}" alt="">MB CAPITAL STRATEGIES · HARD ASSETS &amp; DIVIDENDEN</div>
 <h1>{n} Dividenden&shy;aktien mit <em>über {MIN_RENDITE:.0f} %</em> Rendite</h1>
 <p class="lead">Welche Werte meinen Dividenden-Filter heute bestehen: hohe Ausschüttung, gedeckt durch Gewinn, aktiv gehandelt. Mit Kursen und Dividenden der letzten zwölf Monate, Stand {st}.</p>
 <div class="kpis"><div><b>{n}</b><span>Aktien bestehen</span></div><div><b>{de(schnitt,1)} %</b><span>Ø Rendite TTM</span></div><div><b>{len(daten)}</b><span>Werte geprüft</span></div></div>
 <div class="chart"><h2>Dividendenrendite der letzten 12 Monate</h2>{balken}</div>
 <div class="fuss"><span>Kurse: Schlusskurs {kursdatum} · Daten: Financial Modeling Prep, jüngste Dividenden mit Unternehmensmeldungen abgeglichen</span><span>Keine Anlageberatung</span></div>
</section>
<section class="seite">
 <div class="kopfzeile">MB CAPITAL STRATEGIES<span>Methode · Seite 2</span></div>
 <h2 class="gross">So filtere ich</h2>
 <p class="lead" style="font-size:10.5pt">Ich bin Marco, kein Fondsmanager und kein Finanzberater. Ich investiere selbst, vor allem in Sachwerte mit hoher Ausschüttung. Dieses PDF legt offen, welche Aktien mein Filter nach aktuellem Stand passieren. Es ist keine Kaufempfehlung.</p>
 <div class="regeln">
  <div class="regel"><b>1</b><h3>Rendite ≥ {MIN_RENDITE:.0f} %</h3><p>Summe der Dividenden der letzten zwölf Monate (Ex-Tag) geteilt durch den aktuellen Kurs. Wer heute kauft, hat genau diese Rendite als Yield on Cost.</p></div>
  <div class="regel"><b>2</b><h3>Payout unter 90 %</h3><p>Die Ausschüttung muss aus dem Gewinn der letzten zwölf Monate gedeckt sein (Kennzahl von FMP). Sonst zahlt die Firma aus der Substanz.</p></div>
  <div class="regel"><b>3</b><h3>Sachwerte</h3><p>Geprüft wurden {len(daten)} Werte aus Schifffahrt, BDCs, Pipelines, Bergbau sowie Öl &amp; Gas, die in den USA gehandelt werden.</p></div>
  <div class="regel"><b>4</b><h3>Sonderzahlungen getrennt</h3><p>Sonder- und Zusatzdividenden sind in der Rendite enthalten, werden aber je Aktie einzeln ausgewiesen.</p></div>
 </div>
 <div class="box"><h3>Klumpenrisiko beachten</h3><p>{sektor_satz} Hohe Schifffahrts-Dividenden schwanken mit den Frachtraten und können schnell sinken. Im eigenen Depot setze ich mir deshalb eine Grenze von höchstens 30 % je Sektor.</p></div>
 <div class="box"><h3>Warum keine BDCs, Pipelines und Rohstoff-Royalties dabei sind</h3><p>{", ".join(raus_bdc) or "Keiner"} zahlen ebenfalls hohe Dividenden, scheitern aber an Regel 2: Gemessen am Gewinn liegt ihre Ausschüttungsquote über 90 %. Bei BDCs, Pipeline- und Royalty-Gesellschaften ist der Gewinn oft nicht die beste Messlatte (dort zählen Nettozinserträge bzw. ausschüttbarer Cashflow). Ich bleibe hier trotzdem bei einer einheitlichen Regel für alle.</p></div>
 <div class="box"><h3>So liest du die Karten</h3><p>Dividendenrendite TTM = Dividenden der letzten 12 Monate / Kurs. Zinsdeckung = operatives Ergebnis / Zinsaufwand. D/E = Schulden / Eigenkapital. Alle Beträge in US-Dollar.</p></div>
 <div class="fuss"><span>Stand {st}</span><span>mbcapitalstrategies.com</span></div>
</section>
{kseiten}
<section class="seite">
 <div class="kopfzeile">MB CAPITAL STRATEGIES<span>Wie es weitergeht</span></div>
 <h2 class="gross">Am Ball bleiben</h2>
 <div class="cta">
  <div><h3>Wochenrückblick, kostenlos</h3><p>Jeden Sonntag: was an den Märkten für Dividendenanleger wichtig war, Shipping, Rohstoffe, Energie und meine Einordnung.</p><a href="https://mbcapitalstrategies.com/insider/?utm_source=pdf&amp;utm_medium=leadmagnet&amp;utm_campaign=yoc-{stichtag:%Y%m}">mbcapitalstrategies.com/insider/</a></div>
  <div><h3>Earnings Insider</h3><p>Bezahlter Newsletter: Analyse am Tag der Quartalszahlen, ob die Dividende gedeckt bleibt.</p><a href="https://mbcapitalstrategies.com/newsletter/?utm_source=pdf&amp;utm_medium=leadmagnet&amp;utm_campaign=yoc-{stichtag:%Y%m}">mbcapitalstrategies.com/newsletter/</a></div>
 </div>
 <div class="recht">
  <h2 style="font-size:17pt;margin:8mm 0 3mm">Wichtiger Hinweis</h2>
  <p><b>Keine Anlageberatung.</b> Dieses Dokument dient ausschließlich der Information und ist keine Kauf- oder Verkaufsempfehlung. Prüfe jede Entscheidung selbst und berücksichtige dein eigenes Risiko.</p>
  <p><b>Dividenden sind nicht garantiert.</b> Vergangene Zahlungen begründen keinen Anspruch auf künftige. Besonders variable Dividenden aus der Schifffahrt können stark sinken oder ausfallen.</p>
  <p><b>Datenbasis.</b> Kurse: Schlusskurs {kursdatum}. Dividenden, Payout, Zinsdeckung und Verschuldung: Financial Modeling Prep (FMP), Stand {st}; die jüngsten Dividenden je Aktie wurden mit den Meldungen der Unternehmen abgeglichen. Angaben ohne Gewähr.</p>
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
    print(titel); [print(f"  {r['ticker']:5} {r['rendite']:.2f}% payout {r['payout']*100:.0f}%") for r in drin]
    print("raus:", ", ".join(f"{r['ticker']}({r['grund']})" for r in raus))
