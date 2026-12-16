(function () {
  "use strict";

  // 1) Every table scrolls inside its own frame (nothing is cut off on small screens)
  document.querySelectorAll(".content table.table").forEach(function (t) {
    var p = t.parentElement;
    if (p.classList.contains("table-wrap") || p.classList.contains("table-responsive")) return;
    var w = document.createElement("div");
    w.className = "table-wrap";
    p.insertBefore(w, t);
    w.appendChild(t);
  });

  // 2) Soft ripple when a button is pressed
  var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  document.addEventListener("pointerdown", function (e) {
    if (calm || !e.target.closest) return;
    var b = e.target.closest(".btn");
    if (!b || b.disabled || b.classList.contains("disabled")) return;
    var r = b.getBoundingClientRect();
    var size = Math.max(r.width, r.height) * 2;
    var s = document.createElement("span");
    s.className = "ripple";
    s.style.width = s.style.height = size + "px";
    s.style.left = (e.clientX - r.left - size / 2) + "px";
    s.style.top = (e.clientY - r.top - size / 2) + "px";
    b.appendChild(s);
    setTimeout(function () { s.remove(); }, 650);
  }, { passive: true });

  // 3) Show / hide password
  document.querySelectorAll("[data-pw-toggle]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var input = document.getElementById(btn.getAttribute("data-pw-toggle"));
      if (!input) return;
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.textContent = show ? "Hide" : "Show";
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
    });
  });
})();
(function () {
  var cards = document.querySelectorAll(".stat, .action");
  cards.forEach(function (c) {
    c.addEventListener("pointermove", function (e) {
      var r = c.getBoundingClientRect();
      c.style.setProperty("--x", (e.clientX - r.left) + "px");
      c.style.setProperty("--y", (e.clientY - r.top) + "px");
    });
  });
  if (!("IntersectionObserver" in window)) return;
  document.documentElement.classList.add("js");
  var seen = new IntersectionObserver(function (list) {
    var n = 0;
    list.forEach(function (en) {
      if (!en.isIntersecting) return;
      en.target.style.transitionDelay = (n++ * 70) + "ms";
      en.target.classList.add("seen");
      seen.unobserve(en.target);
      setTimeout(function () { en.target.style.transitionDelay = ""; }, 1200);
    });
  });
  cards.forEach(function (c) { c.classList.add("reveal"); seen.observe(c); });
})();
