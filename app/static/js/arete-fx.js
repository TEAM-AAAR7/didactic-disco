/* ARETE fx — intro control. No dependencies. */
(function () {
  "use strict";
  var root = document.documentElement;
  var intro = document.getElementById("fx-intro");
  if (!intro) { root.classList.remove("fx-hold"); return; }

  if (!root.classList.contains("fx-intro-on")) {
    intro.remove();
    root.classList.remove("fx-hold");
    return;
  }

  var ended = false;
  function end() {
    if (ended) return;
    ended = true;
    intro.classList.add("fx-out");
    root.classList.remove("fx-hold");          /* page content starts rising now */
    setTimeout(function () {
      intro.remove();
      root.classList.remove("fx-intro-on");
    }, 700);
  }

  intro.addEventListener("click", end);
  addEventListener("keydown", end, { once: true });
  setTimeout(end, 2600);
})();