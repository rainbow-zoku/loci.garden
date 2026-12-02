/* THEME.JS: the light/dark switch, on every page.
   Load it in <head> before the stylesheets: it applies a saved choice at
   once (no flash), then puts the switch into the header's dose slot. */
(function () {
  var root = document.documentElement;
  try { var t = localStorage.getItem('loci-theme'); if (t === 'light' || t === 'dark') root.setAttribute('data-theme', t); } catch (e) {}
  function mount() {
    var slot = document.querySelector('.site-slot[data-slot="dose"]');
    if (!slot || slot.firstChild) return;
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'site-dose'; b.id = 'btn-theme';
    slot.appendChild(b);
    function current() { var t = root.getAttribute('data-theme'); if (t) return t; return matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'; }
    function label() { var n = current() === 'dark' ? 'light' : 'dark'; b.textContent = '◐ ' + n; b.setAttribute('aria-label', 'Switch to the ' + n + ' theme'); }
    b.addEventListener('click', function () {
      var n = current() === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', n);
      try { localStorage.setItem('loci-theme', n); } catch (e) {}
      label();
    });
    try { matchMedia('(prefers-color-scheme: light)').addEventListener('change', label); } catch (e) {}
    label();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();
})();
