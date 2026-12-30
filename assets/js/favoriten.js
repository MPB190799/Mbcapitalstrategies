/* Google-Favoriten-Knopf am Ende der Blog-Artikel (30.12.2026). Nur ein Link, keine Cookies, keine Daten an Google vor dem Klick.
   Format laut Google: developers.google.com/search/docs/appearance/preferred-sources. Rueckweg: Ladezeile in nav.js/nav.min.js entfernen. */
(function () {
  if (window.__mbFavorit) return;
  window.__mbFavorit = 1;
  var p = location.pathname;
  if (!/^\/blog\/[^\/]+$/.test(p) || /\/(index|archiv)(\.html)?$/.test(p)) return;

  function einbauen() {
    var fuss = document.querySelector('footer');
    var art = document.querySelector('article') || document.querySelector('main');
    if ((!art && !fuss) || document.querySelector('.mb-favorit') || document.querySelector('.footer-preferred-source')) return;

    var st = document.createElement('style');
    st.textContent =
      '.mb-favorit{display:flex;align-items:center;gap:20px;margin:32px 0;padding:20px 24px;border-radius:14px;' +
      'border:1px solid rgba(212,175,55,.38);background:linear-gradient(135deg,rgba(212,175,55,.13) 0%,rgba(24,21,13,.94) 55%,rgba(14,13,10,.96) 100%),#14120b;color:#f1ece0;text-align:left}' +
      '.mb-favorit div{flex:1 1 auto;min-width:0}' +
      '.mb-favorit strong{display:block;margin:0 0 4px;font-size:1.05rem;line-height:1.35;color:#fff}' +
      '.mb-favorit span{display:block;font-size:.93rem;line-height:1.5;color:#cfc8b6}' +
      '.mb-favorit a.mb-favorit-knopf,.mb-favorit a.mb-favorit-knopf:visited{flex:0 0 auto;display:inline-block;padding:12px 20px;border-radius:9px;' +
      'background:#d4af37;color:#15120a;font-weight:700;font-size:.95rem;line-height:1.3;text-decoration:none;border:0}' +
      '.mb-favorit a.mb-favorit-knopf:hover{background:#e6c558;color:#15120a}' +
      '.mb-favorit a.mb-favorit-knopf:focus-visible{outline:3px solid #fff;outline-offset:2px}' +
      '@media(max-width:640px){.mb-favorit{flex-direction:column;align-items:stretch;gap:14px;padding:18px}.mb-favorit a.mb-favorit-knopf{text-align:center}}' +
      '@media print{.mb-favorit{display:none}}';
    document.head.appendChild(st);

    var box = document.createElement('aside');
    box.className = 'mb-favorit';
    box.setAttribute('aria-label', 'MB Capital Strategies bei Google als Favorit speichern');
    box.innerHTML = '<div><strong>Meine Analysen bei Google leichter wiederfinden</strong>' +
      '<span>Speichere MB Capital Strategies als Favorit, dann zeigt dir Google passende neue Artikel von mir öfter an.</span></div>' +
      '<a class="mb-favorit-knopf" href="https://www.google.com/preferences/favorites?q=mbcapitalstrategies.com" target="_blank" rel="noopener">Zu Favoriten hinzufügen</a>';
    box.querySelector('a').addEventListener('click', function () {
      if (typeof window.gtag === 'function') window.gtag('event', 'google_favorit_klick', { event_label: p });
    });

    // Vor den letzten Hinweiskasten, sonst ans Artikelende, sonst vor die Fusszeile.
    var hinweise = Array.prototype.filter.call(document.querySelectorAll('.disclaimer'), function (h) { return !h.closest('footer'); });
    var hinweis = hinweise[hinweise.length - 1];
    if (hinweis) hinweis.parentNode.insertBefore(box, hinweis);
    else if (art) art.appendChild(box);
    else {
      box.style.maxWidth = '820px';
      box.style.margin = '32px auto';
      fuss.parentNode.insertBefore(box, fuss);
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', einbauen);
  else einbauen();
}());
