(function () {
  var root = document.documentElement;

  function applyTheme(t) {
    root.setAttribute("data-theme", t);
    root.setAttribute("data-bs-theme", t);
    var label = document.getElementById("theme-label");
    if (label) label.textContent = t === "dark" ? "Light mode" : "Dark mode";
  }
  applyTheme(root.getAttribute("data-theme") || "light");

  function saveTheme(t) {
    try { localStorage.setItem("arete.theme", t); } catch (e) {}
    var meta = document.querySelector('meta[name="csrf-token"]');
    if (!meta) return;
    fetch("/auth/theme", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": meta.content },
      body: JSON.stringify({ theme: t })
    }).catch(function () {});
  }

  document.querySelectorAll("[data-theme-toggle]").forEach(function (b) {
    b.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
      saveTheme(next);
    });
  });

  var side = document.getElementById("side");
  var scrim = document.getElementById("scrim");
  function setOpen(open) {
    if (!side || !scrim) return;
    side.classList.toggle("open", open);
    scrim.classList.toggle("on", open);
  }
  document.querySelectorAll("[data-menu]").forEach(function (b) {
    b.addEventListener("click", function () { setOpen(!side.classList.contains("open")); });
  });
  if (scrim) scrim.addEventListener("click", function () { setOpen(false); });

  document.querySelectorAll(".flash .x").forEach(function (b) {
    b.addEventListener("click", function () { b.closest(".flash").remove(); });
  });

  var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  document.querySelectorAll("[data-count]").forEach(function (el) {
    var target = parseInt(el.getAttribute("data-count"), 10) || 0;
    if (calm || target === 0) { el.textContent = target; return; }
    var start = null;
    function tick(ts) {
      if (start === null) start = ts;
      var p = Math.min((ts - start) / 700, 1);
      el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  });

  document.addEventListener("submit", function (e) {
    var form = e.target;
    if ((form.method || "").toLowerCase() !== "post") return;
    var btn = form.querySelector("button:not([type=button])");
    if (btn) setTimeout(function () { btn.disabled = true; }, 0);
  });
  window.addEventListener("pageshow", function () {
    document.querySelectorAll("form button:disabled").forEach(function (b) { b.disabled = false; });
  });
})();