(function () {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

  document.querySelectorAll('.stat b').forEach(function (el) {
    var raw = el.textContent.trim();
    var m = raw.match(/^(\d+(?:\.\d+)?)(%?)$/);
    if (!m) return;
    var target = parseFloat(m[1]);
    var suffix = m[2];
    var decimals = (m[1].split('.')[1] || '').length;
    var start = null;
    var duration = 700;

    el.textContent = (0).toFixed(decimals) + suffix;

    function step(ts) {
      if (start === null) start = ts;
      var p = Math.min((ts - start) / duration, 1);
      var eased = 1 - Math.pow(1 - p, 3);
      el.textContent = (target * eased).toFixed(decimals) + suffix;
      if (p < 1) {
        requestAnimationFrame(step);
      } else {
        el.textContent = raw;
      }
    }
    requestAnimationFrame(step);
  });
})();