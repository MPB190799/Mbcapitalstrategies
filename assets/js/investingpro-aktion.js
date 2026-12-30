/* InvestingPro: aktuelle Rabatt-Phase an EINER Stelle (29.12.2026).
   Quelle der Daten: offizieller Partnerfahrplan Q4. Neue Phase: nur PHASEN ergaenzen.
   Ausserhalb jeder Phase bleibt ueberall der dauerhafte 15-%-Text stehen. Startseite: Zeitfenster zusaetzlich inline im <head>. */
(function () {
  var PHASEN = [
    { name: 'New Year Sale', rabatt: 'bis zu 55 %', bisText: '28.01.2027', von: '2026-12-17T18:00:00Z', bis: '2027-01-28T23:59:59Z' }
  ];
  var jetzt = Date.now();
  var p = PHASEN.filter(function (x) { return jetzt >= Date.parse(x.von) && jetzt <= Date.parse(x.bis); })[0];
  if (!p) return;
  function alle(s, f) { Array.prototype.forEach.call(document.querySelectorAll(s), f); }
  function start() {
    alle('[data-ip]', function (e) { var w = p[e.getAttribute('data-ip')]; if (w) e.textContent = w; });
    alle('.ip-sale', function (e) { e.style.display = ''; });
    alle('.ip-evergreen', function (e) { e.style.display = 'none'; });
    if (/\/investingpro-/.test(location.pathname)) return;
    alle('a[href*="investing-referral.com"],a[href="/investingpro-black-friday.html"]', function (a) {
      if (a.closest('.ip-sale')) return;
      var k = a.childNodes;
      for (var i = 0; i < k.length; i++) {
        if (k[i].nodeType !== 3 || !/15\s*%\s*Rabatt/.test(k[i].nodeValue)) continue;
        k[i].nodeValue = k[i].nodeValue.replace(/15\s*%\s*Rabatt/, p.rabatt + ' Rabatt')
          .replace(/\s*([\u2192*]*)\s*$/, ' (bis ' + p.bisText.slice(0, 6) + ') $1');
      }
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
}());
