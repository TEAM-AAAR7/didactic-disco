/* ARETE live filter - no page refresh, filter is remembered. */
(function () {
  "use strict";
  var form = document.querySelector("[data-live-filter]");
  var box = document.querySelector("[data-live-results]");
  if (!form || !box || !window.fetch || !window.DOMParser || !window.URLSearchParams) return;

  var clearBtn = form.querySelector("[data-live-clear]");
  var KEY = "arete.filter:" + location.pathname;
  var timer = null, ctrl = null, seq = 0;

  function readParams() {
    var p = new URLSearchParams();
    Array.prototype.forEach.call(form.elements, function (el) {
      if (!el.name || el.disabled) return;
      var v = (el.value || "").trim();
      if (v) p.set(el.name, v);
    });
    return p;
  }

  function save(qs) {
    try { if (qs) sessionStorage.setItem(KEY, qs); else sessionStorage.removeItem(KEY); } catch (e) { }
  }
  function load() {
    try { return sessionStorage.getItem(KEY) || ""; } catch (e) { return ""; }
  }

  function syncForm(params) {
    Array.prototype.forEach.call(form.elements, function (el) {
      if (el.name) el.value = params.get(el.name) || "";
    });
  }

  function run(params, opts) {
    opts = opts || {};
    var qs = params.toString();
    var url = location.pathname + (qs ? "?" + qs : "");
    var mine = ++seq;
    if (ctrl) ctrl.abort();
    ctrl = new AbortController();
    box.style.transition = "opacity .15s";
    box.style.opacity = ".55";

    fetch(url, {
      headers: { "X-Requested-With": "fetch" },
      credentials: "same-origin",
      signal: ctrl.signal
    })
      .then(function (res) {
        if (!res.ok) throw new Error("status " + res.status);
        return res.text();
      })
      .then(function (html) {
        if (mine !== seq) return;
        var doc = new DOMParser().parseFromString(html, "text/html");
        var fresh = doc.querySelector("[data-live-results]");
        if (!fresh) { location.href = url; return; } /* e.g. session expired */
        box.innerHTML = fresh.innerHTML;
        syncForm(params);
        history.replaceState(null, "", url);
        save(qs);
        if (clearBtn) clearBtn.hidden = !qs;
      })
      .catch(function (err) {
        if (err && err.name === "AbortError") return;
        if (opts.restoring) { save(""); return; } /* stored filter no longer valid */
        form.submit();                            /* safe fallback: normal page load */
      })
      .then(function () {
        if (mine === seq) box.style.opacity = "";
      });
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    clearTimeout(timer);
    run(readParams());
  });

  form.addEventListener("input", function (e) {
    if (e.target.tagName === "SELECT") return;
    clearTimeout(timer);
    timer = setTimeout(function () { run(readParams()); }, 300);
  });

  form.addEventListener("change", function (e) {
    if (e.target.tagName !== "SELECT") return;
    clearTimeout(timer);
    run(readParams());
  });

  if (clearBtn) {
    clearBtn.addEventListener("click", function (e) {
      e.preventDefault();
      clearTimeout(timer);
      save("");
      Array.prototype.forEach.call(form.elements, function (el) { if (el.name) el.value = ""; });
      run(new URLSearchParams());
    });
  }

  /* On load: remember what is in the URL, or bring back the last filter. */
  var initial = new URLSearchParams(location.search);
  if (initial.toString()) {
    save(initial.toString());
  } else {
    var stored = load();
    if (stored) run(new URLSearchParams(stored), { restoring: true });
  }
})();