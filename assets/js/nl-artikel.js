/* Newsletter-Anmeldung am Ende von Blog-Artikeln ohne eigenes Anmeldefeld (30.12.2026).
   Sendet an denselben Anmelde-Worker wie nav.js (Double-Opt-In), source = "artikel-<slug>[-<ref>]".
   Aus: window.MB_NL_ARTIKEL_AUS = true. Rueckweg: Ladezeile in nav.js und nav.min.js entfernen. */
(function () {
  'use strict';
  if (window.MB_NL_ARTIKEL_AUS || document.getElementById('mb-nl-artikel')) return;
  if (!/^\/blog\/[^\/]+$/.test(location.pathname) || /\/(index|archiv)(\.html)?$/.test(location.pathname)) return;
  if (document.querySelector('input[type="email"]')) return;
  var artikel = document.querySelector('article') || document.querySelector('main'), fuss = document.querySelector('footer');
  if ((!artikel && !fuss) || !document.querySelector('h1') || document.body.textContent.length < 1500) return;
  var W = 'https://mb-newsletter-subscribe.mbcapitalstrategies.workers.dev/subscribe';

  function quelle() {
    var p = new URLSearchParams(location.search), ref = p.get('ref') || p.get('src') || p.get('utm_source') || '';
    try { ref = ref || sessionStorage.getItem('mbcs_ref') || ''; } catch (e) { ref = ref || ''; }
    var slug = location.pathname.replace(/\.html$/, '').split('/').pop();
    return ('artikel-' + slug + (ref ? '-' + ref : '')).toLowerCase().replace(/[^a-z0-9_-]+/g, '-').slice(0, 80);
  }

  var stil = document.createElement('style');
  stil.textContent = '#mb-nl-artikel{margin:36px 0;padding:26px 28px;background:linear-gradient(135deg,#17130c,#0f0d0a);border:1px solid rgba(212,175,55,.28);border-left:4px solid #D4AF37;border-radius:14px;font-family:Outfit,sans-serif;box-sizing:border-box}' +
    '#mb-nl-artikel .nla-t{color:#D4AF37;font-size:1.12rem;font-weight:700;line-height:1.35;margin:0 0 8px}' +
    '#mb-nl-artikel p{color:#d9d5cc;font-size:.95rem;line-height:1.6;margin:0 0 16px}' +
    '#mb-nl-artikel form{display:flex;flex-wrap:wrap;gap:10px;margin:0}' +
    '#mb-nl-artikel input{flex:1 1 210px;min-width:0;padding:13px 14px;font:inherit;font-size:16px;color:#f4f1ea;background:#0c0b09;border:1px solid #6b5a24;border-radius:6px;box-sizing:border-box}' +
    '#mb-nl-artikel input::placeholder{color:#a39d90;opacity:1}' +
    '#mb-nl-artikel button{flex:0 0 auto;padding:13px 24px;font:inherit;font-size:.95rem;font-weight:700;color:#0c0b09;background:#D4AF37;border:0;border-radius:6px;cursor:pointer}' +
    '#mb-nl-artikel button:hover{background:#e3c257}#mb-nl-artikel button:disabled{opacity:.6;cursor:wait}' +
    '#mb-nl-artikel input:focus-visible,#mb-nl-artikel button:focus-visible{outline:2px solid #f4e3a1;outline-offset:2px}' +
    '#mb-nl-artikel .nla-k{font-size:.8rem;color:#a8a294;margin:12px 0 0}#mb-nl-artikel .nla-k a{color:#D4AF37}' +
    '#mb-nl-artikel .nla-m{margin:12px 0 0}#mb-nl-artikel .nla-m:empty{display:none}' +
    '@media(max-width:480px){#mb-nl-artikel{padding:22px 18px}#mb-nl-artikel button{flex:1 1 100%}}';
  document.head.appendChild(stil);

  var box = document.createElement('aside');
  box.id = 'mb-nl-artikel';
  box.setAttribute('aria-label', 'Newsletter-Anmeldung');
  box.innerHTML = '<div class="nla-t">Wochenrückblick Hard Assets &amp; Dividenden, kostenlos</div>' +
    '<p>Jeden Sonntag das Wichtigste aus Shipping, Minen, Energie und REITs, dazu das Gratis-PDF zum Start.</p>' +
    '<form novalidate><input type="email" name="email" autocomplete="email" required aria-label="E-Mail-Adresse" placeholder="deine@email.de">' +
    '<button type="submit">Kostenlos anmelden</button></form>' +
    '<p class="nla-m" role="status"></p>' +
    '<p class="nla-k">Du bestätigst per E-Mail-Link und kannst dich jederzeit abmelden. Keine Anlageberatung. <a href="/datenschutz.html">Datenschutz</a></p>';

  // Vor den Google-Favoriten-Kasten bzw. den letzten Hinweiskasten, sonst ans Artikelende
  var hinweise = Array.prototype.filter.call(document.querySelectorAll('.disclaimer'), function (h) { return !h.closest('footer'); });
  var vor = document.querySelector('.mb-paid-hint') || document.querySelector('.mb-favorit') || hinweise[hinweise.length - 1];
  if (!artikel) { box.style.maxWidth = '820px'; box.style.margin = '36px auto'; box.style.width = 'calc(100% - 32px)'; }
  if (vor) vor.parentNode.insertBefore(box, vor);
  else if (artikel) artikel.appendChild(box);
  else fuss.parentNode.insertBefore(box, fuss);

  var form = box.querySelector('form'), feld = form.querySelector('input'), knopf = form.querySelector('button'), msg = box.querySelector('.nla-m');
  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var mail = feld.value.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(mail)) { msg.textContent = 'Bitte gib eine gültige E-Mail-Adresse ein.'; feld.focus(); return; }
    knopf.disabled = true;
    msg.textContent = 'Wird angemeldet …';
    try { if (typeof window.gtag === 'function') window.gtag('event', 'newsletter_cta_click', { event_category: 'engagement', event_label: 'artikel-ende' }); } catch (e) { console.warn(e); }
    fetch(W, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: mail, source: quelle() }) })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (d && d.ok) {
          form.remove();
          msg.textContent = 'Fast geschafft! Bitte bestätige den Link in der E-Mail, die gerade kommt (auch im Spam-Ordner nachsehen).';
          try { if (typeof window.gtag === 'function') window.gtag('event', 'newsletter_signup_success', { event_category: 'conversion', event_label: location.pathname }); } catch (e) { console.warn(e); }
        } else if (d && /bereits/.test(d.msg || '')) {
          form.remove();
          msg.textContent = 'Diese E-Mail-Adresse ist schon eingetragen. Der nächste Wochenrückblick kommt am Sonntag.';
        } else { throw new Error((d && d.msg) || 'Antwort leer'); }
      })
      .catch(function () {
        knopf.disabled = false;
        msg.innerHTML = 'Das hat gerade nicht geklappt. Bitte nutze die <a href="/insider/" style="color:#D4AF37">Anmeldeseite</a>.';
      });
  });
}());
