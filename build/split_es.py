"""Split the Spanish pages onto their own site, es.atlas.sumanrath.org.

Run after build/site.py. It reads the finished site/ folder and:
  1. moves every Spanish page (site/es/...) to site_es/es/..., keeping its path, so all links,
     scripts and saved bookmarks keep the same shape on the new address;
  2. copies the shared scripts, styles and data files the Spanish pages need into site_es/;
  3. points links between the two languages at the other site's full address;
  4. leaves a tiny forwarding page at each old Spanish address on the English site, so old
     links and search results carry over (meta refresh, canonical link, script and a visible link);
  5. writes the Spanish site's own sitemaps, robots.txt, CNAME, home redirect and IndexNow key,
     and takes the Spanish sitemaps out of the English sitemap index.

Both sites stay under GitHub Pages' 1 GB limit this way. Usage: python build/split_es.py
"""
from __future__ import annotations

import html
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
OUT = ROOT / "site_es"
EN = os.environ.get("ATLAS_ORIGIN", "https://atlas.sumanrath.org").rstrip("/")
ES = os.environ.get("ATLAS_ES_ORIGIN", "https://es.atlas.sumanrath.org").rstrip("/")
KEEP_LOCAL = ("es/", "assets/", "data/", "favicon.ico")   # paths the Spanish site serves itself

# Runs first in the Spanish site's atlas.js: any request or link the scripts build for an English page
# (for example the English district page a report reads) goes to the English site.
SHIM = """/* Spanish site: requests and links for English pages go to %(en)s */
(function () {
  var EN = "%(en)s", keep = /^\\/(es\\/|assets\\/|data\\/|favicon)/;
  function fix(u) {
    if (typeof u !== "string") return u;
    if (u.charAt(0) === "/" && u.charAt(1) !== "/" && !keep.test(u)) return EN + u;
    return u;
  }
  var f = window.fetch; if (f) window.fetch = function (u, o) { return f.call(this, fix(u), o); };
  function fixLinks(root) {
    Array.prototype.forEach.call((root.querySelectorAll ? root : document).querySelectorAll("a[href^='/'],form[action^='/']"), function (a) {
      var at = a.tagName === "FORM" ? "action" : "href", v = a.getAttribute(at), w = fix(v); if (w !== v) a.setAttribute(at, w);
    });
  }
  if (window.MutationObserver) new MutationObserver(function (ms) {
    ms.forEach(function (m) { Array.prototype.forEach.call(m.addedNodes, function (n) { if (n.nodeType === 1) { if (n.matches && n.matches("a[href^='/']")) fixLinks(n.parentNode || document); else fixLinks(n); } }); });
  }).observe(document.documentElement, { childList: true, subtree: true });
  document.addEventListener("DOMContentLoaded", function () { fixLinks(document); });
})();
"""

STUB = ('<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>IDEA Atlas en español</title>'
        '<meta name="robots" content="noindex"><link rel="canonical" href="{u}"><meta http-equiv="refresh" content="0; url={u}">'
        '<script>location.replace("{u}"+location.search+location.hash)</script></head><body>'
        '<p>IDEA Atlas en español está ahora en <a href="{u}">{u}</a>.</p></body></html>')


def rewrite_es(text: str) -> str:
    """Links on a Spanish page: Spanish addresses get the new origin, English pages get the English origin."""
    text = text.replace(EN + "/es/", ES + "/es/").replace(EN + "/es\"", ES + "/es/\"")

    def local(m):
        attr, path = m.group(1), m.group(2)
        if path.startswith(KEEP_LOCAL) or path == "":
            return m.group(0)
        return f'{attr}="{EN}/{path}"'
    return re.sub(r'\b(href|action)="/(?!/)([^"]*)"', local, text)


def rewrite_en(text: str) -> str:
    """Links on an English page to Spanish pages point at the Spanish site."""
    text = text.replace(EN + "/es/", ES + "/es/")
    return re.sub(r'\b(href|action)="/es/', lambda m: f'{m.group(1)}="{ES}/es/', text)


def main() -> int:
    src = SITE / "es"
    if not src.is_dir():
        print("No site/es folder: run build/site.py first", file=sys.stderr)
        return 1
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()

    # 1. Spanish pages
    shutil.copytree(src, OUT / "es")
    n_pages = 0
    for p in (OUT / "es").rglob("*"):
        if p.is_file() and p.suffix in (".html", ".xml", ".json", ".txt"):
            p.write_text(rewrite_es(p.read_text(encoding="utf-8")), encoding="utf-8")
            n_pages += p.suffix == ".html"

    # 2. shared files
    for name in ("assets", "data"):
        shutil.copytree(SITE / name, OUT / name)
    for name in ("favicon.ico", "062373af13cbbbdba391371504b0adc7.txt"):
        if (SITE / name).exists():
            shutil.copy2(SITE / name, OUT / name)
    js = OUT / "assets" / "atlas.js"
    js.write_text(SHIM % {"en": EN} + js.read_text(encoding="utf-8"), encoding="utf-8")

    # 3. English pages: links to Spanish pages go to the new site
    n_en = 0
    for p in SITE.rglob("*.html"):
        if p.is_relative_to(src):
            continue
        t = p.read_text(encoding="utf-8")
        if "/es/" in t:
            u = rewrite_en(t)
            if u != t:
                p.write_text(u, encoding="utf-8")
                n_en += 1
    for p in (SITE / "data").rglob("*.json"):
        t = p.read_text(encoding="utf-8")
        if EN + "/es/" in t:
            p.write_text(t.replace(EN + "/es/", ES + "/es/"), encoding="utf-8")

    # 4. forwarding pages at the old Spanish addresses
    stubs = 0
    olds = [p for p in src.rglob("index.html")]
    shutil.rmtree(src)
    for p in olds:
        rel = p.relative_to(SITE).parent.as_posix()          # es/distrito/0100002
        u = html.escape(f"{ES}/{rel}/")
        d = SITE / rel
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(STUB.format(u=u), encoding="utf-8")
        stubs += 1

    # 5. sitemaps and site files
    es_locs = []
    for sm in sorted(SITE.glob("sitemap-*.xml")):
        t = sm.read_text(encoding="utf-8")
        locs = re.findall(r"<url>.*?</url>", t, flags=re.S)
        mine = [l for l in locs if f"{EN}/es/" in l or f"{ES}/es/" in l]
        if not mine:
            continue
        rest = [l for l in locs if l not in set(mine)]
        es_locs += [l.replace(f"{EN}/es/", f"{ES}/es/") for l in mine]
        if rest:
            sm.write_text(t.split("<url>")[0] + "\n".join(rest) + "\n</urlset>\n", encoding="utf-8")
        else:
            sm.unlink()
    head = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    parts = []
    for i in range(0, len(es_locs), 40000):
        name = f"sitemap-{i // 40000 + 1}.xml"
        (OUT / name).write_text(head + "\n".join(es_locs[i:i + 40000]) + "\n</urlset>\n", encoding="utf-8")
        parts.append(name)
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"<sitemap><loc>{ES}/{n}</loc></sitemap>\n" for n in parts) + "</sitemapindex>\n", encoding="utf-8")
    idx = SITE / "sitemap.xml"
    kept = [n.name for n in sorted(SITE.glob("sitemap-*.xml"))]
    idx.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                   + "".join(f"<sitemap><loc>{EN}/{n}</loc></sitemap>\n" for n in kept) + "</sitemapindex>\n", encoding="utf-8")
    robots = (SITE / "robots.txt").read_text(encoding="utf-8")
    (OUT / "robots.txt").write_text(robots.replace(f"{EN}/sitemap.xml", f"{ES}/sitemap.xml"), encoding="utf-8")
    (OUT / "CNAME").write_text(ES.split("://", 1)[1] + "\n", encoding="utf-8")
    (OUT / "index.html").write_text(STUB.format(u=html.escape(f"{ES}/es/")), encoding="utf-8")
    nf = OUT / "es" / "404.html"
    if not nf.exists() and (SITE / "404.html").exists():
        shutil.copy2(SITE / "404.html", OUT / "404.html")
        (OUT / "404.html").write_text(rewrite_es((OUT / "404.html").read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Spanish site: {n_pages:,} pages in {OUT}; {len(es_locs):,} sitemap addresses")
    print(f"English site: {n_en:,} pages now link to {ES}; {stubs:,} forwarding pages at the old Spanish addresses")
    return 0


if __name__ == "__main__":
    sys.exit(main())
