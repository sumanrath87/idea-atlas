"""Installable atlas and partner widget: the web app manifests, the service worker, the offline pages,
"My district", and the /widget/ pages (English and Spanish).

The Spanish manifest, service worker and offline page live under es/, so build/split_es.py carries them to
the Spanish site (es.atlas.sumanrath.org) with the Spanish pages, without any change of path.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
from pathlib import Path

E = html.escape
ES_ORIGIN = os.environ.get("ATLAS_ES_ORIGIN", "https://es.atlas.sumanrath.org").rstrip("/")

# Files every page uses; the service worker keeps them ready for offline use.
CORE_ASSETS = ("atlas.css", "atlas.js", "display.js", "manrope-latin-wght-normal.woff2", "manrope-latin-ext-wght-normal.woff2",
               "vollkorn-latin-wght-normal.woff2", "vollkorn-latin-ext-wght-normal.woff2", "icon-32.png", "icon-180.png", "icon-192.png", "icon-512.png")
OFFLINE = {"en": "offline/", "es": "es/sin-conexion/"}
PAPER = "#faf6ee"   # --paper in atlas.css


def manifest_link(lang: str, BASE: str) -> str:
    return f'<link rel="manifest" href="{BASE}{"es/" if lang == "es" else ""}manifest.webmanifest">'


def build_hash(out: Path, VERSION: str) -> str:
    """A short hash of the shared files (top level of assets/) and the version: a new one names a new cache."""
    h = hashlib.sha256(VERSION.encode())
    for f in sorted((out / "assets").iterdir()):
        if f.is_file():
            h.update(f.name.encode())
            h.update(f.read_bytes())
    return h.hexdigest()[:12]


def manifest(lang: str, BASE: str) -> str:
    es = lang == "es"
    start = BASE + ("es/" if es else "")
    icons = [{"src": f"{BASE}assets/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
             {"src": f"{BASE}assets/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
             {"src": f"{BASE}assets/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]
    m = {"id": start, "name": "IDEA Atlas en español" if es else "IDEA Atlas", "short_name": "IDEA Atlas",
         "description": ("Datos de educación especial de cada distrito escolar de EE. UU., en palabras sencillas." if es
                         else "Special education data for every U.S. school district, in plain words."),
         "lang": lang, "dir": "ltr", "start_url": start, "scope": start, "display": "standalone",
         "background_color": PAPER, "theme_color": PAPER, "icons": icons}
    return json.dumps(m, ensure_ascii=False, indent=1) + "\n"


SW = r"""/* IDEA Atlas offline support. Pages: network first, then the saved copy, then the offline page.
   Shared files (styles, scripts, fonts, icons): saved copy first. The cache name changes with every build of
   those files, and older caches are deleted, so nothing is kept across versions. */
var V = "atlas-%(hash)s", PAGES = V + "-pages", BASE = "%(base)s", HOME = "%(home)s", OFFLINE = "%(offline)s";
var CORE = %(core)s.concat([HOME, OFFLINE]);
var MAX_PAGES = 60, MAX_DATA = 40;

self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(V).then(function (c) {
    return Promise.all(CORE.map(function (u) {
      return fetch(new Request(u, {cache: "reload"})).then(function (r) { if (r.ok) return c.put(u, r); }).catch(function () {});
    }));
  }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) { return k.indexOf("atlas-") === 0 && k !== V && k !== PAGES; })
      .map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

function trim(name, max) {
  return caches.open(name).then(function (c) {
    return c.keys().then(function (keys) {
      return Promise.all(keys.slice(0, Math.max(0, keys.length - max)).map(function (k) { return c.delete(k); }));
    });
  });
}
function keep(name, req, res, max) {
  if (!res || !res.ok || res.type !== "basic") return;
  var copy = res.clone();
  caches.open(name).then(function (c) { return c.put(req, copy); }).then(function () { if (max) return trim(name, max); }).catch(function () {});
}

self.addEventListener("fetch", function (e) {
  var req = e.request;
  if (req.method !== "GET") return;
  var url;
  try { url = new URL(req.url); } catch (err) { return; }
  if (url.origin !== self.location.origin || url.pathname.indexOf(BASE) !== 0) return;
  var path = url.pathname.slice(BASE.length);
  if (req.mode === "navigate") {
    e.respondWith(fetch(req).then(function (res) { keep(PAGES, req, res, MAX_PAGES); return res; }).catch(function () {
      return caches.match(req, {ignoreSearch: true}).then(function (r) { return r || caches.match(OFFLINE); });
    }));
    return;
  }
  if (path.indexOf("assets/") === 0 && path.indexOf("assets/og/") !== 0) {
    e.respondWith(caches.match(req).then(function (r) {
      return r || fetch(req).then(function (res) { keep(V, req, res); return res; });
    }));
    return;
  }
  if (path.indexOf("data/") === 0) {
    e.respondWith(fetch(req).then(function (res) { keep(PAGES, req, res, MAX_PAGES + MAX_DATA); return res; }).catch(function () {
      return caches.match(req).then(function (r) { return r || Response.error(); });
    }));
  }
});
"""


def service_worker(lang: str, BASE: str, h: str) -> str:
    core = [f"{BASE}assets/{a}" for a in CORE_ASSETS]
    return SW % {"hash": h + ("-es" if lang == "es" else ""), "base": BASE, "home": BASE + ("es/" if lang == "es" else ""),
                 "offline": BASE + OFFLINE[lang], "core": json.dumps(core)}


def offline_page(lang: str, *, page, BASE: str) -> str:
    if lang == "es":
        body = f"""
<h1>Sin conexión</h1>
<p class="lede">No tiene conexión a internet. Las páginas que ya abrió antes siguen funcionando.</p>
<p>Cuando vuelva la conexión, <a href="{BASE}es/">vuelva a la búsqueda</a> o recargue esta página.</p>
"""
        return page("Sin conexión", body, desc="No tiene conexión a internet. Las páginas que ya abrió siguen funcionando.",
                    path=BASE + OFFLINE["es"], crumbs=[("IDEA Atlas", BASE + "es/")], lang="es",
                    extra_head='<meta name="robots" content="noindex">')
    body = f"""
<h1>You're offline</h1>
<p class="lede">You're offline. Pages you've opened before still work.</p>
<p>When you are back online, <a href="{BASE}">go back to search</a> or reload this page.</p>
"""
    return page("You're offline", body, desc="You're offline. Pages you've opened before still work.",
                path=BASE + OFFLINE["en"], crumbs=[("IDEA Atlas", BASE)], extra_head='<meta name="robots" content="noindex">')


def write_app_files(out: Path, *, BASE: str, VERSION: str, page, write) -> None:
    """Manifests, service workers and offline pages for both languages. Call after the assets are copied."""
    h = build_hash(out, VERSION)
    for lang, pre in (("en", ""), ("es", "es/")):
        (out / pre).mkdir(parents=True, exist_ok=True)
        (out / pre / "manifest.webmanifest").write_text(manifest(lang, BASE), encoding="utf-8")
        (out / pre / "sw.js").write_text(service_worker(lang, BASE, h), encoding="utf-8")
        write(OFFLINE[lang] + "index.html", offline_page(lang, page=page, BASE=BASE))


# ---------------------------------------------------------------- "My district"

def save_button(lang: str) -> str:
    """On a district page, beside Print. atlas.js gives it its words and its action; the status is read aloud."""
    t = "Guardar como mi distrito" if lang == "es" else "Save as my district"
    return f'<button type="button" data-mine>{t}</button><span class="visually-hidden" data-mine-status aria-live="polite"></span>'


def home_line(lang: str, BASE: str) -> str:
    """At the top of the home page: a link to the saved district. Filled before the page is drawn, so nothing moves."""
    es = lang == "es"
    lead, open_ = ("Su distrito:", "abrirlo") if es else ("Your district:", "open it")
    href = BASE + ("es/distrito/" if es else "district/")
    return (f'<p class="my-district" id="my-district" hidden></p>'
            f'<script>(function(){{try{{var m=JSON.parse(localStorage.getItem("atlas-my-district")||"null");'
            f'if(!m||!/^[0-9A-Za-z]+$/.test(m.id))return;var p=document.getElementById("my-district"),s=document.createElement("span"),a=document.createElement("a");'
            f's.textContent={json.dumps(lead)}+" "+String(m.name||m.id)+" \\u2014 ";a.href={json.dumps(href)}+m.id+"/";a.textContent={json.dumps(open_)};'
            f'p.appendChild(s);p.appendChild(a);p.hidden=false;}}catch(e){{}}}})();</script>')


# ---------------------------------------------------------------- help: add to your phone

def phone_help(lang: str) -> str:
    if lang == "es":
        return ('<section aria-labelledby="h-phone"><h2 id="h-phone">Agregar IDEA Atlas a su teléfono</h2>'
                '<p>Puede poner el atlas en la pantalla de inicio de su teléfono, como una aplicación. No necesita una tienda de aplicaciones.</p>'
                '<ul><li>En un iPhone, abra el atlas en Safari, toque el botón Compartir y luego <strong>Agregar a pantalla de inicio</strong>.</li>'
                '<li>En un teléfono Android, abra el atlas en Chrome, toque el menú (los tres puntos) y luego <strong>Instalar aplicación</strong> o <strong>Agregar a la pantalla principal</strong>.</li></ul>'
                '<p>Las páginas que ya abrió también funcionan sin conexión. En la página de un distrito, el botón <strong>Guardar como mi distrito</strong> '
                'pone un enlace a ese distrito al principio de la página de inicio. Se guarda solo en su dispositivo.</p></section>')
    return ('<section aria-labelledby="h-phone"><h2 id="h-phone">Add IDEA Atlas to your phone</h2>'
            '<p>You can put the atlas on your phone’s home screen, like an app. You do not need an app store.</p>'
            '<ul><li>On an iPhone, open the atlas in Safari, tap the Share button, then tap <strong>Add to Home Screen</strong>.</li>'
            '<li>On an Android phone, open the atlas in Chrome, tap the menu (the three dots), then tap <strong>Install app</strong> or <strong>Add to home screen</strong>.</li></ul>'
            '<p>Pages you have opened before also work without a connection. On a district page, the <strong>Save as my district</strong> button '
            'puts a link to that district at the top of the home page. It is saved only on your device.</p></section>')


# ---------------------------------------------------------------- partner widget

def widget_js(src: str, *, BASE: str, ATLAS_ORIGIN: str) -> str:
    return src.replace("__ATLAS_EN__", ATLAS_ORIGIN + BASE).replace("__ATLAS_ES__", ES_ORIGIN + BASE)


def snippet(lang: str, *, ATLAS_ORIGIN: str, BASE: str, state: str = "") -> str:
    attrs = (' data-lang="es"' if lang == "es" else "") + (f' data-state="{state}"' if state else "")
    return f'<div data-idea-atlas{attrs}></div>\n<script src="{ATLAS_ORIGIN}{BASE}assets/widget.js" async></script>'


def widget_page(lang: str, *, page, BASE: str, ATLAS_ORIGIN: str) -> str:
    es = lang == "es"
    code = E(snippet(lang, ATLAS_ORIGIN=ATLAS_ORIGIN, BASE=BASE))
    lang_attr = ' data-lang="es"' if es else ""
    demo = f'<div class="widget-demo"><div data-idea-atlas{lang_attr}></div></div><script src="{BASE}assets/widget.js" async></script>'
    copy = ('<div class="copy-code"><pre><code id="w-code">{code}</code></pre>'
            '<p class="row"><button type="button" class="secondary" data-copy-code="w-code">{btn}</button>'
            '<span class="hint" data-copy-status aria-live="polite"></span></p></div>')
    if es:
        body = f"""
<h1>Cuadro de búsqueda para su sitio web</h1>
<p class="lede">Un pequeño cuadro de búsqueda que otras organizaciones pueden poner en su sitio web. Las familias escriben el nombre de su distrito, su ciudad o su código postal y llegan a la página del distrito en IDEA Atlas.</p>
<section aria-labelledby="w-demo"><h2 id="w-demo">Pruébelo</h2>
<p>Así se verá en su sitio. Escriba, por ejemplo, Newark o 07042.</p>
{demo}</section>
<section aria-labelledby="w-code-h"><h2 id="w-code-h">Copie este código</h2>
<p>Pegue estas dos líneas en su página, donde quiera que aparezca el cuadro. Es gratis y no necesita una cuenta.</p>
{copy.format(code=code, btn="Copiar el código")}</section>
<section aria-labelledby="w-opt"><h2 id="w-opt">Opciones</h2>
<p>Agregue estas opciones a la línea <code>&lt;div data-idea-atlas&gt;</code>:</p>
<ul>
<li><code>data-lang="es"</code>: el cuadro aparece en español y los enlaces llevan a las páginas en español. Sin esta opción, el cuadro está en inglés.</li>
<li><code>data-state="NJ"</code>: busca solo en un estado. Use la abreviatura de dos letras del estado.</li>
</ul>
<p>Por ejemplo: <code>&lt;div data-idea-atlas data-lang="es" data-state="NJ"&gt;&lt;/div&gt;</code></p></section>
<section aria-labelledby="w-how"><h2 id="w-how">Cómo funciona</h2>
<ul>
<li>El cuadro tiene una etiqueta, funciona con el teclado y anuncia cuántos distritos encontró a los lectores de pantalla.</li>
<li>Toma los colores claros u oscuros del dispositivo de la persona y no cambia el estilo del resto de su página.</li>
<li>Carga la lista de distritos solo cuando alguien usa el cuadro. No usa cookies y no guarda lo que se escribe.</li>
<li>Muestra un enlace a IDEA Atlas como fuente de los datos. Por favor, no lo quite.</li>
</ul>
<p>Si prefiere mostrar las cifras de un solo distrito, use el enlace <strong>Insertar este distrito en su sitio web</strong> que aparece en cada página de distrito.</p></section>
"""
        return page("Cuadro de búsqueda para su sitio web", body,
                    desc="Un cuadro gratuito de búsqueda de distritos escolares para el sitio web de su organización, con enlaces a IDEA Atlas.",
                    path=BASE + "es/widget/", crumbs=[("IDEA Atlas", BASE + "es/")], lang="es", alt=BASE + "widget/")
    body = f"""
<h1>Search box for your website</h1>
<p class="lede">A small search box other organizations can put on their own website. Families type their district's name, their city, or their ZIP code and go straight to the district's page on IDEA Atlas.</p>
<section aria-labelledby="w-demo"><h2 id="w-demo">Try it</h2>
<p>This is how it will look on your site. Type, for example, Newark or 07042.</p>
{demo}</section>
<section aria-labelledby="w-code-h"><h2 id="w-code-h">Copy this code</h2>
<p>Paste these two lines into your page where you want the box to appear. It is free, and you do not need an account.</p>
{copy.format(code=code, btn="Copy the code")}</section>
<section aria-labelledby="w-opt"><h2 id="w-opt">Options</h2>
<p>Add these to the <code>&lt;div data-idea-atlas&gt;</code> line:</p>
<ul>
<li><code>data-lang="es"</code>: the box is in Spanish and its links go to the Spanish pages. Without it, the box is in English.</li>
<li><code>data-state="NJ"</code>: search only one state. Use the state's two-letter abbreviation.</li>
</ul>
<p>For example: <code>&lt;div data-idea-atlas data-lang="es" data-state="NJ"&gt;&lt;/div&gt;</code></p></section>
<section aria-labelledby="w-how"><h2 id="w-how">How it works</h2>
<ul>
<li>The box has a label, works with the keyboard, and tells screen reader users how many districts it found.</li>
<li>It follows the light or dark setting of the person's device and does not change the look of the rest of your page.</li>
<li>It loads the list of districts only when someone uses the box. It sets no cookies and does not save what people type.</li>
<li>It shows a link to IDEA Atlas as the source of the data. Please keep it.</li>
</ul>
<p>To show the figures for one district instead, use <strong>Embed this district on your website</strong> on any district page.</p></section>
"""
    return page("Search box for your website", body,
                desc="A free school district search box for your organization's website, with links to IDEA Atlas.",
                path=BASE + "widget/", crumbs=[("IDEA Atlas", BASE)], alt=BASE + "es/widget/")
