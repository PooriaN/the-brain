/* The Brain: small progressive enhancements. Everything works without this file. No network. */
(function () {
  "use strict";
  var root = document.documentElement;

  // Theme toggle (remembers the choice on this device).
  var btn = document.querySelector(".theme");
  function current() {
    var t = root.getAttribute("data-theme");
    if (t) return t;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  function label() {
    if (!btn) return;
    var dark = current() === "dark";
    btn.setAttribute("aria-pressed", dark ? "true" : "false");
    btn.querySelector(".theme-label").textContent = dark ? "Light mode" : "Dark mode";
    btn.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
  }
  if (btn) {
    btn.addEventListener("click", function () {
      var next = current() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("brain-theme", next); } catch (e) {}
      label();
    });
    label();
  }

  // List filters: narrow the cards on a page by typed words.
  var filter = document.querySelector("[data-filter]");
  if (filter) {
    var status = document.querySelector("[data-filter-status]");
    var recs = Array.prototype.slice.call(document.querySelectorAll(".rec"));
    var groups = Array.prototype.slice.call(document.querySelectorAll("[data-group]"));
    var texts = recs.map(function (el) { return el.textContent.toLowerCase(); });
    filter.addEventListener("input", function () {
      var words = filter.value.toLowerCase().split(/\s+/).filter(Boolean);
      var shown = 0;
      recs.forEach(function (el, i) {
        var ok = words.every(function (w) { return texts[i].indexOf(w) !== -1; });
        el.hidden = !ok;
        if (ok) shown++;
      });
      groups.forEach(function (g) {
        var any = g.querySelector(".rec:not([hidden])");
        g.hidden = !any;
        var d = g.querySelector("details");
        if (d && words.length && any) d.open = true;
      });
      status.textContent = words.length ? shown + " of " + recs.length + " shown" : "";
    });
  }

  // Search page.
  var results = document.getElementById("search-results");
  if (results && window.BRAIN_INDEX) {
    var input = document.getElementById("q");
    var info = document.getElementById("search-status");
    var index = window.BRAIN_INDEX.map(function (d) {
      return { d: d, title: d.t.toLowerCase(), all: (d.t + " " + d.x + " " + d.k + " " + d.s + " " + d.id).toLowerCase() };
    });
    var params = new URLSearchParams(window.location.search);
    input.value = params.get("q") || "";
    var head = document.getElementById("site-q");
    if (head) head.value = input.value;

    function highlight(el, text, words) {
      var lower = text.toLowerCase(), pos = 0;
      while (pos < text.length) {
        var best = -1, len = 0;
        words.forEach(function (w) {
          var i = lower.indexOf(w, pos);
          if (i !== -1 && (best === -1 || i < best)) { best = i; len = w.length; }
        });
        if (best === -1) { el.appendChild(document.createTextNode(text.slice(pos))); break; }
        el.appendChild(document.createTextNode(text.slice(pos, best)));
        var m = document.createElement("mark");
        m.textContent = text.slice(best, best + len);
        el.appendChild(m);
        pos = best + len;
      }
    }
    function snippet(text, words) {
      var lower = text.toLowerCase(), at = -1;
      words.forEach(function (w) { var i = lower.indexOf(w); if (i !== -1 && (at === -1 || i < at)) at = i; });
      if (at === -1) return text.slice(0, 200);
      var start = Math.max(0, at - 70);
      return (start ? "…" : "") + text.slice(start, start + 220) + (start + 220 < text.length ? "…" : "");
    }
    function run() {
      var words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
      while (results.firstChild) results.removeChild(results.firstChild);
      if (!words.length) { info.textContent = "Type a word to search every entry, article and source title."; return; }
      var hits = [];
      index.forEach(function (e) {
        if (!words.every(function (w) { return e.all.indexOf(w) !== -1; })) return;
        var score = 0;
        words.forEach(function (w) { if (e.title.indexOf(w) !== -1) score += 3; });
        if (e.d.k === "Decision" || e.d.k === "Question" || e.d.k === "Risk") score += 1;
        hits.push({ e: e, s: score });
      });
      hits.sort(function (a, b) { return b.s - a.s; });
      info.textContent = hits.length ? hits.length + " result" + (hits.length === 1 ? "" : "s") + " for “" + input.value + "”" : "Nothing found for “" + input.value + "”. Try a shorter or different word.";
      hits.slice(0, 200).forEach(function (h) {
        var d = h.e.d, li = document.createElement("li");
        var a = document.createElement("a");
        a.className = "r-title"; a.href = d.u;
        highlight(a, d.t, words);
        var meta = document.createElement("div");
        meta.className = "r-meta";
        meta.textContent = [d.k, d.s, d.c].filter(Boolean).join(" · ");
        li.appendChild(a); li.appendChild(meta);
        if (d.x) {
          var p = document.createElement("p");
          p.className = "r-snip";
          highlight(p, snippet(d.x, words), words);
          li.appendChild(p);
        }
        results.appendChild(li);
      });
    }
    input.addEventListener("input", function () {
      var url = new URL(window.location.href);
      if (input.value) url.searchParams.set("q", input.value); else url.searchParams.delete("q");
      try { history.replaceState(null, "", url.toString()); } catch (e) {}
      run();
    });
    run();
  }
})();
