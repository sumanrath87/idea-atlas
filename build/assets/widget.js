/* IDEA Atlas search box for other websites.
   Use: <div data-idea-atlas></div> <script src="https://atlas.sumanrath.org/assets/widget.js" async></script>
   Options on the div: data-lang="es" (Spanish words and links), data-state="NJ" (one state only).
   No cookies, nothing saved. The list of districts loads only when someone starts typing. */
(function () {
  "use strict";
  var EN = "__ATLAS_EN__", ES = "__ATLAS_ES__";
  var me = document.currentScript;
  var DATA_BASE = (function () {
    try { if (me && me.src) return me.src.replace(/assets\/widget\.js(\?.*)?$/, ""); } catch (e) {}
    return EN;
  })();
  var T = {
    en: {label: "Find your school district", hint: "District name, city, or ZIP code", go: "Search", loading: "Loading the list of districts…",
         none: "No districts found. Try another spelling, a city, or a ZIP code.", one: "1 district found", many: " districts found",
         more: "Showing the first ", fail: "The search could not load. Please try again later.", credit: "Data from IDEA Atlas",
         students: " students", inState: " in "},
    es: {label: "Busque su distrito escolar", hint: "Nombre del distrito, ciudad o código postal", go: "Buscar", loading: "Cargando la lista de distritos…",
         none: "No se encontraron distritos. Pruebe otra forma de escribirlo, una ciudad o un código postal.", one: "Se encontró 1 distrito", many: " distritos encontrados",
         more: "Se muestran los primeros ", fail: "No se pudo cargar la búsqueda. Inténtelo más tarde.", credit: "Datos de IDEA Atlas",
         students: " estudiantes", inState: " en "}
  };
  var CSS = ".ia-w{all:initial;display:block;box-sizing:border-box;max-width:32rem;font:400 16px/1.5 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;" +
    "color:#1b2236;background:#f6efe1;border:1px solid #e7dfcd;border-radius:12px;padding:14px 16px;text-align:left}" +
    ".ia-w *{box-sizing:border-box;font:inherit;color:inherit;letter-spacing:normal;text-transform:none}" +
    ".ia-w .ia-w-form{margin:0;padding:0;border:0}" +
    ".ia-w .ia-w-label{display:block;margin:0 0 6px;font-weight:600;font-family:Georgia,'Times New Roman',serif;font-size:18px}" +
    ".ia-w .ia-w-row{display:flex;flex-wrap:wrap;gap:8px}" +
    ".ia-w .ia-w-input{flex:1 1 12rem;min-width:0;min-height:44px;margin:0;padding:8px 10px;background:#fff;color:#1b2236;border:1px solid #8f8a7e;border-radius:6px;box-shadow:none}" +
    ".ia-w .ia-w-btn{min-height:44px;margin:0;padding:8px 16px;background:#26386b;color:#fff;border:0;border-radius:6px;font-weight:600;cursor:pointer}" +
    ".ia-w .ia-w-btn:hover{background:#1e2a4a}" +
    ".ia-w .ia-w-hint{display:block;margin:6px 0 0;font-size:14px;color:#565c6b}" +
    ".ia-w .ia-w-status{margin:8px 0 0;font-size:14px;color:#565c6b;min-height:1.5em}" +
    ".ia-w .ia-w-list{list-style:none;margin:4px 0 0;padding:0;max-height:20rem;overflow-y:auto}" +
    ".ia-w .ia-w-list li{margin:0;padding:6px 0;border-bottom:1px solid #e7dfcd;list-style:none}" +
    ".ia-w .ia-w-list a{color:#26386b;font-weight:600;text-decoration:underline;text-underline-offset:.15em}" +
    ".ia-w .ia-w-sub{display:block;font-size:14px;color:#565c6b}" +
    ".ia-w .ia-w-credit{margin:10px 0 0;font-size:13px;color:#565c6b}" +
    ".ia-w .ia-w-credit a{color:#26386b;text-decoration:underline}" +
    ".ia-w :focus-visible{outline:3px solid #1c5cab;outline-offset:2px}" +
    ".ia-w .ia-w-vh{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}" +
    "@media (prefers-color-scheme:dark){.ia-w{color:#ece6d8;background:#1f2430;border-color:#343a48}" +
    ".ia-w .ia-w-input{background:#1a1e28;color:#ece6d8;border-color:#6b7180}.ia-w .ia-w-btn{background:#b7c5f2;color:#12151c}" +
    ".ia-w .ia-w-btn:hover{background:#d2dcfa}.ia-w .ia-w-hint,.ia-w .ia-w-status,.ia-w .ia-w-sub,.ia-w .ia-w-credit{color:#b4aea2}" +
    ".ia-w .ia-w-list li{border-color:#343a48}.ia-w .ia-w-list a,.ia-w .ia-w-credit a{color:#b7c5f2}.ia-w :focus-visible{outline-color:#8ab8ff}}";

  var DATA = null, LOADING = null, ZIPS = {}, n = 0;
  function load() {
    if (DATA) return Promise.resolve(DATA);
    if (!LOADING) LOADING = fetch(DATA_BASE + "data/values.json", {credentials: "omit"}).then(function (r) {
      if (!r.ok) throw new Error("load"); return r.json();
    }).then(function (d) {
      var idx = {}, keys = [];
      d.ids.forEach(function (id, i) { idx[id] = i; keys.push(norm(d.names[i][0] + " " + (d.names[i][2] || "") + " " + d.names[i][1]).split(" ")); });
      DATA = {ids: d.ids, names: d.names, enr: d.enrollment, idx: idx, keys: keys};
      return DATA;
    }).catch(function (e) { LOADING = null; throw e; });
    return LOADING;
  }
  function zipShard(z) {
    var k = z.slice(0, 2);
    if (!ZIPS[k]) ZIPS[k] = fetch(DATA_BASE + "data/zip/" + k + ".json", {credentials: "omit"}).then(function (r) { return r.ok ? r.json() : {}; })
      .catch(function () { delete ZIPS[k]; return {}; });
    return ZIPS[k];
  }
  function norm(s) {
    s = String(s || "").toLowerCase();
    if (s.normalize) s = s.normalize("NFD").replace(/[̀-ͯ]/g, "");
    return s.replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();
  }
  function search(q, st) {
    var words = norm(q).split(" ").filter(Boolean), hits = [];
    if (!words.length) return hits;
    var full = norm(q);
    for (var i = 0; i < DATA.ids.length; i++) {
      if (st && DATA.names[i][1] !== st) continue;
      var toks = DATA.keys[i];
      var ok = words.every(function (w) { for (var j = 0; j < toks.length; j++) if (toks[j].indexOf(w) === 0) return true; return false; });
      if (!ok) continue;
      var name = norm(DATA.names[i][0]);
      hits.push({i: i, s: name.indexOf(full) === 0 ? 0 : (norm(DATA.names[i][2]) === full ? 1 : 2), e: -(DATA.enr[i] || 0)});
    }
    hits.sort(function (a, b) { return a.s - b.s || a.e - b.e; });
    return hits;
  }

  function el(tag, cls, text) { var x = document.createElement(tag); if (cls) x.className = cls; if (text != null) x.textContent = text; return x; }

  function render(box) {
    if (box.getAttribute("data-idea-atlas-ready")) return;
    box.setAttribute("data-idea-atlas-ready", "1");
    var lang = (box.getAttribute("data-lang") || "").toLowerCase() === "es" ? "es" : "en", t = T[lang];
    var st = (box.getAttribute("data-state") || "").toUpperCase().replace(/[^A-Z]/g, "").slice(0, 2);
    var link = lang === "es" ? ES + "es/distrito/" : EN + "district/", home = lang === "es" ? ES + "es/" : EN;
    var id = "ia-w-" + (++n);
    var root = el("div", "ia-w"); root.setAttribute("lang", lang);
    var form = el("form", "ia-w-form"); form.setAttribute("role", "search"); form.setAttribute("novalidate", "");
    form.setAttribute("aria-label", t.label);
    var label = el("label", "ia-w-label", t.label); label.htmlFor = id + "-q";
    var row = el("div", "ia-w-row");
    var input = el("input", "ia-w-input"); input.type = "search"; input.id = id + "-q"; input.autocomplete = "off"; input.spellcheck = false;
    input.setAttribute("aria-describedby", id + "-hint " + id + "-status"); input.setAttribute("aria-controls", id + "-list");
    var btn = el("button", "ia-w-btn", t.go); btn.type = "submit";
    var hint = el("span", "ia-w-hint", t.hint); hint.id = id + "-hint";
    var status = el("p", "ia-w-status"); status.id = id + "-status"; status.setAttribute("aria-live", "polite");
    var list = el("ul", "ia-w-list"); list.id = id + "-list"; list.setAttribute("aria-label", t.label); list.hidden = true;
    var credit = el("p", "ia-w-credit"), ca = el("a", "", t.credit); ca.href = home; credit.appendChild(ca);
    row.appendChild(input); row.appendChild(btn);
    form.appendChild(label); form.appendChild(row); form.appendChild(hint);
    root.appendChild(form); root.appendChild(status); root.appendChild(list); root.appendChild(credit);
    box.innerHTML = ""; box.appendChild(root);

    var timer = null, seq = 0;
    function show(rows, q) {
      list.innerHTML = "";
      var max = 10;
      rows.slice(0, max).forEach(function (h) {
        var i = h.i, nm = DATA.names[i], li = el("li"), a = el("a", "", nm[0]);
        a.href = link + DATA.ids[i] + "/";
        var sub = el("span", "ia-w-sub", (nm[2] ? nm[2] + ", " : "") + nm[1] + (DATA.enr[i] != null ? " · " + DATA.enr[i].toLocaleString("en-US") + t.students : ""));
        li.appendChild(a); li.appendChild(sub); list.appendChild(li);
      });
      list.hidden = !rows.length;
      var msg = !rows.length ? t.none : (rows.length === 1 ? t.one : rows.length.toLocaleString("en-US") + t.many);
      if (rows.length > max) msg += ". " + t.more + max + ".";
      status.textContent = q ? msg : "";
    }
    function run() {
      var q = input.value.trim(), my = ++seq;
      if (q.length < 2) { list.innerHTML = ""; list.hidden = true; status.textContent = ""; return; }
      if (!DATA) status.textContent = t.loading;
      load().then(function () {
        if (my !== seq) return;
        var z = q.replace(/\s/g, "");
        if (/^\d{5}$/.test(z)) {
          return zipShard(z).then(function (m) {
            if (my !== seq) return;
            var rows = (m[z] || []).filter(function (x) { return x[0] in DATA.idx && (!st || DATA.names[DATA.idx[x[0]]][1] === st); })
              .map(function (x) { return {i: DATA.idx[x[0]]}; });
            show(rows, q);
          });
        }
        if (/^\d+$/.test(z)) { list.innerHTML = ""; list.hidden = true; status.textContent = ""; return; }
        show(search(q, st), q);
      }).catch(function () { if (my === seq) { status.textContent = t.fail; list.hidden = true; } });
    }
    input.addEventListener("focus", function () { load().catch(function () {}); }, {once: true});
    input.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(run, 250); });
    form.addEventListener("submit", function (e) {
      e.preventDefault(); clearTimeout(timer); run();
    });
    function links() { return Array.prototype.slice.call(list.querySelectorAll("a")); }
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown" && !list.hidden) { var a = links()[0]; if (a) { e.preventDefault(); a.focus(); } }
      else if (e.key === "Escape" && input.value) { e.preventDefault(); input.value = ""; run(); }
    });
    list.addEventListener("keydown", function (e) {
      var all = links(), k = all.indexOf(document.activeElement);
      if (k < 0) return;
      if (e.key === "ArrowDown") { e.preventDefault(); (all[k + 1] || all[k]).focus(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); if (k === 0) input.focus(); else all[k - 1].focus(); }
      else if (e.key === "Escape") { e.preventDefault(); input.focus(); }
      else if (e.key === "Home") { e.preventDefault(); all[0].focus(); }
      else if (e.key === "End") { e.preventDefault(); all[all.length - 1].focus(); }
    });
  }

  function init() {
    try {
      if (!document.getElementById("ia-w-style")) {
        var s = document.createElement("style"); s.id = "ia-w-style"; s.textContent = CSS;
        (document.head || document.documentElement).appendChild(s);
      }
      Array.prototype.forEach.call(document.querySelectorAll("[data-idea-atlas]"), function (b) {
        try { render(b); } catch (e) {}
      });
    } catch (e) {}
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
