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

/* Click feedback: a gold burst where you click, and a loading bar while pages change */
(function () {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  function burst(x, y) {
    for (var i = 0; i < 10; i++) {
      var dot = document.createElement("i");
      dot.className = "spark";
      dot.style.left = x + "px";
      dot.style.top = y + "px";
      document.body.appendChild(dot);
      var angle = (Math.PI * 2 * i) / 10;
      var far = 28 + Math.random() * 26;
      var move = dot.animate([
        { transform: "translate(-50%,-50%) scale(1)", opacity: 1 },
        { transform: "translate(" + (Math.cos(angle) * far - 4) + "px," + (Math.sin(angle) * far - 4) + "px) rotate(180deg) scale(0)", opacity: 0 }
      ], { duration: 550, easing: "cubic-bezier(.2,.8,.2,1)" });
      move.onfinish = dot.remove.bind(dot);
    }
  }

  document.addEventListener("pointerdown", function (e) {
    var hit = e.target.closest && e.target.closest("a, button, .action, .stat, input[type=checkbox], input[type=radio], label");
    if (!hit || hit.disabled) return;
    burst(e.clientX, e.clientY);
    hit.animate([{ scale: "1" }, { scale: ".95" }, { scale: "1" }], { duration: 250 });
  }, { passive: true });

  var bar = document.createElement("div");
  bar.className = "loadbar";
  document.body.appendChild(bar);
  var timer;
  function stop() { bar.classList.remove("go"); }
  function start() {
    bar.classList.add("go");
    clearTimeout(timer);
    timer = setTimeout(stop, 4000);
  }
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey || a.target || a.hasAttribute("download")) return;
    if (a.origin === location.origin && a.getAttribute("href").charAt(0) !== "#") start();
  });
  document.addEventListener("submit", function (e) { if (!e.defaultPrevented) start(); });
  window.addEventListener("pageshow", stop);
})();
/* Scroll focus: fade in on entering the screen, fade out on leaving */
(function () {
  if (!("IntersectionObserver" in window)) return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  var blocks = document.querySelectorAll(
    ".content > *:not(script):not(style):not(.stats):not(.actions):not(.row), " +
    ".content .stat, .content .action, .content .row > [class*='col'], .content tbody tr"
  );

  var watcher = new IntersectionObserver(function (entries) {
    var order = 0;
    entries.forEach(function (entry) {
      var el = entry.target;
      var show = entry.isIntersecting || el.contains(document.activeElement);
      el.style.transitionDelay = show ? Math.min(order++, 8) * 70 + "ms" : "0ms";
      el.classList.toggle("in", show);
    });
  }, { rootMargin: "0px 0px -40px 0px" });

  blocks.forEach(function (el) {
    el.classList.remove("reveal");
    el.classList.add("sr");
    watcher.observe(el);
  });
})();