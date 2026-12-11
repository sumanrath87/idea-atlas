/* IDEA Atlas: search, map, and table. Plain JavaScript, no outside requests. */
(function () {
  "use strict";
  var BASE = "/tools/idea-atlas/";
  // Spanish pages (lang="es") use the same scripts with Spanish words.
  var ES = (document.documentElement.lang || "en") === "es";
  function tr(en, es) { return ES ? es : en; }
  var STATUS_ES = {"at least": "al menos", "Withheld for privacy": "Retenido por privacidad", "Fewer than 10 students": "Menos de 10 estudiantes",
    "Flagged for data quality": "Marcado por calidad de datos", "Not reported": "No se informó", "No students in this group": "No hay estudiantes en este grupo"};
  var COLORS = ["#86b6ef", "#3987e5", "#256abf", "#184f95", "#0d366b"]; // one hue, light to dark
  function MAPDARK() { var c = document.documentElement.classList; return c.contains("dk") || (!c.contains("lt") && !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches)); }
  function MAPLINE() { return MAPDARK() ? "#16181b" : "#ffffff"; }
  function NODATA_C() { return MAPDARK() ? "#3b3e43" : "#dcd9d0"; }
  var NODATA = NODATA_C();
  var STATES = {"01":["AL","Alabama"],"02":["AK","Alaska"],"04":["AZ","Arizona"],"05":["AR","Arkansas"],"06":["CA","California"],"08":["CO","Colorado"],"09":["CT","Connecticut"],"10":["DE","Delaware"],"11":["DC","District of Columbia"],"12":["FL","Florida"],"13":["GA","Georgia"],"15":["HI","Hawaii"],"16":["ID","Idaho"],"17":["IL","Illinois"],"18":["IN","Indiana"],"19":["IA","Iowa"],"20":["KS","Kansas"],"21":["KY","Kentucky"],"22":["LA","Louisiana"],"23":["ME","Maine"],"24":["MD","Maryland"],"25":["MA","Massachusetts"],"26":["MI","Michigan"],"27":["MN","Minnesota"],"28":["MS","Mississippi"],"29":["MO","Missouri"],"30":["MT","Montana"],"31":["NE","Nebraska"],"32":["NV","Nevada"],"33":["NH","New Hampshire"],"34":["NJ","New Jersey"],"35":["NM","New Mexico"],"36":["NY","New York"],"37":["NC","North Carolina"],"38":["ND","North Dakota"],"39":["OH","Ohio"],"40":["OK","Oklahoma"],"41":["OR","Oregon"],"42":["PA","Pennsylvania"],"44":["RI","Rhode Island"],"45":["SC","South Carolina"],"46":["SD","South Dakota"],"47":["TN","Tennessee"],"48":["TX","Texas"],"49":["UT","Utah"],"50":["VT","Vermont"],"51":["VA","Virginia"],"53":["WA","Washington"],"54":["WV","West Virginia"],"55":["WI","Wisconsin"],"56":["WY","Wyoming"],"60":["AS","American Samoa"],"66":["GU","Guam"],"69":["MP","Northern Mariana Islands"],"72":["PR","Puerto Rico"],"78":["VI","U.S. Virgin Islands"]};
  var ABBR = {}; Object.keys(STATES).forEach(function (f) { ABBR[STATES[f][0]] = STATES[f][1]; });

  var DATA = null, INDEX = {};
  function load() {
    if (DATA) return Promise.resolve(DATA);
    return fetch(BASE + "data/values.json").then(function (r) { return r.json(); }).then(function (d) {
      DATA = d; d.ids.forEach(function (id, i) { INDEX[id] = i; });
      d.checkSet = {}; d.check.forEach(function (i) { d.checkSet[i] = true; });
      return d;
    });
  }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]; }); }
  function fmt(v, unit) {
    if (v == null) return "";
    return unit === "usd" ? "$" + Math.round(v).toLocaleString("en-US") : Number(v).toLocaleString("en-US", {minimumFractionDigits: 1, maximumFractionDigits: 1});
  }
  function cellText(i, m) {
    var mi = DATA.measures.indexOf(m), code = DATA.codes[i].charAt(mi), v = DATA.values[i][mi];
    if (code === "0") return fmt(v, m.unit);
    if (code === "1") return tr("at least ", "al menos ") + fmt(v, m.unit);
    var s_ = DATA.status[code] || "Not reported";
    return ES ? (STATUS_ES[s_] || s_) : s_;
  }
  // Two-letter state codes in words, in the page's language.
  var ST_NAME = {}; Object.keys(STATES).forEach(function (f) { ST_NAME[STATES[f][0]] = STATES[f][1]; });
  ST_NAME.BI = "Bureau of Indian Education";
  var ST_ES = {"New Jersey": "Nueva Jersey", "New York": "Nueva York", "New Mexico": "Nuevo México", "New Hampshire": "Nuevo Hampshire",
    "North Carolina": "Carolina del Norte", "South Carolina": "Carolina del Sur", "North Dakota": "Dakota del Norte", "South Dakota": "Dakota del Sur",
    "Pennsylvania": "Pensilvania", "Louisiana": "Luisiana", "Missouri": "Misuri", "Mississippi": "Misisipi", "West Virginia": "Virginia Occidental",
    "Hawaii": "Hawái", "District of Columbia": "Distrito de Columbia", "Michigan": "Míchigan", "Oregon": "Oregón",
    "Bureau of Indian Education": "Oficina de Educación Indígena", "U.S. Virgin Islands": "Islas Vírgenes de EE. UU.",
    "Northern Mariana Islands": "Islas Marianas del Norte", "American Samoa": "Samoa Estadounidense"};
  function stName(code) { var n = ST_NAME[code] || code; return ES ? (ST_ES[n] || n) : n; }
  function place(i) { var n = DATA.names[i]; return (n[2] ? n[2] + ", " : "") + stName(n[1]); }

  /* ------------------------------------------------------------ share */
  // One share control: the phone's own share sheet where there is one, otherwise a small menu.
  function shareButton(getUrl, getTitle, label, getText) {
    var wrap = document.createElement("span"); wrap.className = "share";
    var b = document.createElement("button"); b.type = "button"; b.className = "share-btn";
    b.setAttribute("aria-haspopup", "true"); b.setAttribute("aria-expanded", "false");
    b.innerHTML = '<svg aria-hidden="true" viewBox="0 0 20 20" width="16" height="16"><circle cx="15" cy="4.5" r="2.5"/><circle cx="5" cy="10" r="2.5"/><circle cx="15" cy="15.5" r="2.5"/><path d="M7.2 8.9l5.6-3.2M7.2 11.1l5.6 3.2"/></svg><span>' + esc(label) + "</span>";
    var menu = document.createElement("div"); menu.className = "share-menu"; menu.hidden = true;
    var st = document.createElement("p"); st.className = "share-status"; st.setAttribute("aria-live", "polite");
    wrap.appendChild(b); wrap.appendChild(menu); wrap.appendChild(st);
    function close(focus) { if (menu.hidden) return; menu.hidden = true; b.setAttribute("aria-expanded", "false"); if (focus) b.focus(); }
    function copy(val) {
      var done = function () { st.textContent = tr("Copied. Paste it anywhere to share.", "Copiado. Péguelo donde quiera compartirlo."); setTimeout(function () { st.textContent = ""; }, 4000); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(val).then(done, function () { window.prompt(tr("Copy this:", "Copie esto:"), val); });
      else window.prompt(tr("Copy this:", "Copie esto:"), val);
    }
    function clip(s, n) { return s.length > n ? s.slice(0, n - 1).replace(/\s+\S*$/, "") + "…" : s; }
    b.addEventListener("click", function () {
      var url = getUrl(), title = getTitle(), text = (getText && getText()) || title;
      if (navigator.share && window.matchMedia && window.matchMedia("(pointer: coarse)").matches) {
        navigator.share({ title: title, text: clip(text, 240), url: url }).catch(function () {});
        return;
      }
      if (!menu.hidden) { close(); return; }
      var u = encodeURIComponent(url), t = encodeURIComponent(title);
      var links = [
        [tr("Email", "Correo electrónico"), "mailto:?subject=" + t + "&body=" + encodeURIComponent(text + "\n\n" + url)],
        ["WhatsApp", "https://wa.me/?text=" + encodeURIComponent(clip(text, 400) + " " + url)],
        ["LinkedIn", "https://www.linkedin.com/sharing/share-offsite/?url=" + u],
        ["Facebook", "https://www.facebook.com/sharer/sharer.php?u=" + u],
        ["Bluesky", "https://bsky.app/intent/compose?text=" + encodeURIComponent(clip(text, 270) + " " + url)],
        ["X", "https://x.com/intent/post?text=" + encodeURIComponent(clip(text, 250)) + "&url=" + u]
      ];
      menu.innerHTML = '<button type="button" data-copy>' + tr("Copy with link", "Copiar con enlace") + "</button>" +
        links.map(function (l) { return '<a href="' + esc(l[1]) + '"' + (l[1].indexOf("mailto:") === 0 ? "" : ' target="_blank" rel="noopener"') + ">" + esc(l[0]) + "</a>"; }).join("");
      menu.querySelector("[data-copy]").addEventListener("click", function () { copy(text === title ? url : text + "\n" + url); close(true); });
      Array.prototype.forEach.call(menu.querySelectorAll("a"), function (a) { a.addEventListener("click", function () { close(); }); });
      menu.hidden = false; b.setAttribute("aria-expanded", "true");
      menu.querySelector("[data-copy]").focus();
    });
    wrap.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { close(true); return; }
      if (menu.hidden || (e.key !== "ArrowDown" && e.key !== "ArrowUp")) return;
      var items = Array.prototype.slice.call(menu.querySelectorAll("button, a")), i = items.indexOf(document.activeElement);
      e.preventDefault(); items[(i + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length].focus();
    });
    document.addEventListener("click", function (e) { if (!wrap.contains(e.target)) close(); });
    wrap.addEventListener("focusout", function (e) { if (e.relatedTarget && !wrap.contains(e.relatedTarget)) close(); });
    return wrap;
  }
  // District, state, and comparison pages: a share button beside Print.
  function initShare() {
    var bar = document.querySelector("main .page-tools") || document.querySelector(".page-tools"); if (!bar || bar.querySelector(".share")) return;
    var h1 = document.querySelector("h1");
    bar.appendChild(shareButton(function () { return location.href.split("#")[0]; }, function () {
      var n = h1 ? (h1.getAttribute("data-name") || h1.textContent).trim() : document.title;
      return tr("Special education data for " + n + " (IDEA Atlas)", "Datos de educación especial de " + n + " (IDEA Atlas)");
    }, tr("Share this page", "Compartir esta página"), function () {
      var d = document.querySelector('meta[name="description"]');
      return d && d.content ? d.content + tr(" (IDEA Atlas)", " (IDEA Atlas)") : "";
    }));
  }

  /* ------------------------------------------------------------ search */
  function initSearch() {
    var form = document.getElementById("search-form"); if (!form) return;
    var out = document.getElementById("results"), q = document.getElementById("q");
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var text = q.value.trim();
      if (text && window.history && history.replaceState) {
        var sp = new URLSearchParams(location.search); sp.delete("zip"); sp.delete("q");
        sp.set(/^\d{5}$/.test(text) ? "zip" : "q", text);
        history.replaceState(null, "", location.pathname + "?" + sp.toString() + "#find-h");
      }
      if (!text) { out.innerHTML = tr("<p>Please type a ZIP code or a district name.</p>", "<p>Escriba un código postal o el nombre de un distrito.</p>"); return; }
      out.innerHTML = tr("<p>Searching…</p>", "<p>Buscando…</p>");
      load().then(function () {
        if (/^\d{5}$/.test(text)) return zipSearch(text, out);
        nameSearch(text, out);
      }).catch(function () { out.innerHTML = tr("<p>Sorry, the data could not be loaded. Please try again.</p>", "<p>No se pudieron cargar los datos. Inténtelo de nuevo.</p>"); });
    });
    // A shared link such as ?zip=07042 opens with that search already done.
    var p0 = new URLSearchParams(location.search), start = (p0.get("zip") || p0.get("q") || "").trim().slice(0, 80);
    if (start) {
      q.value = start;
      if (form.requestSubmit) form.requestSubmit(); else form.dispatchEvent(new Event("submit", { cancelable: true }));
      var sec = document.getElementById("find-h"); if (sec) sec.scrollIntoView();
    }
  }
  // Under a list of results: share a link that opens this same search.
  function addResultsShare(out, title) {
    out.appendChild(shareButton(function () { return location.href.split("#")[0]; }, function () { return title + " (IDEA Atlas)"; },
      tr("Share these results", "Compartir estos resultados"), function () {
        var seen = {}, names = [];
        Array.prototype.forEach.call(out.querySelectorAll('a[href*="/district/"], a[href*="/distrito/"]'), function (a) {
          var n = a.textContent.trim(); if (n && !seen[n] && names.length < 5) { seen[n] = 1; names.push(n); }
        });
        return names.length ? title + ": " + names.join("; ") + (names.length === 5 ? tr(", and more", ", y más") : "") + ". (IDEA Atlas)" : "";
      }));
  }
  function listHTML(items, intro) {
    return "<h3>" + esc(intro) + "</h3><ul>" + items.map(function (it) {
      var i = it.i;
      return "<li><a href=\"" + BASE + (ES ? "es/distrito/" : "district/") + DATA.ids[i] + "/\">" + esc(DATA.names[i][0]) + "</a><div class=\"sub\">" +
        esc(place(i)) + (DATA.enrollment[i] != null ? " · " + DATA.enrollment[i].toLocaleString("en-US") + tr(" students", " estudiantes") : "") +
        (it.note ? " · " + esc(it.note) : "") + "</div></li>";
    }).join("") + "</ul>";
  }
  function zipSearch(zip, out) {
    return fetch(BASE + "data/zip/" + zip.slice(0, 2) + ".json").then(function (r) { return r.ok ? r.json() : {}; }).then(function (z) {
      var rows = (z[zip] || []).filter(function (x) { return x[0] in INDEX; });
      if (!rows.length) { out.innerHTML = tr("<p>No school district was found for ZIP code " + esc(zip) + ". Try the district name instead.</p>",
        "<p>No se encontró ningún distrito escolar para el código postal " + esc(zip) + ". Pruebe con el nombre del distrito.</p>"); return; }
      var items = rows.map(function (x, k) {
        var note = rows.length > 1 && x[1] != null ? (k === 0 ? tr("covers the most of this ZIP code", "cubre la mayor parte de este código postal") : tr("covers part of this ZIP code", "cubre parte de este código postal")) : "";
        return {i: INDEX[x[0]], note: note};
      });
      out.innerHTML = listHTML(items, items.length === 1 ? tr("1 district serves ZIP code " + zip, "1 distrito atiende el código postal " + zip) :
        tr(items.length + " districts serve parts of ZIP code " + zip, items.length + " distritos atienden partes del código postal " + zip));
      addResultsShare(out, tr("Special education data for the school districts serving ZIP code " + zip, "Datos de educación especial de los distritos escolares del código postal " + zip));
    });
  }
  function norm(s) { return s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim(); }
  // Close spellings: each typed word may be off by one letter (two for long words), as in "Newrak" for "Newark".
  function editsWithin(a, b, max) {
    if (Math.abs(a.length - b.length) > max) return false;
    var prev = [], prev2 = [], cur, i, j;
    for (j = 0; j <= b.length; j++) prev[j] = j;
    for (i = 1; i <= a.length; i++) {
      cur = [i]; var low = i;
      for (j = 1; j <= b.length; j++) {
        var c = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) c = Math.min(c, prev2[j - 2] + 1);
        cur[j] = c; if (c < low) low = c;
      }
      if (low > max) return false;
      prev2 = prev; prev = cur;
    }
    return prev[b.length] <= max;
  }
  function fuzzyHits(words) {
    var hits = [];
    for (var i = 0; i < DATA.ids.length; i++) {
      var toks = norm(DATA.names[i][0] + " " + DATA.names[i][2] + " " + DATA.names[i][1]).split(" "), miss = 0;
      var ok = words.every(function (w) {
        var max = w.length >= 8 ? 2 : (w.length >= 4 ? 1 : 0);
        return toks.some(function (t) { return t.indexOf(w) === 0 || (max && (editsWithin(w, t, max) || (t.length > w.length && editsWithin(w, t.slice(0, w.length), max)))); });
      });
      if (ok) hits.push({i: i, s: 0, e: -(DATA.enrollment[i] || 0)});
    }
    return hits;
  }
  function nameSearch(text, out) {
    var words = norm(text).split(" "), hits = [];
    for (var i = 0; i < DATA.ids.length; i++) {
      var hay = norm(DATA.names[i][0] + " " + DATA.names[i][2] + " " + DATA.names[i][1]);
      if (words.every(function (w) { return hay.indexOf(w) >= 0; })) {
        var score = (norm(DATA.names[i][0]).indexOf(words[0]) === 0 ? 0 : 1);
        hits.push({i: i, s: score, e: -(DATA.enrollment[i] || 0)});
      }
    }
    var close = false;
    if (!hits.length) { hits = fuzzyHits(words); close = hits.length > 0; }
    hits.sort(function (a, b) { return a.s - b.s || a.e - b.e; });
    if (close) {
      var shownC = hits.slice(0, 10);
      out.innerHTML = listHTML(shownC, tr("No exact match for “" + text + "”. Districts with a similar spelling:", "Ninguna coincidencia exacta con «" + text + "». Distritos con un nombre parecido:"));
      return;
    }
    if (!hits.length) { out.innerHTML = tr("<p>No district matched “" + esc(text) + "”. Check the spelling, or try a ZIP code.</p>",
      "<p>Ningún distrito coincide con «" + esc(text) + "». Revise la ortografía o pruebe con un código postal.</p>"); return; }
    var shown = hits.slice(0, 25);
    out.innerHTML = listHTML(shown, hits.length > 25 ? tr(hits.length + " districts matched; showing the 25 largest", hits.length + " distritos coinciden; se muestran los 25 más grandes") :
      (hits.length === 1 ? tr("1 district matched", "1 distrito coincide") : tr(hits.length + " districts matched", hits.length + " distritos coinciden")));
    addResultsShare(out, tr("Special education data for school districts matching “" + text + "”", "Datos de educación especial de los distritos que coinciden con «" + text + "»"));
  }

  /* ------------------------------------------------------------ map */
  function initMap() {
    var el = document.getElementById("map"); if (!el || !window.maplibregl) return;
    var sel = document.getElementById("measure"), stSel = document.getElementById("zoom-state"), hs = document.getElementById("hs-layer");
    var legend = document.getElementById("legend-list"), note = document.getElementById("measure-note"), live = document.getElementById("map-status");
    Object.keys(STATES).sort(function (a, b) { return STATES[a][1].localeCompare(STATES[b][1]); }).forEach(function (f) {
      var o = document.createElement("option"); o.value = f; o.textContent = STATES[f][1]; stSel.appendChild(o);
    });
    el.removeAttribute("tabindex");
    var map = new maplibregl.Map({
      container: el, center: [-96, 38.5], zoom: 3.3, minZoom: 2, maxZoom: 11, attributionControl: false,
      style: {version: 8, sources: {}, layers: [{id: "bg", type: "background", paint: {"background-color": MAPDARK() ? "#1d2024" : "#f3f1ea"}}]}
    });
    map.addControl(new maplibregl.NavigationControl({showCompass: false}), "top-right");
    map.getCanvas().setAttribute("aria-label", "Map of school districts. Use arrow keys to move and plus or minus to zoom. The table page lists the same figures.");
    var fill = ["match", ["coalesce", ["feature-state", "c"], -1], 0, COLORS[0], 1, COLORS[1], 2, COLORS[2], 3, COLORS[3], 4, COLORS[4], NODATA];

    // Speed: the light national shapes (base_lo.json) start loading as soon as the map is ready, without waiting
    // for the figures. Detailed shapes load only when someone zooms in, and high school districts only when shown.
    var SPLIT = 6, states = null, applied = {};
    function addLayers(src, suffix, minz, maxz, vis) {
      var lay = {}; if (minz) lay.minzoom = minz; if (maxz) lay.maxzoom = maxz;
      var before = suffix !== "hs" && map.getLayer("hs-fill") ? "hs-fill" : "state-line";   // high school districts stay on top
      map.addLayer(Object.assign({id: suffix + "-fill", type: "fill", source: src, layout: {visibility: vis || "visible"}, paint: {"fill-color": fill, "fill-opacity": 0.92}}, lay), before);
      map.addLayer(Object.assign({id: suffix + "-line", type: "line", source: src, layout: {visibility: vis || "visible"}, paint: {"line-color": MAPLINE(), "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.15, 8, 1]}}, lay), before);
      hoverOn(suffix + "-fill");
    }
    function applyStates(src) {
      if (!states || !map.getSource(src) || !map.isSourceLoaded(src) || applied[src] === states) return;
      DATA.ids.forEach(function (id, i) { try { map.setFeatureState({source: src, id: id}, {c: states[i]}); } catch (e) { /* no shape */ } });
      applied[src] = states;
    }
    map.on("sourcedata", function (e) { if (e.sourceId && e.sourceId !== "states" && e.isSourceLoaded) applyStates(e.sourceId); });
    function addDetail() {
      if (map.getSource("base")) return;
      map.addSource("base", {type: "geojson", data: BASE + "data/base.json", promoteId: "id", maxzoom: 12});
      addLayers("base", "base", SPLIT);
      map.addLayer({id: "hover", type: "line", source: "base", minzoom: SPLIT, paint: {"line-color": MAPDARK() ? "#ffffff" : "#1d2126", "line-width": 2}, filter: ["==", ["get", "id"], ""]});
    }
    function addHS() {
      if (map.getSource("hs")) return;
      map.addSource("hs", {type: "geojson", data: BASE + "data/s.json", promoteId: "id", maxzoom: 12});
      addLayers("hs", "hs", 0, 0, "none");
    }
    var mapReady = new Promise(function (res) { map.on("load", res); }).then(function () {
      map.addSource("lo", {type: "geojson", data: BASE + "data/base_lo.json", promoteId: "id", maxzoom: SPLIT + 1, tolerance: 0.6});
      map.addSource("states", {type: "geojson", data: BASE + "data/states.json"});
      map.addLayer({id: "state-line", type: "line", source: "states", paint: {"line-color": MAPDARK() ? "#cdc8be" : "#474d55", "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.6, 8, 1.6]}});
      addLayers("lo", "lo", 0, SPLIT);
      map.addLayer({id: "hover-lo", type: "line", source: "lo", maxzoom: SPLIT, paint: {"line-color": MAPDARK() ? "#ffffff" : "#1d2126", "line-width": 2}, filter: ["==", ["get", "id"], ""]});
      map.on("zoom", function () { if (map.getZoom() >= SPLIT - 0.5) addDetail(); });
      if (map.getZoom() >= SPLIT - 0.5) addDetail();
    });
    Promise.all([load(), mapReady]).then(function () {
      DATA.measures.filter(function (m) { return m.map; }).reduce(function (groups, m) {
        var g = groups[m.group] || (groups[m.group] = document.createElement("optgroup"));
        g.label = m.group; var o = document.createElement("option"); o.value = m.key; o.textContent = m.short; g.appendChild(o);
        if (!g.parentNode) sel.appendChild(g); return groups;
      }, {});
      // Colours follow Display settings when the visitor changes them.
      window.addEventListener("atlas:display", function () {
        map.setPaintProperty("bg", "background-color", MAPDARK() ? "#1d2024" : "#f3f1ea");
        ["lo", "base", "hs"].forEach(function (s) {
          if (!map.getLayer(s + "-fill")) return;
          map.setPaintProperty(s + "-fill", "fill-color", fill.slice(0, -1).concat([NODATA_C()]));
          map.setPaintProperty(s + "-line", "line-color", MAPLINE());
        });
        map.setPaintProperty("state-line", "line-color", MAPDARK() ? "#cdc8be" : "#474d55");
        ["hover", "hover-lo"].forEach(function (h) { if (map.getLayer(h)) map.setPaintProperty(h, "line-color", MAPDARK() ? "#ffffff" : "#1d2126"); });
      });
      paint();
      sel.addEventListener("change", paint);
      hs.addEventListener("change", function () {
        var on = hs.checked;
        if (on) addHS();
        map.setLayoutProperty("hs-fill", "visibility", on ? "visible" : "none");
        map.setLayoutProperty("hs-line", "visibility", on ? "visible" : "none");
        live.textContent = on ? "High school districts are shown on top." : "High school districts are hidden.";
      });
      stSel.addEventListener("change", function () { zoomState(map, stSel.value); });
    });

    function measure() { return DATA.measures.filter(function (m) { return m.key === sel.value; })[0]; }
    function classOf(v, br) { if (v == null) return -1; var c = 0; for (var k = 0; k < br.length; k++) if (v > br[k]) c++; return Math.min(c, 4); }
    function paint() {
      if (!DATA || !map.getSource("lo")) return;
      var m = measure(), mi = DATA.measures.indexOf(m), br = m.breaks;
      states = DATA.ids.map(function (id, i) {
        var code = DATA.codes[i].charAt(mi), v = code === "0" || code === "1" ? DATA.values[i][mi] : null;
        return classOf(v, br);
      });
      ["lo", "base", "hs"].forEach(applyStates);
      var labels = [], lo = null;
      if (br[0] === 0) { labels.push("0"); for (var k = 1; k <= br.length; k++) labels.push(k < br.length ? "Above " + (k === 1 ? "0" : fmt(br[k - 1], m.unit)) + " to " + fmt(br[k], m.unit) : "Above " + fmt(br[k - 1], m.unit)); }
      else { for (var j = 0; j <= br.length; j++) labels.push(j === 0 ? fmt(br[0], m.unit) + " or less" : j < br.length ? "Above " + fmt(br[j - 1], m.unit) + " to " + fmt(br[j], m.unit) : "Above " + fmt(br[j - 1], m.unit)); }
      legend.innerHTML = labels.map(function (t, k) { return "<li><span class=\"swatch\" style=\"background:" + COLORS[k] + "\"></span>" + esc(t) + "</li>"; }).join("") +
        "<li><span class=\"swatch nodata\"></span>No figure (withheld, fewer than 10 students, or not reported)</li>";
      note.textContent = m.label + (m.unit === "usd" ? " (dollars). " : ". ") + "Group: " + m.den + " Source: " + m.source + "." +
        (m.national_median != null ? " National median: " + fmt(m.national_median, m.unit) + "." : "");
      live.textContent = "Map now shows " + m.short + ".";
    }
    var popup = new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 8});
    function popupHTML(id, link) {
      var i = INDEX[id]; if (i == null) return null;
      var m = measure();
      return "<strong>" + esc(DATA.names[i][0]) + "</strong>" + esc(m.short) + ": " + esc(cellText(i, m)) +
        (link ? "<br><a href=\"" + BASE + "district/" + id + "/\">Open district profile</a>" : "");
    }
    function hoverOn(layer) {
      map.on("mousemove", layer, function (e) {
        var f = e.features && e.features[0]; if (!f) return;
        map.getCanvas().style.cursor = "pointer";
        var h = popupHTML(f.properties.id, false); if (!h) return;
        popup.setLngLat(e.lngLat).setHTML(h).addTo(map);
        ["hover", "hover-lo"].forEach(function (x) { if (map.getLayer(x)) map.setFilter(x, ["==", ["get", "id"], f.properties.id]); });
      });
      map.on("mouseleave", layer, function () {
        map.getCanvas().style.cursor = ""; popup.remove();
        ["hover", "hover-lo"].forEach(function (x) { if (map.getLayer(x)) map.setFilter(x, ["==", ["get", "id"], ""]); });
      });
      map.on("click", layer, function (e) {
        var f = e.features && e.features[0]; if (!f) return;
        var h = popupHTML(f.properties.id, true); if (!h) return;
        new maplibregl.Popup({offset: 8}).setLngLat(e.lngLat).setHTML(h).addTo(map);
      });
    }
  }
  function zoomState(map, fips) {
    if (!fips) { map.flyTo({center: [-96, 38.5], zoom: 3.3}); return; }
    zoomState.cache = zoomState.cache || fetch(BASE + "data/states.json").then(function (r) { return r.json(); });
    zoomState.cache.then(function (gj) {
      var f = (gj.features || []).filter(function (x) { return x.properties.st === fips; })[0]; if (!f) return;
      var b = [180, 90, -180, -90];
      (function walk(c) { if (typeof c[0] === "number") { if (fips === "02" && c[0] > 0) c = [c[0] - 360, c[1]]; b[0] = Math.min(b[0], c[0]); b[1] = Math.min(b[1], c[1]); b[2] = Math.max(b[2], c[0]); b[3] = Math.max(b[3], c[1]); } else c.forEach(walk); })(f.geometry.coordinates);
      map.fitBounds([[b[0], b[1]], [b[2], b[3]]], {padding: 24, duration: 600});
    });
  }

  /* ------------------------------------------------------------ table */
  function initTable() {
    var stSel = document.getElementById("t-state"); if (!stSel) return;
    var gSel = document.getElementById("t-group"), filt = document.getElementById("t-filter"), dl = document.getElementById("t-download");
    var wrap = document.getElementById("t-wrap"), table = document.getElementById("t-table"), status = document.getElementById("t-status"), cap = document.getElementById("t-caption");
    var sortKey = "name", sortDir = 1, rows = [], cols = [];
    Object.keys(STATES).map(function (f) { return STATES[f]; }).sort(function (a, b) { return a[1].localeCompare(b[1]); }).forEach(function (s) {
      var o = document.createElement("option"); o.value = s[0]; o.textContent = s[1]; stSel.appendChild(o);
    });
    load().then(function () {
      var groups = ["Overview"]; DATA.measures.forEach(function (m) { if (groups.indexOf(m.group) < 0) groups.push(m.group); });
      groups.push("All measures", "Choose columns");
      groups.forEach(function (g) { var o = document.createElement("option"); o.value = g; o.textContent = g; gSel.appendChild(o); });
      // column picker: one checkbox per measure, grouped by topic
      var fs = document.getElementById("t-cols");
      var html = "<legend>Choose the columns to show</legend>", grp = "";
      DATA.measures.forEach(function (m) {
        if (m.group !== grp) { if (grp) html += "</div>"; grp = m.group; html += "<div class=\"colgroup\"><p class=\"colgroup-h\">" + esc(grp) + "</p>"; }
        html += "<label><input type=\"checkbox\" value=\"" + m.key + "\"> " + esc(m.short) + "</label>";
      });
      fs.innerHTML = html + "</div><p><button type=\"button\" id=\"t-apply\">Show these columns</button></p>";
      var p = new URLSearchParams(location.search);
      if (p.get("state") && ABBR[p.get("state")]) stSel.value = p.get("state");
      if (p.get("topic")) gSel.value = p.get("topic");
      (p.get("cols") || "").split(",").forEach(function (k) { var c = fs.querySelector("input[value=\"" + k + "\"]"); if (c) c.checked = true; });
      document.getElementById("t-apply").addEventListener("click", function () { sortKey = "name"; sortDir = 1; render(); status.textContent = "Showing " + picked().length + " chosen columns. " + status.textContent; });
      render();
    });
    [stSel, gSel].forEach(function (s) { s.addEventListener("change", function () { sortKey = "name"; sortDir = 1; render(); }); });
    filt.addEventListener("input", function () { draw(); });
    function picked() { return Array.prototype.map.call(document.querySelectorAll("#t-cols input:checked"), function (c) { return c.value; }); }
    function columns() {
      var g = gSel.value || "Overview";
      document.getElementById("t-cols").hidden = g !== "Choose columns";
      var keys = g === "Overview" ? ["id_rate", "pct_504", "env_80plus", "grad_regular", "oos_idea", "spend_per_pupil"] :
        g === "All measures" ? DATA.measures.map(function (m) { return m.key; }) :
        g === "Choose columns" ? (picked().length ? picked() : ["id_rate"]) :
        DATA.measures.filter(function (m) { return m.group === g; }).map(function (m) { return m.key; });
      return keys.map(function (k) { return DATA.measures.filter(function (m) { return m.key === k; })[0]; });
    }
    function render() {
      var st = stSel.value;
      document.getElementById("t-cols").hidden = gSel.value !== "Choose columns";
      history.replaceState(null, "", st ? "?state=" + st + "&topic=" + encodeURIComponent(gSel.value) + (gSel.value === "Choose columns" ? "&cols=" + picked().join(",") : "") : location.pathname);
      if (!st) { wrap.hidden = true; dl.disabled = true; status.textContent = "Choose a state to begin."; return; }
      cols = columns();
      rows = []; DATA.ids.forEach(function (id, i) { if (DATA.names[i][1] === st) rows.push(i); });
      var head = "<tr><th scope=\"col\" data-k=\"name\"><button type=\"button\">District</button></th><th scope=\"col\" data-k=\"enr\"><button type=\"button\">Enrollment</button></th>" +
        cols.map(function (m) { return "<th scope=\"col\" data-k=\"" + m.key + "\"><button type=\"button\">" + esc(m.short) + "</button></th>"; }).join("") + "</tr>";
      table.tHead.innerHTML = head;
      Array.prototype.forEach.call(table.tHead.querySelectorAll("th"), function (th) {
        th.querySelector("button").addEventListener("click", function () {
          var k = th.getAttribute("data-k"); sortDir = sortKey === k ? -sortDir : (k === "name" ? 1 : -1); sortKey = k; draw();
          status.textContent = "Sorted by " + th.textContent + (sortDir > 0 ? ", lowest first." : ", highest first.");
        });
      });
      wrap.hidden = false; dl.disabled = false; draw();
    }
    function val(i, k) {
      if (k === "name") return DATA.names[i][0];
      if (k === "enr") return DATA.enrollment[i];
      var mi = DATA.measures.findIndex(function (m) { return m.key === k; }), c = DATA.codes[i].charAt(mi);
      return c === "0" || c === "1" ? DATA.values[i][mi] : null;
    }
    function visible() {
      var f = norm(filt.value || "");
      var list = rows.filter(function (i) { return !f || norm(DATA.names[i][0] + " " + DATA.names[i][2]).indexOf(f) >= 0; });
      return list.sort(function (a, b) {
        var x = val(a, sortKey), y = val(b, sortKey);
        if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1;
        return (typeof x === "string" ? x.localeCompare(y) : x - y) * sortDir;
      });
    }
    function draw() {
      var list = visible(), st = stSel.value;
      Array.prototype.forEach.call(table.tHead.querySelectorAll("th"), function (th) {
        if (th.getAttribute("data-k") === sortKey) th.setAttribute("aria-sort", sortDir > 0 ? "ascending" : "descending"); else th.removeAttribute("aria-sort");
      });
      var html = list.map(function (i) {
        var flag = DATA.checkSet[i] && cols.some(function (m) { return m.group === "Discipline and safety" || m.key === "oos_idea"; }) ? " (check: civil rights count differs)" : "";
        return "<tr><th scope=\"row\"><a href=\"" + BASE + "district/" + DATA.ids[i] + "/\">" + esc(DATA.names[i][0]) + "</a>" + esc(flag) + "</th><td>" +
          (DATA.enrollment[i] != null ? DATA.enrollment[i].toLocaleString("en-US") : "Not reported") + "</td>" +
          cols.map(function (m) { return "<td>" + esc(cellText(i, m)) + "</td>"; }).join("") + "</tr>";
      }).join("");
      table.tBodies[0].innerHTML = html;
      cap.textContent = ABBR[st] + ": " + (gSel.value || "Overview") + ". " + list.length.toLocaleString("en-US") + " districts. Figures per 100 students in each group unless shown in dollars.";
      if (!filt.value) status.textContent = list.length.toLocaleString("en-US") + " districts in " + ABBR[st] + "." + (DATA.state_notes[st] ? " " + DATA.state_notes[st] : "");
      else status.textContent = list.length + " districts match “" + filt.value + "”.";
    }
    dl.addEventListener("click", function () {
      var list = visible();
      var lines = [["District", "NCES ID", "Enrollment"].concat(cols.map(function (m) { return m.label; }))];
      list.forEach(function (i) { lines.push([DATA.names[i][0], DATA.ids[i], DATA.enrollment[i] == null ? "" : DATA.enrollment[i]].concat(cols.map(function (m) { return cellText(i, m); }))); });
      var csv = lines.map(function (r) { return r.map(function (x) { x = String(x); return /[",\n]/.test(x) ? "\"" + x.replace(/"/g, "\"\"") + "\"" : x; }).join(","); }).join("\r\n");
      var a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob(["﻿" + csv], {type: "text/csv"}));
      a.download = "idea-atlas-" + stSel.value + "-" + (gSel.value || "overview").toLowerCase().replace(/\W+/g, "-") + ".csv";
      document.body.appendChild(a); a.click(); a.remove();
      status.textContent = "Download started: " + list.length + " districts.";
    });
  }

  /* ------------------------------------------------------------ Display settings
     Text size, spacing, colours, underlined links and less motion. The choice is saved in one cookie that
     sumanrath.org reads too, and display.js applies it before the page is drawn. */
  var DISP_KEYS = ["ts", "sp", "ct", "ul", "rm"];
  function dispRead() {
    var d = document.documentElement;
    return {ts: d.getAttribute("data-ts") || "0", sp: d.getAttribute("data-sp") || "0", ct: d.getAttribute("data-ct") || "auto",
            ul: d.getAttribute("data-ul") || "0", rm: d.getAttribute("data-rm") || "0"};
  }
  function dispApply(o) {
    var d = document.documentElement;
    DISP_KEYS.forEach(function (k) {
      var off = o[k] === "0" || (k === "ct" && o[k] === "auto");
      if (off) d.removeAttribute("data-" + k); else d.setAttribute("data-" + k, o[k]);
    });
    if (window.atlasDisplayScheme) window.atlasDisplayScheme();
    var v = DISP_KEYS.filter(function (k) { return !(o[k] === "0" || (k === "ct" && o[k] === "auto")); }).map(function (k) { return k + ":" + o[k]; }).join(",");
    var dom = /(^|\.)sumanrath\.org$/.test(location.hostname) ? "; domain=.sumanrath.org" : "";
    document.cookie = "disp=" + encodeURIComponent(v) + "; path=/; max-age=" + (v ? 31536000 : 0) + "; SameSite=Lax" + dom + (location.protocol === "https:" ? "; Secure" : "");
    try { localStorage.removeItem("disp"); } catch (e) {}
    try { window.dispatchEvent(new CustomEvent("atlas:display")); } catch (e) {}
  }
  function initDisplay() {
    var ul = document.querySelector("header.site nav ul"), main = document.getElementById("main");
    if (!ul || !main || document.querySelector(".disp-btn")) return;
    var li = document.createElement("li"), b = document.createElement("button");
    b.type = "button"; b.className = "disp-btn"; b.setAttribute("aria-expanded", "false"); b.setAttribute("aria-controls", "disp-panel");
    b.textContent = tr("Display settings", "Ajustes de pantalla");
    li.appendChild(b); ul.appendChild(li);
    var panel = null;
    function radios(name, legend, opts) {
      return '<fieldset><legend>' + legend + "</legend>" + opts.map(function (o) {
        return '<label><input type="radio" name="disp-' + name + '" value="' + o[0] + '"> ' + o[1] + "</label>";
      }).join("") + "</fieldset>";
    }
    function build() {
      panel = document.createElement("section");
      panel.id = "disp-panel"; panel.className = "disp-panel"; panel.setAttribute("aria-labelledby", "disp-h"); panel.hidden = true;
      panel.innerHTML = '<h2 id="disp-h" tabindex="-1">' + tr("Display settings", "Ajustes de pantalla") + "</h2>" +
        "<p>" + tr("Changes apply right away and are saved on this device for IDEA Atlas and sumanrath.org. Your browser’s zoom and your device’s settings still work as usual.",
                   "Los cambios se aplican de inmediato y se guardan en este dispositivo para IDEA Atlas y sumanrath.org. El zoom del navegador y los ajustes de su dispositivo siguen funcionando como siempre.") + "</p>" +
        '<div class="disp-grid">' +
        radios("ts", tr("Text size", "Tamaño del texto"), [["0", tr("Standard", "Normal")], ["1", tr("Larger", "Más grande")], ["2", tr("Large", "Grande")], ["3", tr("Largest (double)", "El más grande (el doble)")]]) +
        radios("ct", tr("Colors", "Colores"), [["auto", tr("Same as my device", "Como mi dispositivo")], ["light", tr("Light", "Claro")], ["dark", tr("Dark", "Oscuro")],
                                              ["hcl", tr("High contrast, black on white", "Alto contraste, negro sobre blanco")], ["hcd", tr("High contrast, white on black", "Alto contraste, blanco sobre negro")]]) +
        radios("sp", tr("Spacing", "Espaciado"), [["0", tr("Standard", "Normal")], ["1", tr("More space between lines and letters", "Más espacio entre líneas y letras")]]) +
        '<fieldset><legend>' + tr("Reading aids", "Ayudas de lectura") + "</legend>" +
        '<label><input type="checkbox" name="disp-ul" value="1"> ' + tr("Underline all links", "Subrayar todos los enlaces") + "</label>" +
        '<label><input type="checkbox" name="disp-rm" value="1"> ' + tr("Reduce motion", "Reducir el movimiento") + "</label></fieldset>" +
        "</div>" +
        '<div class="disp-actions"><button type="button" class="secondary" data-disp-reset>' + tr("Reset to standard", "Volver a lo normal") + "</button>" +
        '<button type="button" data-disp-close>' + tr("Close", "Cerrar") + "</button></div>" +
        '<p class="hint" aria-live="polite" data-disp-status></p>';
      main.insertBefore(panel, main.firstChild);
      sync();
      panel.addEventListener("change", function (e) {
        var t = e.target, o = dispRead(), k = t.name && t.name.slice(5);
        if (DISP_KEYS.indexOf(k) < 0) return;
        o[k] = t.type === "checkbox" ? (t.checked ? "1" : "0") : t.value;
        dispApply(o);
        panel.querySelector("[data-disp-status]").textContent = "";
      });
      panel.querySelector("[data-disp-reset]").addEventListener("click", function () {
        dispApply({ts: "0", sp: "0", ct: "auto", ul: "0", rm: "0"}); sync();
        panel.querySelector("[data-disp-status]").textContent = tr("Settings are back to standard.", "Los ajustes volvieron a lo normal.");
      });
      panel.querySelector("[data-disp-close]").addEventListener("click", function () { toggle(false); b.focus(); });
      panel.addEventListener("keydown", function (e) { if (e.key === "Escape") { toggle(false); b.focus(); } });
    }
    function sync() {
      var o = dispRead();
      Array.prototype.forEach.call(panel.querySelectorAll("input"), function (i) {
        var k = i.name.slice(5);
        i.checked = i.type === "checkbox" ? o[k] === "1" : o[k] === i.value;
      });
    }
    function toggle(open) {
      if (!panel) build();
      panel.hidden = !open; b.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        sync();
        var nav = b.closest("nav.can-fold"); if (nav && nav.classList.contains("open")) { nav.classList.remove("open"); var mb = nav.querySelector(".menu-btn"); if (mb) mb.setAttribute("aria-expanded", "false"); }
        panel.querySelector("h2").focus();
      }
    }
    b.addEventListener("click", function () { toggle(b.getAttribute("aria-expanded") !== "true"); });
  }

  /* ------------------------------------------------------------ long tables keep their headings in view */
  function markTables() {
    Array.prototype.forEach.call(document.querySelectorAll(".table-wrap"), function (w) {
      var t = w.querySelector("table"); if (!t || !t.tHead || !t.tBodies[0]) return;
      var tall = t.tBodies[0].rows.length > 15;
      w.classList.toggle("tall", tall);
      if (tall && t.offsetWidth) w.classList.toggle("fits", t.offsetWidth <= w.clientWidth + 1);
    });
  }
  function initTables() {
    var main = document.getElementById("main"); if (!main || !window.MutationObserver) return;
    var queued = false, run = function () { queued = false; markTables(); };
    var later = function () { if (!queued) { queued = true; requestAnimationFrame(run); } };
    new MutationObserver(later).observe(main, {childList: true, subtree: true});
    window.addEventListener("resize", later);
    main.addEventListener("toggle", later, true);
    later();
  }

  /* ------------------------------------------------------------ print and detail */
  function initTools() {
    // "Show all detail" opens the numbers and full-detail layers; explainers stay as the reader left them.
    var all = function () { return Array.prototype.slice.call(document.querySelectorAll("details.numbers, details.full, details.kids")); };
    var exp = document.querySelector("[data-expand]");
    if (exp) exp.addEventListener("click", function () {
      var open = exp.getAttribute("data-open") !== "1";
      all().forEach(function (d) { d.open = open; });
      exp.setAttribute("data-open", open ? "1" : "0");
      exp.textContent = open ? tr("Hide all detail", "Ocultar los detalles") : tr("Show all detail", "Mostrar todos los detalles");
    });
    // District pages print as a short summary; "Print with all tables" adds every table.
    var summary = !!document.querySelector("main > section.glance"), before = null;
    window.addEventListener("beforeprint", function () {
      if (summary && !document.body.classList.contains("print-all")) return;
      before = all().map(function (d) { return d.open; }); all().forEach(function (d) { d.open = true; });
    });
    window.addEventListener("afterprint", function () {
      if (before) all().forEach(function (d, i) { d.open = before[i]; }); before = null;
      document.body.classList.remove("print-all");
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-print]"), function (b) {
      b.addEventListener("click", function () { window.print(); });
      if (!summary) return;
      b.textContent = tr("Print a summary", "Imprimir un resumen");
      var full = document.createElement("button"); full.type = "button"; full.className = "secondary";
      full.textContent = tr("Print with all tables", "Imprimir con todas las tablas");
      full.addEventListener("click", function () { document.body.classList.add("print-all"); window.print(); });
      b.parentNode.insertBefore(full, b.nextSibling);
    });
  }


  /* ------------------------------------------------------------ charts
     Drawn from small data on each page. Hidden from screen readers: the sentences and tables carry the same figures. */
  var SVGNS = "http://www.w3.org/2000/svg";
  function svgEl(tag, attrs, parent) {
    var e = document.createElementNS(SVGNS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function f1(v, unit) { return v == null ? "" : (unit === "usd" ? "$" + Math.round(v).toLocaleString("en-US") : (+v).toFixed(1)); }
  var SHAPES = ["circle", "square", "diamond", "triangle"];
  var SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#6250d6"];
  function PAPER() { return MAPDARK() ? "#16181b" : "#fbfaf6"; }
  function mark(g, shape, x, y, r, fill) {
    if (shape === "circle") return svgEl("circle", { cx: x, cy: y, r: r, fill: fill, stroke: PAPER(), style: "stroke: var(--paper)", "stroke-width": 2 }, g);
    var p;
    if (shape === "square") p = [[x - r, y - r], [x + r, y - r], [x + r, y + r], [x - r, y + r]];
    else if (shape === "diamond") p = [[x, y - r * 1.25], [x + r * 1.25, y], [x, y + r * 1.25], [x - r * 1.25, y]];
    else p = [[x, y - r * 1.2], [x + r * 1.15, y + r * .9], [x - r * 1.15, y + r * .9]];
    return svgEl("polygon", { points: p.map(function (a) { return a.join(","); }).join(" "), fill: fill, stroke: PAPER(), style: "stroke: var(--paper)", "stroke-width": 2 }, g);
  }

  // Dot on a range: this district, the middle half of state districts, the state median, and the national median.
  function rangeChart(body, keys, cd, meas) {
    var rowH = 46, top = 8, W = 680, L = 210, R = 600;
    var svg = svgEl("svg", { viewBox: "0 0 " + W + " " + (top + keys.length * rowH + 4), class: "range", focusable: "false" });
    keys.forEach(function (k, i) {
      var m = meas[k], d = cd.m[k]; if (!m || !d) return;
      var v = d[0], lo = d[2], med = d[3], hi = d[4], nat = d[5];
      var mx = Math.max(v || 0, hi || 0, nat || 0, med || 0) * 1.12 || 1;
      var X = function (x) { return L + (R - L) * Math.max(0, x) / mx; };
      var y = top + i * rowH + rowH / 2, g = svgEl("g", {}, svg);
      svgEl("title", {}, g).textContent = m.short + (cd.state ? "" : tr(": this district ", ": este distrito ") + (v == null ? tr("not shown", "sin dato") : f1(v, m.unit))) +
        tr("; " + cd.st + " median ", "; mediana de " + cd.st + " ") + f1(med, m.unit) + (lo != null ? tr("; middle half ", "; mitad central ") + f1(lo, m.unit) + tr(" to ", " a ") + f1(hi, m.unit) : "") +
        tr("; national median ", "; mediana nacional ") + f1(nat, m.unit);
      var lab = svgEl("text", { x: 0, y: y + 4.5, class: "lab" }, g); lab.textContent = m.short;
      svgEl("line", { x1: L, x2: R, y1: y, y2: y, class: "track" }, g);
      if (lo != null && hi != null) svgEl("rect", { x: X(lo), y: y - 6, width: Math.max(3, X(hi) - X(lo)), height: 12, rx: 6, class: "band" }, g);
      if (med != null) svgEl("line", { x1: X(med), x2: X(med), y1: y - 10, y2: y + 10, class: "smed" }, g);
      if (nat != null) svgEl("circle", { cx: X(nat), cy: y, r: 4.5, class: "nat" }, g);
      if (cd.state) {
        var sv = svgEl("text", { x: R + 14, y: y + 4.5, class: med == null ? "na" : "val" }, g); sv.textContent = med == null ? tr("Not shown", "Sin dato") : f1(med, m.unit);
      } else if (v != null) {
        svgEl("circle", { cx: X(v), cy: y, r: 6.5, class: "dot" }, g);
        var t = svgEl("text", { x: R + 14, y: y + 4.5, class: "val" }, g); t.textContent = (d[1] === "1" ? "≥ " : "") + f1(v, m.unit);
      } else { var n = svgEl("text", { x: R + 14, y: y + 4.5, class: "na" }, g); n.textContent = tr("Not shown", "Sin dato"); }
    });
    body.appendChild(svg);
    body.insertAdjacentHTML("beforebegin", '<ul class="chart-key">' + (cd.state ? "" : '<li><span class="k-dot"></span>' + tr("This district", "Este distrito") + "</li>") + '<li><span class="k-band"></span>' +
      tr("Middle half of " + esc(cd.st) + " districts", "Mitad central de los distritos de " + esc(cd.st)) + '</li><li><span class="k-med"></span>' +
      tr(esc(cd.st) + " median", "Mediana de " + esc(cd.st)) + '</li><li><span class="k-nat"></span>' + tr("National median", "Mediana nacional") + '</li></ul>');
  }

  // One bar split into parts, labelled below with counts and shares.
  function partsBar(body, parts, colors) {
    var total = parts.reduce(function (a, p) { return a + (p[1] || 0); }, 0); if (!total) return false;
    var bar = '<div class="pbar">' + parts.map(function (p, i) {
      var w = 100 * (p[1] || 0) / total; if (!w) return "";
      return '<span style="flex-basis:' + w.toFixed(2) + '%;background:' + colors[i] + '" title="' + esc(p[0]) + ': ' + (100 * p[1] / total).toFixed(1) + tr(' per 100', ' por cada 100') + '"></span>';
    }).join("") + "</div>";
    var key = '<ul class="pkey">' + parts.map(function (p, i) {
      if (!p[1]) return "";
      return '<li><span class="sw" style="background:' + colors[i] + '"></span><span class="pl">' + esc(p[0]) + '</span><span class="pv">' +
        (100 * p[1] / total).toFixed(1) + '<small>' + tr(' per 100 · ', ' por cada 100 · ') + p[1].toLocaleString("en-US") + tr(' students', ' estudiantes') + '</small></span></li>';
    }).join("") + "</ul>";
    body.innerHTML = bar + key;
    return true;
  }

  function catsChart(body, cats) {
    if (!cats.length) return false;
    var mx = Math.max.apply(null, cats.map(function (c) { return c[1]; })) || 1;
    body.innerHTML = '<ul class="hbars">' + cats.slice().sort(function (a, b) { return b[1] - a[1]; }).map(function (c) {
      return '<li><span class="hl">' + esc(c[0]) + '</span><span class="ht"><span style="width:' + (100 * c[1] / mx).toFixed(1) + '%"></span></span><span class="hv">' + c[1].toFixed(1) + '</span></li>';
    }).join("") + "</ul>";
    return true;
  }

  // Tables are stored as compact data on district pages and built here as ordinary, fully labelled tables.
  function buildTrendTables(cd) {
    Array.prototype.forEach.call(document.querySelectorAll(".jt-tr[data-k]"), function (slot, n) {
      var k = slot.getAttribute("data-k"), pts = (cd.tr || {})[k]; if (!pts) return;
      var y = slot.getAttribute("data-y"), money = k === "s", id = "ot-" + k;
      var yl = function (v) { return y === "sy" ? v + "–" + String(v + 1).slice(-2) : y === "fy" ? (v - 1) + "–" + String(v).slice(-2) : String(v); };
      var fv = function (v) { return money ? "$" + Math.round(v).toLocaleString("en-US") : (+v).toFixed(1); };
      slot.outerHTML = '<div class="table-wrap" role="region" tabindex="0" aria-labelledby="' + id + '"><table class="profile narrow"><caption id="' + id + '">' +
        esc(slot.getAttribute("data-cap")) + '</caption><thead><tr><th scope="col">Year</th><th scope="col">' + esc(slot.getAttribute("data-label")) +
        "</th></tr></thead><tbody>" + pts.map(function (p) { return '<tr><th scope="row">' + yl(p[0]) + "</th><td>" + fv(p[1]) + "</td></tr>"; }).join("") + "</tbody></table></div>";
    });
  }

  // Restraint, seclusion and police referrals by year (Civil Rights Data Collection), from the state's shared file:
  // rows [fall year, students with IEPs, physical, mechanical, seclusion, referral]. Counts of students; a figure per 100
  // is added only when at least 100 students with IEPs were counted that year (as the page's sentences do).
  function buildDiscHist(cd) {
    Array.prototype.forEach.call(document.querySelectorAll(".jt-dh"), function (slot) {
      var rows = cd.dh; if (!rows || !rows.length) { slot.remove(); return; }
      var head = [tr("School year", "Año escolar"), tr("Students with IEPs counted", "Estudiantes con IEP contados"), tr("Physical restraint", "Restricción física"),
        tr("Mechanical restraint", "Restricción mecánica"), tr("Seclusion", "Aislamiento"), tr("Referral to law enforcement", "Remisión a la policía")];
      var cell = function (c, e) {
        if (c == null) return tr("Not reported", "No informado");
        var t = c.toLocaleString("en-US");
        return e >= 100 && c > 0 ? t + " (" + (100 * c / e).toFixed(1) + tr(" per 100)", " por cada 100)") : t;
      };
      var body = rows.map(function (x) {
        return '<tr><th scope="row">' + x[0] + "–" + String(x[0] + 1).slice(-2) + "</th><td>" + x[1].toLocaleString("en-US") + "</td>" +
          x.slice(2).map(function (c) { return "<td>" + cell(c, x[1]) + "</td>"; }).join("") + "</tr>";
      }).join("");
      slot.outerHTML = '<div class="table-wrap jt-dh" role="region" tabindex="0" aria-labelledby="dh-cap"><table class="profile"><caption id="dh-cap">' + esc(slot.getAttribute("data-cap")) +
        "</caption><thead><tr>" + head.map(function (h) { return '<th scope="col">' + esc(h) + "</th>"; }).join("") + "</tr></thead><tbody>" + body + "</tbody></table></div>";
    });
  }

  // Race and ethnicity, 2023-24: each group's rate beside the rate for all other students (counts from the Civil Rights Data Collection).
  var GROUP_NAMES = { AM: ["American Indian or Alaska Native", "Indígena americano o nativo de Alaska"], AS: ["Asian", "Asiático"], BL: ["Black or African American", "Negro o afroamericano"],
    HI: ["Hispanic or Latino", "Hispano o latino"], HP: ["Native Hawaiian or Other Pacific Islander", "Nativo de Hawái u otras islas del Pacífico"], TR: ["Two or more races", "Dos o más razas"], WH: ["White", "Blanco"] };
  function groupTable(cd, which, cls) {
    var rg = cd.rg; if (!rg || !rg.length) return "";
    var iep = which === "iep", num = iep ? 2 : 3, den = iep ? 1 : 2;
    var ok = rg.every(function (g) { return g[num] != null && g[den] != null; });
    var tn = 0, td = 0; rg.forEach(function (g) { tn += g[num] || 0; td += g[den] || 0; });
    var n0 = function (v) { return v == null ? tr("Withheld or not reported", "Retenido o no informado") : v.toLocaleString("en-US"); };
    var r100 = function (a, b) { return b == null || a == null ? "—" : b < 10 ? tr("Fewer than 10 students", "Menos de 10 estudiantes") : (100 * a / b).toFixed(1); };
    var rows = rg.map(function (g) {
      var nm = GROUP_NAMES[g[0]] ? (ES ? GROUP_NAMES[g[0]][1] : GROUP_NAMES[g[0]][0]) : g[0];
      return '<tr><th scope="row">' + esc(nm) + "</th><td>" + n0(g[den]) + "</td><td>" + n0(g[num]) + "</td><td>" + r100(g[num], g[den]) + "</td><td>" +
        (ok && g[den] != null ? r100(tn - g[num], td - g[den]) : "—") + "</td></tr>";
    }).join("");
    var cap = iep ? tr("Students with IEPs by race and ethnicity, 2023–24", "Estudiantes con IEP por raza y origen étnico, 2023–24")
      : tr("Out-of-school suspensions of students with IEPs, by race and ethnicity, 2023–24", "Suspensiones fuera de la escuela de estudiantes con IEP, por raza y origen étnico, 2023–24");
    var head = iep ? [tr("Group", "Grupo"), tr("Students enrolled", "Estudiantes inscritos"), tr("Students with IEPs", "Estudiantes con IEP"), tr("Per 100 students in the group", "Por cada 100 estudiantes del grupo"), tr("Per 100 all other students", "Por cada 100 de todos los demás estudiantes")]
      : [tr("Group", "Grupo"), tr("Students with IEPs", "Estudiantes con IEP"), tr("Received one or more out-of-school suspensions", "Recibieron una o más suspensiones fuera de la escuela"), tr("Per 100 students with IEPs in the group", "Por cada 100 estudiantes con IEP del grupo"), tr("Per 100 all other students with IEPs", "Por cada 100 de todos los demás estudiantes con IEP")];
    return '<table class="' + (cls || "profile") + '"><caption>' + esc(cap) + "</caption><thead><tr>" + head.map(function (h) { return '<th scope="col">' + esc(h) + "</th>"; }).join("") + "</tr></thead><tbody>" + rows + "</tbody></table>";
  }
  function fillGroups(cd) {
    Array.prototype.forEach.call(document.querySelectorAll(".jg[data-g]"), function (slot) {
      var t = groupTable(cd, slot.getAttribute("data-g"));
      slot.outerHTML = t ? '<div class="table-wrap" role="region" tabindex="0" aria-label="' + esc(slot.getAttribute("data-g") === "iep" ? tr("Students with IEPs by race and ethnicity", "Estudiantes con IEP por raza y origen étnico") : tr("Suspensions by race and ethnicity", "Suspensiones por raza y origen étnico")) + '">' + t + "</div>" : "";
    });
  }

  function buildTables(cd, only) {
    if (!only) { buildTrendTables(cd); fillGroups(cd); }
    if (!document.querySelector(".jt[data-t]")) return;
    // repeated words are stored once in data/labels.json; numbers in the table data point into that list
    fetch(BASE + "data/labels.json").then(function (r) { return r.json(); }).then(function (L) { fillTables(cd, L); }).catch(function () { fillTables(cd, []); });
  }
  function fillTables(cd, L) {
    var w = function (x) { return typeof x === "number" ? (L[x] != null ? L[x] : "") : x; };
    Array.prototype.forEach.call(document.querySelectorAll(".jt[data-t]"), function (slot) {
      var d0 = (cd.t || [])[+slot.getAttribute("data-t")]; if (!d0) return;
      var d = {id: d0.id, k: d0.k, c: w(d0.c), h: d0.h.map(w), r: d0.r.map(function (row) { return row.map(w); })};
      var h = '<div class="table-wrap" role="region" tabindex="0" aria-labelledby="' + d.id + '"><table class="' + d.k + '"><caption id="' + d.id + '">' + esc(d.c) +
        '</caption><thead><tr>' + d.h.map(function (x) { return '<th scope="col">' + esc(x) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        d.r.map(function (row) { return "<tr><th scope=\"row\">" + esc(row[0]) + "</th>" + row.slice(1).map(function (c) { return "<td>" + esc(c) + "</td>"; }).join("") + "</tr>"; }).join("") +
        "</tbody></table></div>";
      slot.outerHTML = h;
    });
  }
  // Explanations on district pages come from two shared files (questions and answers), so each page
  // carries only the term names. The questions are built as the same closed <details> a reader can open.
  function fillTerms() {
    var boxes = document.querySelectorAll(".explainers[data-terms]");
    var ds = document.querySelectorAll("details.explain[data-term]");
    if (!boxes.length && !ds.length) return;
    var sfx = ES ? "_es.json" : ".json";
    Promise.all([fetch(BASE + "data/terms_q" + sfx).then(function (r) { return r.json(); }),
                 fetch(BASE + "data/terms" + sfx).then(function (r) { return r.json(); })]).then(function (res) {
      var q = res[0], a = res[1];
      Array.prototype.forEach.call(boxes, function (box) {
        var keys = box.getAttribute("data-terms").split(" ").filter(function (k) { return q[k] && a[k]; });
        if (!keys.length) return;
        box.innerHTML = keys.map(function (k) {
          return '<details class="explain" data-term="' + k + '"><summary>' + esc(q[k]) + "</summary><p>" + esc(a[k]) + "</p></details>";
        }).join("");
      });
      Array.prototype.forEach.call(ds, function (d) { var k = d.getAttribute("data-term"); if (a[k]) d.querySelector("p").textContent = a[k]; });
    }).catch(function () {});
  }

  // History timeline: a year slider and milestone buttons; the panel below is read aloud when the year changes.
  function initTimeline() {
    var el = document.getElementById("tl-data"); if (!el) return;
    var D = JSON.parse(el.textContent), box = el.parentNode, range = document.getElementById("tl-range"), out = document.getElementById("tl-out");
    var panel = document.getElementById("tl-panel"), now = box.querySelector(".tl-now"), es = D.lang === "es";
    box.hidden = false;
    var intro = box.parentNode.querySelector(".tl-intro"); if (intro) intro.hidden = false;
    var list = box.parentNode.querySelector("ol.timeline"); if (list) list.classList.add("tl-static");
    var X = function (y) { return D.L + (D.W - D.L - D.R) * (y - D.x0) / (D.x1 - D.x0); };
    function show(i, quiet) {
      var y = D.years[i], d = D.y[String(y)], sy = y + "–" + String(y + 1).slice(-2);
      range.value = i; out.textContent = y; range.setAttribute("aria-valuetext", String(y) + (d.m ? (es ? ", momento clave" : ", milestone") : ""));
      now.setAttribute("transform", "translate(" + X(y) + ",0)");
      Array.prototype.forEach.call(box.querySelectorAll(".tl-btn"), function (b) { b.setAttribute("aria-current", +b.getAttribute("data-y") === y ? "true" : "false"); });
      Array.prototype.forEach.call(box.querySelectorAll(".tl-ms"), function (c) { c.classList.toggle("on", +c.getAttribute("data-y") === y); });
      var h = '<p class="tl-y">' + y + "</p>";
      if (d.m) h += '<p class="tl-m">' + esc(d.m) + "</p>";
      if (d.f.length) h += '<p class="tl-sub">' + (es ? "En el año escolar " + sy + ":" : "In the " + sy + " school year:") + "</p><ul class=\"plain\">" +
        d.f.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>";
      else h += '<p class="tl-sub">' + (es ? "Las tablas federales no tienen cifras nacionales para este año." : "The federal tables have no national figures for this year.") + "</p>";
      if (quiet) panel.setAttribute("aria-live", "off");
      panel.innerHTML = h;
      if (quiet) setTimeout(function () { panel.setAttribute("aria-live", "polite"); }, 0);
    }
    range.addEventListener("input", function () { show(+range.value); });
    Array.prototype.forEach.call(box.querySelectorAll(".tl-btn"), function (b) {
      b.addEventListener("click", function () { show(D.years.indexOf(+b.getAttribute("data-y"))); });
    });
    Array.prototype.forEach.call(box.querySelectorAll(".tl-ms"), function (c) {
      c.addEventListener("click", function () { show(D.years.indexOf(+c.getAttribute("data-y"))); });
    });
    show(0, true);
  }

  // History: swap the state chart and its sentence; the full table of every state stays one click away.
  function initHistory() {
    var sel = document.getElementById("h-st"); if (!sel) return;
    var box = document.getElementById("h-st-chart"), say = document.getElementById("h-st-say");
    var base = box.innerHTML, baseSay = say.textContent;
    sel.addEventListener("change", function () {
      var t = sel.value && document.querySelector('template[data-state="' + sel.value.replace(/"/g, '\\"') + '"]');
      box.innerHTML = t ? t.innerHTML : base;
      say.textContent = t ? t.getAttribute("data-say") : baseSay;
      initHistoryCharts(box.closest("section"));
    });
  }


  /* ------------------------------------------------------------ interactive layer
     Every part works with the keyboard and a screen reader; pictures stay hidden from screen readers and the
     same information is given in words. */

  function yearLabel(kind, y) {
    if (kind === "fy") return (y - 1) + "–" + String(y).slice(-2);
    if (kind === "y") return String(y);
    if (kind === "fall") return (ES ? "Otoño de " : "Fall ") + y;
    return y + "–" + String(y + 1).slice(-2);
  }

  // 1. Explore a line chart year by year: arrow keys (slider) or pointer; a crosshair and a short note show the values.
  function makeExplorer(fig, geo, visible, fmtv) {
    var svg = fig.querySelector("svg"); if (!svg || fig.querySelector(".explore")) return;
    var years = [];
    geo.series.forEach(function (s) { s.pts.forEach(function (p) { if (years.indexOf(p[0]) < 0) years.push(p[0]); }); });
    years.sort(function (a, b) { return a - b; });
    if (years.length < 2) return;
    var X = function (y) { return geo.L + (geo.w - geo.L - geo.R) * (y - geo.x0) / Math.max(1, geo.x1 - geo.x0); };
    var Y = function (v) { return geo.T + (geo.h - geo.T - geo.B) * (1 - v / geo.vmax); };
    fmtv = fmtv || function (v) { return geo.dec === 0 ? Math.round(+v).toLocaleString("en-US") : (+v).toFixed(1); };
    var g = svgEl("g", { class: "xhair", visibility: "hidden" }, svg);
    var line = svgEl("line", { y1: geo.T, y2: geo.h - geo.B, class: "xh-line" }, g);
    var dots = svgEl("g", {}, g);
    var box = svgEl("g", {}, g), rect = svgEl("rect", { rx: 6, class: "xh-box" }, box), txt = svgEl("text", { class: "xh-text" }, box);
    var ctl = document.createElement("div");
    ctl.className = "explore"; ctl.tabIndex = 0; ctl.setAttribute("role", "slider");
    ctl.setAttribute("aria-label", tr("Explore this chart by year. Use the left and right arrow keys.", "Recorra este gráfico por año. Use las flechas izquierda y derecha."));
    ctl.setAttribute("aria-valuemin", "0"); ctl.setAttribute("aria-valuemax", String(years.length - 1));
    ctl.innerHTML = '<span class="explore-hint" aria-hidden="true">' + tr("Explore by year: focus here and use the arrow keys, or point at the chart.", "Recorra por año: enfoque aquí y use las flechas, o señale el gráfico.") + "</span>";
    fig.appendChild(ctl);
    var idx = years.length - 1;
    function at(i, quiet) {
      idx = Math.max(0, Math.min(years.length - 1, i));
      var y = years[idx], parts = [], lines = [];
      while (dots.firstChild) dots.removeChild(dots.firstChild);
      while (txt.firstChild) txt.removeChild(txt.firstChild);
      geo.series.forEach(function (s, si) {
        if (!visible(si)) return;
        var p = s.pts.filter(function (q) { return q[0] === y; })[0];
        if (!p) return;
        svgEl("circle", { cx: X(y), cy: Y(p[1]), r: 4.5, class: "xh-dot" }, dots);
        parts.push((geo.series.length > 1 ? s.label + ": " : "") + fmtv(p[1]) + (geo.unit || ""));
        lines.push((geo.series.length > 1 ? s.label + ": " : "") + fmtv(p[1]) + (geo.unit || ""));
      });
      var head = yearLabel(geo.yl, y);
      var say = head + ": " + (parts.length ? parts.join("; ") : tr("no figure", "sin cifra"));
      ctl.setAttribute("aria-valuenow", String(idx)); ctl.setAttribute("aria-valuetext", say);
      line.setAttribute("x1", X(y)); line.setAttribute("x2", X(y));
      [head].concat(lines.length ? lines : [tr("no figure", "sin cifra")]).forEach(function (l, k) {
        var ts = svgEl("tspan", { x: 0, dy: k ? 16 : 0, class: k ? "" : "xh-head" }, txt); ts.textContent = l;
      });
      var bb = txt.getBBox(), bx = X(y) + 12, by = geo.T + 6;
      if (X(y) > geo.L + (geo.w - geo.L - geo.R) * 0.6 || bx + bb.width + 16 > geo.w) bx = X(y) - bb.width - 28;
      txt.setAttribute("transform", "translate(" + (bx + 8) + "," + (by + 14) + ")");
      rect.setAttribute("x", bx); rect.setAttribute("y", by); rect.setAttribute("width", bb.width + 16); rect.setAttribute("height", bb.height + 10);
      g.setAttribute("visibility", quiet ? "hidden" : "visible");
    }
    at(idx, true);
    ctl.addEventListener("focus", function () { at(idx); });
    ctl.addEventListener("blur", function () { g.setAttribute("visibility", "hidden"); });
    ctl.addEventListener("keydown", function (e) {
      var k = e.key, step = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -5, PageUp: 5 }[k];
      if (step) { at(idx + step); e.preventDefault(); }
      else if (k === "Home") { at(0); e.preventDefault(); }
      else if (k === "End") { at(years.length - 1); e.preventDefault(); }
    });
    svg.addEventListener("pointermove", function (e) {
      var r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * geo.w / r.width;
      var y = geo.x0 + (px - geo.L) / (geo.w - geo.L - geo.R) * (geo.x1 - geo.x0), best = 0;
      years.forEach(function (yy, i) { if (Math.abs(yy - y) < Math.abs(years[best] - y)) best = i; });
      at(best);
    });
    svg.addEventListener("pointerleave", function () { if (document.activeElement !== ctl) g.setAttribute("visibility", "hidden"); });
    ctl.refresh = function () { if (g.getAttribute("visibility") === "visible") at(idx); };
    return ctl;
  }

  // History charts: explorer plus legend buttons that show or hide a line.
  function initHistoryCharts(root) {
    Array.prototype.forEach.call((root || document).querySelectorAll("figure.explorable svg.hchart[data-geo]"), function (svg) {
      var fig = svg.closest("figure"), geo = JSON.parse(svg.getAttribute("data-geo"));
      var shown = function (si) { var b = fig.querySelector('.k-btn[data-s="' + si + '"]'); return !b || b.getAttribute("aria-pressed") === "true"; };
      var old = fig.querySelector(".explore"); if (old) old.remove();
      var ctl = makeExplorer(fig, geo, shown);
      Array.prototype.forEach.call(fig.querySelectorAll(".k-btn"), function (b) {
        b.setAttribute("aria-label", b.textContent + tr(": shown. Press to hide this line.", ": visible. Pulse para ocultar esta línea."));
        b.onclick = function () {
          var on = b.getAttribute("aria-pressed") !== "true", si = b.getAttribute("data-s");
          b.setAttribute("aria-pressed", on ? "true" : "false");
          b.setAttribute("aria-label", b.textContent + (on ? tr(": shown. Press to hide this line.", ": visible. Pulse para ocultar esta línea.") : tr(": hidden. Press to show this line.", ": oculta. Pulse para mostrar esta línea.")));
          Array.prototype.forEach.call(svg.querySelectorAll('[data-s="' + si + '"]'), function (el) { el.style.display = on ? "" : "none"; });
          if (ctl && ctl.refresh) ctl.refresh();
        };
      });
    });
  }

  // 2. "See it as 100 students": a 10 by 10 picture beside sentences that say "of every 100".
  function initHundred() {
    var n = 0;
    Array.prototype.forEach.call(document.querySelectorAll("ul.plain li, .glance li"), function (li) {
      var t = li.textContent, f = li.querySelector(".fig");
      if (!f || /\$/.test(t) || !/(of every 100|de cada 100)/.test(t)) return;
      var v = parseFloat(f.textContent.replace(/,/g, "")); if (!(v >= 1 && v <= 100)) return;
      var k = Math.round(v), id = "h100-" + (++n);
      var b = document.createElement("button"); b.type = "button"; b.className = "h100-btn"; b.setAttribute("aria-expanded", "false"); b.setAttribute("aria-controls", id);
      b.textContent = tr("See it as 100 students", "Verlo como 100 estudiantes");
      var grid = document.createElement("div"); grid.className = "h100"; grid.id = id; grid.hidden = true;
      grid.setAttribute("role", "img");
      grid.setAttribute("aria-label", tr("A picture of 100 students with " + k + " shaded, about " + v + " of every 100.", "Un dibujo de 100 estudiantes con " + k + " sombreados, aproximadamente " + v + " de cada 100."));
      var h = ""; for (var i = 0; i < 100; i++) h += '<span class="' + (i < k ? "on" : "") + '"></span>';
      grid.innerHTML = h;
      b.addEventListener("click", function () { var o = grid.hidden; grid.hidden = !o; b.setAttribute("aria-expanded", o ? "true" : "false"); });
      li.appendChild(document.createTextNode(" ")); li.appendChild(b); li.appendChild(grid);
    });
  }

  // 3. Questions for an IEP meeting: tick, add your own, print or copy.
  function initAsk() {
    var ul = document.querySelector("ul.ask"); if (!ul) return;
    var qs = Array.prototype.map.call(ul.querySelectorAll("li"), function (li) { return li.textContent; });
    var h1n = document.querySelector("h1"), name = h1n ? (h1n.getAttribute("data-name") || h1n.textContent) : "";
    var fs = document.createElement("fieldset"); fs.className = "askfs";
    fs.innerHTML = "<legend>" + tr("Choose the questions you want to bring", "Elija las preguntas que quiere llevar") + "</legend>" +
      qs.map(function (q, i) { return '<div class="ask-row"><input type="checkbox" id="ask-' + i + '" checked><label for="ask-' + i + '">' + esc(q) + "</label></div>"; }).join("") +
      '<label for="ask-own" class="ask-own-l">' + tr("Add your own questions, one on each line", "Agregue sus propias preguntas, una en cada línea") + '</label><textarea id="ask-own" rows="3"></textarea>' +
      '<div class="ask-tools"><button type="button" data-ask="print">' + tr("Print my questions", "Imprimir mis preguntas") + '</button>' +
      '<button type="button" class="secondary" data-ask="copy">' + tr("Copy my questions", "Copiar mis preguntas") + '</button></div><p class="hint" aria-live="polite" id="ask-status"></p>';
    ul.replaceWith(fs);
    function chosen() {
      var out = [];
      qs.forEach(function (q, i) { if (document.getElementById("ask-" + i).checked) out.push(q); });
      document.getElementById("ask-own").value.split("\n").forEach(function (l) { if (l.trim()) out.push(l.trim()); });
      return out;
    }
    var st = document.getElementById("ask-status");
    fs.querySelector('[data-ask="copy"]').addEventListener("click", function () {
      var list = chosen(), text = tr("Questions for my IEP meeting", "Preguntas para mi reunión del IEP") + " (" + name + ")\n\n" + list.map(function (q, i) { return (i + 1) + ". " + q; }).join("\n");
      var done = function () { st.textContent = tr("Copied " + list.length + " questions.", "Se copiaron " + list.length + " preguntas."); };
      if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function () { st.textContent = tr("Copying is not allowed here. Use Print instead.", "Aquí no se puede copiar. Use Imprimir."); });
    });
    fs.querySelector('[data-ask="print"]').addEventListener("click", function () {
      var list = chosen(), box = document.getElementById("my-q") || document.body.appendChild(Object.assign(document.createElement("div"), { id: "my-q" }));
      box.innerHTML = "<h1>" + tr("Questions for my IEP meeting", "Preguntas para mi reunión del IEP") + "</h1><p>" + esc(name) + "</p><ol>" +
        list.map(function (q) { return "<li>" + esc(q) + '<div class="ans"></div></li>'; }).join("") + "</ol><p class=\"src\">IDEA Atlas · " + location.href + "</p>";
      document.body.classList.add("print-q");
      var off = function () { document.body.classList.remove("print-q"); window.removeEventListener("afterprint", off); };
      window.addEventListener("afterprint", off);
      window.print();
      setTimeout(off, 1500);
    });
  }

  // 4. Districts like this one: same state, similar enrollment and child poverty; one click to compare.
  function initLike() {
    var btn = document.querySelector("[data-like]"); if (!btn) return;
    var el = document.getElementById("chart-data"), cd = el ? JSON.parse(el.textContent) : {}, out = document.querySelector(".like-out");
    btn.addEventListener("click", function () {
      out.innerHTML = "<p>" + tr("Looking…", "Buscando…") + "</p>";
      load().then(function () {
        var i0 = INDEX[cd.id], pj = -1;
        DATA.measures.forEach(function (m, j) { if (m.key === "child_poverty") pj = j; });
        var pov = function (i) { var c = DATA.codes[i][pj]; return (c === "0" || c === "1") ? DATA.values[i][pj] : null; };
        if (i0 == null || !DATA.enrollment[i0] || pov(i0) == null) { out.innerHTML = "<p>" + tr("This district does not have the enrollment and poverty figures needed to find similar districts.", "Este distrito no tiene las cifras de inscripción y pobreza necesarias para buscar distritos parecidos.") + "</p>"; return; }
        var e0 = DATA.enrollment[i0], p0 = pov(i0), st = DATA.names[i0][1], hits = [];
        for (var i = 0; i < DATA.ids.length; i++) {
          if (i === i0 || DATA.names[i][1] !== st || !DATA.enrollment[i] || pov(i) == null) continue;
          hits.push({ i: i, d: Math.abs(Math.log(DATA.enrollment[i] / e0)) + Math.abs(pov(i) - p0) / 8 });
        }
        hits.sort(function (a, b) { return a.d - b.d; });
        var top = hits.slice(0, 5);
        if (!top.length) { out.innerHTML = "<p>" + tr("No similar districts were found in this state.", "No se encontraron distritos parecidos en este estado.") + "</p>"; return; }
        out.innerHTML = "<h3>" + tr(top.length + " districts like this one", top.length + " distritos parecidos a este") + "</h3><ul class=\"like-list\">" + top.map(function (h) {
          var i = h.i;
          return '<li><a href="' + BASE + (ES ? "es/distrito/" : "district/") + DATA.ids[i] + '/">' + esc(DATA.names[i][0]) + "</a> <span class=\"sub\">" +
            DATA.enrollment[i].toLocaleString("en-US") + tr(" students · ", " estudiantes · ") + pov(i).toFixed(1) + tr(" of every 100 children in poverty", " de cada 100 niños en la pobreza") + "</span></li>";
        }).join("") + "</ul><p><a class=\"button\" href=\"" + BASE + "compare/?ids=" + [cd.id].concat(top.slice(0, 3).map(function (h) { return DATA.ids[h.i]; })).join(",") + "\">" +
          tr("Compare this district with the first three", "Comparar este distrito con los tres primeros") + "</a>" + (ES ? ' <span class="sub">(en inglés)</span>' : "") + "</p>";
      });
    });
  }

  // A district's own line over time: thin line, end values labelled, dashed across missing years.
  function trendChart(body, pts, money, comp, yfmt, labels) {
    var L1 = labels && labels[0] || tr("Students with IEPs", "Estudiantes con IEP"), L2 = labels && labels[1] || tr("Students without disabilities", "Estudiantes sin discapacidades");
    if (!pts || pts.length < 3) return false;
    var W = 640, H = 170, L = 10, R = 80, T = 18, B = 26;
    var x0 = pts[0][0], x1 = pts[pts.length - 1][0];
    var all = pts.concat(comp || []);
    var mx = Math.max.apply(null, all.map(function (p) { return p[1]; })) * 1.15 || 1;
    if (comp) { x0 = Math.min(x0, comp[0][0]); x1 = Math.max(x1, comp[comp.length - 1][0]); }
    var X = function (x) { return L + (W - L - R) * (x - x0) / Math.max(1, x1 - x0); };
    var Y = function (v) { return T + (H - T - B) * (1 - v / mx); };
    var fmtv = function (v) { return money ? "$" + Math.round(v).toLocaleString("en-US") : (+v).toFixed(1); };
    var svg = svgEl("svg", { viewBox: "0 0 " + W + " " + H, class: "range trend", focusable: "false" });
    svgEl("line", { x1: L, x2: W - R, y1: Y(0), y2: Y(0), class: "track" }, svg);
    if (comp && comp.length > 1) {
      svgEl("path", { d: comp.map(function (p, i) { return (i ? "L" : "M") + X(p[0]) + "," + Y(p[1]); }).join(" "), class: "tcomp" }, svg);
      var cl = comp[comp.length - 1], ct = svgEl("text", { x: X(cl[0]) + 10, y: Y(cl[1]) + 4.5, class: "lab" }, svg); ct.textContent = fmtv(cl[1]);
      body.insertAdjacentHTML("beforebegin", '<ul class="chart-key"><li><span class="k-line" style="background:var(--accent)"></span>' + esc(L1) +
        '</li><li><span class="k-line k-comp"></span>' + esc(L2) + "</li></ul>");
    }
    var seg = "M" + X(pts[0][0]) + "," + Y(pts[0][1]);
    for (var i = 1; i < pts.length; i++) {
      var a = pts[i - 1], b = pts[i];
      if (b[0] - a[0] > 3) {
        svgEl("path", { d: seg, class: "tline" }, svg);
        svgEl("line", { x1: X(a[0]), y1: Y(a[1]), x2: X(b[0]), y2: Y(b[1]), class: "tgap" }, svg);
        seg = "M" + X(b[0]) + "," + Y(b[1]);
      } else seg += " L" + X(b[0]) + "," + Y(b[1]);
    }
    svgEl("path", { d: seg, class: "tline" }, svg);
    pts.forEach(function (p, i) {
      var lone = (i > 0 && p[0] - pts[i - 1][0] > 3) && (i === pts.length - 1 || pts[i + 1][0] - p[0] > 3);
      if (i === 0 || i === pts.length - 1 || lone) {
        var c = svgEl("circle", { cx: X(p[0]), cy: Y(p[1]), r: (i === 0 || i === pts.length - 1) ? 4.5 : 3, class: "tdot" }, svg);
        svgEl("title", {}, c).textContent = p[0] + ": " + fmtv(p[1]);
      }
    });
    var f = pts[0], l = pts[pts.length - 1];
    var t1 = svgEl("text", { x: X(f[0]), y: Y(f[1]) - 9, class: "val", "text-anchor": "start" }, svg); t1.textContent = fmtv(f[1]);
    var t2 = svgEl("text", { x: X(l[0]) + 10, y: Y(l[1]) + 4.5, class: "val" }, svg); t2.textContent = fmtv(l[1]);
    var y1 = svgEl("text", { x: X(f[0]), y: H - 6, class: "lab", "text-anchor": "start" }, svg); y1.textContent = f[0];
    var y2 = svgEl("text", { x: X(l[0]), y: H - 6, class: "lab", "text-anchor": "end" }, svg); y2.textContent = l[0];
    svg.setAttribute("aria-hidden", "true");
    body.appendChild(svg);
    var key = body.previousElementSibling; if (key && key.classList.contains("chart-key")) key.setAttribute("aria-hidden", "true");
    var ser = [{ label: L1, pts: pts }];
    if (comp && comp.length > 1) ser.push({ label: L2, pts: comp });
    var fig = body.closest("figure");
    if (fig) makeExplorer(fig, { yl: yfmt || "sy", x0: x0, x1: x1, vmax: mx, L: L, R: R, T: T, B: B, w: W, h: H, unit: "", series: comp && comp.length > 1 ? ser : [{ label: "", pts: pts }] }, function () { return true; }, fmtv);
    return true;
  }

  // District pages carry only their own figures. What many pages share (table frames, state and national
  // medians, category names) comes from data/page.json and data/st/<state>.json, cached by the browser;
  // this puts the page's chart data back in its full form.
  var SHARED_CD = null, STATE_CD = {};
  function expandCD(cd, es) {
    if (!cd || !cd.v || !cd.c) return Promise.resolve(cd);
    var json = function (u) { return fetch(u).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); };
    SHARED_CD = SHARED_CD || json(BASE + "data/page.json").catch(function (e) { SHARED_CD = null; throw e; });
    var s2 = cd.s2;
    STATE_CD[s2] = STATE_CD[s2] || json(BASE + "data/st/" + s2 + ".json").catch(function (e) { delete STATE_CD[s2]; throw e; });
    return Promise.all([SHARED_CD, STATE_CD[s2]]).then(function (res) {
      var P = res[0], S = res[1], o = {}, k;
      for (k in cd) if (cd.hasOwnProperty(k) && k !== "v" && k !== "c" && k !== "t" && k !== "cats") o[k] = cd[k];
      o.m = {};
      P.keys.forEach(function (key, i) { var q = S.q[i] || [null, null, null]; o.m[key] = [cd.v[i], cd.c.charAt(i), q[0], q[1], q[2], P.n[i]]; });
      if (cd.cats) o.cats = cd.cats.map(function (x) { return [P.cats[x[0]][es ? 1 : 0], x[1]]; });
      if (S.dh && S.dh[cd.id]) o.dh = S.dh[cd.id];
      if (cd.t) o.t = cd.t.map(function (x) {
        var T = P.tpl[x[0]];
        var r = x[1].map(function (row, j) {
          if (T.sk) { var sk = T.sk[j], sp = S.p[sk] || ["—", "—"]; return [T.rl[j], row, sp[0], sp[1], P.nf[sk]]; }
          return T.rl ? [T.rl[j]].concat(row) : row;
        });
        return { id: T.id, k: T.k, c: T.c, h: T.h, r: r };
      });
      return o;
    });
  }

  function initCharts() {
    fillTerms();
    var el = document.getElementById("chart-data"); if (!el) return;
    var cd0; try { cd0 = JSON.parse(el.textContent); } catch (e) { return; }
    buildTrendTables(cd0);
    fillGroups(cd0);
    Promise.all([expandCD(cd0, ES), fetch(BASE + (ES ? "data/measures_es.json" : "data/measures.json")).then(function (r) { return r.json(); })]).then(function (res) {
      var cd = res[0], ms = res[1];
      buildTables(cd, true);
      buildDiscHist(cd);
      var meas = {}; ms.forEach(function (m) { meas[m.key] = m; });
      Array.prototype.forEach.call(document.querySelectorAll("figure.chart[data-chart]"), function (fig) {
        var body = fig.querySelector(".chart-body"), kind = fig.getAttribute("data-chart"), ok = true;
        if (kind === "range") rangeChart(body, fig.getAttribute("data-keys").split(","), cd, meas);
        else if (kind === "settings") ok = cd.set ? partsBar(body, [[tr("80% or more of the day", "80% o más del día"), cd.set[0]], [tr("40% to 79%", "40% a 79%"), cd.set[1]], [tr("Less than 40%", "Menos del 40%"), cd.set[2]],
              [tr("Separate school, facility, home or hospital", "Escuela o centro separado, hogar u hospital"), cd.set[3]], [tr("Other places", "Otros lugares"), cd.set[4]]], ["#0d366b", "#1c5cab", "#3987e5", "#86b6ef", "#b9b4a8"]) : false;
        else if (kind === "exit") ok = cd.ex ? partsBar(body, [[tr("Regular diploma", "Diploma regular"), cd.ex[0]], [tr("Alternate diploma or certificate", "Diploma alternativo o certificado"), cd.ex[1]], [tr("Reached the maximum age", "Llegó a la edad máxima"), cd.ex[2]],
              [tr("Dropped out", "Abandonó la escuela"), cd.ex[3]], [tr("Died", "Falleció"), cd.ex[4]]], ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]) : false;
        else if (kind === "cats") ok = catsChart(body, cd.cats || []);
        else if (kind === "trend") { var k = fig.getAttribute("data-keys"); var lb = fig.getAttribute("data-labels"); ok = trendChart(body, (cd.tr || {})[k], k === "s", (cd.tr || {})[k + "c"], fig.getAttribute("data-years") || (k === "s" ? "fy" : k === "p" ? "y" : "sy"), lb ? lb.split("|") : null); }
        if (!ok) fig.remove();
      });
    });
  }

  // Compare: every chosen district on one scale per measure, with a different shape for each.
  function compareChart(idx) {
    var fig = document.getElementById("c-chart"); if (!fig) return;
    var body = fig.querySelector(".chart-body"); body.innerHTML = "";
    var prev = fig.querySelector(".chart-key"); if (prev) prev.remove();
    if (!idx.length) { fig.hidden = true; return; }
    var rowH = 40, W = 680, L = 210, R = 640, y0 = 6, groups = [], g0 = "";
    DATA.measures.forEach(function (m, j) { if (m.group !== g0) { g0 = m.group; groups.push([m.group, []]); } groups[groups.length - 1][1].push([m, j]); });
    var H = y0 + groups.reduce(function (a, g) { return a + 34 + g[1].length * rowH; }, 0);
    var svg = svgEl("svg", { viewBox: "0 0 " + W + " " + H, class: "range", focusable: "false" }), y = y0;
    groups.forEach(function (gr) {
      var h = svgEl("text", { x: 0, y: y + 22, class: "grp" }, svg); h.textContent = cGroup(gr[0]); y += 34;
      gr[1].forEach(function (mj) {
        var m = mj[0], j = mj[1], cy = y + rowH / 2, g = svgEl("g", {}, svg);
        var vals = idx.map(function (i) { var c = DATA.codes[i][j]; return (c === "0" || c === "1") ? DATA.values[i][j] : null; });
        var mx = Math.max.apply(null, vals.concat([m.national_median || 0]).map(function (x) { return x || 0; })) * 1.1 || 1;
        var X = function (x) { return L + (R - L) * Math.max(0, x) / mx; };
        svgEl("title", {}, g).textContent = cShort(m) + ": " + idx.map(function (i, n) { return DATA.names[i][0] + " " + (vals[n] == null ? tr("not shown", "no se muestra") : f1(vals[n], m.unit)); }).join("; ") + tr("; national median ", "; mediana nacional ") + f1(m.national_median, m.unit);
        var t = svgEl("text", { x: 0, y: cy + 4.5, class: "lab" }, g); t.textContent = cShort(m);
        svgEl("line", { x1: L, x2: R, y1: cy, y2: cy, class: "track" }, g);
        if (m.national_median != null) svgEl("circle", { cx: X(m.national_median), cy: cy, r: 4.5, class: "nat" }, g);
        vals.forEach(function (v, n) { if (v != null) mark(g, SHAPES[n], X(v), cy, 6, SERIES[n]); });
        y += rowH;
      });
    });
    body.appendChild(svg);
    body.insertAdjacentHTML("beforebegin", '<ul class="chart-key">' + idx.map(function (i, n) {
      return '<li><svg viewBox="-8 -8 16 16" width="14" height="14" aria-hidden="true">' + (function () { var tmp = document.createElementNS(SVGNS, "g"); mark(tmp, SHAPES[n], 0, 0, 5.5, SERIES[n]); return tmp.innerHTML; })() + '</svg>' + esc(DATA.names[i][0]) + '</li>';
    }).join("") + '<li><span class="k-nat"></span>' + tr("National median", "Mediana nacional") + '</li></ul>');
    fig.hidden = false;
  }

  /* ------------------------------------------------------------ compare */
  var C_ES = {}, C_GROUP_ES = {"Who is served": "Quiénes reciben servicios", "Where students learn": "Dónde aprenden los estudiantes", "Leaving school": "Al salir de la escuela",
    "Discipline and safety": "Disciplina y seguridad", "Funding": "Fondos", "Community": "Comunidad"};
  function cShort(m) { return ES ? (C_ES[m.key] || m.short) : m.short; }
  function cGroup(g) { return ES ? (C_GROUP_ES[g] || g) : g; }
  function initCompare() {
    var form = document.getElementById("c-form"); if (!form) return;
    var q = document.getElementById("c-q"), res = document.getElementById("c-results"), chosenEl = document.getElementById("c-chosen");
    var wrap = document.getElementById("c-wrap"), table = document.getElementById("c-table"), status = document.getElementById("c-status");
    var chosen = [];
    function save() { history.replaceState(null, "", chosen.length ? "?ids=" + chosen.join(",") : location.pathname); }
    function add(id) {
      if (chosen.indexOf(id) >= 0) { status.textContent = DATA.names[INDEX[id]][0] + tr(" is already chosen.", " ya está elegido."); return; }
      if (chosen.length >= 4) { status.textContent = tr("You can compare up to four districts. Remove one first.", "Puede comparar hasta cuatro distritos. Quite uno primero."); return; }
      chosen.push(id); save(); draw(); res.innerHTML = "";
      status.textContent = DATA.names[INDEX[id]][0] + tr(" added. ", " agregado. ") + chosen.length + tr(" of 4 chosen.", " de 4 elegidos.");
      q.value = ""; q.focus();
    }
    function remove(id) {
      chosen = chosen.filter(function (x) { return x !== id; }); save(); draw();
      status.textContent = DATA.names[INDEX[id]][0] + tr(" removed. ", " quitado. ") + chosen.length + tr(" chosen.", " elegidos.");
    }
    function draw() {
      chosenEl.innerHTML = chosen.map(function (id) {
        var i = INDEX[id];
        return "<li><a href=\"" + BASE + tr("district/", "es/distrito/") + id + "/\">" + esc(DATA.names[i][0]) + "</a> <span class=\"sub\">" + esc(place(i)) + "</span> " +
          "<button type=\"button\" class=\"link\" data-remove=\"" + id + "\" aria-label=\"" + tr("Remove ", "Quitar ") + esc(DATA.names[i][0]) + "\">" + tr("Remove", "Quitar") + "</button></li>";
      }).join("") || "<li class=\"sub\">" + tr("None yet.", "Ninguno todavía.") + "</li>";
      Array.prototype.forEach.call(chosenEl.querySelectorAll("[data-remove]"), function (b) { b.addEventListener("click", function () { remove(b.getAttribute("data-remove")); }); });
      if (!chosen.length) { wrap.hidden = true; compareChart([]); return; }
      var idx = chosen.map(function (id) { return INDEX[id]; });
      compareChart(idx);
      table.tHead.innerHTML = "<tr><th scope=\"col\">" + tr("Measure", "Medida") + "</th>" + idx.map(function (i) { return "<th scope=\"col\">" + esc(DATA.names[i][0]) + "<span class=\"sub\"> " + esc(stName(DATA.names[i][1])) + "</span></th>"; }).join("") + "<th scope=\"col\">" + tr("National median", "Mediana nacional") + "</th></tr>";
      var rows = "<tr><th scope=\"row\">" + tr("Students enrolled", "Estudiantes inscritos") + "</th>" + idx.map(function (i) { return "<td>" + (DATA.enrollment[i] != null ? DATA.enrollment[i].toLocaleString("en-US") : tr("Not reported", "No se informó")) + "</td>"; }).join("") + "<td>—</td></tr>";
      var group = "";
      DATA.measures.forEach(function (m) {
        if (m.group !== group) { group = m.group; rows += "<tr class=\"group\"><th scope=\"rowgroup\" colspan=\"" + (idx.length + 2) + "\">" + esc(cGroup(group)) + "</th></tr>"; }
        rows += "<tr><th scope=\"row\">" + esc(ES ? cShort(m) : m.label) + "</th>" + idx.map(function (i) { return "<td>" + esc(cellText(i, m)) + "</td>"; }).join("") +
          "<td>" + (m.national_median != null ? fmt(m.national_median, m.unit) : "—") + "</td></tr>";
      });
      table.tBodies[0].innerHTML = rows;
      document.getElementById("c-caption").textContent = tr("Side-by-side figures for ", "Cifras lado a lado de ") + idx.map(function (i) { return DATA.names[i][0]; }).join(", ") + tr(". Rates per 100 students in each group unless shown in dollars.", ". Tasas por cada 100 estudiantes de cada grupo, salvo las cifras en dólares.");
      wrap.hidden = false;
    }
    (ES ? fetch(BASE + "data/measures_es.json").then(function (r) { return r.json(); }).then(function (ms) { ms.forEach(function (x) { C_ES[x.key] = x.short; }); }) : Promise.resolve()).then(load).then(function () {
      var p = new URLSearchParams(location.search);
      (p.get("ids") || "").split(",").forEach(function (id) { if (id in INDEX && chosen.length < 4 && chosen.indexOf(id) < 0) chosen.push(id); });
      draw();
      if (chosen.length) status.textContent = ES ? (chosen.length + (chosen.length > 1 ? " distritos elegidos." : " distrito elegido.") + (chosen.length < 4 ? " Puede agregar hasta " + (4 - chosen.length) + " más." : " Es el máximo que puede comparar a la vez.")) : (chosen.length + " district" + (chosen.length > 1 ? "s" : "") + " chosen." + (chosen.length < 4 ? " You can add up to " + (4 - chosen.length) + " more." : " That is the most you can compare at once."));
    });
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var text = q.value.trim(); if (!text) return;
      load().then(function () {
        var render = function (items, title) {
          if (!items.length) { res.innerHTML = "<p>" + tr("No district matched. Try another name or ZIP code.", "Ningún distrito coincide. Pruebe otro nombre o código postal.") + "</p>"; return; }
          res.innerHTML = "<h3>" + esc(title) + "</h3><ul class=\"pick\">" + items.slice(0, 15).map(function (i) {
            return "<li><button type=\"button\" data-add=\"" + DATA.ids[i] + "\">" + tr("Add ", "Agregar ") + esc(DATA.names[i][0]) + "</button> <span class=\"sub\">" + esc(place(i)) + "</span></li>";
          }).join("") + "</ul>";
          Array.prototype.forEach.call(res.querySelectorAll("[data-add]"), function (b) { b.addEventListener("click", function () { add(b.getAttribute("data-add")); }); });
          var first = res.querySelector("button"); if (first) first.focus();
        };
        if (/^\d{5}$/.test(text)) {
          fetch(BASE + "data/zip/" + text.slice(0, 2) + ".json").then(function (r) { return r.ok ? r.json() : {}; }).then(function (z) {
            render((z[text] || []).filter(function (x) { return x[0] in INDEX; }).map(function (x) { return INDEX[x[0]]; }), tr("Districts serving ZIP code ", "Distritos que atienden el código postal ") + text);
          });
        } else {
          var words = norm(text).split(" "), hits = [];
          for (var i = 0; i < DATA.ids.length; i++) {
            var hay = norm(DATA.names[i][0] + " " + DATA.names[i][2] + " " + DATA.names[i][1]);
            if (words.every(function (w) { return hay.indexOf(w) >= 0; })) hits.push(i);
          }
          hits.sort(function (a, b) { return (DATA.enrollment[b] || 0) - (DATA.enrollment[a] || 0); });
          render(hits, hits.length + tr(" matched", " coinciden") + (hits.length > 15 ? tr("; showing the 15 largest", "; se muestran los 15 más grandes") : ""));
        }
      });
    });
  }

  // Shared with the report assistant (report.js), so reports draw the same charts as the site.
  window.ATLAS = { BASE: BASE, ES: ES, tr: tr, esc: esc, load: load, data: function () { return DATA; }, index: function () { return INDEX; },
    expandCD: expandCD, rangeChart: rangeChart, partsBar: partsBar, catsChart: catsChart, trendChart: trendChart, groupTable: groupTable, yearLabel: yearLabel, svgEl: svgEl };


  // Wide screens: an "On this page" list of the page's sections in the empty right-hand column,
  // marking the section being read. Built from the h2 headings, so the page itself carries no extra text.
  function initOnPage() {
    var main = document.getElementById("main"); if (!main || main.querySelector("nav.onpage, nav.toc, .toc")) return;
    var hs = Array.prototype.filter.call(main.querySelectorAll(":scope > section > h2[id], :scope > article > section > h2[id]"), function (h) { return h.offsetParent !== null; });
    if (hs.length < 4) { document.documentElement.classList.remove("op-pre"); return; }
    var nav = document.createElement("nav");
    nav.className = "onpage"; nav.setAttribute("aria-label", ES ? "En esta página" : "On this page");
    var items = hs.map(function (h) { return '<li><a href="#' + h.id + '">' + esc(h.textContent) + "</a></li>"; }).join("");
    // Wide screens: a list beside the text. Phones and tablets: a small "Jump to a section" menu under the title.
    nav.innerHTML = '<div class="onpage-in"><p class="onpage-h" aria-hidden="true">' + (ES ? "En esta página" : "On this page") + "</p><ul>" + items + "</ul></div>" +
      '<details class="onpage-fold"><summary>' + (ES ? "Ir a una sección" : "Jump to a section") + "</summary><ul>" + items + "</ul></details>";
    var fold = nav.querySelector(".onpage-fold");
    fold.addEventListener("click", function (e) { if (e.target.tagName === "A") fold.open = false; });
    var lede = main.querySelector(":scope > .lede"), ex = lede && lede.nextElementSibling;
    var after = main.querySelector(":scope > .page-tools") || main.querySelector(":scope > article > .byline") ||
      (lede ? (ex && ex.classList.contains("explainers") ? ex : lede) : null) || main.querySelector(":scope > h1");
    if (after) after.parentNode.insertBefore(nav, after.nextSibling); else main.insertBefore(nav, main.firstChild);
    document.documentElement.classList.add("has-onpage");
    var links = nav.querySelectorAll(".onpage-in a"), current = null, ticking = false;
    function mark() {
      ticking = false;
      var line = window.innerHeight * 0.3, id = hs[0].id;
      hs.forEach(function (h) { if (h.getBoundingClientRect().top <= line) id = h.id; });
      if (id === current) return; current = id;
      Array.prototype.forEach.call(links, function (a) {
        if (a.getAttribute("href") === "#" + id) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
      });
    }
    window.addEventListener("scroll", function () { if (!ticking) { ticking = true; requestAnimationFrame(mark); } }, { passive: true });
    mark();
  }

  // Long lists of districts: a filter box that hides rows that do not match, and says how many remain.
  function initFilters() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-filter-for]"), function (box) {
      var t = document.getElementById(box.getAttribute("data-filter-for")); if (!t) return;
      var input = box.querySelector("input"), out = box.querySelector("output"), rows = t.tBodies[0].rows;
      input.addEventListener("input", function () {
        var q = input.value.trim().toLowerCase(), n = 0;
        Array.prototype.forEach.call(rows, function (r) { var hit = !q || r.cells[0].textContent.toLowerCase().indexOf(q) >= 0 || (r.cells[1] && r.cells[1].textContent.toLowerCase().indexOf(q) >= 0); r.hidden = !hit; if (hit) n++; });
        out.textContent = q ? (ES ? n + " de " + rows.length + " distritos" : n + " of " + rows.length + " districts") : "";
      });
    });
  }

  // Phones: the site menu folds behind one button so the page starts with its content.
  // Without scripts, or on wider screens, the full list shows as before.
  function initMenu() {
    var nav = document.querySelector("header.site nav"), ul = nav && nav.querySelector("ul"); if (!ul || nav.querySelector(".menu-btn")) return;
    ul.id = ul.id || "site-menu";
    var b = document.createElement("button");
    b.type = "button"; b.className = "menu-btn"; b.setAttribute("aria-expanded", "false"); b.setAttribute("aria-controls", ul.id);
    b.textContent = ES ? "Menú" : "Menu";
    nav.insertBefore(b, ul);
    nav.classList.add("can-fold");
    b.addEventListener("click", function () {
      var open = b.getAttribute("aria-expanded") === "true";
      b.setAttribute("aria-expanded", open ? "false" : "true");
      nav.classList.toggle("open", !open);
      if (!open) { var a = ul.querySelector("a"); if (a) a.focus(); }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && b.getAttribute("aria-expanded") === "true") { b.click(); b.focus(); }
    });
  }
  // "Embed this district" box, built from a small placeholder on each district page.
  function initEmbed() {
    var el = document.querySelector("[data-embed]"); if (!el) return;
    var id = el.getAttribute("data-embed"), name = el.getAttribute("data-name") || "";
    // the embed card is on the English site, also for Spanish pages (es.atlas.sumanrath.org)
    var origin = location.origin.indexOf("localhost") >= 0 ? "https://atlas.sumanrath.org" : location.origin.replace("//es.", "//");
    var src = origin + BASE + "embed/?id=" + id + (ES ? "&lang=es" : "");
    var title = ES ? "Datos de educación especial de " + name + ", IDEA Atlas" : "Special education data for " + name + ", IDEA Atlas";
    var code = '<iframe src="' + src + '" title="' + esc(title) + '" width="100%" height="430" style="border:0;max-width:480px" loading="lazy"></iframe>';
    el.innerHTML = '<details class="embed"><summary>' + tr("Embed this district on your website", "Insertar este distrito en su sitio web") + '</summary><p>' +
      tr("Copy this code into your website or blog to show a card with four key figures for this district and a link back to this page.",
         "Copie este código y péguelo en su sitio web o blog para mostrar una tarjeta con cuatro cifras clave de este distrito y un enlace a esta página.") +
      '</p><label for="emb-code">' + tr("Embed code", "Código para insertar") + '</label><textarea id="emb-code" readonly rows="4"></textarea></details>';
    el.querySelector("textarea").value = code;
  }
  // Text that is the same on every district page is stored once (data/shared_*.json) and filled in here.
  function initShared() {
    var slots = document.querySelectorAll("[data-shared]"); if (!slots.length) return;
    fetch(BASE + "data/shared_" + (ES ? "es" : "en") + ".json").then(function (r) { return r.json(); }).then(function (t) {
      Array.prototype.forEach.call(slots, function (el) { var k = el.getAttribute("data-shared"); if (t[k]) el.outerHTML = t[k]; });
      initAsk();
    }).catch(function () {});
  }
  /* ------------------------------------------------------------ ask a question
     Answers typed questions from the atlas's own figures and guides. No outside service and no guessing:
     every number shown comes from values.json, and every guide link from guides_<lang>.json. */
  var QA = {
    // measure key: [English phrases, Spanish phrases] (written without accents; text is normalized first)
    topics: {
      id_rate: [["iep", "ieps", "special education", "special ed", "sped", "students with disabilities", "kids with disabilities", "children with disabilities", "with a disability", "disability", "disabilities", "identified", "eligible", "served", "receive services", "get services", "getting services", "students getting services", "special education rate", "disability rate", "kids in special ed", "in special ed", "share of students with disabilities", "special needs", "special needs kids", "ieps", "iep rate", "iep students", "students on ieps", "child count"],
                ["iep", "educacion especial", "estudiantes con discapacidad", "estudiantes con discapacidades", "ninos con discapacidad", "ninos con discapacidades", "discapacidad", "discapacidades", "reciben servicios", "necesidades especiales", "estudiantes con iep", "ninos con iep", "special ed", "sped"]],
      pct_504: [["504", "504s", "section 504", "504 plan", "504 plans", "on 504 plans", "a 504"], ["504", "plan 504", "planes 504", "seccion 504"]],
      env_80plus: [["general class", "general classes", "general education", "general ed", "gen ed", "regular class", "regular classroom", "regular classes", "inclusion", "included", "inclusive", "mainstream", "mainstreamed", "mainstreaming", "least restrictive", "least restrictive environment", "lre", "with other kids", "with peers", "with classmates", "regular classroom", "regular classrooms", "general ed classes", "gen ed classes", "time in general ed", "general education classes", "inclusion rate", "how inclusive", "inclusive is"],
                   ["clase general", "clases generales", "educacion general", "aula regular", "aulas regulares", "clase regular", "inclusion", "incluidos", "inclusiva", "ambiente menos restrictivo", "con otros ninos", "con sus companeros", "salon regular"]],
      env_lt40: [["less than 40", "under 40", "self contained", "self-contained", "separate class", "separate classes", "separate classroom", "separate classrooms", "resource room", "resource rooms", "pulled out", "pull out", "self contained classes", "self contained classrooms", "pulled out most of the day"],
                 ["menos del 40", "menos de 40", "clase separada", "clases separadas", "aula separada", "aulas separadas", "salon separado", "salones separados"]],
      env_separate: [["separate school", "separate schools", "separate setting", "separate settings", "residential", "residential placements", "residential placement", "homebound", "hospital", "special school", "special schools", "out of district", "out-of-district", "out of district placements", "placement", "private placement", "private placements"],
                     ["escuela separada", "escuelas separadas", "entorno separado", "lugares separados", "residencial", "en casa", "hospital", "escuela especial", "escuelas especiales", "ubicacion"]],
      grad_regular: [["graduate", "graduates", "graduation", "graduated", "graduating", "diploma", "diplomas", "finish high school", "finish school", "complete high school", "grad rate", "graduation rate", "graduation rates", "how many graduate"],
                     ["graduacion", "graduan", "graduarse", "se graduan", "graduados", "diploma", "diplomas", "terminan la secundaria", "terminar la escuela", "tasa de graduacion"]],
      dropout: [["drop out", "dropout", "dropouts", "dropped out", "dropping out", "drop-out", "drop outs", "dropout rate", "leave school", "left school", "quit school", "quit school", "who quit school", "students who quit"],
                ["abandono", "abandonan", "abandonaron", "abandono escolar", "dejan la escuela", "desercion", "desertan", "abandonan la escuela", "dejar la escuela"]],
      oos_idea: [["suspension", "suspensions", "suspended", "suspend", "out of school suspension", "out of school suspensions", "oss", "sent home", "send home", "kicked out", "suspension rate", "suspension rates", "get suspended", "gets suspended"],
                 ["suspension", "suspensiones", "suspendido", "suspendidos", "suspendida", "suspendidas", "suspenden", "mandan a casa", "enviado a casa"]],
      expulsion_idea: [["expel", "expels", "expelled", "expulsion", "expulsions", "expelling"], ["expulsion", "expulsiones", "expulsado", "expulsados", "expulsan"]],
      restraint_physical_idea: [["restraint", "restraints", "restrained", "restrain", "held down", "physical restraint", "physical restraints", "physically restrained", "being restrained", "restraining", "restrains", "prone restraint"],
                                ["restriccion fisica", "sujecion", "sujetado", "sujetados", "sujetada", "inmovilizado", "inmovilizados", "inmovilizacion", "inmovilizacion fisica", "restriccion"]],
      restraint_mechanical_idea: [["mechanical restraint", "mechanically restrained", "straps", "strapped"], ["restriccion mecanica", "amarrado", "correas"]],
      seclusion_idea: [["seclusion", "secluded", "isolation", "isolated", "quiet room", "isolation room", "isolation rooms", "seclusion room", "seclusion rooms", "locked in a room", "time out room", "timeout room", "time out rooms", "calm down room", "calming room", "padded room"],
                       ["aislamiento", "aislado", "aislados", "aislada", "reclusion", "cuarto de aislamiento", "cuartos de aislamiento", "encerrado", "encerrada"]],
      referral_idea: [["police", "law enforcement", "referral", "referrals", "referred", "cops", "school resource officer", "school resource officers", "sro", "sros", "school police", "police referrals", "referrals to law enforcement", "called the police", "call the police"],
                      ["policia", "remitido", "remitidos", "remision", "remisiones", "agentes de la ley", "policia escolar", "remisiones a la policia"]],
      arrest_idea: [["arrest", "arrests", "arrested", "school arrests", "school related arrests", "school-related arrests", "handcuffed"], ["arresto", "arrestos", "arrestado", "arrestados", "detenido", "detenidos"]],
      spend_per_pupil: [["spending", "spend", "spends", "money", "funding", "funded", "budget", "cost", "costs", "dollars", "per pupil", "how much money", "per pupil spending", "spending per student", "spend per student", "expenditure", "expenditures", "per student spending", "how much they spend", "how much money they spend", "how much do they spend"],
                        ["gasto", "gastos", "gasta", "gastan", "dinero", "fondos", "financiamiento", "presupuesto", "costo", "dolares", "por estudiante", "cuanto dinero", "cuanto gastan", "gasto por estudiante"]],
      idea_federal_per_student: [["federal money", "federal funds", "federal funding", "idea money", "idea funds", "idea funding", "federal idea", "federal idea money", "federal special education funding", "part b funds", "part b money", "idea grant", "idea part b"],
                                 ["fondos federales", "dinero federal", "fondos de idea", "dinero de idea", "financiamiento federal"]],
      child_poverty: [["poverty", "poor", "low income", "low-income", "income", "poverty rate", "child poverty", "low income kids", "low income families", "kids in poverty", "children in poverty"], ["pobreza", "pobres", "bajos ingresos", "ingresos", "pobreza infantil", "ninos pobres", "ninos de bajos ingresos"]]
    },
    // Common nicknames and abbreviations for large districts: phrase -> [state, exact district name]
    aliases: [
      [["nyc", "new york city", "nyc doe", "nycdoe", "nyc public schools", "ciudad de nueva york"], "NY", "New York City Public Schools"],
      [["lausd", "la unified", "los angeles unified", "los angeles schools"], "CA", "Los Angeles Unified"],
      [["dcps", "dc public schools", "washington dc", "dc schools", "d c public schools", "washington d c"], "DC", "District of Columbia Public Schools"],
      [["philly", "philadelphia", "filadelfia", "school district of philadelphia"], "PA", "Philadelphia City SD"],
      [["las vegas", "vegas", "clark county school district"], "NV", "Clark County"],
      [["miami", "miami dade", "mdcps", "dade county"], "FL", "Miami-Dade"],
      [["denver", "denver public schools"], "CO", "School District No. 1 in the county of Denver and State of C"],
      [["hisd"], "TX", "Houston ISD"], [["disd"], "TX", "Dallas ISD"], [["aisd", "austin"], "TX", "Austin ISD"],
      [["sfusd", "san francisco"], "CA", "San Francisco Unified"], [["sdusd", "san diego"], "CA", "San Diego Unified"],
      [["jcps", "louisville"], "KY", "Jefferson County"], [["cms", "charlotte"], "NC", "Charlotte-Mecklenburg Schools"],
      [["mcps", "montgomery county md", "montgomery county maryland"], "MD", "Montgomery County Public Schools"],
      [["pgcps", "prince george s", "prince georges", "prince george s county"], "MD", "Prince George's County Public Schools"],
      [["fcps"], "VA", "Fairfax County Public Schools"], [["detroit", "dpscd"], "MI", "Detroit Public Schools Community District"],
      [["seattle", "seattle public schools"], "WA", "Seattle School District No. 1"], [["atlanta public schools", "aps atlanta"], "GA", "Atlanta Public Schools"],
      [["boston public schools", "bps boston"], "MA", "Boston"], [["memphis", "mscs"], "TN", "Memphis-Shelby County Schools"],
      [["nashville", "metro nashville", "mnps"], "TN", "Davidson County"], [["orlando", "ocps"], "FL", "Orange"], [["tampa"], "FL", "Hillsborough"],
      [["jacksonville", "duval county"], "FL", "Duval"], [["fort lauderdale", "broward county"], "FL", "Broward"], [["baltimore city"], "MD", "Baltimore City Public Schools"],
      [["albuquerque", "aps albuquerque"], "NM", "Albuquerque"], [["milwaukee", "mps milwaukee"], "WI", "Milwaukee School District"], [["honolulu", "hawaii doe"], "HI", "Hawaii Department of Education"],
      [["puerto rico department of education", "departamento de educacion de puerto rico"], "PR", "Puerto Rico Department of Education"]
    ],
    enrollWords: [["how big", "how large", "enrollment", "enrolled", "total students", "students attend", "kids attend", "how many students", "how many kids", "how many children", "size of", "number of students", "student population", "total students", "how big is it", "how many pupils", "total enrollment", "student count", "how many students are there", "how many students attend"],
                  ["cuantos estudiantes", "cuantos alumnos", "cuantos ninos", "matricula", "inscritos", "tamano", "que tan grande", "que tan grande es", "numero de estudiantes", "poblacion estudiantil", "cuantos estudiantes hay"]],
    catWords: [["autism", "autistic", "dyslexia", "adhd", "add", "speech", "language impairment", "learning disability", "learning disabilities", "specific learning", "emotional disturbance", "emotional", "behavioral disorder",
                "intellectual disability", "intellectual disabilities", "hearing", "deaf", "vision", "blind", "down syndrome", "developmental delay", "other health impairment", "ohi", "traumatic brain injury", "orthopedic", "multiple disabilities", "category", "categories", "type of disability", "types of disabilities", "kinds of disabilities"],
               ["autismo", "autista", "dislexia", "tdah", "habla", "lenguaje", "discapacidad de aprendizaje", "discapacidades de aprendizaje", "emocional", "discapacidad intelectual", "sordo", "sordera", "audicion", "vision", "ciego", "sindrome de down", "retraso del desarrollo", "categoria", "categorias", "tipo de discapacidad", "tipos de discapacidad"]],
    unsupported: [["test score", "test scores", "reading scores", "math scores", "state test", "proficiency", "teacher", "teachers", "staff", "staffing", "class size", "ratio", "aide ratio", "wait list", "waitlist", "wait time", "bus", "busing", "transportation",
                   "therapy hours", "voucher", "vouchers", "private school", "private school tuition", "tuition", "bullying", "bullied", "attendance", "absent", "absenteeism", "chronic absenteeism", "chronic absence", "ranking", "rating of schools", "school ratings", "school rating", "great schools", "greatschools", "reviews", "lunch", "lunch menu", "covid",
                   "teacher salaries", "teacher salary", "teacher pay", "how many teachers", "teacher shortage", "start time", "school start time", "bell schedule", "graduation date", "graduation ceremony", "prom", "sports", "school calendar", "snow day", "snow days", "sat scores", "act scores", "college admissions", "dress code", "uniforms", "after school", "daycare", "homework", "report card", "grades"],
                  ["calificaciones de examenes", "examen estatal", "maestros", "maestro", "personal", "tamano de la clase", "lista de espera", "autobus", "transporte", "transporte escolar", "horas de terapia", "escuela privada", "colegiatura", "acoso escolar", "bullying", "asistencia", "ausencias", "resenas", "almuerzo", "menu del almuerzo", "salario de maestros", "salarios", "calendario escolar", "horario de entrada", "fecha de graduacion", "uniformes", "tareas", "boleta de calificaciones"]],
    intents: {
      greet: [["hi", "hello", "hey", "good morning", "good afternoon", "good evening"], ["hola", "buenos dias", "buenas tardes", "buenas noches", "buenas"]],
      thanks: [["thank you", "thanks", "thank u", "thx", "great thanks", "awesome", "ok", "okay", "cool", "got it", "great", "perfect"], ["gracias", "muchas gracias", "mil gracias", "vale", "entendido", "perfecto", "listo"]],
      help: [["help", "what can you do", "what can i ask", "how does this work", "how do i use", "how to use", "what is this", "instructions", "examples"], ["ayuda", "que puede hacer", "que puedo preguntar", "como funciona", "como se usa", "que es esto", "instrucciones", "ejemplos"]],
      about: [["where does the data come from", "where is the data from", "data source", "data sources", "sources", "source", "accurate", "accuracy", "reliable", "trust", "how often", "updated", "update", "methodology", "methods", "how is it calculated", "how are the figures"],
              ["de donde vienen los datos", "fuente", "fuentes", "exactos", "confiable", "confiables", "con que frecuencia", "actualiza", "actualizan", "metodologia", "metodos", "como se calcula"]],
      error: [["wrong", "error", "mistake", "incorrect", "not right", "inaccurate", "doesn t match", "does not match", "outdated"], ["equivocado", "equivocada", "error", "incorrecto", "incorrecta", "no coincide", "desactualizado"]],
      download: [["download", "csv", "excel", "spreadsheet", "raw data", "data file", "dataset", "api"], ["descargar", "descarga", "hoja de calculo", "archivo de datos", "datos en bruto"]],
      report: [["make a report", "report", "print", "pdf", "printable", "handout", "one pager"], ["informe", "reporte", "imprimir", "pdf", "para imprimir"]],
      history: [["history", "1975", "since 1975", "over the years", "decades", "historical", "long term"], ["historia", "desde 1975", "a lo largo de los anos", "decadas", "historico"]],
      embed: [["embed", "widget", "put on my website", "on my website", "my website", "my site", "my blog", "iframe"], ["insertar", "incrustar", "en mi sitio web", "mi pagina web", "mi blog"]],
      contact: [["contact", "contact you", "email you", "reach you", "talk to someone", "talk to a person", "get in touch", "phone number"], ["contacto", "contactar", "escribirle", "hablar con alguien", "comunicarme"]],
      who: [["who made", "who built", "who created", "who runs", "who are you", "who is behind", "author"], ["quien hizo", "quien creo", "quien esta detras", "autor", "quien es usted"]],
      compare: [["compare", "comparison", "side by side", "versus", "vs"], ["comparar", "comparacion", "lado a lado"]],
      spanish: [["in spanish", "espanol", "spanish version"], ["en ingles", "english", "version en ingles"]]
    },
    groups: {
      suspension: ["oos_idea", "oos_nodis", "oos_504"],
      discipline: ["oos_idea", "oos_nodis", "expulsion_idea", "restraint_physical_idea", "seclusion_idea", "referral_idea", "arrest_idea"],
      settings: ["env_80plus", "env_lt40", "env_separate"],
      leaving: ["grad_regular", "dropout"],
      money: ["spend_per_pupil", "idea_federal_per_student"],
      restraint: ["restraint_physical_idea", "restraint_mechanical_idea", "seclusion_idea"],
      overview: ["id_rate", "env_80plus", "grad_regular", "oos_idea", "spend_per_pupil"]
    },
    groupWords: {
      discipline: [["discipline", "disciplined", "behavior", "behaviour", "punishment", "punished", "safety"], ["disciplina", "conducta", "comportamiento", "castigo", "castigos", "seguridad"]],
      settings: [["where students learn", "where do students learn", "settings", "setting", "classroom", "classrooms", "placements", "environment", "environments"], ["donde aprenden", "ambientes", "ambiente", "entornos", "aulas"]],
      leaving: [["leaving school", "leave high school", "outcomes", "after high school"], ["salida de la escuela", "resultados"]],
      money: [["funding", "money", "finance", "finances"], ["fondos", "dinero", "finanzas"]],
      restraint: [["restraint and seclusion", "restraint or seclusion"], ["restriccion y aislamiento", "sujecion y aislamiento"]],
      overview: [["overview", "summary", "tell me about", "about", "profile", "everything", "all the data", "how is", "how does", "how are"], ["resumen", "informacion", "hableme de", "sobre", "perfil", "todo", "como esta", "como va"]]
    },
    sentence: {
      id_rate: ["{v} of every 100 students had an IEP", "{v} de cada 100 estudiantes tenían un IEP"],
      pct_504: ["{v} of every 100 students had a Section 504 plan", "{v} de cada 100 estudiantes tenían un plan 504"],
      env_80plus: ["{v} of every 100 students with IEPs spent 80% or more of the day in a general class", "{v} de cada 100 estudiantes con IEP pasaron el 80% o más del día en una clase general"],
      env_lt40: ["{v} of every 100 students with IEPs spent less than 40% of the day in a general class", "{v} de cada 100 estudiantes con IEP pasaron menos del 40% del día en una clase general"],
      env_separate: ["{v} of every 100 students with IEPs learned in a separate school, a residential facility, or at home or in a hospital", "{v} de cada 100 estudiantes con IEP aprendieron en una escuela separada, un centro residencial, o en casa o en un hospital"],
      grad_regular: ["{v} of every 100 students with IEPs who left school graduated with a regular diploma", "{v} de cada 100 estudiantes con IEP que dejaron la escuela se graduaron con un diploma regular"],
      dropout: ["{v} of every 100 students with IEPs who left school dropped out", "{v} de cada 100 estudiantes con IEP que dejaron la escuela la abandonaron"],
      oos_idea: ["{v} of every 100 students with IEPs received at least one out-of-school suspension", "{v} de cada 100 estudiantes con IEP recibieron al menos una suspensión fuera de la escuela"],
      oos_nodis: ["{v} of every 100 students without disabilities received at least one out-of-school suspension", "{v} de cada 100 estudiantes sin discapacidades recibieron al menos una suspensión fuera de la escuela"],
      oos_504: ["{v} of every 100 students with Section 504 plans received at least one out-of-school suspension", "{v} de cada 100 estudiantes con planes 504 recibieron al menos una suspensión fuera de la escuela"],
      expulsion_idea: ["{v} of every 100 students with IEPs were expelled", "{v} de cada 100 estudiantes con IEP fueron expulsados"],
      restraint_physical_idea: ["{v} of every 100 students with IEPs were physically restrained", "{v} de cada 100 estudiantes con IEP fueron sujetados físicamente"],
      restraint_mechanical_idea: ["{v} of every 100 students with IEPs were mechanically restrained", "{v} de cada 100 estudiantes con IEP fueron sujetados con un dispositivo"],
      seclusion_idea: ["{v} of every 100 students with IEPs were secluded", "{v} de cada 100 estudiantes con IEP fueron aislados"],
      referral_idea: ["{v} of every 100 students with IEPs were referred to law enforcement", "{v} de cada 100 estudiantes con IEP fueron remitidos a la policía"],
      arrest_idea: ["{v} of every 100 students with IEPs had a school-related arrest", "{v} de cada 100 estudiantes con IEP fueron arrestados en relación con la escuela"],
      spend_per_pupil: ["current spending was {v} per student", "el gasto corriente fue de {v} por estudiante"],
      idea_federal_per_student: ["federal IDEA money came to {v} per student with an IEP", "los fondos federales de IDEA fueron de {v} por estudiante con IEP"],
      child_poverty: ["{v} of every 100 children ages 5 to 17 lived in poverty", "{v} de cada 100 niños de 5 a 17 años vivían en pobreza"]
    },
    // Topics shown in their own district-page sections rather than in values.json: [English phrases, Spanish phrases].
    // The answer reads the sentences from the district's page (section id in sectionOf), so it always matches the page.
    sectionWords: {
      acc: [["ap", "ap class", "ap classes", "ap course", "ap courses", "ap exam", "ap exams", "advanced placement", "advanced placement courses", "gifted", "gifted and talented", "gifted program", "gifted programs",
             "gifted classes", "talented", "gate program", "gt program", "twice exceptional", "dual enrollment", "dual enrolment", "dual credit", "college credit", "college courses in high school", "calculus", "calc",
             "advanced courses", "advanced classes", "advanced coursework", "advanced programs", "accelerated classes", "accelerated courses"],
            ["ap", "cursos ap", "clases ap", "examen ap", "examenes ap", "colocacion avanzada", "dotados", "dotado", "dotada", "superdotado", "superdotados", "superdotada", "dotados y talentosos", "talentosos",
             "programa para dotados", "programas para dotados", "gifted", "doblemente excepcional", "inscripcion dual", "doble inscripcion", "matricula dual", "creditos universitarios", "credito universitario", "calculo",
             "cursos avanzados", "clases avanzadas", "cursos acelerados"]],
      harass: [["harassment", "harassed", "harass", "disability harassment", "bullying", "bullied", "bully", "bullies", "being bullied"],
               ["acoso", "acoso escolar", "acosado", "acosada", "acosan", "hostigamiento", "intimidacion", "bullying", "le hacen bullying"]],
      staff: [["counselor", "counselors", "school counselor", "school counselors", "guidance counselor", "guidance counselors", "psychologist", "psychologists", "school psychologist", "school psychologists",
               "social worker", "social workers", "school social worker", "school social workers", "nurse", "nurses", "school nurse", "school nurses", "support staff",
               "special education teachers", "special ed teachers", "sped teachers", "certified special education teachers"],
              ["consejero", "consejeros", "consejera", "consejeras", "consejeros escolares", "orientador", "orientadores", "psicologo", "psicologos", "psicologa", "psicologo escolar", "psicologos escolares",
               "trabajador social", "trabajadores sociales", "trabajadora social", "enfermera", "enfermeras", "enfermero", "enfermeros", "personal de apoyo", "maestros de educacion especial"]],
      alg: [["algebra", "algebra 1", "algebra i", "algebra one", "8th grade algebra", "eighth grade algebra", "algebra in 8th grade", "algebra in middle school", "early algebra"],
            ["algebra", "algebra 1", "algebra i", "algebra en 8", "algebra en octavo"]],
      ret: [["held back", "hold back", "holding back", "kept back", "retention", "retained", "grade retention", "repeat a grade", "repeat the grade", "repeating a grade", "repeating the grade", "repeated a grade",
             "repeat grade", "corporal punishment", "paddling", "paddled"],
            ["repetir el grado", "repetir de grado", "repiten el grado", "repitio el grado", "repetir grado", "repetir el ano", "repite el ano", "repiten el ano", "castigo corporal", "castigos corporales"]]
    },
    sectionOf: {acc: "s-acc", harass: "s-sup", staff: "s-sup", alg: "s-sup", ret: "s-sup"},
    // Which part (h3) of the support section answers each topic.
    sectionPart: {harass: /harass|bull|acoso|intimid/i, staff: /staff|personal/i, alg: /lgebra/i, ret: /held back|repetir|corporal/i},
    // The program a question names comes first: [question pattern (normalized text), sentence pattern].
    sectionFocus: [[/\b(ap|advanced placement|colocacion avanzada)\b/, /\(AP\)/], [/\b(gifted|talented|dotad\w*|superdotad\w*|talentosos)\b/, /gifted|dotados/i],
                   [/\b(dual|college credit|credito universitario|creditos universitarios)\b/, /dual/i], [/\b(calc|calculus|calculo)\b/, /calculus|cálculo/i]],
    // Words in "unsupported" that these sections now answer when they appear with a section topic.
    sectionCovers: ["bullying", "bullied", "acoso escolar", "staff", "staffing", "personal", "teacher", "teachers", "maestro", "maestros"],
    sectionText: {
      "s-acc": {t: ["Advanced courses and gifted programs", "Cursos avanzados y programas para dotados"],
                about: ["Students with IEPs can take AP courses, join gifted programs, and take college courses in high school, and the IEP team can plan the supports. Each district page shows, for 2023–24, how many of every 100 students in AP courses, gifted programs, dual enrollment, and calculus have IEPs, beside how many of every 100 students at the same schools have IEPs. Name a district to see its figures, for example “AP classes in Newark, NJ”.",
                        "Los estudiantes con IEP pueden tomar cursos AP, estar en programas para dotados y tomar cursos universitarios en la secundaria, y el equipo del IEP puede planear los apoyos. Cada página de distrito muestra, para 2023–24, cuántos de cada 100 estudiantes en cursos AP, programas para dotados, inscripción dual y cálculo tienen un IEP, junto a cuántos de cada 100 estudiantes en las mismas escuelas tienen un IEP. Nombre un distrito para ver sus cifras, por ejemplo «cursos AP en Newark, NJ»."],
                none: ["The district's page has no figures on advanced courses or gifted programs for 2023–24. Its schools may not offer them, or the numbers were too small to show without risking students' privacy.",
                       "La página del distrito no tiene cifras sobre cursos avanzados ni programas para dotados para 2023–24. Puede que sus escuelas no los ofrezcan, o que los números fueran demasiado pequeños para mostrarlos sin poner en riesgo la privacidad de los estudiantes."],
                guide: ["guides/least-restrictive-environment/#advanced-courses-and-gifted-programs", "es/guias/ambiente-menos-restrictivo/#cursos-avanzados-y-programas-para-dotados"],
                gt: ["Questions to ask the IEP team about advanced courses", "Preguntas para el equipo del IEP sobre cursos avanzados"]},
      "s-sup": {t: ["Safety, support and staying on track", "Seguridad, apoyo y avance escolar"],
                about: ["Each district page shows, for 2023–24, how many students were reported as harassed or bullied because of a disability, how many school counselors, psychologists, social workers, and nurses there are per 1,000 students, how many students with IEPs took Algebra I in grades 7 and 8, and how many were held back a grade, each beside other students. Name a district to see its figures, for example “bullying in Newark, NJ”.",
                        "Cada página de distrito muestra, para 2023–24, cuántos estudiantes fueron reportados como víctimas de acoso o bullying por motivo de discapacidad, cuántos consejeros, psicólogos, trabajadores sociales y enfermeros escolares hay por cada 1,000 estudiantes, cuántos estudiantes con IEP tomaron Álgebra I en 7.º u 8.º grado y cuántos repitieron el grado, cada cifra junto a la de otros estudiantes. Nombre un distrito para ver sus cifras, por ejemplo «acoso escolar en Newark, NJ»."],
                none: ["The district's page has no figures on this for 2023–24. The schools may not have reported it, or the numbers were too small to show without risking students' privacy.",
                       "La página del distrito no tiene cifras sobre esto para 2023–24. Puede que las escuelas no lo informaran, o que los números fueran demasiado pequeños para mostrarlos sin poner en riesgo la privacidad de los estudiantes."]}
    },
    // Words that are part of many district names, so they do not identify one district on their own.
    generic: "school schools district districts dist public isd sd usd cusd ccsd esd hsd psd ps msd rsd csd cisd cud ud sch schs cons consol ind indep unified consolidated independent city county central union elementary elem high local community comm area regional township twp boro borough board education of the joint r no co inc cs charter academy and for".split(" "),
    // Names that look like schools of choice; a plain place name usually means the public district instead.
    choice: "charter academy academie preparatory prep montessori cs virtual online institute leadership collegiate steam stem".split(" "),
    stop: ("a an the in on at of for to and or vs versus compared compare comparison with how many much what whats which who is are was were does do did has have had my our their this that these those " +
           "students student kids kid children child rate rates percent percentage number numbers figure figures data show me tell about please there per than more less most least " +
           "el la los las un una unos unas en de del y o con que cual cuales cuantos cuantas cuanto como es son fue fueron tiene tienen mi mis su sus este esta estos estas por para mas menos " +
           "estudiantes estudiante ninos nino datos cifras muestreme dime sobre comparar compare entre hay").split(" "),
    definitions: {
      idea: [["what is idea", "what does idea", "idea law", "individuals with disabilities education act"], ["que es idea", "ley idea", "ley de educacion para personas con discapacidades"]],
      iep: [["what is an iep", "what s an iep", "what is iep", "what does iep", "iep mean", "individualized education program"], ["que es un iep", "que es el iep", "que significa iep", "programa de educacion individualizado"]],
      "504": [["what is a 504", "what is 504", "what s a 504", "504 mean", "504 plan mean", "difference between iep and 504", "iep vs 504", "iep or 504"], ["que es un plan 504", "que es el 504", "que significa 504", "diferencia entre iep y 504"]],
      per100: [["per 100", "what does per 100", "why per 100"], ["por cada 100", "de cada 100"]],
      median: [["median", "typical district", "what is typical"], ["mediana", "distrito tipico"]],
      settings: [["what does least restrictive", "what is lre", "what is least restrictive", "what is inclusion"], ["que es el ambiente menos restrictivo", "que es la inclusion"]],
      discipline: [["what is seclusion", "what is restraint", "what is out of school suspension", "what counts as"], ["que es el aislamiento", "que es la restriccion", "que es una suspension"]],
      status: [["why is it missing", "why missing", "missing", "is missing", "data missing", "withheld", "why no data", "no data", "why blank", "blank", "not reported", "fewer than 10", "no figure"], ["por que falta", "falta", "faltan", "retenido", "no hay datos", "no se informo", "menos de 10", "en blanco"]],
      years: [["which year", "what year", "how old", "how recent", "when is the data", "school year", "is this data current", "is the data current", "is this current", "up to date", "how current", "latest data"], ["que ano", "de que ano", "que tan reciente", "ano escolar"]],
      rating: [["state rating", "determination", "meets requirements", "needs assistance", "needs intervention"], ["calificacion del estado", "cumple los requisitos", "necesita ayuda", "necesita intervencion"]]
    },
    // Questions about something else entirely. Answered with a friendly note, never with a district's figures.
    offtopic: [["weather", "forecast", "temperature", "super bowl", "world series", "nba", "nfl", "football game", "basketball game", "game tonight", "score of the game", "sports scores",
                "pizza", "restaurant", "restaurants", "recipe", "recipes", "how do i cook", "how to cook", "cooking", "joke", "jokes", "poem", "song", "lyrics", "movie", "movies", "netflix", "play music", "listen to music",
                "stock price", "stock market", "bitcoin", "crypto", "capital of", "who is the president", "the president of", "election results", "hotel", "hotels", "flight", "flights", "airport", "traffic", "directions to",
                "what time is it", "time is it", "how old are you", "are you a robot", "are you human", "are you ai", "chatgpt", "translate", "mount everest", "how tall is",
                "my cat", "my dog", "horoscope", "lottery", "real estate", "houses for sale", "apartments for rent", "for rent", "mortgage", "buy a car", "uber", "doctor near me", "pharmacy"],
               ["clima", "tiempo hace", "pronostico", "partido", "futbol", "receta", "recetas", "cocinar", "chiste", "chistes", "poema", "cancion", "pelicula", "peliculas", "musica", "pon musica",
                "precio del dolar", "dolar", "capital de", "presidente", "elecciones", "hotel", "hoteles", "vuelo", "vuelos", "aeropuerto", "trafico", "que hora es", "cuantos anos tienes",
                "eres un robot", "mi perro", "mi gato", "horoscopo", "loteria", "casas en venta", "apartamento", "renta", "hipoteca", "carro", "doctor cerca", "farmacia"]],
    // Everyday words that carry no place or topic, so they never count against a district name.
    filler: ("i im i m me my we us our you your u please pls plz thanks thank hi hello hey look looking like want wanted know need find see give get got can could would should " +
             "info information stats statistics stat numbers number details detail profile doing do does going go goes live lives living moving move moved data figures report " +
             "special education ed sped school schools district districts kids kid children child students student public here there just also really very much many now today this these " +
             "yo mi mis nosotros usted tu quiero quisiera saber necesito busco buscar ver dar dame informacion estadisticas numeros detalles perfil vivo vivimos mudarnos hijos hijo hija " +
             "escuela escuelas distrito distritos ninos nino estudiantes datos aqui aca este esta").split(" "),
    glossAlias: [[["mdr", "manifestation determination review", "manifestation review", "manifestation hearing", "junta de manifestacion", "manifestacion"], "manifestation determination", "determinacion de manifestacion"],
                 [["pwn", "written notice", "notice", "notificacion previa por escrito", "notificacion previa", "aviso previo"], "prior written notice", "aviso previo por escrito"], [["pti", "parent center", "parent training center", "parent training", "centro de padres"], "parent training and information center", "centro de informacion y capacitacion para padres"],
                 [["resolution session", "resolution sessions"], "resolution meeting"], [["transition plan", "transition planning", "transition"], "transition services", "servicios de transicion"],
                 [["state performance plan", "annual performance report", "spp", "apr", "spp apr"], "spp apr"], [["determination", "meets requirements", "needs assistance", "state rating", "rating", "determinacion del estado", "la determinacion del estado", "calificacion del estado"], "state determination", "calificacion estatal"],
                 [["typical district", "typical", "the median", "median"], "median", "mediana"], [["restraint", "physical restraint", "mechanical restraint", "seclusion", "restraint and seclusion"], "physical restraint", "inmovilizacion fisica"],
                 [["504", "a 504", "504 plan", "section 504", "section 504 plan", "a 504 plan", "un 504", "el 504", "plan 504", "un plan 504"], "section 504 plan", "plan de la seccion 504"], [["iep", "an iep", "individualized education program", "individualized education plan", "individual education plan", "un iep", "el iep"], "iep"],
                 [["evaluation", "special education evaluation", "an evaluation", "initial evaluation", "eval", "testing"], "evaluation", "evaluacion"], [["idea", "idea law", "the idea law", "individuals with disabilities education act", "part b", "part c", "idea part b", "idea part c", "parte b", "parte c", "parte b de idea", "parte c de idea", "part b vs part c", "parte b y parte c de idea"], "idea"],
                 [["due process", "due process hearing", "a due process complaint", "due process complaint"], "due process complaint", "queja de debido proceso"], [["state complaint", "a state complaint", "complaint"], "state complaint", "queja estatal"],
                 [["lre", "least restrictive environment", "least restrictive"], "least restrictive environment", "ambiente menos restrictivo"], [["fape", "free appropriate public education", "free and appropriate public education", "educacion publica gratuita y apropiada"], "fape"],
                 [["iee", "independent educational evaluation", "independent evaluation", "an iee", "outside evaluation"], "independent educational evaluation", "evaluacion educativa independiente"],
                 [["crdc", "civil rights data collection", "the civil rights data collection"], "civil rights data collection", "recopilacion de datos de derechos civiles"], [["the iep team", "iep team", "quienes forman el equipo del iep", "equipo del iep"], "iep team", "equipo del iep"],
                 [["child count", "the child count"], "child count", "conteo de ninos"], [["per 100", "per hundred", "out of 100"], "per 100"], [["significant disproportionality", "disproportionality"], "significant disproportionality", "desproporcionalidad significativa"],
                 [["osep", "office of special education programs", "oficina de programas de educacion especial"], "osep"], [["ffy", "federal fiscal year"], "ffy"], [["supplementary aids", "supplementary aids and services", "supplementary services"], "supplementary aids and services"],
                 [["related services", "related service"], "related services", "servicios relacionados"], [["continuum", "continuum of placements", "continuum of services"], "continuum of placements"],
                 [["child find", "childfind"], "child find", "busqueda de ninos"], [["procedural safeguards", "safeguards", "parent rights", "procedural safeguards notice"], "procedural safeguards"],
                 [["mediation"], "mediation", "mediacion"], [["middle half"], "middle half"],
                 [["esy", "extended school year", "extended school year services", "summer services", "summer special education", "summer school for iep", "ano escolar extendido", "servicios de verano"], "extended school year", "ano escolar extendido"],
                 [["fba", "functional behavior assessment", "functional behavioral assessment", "behavior assessment", "evaluacion funcional de la conducta", "evaluacion de conducta"], "functional behavioral assessment", "evaluacion funcional de la conducta"],
                 [["bip", "behavior plan", "behaviour plan", "behavior intervention plan", "behavioral intervention plan", "behavior improvement plan", "plan de conducta", "plan de comportamiento", "plan de intervencion de la conducta"], "behavioral intervention plan", "plan de intervencion de la conducta"],
                 [["iaes", "interim alternative educational setting", "interim alternative setting", "interim setting", "ambiente educativo alternativo provisional", "ambiente alternativo"], "interim alternative educational setting", "ambiente educativo alternativo provisional"],
                 [["stay put", "stay put rule", "pendency", "permanecer en la ubicacion actual"], "stay put", "permanecer en la ubicacion actual"],
                 [["accommodation", "accommodations", "an accommodation", "testing accommodations", "adaptaciones", "acomodaciones", "acomodacion", "adaptacion"], "accommodations", "adaptaciones"],
                 [["modification", "modifications", "modified curriculum", "modificaciones", "modificacion"], "modifications", "modificaciones"],
                 [["assistive technology", "assistive tech", "at device", "aac", "tecnologia de asistencia", "tecnologia asistiva"], "assistive technology", "tecnologia de asistencia"],
                 [["sdi", "specially designed instruction", "instruccion especialmente disenada"], "specially designed instruction", "instruccion especialmente disenada"],
                 [["ifsp", "individualized family service plan", "family service plan", "plan individualizado de servicios para la familia"], "ifsp", "ifsp"],
                 [["lea", "local educational agency", "local education agency", "lea representative", "agencia educativa local"], "lea", "lea"],
                 [["para", "paraprofessional", "paraeducator", "aide", "an aide", "1 1 aide", "one on one aide", "teacher aide", "paraprofesional", "asistente", "ayudante"], "paraprofessional", "paraprofesional"],
                 [["ohi", "other health impairment", "otro impedimento de salud"], "other health impairment", "otro impedimento de salud"],
                 [["present levels", "plaafp", "plep", "present level", "present levels of performance", "niveles actuales", "nivel actual"], "present levels", "niveles actuales"],
                 [["aviso previo", "aviso por escrito"], "aviso previo por escrito"], [["garantias procesales", "derechos de los padres"], "garantias procesales"],
                 [["determinacion de manifestacion", "revision de manifestacion"], "determinacion de manifestacion"], [["busqueda de ninos"], "busqueda de ninos"],
                 [["servicios relacionados"], "servicios relacionados"], [["servicios de transicion", "plan de transicion", "transicion"], "servicios de transicion"],
                 [["queja estatal"], "queja estatal"], [["mediacion"], "mediacion"], [["debido proceso", "queja de debido proceso", "audiencia de debido proceso"], "queja de debido proceso"],
                 [["reunion de resolucion", "sesion de resolucion"], "reunion de resolucion"], [["evaluacion educativa independiente", "evaluacion independiente"], "evaluacion educativa independiente"],
                 [["ambiente menos restrictivo"], "ambiente menos restrictivo"], [["educacion publica gratuita y apropiada"], "fape"], [["inmovilizacion", "sujecion", "aislamiento", "restriccion fisica"], "inmovilizacion fisica"],
                 [["mediana", "distrito tipico"], "mediana"], [["por cada 100", "de cada 100"], "por cada 100"], [["desproporcionalidad", "desproporcionalidad significativa"], "desproporcionalidad significativa"],
                 [["plan 504", "un plan 504", "seccion 504", "la seccion 504", "plan de la seccion 504"], "plan de la seccion 504"], [["programa de educacion individualizado", "un iep"], "iep"],
                 [["evaluacion", "una evaluacion"], "evaluacion"], [["la ley idea", "ley idea"], "idea"], [["conteo de ninos"], "conteo de ninos"],
                 [["centro de informacion y capacitacion para padres", "centro de padres"], "centro de informacion y capacitacion para padres"], [["equipo del iep"], "equipo del iep"],
                 [["calificacion estatal", "cumple los requisitos"], "calificacion estatal"], [["gama de ubicaciones"], "gama de ubicaciones"], [["ayudas y servicios complementarios"], "ayudas y servicios complementarios"]],
    // Word patterns that point a described situation to the guides that answer it, most specific first: [pattern, English guides, Spanish guides].
    hintRx: [
      [/\b(complaint|complain|queja|quejarme|due process|debido proceso|mediat|mediacion|hearing officer|hearing|audiencia|lawyer|attorney|abogad|advocate|defensor|disagree|desacuerdo|no estoy de acuerdo|not following|isn t following|wont follow|won t follow|doesn t follow|dont follow|no cumpl|no sigue|no siguen|no le dan|no recibe|missed services|not providing|not getting (his|her|the|any) services|denied|negaron|se niegan|refus|ocr|office for civil rights|sue |demandar|stay put|compensatory|compensator|violat|violan|resolution session|sesion de resolucion|reunion de resolucion|supposed to (get|have|receive)|se supone|promis|prometi|lost (my|his|her|the) \w*\s*iep|perdieron|old iep|iep viejo|not in writing|por escrito|bus (doesn t|doesnt|does not|never|didn t|didnt|isn t|isnt)|autobus no|cancel|cancela|gets it (maybe|only|like)|once a month|una vez al mes|not implemented|no lo aplican|no lo implementan|ignor|won t listen|wont listen|don t listen|dont listen|no me escuchan|they say no|dicen que no|retaliat|desquit|represalia|without me|sin mi|without a meeting|sin junta|sin reunion|over the phone|por telefono|copies|copias|records|expediente|facilitated|facilitada|hasn t gotten|hasnt gotten|hasn t received|hasnt received|no ha recibido|no hay terapeuta|don t have a therapist|dont have a therapist|no therapist|budget|no hay dinero|cumpliendo|grabar|record (the|my|our|his|her)|changed (his|her|the|my \w+) iep|cambiaron (el|su) iep)/,
       ["dispute-resolution", "indicators/15-resolution-sessions", "indicators/16-mediation"], ["resolucion-de-disputas", "indicadores/15-sesiones-de-resolucion", "indicadores/16-mediacion"]],
      [/\b(suspen|expel|expuls|arrest|handcuff|esposas|911|police|policia|sro|cop |cops|restrain|restraint|sujet|sujec|inmoviliz|seclu|aisla|encerr|bruise|moreton|marcas|alternative school|escuela alternativa|45 day|45 dias|10 day|10 dias|ten day|ten school day|detention|detencion|castig|zero tolerance|elope|elopement|meltdown|crisis|threat assessment|behavior|behaviour|conducta|comportamiento|manifestation|manifestacion|fba|bip|functional behavior|plan de conducta|pick (him|her|them|my \w+) up|picked up early|come get|recoj|recoger|sent (him|her|my \w+) home|send (him|her|my \w+) home|sending (him|her|my \w+) home|sends (him|her) home|mandan a casa|mandaron a casa|manda a casa|a la casa|shortened|shorter day|short day|dias cortos|horario reducido|medio dia|removal|remocion|removed from class|kicked out|weapon|arma|drugs|drogas|knife|cuchillo|fight|pelea|threat|amenaza|discipline|disciplin|punish|outburst|to the office|a la oficina|interim alternative|alternative setting|restriccion\b|restriccion fisica)/,
       ["discipline", "indicators/4-suspension-and-expulsion"], ["disciplina", "indicadores/4-suspension-y-expulsion"]],
      [/\b(inclusion|inclus|self contained|self-contained|autocontenid|resource room|salon de recursos|separate (class|school|program|classroom|setting)|escuela separada|clase separada|salon separado|placement|colocacion|ubicacion|general ed|gen ed|general education|regular class|regular classroom|clase regular|salon regular|kinder regular|mainstream|lre|least restrictive|menos restrictivo|co ?teach|paraprofessional|paraprofesional|aide|asistente|ayudante|1 ?on ?1|one on one|uno a uno|pull ?out|push ?in|special school|escuela especial|out of district|private placement|residential|homebound|home instruction|instruccion en casa|with (other|typical) kids|con los otros ninos|more restrictive|mas restrictivo|ict\b|integrated co|cotaught|co taught|lo sacan de|la sacan de|escuela lejos|school far away|donde va mi hijo|quien decide donde|who decides where|un solo salon|one classroom|all the autistic kids|todos los ninos con autismo|regular science|regular math|el para |la para |the para )/,
       ["least-restrictive-environment", "indicators/5-educational-environments"], ["ambiente-menos-restrictivo", "indicadores/5-ambientes-educativos"]],
      [/\b(evaluat|evalua|eval |testing|tested|test (him|her|my)|get (him|her) tested|assess (him|her)|60 days|60 dias|sesenta dias|eligib|elegib|qualif|califica|referral for|refer (him|her)|referir|child find|busqueda de ninos|dyslexia|dislexia|suspect|sospecho|request an? (evaluation|eval)|pedir una evaluacion|reevaluat|reevalua|triennial|trienal|iee|consent|consentimiento|reprob|failing|cant read|can t read|no sabe leer|catch up|ponerse al dia|diagnos|doctor says|doctor dice|el doctor|autism diagnosis|does he qualify|does she qualify|le dan iep|get an iep|tener un iep)/,
       ["indicators/11-timely-evaluation"], ["indicadores/11-evaluacion-a-tiempo"]],
      [/\b(transition|transicion|after high school|after graduation|despues de la secundaria|despues de graduarse|college|universidad|job|jobs|trabajo|empleo|vocational|vocacional|turns? 18|turning 18|cumple 18|18 anos|18 years|age of majority|mayoria de edad|transfer of rights|transferencia de derechos|aging out|age out|18 ?21|adult services|servicios para adultos|guardianship|tutela|post ?secondary|postsecundari|life after school|vida despues de la escuela|19 yr|19 year|20 year|still in high school|certificate|certificado|despues de la prepa|after the prepa|hasta que edad|until what age|how long can|21\b|despues de los 21|after 21|cuando termine|when (he|she) finishes|after (he|she) leaves|work or study|trabajan o estudian)/,
       ["indicators/13-secondary-transition", "indicators/14-post-school-outcomes"], ["indicadores/13-transicion-secundaria", "indicadores/14-resultados-despues-de-la-escuela"]],
      [/\b(turning 3|turns 3|turn 3|turning three|cumple 3|cumple tres|3 years old|three years old|3 anos|tres anos|early intervention|intervencion temprana|part c|birth to three|toddler|preschool|preescolar|pre ?k|prek|pre kinder|prekinder|daycare|guarderia|ifsp|parte c|bebe|baby|infant|2 anos|2 years old|two years old|cuando cumpla 3|head start|kinder|kindergarten|de 3\b|de 4\b|4 year old|4 yr old|alcanzar a los demas|catch up before)/,
       ["indicators/12-early-childhood-transition", "indicators/6-preschool-environments", "indicators/7-preschool-outcomes"], ["indicadores/12-transicion-de-la-primera-infancia", "indicadores/6-ambientes-preescolares", "indicadores/7-resultados-preescolares"]],
      [/\b(race|racial|raza|black|negros|afro|hispanic|hispanos|latino|latinos|latina|native american|indigena|students of color|de color|minorit|overrepresent|over represented|sobrerrepresent|disproportion|desproporcion|english learner|ells?|aprendices de ingles|bias|sesgo|discriminat|discrimin)/,
       ["disproportionality", "indicators/9-disproportionate-representation", "indicators/10-disproportionate-representation-by-category"], ["desproporcionalidad", "indicadores/9-representacion-desproporcionada", "indicadores/10-representacion-desproporcionada-por-categoria"]],
      [/\b(iep meeting|iep mtg|reunion del iep|junta del iep|junta de iep|annual review|annual iep|revision anual|goals|metas|objetivos|progress report|progress|progreso|prepare|preparar|preparo|bring to|llevar a|what (should|do|can) i ask|que (debo |puedo )?pregunt|first iep|primer iep|present levels|niveles actuales|sign the iep|firmar el iep|draft|borrador|parent concerns|preocupaciones|services should i|what services|que servicios|case manager|administrador de caso|assistive tech|tecnologia asistiva|speech therapy|terapia de lenguaje|terapia del habla|minutes of|minutos de|counseling|consejeria|first time|primera vez|overwhelmed|perdida|perdido|abrumad|interpreter|interprete|translat|traduc|en ingles y no|iep process|proceso del iep|what should it include|que debe incluir|grandma|abuela|accommodation|acomodacion|modification|modificacion|que pido|what (should|can) i (ask|request) for|consejos para|tips for|esy|extended school year|summer services|summer school|summer program|ano escolar extendido|servicios de verano|escuela de verano|assistive|aac device|communication device|tablet to talk|dispositivo de comunicacion|present levels|plaafp|niveles actuales|specially designed|instruccion especial)/,
       ["iep-meeting-questions"], ["preguntas-reunion-iep"]],
      [/\b(state test|state tests|statewide test|standardized test|examen estatal|examenes estatales|alternate assessment|evaluacion alternativa|alternate test|testing accommodation|accommodations on (the )?test|acomodaciones en (el )?examen|opt out|staar|regents|parcc|map test|end of year test)/,
       ["indicators/3-assessment"], ["indicadores/3-evaluaciones-estatales"]],
      [/\b(involve|involucr|parent involvement|participacion de los padres|parent survey|encuesta|don t include me|dont include me|no me incluyen|no me toman en cuenta|ignore me|ignoran|left out of decisions|mi opinion|my opinion|excluid|left out|no hablo (bien )?ingles|me lo mandan en ingles|in english only|don t speak english|dont speak english|only in english|solo en ingles)/,
       ["indicators/8-parent-involvement", "iep-meeting-questions"], ["indicadores/8-participacion-de-los-padres", "preguntas-reunion-iep"]],
      [/\b(graduat|diploma|gradua|certificate of completion|certificado)/, ["indicators/1-graduation", "indicators/13-secondary-transition"], ["indicadores/1-graduacion", "indicadores/13-transicion-secundaria"]],
      [/\b(drop ?out|dropping out|abandon|desercion|dejar la escuela|quit school)/, ["indicators/2-dropout"], ["indicadores/2-abandono-escolar"]],
      [/\b(per 100|por cada 100|median|mediana|typical district|distrito tipico|middle half|mitad central|withheld|retenid|missing|falta|faltan|blank|en blanco|how (do|to|should) (i |we )?read|como leer|what do (the|these) numbers mean|que significan|at least)/,
       ["how-to-read-district-data"], ["como-leer-los-datos"]],
      [/\b(state rating|determination|meets requirements|needs assistance|needs intervention|spp|apr|indicator|indicador|monitoring|monitoreo|supervision|supervis|oversight|ssip|systemic improvement|mejora sistemica)/,
       ["indicators", "indicators/18-general-supervision", "indicators/17-state-systemic-improvement-plan"], ["indicadores", "indicadores/18-supervision-general", "indicadores/17-plan-estatal-de-mejora-sistemica"]],
      [/\b(compliance|cumplimiento|quality of services|calidad de los servicios|is my district good|actually help|really working|beyond the numbers)/, ["beyond-compliance"], []],
      [/\b(acronym|acronyms|acronimo|siglas|jargon|vocabulary|vocabulario|terms they use|words they use|palabras que usan|all these terms)/, ["glossary"], ["glosario"]],
      [/\b(504 instead|instead of (an )?iep|504 (or|vs|versus) (an )?iep|iep (or|vs|versus) (a )?504|504 en (lugar|vez) de|en (lugar|vez) de (un )?iep)/, ["glossary", "indicators/11-timely-evaluation"], ["glosario", "indicadores/11-evaluacion-a-tiempo"]],
      [/\b(gifted|talented|dotad|superdotad|talentos|2e|twice exceptional|doblemente excepcional|advanced placement|colocacion avanzada|ap (class|classes|course|courses|exam|exams)|(clases|calses|cursos|examen) ap|honors|honores|dual (enrollment|enrolment|credit)|inscripcion dual|advanced (class|classes|course|courses|coursework)|cursos avanzados|clases avanzadas|accelerated (class|classes|course|courses)|calculus|calculo\b)/,
       ["least-restrictive-environment", "iep-meeting-questions"], ["ambiente-menos-restrictivo", "preguntas-reunion-iep"]],
      [/\b(bull(y|ied|ies|ying)|bullynig|harass|acos(o|ado|ada|an)|hostiga|picked on|pick on|se burlan|teased|teasing)/, ["iep-meeting-questions", "dispute-resolution"], ["preguntas-reunion-iep", "resolucion-de-disputas"]]
    ],
    rankWords: [["best", "worst", "rank", "ranking", "ranked", "top", "highest", "lowest", "most", "least", "better", "good", "bad", "quality", "should i move", "which district is"],
                ["mejor", "mejores", "peor", "peores", "ranking", "clasificacion", "mas alto", "mas baja", "mas bajo", "mas alta", "buena", "bueno", "mala", "malo", "calidad", "deberia mudarme"]],
    legalWords: [["can they", "can the school", "can a school", "is it legal", "legal", "allowed", "illegal", "rights", "my rights", "lawyer", "attorney", "sue", "complaint", "due process", "refuse", "refused", "denied", "won t", "wont", "not following", "violat", "my child", "my son", "my daughter", "my kid", "help me", "what should i do", "what can i do"],
                 ["pueden", "puede la escuela", "es legal", "legal", "ilegal", "derechos", "mis derechos", "abogado", "demandar", "queja", "debido proceso", "se niegan", "negaron", "no cumplen", "mi hijo", "mi hija", "mi nino", "que debo hacer", "que puedo hacer", "necesito ayuda con"]],
    trendWords: [["over time", "trend", "trends", "history", "change", "changed", "changing", "since", "increase", "increased", "decrease", "decreased", "growing", "rising", "falling", "years ago", "last year", "past"],
                 ["con el tiempo", "tendencia", "tendencias", "historia", "cambio", "cambiado", "desde", "aumento", "aumentado", "disminucion", "bajado", "subido", "hace anos", "el ano pasado"]],
    nationWords: [["nation", "national", "nationally", "united states", "the us", "in the us", "across the country", "the country", "america", "u s", "nationwide", "all districts"],
                  ["pais", "nacional", "estados unidos", "todo el pais", "a nivel nacional", "todos los distritos"]],
    // Everyday ways of describing a problem, pointing to a guide (English path, Spanish path).
    guideHints: [
      [["sent home", "send him home", "send her home", "sends him home", "sends her home", "pick him up", "pick her up", "pick up my", "call me to come", "calls me to", "shortened day", "shorter day", "shortened school day", "half day", "partial day", "suspended", "suspension", "expelled", "kicked out", "behavior", "behaviour", "bip", "fba", "manifestation", "10 days", "ten days", "removed from class", "removal", "discipline", "restraint", "seclusion", "police", "arrest"],
       ["lo mandan a casa", "la mandan a casa", "manda a mi hijo a casa", "manda a mi hija a casa", "mandan a mi hijo a casa", "mandan a mi hija a casa", "manda a casa", "mandan a casa", "a casa temprano", "lo mandan", "la mandan", "lo suspenden", "la suspenden", "sujetado", "sujetada", "sujetar", "sujetaron", "inmovilizar", "inmovilizaron", "restringido", "lo encerraron", "la encerraron", "arrestado", "arrestaron", "me llaman para recoger", "me llaman para que lo recoja", "recogerlo", "recogerla", "dia reducido", "horario reducido", "medio dia", "suspendido", "suspendida", "suspension", "expulsado", "expulsion", "conducta", "comportamiento", "disciplina", "10 dias", "diez dias", "lo sacan de clase", "aislamiento", "sujecion", "policia"],
       "discipline", "disciplina"],
      [["separate class", "separate school", "separate setting", "different school", "another school", "special program", "self contained", "self-contained", "not with other kids", "not with his class", "not with her class", "inclusion", "included", "general class", "general education", "lre", "least restrictive", "placement", "special school", "out of district", "resource room", "pulled out", "pull out", "push in", "co-teaching", "co teaching", "aide", "paraprofessional"],
       ["clase separada", "escuela separada", "otra escuela", "programa especial", "no esta con los otros ninos", "inclusion", "incluido", "clase general", "ambiente menos restrictivo", "ubicacion", "escuela especial", "lo sacan del salon", "asistente", "ayudante"],
       "least-restrictive-environment", "ambiente-menos-restrictivo"],
      [["disagree", "dispute", "complaint", "complain", "due process", "mediation", "hearing", "lawyer", "attorney", "advocate", "not following the iep", "not following his iep", "not following her iep", "won t follow", "wont follow", "not follow", "doesn t follow", "isn t following", "not providing", "not giving", "ignoring the iep", "ignore the iep", "not getting services", "missed services", "denied services", "refuse", "refused", "won t evaluate", "state complaint", "file a complaint", "resolution session"],
       ["no estoy de acuerdo", "desacuerdo", "queja", "quejarme", "debido proceso", "mediacion", "audiencia", "abogado", "defensor", "no cumplen el iep", "no le dan los servicios", "servicios perdidos", "se niegan", "presentar una queja", "sesion de resolucion"],
       "dispute-resolution", "resolucion-de-disputas"],
      [["iep meeting", "meeting", "what to ask", "what should i ask", "questions to ask", "prepare", "first iep", "annual review", "bring to", "before the meeting", "goals", "progress"],
       ["reunion del iep", "reunion", "que preguntar", "que debo preguntar", "preguntas", "prepararme", "primer iep", "revision anual", "llevar a", "antes de la reunion", "metas", "progreso"],
       "iep-meeting-questions", "preguntas-reunion-iep"],
      [["too many", "overrepresented", "over represented", "race", "racial", "black students", "hispanic students", "latino students", "native students", "minority", "disproportionate", "disproportionality", "significant disproportionality", "ethnicity"],
       ["demasiados", "sobrerrepresentados", "raza", "racial", "estudiantes negros", "estudiantes hispanos", "estudiantes latinos", "minorias", "desproporcion", "desproporcionalidad", "etnia"],
       "disproportionality", "desproporcionalidad"],
      [["how to read", "what do the numbers mean", "understand the numbers", "understand the data", "make sense of", "interpret", "per 100", "median", "middle half", "withheld", "at least"],
       ["como leer", "que significan las cifras", "entender las cifras", "entender los datos", "interpretar", "de cada 100", "mediana", "retenido", "al menos"],
       "how-to-read-district-data", "como-leer-los-datos"],
      [["evaluation", "evaluate", "evaluated", "testing", "tested", "assessment", "60 days", "sixty days", "eligible", "eligibility", "qualify", "referral for special education"],
       ["evaluacion", "evaluar", "evaluado", "pruebas", "60 dias", "sesenta dias", "elegible", "elegibilidad", "califica"],
       "indicators/11-timely-evaluation", "indicadores/11-evaluacion-a-tiempo"],
      [["transition", "after high school", "college", "job", "jobs", "work after", "age 16", "age 18", "turns 18", "turning 18", "turn 18", "transfer of rights", "become an adult", "adult services", "post secondary", "postsecondary", "graduate with an iep", "age 21", "aging out"],
       ["transicion", "despues de la secundaria", "universidad", "trabajo", "empleo", "16 anos", "cumple 18", "18 anos", "mayoria de edad", "servicios para adultos", "21 anos"],
       "indicators/13-secondary-transition", "indicadores/13-transicion-secundaria"],
      [["preschool", "pre k", "pre-k", "early intervention", "turning 3", "turns 3", "age 3", "toddler", "part c"],
       ["preescolar", "intervencion temprana", "cumple 3", "3 anos", "tres anos", "nino pequeno"],
       "indicators/12-early-childhood-transition", "indicadores/12-transicion-de-la-primera-infancia"],
      [["state rating", "indicators", "indicator", "determination", "state performance plan", "spp", "apr", "meets requirements", "needs assistance"],
       ["indicadores", "indicador", "calificacion del estado", "plan de desempeno", "cumple los requisitos", "necesita ayuda"],
       "indicators", "indicadores"],
      [["what does it mean", "words", "term", "terms", "glossary", "define", "definition", "acronym", "fape", "lre", "iee", "esy", "related services"],
       ["que significa", "palabras", "termino", "terminos", "glosario", "definicion", "sigla", "fape", "servicios relacionados"],
       "glossary", "glosario"],
      [["compliance", "beyond compliance", "what the numbers miss", "quality of services", "is my district good"],
       ["cumplimiento"],
       "beyond-compliance", ""]
    ]
  };
  function initQA() {
    var form = document.getElementById("qa-form"); if (!form) return;
    var input = document.getElementById("qa-q"), out = document.getElementById("qa-out"), live = document.getElementById("qa-live");
    var L = ES ? 1 : 0, GUIDES = null, STATE_CACHE = {}, NAMEIDX = null;
    function has(text, list) {
      for (var k = 0; k < list.length; k++) { if ((" " + text + " ").indexOf(" " + list[k] + " ") >= 0) return list[k]; }
      return "";
    }
    function strip(text, phrase) { return (" " + text + " ").replace(" " + phrase + " ", " ").replace(/\s+/g, " ").trim(); }
    function guides() {
      if (GUIDES) return Promise.resolve(GUIDES);
      return fetch(BASE + "data/guides_" + (ES ? "es" : "en") + ".json").then(function (r) { return r.json(); }).then(function (g) { GUIDES = g; return g; }).catch(function () { GUIDES = []; return GUIDES; });
    }
    function nameIndex() {
      if (NAMEIDX) return NAMEIDX;
      var gen = {}; QA.generic.forEach(function (w) { gen[w] = 1; });
      NAMEIDX = {byTok: {}, core: [], full: [], city: {}};
      for (var i = 0; i < DATA.ids.length; i++) {
        var full = norm(DATA.names[i][0]).replace(/\b\d+\b/g, " ").replace(/\s+/g, " ").trim().split(" ");
        var core = full.filter(function (w) { return w && !gen[w] && w.length > 1 && !/\d/.test(w); });
        NAMEIDX.core[i] = core; NAMEIDX.full[i] = full;
        var city = norm(DATA.names[i][2] || ""); if (city) (NAMEIDX.city[city] = NAMEIDX.city[city] || []).push(i);
        if (core.length) (NAMEIDX.byTok[core[0]] = NAMEIDX.byTok[core[0]] || []).push(i);
      }
      NAMEIDX.vocab = Object.keys(NAMEIDX.byTok);
      return NAMEIDX;
    }
    // Find district names in the remaining words. Returns groups of candidates, one group per name mentioned.
    var COMMON = null;
    function commonWords() {
      if (COMMON) return COMMON;
      COMMON = {};
      QA.stop.concat(QA.generic).forEach(function (w) { COMMON[w] = 1; });
      var addW = function (ph) { norm(ph).split(" ").forEach(function (w) { if (w.length > 2) COMMON[w] = 1; }); };
      var walk = function (o) { if (typeof o === "string") addW(o); else if (Array.isArray(o)) o.forEach(walk); else if (o && typeof o === "object") Object.keys(o).forEach(function (k) { walk(o[k]); }); };
      [QA.topics, QA.groupWords, QA.definitions, QA.rankWords, QA.legalWords, QA.trendWords, QA.nationWords, QA.enrollWords, QA.catWords, QA.unsupported, QA.intents, QA.sectionWords].forEach(walk);
      QA.guideHints.forEach(function (h) { walk(h[0]); walk(h[1]); });
      (GUIDES || []).forEach(function (g) { g.s.forEach(function (x) { norm(x.h + " " + x.x).split(" ").forEach(function (w) { if (w.length > 1) COMMON[w] = 1; }); }); });
      return COMMON;
    }
    // Find district names in the remaining words. Returns groups of candidates, one group per name mentioned.
    function findDistricts(words, stateFilter, raw) {
      var idx = nameIndex(), mentions = [], used = {}, skip = {}, common = commonWords();
      QA.stop.concat(QA.generic).forEach(function (x) { skip[x] = 1; });
      var choice = {}; QA.choice.forEach(function (x) { choice[x] = 1; });
      var capitalized = function (w) { return new RegExp("(^|[^A-Za-z])" + w.charAt(0).toUpperCase() + w.slice(1).replace(/[^a-z0-9]/g, "") + "($|[^A-Za-z])").test(raw.normalize("NFD").replace(/[\u0300-\u036f]/g, "")); };
      for (var p = 0; p < words.length; p++) {
        if (used[p]) continue;
        var w = words[p], firsts = [];
        if (idx.byTok[w]) firsts.push(w);
        var plain = words.filter(function (x) { return !skip[x]; }).length;
        if (!firsts.length && w.length >= 5 && !skip[w] && !common[w] && (plain <= 3 || capitalized(w))) {
          idx.vocab.forEach(function (t) { if (t.charAt(0) === w.charAt(0) && editsWithin(w, t, w.length >= 8 ? 2 : 1)) firsts.push(t); });
        }
        var cands = [];
        firsts.forEach(function (f) {
          idx.byTok[f].forEach(function (i) {
            var core = idx.core[i], ok = true, span = 1;
            for (var k = 1; k < core.length; k++) {
              var at = words.indexOf(core[k], p);
              if (at < 0 || at > p + core.length + 2) { ok = false; break; }
              span = Math.max(span, at - p + 1);
            }
            if (!ok) return;
            if (stateFilter && DATA.names[i][1] !== stateFilter) return;
            // A common word on its own ("early", "ask", "casa") is only read as a district name when typed with a capital letter or asked alone.
            if (core.length === 1 && (skip[f] || common[f]) && !(words.length <= 2 || capitalized(f))) return;
            if (core.length === 1 && f.length <= 3 && QA.stop.indexOf(f) >= 0 && !capitalized(f)) return;
            var full = idx.full[i];
            var extra = full.filter(function (x) { return core.indexOf(x) < 0 && words.indexOf(x) >= 0; }).length;
            var pen = full.some(function (x) { return choice[x] && words.indexOf(x) < 0; }) ? 4 : 0;
            cands.push({i: i, score: core.length * 10 + extra * 3 + (f === w ? 5 : 0) - pen, span: span, len: core.length});
          });
        });
        if (!cands.length && !skip[w]) {
          // No district is named this way: try it as a city, and use the districts based there.
          for (var n = 3; n >= 1 && !cands.length; n--) {
            if (p + n > words.length) continue;
            var ph = words.slice(p, p + n).join(" "), inCity = idx.city[ph];
            if (!inCity) continue;
            if (n === 1 && common[ph] && !(words.length <= 2 || capitalized(ph))) continue;
            inCity.forEach(function (i) { if (!stateFilter || DATA.names[i][1] === stateFilter) cands.push({i: i, score: 1, span: n, len: 1}); });
          }
          if (cands.length) {
            cands.sort(function (a, b) { return (DATA.enrollment[b.i] || 0) - (DATA.enrollment[a.i] || 0); });
            cands = cands.filter(function (c) { return (DATA.enrollment[c.i] || 0) > 0; }).slice(0, 12);
            if (cands.length) { for (var u2 = p; u2 < p + cands[0].span; u2++) used[u2] = 1; mentions.push(cands.map(function (c) { return c.i; })); }
            continue;
          }
        }
        if (!cands.length) continue;
        var best = Math.max.apply(null, cands.map(function (c) { return c.len; }));
        cands = cands.filter(function (c) { return c.len === best; });
        cands.sort(function (a, b) { return b.score - a.score || (DATA.enrollment[b.i] || 0) - (DATA.enrollment[a.i] || 0); });
        var top = cands[0].score;
        var group = cands.filter(function (c) { return c.score >= top - 1; });
        for (var u = p; u < p + group[0].span; u++) used[u] = 1;
        mentions.push(group.map(function (c) { return c.i; }));
      }
      var fill = {}; QA.filler.forEach(function (x) { fill[x] = 1; });
      LEFT = words.filter(function (w, k) { return !used[k] && !skip[w] && !fill[w] && w.length > 2 && !/^\d+$/.test(w); });
      // Settle names that match several districts: use the state named, or the state of the other districts mentioned,
      // and when all remaining matches are in one state, take the largest.
      var known = {};
      mentions.forEach(function (g) { if (g.length === 1) known[DATA.names[g[0]][1]] = 1; });
      return mentions.map(function (g) {
        if (g.length > 1 && !stateFilter && Object.keys(known).length) {
          var f = g.filter(function (i) { return known[DATA.names[i][1]]; }); if (f.length) g = f;
        }
        if (g.length > 1) {
          var st = DATA.names[g[0]][1];
          if (stateFilter || g.every(function (i) { return DATA.names[i][1] === st; })) g = [g[0]];
        }
        if (g.length > 1) {
          // One district far larger than the others with the same name (Houston ISD, Newark, NJ) is the likely meaning;
          // answer for it and offer the others.
          var byE = g.slice().sort(function (a, b) { return (DATA.enrollment[b] || 0) - (DATA.enrollment[a] || 0); });
          if ((DATA.enrollment[byE[0]] || 0) >= 4 * (DATA.enrollment[byE[1]] || 0) && (DATA.enrollment[byE[0]] || 0) > 0) {
            ALTS.push({pick: byE[0], alts: byE.slice(1, 8)});
            g = [byE[0]];
          }
        }
        return g;
      });
    }
    function findState(raw, text) {
      var hit = null, toks = text.split(" ");
      Object.keys(STATES).forEach(function (f) {
        var en = norm(STATES[f][1]), es = norm(ST_ES[STATES[f][1]] || STATES[f][1]);
        [en, es].forEach(function (n) {
          if ((" " + text + " ").indexOf(" " + n + " ") >= 0 && (!hit || n.length > hit.len)) hit = {code: STATES[f][0], fips: f, len: n.length, phrase: n};
        });
      });
      // A state name typed with one wrong letter ("Illinoois", "Carrolina del Sur").
      if (!hit) Object.keys(STATES).forEach(function (f) {
        [norm(STATES[f][1]), norm(ST_ES[STATES[f][1]] || STATES[f][1])].forEach(function (n) {
          var nw = n.split(" "), L2 = nw.length; if (n.length < 6) return;
          for (var a = 0; a + L2 <= toks.length; a++) {
            var ph = toks.slice(a, a + L2).join(" ");
            if (ph !== n && ph.charAt(0) === n.charAt(0) && editsWithin(ph, n, n.length >= 9 ? 2 : 1) && !hit && !(DATA && nameIndex().byTok[ph.split(" ")[0]])) hit = {code: STATES[f][0], fips: f, len: n.length, phrase: ph};
          }
        });
      });
      // "Newark, nj" or "Fremont, ca": a two-letter code after a comma.
      if (!hit) {
        var cm = raw.match(/,\s*([A-Za-z]{2})(?=$|[\s,.)?!;:])/g) || [];
        cm.forEach(function (x) { var c = x.replace(/[^A-Za-z]/g, "").toUpperCase(); if (ABBR[c]) { var f = Object.keys(STATES).filter(function (k) { return STATES[k][0] === c; })[0]; hit = {code: c, fips: f, len: 2, phrase: c.toLowerCase()}; } });
      }
      // "expulsions in co", "ne seclusion": a lowercase code at the end after "in"/"for"/"of", or first, before only topic words.
      if (!hit && !ES) {
        var last = toks[toks.length - 1], prev = toks[toks.length - 2], first = toks[0];
        var codeOf = function (w) { var c = (w || "").toUpperCase(); return w && w.length === 2 && ABBR[c] ? c : ""; };
        var c1 = codeOf(last); if (c1 && /^(in|for|of|across|throughout)$/.test(prev || "")) hit = {code: c1, len: 2, phrase: last};
        var hd = text.match(/\bhow (?:does|is|do) ([a-z]{2}) (?:do|doing|compare|rank|look)\b/) || text.match(/\b(?:in|for|of|across|throughout) ([a-z]{2})\b/);
        if (!hit && hd && codeOf(hd[1]) && ["in", "or", "me", "ok", "hi", "id", "oh", "de", "la"].indexOf(hd[1]) < 0) hit = {code: codeOf(hd[1]), len: 2, phrase: hd[1]};
        if (!hit && hd && codeOf(hd[1]) && new RegExp("\\b(how (does|is|do)|in|for|of) " + hd[1].toUpperCase() + "\\b").test(raw)) hit = {code: codeOf(hd[1]), len: 2, phrase: hd[1]};
        var c2 = codeOf(first); if (!hit && c2 && first !== "in" && first !== "me" && toks.length >= 2 && toks.length <= 6) hit = {code: c2, len: 2, phrase: first, weak: true};
        if (hit) hit.fips = Object.keys(STATES).filter(function (k) { return STATES[k][0] === hit.code; })[0];
      }
      // "Washington" alone is usually the state; "Washington D C" is handled by its own name.
      // Capital codes ("Paterson NJ"); not when the whole question is in capitals, where "LA" or "IN" are just words.
      if (!hit && /[a-z]/.test(raw)) {
        var m = raw.match(/(?:^|[\s,(])([A-Z]{2})(?=$|[\s,.)?!])/g) || [];
        m.forEach(function (x) { var c = x.replace(/[^A-Z]/g, ""); if (ABBR[c] && c !== "IN" && c !== "OR" && c !== "ME" && c !== "OK" && c !== "ID" && c !== "HI" || (ABBR[c] && /,\s*[A-Z]{2}\b/.test(raw))) { var f = Object.keys(STATES).filter(function (k) { return STATES[k][0] === c; })[0]; hit = {code: c, fips: f, len: 2, phrase: c.toLowerCase()}; } });
      }
      return hit;
    }
    function findStates(text) {
      var found = [], tt = " " + text + " ", names = [], orig = " " + text + " ";
      Object.keys(STATES).forEach(function (f) { [norm(STATES[f][1]), norm(ST_ES[STATES[f][1]] || STATES[f][1])].forEach(function (n) { names.push([n, f]); }); });
      names.sort(function (a, b) { return b[0].length - a[0].length; });
      names.forEach(function (x) {
        if (tt.indexOf(" " + x[0] + " ") >= 0) { tt = tt.replace(" " + x[0] + " ", " | "); if (!found.some(function (y) { return y.fips === x[1]; })) found.push({code: STATES[x[1]][0], fips: x[1], phrase: x[0]}); }
      });
      found.forEach(function (x) { x.at = orig.indexOf(" " + x.phrase + " "); });
      found.sort(function (a, b) { return a.at - b.at; });
      return found;
    }
    function stateCompare(sts, keys) {
      var h = '<div class="table-wrap" tabindex="0" role="region" aria-label="' + tr("State comparison", "Comparación de estados") + '"><table class="qa-table"><caption>' +
        tr("The typical district in each state (the median). Figures per 100 students in each group unless shown in dollars.", "El distrito típico de cada estado (la mediana). Cifras por cada 100 estudiantes de cada grupo, salvo las que están en dólares.") +
        "</caption><thead><tr><th scope=\"col\">" + tr("Measure", "Medida") + "</th>" + sts.map(function (x) { return '<th scope="col">' + esc(stName(x.code)) + "</th>"; }).join("") + '<th scope="col">' + tr("Nationally", "En el país") + "</th></tr></thead><tbody>";
      keys.forEach(function (k) {
        var m = M(k); if (!m) return;
        h += '<tr><th scope="row">' + esc(shortName(m)) + ' <span class="sub">(' + esc(year(m)) + ")</span></th>" +
          sts.map(function (x) { var st = stateStats(x.code)[k]; return "<td>" + (st ? fmt(st.med, m.unit) : "—") + "</td>"; }).join("") + "<td>" + (m.national_median != null ? fmt(m.national_median, m.unit) : "—") + "</td></tr>";
      });
      return h + "</tbody></table></div>";
    }
    function present(i, mi) { var c = DATA.codes[i].charAt(mi); return c === "0" || c === "1"; }
    function quant(arr, q) { var s = arr.slice().sort(function (a, b) { return a - b; }); if (!s.length) return null; var pos = (s.length - 1) * q, lo = Math.floor(pos), hi = Math.ceil(pos); return s[lo] + (s[hi] - s[lo]) * (pos - lo); }
    function stateStats(code) {
      if (STATE_CACHE[code]) return STATE_CACHE[code];
      var out = {};
      DATA.measures.forEach(function (m, mi) {
        var vals = [];
        for (var i = 0; i < DATA.ids.length; i++) if (DATA.names[i][1] === code && present(i, mi) && DATA.values[i][mi] != null) vals.push(DATA.values[i][mi]);
        out[m.key] = vals.length ? {med: quant(vals, .5), q1: quant(vals, .25), q3: quant(vals, .75), n: vals.length} : null;
      });
      return (STATE_CACHE[code] = out);
    }
    function M(key) { return DATA.measures.filter(function (m) { return m.key === key; })[0]; }
    function enrollLine(i) {
      var e = DATA.enrollment[i]; if (e == null) return "";
      return "<li>" + tr(e.toLocaleString("en-US") + " students were enrolled (2024–25).", e.toLocaleString("en-US") + " estudiantes estaban inscritos (2024–25).") + "</li>";
    }
    function linkCard(title, body, links) {
      return '<section class="qa-card"><h4>' + title + "</h4>" + (body ? "<p>" + body + "</p>" : "") +
        (links && links.length ? '<ul class="qa-links">' + links.map(function (l) { return '<li><a href="' + l[0] + '"' + (l[2] ? ' hreflang="' + l[2] + '"' : "") + ">" + l[1] + "</a></li>"; }).join("") + "</ul>" : "") + "</section>";
    }
    function year(m) { var p = m.source.split(", "); return p[p.length - 1]; }
    function valText(i, m) {
      var mi = DATA.measures.indexOf(m), code = DATA.codes[i].charAt(mi), v = DATA.values[i][mi];
      if (code === "0") return fmt(v, m.unit);
      if (code === "1") return tr("at least ", "al menos ") + fmt(v, m.unit);
      return null;
    }
    function shortName(m) { return ES && QA.es && QA.es[m.key] ? QA.es[m.key] : m.short; }
    function districtLink(i) { return '<a href="' + BASE + (ES ? "es/distrito/" : "district/") + DATA.ids[i] + '/">' + esc(DATA.names[i][0]) + "</a>"; }
    function districtSentences(i, keys) {
      var st = DATA.names[i][1], ss = stateStats(st), out = [];
      keys.forEach(function (k) {
        if (k === "_enroll") { out.push(enrollLine(i)); return; }
        var m = M(k); if (!m) return;
        var v = valText(i, m), stt = ss[k], line;
        if (v == null) {
          line = esc(shortName(m)) + ": " + esc(cellText(i, m)) + " (" + esc(year(m)) + ").";
        } else {
          var s = QA.sentence[k][L].replace("{v}", v);
          line = s.charAt(0).toUpperCase() + s.slice(1) + " (" + esc(year(m)) + ").";
          var ctx = [];
          if (stt) ctx.push(tr("Typical district in ", "Distrito típico de ") + esc(stName(st)) + ": " + fmt(stt.med, m.unit));
          if (m.national_median != null) ctx.push(tr("nationally: ", "en todo el país: ") + fmt(m.national_median, m.unit));
          if (ctx.length) line += " <span class=\"qa-ctx\">" + ctx.join("; ") + ".</span>";
        }
        out.push("<li>" + line + "</li>");
      });
      return "<ul class=\"qa-list\">" + out.join("") + "</ul>";
    }
    function districtBlock(i, keys) {
      var e = DATA.enrollment[i];
      return '<section class="qa-card" aria-label="' + esc(DATA.names[i][0]) + '"><h4>' + districtLink(i) + "</h4><p class=\"sub\">" + esc(place(i)) +
        (e != null ? " · " + e.toLocaleString("en-US") + tr(" students", " estudiantes") : "") + "</p>" + districtSentences(i, keys) +
        '<p class="qa-more"><a href="' + BASE + (ES ? "es/distrito/" : "district/") + DATA.ids[i] + '/">' + tr("Open the full district profile", "Abrir el perfil completo del distrito") + "</a></p></section>";
    }
    // Topics with their own section on the district page (advanced courses; safety and support) are not in values.json:
    // the answer reads the section's sentences from the district's page, so it always says what the page says.
    var PAGES = {};
    function secIds(topics) { var o = []; topics.forEach(function (k) { var s = QA.sectionOf[k]; if (s && o.indexOf(s) < 0) o.push(s); }); return o; }
    function sectionLines(i, topics, q) {
      var url = BASE + (ES ? "es/distrito/" : "district/") + DATA.ids[i] + "/";
      if (!PAGES[url]) PAGES[url] = fetch(url).then(function (r) { return r.ok ? r.text() : ""; }).catch(function () { return ""; });
      return PAGES[url].then(function (h) {
        var doc = h ? new DOMParser().parseFromString(h, "text/html") : null, out = {};
        var txt = function (el) { return el.textContent.replace(/\s+/g, " ").trim(); };
        secIds(topics).forEach(function (sid) {
          var h2 = doc && doc.getElementById(sid), sec = h2 && h2.closest("section"), lines = [];
          if (sec) {
            var want = topics.filter(function (k) { return QA.sectionOf[k] === sid && QA.sectionPart[k]; }), h3s = sec.querySelectorAll("h3");
            if (want.length && h3s.length) {
              Array.prototype.forEach.call(h3s, function (h3) {
                var ul = h3.nextElementSibling;
                if (ul && ul.matches("ul.plain") && want.some(function (k) { return QA.sectionPart[k].test(h3.textContent); }))
                  Array.prototype.forEach.call(ul.children, function (li) { lines.push(txt(li)); });
              });
            } else Array.prototype.forEach.call(sec.querySelectorAll("ul.plain > li"), function (li) { lines.push(txt(li)); });
          }
          var focus = QA.sectionFocus.filter(function (f) { return f[0].test(q || ""); }).map(function (f) { return f[1]; });
          var hit = function (x) { return focus.some(function (rx) { return rx.test(x); }) ? 0 : 1; };
          if (focus.length) lines = lines.map(function (x, n) { return [x, n]; }).sort(function (a, b) { return hit(a[0]) - hit(b[0]) || a[1] - b[1]; }).map(function (a) { return a[0]; });
          out[sid] = lines.slice(0, 8);
        });
        return out;
      });
    }
    function sectionCard(i, sid, lines) {
      var S = QA.sectionText[sid], u = BASE + (ES ? "es/distrito/" : "district/") + DATA.ids[i] + "/" + (lines.length ? "#" + sid : "");
      return '<section class="qa-card" aria-label="' + esc(DATA.names[i][0]) + '"><h4>' + districtLink(i) + '</h4><p class="sub">' + esc(place(i)) + " · " + esc(S.t[L]) + " · 2023–24</p>" +
        (lines.length ? '<ul class="qa-list">' + lines.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>" : "<p>" + esc(S.none[L]) + "</p>") +
        '<p class="qa-more"><a href="' + u + '">' + (lines.length ? tr("See the chart and what these figures mean", "Ver el gráfico y qué significan estas cifras") : tr("Open the full district profile", "Abrir el perfil completo del distrito")) + "</a>" +
        (S.guide ? ' · <a href="' + BASE + S.guide[L] + '">' + esc(S.gt[L]) + "</a>" : "") + "</p></section>";
    }
    function sectionAbout(sid) { var S = QA.sectionText[sid]; return linkCard(esc(S.t[L]), esc(S.about[L]), S.guide ? [[BASE + S.guide[L], esc(S.gt[L])]] : []); }
    function compareTable(list, keys) {
      var st = DATA.names[list[0]][1], same = list.every(function (i) { return DATA.names[i][1] === st; }), ss = same ? stateStats(st) : null;
      var h = '<div class="table-wrap" tabindex="0" role="region" aria-label="' + tr("Comparison", "Comparación") + '"><table class="qa-table"><caption>' +
        tr("Side by side. Figures per 100 students in each group unless shown in dollars.", "Lado a lado. Cifras por cada 100 estudiantes de cada grupo, salvo las que están en dólares.") +
        "</caption><thead><tr><th scope=\"col\">" + tr("Measure", "Medida") + "</th>" + list.map(function (i) { return '<th scope="col">' + districtLink(i) + "</th>"; }).join("") +
        (same ? '<th scope="col">' + tr("Typical in ", "Típico en ") + esc(stName(st)) + "</th>" : "") + '<th scope="col">' + tr("Nationally", "En el país") + "</th></tr></thead><tbody>";
      if (keys.indexOf("_enroll") >= 0) h += '<tr><th scope="row">' + tr("Students enrolled", "Estudiantes inscritos") + ' <span class="sub">(2024–25)</span></th>' +
        list.map(function (i) { return "<td>" + (DATA.enrollment[i] != null ? DATA.enrollment[i].toLocaleString("en-US") : "—") + "</td>"; }).join("") + (same ? "<td>—</td>" : "") + "<td>—</td></tr>";
      keys.forEach(function (k) {
        var m = M(k); if (!m) return;
        h += '<tr><th scope="row">' + esc(shortName(m)) + " <span class=\"sub\">(" + esc(year(m)) + ")</span></th>" +
          list.map(function (i) { return "<td>" + esc(cellText(i, m)) + "</td>"; }).join("") +
          (same ? "<td>" + (ss[k] ? fmt(ss[k].med, m.unit) : "—") + "</td>" : "") + "<td>" + (m.national_median != null ? fmt(m.national_median, m.unit) : "—") + "</td></tr>";
      });
      h += "</tbody></table></div>";
      var ids = list.map(function (i) { return DATA.ids[i]; }).join(",");
      h += '<p class="qa-more"><a href="' + BASE + (ES ? "es/comparar/" : "compare/") + "?ids=" + ids + '">' + tr("Open these districts in the comparison tool", "Abrir estos distritos en la herramienta de comparación") + "</a></p>";
      return h;
    }
    function stateBlock(st, fips, keys) {
      var ss = stateStats(st), out = [];
      keys.forEach(function (k) {
        var m = M(k), s = ss[k]; if (!m) return;
        if (!s) { out.push("<li>" + esc(shortName(m)) + ": " + tr("no district figures for this state.", "no hay cifras de distritos para este estado.") + "</li>"); return; }
        var sent = QA.sentence[k][L].replace("{v}", fmt(s.med, m.unit));
        out.push("<li>" + tr("In the typical district, ", "En el distrito típico, ") + sent + " (" + esc(year(m)) + "). <span class=\"qa-ctx\">" +
          tr("The middle half of districts ranged from ", "La mitad central de los distritos fue de ") + fmt(s.q1, m.unit) + tr(" to ", " a ") + fmt(s.q3, m.unit) +
          (m.national_median != null ? tr("; nationally, the typical district: ", "; en todo el país, el distrito típico: ") + fmt(m.national_median, m.unit) : "") + ".</span></li>");
      });
      var slug = norm(ES ? (ST_ES[STATES[fips][1]] || STATES[fips][1]) : STATES[fips][1]).replace(/ /g, "-");
      return '<section class="qa-card"><h4>' + esc(stName(st)) + "</h4><ul class=\"qa-list\">" + out.join("") + "</ul>" +
        '<p class="qa-more"><a href="' + BASE + (ES ? "es/estado/" : "state/") + slug + '/">' + tr("Open the state page", "Abrir la página del estado") + "</a> · " +
        '<a href="' + BASE + "table/\"" + (ES ? ' hreflang="en"' : "") + ">" + tr("See every district in a sortable table", "Ver todos los distritos en una tabla (en inglés)") + "</a></p></section>";
    }
    function nationBlock(keys) {
      var out = keys.map(function (k) {
        var m = M(k); if (!m || m.national_median == null) return "";
        var s = QA.sentence[k][L].replace("{v}", fmt(m.national_median, m.unit));
        return "<li>" + tr("In the typical U.S. district, ", "En el distrito típico de EE. UU., ") + s + " (" + esc(year(m)) + ").</li>";
      }).join("");
      return '<section class="qa-card"><h4>' + tr("Across the United States", "En todo Estados Unidos") + "</h4><ul class=\"qa-list\">" + out + "</ul>" +
        '<p class="qa-more"><a href="' + BASE + (ES ? "es/historia/" : "history/") + '">' + tr("See how these figures changed since 1975", "Vea cómo cambiaron estas cifras desde 1975") + "</a></p></section>";
    }
    function stem(w) {
      if (w.length > 5 && /ing$/.test(w)) return w.slice(0, -3);
      if (w.length > 4 && /(ed|es)$/.test(w)) return w.slice(0, -2);
      if (w.length > 3 && /s$/.test(w)) return w.slice(0, -1);
      return w;
    }
    function guideSearch(text, hintRels) {
      var stop = {}; QA.stop.forEach(function (w) { stop[w] = 1; });
      var qw = text.split(" ").filter(function (w) { return w.length > 2 && !stop[w]; }).map(stem);
      var df = {}, N = 0, docs = [];
      GUIDES.forEach(function (g) {
        g.s.forEach(function (s) {
          var toks = norm(s.h + " " + s.x).split(" ").map(stem), head = norm(s.h).split(" ").map(stem), tf = {};
          toks.forEach(function (t) { tf[t] = (tf[t] || 0) + 1; });
          Object.keys(tf).forEach(function (t) { df[t] = (df[t] || 0) + 1; });
          docs.push({g: g, s: s, tf: tf, head: head, len: toks.length}); N++;
        });
      });
      docs.forEach(function (d) {
        var sc = 0;
        qw.forEach(function (w) {
          if (!d.tf[w]) return;
          var idf = Math.log(1 + N / df[w]);
          sc += idf * (1 + Math.log(d.tf[w])) * (d.head.indexOf(w) >= 0 ? 2.5 : 1);
        });
        sc = sc / Math.sqrt(1 + d.len / 400);
        var hint = hintRels.indexOf(d.g.r);
        if (hint >= 0) sc += 12 - hint;
        if (/^(sources|fuentes|about the author|sobre el autor)/i.test(d.s.h)) sc = 0;
        d.score = sc;
      });
      if (hintRels.length) {
        var hinted = docs.filter(function (d) { return hintRels.indexOf(d.g.r) >= 0; });
        if (hinted.length) docs = hinted;
      }
      docs.sort(function (a, b) { return b.score - a.score; });
      var seen = {}, res = [];
      for (var pass = 1; pass <= 2 && res.length < 4; pass++) {
        for (var k = 0; k < docs.length && res.length < 4; k++) {
          var d = docs[k]; if (d.score < 1.2) break;
          if (res.indexOf(d) >= 0 || (seen[d.g.r] || 0) >= pass) continue;
          seen[d.g.r] = (seen[d.g.r] || 0) + 1; res.push(d);
        }
      }
      res.sort(function (a, b) { return docs.indexOf(a) - docs.indexOf(b); });
      return res;
    }
    function guideBlock(res) {
      if (!res.length) return "";
      return '<section class="qa-card"><h4>' + tr("From the guides", "De las guías") + "</h4><ul class=\"qa-guides\">" + res.map(function (d) {
        var snip = (d.s.x.match(/^.*?(?:[^A-Z.][.!?]|[a-z]{2}[.!?])(?=\s+[A-Z(“"]|$)/) || [d.s.x])[0]; if (snip.length > 220) snip = snip.slice(0, 217).replace(/\s\S*$/, "") + "…";
        return '<li><a href="' + d.g.u + (d.s.id ? "#" + d.s.id : "") + '">' + esc(d.g.t) + (d.s.id ? " — " + esc(d.s.h) : "") + "</a><p>" + esc(snip) + "</p></li>";
      }).join("") + "</ul></section>";
    }
    function termBlock(key) {
      return fetch(BASE + "data/" + (ES ? "terms_q_es.json" : "terms_q.json")).then(function (r) { return r.json(); }).then(function (q) {
        return fetch(BASE + "data/" + (ES ? "terms_es.json" : "terms.json")).then(function (r) { return r.json(); }).then(function (a) {
          if (!a[key]) return "";
          return '<section class="qa-card"><h4>' + esc(q[key] || "") + "</h4><p>" + esc(a[key]) + "</p></section>";
        });
      }).catch(function () { return ""; });
    }
    function offCard(list, raw) {
      var c0 = list.length === 1 ? ((nameIndex().core[list[0]] || [])[0] || "") : "";
      var link = list.length === 1 && c0 && new RegExp("\\b(in|near|en|at|around)\\s+(the\\s+)?" + c0, "i").test(norm(raw)) ? '<li><a href="' + BASE + (ES ? "es/distrito/" : "district/") + DATA.ids[list[0]] + '/">' + tr("Special education figures for ", "Cifras de educación especial de ") + esc(DATA.names[list[0]][0]) + "</a></li>" : "";
      return '<section class="qa-card qa-soft"><h4>' + tr("That one is outside what I can answer", "Eso queda fuera de lo que puedo responder") + "</h4><p>" +
        tr("IDEA Atlas only knows about special education: the students it serves, where they learn, how they leave school, discipline, spending, and the guides for families. Here is what you can ask instead:",
           "IDEA Atlas solo sabe de educación especial: los estudiantes que atiende, dónde aprenden, cómo terminan la escuela, la disciplina, el gasto y las guías para familias. Esto es lo que puede preguntar:") +
        '</p>' + (link ? '<ul class="qa-links">' + link + "</ul>" : "") + '<ul class="qa-chips">' + tryList(true) + "</ul></section>";
    }
    function tryList(chips) {
      var ex = ES ? ["Graduación en Houston ISD", "¿Qué es un plan 504?", "La escuela manda a mi hijo a casa temprano", "Comparar Dallas ISD y Houston ISD"] : ["Graduation in Houston ISD", "What is a 504 plan?", "The school keeps sending my son home early", "Compare Dallas ISD and Houston ISD"];
      return ex.map(function (q) { return '<li><button type="button" class="' + (chips ? "qa-chip" : "link-btn") + '" data-qa-try>' + esc(q) + "</button></li>"; }).join("");
    }
    function suggestCard(i, left) {
      return '<section class="qa-card qa-soft"><h4>' + tr("Did you mean the school district ", "¿Quiso decir el distrito escolar ") + esc(DATA.names[i][0]) + tr("?", "?") + "</h4><p>" +
        tr("I found a district by that name in ", "Encontré un distrito con ese nombre en ") + esc(place(i)) + tr(", but I am not sure that is what you asked about", ", pero no estoy seguro de que sea lo que preguntó") +
        (left.length ? tr(" (I don't know the word “", " (no conozco la palabra «") + esc(left.slice(0, 2).join(" ")) + tr("”)", "»)") : "") + ".</p>" +
        '<p><button type="button" class="secondary" data-qa-pick="' + DATA.ids[i] + '">' + tr("Show figures for ", "Ver las cifras de ") + esc(DATA.names[i][0]) + "</button></p></section>";
    }
    function chooseBlock(group, keys, question) {
      return '<section class="qa-card"><h4>' + tr("Choose a district", "Elija un distrito") + "</h4><ul class=\"qa-choices\">" +
        group.slice(0, 10).map(function (i) {
          return '<li><button type="button" class="link-btn" data-qa-pick="' + DATA.ids[i] + '">' + esc(DATA.names[i][0]) + "</button> <span class=\"sub\">" + esc(place(i)) + "</span></li>";
        }).join("") + "</ul>" + (group.length > 10 ? "<p class=\"hint\">" + tr("Add the state to narrow it down, for example “Springfield, Illinois”.", "Agregue el estado para precisar, por ejemplo «Springfield, Illinois».") + "</p>" : "") + "</section>";
    }
    var lastKeys = null, lastNation = false, ALTS = [], LAST = null, LEFT = [], ALLPH = null;
    // Every phrase that names a topic, an intent, or a kind of question: removed before looking for place names.
    function allPhrases() {
      if (ALLPH) return ALLPH;
      var out = [], walk = function (o) { if (typeof o === "string") out.push(norm(o)); else if (Array.isArray(o)) o.forEach(walk); else if (o && typeof o === "object") Object.keys(o).forEach(function (k) { walk(o[k]); }); };
      [QA.topics, QA.groupWords, QA.enrollWords, QA.catWords, QA.unsupported, QA.intents, QA.rankWords, QA.trendWords, QA.nationWords, QA.offtopic, QA.sectionWords].forEach(walk);
      ALLPH = out.filter(function (x) { return x; }).sort(function (a, b) { return b.length - a.length; });
      return ALLPH;
    }
    function placeWords(nt) {
      var t2 = nt; allPhrases().forEach(function (ph) { while ((" " + t2 + " ").indexOf(" " + ph + " ") >= 0) t2 = strip(t2, ph); });
      return t2.split(" ").filter(function (w) { return w && !/^\d+$/.test(w); });
    }
    // "Plano, TX vs Arlington, TN": read each named place with its own state.
    var CSPLIT = /\s*(?:;|&|\+|\bvs\.?|\bversus\b|\bcompared (?:to|with)\b|\bcompare(?:d)? to\b|\bagainst\b|\band\b|\bor\b|\bcomparado con\b|\bcomparar con\b|\bcontra\b|\bfrente a\b|\by\b|\bo\b|,)\s*/i;
    function chunkPlaces(raw) {
      var r = " " + raw + " ";
      // keep "Name, ST" and "Name, State" together
      r = r.replace(/,\s*([A-Za-z]{2})(?=$|[\s,.)?!;:])/g, function (m0, c) { return ABBR[c.toUpperCase()] ? " @" + c.toUpperCase() : m0; });
      Object.keys(STATES).forEach(function (f) { [STATES[f][1], ST_ES[STATES[f][1]] || STATES[f][1]].forEach(function (n) {
        r = r.replace(new RegExp(",\\s*(" + n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")(?=$|[\\s,.)?!;:])", "gi"), " @" + STATES[f][0]);
      }); });
      r = r.replace(/(@[A-Z]{2})\s+(?=\S)/g, "$1 ; ");
      var chunks = r.split(CSPLIT).map(function (x) { return x.trim(); }).filter(function (x) { return x; });
      var found = [];
      chunks.forEach(function (c) {
        var code = (c.match(/@([A-Z]{2})/) || [])[1] || "", c2 = c.replace(/@[A-Z]{2}/g, " ");
        var nt = norm(c2);
        if (!code) { var sh = findState(c2, nt); if (sh && !sh.weak) { code = sh.code; nt = strip(nt, sh.phrase); } }
        findStates(nt).forEach(function (x) { nt = strip(nt, x.phrase); });
        var w = placeWords(nt); if (!w.length) return;
        var ms = findDistricts(w, code, c2);
        if (!ms.length && code) ms = findDistricts(w, "", c2);
        ms.forEach(function (g) { found.push(g); });
      });
      return found;
    }
    // Glossary entries from the guides, with the guide and section they come from.
    var GLOSS = null;
    function glossary() {
      if (GLOSS) return GLOSS;
      GLOSS = [];
      (GUIDES || []).forEach(function (g) { g.s.forEach(function (s) { (s.e || []).forEach(function (e) {
        var term = e[0], keys = [], main = norm(term.replace(/\([^)]*\)/g, " ")), inner = (term.match(/\(([^)]*)\)/) || [])[1];
        keys.push(main); if (inner) inner.split(/,\s*/).forEach(function (x) { keys.push(norm(x)); });
        keys.push(norm(term.replace(/^(a|an|the|el|la|los|las|un|una)\s+/i, "")));
        GLOSS.push({t: term, d: e[1], u: g.u + (s.id ? "#" + s.id : ""), g: g.t, keys: keys.filter(function (x) { return x; }), gl: /^(glossary|glosario)$/.test(g.r)});
      }); }); });
      return GLOSS;
    }
    function glossFind(x) {
      x = norm(x).replace(/^(a|an|the|el|la|los|las|un|una|about|sobre)\s+/, "").trim(); if (!x) return null;
      var tries = [x];
      QA.glossAlias.forEach(function (al) { if (al[0].indexOf(x) >= 0) tries = tries.concat(al.slice(1)); });
      var best = null;
      tries.forEach(function (x) {
      glossary().forEach(function (e) {
        var sc = 0;
        e.keys.forEach(function (k) {
          if (k === x) sc = Math.max(sc, 10);
          else if (k.split(" ").length > 1 && (" " + x + " ").indexOf(" " + k + " ") >= 0) sc = Math.max(sc, 6);
          else if (x.split(" ").length > 1 && (" " + k + " ").indexOf(" " + x + " ") >= 0) sc = Math.max(sc, 5);
        });
        if (sc && e.gl) sc += 1;
        if (sc && (!best || sc > best.sc)) best = {e: e, sc: sc};
      });
      });
      if (!best && / (o|or|y|and|u) /.test(x)) { var pp = x.split(/ (?:o|or|y|and|u) /); for (var q = 0; q < pp.length; q++) { var bq = glossFind(pp[q]); if (bq) return bq; } }
      return best ? best.e : null;
    }
    // "what is FAPE", "define child find", "IEE meaning", "difference between an IEP and a 504"
    var NOFALLBACK = false;
    function glossQuestion(text) {
      var m, hits = [];
      if ((m = text.match(/\b(?:difference between|differences between|diferencia entre|diferencias entre)\s+(.+?)\s+(?:and|y|vs|versus)\s+(.+)$/)) ||
          (m = text.match(/^(?:what is |whats |what s )?(?:an? |the )?(.{2,40}?)\s+(?:vs|versus)\s+(?:an? |the )?(.{2,40}?)(?: difference| differences)?$/)) ||
          (m = text.match(/^(?:is )?(?:an? |the )?(.{2,30}?)\s+the same (?:thing )?as\s+(?:an? |the )?(.{2,30})$/)) ||
          (m = text.match(/^(?:es lo mismo )?(?:un |una |el |la )?(.{2,30}?)\s+(?:que|o)\s+(?:un |una |el |la )?(.{2,30})$/))) {
        var a = glossFind(m[1].replace(/\b(difference|differences|which is better|cual es mejor|es lo mismo)\b/g, "")), b = glossFind(m[2].replace(/\b(difference|differences|which is better|which one|cual es mejor|diferencia)\b/g, ""));
        if (a && b && a !== b) return [a, b];
      }
      text = text.replace(/^(?:i got an? |i got the |i received an? |the letter says |the school sent (?:me )?an? |they gave me an? |me dieron una? |recibi una? )/, "")
                 ;
      var lead = text.match(/^(?:explicame|expliqueme|explique|can you explain|please explain|explain|i don t understand|i dont understand|no entiendo|what exactly is)\s+(?:what |que |lo que )?(?:is |es |son |means? |significa )?(.+)$/);
      if (lead) { var el = glossFind(lead[1]); if (el) return [el]; text = lead[1]; }
      var tail = text.match(/^(.+?)\s+(?:what is it|what is that|what s that|whats that|what does it mean|what does that mean(?: for me)?|is what|que es eso|que es|que significa eso|que significa)$/);
      if (tail) {
        var tw = tail[1].split(" ");
        for (var n = Math.min(5, tw.length); n >= 1; n--) { var et = glossFind(tw.slice(tw.length - n).join(" ")); if (et) return [et]; }
      }
      var pats = [/^(?:what is|what s|whats|what are|what was|what does|what do|who is on|who s on|who are|what counts as|what is considered|quienes forman|quien forma|quienes estan en|que cuenta como|define|definition of|meaning of|explain|can you explain|please explain|tell me what|i don t understand|i dont understand|what exactly is|what s the meaning of|que es|que son|que significa|significado de|definicion de|explique|expliqueme|explicame|no entiendo|que quiere decir)\s+(.+?)(?:\s+(?:mean|means|stand for|stands for|significa|quiere decir|is|in special education|en educacion especial))?$/,
                  /^(.+?)\s+(?:meaning|definition|definicion|significado|mean|means|stand for|stands for|explained)$/];
      for (var k = 0; k < pats.length; k++) { if ((m = text.match(pats[k]))) { var e = glossFind(m[1]); if (e) hits.push(e); break; } }
      if (!hits.length && text.split(" ").length <= 4 && !NOFALLBACK) { var e2 = glossFind(text); if (e2 && e2.keys.some(function (x) { return x.split(" ").length > 1 || x.length <= 5; })) hits.push(e2); }
      return hits;
    }
    function glossCard(list) {
      return '<section class="qa-card qa-def">' + list.map(function (e) {
        return '<h4>' + esc(e.t) + '</h4><p>' + esc(e.d) + '</p>';
      }).join("") + '<p class="qa-more"><a href="' + list[0].u + '">' + tr("More words like this in “", "Más palabras como esta en «") + esc(list[0].g) + tr("”", "»") + "</a></p></section>";
    }
    // Learning loop: counts carry only the kind of answer and the button pressed. A question's words are sent only when the
    // visitor presses "Send this question", and obvious personal details (emails, phone numbers, long numbers) are removed first.
    function count(path, title) {
      try { if (window.goatcounter && window.goatcounter.count) { window.goatcounter.count({path: path, title: title, event: true}); return true; } } catch (e) {}
      return false;
    }
    function scrub(q) {
      return q.replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, "[email]").replace(/\+?\d[\d\s().-]{7,}\d/g, "[number]").replace(/\b\d{6,}\b/g, "[number]").slice(0, 200);
    }
    function answer(raw, pickId, dry) {
      var text = norm(raw), parts = [], notes = [], summary = "", kind = "nomatch"; ALTS = []; LEFT = [];
      var both = function (o) { return o[0].concat(o[1]); };
      // 0. nicknames of large districts ("NYC", "LAUSD", "Philly"), unless another state is named
      var aliasList = [];
      QA.aliases.slice().sort(function (a, b) { return Math.max.apply(null, b[0].map(function (x) { return x.length; })) - Math.max.apply(null, a[0].map(function (x) { return x.length; })); }).forEach(function (al) {
        al[0].slice().sort(function (a, b) { return b.length - a.length; }).some(function (ph) {
          if ((" " + text + " ").indexOf(" " + ph + " ") < 0) return false;
          var tmp = strip(text, ph), st2 = findState(raw, tmp);
          if (st2 && st2.code !== al[1]) return false;
          for (var i = 0; i < DATA.ids.length; i++) if (DATA.names[i][1] === al[1] && DATA.names[i][0] === al[2]) { if (aliasList.indexOf(i) < 0) aliasList.push(i); break; }
          text = tmp; return true;
        });
      });
      var enroll = has(text, both(QA.enrollWords)), cat = has(text, both(QA.catWords)), unsup = has(text, both(QA.unsupported));
      // Topics answered from their own district-page sections (AP, gifted, bullying, counselors, algebra, held back).
      var secs = [], secPh = [];
      Object.keys(QA.sectionWords).forEach(function (k) {
        if (!has(text, both(QA.sectionWords[k]))) return;
        secs.push(k); both(QA.sectionWords[k]).forEach(function (p) { if ((" " + text + " ").indexOf(" " + p + " ") >= 0 && secPh.indexOf(p) < 0) secPh.push(p); });
      });
      if (secs.length) {
        if (unsup && QA.sectionCovers.indexOf(unsup) >= 0) unsup = "";
        if (enroll && secPh.some(function (p) { return (" " + p + " ").indexOf(" " + enroll + " ") >= 0; })) enroll = "";
      }
      var intent = {}; Object.keys(QA.intents).forEach(function (k) { var h = has(text, both(QA.intents[k])); if (h) intent[k] = h; });
      // 1. what topics were asked about
      var keys = [], t = text;
      if (enroll) t = strip(t, enroll);
      if (cat) t = strip(t, cat);
      if (unsup) t = strip(t, unsup);
      secPh.sort(function (a, b) { return b.length - a.length; }).forEach(function (p) { while ((" " + t + " ").indexOf(" " + p + " ") >= 0) t = strip(t, p); });
      var phrases = [];
      Object.keys(QA.topics).forEach(function (k) { QA.topics[k][L].concat(L ? QA.topics[k][0] : QA.topics[k][1]).forEach(function (p) { phrases.push([p, "m", k]); }); });
      Object.keys(QA.groupWords).forEach(function (g) { QA.groupWords[g][L].concat(L ? QA.groupWords[g][0] : QA.groupWords[g][1]).forEach(function (p) { phrases.push([p, "g", g]); }); });
      phrases.sort(function (a, b) { return b[0].length - a[0].length; });
      var groupsHit = [];
      phrases.forEach(function (ph) {
        var p = norm(ph[0]); if (!p) return;
        if ((" " + t + " ").indexOf(" " + p + " ") >= 0) {
          t = strip(t, p);
          if (ph[1] === "m") { (ph[2] === "oos_idea" ? QA.groups.suspension : [ph[2]]).forEach(function (k) { if (keys.indexOf(k) < 0) keys.push(k); }); }
          else if (groupsHit.indexOf(ph[2]) < 0) groupsHit.push(ph[2]);
        }
      });
      groupsHit.forEach(function (g) { if (g !== "overview") QA.groups[g].forEach(function (k) { if (keys.indexOf(k) < 0) keys.push(k); }); });
      if (enroll) { keys.unshift("_enroll"); if (keys.indexOf("id_rate") < 0) keys.splice(1, 0, "id_rate"); }
      if (cat && keys.indexOf("id_rate") < 0) keys.push("id_rate");
      // "Do kids with IEPs take AP classes?": the IEP words name the students the section is about, not a second question.
      if (secs.length && keys.every(function (k) { return k === "id_rate" || k === "_enroll"; })) keys = [];
      Object.keys(intent).forEach(function (k) { both(QA.intents[k]).forEach(function (ph) { if ((" " + t + " ").indexOf(" " + ph + " ") >= 0) t = strip(t, ph); }); });
      var rank = has(t, both(QA.rankWords)), legal = has(text, both(QA.legalWords)), trend = has(t, both(QA.trendWords)), nation = has(t, both(QA.nationWords));
      var off = has(text, both(QA.offtopic)); if (off) t = strip(t, off);
      var defKey = "";
      Object.keys(QA.definitions).some(function (k) { if (has(text, both(QA.definitions[k]))) { defKey = k; return true; } return false; });
      if (!defKey && /^(what is|what s|whats|what are|what does|define|que es|que son|que significa)\b/.test(text)) {
        if (/\biep\b/.test(text)) defKey = "iep"; else if (/\b504\b/.test(text)) defKey = "504"; else if (/\bidea\b/.test(text)) defKey = "idea";
      }
      // 2. where: ZIP, state, districts
      var zips = text.match(/\b\d{5}\b/g) || [], zip = zips[0];
      var stHit = findState(raw, text), allStates = findStates(text);
      var rest = t;
      zips.forEach(function (z) { rest = strip(rest, z); });
      if (stHit) rest = strip(rest, stHit.phrase);
      allStates.forEach(function (x) { rest = strip(rest, x.phrase); });
      [rank, legal, trend, nation].forEach(function (x) { if (x) rest = strip(rest, x); });
      var stop = {}; QA.stop.forEach(function (w) { stop[w] = 1; });
      var words = rest.split(" ").filter(function (w) { return w && !/^\d+$/.test(w); });
      if (stHit && stHit.weak) {
        var fl = {}; QA.filler.concat(QA.stop).forEach(function (x) { fl[x] = 1; });
        if (!keys.length || words.some(function (w) { return !fl[w]; })) { words = (stHit.phrase + " " + words.join(" ")).trim().split(" "); stHit = null; }
      }
      var zipP = zips.length ? Promise.all(zips.map(function (z) { return fetch(BASE + "data/zip/" + z.slice(0, 2) + ".json").then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }); }))
        .then(function (all) { var m = {}; all.forEach(function (o) { Object.keys(o).forEach(function (k) { m[k] = o[k]; }); }); return m; }) : Promise.resolve(null);
      return Promise.all([zipP, guides()]).then(function (res) {
        var zl = res[0], list = aliasList.slice(), ambiguous = null;
        if (pickId) list = [INDEX[pickId]];
        else {
          if (zl) zips.forEach(function (z) {
            (zl[z] || []).filter(function (x) { return x[0] in INDEX; }).slice(0, zips.length > 1 ? 1 : 4).forEach(function (x) { if (list.indexOf(INDEX[x[0]]) < 0) list.push(INDEX[x[0]]); });
          });
          var ments = words.length ? findDistricts(words, stHit && stHit.code, raw) : [];
          if (!ments.length && words.length && stHit && stHit.len === 2) ments = findDistricts(words, "", raw);
          var left = LEFT.slice();
          var multi = CSPLIT.test(" " + raw + " ") && (allStates.length >= 2 || /,\s*[A-Za-z]{2}\b/.test(raw) || intent.compare || /\b(vs|versus|contra|compar)/i.test(raw) || ments.length >= 2 || ments.some(function (g) { return g.length > 1; }));
          if (multi) {
            ALTS = [];
            var cm = chunkPlaces(raw), singles = cm.filter(function (g) { return g.length === 1; }).length;
            if (singles >= 2 || (cm.length >= 2 && singles > ments.filter(function (g) { return g.length === 1; }).length)) { ments = cm; left = []; }
          }
          ments.forEach(function (g) {
            if (g.length === 1) { if (list.indexOf(g[0]) < 0) list.push(g[0]); }
            else if (!ambiguous) ambiguous = g;
          });
        }
        NOFALLBACK = keys.length > 0;
        var first = norm(raw.split(/[.?!;]\s+|\s+\(|\s+-\s+/)[0] || raw);
        var gloss = (!list.length && !zips.length) || first !== text || /\b(meaning|definition|define|mean|means|stand for|stands for|significa|significado|definicion|explique|expliqueme|explicame|explain|understand|entiendo|exactly|what is|whats|what s|que es)\b/.test(text) || /^(what is|whats|what s|what are|what does|who is|who are|define|meaning|explain|can you explain|que es|que son|que significa|que quiere decir|quienes)/.test(first) ? glossQuestion(first !== text ? first : text) : [];
        if (!gloss.length && first !== text && !zips.length) gloss = glossQuestion(text);
        if (gloss.length && first === text && (stHit || allStates.length) && !/^(what is|whats|what s|what does|define|meaning|explain|que es|que significa)/.test(text)) gloss = [];
        if (gloss.length) { if (!pickId) { list = list.filter(function (i) { return aliasList.indexOf(i) >= 0; }); ambiguous = null; } if (!/\b(in|en)\b/.test(text)) { keys = []; nation = ""; } }
        // On a district or state page, a question without a place is about that place ("graduation here").
        var ctxUsed = false;
        if (!pickId && !list.length && !ambiguous && !stHit && !allStates.length && !zips.length && !nation && !gloss.length && !off && !defKey &&
            !Object.keys(intent).some(function (k) { return ["compare", "greet", "thanks"].indexOf(k) < 0; })) {
          var pm = location.pathname.match(/\/(?:district|distrito)\/([^\/]+)\/?$/), sm = location.pathname.match(/\/(?:state|estado)\/([^\/]+)\/?$/);
          if (pm && INDEX[pm[1]] != null) { list = [INDEX[pm[1]]]; ctxUsed = true; }
          else if (sm) Object.keys(STATES).some(function (f) {
            var sl = [norm(STATES[f][1]).replace(/ /g, "-"), norm(ST_ES[STATES[f][1]] || STATES[f][1]).replace(/ /g, "-")];
            if (sl.indexOf(sm[1]) >= 0) { stHit = {code: STATES[f][0], fips: f, len: 0, phrase: ""}; ctxUsed = true; return true; } return false;
          });
        }
        var pmc = location.pathname.match(/\/(?:district|distrito)\/([^\/]+)\/?$/);
        if (!pickId && pmc && INDEX[pmc[1]] != null && list.length >= 1 && list.length < 4 && list.indexOf(INDEX[pmc[1]]) < 0 &&
            (intent.compare || /\b(compare|compared|comparison|vs|versus|against|comparar|comparado|comparacion|contra|frente)\b/.test(text))) { list.unshift(INDEX[pmc[1]]); ctxUsed = true; }
        // A place name with words the atlas does not know ("how do I cook rice"): ask before showing a district's figures.
        var suggest = !ctxUsed && !pickId && list.length === 1 && aliasList.indexOf(list[0]) < 0 && !zips.length && !keys.length && !stHit && !Object.keys(intent).length && !legal && !cat && !unsup && !rank && !trend && !gloss.length && !secs.length && left.length >= 1;
        if (off && !keys.length && !legal && !gloss.length && !cat) { kind = "offtopic"; }
        if (!keys.length && pickId && lastKeys) keys = lastKeys;
        lastKeys = keys.slice();
        var showKeys = keys.length ? keys : QA.groups.overview;
        var hintRels = [], rxRels = [];
        var rxMore = [];
        QA.hintRx.forEach(function (h) { if (h[0].test(" " + text + " ")) (ES ? h[2] : h[1]).forEach(function (r, k) { if (k === 0) { if (rxRels.indexOf(r) < 0) rxRels.push(r); } else if (rxMore.indexOf(r) < 0) rxMore.push(r); }); });
        rxMore.forEach(function (r) { if (rxRels.indexOf(r) < 0) rxRels.push(r); });
        QA.guideHints.forEach(function (h) { if (has(text, h[0].concat(h[1]))) { var r = ES ? h[3] : h[2]; if (r && hintRels.indexOf(r) < 0) hintRels.push(r); } });
        var listHints = hintRels.slice();
        rxRels.concat(listHints).forEach(function (r) { if (hintRels.indexOf(r) < 0) hintRels.push(r); });
        hintRels.sort(function (a, b) { return (rxRels.indexOf(a) < 0 ? 99 : rxRels.indexOf(a)) - (rxRels.indexOf(b) < 0 ? 99 : rxRels.indexOf(b)); });
        // Someone describing their own situation: the guides come first, and a place name only counts when it is clearly named.
        var fl2 = {}; QA.filler.concat(QA.stop, QA.generic).forEach(function (x) { fl2[x] = 1; });
        var odd = text.split(" ").filter(function (w) { return w.length > 2 && !fl2[w] && !/^\d+$/.test(w); }).length;
        var story = (!!legal && (hintRels.length > 0 || odd >= 3)) || (text.split(" ").length >= 7 && hintRels.length > 0 && odd >= 4 &&
          /\b(my|our|i|we|im|mi|mis|nuestro|nuestra|nuestros|yo|they|ellos|the school|la escuela|could|should|do i|is it|pueden|puede|debo|tengo|es legal|nos|teacher|maestra|maestro)\b/.test(text.replace(/\b(give|show|tell|send) me\b|\b(can|could) you\b|\bi (live|am) in\b|\bmy kids (go|attend)\b|\bwe (live|are) in\b/g, " ")));
        if (story && !pickId) {
          var named = function (i) {
            var c = (nameIndex().core[i] || [])[0] || ""; if (!c) return false;
            var rx = new RegExp("\\b(in|en|at|from|de|near|to|a|for|about|of|district|distrito|county|condado)\\s+(the\\s+)?" + c, "i");
            return rx.test(norm(raw)) || new RegExp("(^|[^A-Za-z])" + c.charAt(0).toUpperCase() + c.slice(1)).test(raw.normalize("NFD").replace(/[\u0300-\u036f]/g, "")) || /,\s*[A-Z]{2}\b/.test(raw);
          };
          list = list.filter(function (i) { return ctxUsed || aliasList.indexOf(i) >= 0 || zips.length || named(i); });
          if (ambiguous && !ambiguous.some(named)) ambiguous = null;
        }
        if (story || hintRels.length) suggest = false;
        if (defKey && (stHit || allStates.length || list.length || zips.length) && !/^(what is|whats|what s|what does|define|meaning|explain|que es|que significa)/.test(text)) defKey = "";
        if (cat && hintRels.length && !list.length && !stHit && !nation && keys.length === 1 && keys[0] === "id_rate") keys = [];
        if (kind === "offtopic" && (story && hintRels.length)) kind = "nomatch";
        if (/\b(send|sends|sending|sent|kick|kicks|kicking|kicked)\b.*\b(home|out)\b|\b(manda|mandan|envia|envian|sacan|saca)\b.*\b(casa|fuera)\b|\b(home|casa) (early|temprano)\b/.test(text)) {
          var dr = ES ? "disciplina" : "discipline"; if (hintRels.indexOf(dr) < 0) hintRels.unshift(dr);
        }
        var intentOnly = Object.keys(intent).length && !keys.length && !list.length && !stHit && !legal && !hintRels.length && !cat && !unsup;
        if (gloss.length) hintRels = hintRels.filter(function (r) { return !/^(glossary|glosario)$/.test(r); });
        var quiet = kind === "offtopic" || suggest || (gloss.length && !legal && !hintRels.length);
        var placeAnswer = list.length || stHit || allStates.length || nation;
        // Words beyond a place and a topic ("handcuff", "45 days", "alternative school") mean the person is asking about a situation.
        var nameToks = {}; list.forEach(function (i) { (nameIndex().full[i] || []).forEach(function (w) { nameToks[w] = 1; }); });
        var stWords = {}; Object.keys(STATES).forEach(function (f) { norm(STATES[f][1] + " " + (ST_ES[STATES[f][1]] || "")).split(" ").forEach(function (w) { stWords[w] = 1; }); });
        var extra = placeWords(text).filter(function (w) { return w.length > 2 && !fl2[w] && !nameToks[w] && !stWords[w] && (!stHit || w !== stHit.phrase); });
        var situational = story || (rxRels.length > 0 && extra.length >= 1 && text.split(" ").length >= 6);
        // "How many kids with IEPs take AP classes in Newark" asks for figures, not about a situation.
        if (secs.length && placeAnswer && !story && /\b(how many|how often|percent|percentage|share|rate|rates|number|figures|data|stats|statistics|do (kids|students|children)|are (kids|students|children)|take|taking|enrolled|participate|access|cuantos|cuantas|porcentaje|cifras|datos|tasa|estadisticas|toman|participan|estan en|tienen acceso)\b/.test(text)) situational = false;
        var secOnly = secs.length > 0 && !keys.length, secAbout = false;
        var gRes = (ambiguous && !list.length && !story) || intentOnly || quiet ? [] : (legal || situational || listHints.length || (hintRels.length && !placeAnswer) || (!list.length && !stHit && !nation && !keys.length && !defKey && text.split(" ").length > 4) || (keys.length && !list.length && !stHit && !nation && !defKey)) ? guideSearch(text, hintRels) : [];
        var defP = defKey && !gloss.length && kind !== "offtopic" ? termBlock(defKey) : Promise.resolve("");
        var secTargets = secs.length && kind !== "offtopic" && !suggest && !(ambiguous && !list.length) ? list.slice(0, 4) : [];
        var secP = secTargets.length ? Promise.all(secTargets.map(function (i) { return sectionLines(i, secs, text); })) : Promise.resolve(null);
        var secPush = function (i) { var d = secData && secData[secTargets.indexOf(i)]; if (d) secIds(secs).forEach(function (sid) { parts.push(sectionCard(i, sid, d[sid] || [])); }); };
        var secData = null;
        return Promise.all([defP, secP]).then(function (pr) {
          var defHTML = pr[0]; secData = pr[1];
          if (defHTML) parts.push(defHTML);
          if (gloss.length) parts.push(glossCard(gloss));
          if (rank && kind !== "offtopic") notes.push(tr("IDEA Atlas does not rank or grade districts. The figures describe what was reported, not the quality of a district's services, so the closest answer is to show where a district sits next to the typical district.",
                                   "IDEA Atlas no clasifica ni califica a los distritos. Las cifras describen lo que se informó, no la calidad de los servicios, así que la respuesta más cercana es mostrar dónde está un distrito junto al distrito típico."));
          if (legal) notes.push(tr("This is general information, not legal advice. The guides below explain what the law requires and the steps families can take.",
                                    "Esto es información general, no asesoría legal. Las guías de abajo explican lo que exige la ley y los pasos que pueden tomar las familias."));
          if (kind === "offtopic") {
            parts.push(offCard(list, raw));
            summary = tr("That question is outside what IDEA Atlas covers.", "Esa pregunta está fuera de lo que cubre IDEA Atlas.");
          } else if (suggest) {
            kind = "suggest"; parts.push(suggestCard(list[0], left));
            summary = tr("Did you mean " + DATA.names[list[0]][0] + "?", "¿Quiso decir " + DATA.names[list[0]][0] + "?");
          } else if (ambiguous && !list.length) {
            kind = "choose"; parts.push(chooseBlock(ambiguous, showKeys, raw)); summary = tr("Several districts match. Choose one.", "Varios distritos coinciden. Elija uno.");
          } else if (list.length >= 2) {
            if (ambiguous) notes.push(tr("One name matched several districts, so it was left out. Add the state to include it.", "Un nombre coincidió con varios distritos y se dejó fuera. Agregue el estado para incluirlo."));
            if (list.length > 4) notes.push(tr("Up to four districts fit side by side, so the first four are shown.", "Caben hasta cuatro distritos lado a lado, así que se muestran los primeros cuatro."));
            kind = "compare"; if (!secOnly) parts.push(compareTable(list.slice(0, 4), showKeys)); list.slice(0, 4).forEach(secPush);
            summary = tr("Comparison of ", "Comparación de ") + list.slice(0, 4).length + tr(" districts.", " distritos.");
          } else if (list.length === 1 && !(allStates.length >= 2 && !pickId)) {
            kind = "district"; if (!secOnly) parts.push(districtBlock(list[0], showKeys)); secPush(list[0]);
            if (trend) parts.push('<p class="qa-more">' + tr("Trend lines for this district are on its profile, and national and state trends are on the ", "Las tendencias de este distrito están en su perfil, y las del país y los estados en la página de ") +
              '<a href="' + BASE + (ES ? "es/historia/" : "history/") + '">' + tr("History page", "Historia") + "</a>.</p>");
            summary = tr("Figures for ", "Cifras de ") + DATA.names[list[0]][0] + ".";
          } else if (secOnly && !gloss.length && !story) {
            kind = "info"; secAbout = true; secIds(secs).forEach(function (sid) { parts.push(sectionAbout(sid)); });
            summary = tr("Where to find these figures.", "Dónde encontrar estas cifras.");
          } else if (allStates.length >= 2) {
            kind = "states"; parts.push('<section class="qa-card"><h4>' + (function (a) { return a.length > 1 ? a.slice(0, -1).join(", ") + tr(" and ", " y ") + a[a.length - 1] : a[0]; })(allStates.slice(0, 4).map(function (x) { return esc(stName(x.code)); })) + "</h4>" + stateCompare(allStates.slice(0, 4), showKeys) + "</section>");
            summary = tr("State comparison.", "Comparación de estados.");
          } else if (stHit && (keys.length || !defKey)) {
            kind = "state"; parts.push(stateBlock(stHit.code, stHit.fips, showKeys)); summary = tr("Figures for ", "Cifras de ") + stName(stHit.code) + ".";
          } else if (nation || (keys.length && !defKey && !gloss.length && !legal && !hintRels.length && !intent.history && !intent.report && !intent.download)) {
            kind = "nation"; parts.push(nationBlock(showKeys)); summary = tr("National figures.", "Cifras nacionales.");
            if (!nation) notes.push(tr("To see one district, add its name or ZIP code, for example “suspensions in 07042”.", "Para ver un distrito, agregue su nombre o código postal, por ejemplo «suspensiones en 07042»."));
          }
          if (/\bnew york city\b|\bnyc\b|ciudad de nueva york/.test(text) && !list.length) notes.push(tr("New York City reports its figures through 32 geographic districts plus citywide programs. Search for “New York City Geographic District” to see them.",
            "La ciudad de Nueva York informa sus cifras por medio de 32 distritos geográficos y programas de toda la ciudad. Busque «New York City Geographic District» para verlos."));
          zips.forEach(function (z) { if (zl && !(zl[z] || []).length) notes.push(tr("No district was found for ZIP code " + z + ".", "No se encontró ningún distrito para el código postal " + z + ".")); });
          ALTS.forEach(function (a) {
            if (list.indexOf(a.pick) < 0) return;
            parts.push('<p class="qa-more">' + tr("Other districts named like ", "Otros distritos con un nombre parecido a ") + esc(DATA.names[a.pick][0]) + ": " +
              a.alts.map(function (i) { return '<button type="button" class="link-btn" data-qa-pick="' + DATA.ids[i] + '">' + esc(DATA.names[i][0]) + " (" + esc(stName(DATA.names[i][1])) + ")</button>"; }).join(", ") + ".</p>");
          });
          var H = function (en, es) { return tr(en, es); }, home = BASE + (ES ? "es/" : "");
          if (cat) notes.push(H("Counts by disability category, such as autism or specific learning disabilities, are on each district's profile, in the section on federal categories.",
                                "Las cifras por categoría de discapacidad, como autismo o discapacidades específicas de aprendizaje, están en el perfil de cada distrito, en la sección de categorías federales.") +
            (list.length === 1 ? ' <a href="' + BASE + (ES ? "es/distrito/" : "district/") + DATA.ids[list[0]] + '/#categories">' + H("Open the categories for ", "Abrir las categorías de ") + esc(DATA.names[list[0]][0]) + "</a>." : ""));
          if (unsup) notes.push(H("IDEA Atlas does not have figures on " + esc(unsup) + ". It covers who receives special education services, where students learn, graduation and dropping out, discipline, restraint and seclusion, Section 504 plans, advanced courses and gifted programs, bullying, support staff, Algebra I, being held back, spending, and child poverty.",
                                  "IDEA Atlas no tiene cifras sobre " + esc(unsup) + ". Cubre quiénes reciben servicios de educación especial, dónde aprenden, la graduación y el abandono escolar, la disciplina, la sujeción y el aislamiento, los planes 504, los cursos avanzados y programas para dotados, el acoso escolar, el personal de apoyo, Álgebra I, la repetición de grado, el gasto y la pobreza infantil."));
          var slugOf = function (fips) { return norm(ES ? (ST_ES[STATES[fips][1]] || STATES[fips][1]) : STATES[fips][1]).replace(/ /g, "-"); };
          if (intent.about) parts.push(linkCard(H("Where the figures come from", "De dónde vienen las cifras"),
            H("Every figure comes from public federal data: the IDEA reports states file each year, the Civil Rights Data Collection, the Census Bureau's finance and poverty estimates, and school district directories. Each figure shows its own school year. The atlas is checked monthly and rebuilt when agencies post new files.",
              "Todas las cifras vienen de datos federales públicos: los informes de IDEA que presentan los estados cada año, la Recopilación de Datos de Derechos Civiles, las estimaciones de finanzas y pobreza de la Oficina del Censo y los directorios de distritos escolares. Cada cifra indica su año escolar. El atlas se revisa cada mes y se actualiza cuando las agencias publican archivos nuevos."),
            [[BASE + (ES ? "es/acerca-de-los-datos/" : "methods/") + "#sources", H("Sources and school years", "Fuentes y años escolares")], [BASE + (ES ? "es/acerca-de-los-datos/" : "methods/"), H("How every figure is made", "Cómo se hace cada cifra")]]));
          if (intent.error) parts.push(linkCard(H("Report a figure that looks wrong", "Informar una cifra que parece incorrecta"),
            H("Figures are shown as the agencies reported them, and agencies sometimes revise files. If a figure looks wrong, please say which district and which figure.", "Las cifras se muestran tal como las informaron las agencias, que a veces corrigen sus archivos. Si una cifra parece incorrecta, diga qué distrito y qué cifra."),
            [["https://www.sumanrath.org/contact/", H("Contact page", "Página de contacto")]]));
          if (intent.contact && !intent.error) parts.push(linkCard(H("Get in touch", "Escríbame"), H("Questions, corrections, and ideas are welcome through the contact page.", "Las preguntas, correcciones e ideas son bienvenidas por la página de contacto."), [["https://www.sumanrath.org/contact/", H("Contact page", "Página de contacto")]]));
          if (intent.who) parts.push(linkCard(H("Who made IDEA Atlas", "Quién hizo IDEA Atlas"), H("IDEA Atlas was built from public federal data by Dr. Suman Rath.", "IDEA Atlas fue creado con datos federales públicos por el Dr. Suman Rath."), [["https://www.sumanrath.org/", "sumanrath.org"], [BASE + (ES ? "es/acerca-de-los-datos/" : "methods/"), H("How every figure is made", "Cómo se hace cada cifra")]]));
          if (intent.download) parts.push(linkCard(H("Download the data", "Descargar los datos"), H("The full file for every district, with a data dictionary, is free to download.", "El archivo completo de todos los distritos, con un diccionario de datos, se puede descargar gratis."),
            [[BASE + "download/", H("Download page", "Página de descarga (en inglés)"), ES ? "en" : ""], [BASE + "table/", H("Sort a state's districts and download what you see", "Ordenar los distritos de un estado y descargar lo que ve (en inglés)"), ES ? "en" : ""]]));
          if (intent.report) parts.push(linkCard(H("Make a printable report", "Crear un informe para imprimir"), H("Answer a few short questions and get a report about any district, written for a family, a school leader, or a researcher. Print it or save it as a PDF.",
              "Responda unas preguntas cortas y obtenga un informe sobre cualquier distrito, escrito para una familia, un líder escolar o un investigador. Imprímalo o guárdelo como PDF."), [[BASE + (ES ? "es/informe/" : "report/"), H("Open the report assistant", "Abrir el asistente de informes")]]));
          if (intent.history || (trend && !list.length)) parts.push(linkCard(H("Fifty years of special education", "Cincuenta años de educación especial"), H("See how the number of students served, where they learn, and how they leave school changed from 1975 to today, for the nation and every state.",
              "Vea cómo cambiaron desde 1975 hasta hoy la cantidad de estudiantes atendidos, dónde aprenden y cómo terminan la escuela, para el país y cada estado."), [[BASE + (ES ? "es/historia/" : "history/"), H("Open the History page", "Abrir la página de Historia")]]));
          if (intent.embed) parts.push(linkCard(H("Put a district on your website", "Poner un distrito en su sitio web"), H("Each district page has an “Embed this district” box with a short code to copy.", "Cada página de distrito tiene un cuadro «Insertar este distrito» con un código corto para copiar."),
            list.length === 1 ? [[BASE + (ES ? "es/distrito/" : "district/") + DATA.ids[list[0]] + "/", esc(DATA.names[list[0]][0])]] : []));
          if (intent.compare && list.length < 2 && !defKey && allStates.length < 2) parts.push(linkCard(H("Compare districts", "Comparar distritos"), H("Name two to four districts, for example “compare Montclair and Bloomfield, NJ”, or use the comparison tool.", "Nombre de dos a cuatro distritos, por ejemplo «comparar Montclair y Bloomfield, NJ», o use la herramienta de comparación."),
            [[BASE + (ES ? "es/comparar/" : "compare/"), H("Open the comparison tool", "Abrir la herramienta de comparación")]]));
          if (intent.spanish && !ES) parts.push(linkCard("IDEA Atlas en español", "Todas las páginas de distrito, las guías y el informe están en español.", [[BASE + "es/", "Ir a IDEA Atlas en español"]]));
          if (intent.spanish && ES) parts.push(linkCard("IDEA Atlas in English", "", [[BASE, "Go to IDEA Atlas in English", "en"]]));
          if (stHit && /\b(rating|ratings|rated|determination|determinations|meets? requirements|needs assistance|needs intervention|calificacion|calificado|cumple los requisitos|cumple con los requisitos|necesita ayuda)\b/.test(text))
            parts.push(linkCard(H("The state's federal rating", "La calificación federal del estado"), H("Each year the U.S. Department of Education rates every state's special education system. The rating and the state's results on the federal indicators are on the state page.",
              "Cada año el Departamento de Educación de EE. UU. califica el sistema de educación especial de cada estado. La calificación y los resultados del estado en los indicadores federales están en la página del estado."),
              [[BASE + (ES ? "es/estado/" : "state/") + slugOf(stHit.fips) + "/", H("Open the page for ", "Abrir la página de ") + esc(stName(stHit.code))]]));
          var fewWords = text.split(" ").length <= 5;
          if (!parts.length && !gRes.length && intent.greet && fewWords) parts.push(linkCard(H("Hello!", "¡Hola!"), H("Ask about any school district, state, or the whole country, in your own words. For example: “graduation in Newark, NJ”, “compare Dallas ISD and Houston ISD”, or “what is a 504 plan?”",
              "Pregunte sobre cualquier distrito escolar, estado o el país, con sus propias palabras. Por ejemplo: «graduación en Newark, NJ», «comparar Dallas ISD y Houston ISD» o «¿qué es un plan 504?»"), []));
          if (!parts.length && !gRes.length && intent.thanks && fewWords) parts.push(/thank|thx|gracias/.test(text) ? linkCard(H("You're welcome", "De nada"), H("Ask another question any time.", "Haga otra pregunta cuando quiera."), [])
            : linkCard(H("Anything else?", "¿Algo más?"), H("Ask about a district, a state, or a situation, in your own words.", "Pregunte sobre un distrito, un estado o una situación, con sus propias palabras."), []));
          if (!parts.length && !gRes.length && intent.help) parts.push(linkCard(H("What you can ask", "Qué puede preguntar"),
            H("Name a district, a ZIP code, a state, or “nationally”, and a topic: students with IEPs, 504 plans, general classes or separate settings, graduation, dropping out, suspensions, restraint and seclusion, police referrals, AP and gifted programs, bullying, counselors, spending, or poverty. Or describe a situation, and the right guide sections will appear.",
              "Nombre un distrito, un código postal, un estado o «todo el país», y un tema: estudiantes con IEP, planes 504, clase general o lugares separados, graduación, abandono escolar, suspensiones, sujeción y aislamiento, remisiones a la policía, cursos AP y programas para dotados, acoso escolar, consejeros, gasto o pobreza. O describa una situación y aparecerán las secciones de las guías que corresponden."),
            [[BASE + (ES ? "es/ayuda/" : "help/"), H("Help using the atlas", "Ayuda para usar el atlas")]]));
          if ((defHTML || gloss.length) && kind === "nomatch") kind = "definition";
          if (parts.length && kind === "nomatch") kind = "info";
          if (gRes.length) { if (kind === "nomatch") kind = "guides"; if (situational && !gloss.length && parts.length) parts.unshift(guideBlock(gRes)); else parts.push(guideBlock(gRes)); if (!summary) summary = tr("Guide sections that may help.", "Secciones de las guías que pueden ayudar."); }
          if (!parts.length) {
            // Close spellings of district names, offered as buttons ("Montclare" → Montclair).
            var near = [], idx2 = nameIndex();
            (left.length ? left : words).filter(function (w) { return w.length >= 4; }).slice(0, 3).forEach(function (w) {
              idx2.vocab.forEach(function (tk) { if (near.length < 12 && tk.charAt(0) === w.charAt(0) && tk !== w && editsWithin(w, tk, w.length >= 7 ? 2 : 1)) idx2.byTok[tk].forEach(function (i) { if (near.indexOf(i) < 0 && (!stHit || DATA.names[i][1] === stHit.code)) near.push(i); }); });
            });
            near.sort(function (a, b) { return (DATA.enrollment[b] || 0) - (DATA.enrollment[a] || 0); }); near = near.slice(0, 4);
            var nearHTML = near.length ? '<p class="qa-sub">' + tr("Did you mean one of these districts?", "¿Quiso decir uno de estos distritos?") + '</p><ul class="qa-chips">' + near.map(function (i) {
              return '<li><button type="button" class="qa-chip" data-qa-pick="' + DATA.ids[i] + '">' + esc(DATA.names[i][0]) + ' <span class="sub">' + esc(stName(DATA.names[i][1])) + "</span></button></li>"; }).join("") + "</ul>" : "";
            var placeLike = (left.length || words.length) && !near.length;
            parts.push('<section class="qa-card qa-soft qa-nomatch"><h4>' + tr("I’m not sure I understood that yet", "Todavía no estoy seguro de haber entendido") + "</h4><p>" +
              (placeLike ? tr("I couldn’t find a school district called “" + esc((left.length ? left : words).slice(0, 3).join(" ")) + "”. Check the spelling, add the state (for example “Springfield, Illinois”), or try a 5-digit ZIP code.",
                              "No encontré un distrito escolar llamado «" + esc((left.length ? left : words).slice(0, 3).join(" ")) + "». Revise la ortografía, agregue el estado (por ejemplo «Springfield, Illinois») o pruebe con un código postal de 5 dígitos.")
                         : tr("I answer from IDEA Atlas’s own figures and guides, so I work best with a place and a topic, a special education word, or a short description of what is happening.",
                              "Respondo con las cifras y las guías de IDEA Atlas, así que funciono mejor con un lugar y un tema, una palabra de educación especial o una descripción corta de lo que pasa.")) + "</p>" + nearHTML +
              '<p class="qa-sub">' + tr("Or try one of these:", "O pruebe una de estas:") + '</p><ul class="qa-chips">' + tryList(true) + "</ul>" +
              '<p class="qa-more"><a href="' + BASE + (ES ? "es/guias/" : "guides/") + '">' + tr("Browse all the guides", "Ver todas las guías") + "</a></p></section>");
            summary = tr("I’m not sure I understood. Suggestions below.", "No estoy seguro de haber entendido. Sugerencias abajo.");
          }
          var head = '<h3 id="qa-h" tabindex="-1">' + tr("Answer", "Respuesta") + '</h3><p class="qa-asked"><span class="visually-hidden">' + tr("You asked: ", "Usted preguntó: ") + "</span>“" + esc(raw) + "”</p>";
          var foot = '<p class="hint qa-foot">' + tr("Answers come only from the figures and guides in IDEA Atlas. Figures describe what was reported, not the quality of services. General information, not legal advice.",
                                                      "Las respuestas vienen solo de las cifras y las guías de IDEA Atlas. Las cifras describen lo que se informó, no la calidad de los servicios. Información general, no asesoría legal.") + "</p>";
          var fb = '<div class="qa-fb" data-kind="' + kind + '"><p class="qa-fb-q" id="qa-fb-q">' + tr("Was this helpful?", "¿Le fue útil?") + "</p>" +
            '<div class="qa-fb-btns" role="group" aria-labelledby="qa-fb-q"><button type="button" class="secondary" data-qa-fb="yes">' + tr("Yes", "Sí") + '</button> <button type="button" class="secondary" data-qa-fb="no">' + tr("No", "No") + "</button></div>" +
            '<div class="qa-fb-more" hidden><p>' + tr("Help the atlas learn to answer questions like this. If you choose, your question is sent without your name, so it can be reviewed and added to what the atlas understands. Please leave out names and personal details.",
                                                      "Ayude al atlas a aprender a responder preguntas como esta. Si usted lo elige, su pregunta se envía sin su nombre para revisarla y agregarla a lo que el atlas entiende. Por favor, no incluya nombres ni datos personales.") +
            '</p><button type="button" data-qa-fb="send">' + tr("Send this question", "Enviar esta pregunta") + '</button></div><p class="hint qa-fb-status" aria-live="polite"></p></div>';
          var lead = "";
          var stFull = stHit ? stName(stHit.code) : "";
          if (situational && gRes.length && !gloss.length) lead = !story ? tr("Here’s what the guides say about this.", "Esto es lo que dicen las guías sobre esto.")
            : /\b(restrain|restraint|seclu|suspend|expel|arrest|police|bruise|hurt|scared|afraid|crying|cry|overwhelmed|sujet|aisla|suspend|expuls|policia|moreton|miedo|llora|abrumad|perdida)/.test(text)
            ? tr("I’m sorry you’re dealing with this. These parts of the guides explain what the law requires and the steps you can take.", "Siento mucho que esté pasando por esto. Estas partes de las guías explican lo que exige la ley y los pasos que puede tomar.")
            : tr("Here is what the guides say about situations like yours.", "Esto es lo que dicen las guías sobre situaciones como la suya.");
          else if (kind === "district") lead = tr("Here’s what the federal figures show for " + esc(DATA.names[list[0]][0]) + ".", "Esto es lo que muestran las cifras federales de " + esc(DATA.names[list[0]][0]) + ".");
          else if (kind === "compare") lead = tr("Here are the " + Math.min(list.length, 4) + " districts side by side.", "Aquí están los " + Math.min(list.length, 4) + " distritos lado a lado.");
          else if (kind === "state") lead = tr("Here’s the typical district in " + esc(stFull) + ", and the range across its districts.", "Este es el distrito típico de " + esc(stFull) + " y el rango entre sus distritos.");
          else if (kind === "states") lead = tr("Here’s how the typical district compares across these states.", "Así se compara el distrito típico entre estos estados.");
          else if (kind === "nation") lead = tr("Here’s the picture across the United States.", "Este es el panorama en todo Estados Unidos.");
          else if (kind === "definition") lead = tr("Here’s what that means, in plain language.", "Esto es lo que significa, en palabras sencillas.");
          else if (kind === "choose") lead = tr("A few districts share that name. Which one did you mean?", "Varios distritos tienen ese nombre. ¿Cuál quiso decir?");
          else if (kind === "guides") lead = tr("These parts of the guides should help.", "Estas partes de las guías pueden ayudar.");
          else if (secAbout) lead = tr("Here’s what the atlas shows on this, district by district.", "Esto es lo que muestra el atlas sobre esto, distrito por distrito.");
          var bodyHTML = (lead ? '<p class="qa-lead">' + lead + "</p>" : "") + notes.map(function (n) { return '<p class="qa-note">' + n + "</p>"; }).join("") + parts.join("");
          if (dry) return {kind: kind, lead: lead, html: bodyHTML, summary: summary, n: list.length, ids: list.map(function (i) { return DATA.ids[i]; }), amb: ambiguous ? ambiguous.length : 0,
            guides: gRes.map(function (d) { return d.g.r; }), st: stHit ? stHit.code : "", sts: allStates.map(function (x) { return x.code; }), unsup: unsup || "", def: defKey || "", defn: gloss.map(function (e) { return e.t; }).join(" | "),
            intents: Object.keys(intent), rank: !!rank, legal: !!legal};
          out.innerHTML = '<div class="qa-answer">' + head + bodyHTML + fb + foot + "</div>";
          LAST = {q: raw, kind: kind};
          count("ask/answered/" + kind, "Ask a question: answered");
          if (kind === "nomatch") { var more = out.querySelector(".qa-fb-more"); if (more) more.hidden = false; }
          live.textContent = summary;
          var h = document.getElementById("qa-h"); if (h) h.focus();
        });
      });
    }
    function run(text, pick) {
      if (!text) { out.innerHTML = "<p>" + tr("Please type a question.", "Escriba una pregunta.") + "</p>"; return; }
      out.innerHTML = "<p>" + tr("Looking…", "Buscando…") + "</p>";
      load().then(function () { return answer(text, pick); }).catch(function () {
        out.innerHTML = "<p>" + tr("Sorry, the answer could not be loaded. Please try again.", "No se pudo cargar la respuesta. Inténtelo de nuevo.") + "</p>";
      });
    }
    form.addEventListener("submit", function (e) { e.preventDefault(); run(input.value.trim()); });
    out.addEventListener("click", function (e) {
      var f = e.target.closest("[data-qa-fb]");
      if (f && LAST) {
        var box = f.closest(".qa-fb"), st = box.querySelector(".qa-fb-status"), v = f.getAttribute("data-qa-fb");
        if (v === "send") {
          var ok = count("ask/question/" + LAST.kind + "/" + (ES ? "es" : "en"), scrub(LAST.q));
          box.querySelector(".qa-fb-more").hidden = true;
          st.textContent = ok ? tr("Thank you. Your question was sent without your name.", "Gracias. Su pregunta se envió sin su nombre.")
                              : tr("Sorry, it could not be sent (a browser setting may block it). You can also write through the contact page.", "No se pudo enviar (quizás lo bloquea un ajuste del navegador). También puede escribir por la página de contacto.");
          return;
        }
        count("ask/" + (v === "yes" ? "helpful" : "not-helpful") + "/" + LAST.kind, "Ask a question: feedback");
        box.querySelector(".qa-fb-btns").hidden = true;
        if (v === "no") { box.querySelector(".qa-fb-more").hidden = false; st.textContent = tr("Thank you for telling me.", "Gracias por avisarme."); box.querySelector("[data-qa-fb=send]").focus(); }
        else st.textContent = tr("Thank you.", "Gracias.");
        return;
      }
      var tq = e.target.closest("[data-qa-try]"); if (tq) { input.value = tq.textContent; run(input.value); return; }
      var b = e.target.closest("[data-qa-pick]"); if (!b) return;
      run(input.value.trim(), b.getAttribute("data-qa-pick"));
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-qa-example]"), function (b) {
      b.addEventListener("click", function () { input.value = b.textContent.replace(/^[“"]|[”"]$/g, ""); run(input.value); });
    });
    var params = new URLSearchParams(location.search); if (params.get("ask")) { input.value = params.get("ask"); run(input.value); }
    // Test hook for ops/ask_test.py: answers without touching the page or counting anything.
    if (params.get("qatest")) window.__ideaQA = function (q, pick) { return load().then(function () { return answer(q, pick, true); }); };
  }
  QA.es = {id_rate: "Estudiantes con IEP", pct_504: "Planes 504", env_80plus: "Clase general 80%+", env_lt40: "Clase general menos del 40%", env_separate: "Lugares separados",
    grad_regular: "Diploma regular", dropout: "Abandonaron", oos_idea: "Suspensión, IEP", oos_nodis: "Suspensión, sin discapacidad", oos_504: "Suspensión, 504",
    expulsion_idea: "Expulsión, IEP", restraint_physical_idea: "Restricción física", restraint_mechanical_idea: "Restricción mecánica", seclusion_idea: "Aislamiento",
    referral_idea: "Remisión a la policía", arrest_idea: "Arresto relacionado con la escuela", spend_per_pupil: "Gasto por estudiante", idea_federal_per_student: "Fondos federales de IDEA por estudiante",
    child_poverty: "Pobreza infantil"};

  /* Help bubble for the question box: grouped example questions and tips. Built here so every page with a box gets it. */
  function initQAHelp() {
    var h2 = document.getElementById("qa-title"), input = document.getElementById("qa-q"), form = document.getElementById("qa-form");
    if (!h2 || !input || !form) return;
    var guidesPage = /\/(guides|es\/guias)\/?$/.test(location.pathname);
    var G = ES ? [
      ["Un distrito", ["¿Cuántos estudiantes tienen IEP en 07042?", "Graduación en Houston ISD", "Suspensiones en Newark, NJ", "¿Qué tan grande es Miami-Dade?"]],
      ["Comparar", ["Comparar Montclair, Bloomfield y Glen Ridge", "Dallas ISD y Houston ISD disciplina", "Comparar 10001 y 07042"]],
      ["Estados y el país", ["Clase general en Virginia", "Abandono escolar en todo el país", "Planes 504 en Nueva Jersey"]],
      ["Su situación", ["La escuela manda a mi hijo a casa temprano", "Quieren poner a mi hija en una escuela separada", "No estoy de acuerdo con el equipo del IEP", "Mi hijo cumple 3 años y está en intervención temprana"]],
      ["Palabras y datos", ["¿Qué es un plan 504?", "¿Por qué falta una cifra?", "¿De dónde vienen los datos?"]]
    ] : [
      ["One district", ["How many students have IEPs in 07042?", "Graduation in Houston ISD", "Suspensions in Newark, NJ", "How big is Miami-Dade?"]],
      ["Compare", ["Compare Montclair, Bloomfield and Glen Ridge", "Dallas ISD vs Houston ISD discipline", "Compare 10001 and 07042"]],
      ["States and the nation", ["Inclusion in Virginia", "Dropout rate nationally", "504 plans in New Jersey"]],
      ["Your situation", ["The school keeps sending my son home early", "They want to put my daughter in a separate school", "I disagree with the IEP team", "My child is turning 3 and in early intervention"]],
      ["Words and data", ["What is a 504 plan?", "Why is a figure missing?", "Where does the data come from?"]]
    ];
    if (guidesPage) G = [G[3], G[4]];
    var tips = ES ? ["Use el nombre del distrito o un código postal de 5 dígitos.", "Para nombres comunes, agregue el estado: «Springfield, Illinois».", "Puede escribir en español o en inglés."]
                  : ["Use a district name or a 5-digit ZIP code.", "For common names, add the state: “Springfield, Illinois”.", "You can write in English or Spanish."];
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "qa-help-btn"; btn.setAttribute("aria-expanded", "false"); btn.setAttribute("aria-controls", "qa-help");
    btn.innerHTML = '<span class="qa-help-i" aria-hidden="true">?</span><span>' + tr("Examples and tips", "Ejemplos y consejos") + "</span>";
    var pop = document.createElement("div");
    pop.id = "qa-help"; pop.className = "qa-help"; pop.hidden = true; pop.setAttribute("role", "region"); pop.setAttribute("aria-labelledby", "qa-help-h");
    pop.innerHTML = '<div class="qa-help-top"><h3 id="qa-help-h">' + tr("Questions you can ask", "Preguntas que puede hacer") + '</h3><button type="button" class="qa-help-x" aria-label="' + tr("Close examples", "Cerrar ejemplos") + '">×</button></div>' +
      '<p class="qa-help-lede">' + tr("Choose one to try it, or use it as a pattern for your own.", "Elija una para probarla, o úsela como modelo para la suya.") + "</p>" +
      '<div class="qa-help-grid">' + G.map(function (g) {
        return '<div class="qa-help-group"><h4>' + esc(g[0]) + "</h4><ul>" + g[1].map(function (q) { return '<li><button type="button" class="qa-help-q">' + esc(q) + "</button></li>"; }).join("") + "</ul></div>";
      }).join("") + "</div>" +
      '<div class="qa-help-tips"><h4>' + tr("Tips", "Consejos") + "</h4><ul>" + tips.map(function (t) { return "<li>" + esc(t) + "</li>"; }).join("") + "</ul></div>";
    var row = document.createElement("div"); row.className = "qa-head";
    h2.parentNode.insertBefore(row, h2); row.appendChild(h2); row.appendChild(btn);
    form.parentNode.insertBefore(pop, form.nextSibling);
    function open(v) {
      pop.hidden = !v; btn.setAttribute("aria-expanded", v ? "true" : "false"); btn.classList.toggle("on", v);
      if (v) pop.querySelector(".qa-help-q").focus();
    }
    btn.addEventListener("click", function () { open(pop.hidden); });
    pop.querySelector(".qa-help-x").addEventListener("click", function () { open(false); btn.focus(); });
    pop.addEventListener("keydown", function (e) { if (e.key === "Escape") { open(false); btn.focus(); } });
    document.addEventListener("click", function (e) { if (!pop.hidden && !pop.contains(e.target) && !btn.contains(e.target)) open(false); });
    Array.prototype.forEach.call(pop.querySelectorAll(".qa-help-q"), function (b) {
      b.addEventListener("click", function () {
        open(false); input.value = b.textContent;
        if (form.requestSubmit) form.requestSubmit(); else form.dispatchEvent(new Event("submit", {cancelable: true}));
      });
    });
  }
  /* ------------------------------------------------------------ installable atlas
     Offline support (service worker) on https or this computer only; "My district" saved on this device only. */
  try {
    var swHost = location.hostname === "localhost" || location.hostname === "127.0.0.1";
    if ("serviceWorker" in navigator && (location.protocol === "https:" || swHost) && location.pathname.indexOf("/embed/") < 0) {
      window.addEventListener("load", function () {
        try {
          var scope = BASE + (ES ? "es/" : "");
          navigator.serviceWorker.register(scope + "sw.js", {scope: scope}).catch(function () {});
        } catch (e) {}
      });
    }
  } catch (e) {}
  var MINE = "atlas-my-district";
  function getMine() { try { return JSON.parse(localStorage.getItem(MINE) || "null"); } catch (e) { return null; } }
  function initMine() {
    var b = document.querySelector("[data-mine]"); if (!b) return;
    var m = /\/(?:district|distrito)\/([0-9A-Za-z]+)\/?$/.exec(location.pathname); if (!m) { b.hidden = true; return; }
    var id = m[1], h1 = document.querySelector("h1[data-name]"), name = h1 ? h1.getAttribute("data-name") : id;
    var st = document.querySelector("[data-mine-status]");
    function label() {
      var cur = getMine(), on = !!(cur && cur.id === id);
      b.textContent = on ? tr("Forget my district", "Olvidar mi distrito") : tr("Save as my district", "Guardar como mi distrito");
      return on;
    }
    label();
    b.addEventListener("click", function () {
      var on = label(), ok = true;
      try { if (on) localStorage.removeItem(MINE); else localStorage.setItem(MINE, JSON.stringify({id: id, name: name})); } catch (e) { ok = false; }
      label();
      if (st) st.textContent = !ok ? tr("This browser does not allow saving.", "Este navegador no permite guardar.") :
        on ? tr("Removed. The home page will no longer show this district.", "Listo. La página de inicio ya no mostrará este distrito.") :
             tr("Saved. The atlas home page will now show a link to " + name + ".", "Guardado. La página de inicio del atlas ahora mostrará un enlace a " + name + ".");
    });
  }
  // Copy buttons beside code (the search box page).
  function initCopyCode() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-copy-code]"), function (b) {
      var src = document.getElementById(b.getAttribute("data-copy-code")), st = b.parentNode.querySelector("[data-copy-status]");
      if (!src) return;
      b.addEventListener("click", function () {
        var text = src.textContent;
        function done() { if (st) st.textContent = tr("Copied.", "Copiado."); }
        function fail() {
          try { var r = document.createRange(); r.selectNodeContents(src); var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r); } catch (e) {}
          if (st) st.textContent = tr("Select the code and copy it.", "Seleccione el código y cópielo.");
        }
        try { if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fail); else fail(); } catch (e) { fail(); }
      });
    });
  }
  document.addEventListener("DOMContentLoaded", function () { initShared(); initMine(); initCopyCode(); initEmbed(); initMenu(); initDisplay(); initOnPage(); initFilters(); initTools(); initShare(); initTables(); initSearch(); initMap(); initTable(); initCompare(); initCharts(); initHistory(); initTimeline(); initHistoryCharts(); initHundred(); initAsk(); initQA(); initQAHelp(); initLike(); });
})();

// Folded district sections (build/fold.py): open the one a link points into, and open all before printing.
(function () {
  function openFor(hash) {
    if (!hash) return;
    var el = document.getElementById(decodeURIComponent(hash.slice(1)));
    var d = el && el.closest ? el.closest("details.fold") : null;
    if (d && !d.open) d.open = true;
  }
  openFor(location.hash);
  window.addEventListener("hashchange", function () { openFor(location.hash); });
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#"]');
    if (a) openFor(a.getAttribute("href"));
  });
  window.addEventListener("beforeprint", function () {
    document.querySelectorAll("details.fold").forEach(function (d) { d.open = true; });
  });
})();

/* Schools in this district: sort the table by any column, and filter by name when there are many schools.
   Built only when JavaScript runs, so nothing is shown that does not work. Every change is spoken through a live region. */
(function () {
  var T = {
    en: { sortBy: 'Sort by', cols: ['School name', 'Students', 'With IEPs, per 100 students', 'Suspended out of school, per 100 students with IEPs', 'Students with IEPs physically restrained'],
          hi: 'highest first', lo: 'lowest first', az: 'A to Z', za: 'Z to A', find: 'Find a school by name', shown: function (n, t) { return n === t ? 'Showing all ' + t + ' schools.' : 'Showing ' + n + ' of ' + t + ' schools.'; },
          sorted: function (c, d) { return 'Sorted by ' + c + ', ' + d + '.'; }, none: 'No school matches that name.' },
    es: { sortBy: 'Ordenar por', cols: ['Nombre de la escuela', 'Estudiantes', 'Con IEP, por cada 100 estudiantes', 'Suspendidos fuera de la escuela, por cada 100 estudiantes con IEP', 'Estudiantes con IEP sujetados físicamente'],
          hi: 'de mayor a menor', lo: 'de menor a mayor', az: 'de la A a la Z', za: 'de la Z a la A', find: 'Buscar una escuela por nombre', shown: function (n, t) { return n === t ? 'Se muestran las ' + t + ' escuelas.' : 'Se muestran ' + n + ' de ' + t + ' escuelas.'; },
          sorted: function (c, d) { return 'Ordenado por ' + c + ', ' + d + '.'; }, none: 'Ninguna escuela coincide con ese nombre.' }
  };
  function setup(table) {
    var L = T[table.getAttribute('data-sort')] || T.en, tb = table.tBodies[0];
    var rows = Array.prototype.slice.call(tb.rows); if (rows.length < 2) return;
    rows.forEach(function (r, i) { r._i = i; r._n = r.cells[0].firstChild ? r.cells[0].firstChild.textContent.trim() : r.cells[0].textContent.trim(); });
    var wrap = table.closest('.table-wrap') || table, box = document.createElement('div'); box.className = 'sch-tools';
    var uid = 'st' + Math.random().toString(36).slice(2, 8);
    var opts = '';
    L.cols.forEach(function (c, i) {
      if (i === 0) { opts += '<option value="0a">' + c + ', ' + L.az + '</option><option value="0d">' + c + ', ' + L.za + '</option>'; }
      else { opts += '<option value="' + i + 'd">' + c + ', ' + L.hi + '</option><option value="' + i + 'a">' + c + ', ' + L.lo + '</option>'; }
    });
    var html = '<label for="' + uid + 's">' + L.sortBy + '</label> <select id="' + uid + 's">' + opts + '</select>';
    var many = rows.length >= 12;
    if (many) html += ' <label for="' + uid + 'f">' + L.find + '</label> <input type="search" id="' + uid + 'f" autocomplete="off">';
    html += '<p class="sr-live" aria-live="polite" id="' + uid + 'l"></p>';
    box.innerHTML = html; wrap.parentNode.insertBefore(box, wrap);
    var sel = box.querySelector('select'), inp = box.querySelector('input'), live = box.querySelector('.sr-live');
    sel.value = '1d'; // the table is built largest school first
    var ths = table.tHead.rows[0].cells;
    var cap = table.caption, cap0 = cap ? cap.textContent : '';
    // Column headings become buttons, so a sort is one keystroke from the table too.
    Array.prototype.forEach.call(ths, function (th, i) {
      var b = document.createElement('button'); b.type = 'button'; b.className = 'sortb'; b.textContent = th.textContent;
      th.textContent = ''; th.appendChild(b);
      b.addEventListener('click', function () {
        var cur = th.getAttribute('aria-sort'), dir = i === 0 ? (cur === 'ascending' ? 'd' : 'a') : (cur === 'descending' ? 'a' : 'd');
        sel.value = i + dir; apply(true);
      });
    });
    function val(r, i) { if (i === 0) return r._n.toLowerCase(); var v = r.cells[i].getAttribute('data-v'); return v === '' || v == null ? null : +v; }
    function apply(speak) {
      var k = sel.value, i = k ? +k[0] : -1, asc = k && k[1] === 'a';
      var order = rows.slice().sort(function (a, b) {
        if (i < 0) return a._i - b._i;
        var x = val(a, i), y = val(b, i);
        if (x === null && y === null) return a._i - b._i; if (x === null) return 1; if (y === null) return -1;
        var c = i === 0 ? x.localeCompare(y) : x - y; if (!asc) c = -c; return c || a._i - b._i;
      });
      var q = inp ? inp.value.trim().toLowerCase() : '', n = 0;
      order.forEach(function (r) { var ok = !q || r._n.toLowerCase().indexOf(q) >= 0; r.hidden = !ok; if (ok) n++; tb.appendChild(r); });
      if (cap) cap.textContent = k === '1d' ? cap0 : cap0.replace(/, (largest first|de la más grande a la más pequeña)/, '');
      Array.prototype.forEach.call(ths, function (th, j) { if (j === i) th.setAttribute('aria-sort', asc ? 'ascending' : 'descending'); else th.removeAttribute('aria-sort'); });
      if (speak) {
        var msg = i < 0 ? '' : L.sorted(L.cols[i], i === 0 ? (asc ? L.az : L.za) : (asc ? L.lo : L.hi)) + ' ';
        live.textContent = msg + (n ? L.shown(n, rows.length) : L.none);
      }
    }
    sel.addEventListener('change', function () { apply(true); });
    ths[1].setAttribute('aria-sort', 'descending');
    if (inp) { var t; inp.addEventListener('input', function () { clearTimeout(t); t = setTimeout(function () { apply(true); }, 400); }); }
  }
  function init() { Array.prototype.forEach.call(document.querySelectorAll('table.sch[data-sort]'), setup); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
