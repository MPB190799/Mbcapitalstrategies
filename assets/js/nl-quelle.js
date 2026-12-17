/* Eigenstaendige Fassung des Quellen-Blocks aus nav.js (Funnel 17.12.2026) fuer Seiten ohne nav.js/nav.min.js
   (tools/dividend-calculator, dividend-snowball, shipping-cashflow). Doppelt eingebunden ist harmlos
   (data-mb-quelle). Aus: window.MB_NL_QUELLE_AUS = true. Rueckweg: <script src="/assets/js/nl-quelle.js"> entfernen. */
(function () {
  'use strict';
  if (window.MB_NL_QUELLE_AUS) return;
  var W = 'https://mb-newsletter-subscribe.mbcapitalstrategies.workers.dev/subscribe';
  function quelle() {
    var p = new URLSearchParams(window.location.search);
    var ref = p.get('ref') || p.get('src') || '';
    if (!ref && p.get('utm_source')) ref = p.get('utm_source') + (p.get('utm_campaign') ? '-' + p.get('utm_campaign') : '');
    try { if (ref) sessionStorage.setItem('mbcs_ref', ref); else ref = sessionStorage.getItem('mbcs_ref') || ''; } catch (e) {}
    var pfad = window.location.pathname.replace(/\.html$/, '').replace(/\/index$/, '').replace(/^\/+|\/+$/g, '') || 'start';
    var s = 'seite-' + pfad + (ref ? '-' + ref : '');
    return s.toLowerCase().replace(/[^a-z0-9_-]+/g, '-').slice(0, 80);
  }
  function verdrahten() {
    if (/^\/insider(\/|$)/.test(window.location.pathname)) return; // /insider/ hat eigenen Block
    var forms = document.querySelectorAll('form[action*="sibforms.com/serve"]');
    Array.prototype.forEach.call(forms, function (f) {
      if (f.getAttribute('data-mb-quelle') === '1') return;
      f.setAttribute('data-mb-quelle', '1');
      f.addEventListener('submit', function (ev) {
        if (f.getAttribute('data-fallback') === '1') return;
        var inp = f.querySelector('input[name="EMAIL"]');
        var falle = f.querySelector('input[name="email_address_check"]');
        if (!inp || !window.fetch || (falle && falle.value)) return; // normaler Brevo-Weg
        ev.preventDefault();
        var btn = f.querySelector('button[type="submit"],input[type="submit"]');
        if (btn) btn.disabled = true;
        fetch(W, { method: 'POST', headers: { 'Content-Type': 'application/json' },
                   body: JSON.stringify({ email: inp.value, source: quelle() }) })
          .then(function (r) { return r.json(); })
          .then(function (d) {
            if (!d) throw new Error('leer');
            var msg = document.createElement('p');
            msg.setAttribute('role', 'status');
            msg.style.cssText = 'margin:12px 0 0;padding:14px 16px;border-radius:6px;background:rgba(34,197,94,.12);border:1px solid rgba(34,197,94,.45);line-height:1.5';
            if (d.ok) {
              msg.textContent = 'Fast geschafft! Bitte bestätige deine Anmeldung über den Link in der E-Mail, die gerade kommt (auch im Spam-Ordner nachsehen). Danach bekommst du sofort dein Gratis-PDF.';
              try { if (typeof window.gtag === 'function') window.gtag('event', 'newsletter_signup_success', { event_category: 'conversion', event_label: window.location.pathname }); } catch (e) {}
              f.replaceWith(msg);
            } else if (/bereits/.test(d.msg || '')) {
              msg.textContent = 'Diese E-Mail-Adresse ist schon eingetragen. Der nächste Insider kommt am Sonntag.';
              f.replaceWith(msg);
            } else { throw new Error(d.msg || 'fehler'); }
          })
          .catch(function () { f.setAttribute('data-fallback', '1'); if (btn) btn.disabled = false; f.submit(); });
      });
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', verdrahten);
  else verdrahten();
}());
