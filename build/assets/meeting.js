/* IDEA Atlas IEP meeting companion.
   A family picks a district and answers two questions (the child's age, and whether the child is learning English).
   The companion then lays out a meeting guide: what the district's numbers mean (the "Making sense" paragraphs that
   build/meaning.py writes on every district page), the questions to bring, what to do before, during, and after the
   meeting, and free help in the family's state. Everything happens in the browser from the district page itself,
   so the guide always says exactly what the district page says. Ready to print or save as a PDF. */
(function () {
  "use strict";
  var A = null, ES = false, tr, esc, BASE = "/";
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }

  var state = { id: null, age: "school", el: false };

  // Which district-page sections to bring into the guide, by the child's age.
  var TOPICS = [
    { id: "s-who", when: function () { return true; } },
    { id: "s-el", when: function () { return state.el; } },
    { id: "s-pre", when: function () { return state.age === "young"; } },
    { id: "s-where", when: function () { return state.age !== "young"; } },
    { id: "s-leave", when: function () { return state.age === "older"; } },
    { id: "s-disc", when: function () { return state.age !== "young"; } },
    { id: "s-sch", when: function () { return state.age !== "young"; } }
  ];

  var GENERAL = {
    all: [["What are my child's strengths, and how does the IEP build on them?", "¿Cuáles son las fortalezas de mi hijo o hija, y cómo se apoya el IEP en ellas?"],
          ["What are the goals for this year, and how and when will I hear about progress?", "¿Cuáles son las metas para este año, y cómo y cuándo me informarán del progreso?"],
          ["Which services will my child get, how often, for how long, and from whom?", "¿Qué servicios recibirá mi hijo o hija, con qué frecuencia, por cuánto tiempo y de quién?"],
          ["What supports and accommodations will my child have in class and on tests?", "¿Qué apoyos y adaptaciones tendrá mi hijo o hija en clase y en los exámenes?"]],
    young: [["What will change when my child moves to kindergarten, and when should we start planning?", "¿Qué cambiará cuando mi hijo o hija pase al kínder, y cuándo debemos empezar a planificar?"]],
    older: [["What is the plan for life after high school, and which courses and services lead there?", "¿Cuál es el plan para la vida después de la secundaria, y qué cursos y servicios llevan hasta allí?"]]
  };

  var STEPS = {
    en: [["Before the meeting", [
            "Ask for copies of any evaluation reports. If you would like time to read it, ask whether a draft of the IEP can be shared before the meeting.",
            "Write down your child's strengths, what is working, and your main concerns. Bring recent work or notes from home if they help.",
            "You can bring someone who knows your child, such as a relative, a friend, a therapist, or an advocate.",
            "If you need an interpreter, ask the school ahead of time. The school must take steps to make sure you understand the meeting."]],
         ["During the meeting", [
            "You are a member of the IEP team. Ask what any word, test, or number means.",
            "For each goal, ask how it will be measured and how often you will get progress reports.",
            "If you need time to think before agreeing to something, you can say so."]],
         ["After the meeting", [
            "You should receive a copy of the IEP at no cost.",
            "When the school proposes or refuses a change, it must tell you in writing and explain why. This is called prior written notice.",
            "If you disagree, you can ask for another meeting, ask for mediation, or file a complaint with your state. A parent center can help you choose."]]],
    es: [["Antes de la reunión", [
            "Pida copias de los informes de evaluación. Si quiere tiempo para leerlo, pregunte si pueden compartir un borrador del IEP antes de la reunión.",
            "Anote las fortalezas de su hijo o hija, lo que está funcionando y sus principales preocupaciones. Lleve trabajos recientes o notas de casa si ayudan.",
            "Puede ir con alguien que conozca a su hijo o hija, como un familiar, un amigo, un terapeuta o un defensor.",
            "Si necesita un intérprete, pídalo a la escuela con anticipación. La escuela debe tomar medidas para que usted entienda la reunión."]],
         ["Durante la reunión", [
            "Usted es parte del equipo del IEP. Pregunte qué significa cualquier palabra, prueba o cifra.",
            "Para cada meta, pregunte cómo se medirá y cada cuánto recibirá informes de progreso.",
            "Si necesita tiempo para pensarlo antes de aceptar algo, puede decirlo."]],
         ["Después de la reunión", [
            "Debe recibir una copia del IEP sin costo.",
            "Cuando la escuela propone o rechaza un cambio, debe decírselo por escrito y explicar por qué. Esto se llama aviso previo por escrito.",
            "Si no está de acuerdo, puede pedir otra reunión, pedir una mediación o presentar una queja ante su estado. Un centro para padres puede ayudarle a decidir."]]]
  };

  function districtPath(id) { return BASE + (ES ? "es/distrito/" : "district/") + id + "/"; }
  function selfLink() {
    var p = new URLSearchParams(); p.set("id", state.id); p.set("age", state.age); if (state.el) p.set("el", "1");
    return location.origin + location.pathname + "?" + p.toString();
  }
  function otherLang() {
    var p = new URLSearchParams(); p.set("id", state.id); p.set("age", state.age); if (state.el) p.set("el", "1");
    return ES ? "https://atlas.sumanrath.org/meeting/?" + p.toString() : "https://es.atlas.sumanrath.org/es/reunion/?" + p.toString();
  }
  function fetchDoc(url) { return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); }).then(function (t) { return new DOMParser().parseFromString(t, "text/html"); }); }
  function getJSON(url) { return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }

  function form() {
    var root = $("#mtg-app");
    var D = A.data(), I = A.index(), cur = state.id != null && (state.id in I) ? D.names[I[state.id]] : null;
    root.innerHTML =
      '<form class="mtg-form" novalidate>' +
      '<fieldset class="mtg-fs"><legend>' + tr("1. Your school district", "1. Su distrito escolar") + '</legend>' +
      (cur ? '<p class="mtg-chosen" aria-live="polite">' + esc(cur[0]) + ' <span class="sub">' + esc((cur[2] ? cur[2] + ", " : "") + cur[1]) + '</span> <button type="button" class="linkish" data-change>' + tr("Change", "Cambiar") + "</button></p>" : "") +
      '<div class="mtg-search"' + (cur ? " hidden" : "") + '><label for="mtg-q">' + tr("District name, city, or ZIP code", "Nombre del distrito, ciudad o código postal") + '</label>' +
      '<div class="row"><input id="mtg-q" type="search" autocomplete="off"><button type="button" class="secondary" data-find>' + tr("Find", "Buscar") + '</button></div>' +
      '<div class="mtg-res" aria-live="polite"></div></div></fieldset>' +
      '<fieldset class="mtg-fs"><legend>' + tr("2. How old is your child?", "2. ¿Qué edad tiene su hijo o hija?") + '</legend>' +
      [["young", tr("3 to 5 (preschool)", "De 3 a 5 años (preescolar)")], ["school", tr("6 to 13", "De 6 a 13 años")], ["older", tr("14 to 21", "De 14 a 21 años")]].map(function (o) {
        return '<label class="mtg-radio"><input type="radio" name="age" value="' + o[0] + '"' + (state.age === o[0] ? " checked" : "") + "> " + o[1] + "</label>";
      }).join("") + "</fieldset>" +
      '<fieldset class="mtg-fs"><legend>' + tr("3. Is your child learning English?", "3. ¿Su hijo o hija está aprendiendo inglés?") + '</legend>' +
      '<label class="mtg-radio"><input type="checkbox" name="el"' + (state.el ? " checked" : "") + "> " + tr("Yes, my child is learning English", "Sí, mi hijo o hija está aprendiendo inglés") + "</label></fieldset>" +
      '<p><button type="submit" class="button"' + (cur ? "" : " disabled") + ">" + tr("Make my meeting guide", "Crear mi guía para la reunión") + "</button></p></form>";
    var f = $("form", root);
    $$("input[name=age]", f).forEach(function (r) { r.addEventListener("change", function () { state.age = r.value; }); });
    $("input[name=el]", f).addEventListener("change", function (e) { state.el = e.target.checked; });
    var ch = $("[data-change]", f); if (ch) ch.addEventListener("click", function () { state.id = null; form(); var q = $("#mtg-q"); if (q) q.focus(); });
    var run = function () {
      var text = $("#mtg-q").value.trim(), out = $(".mtg-res", f); if (!text) return;
      var render = function (list) {
        if (!list.length) { out.innerHTML = "<p>" + tr("No district matched. Try another name or ZIP code.", "Ningún distrito coincide. Pruebe con otro nombre o código postal.") + "</p>"; return; }
        out.innerHTML = '<ul class="pick">' + list.slice(0, 10).map(function (i) {
          return '<li><button type="button" class="secondary" data-i="' + i + '">' + tr("Choose ", "Elegir ") + esc(D.names[i][0]) + '</button> <span class="sub">' + esc((D.names[i][2] ? D.names[i][2] + ", " : "") + D.names[i][1]) + "</span></li>";
        }).join("") + "</ul>";
        $$("button[data-i]", out).forEach(function (b) { b.addEventListener("click", function () { state.id = D.ids[+b.getAttribute("data-i")]; form(); var s = $("button[type=submit]"); if (s) s.focus(); }); });
      };
      if (/^\d{5}$/.test(text)) {
        getJSON(BASE + "data/zip/" + text.slice(0, 2) + ".json").then(function (z) {
          render((z[text] || []).filter(function (x) { return x[0] in I; }).map(function (x) { return I[x[0]]; }));
        }).catch(function () { render([]); });
      } else {
        var norm = function (s) { return s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim(); };
        var w = norm(text).split(" "), hits = [];
        for (var i = 0; i < D.ids.length; i++) {
          var hay = norm(D.names[i][0] + " " + D.names[i][2] + " " + D.names[i][1]);
          if (w.every(function (x) { return hay.indexOf(x) >= 0; })) hits.push(i);
        }
        hits.sort(function (a, b) { return (D.enrollment[b] || 0) - (D.enrollment[a] || 0); });
        render(hits);
      }
    };
    var fb = $("[data-find]", f); if (fb) fb.addEventListener("click", run);
    var qi = $("#mtg-q", f); if (qi) qi.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); run(); } });
    f.addEventListener("submit", function (e) { e.preventDefault(); if (state.id) build(); });
  }

  function lines(n) { var s = ""; for (var i = 0; i < n; i++) s += '<span class="mtg-line" aria-hidden="true"></span>'; return s; }

  function build() {
    var out = $("#mtg-out"); out.hidden = false;
    out.innerHTML = '<p class="mtg-wait" aria-live="polite">' + tr("Putting your guide together…", "Preparando su guía…") + "</p>";
    try { history.replaceState(null, "", selfLink()); } catch (e) {}
    var D = A.data(), I = A.index(), nm = D.names[I[state.id]], st = nm[1];
    Promise.all([fetchDoc(districtPath(state.id)), getJSON(BASE + "data/help.json").catch(function () { return { states: {} }; })]).then(function (r) {
      var doc = r[0], help = r[1];
      var h1 = $("h1", doc), name = h1 && h1.getAttribute("data-name") ? h1.getAttribute("data-name") : nm[0];
      var stName = st;
      var crumbs = $$("nav.crumbs a", doc); if (crumbs.length > 1) stName = crumbs[1].textContent.trim() || stName;
      var topics = [], asks = [];
      TOPICS.forEach(function (t) {
        if (!t.when()) return;
        var sec = $('section[aria-labelledby="' + t.id + '"]', doc); if (!sec) return;
        var card = $("aside.mk", sec); var h2 = $("h2", sec); if (!card || !h2) return;
        var ps = $$(".mk-p", card).map(function (p) { return p.innerHTML; });
        var q = $(".mk-q q", card);
        topics.push({ id: t.id, title: h2.textContent.trim(), ps: ps });
        if (q) asks.push(q.textContent.trim());
      });
      var gen = GENERAL.all.concat(state.age === "young" ? GENERAL.young : state.age === "older" ? GENERAL.older : []).map(function (x) { return ES ? x[1] : x[0]; });
      gen.forEach(function (g) { if (asks.indexOf(g) < 0) asks.push(g); });
      var hs = (help.states || {})[st] || null;
      var today = new Date().toLocaleDateString(ES ? "es-US" : "en-US", { year: "numeric", month: "long", day: "numeric" });
      var src = districtPath(state.id);
      var html =
        '<article class="mtg-doc" aria-labelledby="mtg-h">' +
        '<header class="mtg-head"><p class="mtg-kicker">' + tr("IEP meeting guide", "Guía para la reunión del IEP") + "</p>" +
        '<h2 id="mtg-h">' + esc(name) + "</h2>" +
        '<p class="mtg-sub">' + esc(stName) + ". " + tr("Prepared ", "Preparada el ") + esc(today) + tr(" from federal data on IDEA Atlas.", " con datos federales de IDEA Atlas.") + "</p>" +
        '<div class="mtg-tools no-print"><button type="button" class="button" data-print>' + tr("Print or save as PDF", "Imprimir o guardar como PDF") + "</button>" +
        '<button type="button" class="secondary" data-copy>' + tr("Copy a link to this guide", "Copiar un enlace a esta guía") + "</button>" +
        '<a class="secondary-link" href="' + esc(otherLang()) + '" hreflang="' + (ES ? "en" : "es") + '" lang="' + (ES ? "en" : "es") + '">' + (ES ? "Read this guide in English" : "Lea esta guía en español") + "</a>" +
        '<button type="button" class="linkish" data-again>' + tr("Change my answers", "Cambiar mis respuestas") + "</button>" +
        '<span class="mtg-copied" aria-live="polite"></span></div></header>' +

        '<section class="mtg-sec" aria-labelledby="mtg-nums"><h3 id="mtg-nums">' + tr("What the numbers say about this district", "Lo que dicen las cifras sobre este distrito") + "</h3>" +
        '<p class="mtg-note">' + tr("These figures describe the whole district, not your child. They can help you ask good questions.", "Estas cifras describen a todo el distrito, no a su hijo o hija. Pueden ayudarle a hacer buenas preguntas.") + "</p>" +
        (topics.length ? topics.map(function (t) {
          return '<div class="mtg-topic"><h4>' + esc(t.title) + "</h4>" + t.ps.map(function (p, i) { return '<p class="' + (i ? "mtg-why" : "mtg-what") + '">' + p + "</p>"; }).join("") +
            '<p class="mtg-more no-print"><a href="' + esc(src) + "#" + t.id + '">' + tr("See the full section", "Ver la sección completa") + "</a></p></div>";
        }).join("") : "<p>" + tr("This district's page does not have enough figures for a summary.", "La página de este distrito no tiene suficientes cifras para un resumen.") + "</p>") + "</section>" +

        '<section class="mtg-sec" aria-labelledby="mtg-asks"><h3 id="mtg-asks">' + tr("Questions to bring", "Preguntas para llevar") + "</h3>" +
        '<ol class="mtg-asks">' + asks.map(function (q) { return "<li><span>" + esc(q) + "</span>" + lines(2) + "</li>"; }).join("") + "</ol></section>" +

        '<section class="mtg-sec" aria-labelledby="mtg-steps"><h3 id="mtg-steps">' + tr("Before, during, and after the meeting", "Antes, durante y después de la reunión") + "</h3>" +
        '<div class="mtg-steps">' + STEPS[ES ? "es" : "en"].map(function (s) { return '<div><h4>' + esc(s[0]) + "</h4><ul>" + s[1].map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul></div>"; }).join("") + "</div>" +
        '<p class="mtg-note">' + tr("This is general information about IDEA, the federal special education law, not legal advice. Some details differ by state.", "Esta es información general sobre IDEA, la ley federal de educación especial, no asesoría legal. Algunos detalles cambian según el estado.") + "</p>" +
        '<p class="mtg-more">' + tr("To share who your child is, in their words and yours, ", "Para compartir quién es su hijo o hija, con sus palabras y las suyas, ") +
        '<a href="' + (ES ? "https://www.sumanrath.org/tools/our-voice/es/" : "https://www.sumanrath.org/tools/our-voice/") + '"' + (ES ? ' lang="en"' : "") + '>Our Voice at the IEP Table</a>' +
        tr(" helps you write a statement for the team. It is free and runs on your own device.", " le ayuda a preparar un aporte para el equipo. Es gratuita y funciona en su propio dispositivo.") + "</p></section>" +

        '<section class="mtg-sec" aria-labelledby="mtg-help"><h3 id="mtg-help">' + tr("Free help in ", "Ayuda gratuita en ") + esc(stName) + "</h3>" +
        '<p>' + tr("Parent centers are funded by the U.S. Department of Education to help families with special education, at no cost. They can explain your rights, help you prepare, and sometimes go to a meeting with you.",
                   "Los centros para padres reciben fondos del Departamento de Educación de EE. UU. para ayudar a las familias con la educación especial, sin costo. Pueden explicarle sus derechos, ayudarle a prepararse y a veces acompañarle a una reunión.") + "</p>" +
        (hs && hs.pc.length ? '<ul class="mtg-orgs">' + hs.pc.map(function (o) { return '<li><a href="' + esc(o.w) + '">' + esc(o.n) + '</a> <span class="mtg-url print-only">' + esc(o.w.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "")) + "</span></li>"; }).join("") + "</ul>" : "") +
        '<p><a href="' + esc((hs && hs.dir) || help.pc_all || "https://www.parentcenterhub.org/find-your-center/") + '">' + tr("Find every parent center that serves ", "Encuentre todos los centros para padres que atienden ") + esc(stName) + "</a></p>" +
        '<p>' + tr("Every state also has a disability rights organization that can give free legal information and, in some cases, legal help.",
                   "Cada estado también tiene una organización de derechos de las personas con discapacidad que puede dar información legal gratuita y, en algunos casos, ayuda legal.") + "</p>" +
        (hs && hs.pa.length ? '<ul class="mtg-orgs">' + hs.pa.map(function (o) { return '<li><a href="' + esc(o.w) + '">' + esc(o.n) + '</a> <span class="mtg-url print-only">' + esc(o.w.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "")) + "</span></li>"; }).join("") + "</ul>" :
          '<p><a href="' + esc(help.pa_all || "https://www.ndrn.org/about/ndrn-member-agencies/") + '">' + tr("Find your state's disability rights organization", "Encuentre la organización de derechos de las personas con discapacidad de su estado") + "</a></p>") +
        "</section>" +

        '<section class="mtg-sec mtg-notes print-only" aria-label="' + tr("Notes", "Notas") + '"><h3>' + tr("Notes", "Notas") + "</h3>" + lines(8) + "</section>" +
        '<footer class="mtg-foot"><p>' + tr("Source: IDEA Atlas, ", "Fuente: IDEA Atlas, ") + '<a href="' + esc(location.origin + src) + '">' + esc((location.host + src)) + "</a>. " +
        tr("Federal data from the U.S. Department of Education and the U.S. Census Bureau; see the district page for the year of each figure.",
           "Datos federales del Departamento de Educación y de la Oficina del Censo de EE. UU.; vea la página del distrito para el año de cada cifra.") + "</p></footer></article>";
      out.innerHTML = html;
      document.body.classList.add("mtg-on");
      $("[data-print]", out).addEventListener("click", function () { window.print(); });
      $("[data-again]", out).addEventListener("click", function () { out.hidden = true; document.body.classList.remove("mtg-on"); form(); var a = $("#mtg-app button[type=submit]"); if (a) a.focus(); });
      $("[data-copy]", out).addEventListener("click", function () {
        var msg = $(".mtg-copied", out), link = selfLink();
        var done = function () { msg.textContent = tr(" Link copied.", " Enlace copiado."); };
        try { navigator.clipboard.writeText(link).then(done, function () { msg.textContent = " " + link; }); } catch (e) { msg.textContent = " " + link; }
      });
      var h = $("#mtg-h", out); h.setAttribute("tabindex", "-1"); h.focus();
      try { document.title = (ES ? "Guía para la reunión del IEP: " : "IEP meeting guide: ") + name + " | IDEA Atlas"; } catch (e) {}
    }).catch(function () {
      out.innerHTML = "<p>" + tr("The guide could not be made right now. Please try again, or open ", "No se pudo crear la guía ahora. Inténtelo de nuevo o abra ") +
        '<a href="' + esc(districtPath(state.id)) + '">' + tr("the district page", "la página del distrito") + "</a>.</p>";
    });
  }

  function init() {
    A = window.ATLAS; if (!A || !$("#mtg-app")) return;
    ES = A.ES; tr = A.tr; esc = A.esc; BASE = A.BASE;
    var q = new URLSearchParams(location.search);
    if (q.get("id")) state.id = q.get("id");
    if (["young", "school", "older"].indexOf(q.get("age")) >= 0) state.age = q.get("age");
    state.el = q.get("el") === "1";
    A.load().then(function () {
      if (state.id && !(state.id in A.index())) state.id = null;
      form();
      if (state.id && q.get("age")) build();
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
