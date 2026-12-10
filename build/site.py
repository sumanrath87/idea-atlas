"""Stage 3: build the IDEA Atlas website as plain static files.

Reads   clean/output/districts.csv, clean/output/zip_lookup.json, build/geo/*.json
Writes  site/tools/idea-atlas/...   (upload this folder as is)

Run:    python build/site.py [--preview]
        --preview adds "noindex" so search engines skip the private preview.
"""
from __future__ import annotations

import csv
import html
import json
import os

import abbrev
from typeset import typeset
import math
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import es_site  # noqa: E402
import pwa  # noqa: E402
from measures import (ATLAS_ORIGIN, BASE, CATEGORIES, MAP_MEASURES, MEASURES, SITE, SOURCES, STATUS,  # noqa: E402
                      STATE_NOTES, STATUS_TEXT, VERSION, TERMS, PLAIN, DOI)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / BASE.strip("/")
ASSETS = Path(__file__).resolve().parent / "assets"
PREVIEW = "--preview" in sys.argv
# Visitor counting: GoatCounter (no cookies, no personal data). Set ATLAS_GOATCOUNTER to the account code to switch it on.
GOATCOUNTER = os.environ.get("ATLAS_GOATCOUNTER", "").strip()
E = html.escape

KEEP_UPPER = {"ISD", "CISD", "USD", "ROE", "BOCES", "KIPP", "CSD", "SD", "ESD", "II", "III", "IV", "VI", "JT",
              "NYC", "PS", "HS", "MS", "LLC", "INC", "LEA", "UFSD", "CUSD", "CCSD", "SAU", "RSU", "MSAD", "CUD",
              "UHSD", "ESC", "IU", "STEM", "STEAM", "DC", "USA", "US", "PK", "K-12", "K-8", "ISD#", "R-I", "R-II"}


def nice_name(name: str) -> str:
    """Districts reported in all capitals are shown in title case; others as reported."""
    if not isinstance(name, str):
        return ""
    if name != name.upper() or not re.search(r"[A-Z]{3}", name):
        return name
    out = []
    for w in name.split(" "):
        core = re.sub(r"[^A-Z0-9#\-]", "", w)
        if core in KEEP_UPPER or re.fullmatch(r"[A-Z]?\d+[A-Z]?|#\d+|[A-Z]-\d+", core):
            out.append(w)
        else:
            out.append(re.sub(r"[A-Za-z]+", lambda m: m.group(0).capitalize(), w.lower()))
    s = " ".join(out)
    return re.sub(r"\b(Of|And|The|In|For|At)\b", lambda m: m.group(0).lower(), s).replace("Mc", "Mc")


def fmt(v: float, unit: str) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    if unit == "usd":
        return f"${v:,.0f}"
    return f"{v:,.1f}"


def cell(v, status: str, unit: str) -> str:
    code, text = STATUS.get(status, ("5", "Not reported"))
    if code == "0":
        return fmt(v, unit)
    if code == "1":
        return f"at least {fmt(v, unit)}"
    return text


GROUPS_BY: dict = {}  # 2023-24 civil rights counts by race and ethnicity: {leaid: [[group, enrolled, with IEPs, with IEPs suspended], ...]}
TRENDS: dict = {}     # district trend lines: {leaid: {"i": iep share, "s": spending, "p": child poverty}}
LABELS: dict = {}     # words repeated on every page (table captions, headings, row names), stored once in data/labels.json
NUMERIC = re.compile(r"^(at least )?[\d$,.\-–]+$|^—$")


def shared_label(x):
    """Replace a repeated word or phrase with its number in the shared label list; leave figures as they are."""
    if not isinstance(x, str) or NUMERIC.match(x):
        return x
    if x not in LABELS:
        LABELS[x] = len(LABELS)
    return LABELS[x]


LAST_CD: dict = {}    # chart data of the district page just built, reused by the Spanish page
# Figures that are the same on many district pages are written once in shared files the browser caches:
# data/page.json (table frames, national medians, category names) and data/st/<state>.json (state medians).
STATE_FILES: dict = {}   # state code -> {"q": [[25th pct, median, 75th pct] per measure], "p": {measure: [median text, middle-half text]}}
SHARED_CD: dict = {"tpl": [], "idx": {}, "n": {}, "nf": {}}


def _same(store: dict, key, value, what: str):
    """Keep one copy of a shared value; stop the build if two pages disagree, since the browser would show the wrong one."""
    if key in store and store[key] != value:
        raise ValueError(f"shared {what} differs for {key}: {store[key]!r} vs {value!r}")
    store[key] = value


def compact_cd(cd: dict) -> dict:
    """The page's chart data without what other pages share. atlas.js (expandCD) rebuilds the full form."""
    keys = [m[0] for m in MEASURES]
    s2 = cd["s2"]
    sf = STATE_FILES.setdefault(s2, {"q": {}, "p": {}})
    out = {k: v for k, v in cd.items() if k not in ("m", "t", "cats", "dh")}
    if cd.get("dh"):                          # discipline history: one copy in the state file, cached by the browser
        sf.setdefault("dh", {})[cd["id"]] = cd["dh"]
    out["v"] = []
    codes = ""
    for k in keys:
        v, code, lo, med, hi, nat = cd["m"][k]
        if len(code) != 1:
            raise ValueError(f"status code {code!r} is not one character")
        out["v"].append(v)
        codes += code
        _same(sf["q"], k, [lo, med, hi], "state quartiles")
        _same(SHARED_CD["n"], k, nat, "national median")
    out["c"] = codes
    cat_ix = {lbl: i for i, (_, lbl) in enumerate(CATEGORIES)}
    if "cats" in cd:
        out["cats"] = [[cat_ix[lbl], v] for lbl, v in cd["cats"]]
    tl = []
    for t_ in TABLES:
        sk = t_.get("sk")
        free = t_["id"] == "cat-cap"            # rows sorted by size, so the row names stay on the page
        rl = None if free else tuple(row[0] for row in t_["r"])
        key = (t_["id"], t_["k"], t_["c"], tuple(t_["h"]), rl, tuple(sk) if sk else None)
        if key not in SHARED_CD["idx"]:
            SHARED_CD["idx"][key] = len(SHARED_CD["tpl"])
            tpl = {"id": t_["id"], "k": t_["k"], "c": t_["c"], "h": list(t_["h"])}
            if rl is not None:
                tpl["rl"] = list(rl)
            if sk:
                tpl["sk"] = list(sk)
            SHARED_CD["tpl"].append(tpl)
        if sk:
            rows = []
            for k, row in zip(sk, t_["r"]):
                _same(sf["p"], k, [row[2], row[3]], "state median text")
                _same(SHARED_CD["nf"], k, row[4], "national median text")
                rows.append(shared_label(row[1]))
        elif free:
            rows = [[shared_label(c) for c in row] for row in t_["r"]]
        else:
            rows = [[shared_label(c) for c in row[1:]] for row in t_["r"]]
        tl.append([SHARED_CD["idx"][key], rows])
    if TABLES:
        out["t"] = tl
    return out


def write_shared_cd(out_dir: Path) -> None:
    keys = [m[0] for m in MEASURES]
    shared = {"keys": keys, "n": [SHARED_CD["n"].get(k) for k in keys], "nf": SHARED_CD["nf"], "tpl": SHARED_CD["tpl"],
              "cats": [[lbl, es_site.CAT_ES.get(lbl, lbl)] for _, lbl in CATEGORIES]}
    (out_dir / "data" / "page.json").write_text(json.dumps(shared, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    (out_dir / "data" / "st").mkdir(parents=True, exist_ok=True)
    for s2, sf in STATE_FILES.items():
        body = {"q": [sf["q"].get(k) for k in keys], "p": sf["p"]}
        if sf.get("dh"):
            body["dh"] = sf["dh"]
        (out_dir / "data" / "st" / f"{s2}.json").write_text(json.dumps(body, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
TABLES: list = []      # tables for the page being built; written into its data block and built in the browser
STATE_NAMES = [None]   # filled in main(): state code -> names and page paths
GUIDES_LIVE = [False]  # the Guides menu item and links appear once guides are published
SHORT_TERMS = [False]  # district pages carry only the question; the answer comes from one shared file


GRADE_WORDS = {"PK": "Pre-K", "KG": "Kindergarten", "UG": "Ungraded", "AE": "Adult education"}


def grade_word(code, es: bool = False):
    """NCES grade codes in words. N (not applicable) and M (missing) give None, so the row is left out."""
    if not isinstance(code, str) or code in ("N", "M", ""):
        return None
    if es:
        return {"PK": "Prekínder", "KG": "Kínder", "UG": "Sin grado", "AE": "Educación de adultos"}.get(code, code.lstrip("0") or code)
    return GRADE_WORDS.get(code, code.lstrip("0") or code)


GUIDE_FOR = {"s-who": ("how-to-read-district-data", "How to read your district's special education data"),
             "s-where": ("least-restrictive-environment", "Least restrictive environment, explained with real numbers"),
             "s-leave": ("indicators/1-graduation", "What the federal graduation indicator counts"),
             "s-disc": ("discipline", "Discipline data for students with disabilities")}


def guide_link(sid: str) -> str:
    """One link per section to the guide that explains it, once guides are published."""
    if not GUIDES_LIVE[0] or sid not in GUIDE_FOR:
        return ""
    rel, t = GUIDE_FOR[sid]
    return f'<p class="guide-link">Guide: <a href="{BASE}guides/{rel}/">{E(t)}</a></p>'


def guides_path() -> str:
    if not GUIDES_LIVE[0]:
        return ""
    return (f'<p class="more-path">Start with a <a href="{BASE}guides/">guide</a>: how to read district figures, what the law requires, '
            f'questions for IEP meetings, and the federal indicators, in plain words.</p>')


def explain(*keys: str) -> str:
    """Short "What is ...?" explainers: closed by default, one click to open, read well with a screen reader.
    On district pages the answer is filled from data/terms.json; without scripts a link leads to the glossary."""
    if SHORT_TERMS[0]:
        # Compact marker: the browser builds the same open/close questions from data/terms_q.json and
        # data/terms.json (one shared file instead of repeating them on 19,400 pages). Without scripts
        # the link leads to the glossary.
        return (f'<div class="explainers" data-terms="{" ".join(keys)}">'
                f'<p class="terms-fallback"><a href="{BASE}methods/#words">What these words mean</a></p></div>')
    items = "".join(f'<details class="explain"><summary>{E(TERMS[k][0])}</summary><p>{E(TERMS[k][1])}</p></details>' for k in keys)
    return f'<div class="explainers">{items}</div>'


ZERO_VERB = {"expulsion_idea": "expelled", "restraint_physical_idea": "physically restrained", "restraint_mechanical_idea": "mechanically restrained",
             "seclusion_idea": "secluded", "referral_idea": "referred to law enforcement", "arrest_idea": "arrested at school"}
ZERO_TEXT = {"oos_nodis": "No students without disabilities received an out-of-school suspension.",
             "oos_504": "No students with Section 504 plans received an out-of-school suspension.",
             "oos_idea": "No students with IEPs received an out-of-school suspension."}


def figs(text: str) -> str:
    """Escape a plain sentence and give its figures quiet emphasis; the state comparison in brackets stays soft."""
    h = E(text)
    h = re.sub(r"(?<!\()(\$[\d,]+|\b\d[\d,]*\.\d\b)", r'<span class="fig">\1</span>', h)
    h = re.sub(r", or ((?:about|nearly|fewer than) [^.]*)\.", r', or <span class="ev">\1</span>.', h)
    return re.sub(r"\((\$?[\d,]+(?:\.\d)?)\)", r'<span class="med">(\1)</span>', h)


MEANING_LEAD = ("id_rate", "env_80plus", "grad_regular", "oos_idea", "child_poverty")   # sections whose lead measure gets a "Making sense" card


def everyday(v: float) -> str:
    """A rate per 100 in words a family can picture: 'about 1 in 5', 'about half', 'nearly all'."""
    if v is None or pd.isna(v) or v <= 0:
        return ""
    if v < 1:
        return "fewer than 1 in 100"
    if v >= 95:
        return "nearly all"
    if 45 <= v <= 55:
        return "about half"
    if v <= 34:
        return f"about 1 in {round(100 / v)}"
    best = min(((k, d) for d in (3, 4, 5, 10) for k in range(1, d)), key=lambda kd: (abs(kd[0] / kd[1] - v / 100), kd[1]))
    return f"about {best[0]} in {best[1]}"


def add_everyday(sent: str, fv: str, v: float) -> str:
    """Close the sentence with the everyday version: '..., or about 1 in 5.'"""
    w = everyday(v)
    return sent[:-1] + f", or {w}." if w and sent.endswith(".") else sent


def plain_lines(r, keys, st_med) -> str:
    """Layer 1: one friendly sentence per measure, with a gentle comparison to the typical district in the state."""
    unit = {m[0]: m[4] for m in MEASURES}
    short = {m[0]: m[3] for m in MEASURES}
    state = STATE_NAMES[0].en[r.state] if STATE_NAMES[0] else (r.state_name.title() if isinstance(r.state_name, str) else "the state")
    out, zeros = [], []
    for k in keys:
        v, st = r[k], str(r[k + "_status"])
        code, text = STATUS.get(st, ("5", "Not reported"))
        if code in ("0", "1") and pd.notna(v):
            if code == "0" and v == 0 and k in ZERO_VERB:
                zeros.append(ZERO_VERB[k]); continue
            fv = fmt(v, unit[k])
            sent = ZERO_TEXT[k] if (code == "0" and v == 0 and k in ZERO_TEXT) else PLAIN[k].format(v=fv)
            if code == "1":
                sent = sent.replace("About " + fv, "At least " + fv).replace("about " + fv, "at least " + fv)
            if unit[k] == "per100" and not (code == "0" and v == 0):
                sent = add_everyday(sent, fv, v)
            sm = st_med[k].get(r.state, np.nan)
            if code == "0" and pd.notna(sm):
                if sm == 0:
                    sent += f" In the typical district in {state}, it was 0." if v else f" The same is true of the typical district in {state}."
                else:
                    tol = max(0.1 * abs(sm), 0.5 if unit[k] == "per100" else 50)
                    word = "about the same as" if abs(v - sm) <= tol else ("higher than" if v > sm else "lower than")
                    sent += f" That is {word} the typical district in {state} ({fmt(sm, unit[k])})."
            out.append(sent)
        else:
            out.append(f"{short[k]}: {text.lower() if text else 'not reported'}.".capitalize())
    if zeros:
        lst = zeros[0] if len(zeros) == 1 else ", ".join(zeros[:-1]) + (", or " if len(zeros) > 2 else " or ") + zeros[-1]
        out.append(f"No students with IEPs were {lst}.")
    return '<ul class="plain">' + "".join(f"<li>{figs(x)}</li>" for x in out) + "</ul>"


# ---------------------------------------------------------------- page frame

UI = {
    "en": {"skip": "Skip to main content", "sub": "Special education data for every U.S. school district", "nav_label": "IDEA Atlas",
           "nav": [("", "Map and search"), ("states/", "States"), ("guides/", "Guides"), ("compare/", "Compare"), ("report/", "Make a report"), ("history/", "History"), ("methods/", "About the data")],
           "all_tools": "", "crumb": "Breadcrumb", "suffix": "IDEA Atlas", "version": "Version",
           "foot1": 'IDEA Atlas, version {v}. Built from public federal data by <a href="{site}/">Dr. Suman Rath</a>. <a href="{base}methods/#cite">How to cite</a> · <a href="{site}/contact/">Report an error</a> · <a href="{base}download/">Download the data</a> · <a href="{base}teaching/">For instructors</a> · <a href="{base}for-reporters/">For reporters</a> · <a href="{base}accessibility/">Accessibility</a> · <a href="{site}/tools/idea-atlas/#feedback">Share feedback</a> · <a href="{site}/tools/">All tools</a>',
           "cite": 'Cite: Rath, S. (2026). <cite>IDEA Atlas: Special education data for every U.S. school district</cite> (Version {v}). <a href="https://doi.org/{doi}">https://doi.org/{doi}</a>',
           "foot2": "General information only, not legal advice. Figures describe what was reported, not the quality of a district's services.",
           "foot_label": "More from IDEA Atlas", "foot_by": 'IDEA Atlas, version {v}. Built from public federal data by <a href="{site}/">Dr. Suman Rath</a>.',
           "foot_cols": [("About the data", [("methods/", "How the figures are made"), ("download/", "Download the data"), ("methods/#cite", "How to cite"), ("accessibility/", "Accessibility")]),
                         ("For instructors and reporters", [("teaching/", "Teaching with IDEA Atlas"), ("for-reporters/", "For reporters"), ("widget/", "Search box for your website"), ("guides/", "Guides")]),
                         ("Help", [("help/", "Help using the atlas"), ("@/contact/", "Report an error"), ("@/tools/idea-atlas/#feedback", "Share feedback"), ("@/tools/", "More free tools")])],
           "other": "Español", "other_label": "Ver esta página en español"},
    "es": {"skip": "Saltar al contenido principal", "sub": "Datos de educación especial para cada distrito escolar de EE. UU.", "nav_label": "IDEA Atlas en español",
           "nav": [("es/", "Buscar un distrito"), ("es/estados/", "Estados"), ("es/guias/", "Guías"), ("es/comparar/", "Comparar"), ("es/informe/", "Crear un informe"), ("es/historia/", "Historia"), ("es/acerca-de-los-datos/", "Acerca de los datos")],
           "all_tools": "", "crumb": "Ruta de navegación", "suffix": "IDEA Atlas", "version": "Versión",
           "foot1": 'IDEA Atlas, versión {v}. Creado con datos federales públicos por <a href="{site}/">Dr. Suman Rath</a>. <a href="{base}es/acerca-de-los-datos/#cite">Cómo citar</a> · <a href="{site}/contact/">Informar un error</a> · <a href="{base}download/" hreflang="en">Descargar los datos (en inglés)</a> · <a href="{base}es/accesibilidad/">Accesibilidad</a> · <a href="{site}/tools/idea-atlas/#encuesta">Dar su opinión</a>',
           "cite": 'Cómo citar: Rath, S. (2026). <cite>IDEA Atlas: Special education data for every U.S. school district</cite> (Versión {v}). <a href="https://doi.org/{doi}">https://doi.org/{doi}</a>',
           "foot2": "Información general, no asesoría legal. Las cifras describen lo que se informó, no la calidad de los servicios de un distrito.",
           "foot_label": "Más de IDEA Atlas", "foot_by": 'IDEA Atlas, versión {v}. Creado con datos federales públicos por <a href="{site}/">Dr. Suman Rath</a>.',
           "foot_cols": [("Sobre los datos", [("es/acerca-de-los-datos/", "Cómo se hacen las cifras"), ("download/|en", "Descargar los datos (en inglés)"), ("es/acerca-de-los-datos/#cite", "Cómo citar"), ("es/accesibilidad/", "Accesibilidad")]),
                         ("Para empezar", [("es/guias/", "Guías"), ("es/informe/", "Crear un informe"), ("es/comparar/", "Comparar distritos"), ("es/widget/", "Cuadro de búsqueda para su sitio web")]),
                         ("Ayuda", [("es/ayuda/", "Ayuda para usar el atlas"), ("@/contact/", "Informar un error"), ("@/tools/idea-atlas/#encuesta", "Dar su opinión")])],
           "other": "English", "other_label": "View this page in English"},
}


_SEC_H2 = re.compile(r"<section\b[^>]*>\s*<h2\b[^>]*\bid=")


def ask_box(lang: str, path: str) -> str:
    """The "Ask a question" box, on every page. On a district or state page it answers about that place by default."""
    es = lang == "es"
    if re.search(r"/(district|distrito)/[^/]+/$", path):
        head = "Pregunte sobre este distrito" if es else "Ask about this district"
        ex = (["¿Cuántos estudiantes tienen IEP aquí?", "Graduación y abandono escolar", "Disciplina aquí", "Comparar con Newark, NJ"] if es else
              ["How many students have IEPs here?", "Graduation and dropping out", "Discipline here", "What is an IEP?"])
    elif re.search(r"/(state|estado)/[^/]+/$", path):
        head = "Pregunte sobre este estado" if es else "Ask about this state"
        ex = (["Inclusión en el distrito típico", "Suspensiones aquí", "Sujeción y aislamiento", "¿Qué significa por cada 100?"] if es else
              ["Inclusion in the typical district", "Suspensions here", "Restraint and seclusion", "What does per 100 mean?"])
    else:
        head = "Haga una pregunta" if es else "Ask a question"
        ex = (["Graduación en Houston ISD", "¿Qué es un plan 504?", "La escuela manda a mi hijo a casa temprano"] if es else
              ["Graduation in Houston ISD", "What is a 504 plan?", "The school keeps sending my son home early"])
    hint = ("Pregunte con sus propias palabras: un distrito, un estado, una palabra o lo que está pasando. Las respuestas vienen solo de las cifras y las guías del atlas, y lo que escribe no se guarda."
            if es else "Ask in your own words: a district, a state, a word, or what is happening. Answers come only from the atlas's figures and guides, and nothing you type is saved.")
    chips = "".join(f'<li><button type="button" class="link-btn" data-qa-example>{E(q)}</button></li>' for q in ex)
    return (f'<section id="ask" aria-labelledby="qa-title" class="panel qa qa-compact"><h2 id="qa-title">{E(head)}</h2><p class="hint">{E(hint)}</p>'
            f'<form id="qa-form" role="search" aria-label="{E(head)}" novalidate><label for="qa-q">{"Su pregunta" if es else "Your question"}</label><div class="row">'
            f'<input id="qa-q" name="ask" type="search" autocomplete="off" spellcheck="true" aria-describedby="qa-examples-h">'
            f'<button type="submit">{"Preguntar" if es else "Ask"}</button></div></form>'
            f'<p class="hint" id="qa-examples-h">{"Pruebe una de estas:" if es else "Try one of these:"}</p><ul class="qa-examples">{chips}</ul>'
            f'<p id="qa-live" class="visually-hidden" aria-live="polite"></p><div id="qa-out"></div></section>')


def page(title: str, body: str, *, desc: str, path: str, scripts: tuple[str, ...] = (),
         styles: tuple[str, ...] = (), crumbs: list[tuple[str, str]] | None = None, lang: str = "en", alt: str | None = None, extra_head: str = "", og_image: str = "assets/og.png", seo_title: str | None = None) -> str:
    """Page frame. alt is the same page in the other language, if there is one."""
    u = UI[lang]
    # The question box on every page (one per page; the home page and the guides hub have their own).
    if "/embed/" not in path:
        if 'id="qa-form"' in body:
            body = body.replace('<section aria-labelledby="qa-title"', '<section id="ask" aria-labelledby="qa-title"', 1)
        else:
            body = body + ask_box(lang, path)
        if "atlas.js" not in scripts:
            scripts = tuple(scripts) + ("atlas.js",)
    robots = '<meta name="robots" content="noindex, nofollow">' if PREVIEW else ""
    css = "".join(f'<link rel="stylesheet" href="{BASE}assets/{s}">' for s in styles)
    js = "".join(f'<script src="{BASE}assets/{s}" defer></script>' for s in scripts)
    nav = ""
    if crumbs:
        items = "".join(f'<li><a href="{u_}">{E(t)}</a></li>' for t, u_ in crumbs)
        nav = f'<nav class="crumbs" aria-label="{u["crumb"]}"><ol>{items}<li aria-current="page">{E(title)}</li></ol></nav>'
    other = "es" if lang == "en" else "en"
    alt_head = (f'<link rel="alternate" hreflang="{lang}" href="{ATLAS_ORIGIN}{path}">'
                f'<link rel="alternate" hreflang="{other}" href="{ATLAS_ORIGIN}{alt}">') if alt else ""
    switch = (f'<li class="lang"><a href="{alt}" hreflang="{other}" lang="{other}" aria-label="{E(u["other_label"])}">{u["other"]}</a></li>') if alt else ""
    links = "".join(f'<li><a href="{BASE}{p_}">{E(t)}</a></li>' for p_, t in u["nav"] if GUIDES_LIVE[0] or "guide" not in p_ and "guias" not in p_)
    tools = f'<li><a href="{SITE}/tools/">{u["all_tools"]}</a></li>' if u["all_tools"] else ""
    tools = (f'<li class="nav-ask"><a href="#ask">{"Preguntar" if lang == "es" else "Ask"}</a></li>' if "/embed/" not in path else "") + tools
    home = BASE + ("es/" if lang == "es" else "")
    def _fl(href, text):
        hl = ""
        if href.endswith("|en"):
            href, hl = href[:-3], ' hreflang="en"'
        url = SITE + href[1:] if href.startswith("@") else BASE + href
        return f'<li><a href="{url}"{hl}>{E(text)}</a></li>'
    foot_cols = "".join(f'<div class="foot-col"><h2 class="foot-h">{E(h)}</h2><ul>' + "".join(_fl(a, t) for a, t in items) + "</ul></div>"
                        for h, items in u["foot_cols"])
    st = seo_title or title
    # Social cards: the page's language, and the other language when the page has a translation.
    loc = {"en": "en_US", "es": "es_US"}
    og_loc = f'<meta property="og:locale" content="{loc[lang]}">' + (f'<meta property="og:locale:alternate" content="{loc[other]}">' if alt else "")
    # Search engines: breadcrumbs as structured data too, unless the page already gives its own.
    if crumbs and "BreadcrumbList" not in extra_head and "/embed/" not in path:
        _items = [(t, u_) for t, u_ in crumbs] + [(title, path)]
        extra_head += ('<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": t, "item": (u_ if u_.startswith("http") else ATLAS_ORIGIN + u_)} for i, (t, u_) in enumerate(_items)]},
            ensure_ascii=False).replace("</", "<\\/") + "</script>")
    og_text = "" if "og:title" in extra_head else (f'<meta property="og:title" content="{E(st)}">'
                                                   f'<meta property="og:description" content="{E(desc)}">')
    counter = (f'<script data-goatcounter="https://{GOATCOUNTER}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>'
               if GOATCOUNTER and not PREVIEW else "")
    # Pages long enough for an "On this page" list keep room for it from the start, so nothing moves when it appears.
    op = ' class="op-pre"' if len(_SEC_H2.findall(body)) >= 4 else ""
    return f"""<!DOCTYPE html>
<html lang="{lang}"{op}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="{BASE}assets/icon-32.png" sizes="32x32" type="image/png"><link rel="icon" href="{BASE}assets/icon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="{BASE}assets/icon-180.png"><meta name="theme-color" content="#faf6ee" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#12151c" media="(prefers-color-scheme: dark)"><meta name="color-scheme" content="light dark">{"" if "/embed/" in path else pwa.manifest_link(lang, BASE)}
<title>{E(st)} | {u["suffix"]}</title>
<meta name="description" content="{E(desc)}">
{robots}
<link rel="canonical" href="{ATLAS_ORIGIN}{path}">{alt_head}
<meta property="og:type" content="website"><meta property="og:site_name" content="IDEA Atlas"><meta property="og:url" content="{ATLAS_ORIGIN}{path}">{og_loc}{og_text}<meta property="og:image" content="{ATLAS_ORIGIN}{BASE}{og_image}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">{extra_head}{counter}
<script src="{BASE}assets/display.js"></script>
<link rel="stylesheet" href="{BASE}assets/atlas.css">{css}
{js}
</head>
<body>
<a class="skip" href="#main">{u["skip"]}</a>
<header class="site">
  <div class="wrap">
    <a class="brand" href="{home}"><span class="brand-name">IDEA Atlas</span>
      <span class="brand-sub">{E(u["sub"])}</span></a>
    <nav aria-label="{E(u["nav_label"])}">
      <ul>
        {links}
        {tools}
        {switch}
      </ul>
    </nav>
  </div>
</header>
<main id="main" class="wrap">
<p class="print-only print-head">IDEA Atlas · {E(title)} · {ATLAS_ORIGIN}{path} · {u["version"]} {VERSION}</p>
{nav}
{body}
</main>
<footer class="site">
  <div class="wrap">
    <nav class="foot-nav" aria-label="{E(u["foot_label"])}">{foot_cols}</nav>
    <p class="foot-by">{u["foot_by"].format(v=VERSION, site=SITE)}</p>
    <p class="cite-line">{u["cite"].format(v=VERSION, doi=DOI)}</p>
    <p class="foot-note">{E(u["foot2"])}</p>
  </div>
</footer>
</body>
</html>
"""


def dark_scope(css: str) -> str:
    """Dark-mode rules apply when the device asks for dark (unless Display settings chose light) or when
    Display settings chose dark. The rules are written once in atlas.css and repeated here for both cases."""
    head = "@media screen and (prefers-color-scheme: dark) {"
    out, i = [], 0
    while True:
        j = css.find(head, i)
        if j < 0:
            out.append(css[i:])
            break
        out.append(css[i:j])
        k, depth = j + len(head), 1
        while depth:
            depth += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        inner = re.sub(r"/\*.*?\*/", "", css[j + len(head):k - 1], flags=re.S)
        rules = re.findall(r"([^{}]+)\{([^{}]*)\}", inner)
        def scoped(pre):
            # :where() keeps each rule's specificity as written; only the colour variables need the extra weight.
            return "".join(",".join(pre if sel.strip() == ":root" else f":where({pre}) {sel.strip()}" for sel in sels.split(",")) + "{" + body.strip() + "}"
                           for sels, body in rules)
        out.append(head + scoped("html:not(.lt)") + "}\n@media screen {" + scoped("html.dk") + "}")
        i = k
    return "".join(out)


def write(rel: str, text: str) -> None:
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = re.sub(r"\n{2,}", "\n", text)
    # Line breaks before block-level tags carry no meaning in HTML; dropping them keeps 39,000 pages smaller.
    text = re.sub(r">\n(?=</?(?:section|div|p|ul|ol|li|h[1-6]|figure|figcaption|details|summary|table|thead|tbody|tr|th|td|nav|main|header|footer|aside|article|meta|link|script|dl|dt|dd|form|fieldset|label|input|select|option|button|noscript|caption|title|head|body|html)\b)", ">", text)
    if rel.endswith(".html"):
        text = typeset(text)
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- data prep

def classify(values: np.ndarray) -> list[float]:
    """Five map classes. Many zeros (common for restraint or arrests) get a class of their own."""
    v = values[~np.isnan(values)]
    if len(v) == 0:
        return []
    zero_share = (v == 0).mean()
    if zero_share > 0.2:
        pos = v[v > 0]
        qs = np.unique(np.round(np.quantile(pos, [0.25, 0.5, 0.75]), 1)) if len(pos) else []
        return [0.0] + [float(q) for q in qs if q > 0]
    qs = np.unique(np.round(np.quantile(v, [0.2, 0.4, 0.6, 0.8]), 1))
    return [float(q) for q in qs]


def main() -> int:
    import guides as guides_mod
    GUIDES_LIVE[0] = bool(guides_mod.published() or os.environ.get("ATLAS_GUIDES"))
    if GUIDES_LIVE[0]:
        es_site.GUIDES_P[0] = (f'<p class="more-path">Empiece con una <a href="{BASE}es/guias/">guía</a>: cómo leer las cifras de su distrito, '
                               f'el ambiente menos restrictivo, la disciplina, las quejas y la mediación, y preguntas para la reunión del IEP, en palabras sencillas.</p>')
    d = pd.read_csv(ROOT / "clean" / "output" / "districts.csv", dtype={"leaid": str, "zip": str, "part_of": str},
                    low_memory=False)
    d = d[~d.status.isin(["Closed", "Inactive", "Future"])].copy()
    d["display"] = d.name.map(nice_name)
    d = d.sort_values(["state", "display"]).reset_index(drop=True)
    import access_section
    access_section.load(dict(zip(d.leaid, d.state)))
    __import__("schools_section").load(dict(zip(d.leaid, d.state)), nice_name)
    __import__("preschool_section").load(dict(zip(d.leaid, d.state)))
    __import__("ceis_section").load(dict(zip(d.leaid, d.state)))
    __import__("meaning").NAMES.update(dict(zip(d.leaid, d.display)))
    _mg = __import__("meaning")
    for _k in ("id_rate", "env_80plus", "grad_regular", "oos_idea", "child_poverty"):
        if _k in d.columns:
            _ok = d[d[_k + "_status"].astype(str).isin(["ok", "0"]) & d[_k].notna()]
            _mg.STATE_VALS[_k] = {st: [float(x) for x in g[_k]] for st, g in _ok.groupby("state")}
    import seo_pages
    print(f"District pages with fewer than {seo_pages.MIN_FIGURES} figures: {seo_pages.mark_thin(d, [m[0] for m in MEASURES], STATUS):,}")
    __import__("support_section").load(dict(zip(d.leaid, d.state)))
    __import__("agency_section").load(d)
    print("  of these, indexable (member list, civil rights figures, or open schools and a website): {:,}; "
          "noindex and out of the sitemaps: {:,}".format(*seo_pages.reindex(__import__("agency_section").substantive)))
    keys = [m[0] for m in MEASURES]
    units = {m[0]: m[4] for m in MEASURES}

    # treat any figure flagged "at least" or ok as present for medians
    def present(k):
        st = d[k + "_status"].astype(str)
        return d[k].where(st.isin(["ok", "ok_partial", "ok_minimum"]))

    nat_med = {k: float(np.nanmedian(present(k))) if present(k).notna().any() else np.nan for k in keys}
    st_med = {k: present(k).groupby(d.state).median().to_dict() for k in keys}
    st_q = {k: (present(k).groupby(d.state).quantile(.25).to_dict(), present(k).groupby(d.state).quantile(.75).to_dict()) for k in keys}
    st_med["_q"] = st_q
    nat_med["_q"] = {k: (float(np.nanpercentile(present(k).dropna(), 25)), float(np.nanpercentile(present(k).dropna(), 75)))
                     if present(k).notna().any() else (np.nan, np.nan) for k in keys}
    breaks = {k: classify(present(k).to_numpy(dtype=float)) for k in MAP_MEASURES}

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "data" / "zip").mkdir(parents=True)
    (OUT / "assets").mkdir(parents=True)

    # ---- assets
    for f in ASSETS.iterdir():
        if f.name == "atlas.css":
            (OUT / "assets" / f.name).write_text(dark_scope(f.read_text()))
        elif f.name == "widget.js":
            (OUT / "assets" / f.name).write_text(pwa.widget_js(f.read_text(), BASE=BASE, ATLAS_ORIGIN=ATLAS_ORIGIN))
        elif f.name == "atlas.js":
            (OUT / "assets" / f.name).write_text(f.read_text().replace('var BASE = "/tools/idea-atlas/";', f'var BASE = "{BASE}";'))
        else:
            shutil.copy(f, OUT / "assets" / f.name)
    geo = Path(__file__).resolve().parent / "geo"
    for f in ("base.json", "base_lo.json", "s.json", "states.json"):
        shutil.copy(geo / f, OUT / "data" / f)

    # ---- values.json: everything the map, search, and table need, in compact form
    vals = []
    stats = []
    for _, r in d.iterrows():
        row, codes = [], ""
        for k in keys:
            st = str(r[k + "_status"])
            code = STATUS.get(st, ("5", ""))[0]
            v = r[k]
            row.append(None if code not in ("0", "1") or pd.isna(v) else (round(float(v), 1) if units[k] != "usd" else int(round(v))))
            codes += code
        vals.append(row)
        stats.append(codes)
    (OUT / "data" / "terms.json").write_text(json.dumps({k: typeset(v[1]) for k, v in TERMS.items()}, separators=(",", ":"), ensure_ascii=False))
    (OUT / "data" / "terms_q.json").write_text(json.dumps({k: typeset(v[0]) for k, v in TERMS.items()}, separators=(",", ":"), ensure_ascii=False))
    (OUT / "data" / "measures.json").write_text(json.dumps([{"key": m[0], "short": m[3], "unit": m[4]} for m in MEASURES], separators=(",", ":")))
    payload = {
        "version": VERSION,
        "measures": [{"key": m[0], "group": m[1], "label": m[2], "short": m[3], "unit": m[4],
                      "source": f"{SOURCES[m[5]][0]}, {SOURCES[m[5]][1]}", "den": m[6],
                      "map": m[0] in MAP_MEASURES, "breaks": breaks.get(m[0], []),
                      "national_median": None if math.isnan(nat_med[m[0]]) else round(nat_med[m[0]], 1)}
                     for m in MEASURES],
        "status": STATUS_TEXT,
        "ids": d.leaid.tolist(),
        "names": [[n, s, (c or "").title() if isinstance(c, str) else ""] for n, s, c in zip(d.display, d.state, d.city)],
        "enrollment": [None if pd.isna(x) else int(x) for x in d.enrollment],
        "values": vals,
        "codes": stats,
        "check": [i for i, x in enumerate(d.crdc_count_check.fillna(False)) if bool(x)],
        "state_notes": STATE_NOTES,
    }
    (OUT / "data" / "values.json").write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")

    # ---- ZIP lookup in small files by first two digits
    zl = json.loads((ROOT / "clean" / "output" / "zip_lookup.json").read_text())
    known = set(d.leaid)
    shards = defaultdict(dict)
    for z, lst in zl.items():
        keep = [x for x in lst if x[0] in known]
        if keep:
            shards[z[:2]][z] = keep
    for k, v in shards.items():
        (OUT / "data" / "zip" / f"{k}.json").write_text(json.dumps(v, separators=(",", ":")))

    # ---- download
    dl = OUT / "download"
    dl.mkdir()
    fname = f"idea-atlas-districts-v{VERSION}.csv"
    dpath0 = ROOT / "clean" / "output" / "detail.csv.gz"
    det0 = pd.read_csv(dpath0, dtype=str, index_col=0, keep_default_na=False) if dpath0.exists() else pd.DataFrame()
    out = d.drop(columns=["display"]).copy()
    if not det0.empty:
        out = add_counts(out, det0)
    out = __import__("access_section").add_download(out)  # advanced courses and more CRDC columns, appended at the end
    out.to_csv(dl / fname, index=False)
    dname = ""
    if not det0.empty:
        import zipfile
        nice = det0.copy()
        nice.columns = [DETAIL_PREFIX[c.split("|", 1)[0]] + ": " + c.split("|", 1)[1] for c in nice.columns]
        nice.insert(0, "state", d.set_index("leaid").state.reindex(nice.index))
        nice.insert(0, "name", d.set_index("leaid").name.reindex(nice.index))
        nice.index.name = "leaid"
        dname = f"idea-atlas-detail-v{VERSION}.zip"
        with zipfile.ZipFile(dl / dname, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"idea-atlas-detail-v{VERSION}.csv", nice.to_csv())
    tname = ""
    tp = Path(__file__).resolve().parent / "history" / "district_trends.json.gz"
    if tp.exists():
        import gzip, zipfile
        tr_all = json.loads(gzip.open(tp).read())
        lines = ["leaid,measure,year,value"]
        nm = {"i": "students_with_ieps_per_100_enrolled (fall year)", "s": "current_spending_per_student_2024_dollars (fiscal year)", "p": "children_5_17_in_poverty_per_100 (estimate year)",
              "d": "out_of_school_suspension_students_with_ieps_per_100 (fall year)", "n": "out_of_school_suspension_students_without_disabilities_per_100 (fall year)"}
        for lid, ms in sorted(tr_all.items()):
            for k, ys in ms.items():
                for y, v in sorted(ys.items(), key=lambda kv: int(kv[0])):
                    lines.append(f"{lid},{nm[k].split(' ')[0]},{y},{v}")
        lines += __import__("disc_hist").download_lines()   # suspension 2009-10 and 2011-12; restraint, seclusion, referral counts
        tname = f"idea-atlas-trends-v{VERSION}.zip"
        with zipfile.ZipFile(dl / tname, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"idea-atlas-trends-v{VERSION}.csv", "\n".join(lines) + "\n")
            gdir = Path(__file__).resolve().parent / "history" / "groups"
            if gdir.exists():
                gl = ["leaid,fall_year,race_ethnicity_group,students_enrolled,students_with_ieps,students_with_ieps_one_or_more_oos"]
                for gf in sorted(gdir.glob("*.json")):
                    for lid, ys in sorted(json.loads(gf.read_text()).items()):
                        for y, rows in sorted(ys.items()):
                            gl += [f"{lid},{y}," + ",".join("" if x is None else str(x) for x in row) for row in rows]
                z.writestr(f"idea-atlas-groups-by-year-v{VERSION}.csv", "\n".join(gl) + "\n")
    __import__("schools_section").write_download(dl, VERSION, {x.leaid: (x.display, x.state) for x in d.itertuples()})
    write("download/index.html", download_page(fname, len(d), dname, len(det0.columns), tname))

    # ---- pages
    write("index.html", home_page(len(d)))
    write("table/index.html", table_page())
    write("methods/index.html", methods_page())
    import history_page
    write("es/index.html", es_site.home_es(BASE=BASE, page=page, n=len(d)))
    (OUT / "data" / "terms_es.json").write_text(json.dumps({k: typeset(v[1]) for k, v in es_site.TERMS_ES.items()}, ensure_ascii=False, separators=(",", ":")))
    (OUT / "data" / "terms_q_es.json").write_text(json.dumps({k: typeset(v[0]) for k, v in es_site.TERMS_ES.items()}, ensure_ascii=False, separators=(",", ":")))
    (OUT / "data" / "measures_es.json").write_text(json.dumps([{"key": m[0], "short": es_site.SHORT_ES[m[0]], "unit": m[4]} for m in MEASURES],
                                                              ensure_ascii=False, separators=(",", ":")))
    if (Path(__file__).resolve().parent / "history" / "national.json").exists():
        write("history/index.html", history_page.render(page, explain, BASE))
        write("es/historia/index.html", history_page.render_es(page, lambda *k: es_site.explain_es(BASE, *k, full=True), BASE, es_site.STATE_ES))
    write("compare/index.html", compare_page())
    gsrc = Path(__file__).resolve().parent / "history" / "groups"
    if gsrc.exists():
        shutil.copytree(gsrc, OUT / "data" / "groups", dirs_exist_ok=True)
    sm = Path(__file__).resolve().parent / "history" / "state_measures.json"
    if sm.exists():
        shutil.copy(sm, OUT / "data" / "state_measures.json")
    write("report/index.html", report_page())
    write("meeting/index.html", meeting_page())
    write("es/reunion/index.html", es_site.meeting_es(BASE=BASE, page=page))
    import shutil as _sh
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    _sh.copyfile(Path(__file__).with_name("help_orgs.json"), OUT / "data" / "help.json")
    write("es/informe/index.html", es_site.report_es(BASE=BASE, page=page))
    children = d[d.part_of.notna()].groupby("part_of")
    kids_of = {k: g for k, g in children}
    tpath = Path(__file__).resolve().parent / "history" / "district_trends.json.gz"
    if tpath.exists():
        import gzip
        TRENDS.update(json.loads(gzip.open(tpath).read()))
    import disc_hist
    print(f"Discipline history: {disc_hist.load():,} districts")
    gpath = ROOT / "clean" / "output" / "groups.csv.gz"
    if gpath.exists():
        order = ["AM", "AS", "BL", "HI", "HP", "TR", "WH"]
        gdf = pd.read_csv(gpath, dtype={"leaid": str})
        gdf["o"] = gdf.group.map(order.index)
        for lid, g in gdf.sort_values(["leaid", "o"]).groupby("leaid"):
            GROUPS_BY[lid] = [[x.group, *(int(getattr(x, c)) if getattr(x, c + "_status") == "ok" else None for c in ("enr", "iep", "oos"))]
                              for x in g.itertuples() if x.enr_status != "ok" or x.enr > 0]
    import states as states_mod
    STATE_NAMES[0] = states_mod.StateNames(d, es_site.STATE_ES)
    abbrev.STATE_NAMES.update({c: n for c, n in STATE_NAMES[0].en.items() if len(c) == 2 and c not in ("BI",)})
    es_site.STATE_PATHS = {c: BASE + STATE_NAMES[0].path(c, es=True) for c in STATE_NAMES[0].en}
    by_id = d.set_index("leaid")
    dpath = ROOT / "clean" / "output" / "detail.csv.gz"
    detail = pd.read_csv(dpath, dtype=str, index_col=0, keep_default_na=False) if dpath.exists() else pd.DataFrame()
    import enrich, brief
    brief.TRENDS = TRENDS
    enrich.setup(d, BASE=BASE, ATLAS_ORIGIN=ATLAS_ORIGIN, SITE=SITE, STATE_NAMES=STATE_NAMES, fmt=fmt, STATUS=STATUS, pd=pd, VERSION=VERSION, DOI=DOI,
                 states_mod=states_mod, es_state=lambda n: es_site.st_es(n))
    states_mod.COUNTY_SECTION = enrich.state_counties_html
    n = 0
    fast = os.environ.get("ATLAS_FAST")   # testing only: write a few hundred district pages
    for _, r in (d[d.state.isin(["NJ", "AL"])] if fast else d).iterrows():
        dr = detail.loc[r.leaid] if r.leaid in detail.index else None
        write(f"district/{r.leaid}/index.html", district_page(r, st_med, nat_med, kids_of, by_id, dr, TRENDS.get(r.leaid)))
        write(f"es/distrito/{r.leaid}/index.html", es_site.district_es(r, LAST_CD, st_med, BASE=BASE, page=page, fmt=fmt, STATUS=STATUS, pd=pd,
                                                                       VERSION=VERSION, ATLAS_ORIGIN=ATLAS_ORIGIN))
        n += 1
    import site_og
    n_og, n_new = site_og.make_all(OUT, ROOT / ".ogcache")
    print(f"Share images: {n_og:,} ({n_new:,} newly drawn)")
    county_ids = enrich.county_keys()
    for ck in county_ids:
        write(enrich.county_path(ck, "en") + "index.html", enrich.county_page(ck, "en", page=page))
        write(enrich.county_path(ck, "es") + "index.html", enrich.county_page(ck, "es", page=page))
    print(f"County pages: {len(county_ids):,} in each language")
    (OUT / "data" / "labels.json").write_text(json.dumps(list(LABELS), ensure_ascii=False, separators=(",", ":")))
    write_shared_cd(OUT)
    hist_states = json.loads((Path(__file__).resolve().parent / "history" / "states.json").read_text())
    smp = Path(__file__).resolve().parent / "history" / "state_measures.json"
    SHORT_TERMS[0] = False
    glinks = None
    guide_paths = []
    if GUIDES_LIVE[0]:
        def og_guide(lang, g):
            """Share image for one guide, named after its address."""
            import extra_pages as xp
            rel = f"assets/og/{'guide' if lang == 'en' else 'guia'}-{g['rel'].replace('/', '-')}.png"
            kind = ("Guide" if lang == "en" else "Guía") if "/" not in g["rel"] else ("Federal indicator guide" if lang == "en" else "Guía de indicadores federales")
            xp.og_guide(OUT / rel, title=g["title"], line=g.get("description", ""), kind=kind,
                        footer="A project by Dr. Suman Rath" if lang == "en" else "Un proyecto del Dr. Suman Rath")
            return rel
        guide_paths = guides_mod.build(BASE=BASE, ATLAS_ORIGIN=ATLAS_ORIGIN, SITE=SITE, page=page, write=write, og=og_guide)
        glinks = {"hub": BASE + "guides/", "indicators": BASE + "guides/indicators/", "disputes": BASE + "guides/dispute-resolution/",
                  "featured": [("How to read your district's special education data", BASE + "guides/how-to-read-district-data/"),
                               ("Least restrictive environment, explained with real numbers", BASE + "guides/least-restrictive-environment/"),
                               ("The federal special education indicators, explained", BASE + "guides/indicators/"),
                               ("Beyond compliance: what the indicators miss", BASE + "guides/beyond-compliance/")]}
    import extra_pages

    def og_images(code, en, es, n_d, iep_sum, iep_rate):
        """Share images for a state's English and Spanish pages."""
        rel_en, rel_es = f"assets/og/state-{states_mod.slug(en)}.png", f"assets/og/estado-{states_mod.slug(es)}.png"
        kids = f"{int(iep_sum):,}" if iep_sum else None
        rate = f"{iep_rate:.1f}" if iep_rate is not None else None
        extra_pages.og_state(OUT / rel_en, title=f"Special education in {en}",
                             line1=(f"{kids} students with IEPs in 2024–25, about {rate} of every 100 students" if kids and rate else "Special education data, district by district"),
                             line2=f"Data for {n_d:,} school {'district' if n_d == 1 else 'districts'}, in plain words",
                             rate=iep_rate, footer="A project by Dr. Suman Rath")
        extra_pages.og_state(OUT / rel_es, title=f"Educación especial en {es}",
                             line1=(f"{kids} estudiantes con IEP en 2024–25, unos {rate} de cada 100 estudiantes" if kids and rate else "Datos de educación especial, distrito por distrito"),
                             line2=f"Datos de {n_d:,} {'distrito escolar' if n_d == 1 else 'distritos escolares'}, en palabras sencillas",
                             rate=iep_rate, footer="Un proyecto del Dr. Suman Rath")
        return rel_en, rel_es

    extra_pages.shared_blocks(OUT, es_site)
    write("404.html", extra_pages.not_found_page(page=page, BASE=BASE))
    write("es/404.html", extra_pages.not_found_page_es(page=page, BASE=BASE))
    shutil.copy(ASSETS / "favicon.ico", OUT / "favicon.ico")
    write("teaching/index.html", extra_pages.teaching_page(page=page, BASE=BASE, SITE=SITE, VERSION=VERSION, DOI=DOI))
    write("for-reporters/index.html", extra_pages.reporters_page(page=page, BASE=BASE, ATLAS_ORIGIN=ATLAS_ORIGIN, SITE=SITE, VERSION=VERSION, DOI=DOI, n_districts=len(d)))
    write("accessibility/index.html", extra_pages.accessibility_page("en", page=page, BASE=BASE, SITE=SITE))
    write("embed/index.html", extra_pages.embed_page(BASE=BASE, ATLAS_ORIGIN=ATLAS_ORIGIN))
    extra_pages.embed_data(OUT, SOURCES, MEASURES, {c: n for c, n in STATE_NAMES[0].en.items()}, {c: n for c, n in STATE_NAMES[0].es.items()})
    write("es/comparar/index.html", extra_pages.compare_es(page=page, BASE=BASE, explain_es=lambda B, *k, full=True: es_site.explain_es(B, *k, full=full)))
    write("es/acerca-de-los-datos/index.html", extra_pages.about_es(page=page, BASE=BASE, SITE=SITE, ATLAS_ORIGIN=ATLAS_ORIGIN, VERSION=VERSION, DOI=DOI,
                                                                   SOURCES=SOURCES, MEASURES=MEASURES, es_site=es_site, counter_on=bool(GOATCOUNTER)))
    write("es/accesibilidad/index.html", extra_pages.accessibility_page("es", page=page, BASE=BASE, SITE=SITE))
    write("help/index.html", extra_pages.help_page("en", page=page, BASE=BASE, SITE=SITE))
    write("es/ayuda/index.html", extra_pages.help_page("es", page=page, BASE=BASE, SITE=SITE))
    write("widget/index.html", pwa.widget_page("en", page=page, BASE=BASE, ATLAS_ORIGIN=ATLAS_ORIGIN))
    write("es/widget/index.html", pwa.widget_page("es", page=page, BASE=BASE, ATLAS_ORIGIN=ATLAS_ORIGIN))
    pwa.write_app_files(OUT, BASE=BASE, VERSION=VERSION, page=page, write=write)
    state_paths = states_mod.build(d, st_med, nat_med, BASE=BASE, ATLAS_ORIGIN=ATLAS_ORIGIN, page=page, write=write, fmt=fmt, figs=figs, everyday=everyday,
                                   MEASURES=MEASURES, SOURCES=SOURCES, STATE_NOTES=STATE_NOTES, es_site=es_site, hist=hist_states,
                                   sm=json.loads(smp.read_text()) if smp.exists() else None, names=STATE_NAMES[0], explain=explain, guide_links=glinks, og=og_images)
    if PREVIEW:
        write("robots.txt", "User-agent: *\nDisallow: /\n")
    else:
        stat = ["", "table/", "compare/", "history/", "report/", "meeting/", "methods/", "download/", "for-reporters/", "teaching/", "accessibility/", "help/", "widget/", "es/", "es/historia/", "es/informe/", "es/reunion/", "es/accesibilidad/", "es/ayuda/", "es/comparar/", "es/acerca-de-los-datos/", "es/widget/"]
        ids = list(d.leaid)
        sm = lambda locs: ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                           + "".join(f"<url><loc>{ATLAS_ORIGIN}{BASE}{x}</loc></url>\n" for x in locs) + "</urlset>\n")
        (OUT / "sitemap-pages.xml").write_text(sm(stat + state_paths + guide_paths))
        thin = __import__("seo_pages").THIN
        (OUT / "sitemap-districts.xml").write_text(sm([f"district/{i}/" for i in ids if i not in thin]))
        (OUT / "sitemap-distritos.xml").write_text(sm([f"es/distrito/{i}/" for i in ids if i not in thin]))
        (OUT / "sitemap-counties.xml").write_text(sm([enrich.county_path(k, l) for k in enrich.county_keys() for l in ("en", "es")]))
        (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"<sitemap><loc>{ATLAS_ORIGIN}{BASE}{f}</loc></sitemap>\n" for f in ("sitemap-pages.xml", "sitemap-districts.xml", "sitemap-distritos.xml", "sitemap-counties.xml")) + "</sitemapindex>\n")
        (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {ATLAS_ORIGIN}{BASE}sitemap.xml\n")
        # Google Search Console ownership file (keep, or verification lapses)
        (OUT / "googlef3b5977bf63b92cf.html").write_text("google-site-verification: googlef3b5977bf63b92cf.html")
        # IndexNow key (Bing and other IndexNow engines). The publish workflow submits the sitemaps with it after each deploy.
        (OUT / "062373af13cbbbdba391371504b0adc7.txt").write_text("062373af13cbbbdba391371504b0adc7")
    domain = ATLAS_ORIGIN.split("://", 1)[-1].rstrip("/")
    if BASE == "/" and domain != "www.sumanrath.org":
        write("CNAME", domain + "\n")       # custom address for GitHub Pages
        write(".nojekyll", "")
    total = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
    print(f"Built {n:,} district pages; site size {total / 1e6:,.0f} MB at {OUT}")
    return 0


# ---------------------------------------------------------------- pages

def dataset_ld() -> str:
    """Schema.org Dataset, so the atlas appears in Google Dataset Search."""
    ld = {"@context": "https://schema.org", "@type": "Dataset",
          "name": "IDEA Atlas: Special education data for every U.S. school district",
          "description": ("Public federal data on special education for every U.S. public school district: students served under IDEA and Section 504, "
                          "where students with IEPs learn, how they leave school, discipline and safety, access to advanced courses and gifted programs, funding, and child poverty, "
                          "with district trends and national and state history since 1975. Explained in plain language, in English and Spanish."),
          "url": f"{ATLAS_ORIGIN}{BASE}", "sameAs": f"https://doi.org/{DOI}", "identifier": f"https://doi.org/{DOI}", "version": VERSION,
          "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True, "inLanguage": ["en", "es"],
          "keywords": ["special education", "Individuals with Disabilities Education Act", "IDEA", "school districts", "students with disabilities",
                       "Section 504", "education policy", "inclusive education"],
          "creator": {"@type": "Person", "name": "Suman Rath", "url": SITE + "/", "sameAs": "https://orcid.org/0000-0002-7497-6335",
                      "affiliation": {"@type": "Organization", "name": "Montclair State University"}},
          "subjectOf": {"@type": "NewsArticle", "headline": "CEEL Professor Creates Free Tool to Make Special Education Data More Accessible", "url": "https://inside.montclair.edu/news/ceel-professor-creates-free-tool-make-special-education-data-more-accessible", "datePublished": "2026-11-17",
                        "publisher": {"@type": "CollegeOrUniversity", "name": "Montclair State University", "url": "https://www.montclair.edu/"}},
          "spatialCoverage": {"@type": "Place", "name": "United States"}, "temporalCoverage": "1975/2025",
          "variableMeasured": [m[2] for m in MEASURES] + [x[1] for x in __import__("access_section").download_columns() if x[0].endswith(("_share", "_enr_share"))],
          "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{ATLAS_ORIGIN}{BASE}download/"},
                           {"@type": "DataDownload", "encodingFormat": "application/zip", "contentUrl": f"https://doi.org/{DOI}"}]}
    return '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>"


HOME_QA = [
    [
        "How do I find special education data for my school district?",
        "Type the district's name, city or ZIP code in the search box. Each district page shows how many students have IEPs or Section 504 plans, where they learn, graduation, discipline and funding, with each figure explained in a sentence."
    ],
    [
        "What does “per 100 students” mean?",
        "It is the number of students out of every 100 enrolled. “12 of every 100 students have an IEP” means about 12% of the district’s students receive special education."
    ],
    [
        "How does my district compare with others?",
        "Every district page compares each figure with the typical district in the same state. The Compare page puts two to four districts side by side."
    ],
    [
        "Which years are the data from?",
        "The figures are the newest federal data available, mostly from the 2024–25 and 2023–24 school years. Each figure shows its own year and source."
    ],
    [
        "Is a high or low number good or bad?",
        "Not by itself. The figures describe what districts reported, not how well they serve students. The guides explain what each measure can and cannot tell you and what questions to ask at an IEP meeting."
    ],
    [
        "Can I read the atlas in Spanish?",
        "Yes. The full atlas is in Spanish at es.atlas.sumanrath.org."
    ]
]


def home_faq_html() -> str:
    items = "".join(f"<h3>{html.escape(q)}</h3><p>{html.escape(a)}</p>" for q, a in HOME_QA)
    items = items.replace("es.atlas.sumanrath.org.</p>", '<a href="https://es.atlas.sumanrath.org/es/">es.atlas.sumanrath.org</a>.</p>')
    items = items.replace("The guides explain", f'The <a href="{BASE}guides/">guides</a> explain')
    items = items.replace("The Compare page", f'The <a href="{BASE}compare/">Compare page</a>')
    return f'<section aria-labelledby="faq-h" class="faq">\n  <h2 id="faq-h">Questions families and educators ask</h2>\n  {items}\n</section>'


def home_faq_ld() -> str:
    data = {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in HOME_QA]}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def home_page(n: int) -> str:
    body = f"""
{pwa.home_line("en", BASE)}
<h1>IDEA Atlas</h1>
<p class="lede">Look up any U.S. public school district and see, in plain words, how it serves students with disabilities.
Every figure comes from public federal data.</p>
<p class="hint">Figures are the newest federal data available, mostly from the 2024–25 and 2023–24 school years. Each figure shows its own year.
See the <a href="{BASE}methods/#sources">sources and years</a>.</p>
{explain("idea", "iep", "504")}

<section aria-labelledby="find-h" class="panel">
  <h2 id="find-h">Find a district</h2>
  <form id="search-form" role="search" novalidate>
    <label for="q">ZIP code or district name</label>
    <div class="row">
      <input id="q" name="q" type="search" autocomplete="off" spellcheck="false" aria-describedby="q-hint">
      <button type="submit">Search</button>
    </div>
    <p id="q-hint" class="hint">For example, 07042 or Montclair.</p>
  </form>
  <div id="results" aria-live="polite"></div>
</section>

<section aria-labelledby="qa-title" class="panel qa">
  <h2 id="qa-title">Ask a question</h2>
  <p class="hint">Ask in your own words, in English or Spanish. Answers come only from this atlas's figures and guides, never from guesses. Nothing you type is saved or sent anywhere unless you choose to send it to help the atlas learn.</p>
  <form id="qa-form" role="search" aria-label="Ask a question" novalidate>
    <label for="qa-q">Your question</label>
    <div class="row">
      <input id="qa-q" name="ask" type="search" autocomplete="off" spellcheck="true" aria-describedby="qa-examples-h">
      <button type="submit">Ask</button>
    </div>
  </form>
  <p class="hint" id="qa-examples-h">Try one of these:</p>
  <ul class="qa-examples">
    <li><button type="button" class="link-btn" data-qa-example>How many students have IEPs in 07042?</button></li>
    <li><button type="button" class="link-btn" data-qa-example>Compare suspensions in Newark and Paterson, NJ</button></li>
    <li><button type="button" class="link-btn" data-qa-example>The school keeps sending my son home early</button></li>
  </ul>
  <p id="qa-live" class="visually-hidden" aria-live="polite"></p>
  <div id="qa-out"></div>
</section>

<section aria-labelledby="paths-h">
  <h2 id="paths-h">Choose how deep to go</h2>
  <p class="hint">From simplest to most detailed.</p>
  <ul class="paths">
    <li><span class="depth" aria-hidden="true"><i class="on"></i><i></i><i></i><i></i></span>
      <a href="#q">Start simple</a><span>Search for your district. Its page opens with a few plain sentences, and you can open the numbers and the full detail whenever you like.</span></li>
    <li><span class="depth" aria-hidden="true"><i class="on"></i><i></i><i></i><i></i></span>
      <a href="{BASE}meeting/">Get ready for an IEP meeting</a><span>Choose your district and get a printable guide: what the numbers mean, questions to ask, and free help in your state.</span></li>
    <li><span class="depth" aria-hidden="true"><i class="on"></i><i class="on"></i><i></i><i></i></span>
      <a href="{BASE}report/">Make a report</a><span>Answer a few questions and get a printable report about a district, written for a family, a school leader, or a researcher.</span></li>
    <li><span class="depth" aria-hidden="true"><i class="on"></i><i class="on"></i><i></i><i></i></span>
      <a href="{BASE}compare/">Compare districts</a><span>Put two to four districts side by side.</span></li>
    <li><span class="depth" aria-hidden="true"><i class="on"></i><i class="on"></i><i class="on"></i><i></i></span>
      <a href="{BASE}table/">Explore a whole state</a><span>Sort every district in a state by any measure, or choose your own columns.</span></li>
    <li><span class="depth" aria-hidden="true"><i class="on"></i><i class="on"></i><i class="on"></i><i class="on"></i></span>
      <a href="{BASE}download/">Work with the data</a><span>Download the full file and read how every figure is made.</span></li>
  </ul>
  <p class="more-path">See <a href="{BASE}states/">your state</a>: how its districts compare, its results on federal indicators, and every district in one list.</p>
  {guides_path()}
  <p class="more-path">Or see <a href="{BASE}history/">fifty years of special education</a>, from 1975 to today, for the nation and every state.</p>
  <p class="more-path news">In the news: <a href="https://inside.montclair.edu/news/ceel-professor-creates-free-tool-make-special-education-data-more-accessible">CEEL Professor Creates Free Tool to Make Special Education Data More Accessible</a>, Inside Montclair, Montclair State University, November 17, 2026.</p>
</section>

<section aria-labelledby="map-h" class="panel">
  <h2 id="map-h">Map</h2>
  <p class="hint">The map shows the same figures as the <a href="{BASE}table/">table</a>, which works well with a screen reader.
  Select a district on the map, or use the search above, to open its profile.</p>
  <div class="controls">
    <div><label for="measure">Show on the map</label> <select id="measure"></select></div>
    <div><label for="zoom-state">Go to state</label> <select id="zoom-state"><option value="">United States</option></select></div>
    <div class="check"><input type="checkbox" id="hs-layer"> <label for="hs-layer">Show high school districts</label></div>
  </div>
  <p id="measure-note" class="note"></p>
  {explain("per100", "typical")}
  <div id="map" role="region" aria-label="Map of school districts. Use arrow keys to move and plus or minus to zoom." tabindex="0"></div>
  <div id="legend" aria-labelledby="legend-h"><h3 id="legend-h">Legend</h3><ul id="legend-list"><li class="hint">The legend appears when the map has loaded. Without the map, the <a href="{BASE}table/">table</a> shows the same figures.</li></ul></div>
  <p id="map-status" class="visually-hidden" aria-live="polite"></p>
</section>

<section aria-labelledby="about-h">
  <h2 id="about-h">What this tool shows</h2>
  <p>IDEA Atlas covers {n:,} public school districts, including charter school districts. It brings together federal data on
  who receives special education services, where students learn, how students leave school, discipline and safety,
  Section 504 plans, funding, and child poverty. The figures describe what districts and states reported. They are not grades,
  and they cannot show the quality of a district's services. A family's own experience, and the district's own reports, add what numbers cannot.</p>
  <p>Read the <a href="{BASE}methods/">methods and sources</a> to see how each figure is made and what it leaves out.</p>
</section>

{home_faq_html()}
"""
    return page("Special education data for every U.S. school district", body,
                desc="Search any U.S. school district by ZIP code to see federal special education data: students served, settings, graduation, discipline, Section 504, funding, and poverty.",
                path=BASE, scripts=("maplibre-gl.js", "atlas.js"), styles=("maplibre-gl.css",), alt=BASE + "es/", extra_head=dataset_ld() + home_faq_ld())


def table_page() -> str:
    body = f"""
<h1>Table of districts</h1>
<p class="lede">Choose a state and a topic to see every district's figures in a sortable table. You can download what you see.</p>
{explain("per100", "status", "years")}
<div class="controls">
  <div><label for="t-state">State</label> <select id="t-state"><option value="">Choose a state</option></select></div>
  <div><label for="t-group">Topic</label> <select id="t-group"></select></div>
  <div><label for="t-filter">Filter by name</label> <input id="t-filter" type="search" autocomplete="off"></div>
  <div><button type="button" id="t-download" disabled>Download this table (CSV)</button></div>
  <div><button type="button" data-print>Print this table</button></div>
</div>
<fieldset id="t-cols" class="cols" hidden></fieldset>
<p id="t-status" aria-live="polite" class="hint">Choose a state to begin.</p>
<div id="t-wrap" class="table-wrap" tabindex="0" role="region" aria-labelledby="t-caption" hidden>
  <table id="t-table"><caption id="t-caption"></caption><thead></thead><tbody></tbody></table>
</div>
<p class="hint">Column headings are buttons: press one to sort by that column, and again to reverse the order.
Words such as "Withheld for privacy" explain why a figure is not shown.</p>
<h2>Words used in the table</h2>
{explain("iep", "504", "settings", "leaving", "discipline", "spending", "idea_money", "poverty")}
"""
    return page("Table of districts", body, desc="Sortable table of special education figures for every school district in a state.",
                path=BASE + "table/", scripts=("atlas.js",), crumbs=[("IDEA Atlas", BASE)])


def report_page() -> str:
    import extra_pages
    STORY = extra_pages.story("en", SITE)
    body = f"""
<div class="rpt-intro">
  <h1>Make a report</h1>
  <p class="lede">Answer five short questions and get a finished report about any school district, with charts and clear headings, ready to print or save as a PDF.</p>
  <ul class="rpt-kinds">
    <li><strong>For a family:</strong> plain words, pictures, every term explained, and the questions you want to bring to a meeting.</li>
    <li><strong>For a school leader:</strong> a summary page, the district beside its state, the nation, and districts you choose, and trends over time.</li>
    <li><strong>For a researcher:</strong> every figure with its status, the detail and trend tables, the data dictionary, and the citation.</li>
  </ul>
</div>
<div id="rpt-app" class="rpt-app"><noscript><p>The report assistant needs JavaScript. Each <a href="{BASE}">district page</a> has the same information.</p></noscript></div>
<div id="rpt-out" hidden></div>
{STORY}"""
    return page("Make a report", body, desc="Make a printable special education report about any U.S. school district, written for a family, a school leader, or a researcher.",
                path=BASE + "report/", scripts=("atlas.js", "report.js"), crumbs=[("IDEA Atlas", BASE)], alt=BASE + "es/informe/")


def meeting_page() -> str:
    body = f"""
<div class="mtg-intro">
  <h1>IEP meeting companion</h1>
  <p class="lede">Getting ready for an IEP meeting? Choose your school district and answer two short questions. You will get a guide to bring with you:
  what your district's special education numbers mean, questions to ask, what to do before, during, and after the meeting, and free help in your state.
  Print it or save it as a PDF.</p>
</div>
<div id="mtg-app" class="mtg-app"><noscript><p>The meeting companion needs JavaScript. Each <a href="{BASE}">district page</a> has the same information, and every section there ends with a question you could ask.</p></noscript></div>
<div id="mtg-out" class="mtg-out" hidden></div>
<section class="mtg-about" aria-labelledby="mtg-about-h">
  <h2 id="mtg-about-h">About the meeting companion</h2>
  <p>An IEP (Individualized Education Program) meeting is where a family and the school plan a child's special education services. Under IDEA, the federal special education law,
  parents are members of the IEP team, and the team meets at least once a year. Many families find the meeting easier when they know what to ask and what the school's own numbers show.</p>
  <p>The companion takes the plain-language explanations on each district page and adds what matters for a meeting: questions to bring, a short checklist, and the free parent center
  and disability rights organization for your state. The figures describe the whole district, not your child, and they cannot show the quality of a school's services.
  For a full report with charts, use <a href="{BASE}report/">Make a report</a>.</p>
  <p>To share who your child is, in their words and yours, use <a href="https://www.sumanrath.org/tools/our-voice/">Our Voice at the IEP Table</a>, a free guide that helps you write a statement for the IEP team and a meeting guide for yourself.</p>
</section>"""
    return page("IEP meeting companion", body, desc="Get ready for an IEP meeting: a free, printable guide with what your school district's special education numbers mean, questions to ask, and free help in your state, in English and Spanish.",
                path=BASE + "meeting/", scripts=("atlas.js", "meeting.js"), crumbs=[("IDEA Atlas", BASE)], alt=BASE + "es/reunion/")


def compare_page() -> str:
    body = f"""
<h1>Compare districts</h1>
<p class="lede">Choose two to four districts to see their figures side by side, with the national median for context.</p>
<form id="c-form" role="search" novalidate>
  <label for="c-q">Add a district by name or ZIP code</label>
  <div class="row"><input id="c-q" type="search" autocomplete="off" aria-describedby="c-hint"><button type="submit">Find</button></div>
  <p id="c-hint" class="hint">Up to four districts. The link in your address bar keeps your choices, so you can bookmark or share it.</p>
</form>
<div id="c-results" aria-live="polite"></div>
<h2 id="c-chosen-h">Chosen districts</h2>
<ul id="c-chosen" class="chosen" aria-labelledby="c-chosen-h"></ul>
<div class="page-tools"><button type="button" data-print>Print this comparison</button></div>
<p id="c-status" class="hint" aria-live="polite"></p>
<figure id="c-chart" class="chart" aria-hidden="true" hidden><figcaption>Each row shows the chosen districts on the same scale. The ring marks the national median.</figcaption><div class="chart-body"></div></figure>
<div id="c-wrap" class="table-wrap" role="region" tabindex="0" aria-labelledby="c-caption" hidden>
  <table id="c-table" class="profile compare"><caption id="c-caption">Side-by-side figures</caption><thead></thead><tbody></tbody></table>
</div>
<h2>Words used here</h2>
{explain("per100", "median", "status", "years", "iep", "504", "settings", "leaving", "discipline", "spending", "idea_money", "poverty")}
"""
    return page("Compare districts", body, desc="Compare special education figures for up to four school districts side by side.",
                path=BASE + "compare/", scripts=("atlas.js",), crumbs=[("IDEA Atlas", BASE)], alt=BASE + "es/comparar/")


DETAIL_PREFIX = {"cc": "Child count", "ev": "Learning setting", "ex": "Leaving", "cr": "Civil rights", "fin": "Finance ($000s)", "pov": "Poverty"}

# counts behind each rate: (numerator columns, denominator column); "main:" reads from the district file, others from detail
COUNTS = {
    "id_rate": (["main:idea_count"], "main:enrollment"),
    "pct_504": (["cr|enr_504"], "cr|enr_total"),
    "env_80plus": (["ev|School Age Inside regular class 80% or more of the day"], "ev|School Age All Educational Environments"),
    "env_lt40": (["ev|School Age Inside regular class less than 40% of the day"], "ev|School Age All Educational Environments"),
    "env_separate": (["ev|School Age Separate School", "ev|School Age Residential Facility", "ev|School Age Homebound/Hospital"], "ev|School Age All Educational Environments"),
    "grad_regular": (["ex|All Disabilities Graduated With Regular High School Diploma"], "ex|All Disabilities Total Exiting School"),
    "dropout": (["ex|All Disabilities Dropped Out"], "ex|All Disabilities Total Exiting School"),
    "oos_idea": (["cr|oos_idea"], "cr|enr_idea"), "oos_nodis": (["cr|oos_nodis"], "cr|enr_nodis"), "oos_504": (["cr|oos_504"], "cr|enr_504"),
    "expulsion_idea": (["cr|exp_idea"], "cr|enr_idea"), "restraint_physical_idea": (["cr|rs_phys_idea"], "cr|enr_idea"),
    "restraint_mechanical_idea": (["cr|rs_mech_idea"], "cr|enr_idea"), "seclusion_idea": (["cr|rs_secl_idea"], "cr|enr_idea"),
    "referral_idea": (["cr|ref_idea"], "cr|enr_idea"), "arrest_idea": (["cr|arr_idea"], "cr|enr_idea"),
    "child_poverty": (["pov|children_poor"], "pov|children_5_17"),
}


def add_counts(out: pd.DataFrame, det: pd.DataFrame) -> pd.DataFrame:
    """Add <measure>_count and <measure>_group next to each rate, so figures can be recomputed or pooled.
    Withheld or unreported pieces are left blank, never estimated."""
    det = det.reindex(out.leaid)
    def col(name):
        if name.startswith("main:"):
            return pd.to_numeric(out[name[5:]], errors="coerce").reset_index(drop=True)
        x = pd.to_numeric(det[name], errors="coerce") if name in det.columns else pd.Series(np.nan, index=det.index)
        return x.where(x >= 0).reset_index(drop=True)
    cols = list(out.columns)
    out = out.reset_index(drop=True)
    for k, (nums, den) in COUNTS.items():
        parts = [col(n) for n in nums]
        num_ = parts[0] if len(parts) == 1 else pd.concat(parts, axis=1).sum(axis=1, min_count=len(parts))
        out[k + "_count"] = num_.round().astype("Int64")
        out[k + "_group"] = col(den).round().astype("Int64")
        i = cols.index(k + "_status") + 1
        cols[i:i] = [k + "_count", k + "_group"]
    return out[cols]


def download_page(fname: str, n: int, dname: str = "", ncols: int = 0, tname: str = "") -> str:
    detail = f"""
<h2>Full detail file</h2>
<p>Every count behind the district pages, one row per district: all federal disability categories for early childhood and school age,
every learning setting, every way students left special education, civil rights counts by group, district finances, and the child poverty estimate
({ncols} columns).</p>
<p><a class="button" href="{BASE}download/{dname}" download>Download {E(dname)}</a></p>
{explain("detail_codes")}""" if dname else ""
    body = f"""
<h1>Download the data</h1>
<p class="lede">Everything in IDEA Atlas, ready to open in Excel or any statistics program.</p>

<h2>Main file</h2>
<p>One row per district ({n:,} rows). Each measure has three companions: <code>_status</code> says whether the figure is a real number or why it is not shown;
<code>_count</code> and <code>_group</code> give the number of students counted and the size of the group, so you can recompute a rate or pool districts.</p>
<p>The last columns, from the Civil Rights Data Collection 2023–24, show how often students with IEPs take part in Advanced Placement (AP) courses, gifted and talented programs,
dual enrollment, and calculus (<code>ap_</code>, <code>gt_</code>, <code>dual_</code>, <code>calc_</code>): <code>_share</code> is students with IEPs per 100 students in the program,
and <code>_enr_share</code> is students with IEPs per 100 students at the schools that offer it. The <a href="{BASE}methods/#dictionary">data dictionary</a> lists each column.</p>
<p><a class="button" href="{BASE}download/{fname}" download>Download {E(fname)}</a></p>
{explain("status")}
<p class="note">If you use these files in research or teaching, a five-minute survey asks how. Answers help improve the atlas and may be used in published research. <a href="https://www.sumanrath.org/tools/idea-atlas/#feedback">Take the survey</a>.</p>
{detail}
{f"""<h2>Trends file</h2>
<p>Each district's trend lines, one row per district, measure, and year: students with IEPs per 100 enrolled (1991–92 onward), spending per student in 2024 dollars (fiscal year 1990 onward), child poverty (2003 onward), out-of-school suspension for students with and without disabilities (2009–10 onward where a district took part in that year's sample, otherwise 2011–12 onward),
and counts of students with IEPs who were physically or mechanically restrained, secluded, or referred to law enforcement, with the number of students with IEPs counted (2009–10 to 2021–22).
A second file in the same download gives, for each race and ethnicity group, students enrolled, students with IEPs, and students with IEPs who received an out-of-school suspension (Civil Rights Data Collection, 2013–14 to 2023–24).
See <a href="{BASE}methods/#trends">how the trends are made</a>.</p>
<p><a class="button" href="{BASE}download/{tname}" download>Download {E(tname)}</a></p>""" if tname else ""}
{__import__("schools_section").download_html(BASE)}
<h2>Using the files</h2>
<p>The <a href="{BASE}methods/#dictionary">data dictionary</a> describes every measure and the group it is counted against, and the
<a href="{BASE}methods/#rules">data rules</a> explain privacy, small groups, and minimums.
Code and processed data are shared under a Creative Commons Attribution 4.0 license. The original federal data are in the public domain.</p>
<p>Please <a href="{BASE}methods/#cite">cite IDEA Atlas</a> with its version number ({VERSION}) so others can find the same figures.</p>
"""
    return page("Download the data", body, desc="Download IDEA Atlas special education data as CSV files: every district's measures with counts, advanced course access, trends, and a full detail file.",
                path=BASE + "download/", crumbs=[("IDEA Atlas", BASE)], extra_head=dataset_ld())


def compare_row(label: str, k: str, unit: str, r, st_med, nat_med) -> list[str]:
    v, s = r[k], str(r[k + "_status"])
    sm = st_med[k].get(r.state, np.nan)
    nm = nat_med[k]
    lo, hi = st_med["_q"][k][0].get(r.state, np.nan), st_med["_q"][k][1].get(r.state, np.nan)
    mid = f"{fmt(lo, unit)} to {fmt(hi, unit)}" if pd.notna(lo) and pd.notna(hi) else "—"
    return [label, cell(v, s, unit), fmt(sm, unit) or "—", mid, fmt(nm, unit) or "—"]


def chart(kind: str, caption: str, keys: str = "") -> str:
    """Placeholder for a chart drawn in the browser from this page's chart data. Hidden from screen readers:
    the sentences and tables around it carry the same figures."""
    k = f' data-keys="{keys}"' if keys else ""
    if kind == "trend":       # trend charts can be explored year by year with the arrow keys, so they stay visible to screen readers
        return f'<figure class="chart explorable" data-chart="{kind}"{k}><figcaption>{E(caption)}</figcaption><div class="chart-body"></div></figure>'
    return f'<figure class="chart" data-chart="{kind}"{k} aria-hidden="true"><figcaption>{E(caption)}</figcaption><div class="chart-body"></div></figure>'


def section(title: str, intro: str, rows: list[list[str]], src: list[str], sid: str, unit_note: str, extra: str = "",
            plain: str = "", terms: tuple[str, ...] = (), more: str = "", pic: str = "", pic2: str = "", trend: str = "", keys=None) -> str:
    """Three layers: plain sentences and explainers; the numbers with medians (one click); full detail (another click)."""
    sources = "; ".join(f"{SOURCES[s][0]}, {SOURCES[s][1]}" for s in src)
    return f"""
<section aria-labelledby="{sid}">
  <h2 id="{sid}">{E(title)}</h2>
  {intro}{plain}
  {pic}{trend}
  {explain(*terms) if terms else ""}
  {guide_link(sid)}
  <details class="numbers"><summary>The numbers: this district, the state, and the nation</summary>
  {detail_table(f"{title}: {unit_note}", ["Measure", "This district", "State median", "Middle half of state districts", "National median"], rows, sid + "-cap", "profile", keys=keys)}
  {explain("middle") if sid == "s-who" else ""}{pic2}{more}
  </details>
  {extra}
  <p class="source">Source: {E(sources)}. <a href="{BASE}methods/#sources">About the sources</a></p>
</section>"""


# ---------------------------------------------------------------- race and ethnicity (2023-24 civil rights counts)

def grp_block(which: str, cd: dict) -> str:
    """A collapsed table, built in the browser from cd["rg"]: each group's rate beside the rate for all other students."""
    if not cd.get("rg"):
        return ""
    summ = "By race and ethnicity: students with IEPs" if which == "iep" else "By race and ethnicity: out-of-school suspensions of students with IEPs"
    return f"""<details class="full grp"><summary>{summ}</summary>
<p class="hint">Groups are the race and ethnicity categories used in federal data. Each group's figure is shown beside the same figure for all other students in the district,
the comparison federal reviews use. A figure is not shown when a group has fewer than 10 students. Figures describe what was reported, not why they differ.
Source: Civil Rights Data Collection, 2023–24.</p>
<div class="jg" data-g="{which}"></div></details>"""


# ---------------------------------------------------------------- full detail

def raw_cell(v) -> str:
    v = "" if v is None else str(v).strip()
    if v == "":
        return "Not reported"
    if v == "-8":
        return "Withheld for privacy"
    if v == "-9":
        return "Flagged for data quality"
    try:
        x = float(v)
    except ValueError:
        return v
    return "Not reported" if x < 0 else f"{x:,.0f}"


def num(v):
    try:
        x = float(v)
        return x if x >= 0 else None
    except (TypeError, ValueError):
        return None


def per100(a, b) -> str:
    a, b = num(a), num(b)
    if a is None or b is None or b == 0:
        return "—"
    if b < 10:
        return "Fewer than 10 students"
    return f"{100 * a / b:,.1f}"


def detail_table(caption: str, head: list[str], rows: list[list[str]], tid: str, cls: str = "profile detail", keys=None) -> str:
    """Register a table for this page. It is stored as data and built in the browser as a normal, fully labelled table.
    keys: the measure on each row of a numbers table, whose state and national columns come from shared files."""
    TABLES.append({"id": tid, "c": caption, "h": head, "r": rows, "k": cls, **({"sk": list(keys)} if keys else {})})
    return f'<div class="jt" data-t="{len(TABLES) - 1}"></div>'


def details_block(summary: str, inner: str, note: str = "") -> str:
    n = f'<p class="hint">{E(note)}</p>' if note else ""
    return f'<details class="full"><summary>{E(summary)}</summary>{n}{inner}</details>'


def full_who(dr) -> str:
    if dr is None:
        return ""
    cats = sorted({c.split("|", 1)[1].replace("School Age ", "", 1) for c in dr.index if c.startswith("cc|School Age ") and "All Disabilities" not in c})
    sa_all = dr.get("cc|School Age All Disabilities")
    rows = []
    for c in cats:
        rows.append([c, raw_cell(dr.get(f"cc|Early Childhood {c}")), raw_cell(dr.get(f"cc|School Age {c}")), per100(dr.get(f"cc|School Age {c}"), sa_all)])
    rows.append(["All disabilities", raw_cell(dr.get("cc|Early Childhood All Disabilities")), raw_cell(sa_all), "100.0" if num(sa_all) else "—"])
    rows.append(["Total, ages 3 to 21", "", raw_cell(dr.get("cc|Combined Early Childhood and School Age Total")), ""])
    return details_block("Full detail: students with IEPs by federal disability category",
                         detail_table("Students with IEPs by category, 2024–25", ["Federal category", "Early childhood (ages 3 to 5)", "School age (5 in kindergarten to 21)", "Per 100 school-age students with IEPs"], rows, "fd-who"),
                         "Category names are the federal terms used in the IDEA count.")


PLAIN_ROW = {
    "Inside regular class 80% or more of the day": "In a general class 80% or more of the day",
    "Inside regular class 40% through 79% of the day": "In a general class 40% to 79% of the day",
    "Inside regular class less than 40% of the day": "In a general class less than 40% of the day",
    "Separate School": "Separate school", "Residential Facility": "Residential facility",
    "Homebound/Hospital": "At home or in a hospital", "Correctional Facilities": "Correctional facility",
    "Parentally placed in private schools": "Private school chosen by the family",
    "Services in Regular Early Childhood Program (at least 10 hours)": "Preschool class, 10 or more hours a week, services there",
    "Other Location Regular Early Childhood Program (at least 10 hours)": "Preschool class, 10 or more hours a week, services elsewhere",
    "Services in Regular Early Childhood Program (less than 10 hours)": "Preschool class, under 10 hours a week, services there",
    "Other Location Regular Early Childhood Program (less than 10 hours)": "Preschool class, under 10 hours a week, services elsewhere",
    "Separate Class": "Separate class", "Home": "At home", "Service Provider Location": "At a service provider's location",
    "Died": "Died", "Dropped Out": "Dropped out", "Graduated With an Alternate Diploma": "Alternate diploma",
    "Graduated With Regular High School Diploma": "Regular high school diploma", "Moved, Known to be Continuing": "Moved and continuing school elsewhere",
    "Reached Maximum Age": "Reached the maximum age for services", "Received a Certificate": "Certificate of completion",
    "Transferred to Regular Education": "No longer needs special education", "Total Exiting School": "All who left school",
    "Total Exiting Special Education": "All who left special education",
}


def full_where(dr) -> str:
    if dr is None:
        return ""
    out = []
    for label, pre, allc in (("School age (5 in kindergarten to 21)", "School Age", "School Age All Educational Environments"),
                             ("Early childhood (ages 3 to 5)", "Early Childhood", "Early Childhood All Educational Environments")):
        cols = [c.split("|", 1)[1] for c in dr.index if c.startswith(f"ev|{pre} ") and not c.endswith("All Educational Environments")]
        if not cols:
            continue
        tot = dr.get(f"ev|{allc}")
        rows = [[PLAIN_ROW.get(c.replace(pre + " ", "", 1), c.replace(pre + " ", "", 1)), raw_cell(dr.get(f"ev|{c}")), per100(dr.get(f"ev|{c}"), tot)] for c in cols]
        rows.append(["All settings", raw_cell(tot), "100.0" if num(tot) else "—"])
        tid = "fd-where-" + pre.split()[0].lower()
        out.append(detail_table(f"Where students with IEPs learn, {label}, 2024–25", ["Setting", "Students", "Per 100 students with IEPs"], rows, tid))
    return details_block("Full detail: every learning setting", "".join(out)) if out else ""


def full_leave(dr) -> str:
    if dr is None:
        return ""
    cols = [c.split("|", 1)[1] for c in dr.index if c.startswith("ex|All Disabilities ")]
    if not cols:
        return ""
    tot = dr.get("ex|All Disabilities Total Exiting Special Education")
    rows = [[PLAIN_ROW.get(c.replace("All Disabilities ", "", 1), c.replace("All Disabilities ", "", 1)), raw_cell(dr.get(f"ex|{c}")), per100(dr.get(f"ex|{c}"), tot) if "Total" not in c else ""] for c in cols]
    return details_block("Full detail: every way students left special education",
                         detail_table("How students with IEPs, ages 14 to 21, left special education, 2023–24", ["Reason", "Students", "Per 100 who left special education"], rows, "fd-leave"),
                         "Leaving school counts graduation, other completion, reaching the maximum age, and dropping out. Leaving special education also counts students who moved or returned to general education.")


CR_ROWS = [("Out-of-school suspension (one or more)", "oos_idea", "enr_idea", "oos_nodis", "enr_nodis", "oos_504", "enr_504"),
           ("Expulsion", "exp_idea", "enr_idea", None, None, None, None),
           ("Physical restraint", "rs_phys_idea", "enr_idea", None, None, None, None),
           ("Mechanical restraint", "rs_mech_idea", "enr_idea", None, None, None, None),
           ("Seclusion", "rs_secl_idea", "enr_idea", None, None, None, None),
           ("Referral to law enforcement", "ref_idea", "enr_idea", None, None, None, None),
           ("School-related arrest", "arr_idea", "enr_idea", None, None, None, None)]


def full_disc(dr) -> str:
    if dr is None or "cr|enr_idea" not in dr.index or dr.get("cr|enr_idea", "") == "":
        return ""
    g = lambda k: dr.get(f"cr|{k}") if k else None
    rows = []
    for label, n1, d1, n2, d2, n3, d3 in CR_ROWS:
        rows.append([label, raw_cell(g(n1)), per100(g(n1), g(d1)),
                     raw_cell(g(n2)) if n2 else "Not collected", per100(g(n2), g(d2)) if n2 else "—",
                     raw_cell(g(n3)) if n3 else "Not collected", per100(g(n3), g(d3)) if n3 else "—"])
    rows.append(["Students in the group", raw_cell(g("enr_idea")), "", raw_cell(g("enr_nodis")), "", raw_cell(g("enr_504")), ""])
    return details_block("Full detail: discipline and safety counts",
                         detail_table("Students affected, by group, 2023–24", ["Action", "Students with IEPs", "Per 100", "Students without disabilities", "Per 100", "Students with Section 504 plans", "Per 100"], rows, "fd-disc"),
                         "Counts of students, not incidents. Some actions are reported only for students with IEPs.")


def full_fund(dr) -> str:
    if dr is None or dr.get("fin|V33", "") == "":
        return ""
    k = lambda c: (f"${float(dr.get(c)) * 1000:,.0f}" if num(dr.get(c)) is not None else "Not reported")
    rows = [["Total revenue", k("fin|TOTALREV")], ["Federal revenue", k("fin|TFEDREV")], ["Federal IDEA revenue (through the state)", k("fin|C15")],
            ["Total spending", k("fin|TOTALEXP")], ["Current spending (day-to-day costs)", k("fin|TCURELSC")],
            ["Students enrolled in the fall (finance count)", raw_cell(dr.get("fin|V33"))]]
    return details_block("Full detail: district finances", detail_table("District finances, fiscal year 2024", ["Item", "Amount"], rows, "fd-fund"))


def full_comm(dr) -> str:
    if dr is None or dr.get("pov|children_5_17", "") == "":
        return ""
    rows = [["Children ages 5 to 17 living in the district's area", raw_cell(dr.get("pov|children_5_17"))],
            ["Of those, children living in poverty", raw_cell(dr.get("pov|children_poor"))]]
    return details_block("Full detail: child poverty estimate", detail_table("Child poverty estimate, 2024", ["Item", "Children"], rows, "fd-comm"),
                         "Census estimates for the area the district serves, not only children enrolled.")


TYPE_PLAIN = {
    "Regular public school district that is not a component of a supervisory union": "Public school district",
    "Regular public school district that is a component of a supervisory union": "Public school district (part of a supervisory union)",
    "Independent charter district": "Charter school district",
    "Service agency": "Regional service agency",
    "Specialized public school district": "Specialized public school district",
    "Other local education agency": "Other local education agency",
    "State operated agency": "State-run school agency",
    "Federal operated agency": "Federally run school agency",
}


def district_page(r, st_med, nat_med, kids_of, by_id, dr=None, tr=None) -> str:
    import extra_pages
    TABLES.clear()
    SHORT_TERMS[0] = True
    name = r.display
    lab = {m[0]: m[2] for m in MEASURES}
    unit = {m[0]: m[4] for m in MEASURES}
    meta = []
    st_full = STATE_NAMES[0].en[r.state] if STATE_NAMES[0] else r.state_name.title()
    fullname = abbrev.full_name(name, r.state)
    if fullname:
        meta.append(("Full name", fullname))
    if isinstance(r.city, str) and r.city:
        meta.append(("Location", f"{r.city.title()}, {st_full}"))
    if isinstance(r.district_type, str):
        meta.append(("Type", TYPE_PLAIN.get(r.district_type, r.district_type)))
    gl, gh = grade_word(r.grade_low), grade_word(r.grade_high)
    if gl and gh:
        meta.append(("Grades", gl if gl == gh else f"{gl} to {gh}"))
    if pd.notna(r.enrollment):
        meta.append(("Students, 2024–25", f"{r.enrollment:,.0f}"))
    parent = ""
    if isinstance(r.part_of, str) and r.part_of in by_id.index:
        p = by_id.loc[r.part_of]
        parent = (f'<p class="note">This district is part of <a href="{BASE}district/{r.part_of}/">{E(p.display)}</a>. '
                  f"Civil rights, finance, and poverty figures are reported for {E(p.display)} as a whole.</p>")
    kids = ""
    if r.leaid in kids_of:
        g = kids_of[r.leaid]
        items = "".join(f'<li><a href="{BASE}district/{k.leaid}/">{E(k.display)}</a></li>' for k in g.itertuples())
        kids = (f'<details class="kids"><summary>This record combines {len(g)} districts</summary>'
                f"<p>Enrollment and IDEA figures add up these districts. Other sources report the city as one district.</p><ul>{items}</ul></details>")

    # at a glance
    glance = []
    if str(r.id_rate_status) == "ok":
        glance.append(add_everyday(f"In 2024–25, {fmt(r.id_rate, 'per100')} of every 100 students enrolled had an IEP served by the district.", fmt(r.id_rate, 'per100'), r.id_rate))
    if str(r.env_80plus_status) == "ok":
        glance.append(add_everyday(f"{fmt(r.env_80plus, 'per100')} of every 100 students with IEPs spent at least 80% of the day in a general class.", fmt(r.env_80plus, 'per100'), r.env_80plus))
    if str(r.grad_regular_status) == "ok":
        glance.append(add_everyday(f"Of students with IEPs who left school in 2023–24, {fmt(r.grad_regular, 'per100')} of every 100 left with a regular diploma.", fmt(r.grad_regular, 'per100'), r.grad_regular))
    if str(r.oos_idea_status) == "ok" and str(r.oos_nodis_status) == "ok":
        glance.append(f"In 2023–24, {fmt(r.oos_idea, 'per100')} of every 100 students with IEPs received an out-of-school suspension, "
                      f"compared with {fmt(r.oos_nodis, 'per100')} of every 100 students without disabilities.")
    from brief import brief_html
    import enrich
    brief_ = brief_html(r, name, st_full, st_med, "en", fmt, STATUS, pd)
    faq_ = enrich.faq_items(r, name, st_full, "en", st_med)
    glance_html = ("<section aria-labelledby=\"g-h\" class=\"glance\"><h2 id=\"g-h\">At a glance</h2><ul>"
                   + "".join(f"<li>{figs(x)}</li>" for x in glance) + "</ul>" + explain("iep", "per100") + "</section>") if glance else ""
    howto = ('<p class="howto">Each topic below starts in plain words. Open <strong>The numbers</strong> to see this district beside the state and the nation, '
             'and <strong>Full detail</strong> for every count behind the figures. Questions such as <em>What is a median?</em> open a short explanation.</p>')

    def rows(ks):
        return [compare_row(lab[k], k, unit[k], r, st_med, nat_med) for k in ks]

    st_name = STATE_NAMES[0].en[r.state] if STATE_NAMES[0] else (r.state_name.title() if isinstance(r.state_name, str) else "the state")
    def rng(ks):
        return chart("range", f"Where this district sits among {st_name} districts", ",".join(ks))

    def sec(title, intro, ks, src, sid, unit_note, extra, terms, more="", pic=None, pic2="", trend=("", "")):
        if ks and ks[0] in MEANING_LEAD:
            intro = intro + __import__("meaning").section_card(ks[0], r, st_name, False)
        return section(title, intro, rows(ks), src, sid, unit_note, extra, plain=plain_lines(r, ks, st_med), terms=terms, more=trend[1] + more,
                       pic=rng(ks) if pic is None else pic, pic2=pic2, trend=trend[0], keys=ks)

    tr = tr or {}
    import disc_hist
    d0, n0 = disc_hist.oos_early(r.leaid)       # 2009-10 and 2011-12 in front of the suspension line
    if d0 or n0:
        tr = {**tr, "d": {**d0, **(tr.get("d") or {})}, "n": {**n0, **(tr.get("n") or {})}}
    dh_rows = disc_hist.rows(r.leaid, r, dr)
    disc_hist.LAST[:] = dh_rows
    cd_tr = {}

    def over_time(code, cur, label, unit, yfmt, src, what, comp=None):
        """A plain sentence, a small chart and a table for one measure over time. Returns (visible part, numbers-layer part)."""
        pts = {int(y): v for y, v in (tr.get(code) or {}).items()}
        if cur[1] is not None and pd.notna(cur[1]):
            pts[cur[0]] = round(float(cur[1]), 1) if unit != "usd" else int(round(float(cur[1])))
        if len(pts) < 3:
            return "", ""
        ys = sorted(pts)
        f = (lambda v: f"${v:,.0f}") if unit == "usd" else (lambda v: f"{v:,.1f}")
        a, b = ys[0], ys[-1]
        say = what.format(a=yfmt(a), b=yfmt(b), va=f(pts[a]), vb=f(pts[b]))
        cd_tr[code] = [[y, pts[y]] for y in ys]
        if comp:                                   # a second, quieter line for comparison (same years where available)
            ccode, ccur, csay = comp
            cp = {int(y): v for y, v in (tr.get(ccode) or {}).items()}
            if ccur is not None and pd.notna(ccur):
                cp[cur[0]] = round(float(ccur), 1)
            if len(cp) >= 2:
                cy = sorted(cp)
                cd_tr[code + "c"] = [[y, cp[y]] for y in cy]
                say += " " + csay.format(a=yfmt(cy[0]), b=yfmt(cy[-1]), va=f(cp[cy[0]]), vb=f(cp[cy[-1]]))
        vis = (f'<h3 class="ot-h">Over time</h3><ul class="plain"><li>{figs(say)}</li></ul>'
               + chart("trend", f"{label}, {yfmt(a)} to {yfmt(b)}. Dashed lines join years without a figure.", code))
        # the year-by-year table is built in the browser from the same numbers as the chart
        tbl = (f'<div class="jt-tr" data-k="{code}" data-cap="{E(label)}, by year" data-label="{E(label)}" '
               f'data-y="{"sy" if yfmt is sy else "fy" if yfmt is fy else "y"}"></div>')
        return vis, tbl + f'<p class="source">{E(src)}</p>'

    sy = lambda y: f"{y}–{str(y + 1)[-2:]}"
    fy = lambda y: f"{y - 1}–{str(y)[-2:]}"
    ot_iep = over_time("i", (2024, r.id_rate if str(r.id_rate_status) == "ok" else None), "Students with IEPs per 100 enrolled", "per100", sy,
                       "Earlier years: Common Core of Data, district files 1991–92 to 2017–18 (students with IEPs and enrollment). Years when a state reported in an unusual way are left out.",
                       "About {va} of every 100 students had an IEP in {a}, compared with about {vb} in {b}.")
    ot_sp = over_time("s", (2024, r.spend_per_pupil if str(r.spend_per_pupil_status) == "ok" else None), "Spending per student, in 2024 dollars", "usd", fy,
                      "Earlier years: NCES and Census Bureau school district finance surveys, adjusted for inflation with the Consumer Price Index (Bureau of Labor Statistics).",
                      "Adjusted for inflation, the district spent about {va} per student in {a} and about {vb} in {b}.")
    ot_dc = over_time("d", (2023, r.oos_idea if str(r.oos_idea_status) == "ok" else None), "Out-of-school suspension, students with IEPs, per 100", "per100", sy,
                      "Earlier years: Civil Rights Data Collection, 2009–10 (a sample of about 7,000 districts, with counts rounded to multiples of 5), 2011–12, 2013–14, 2015–16, 2017–18, 2020–21, and 2021–22, summed from schools to the district. 2020–21 was a pandemic year with much remote learning.",
                      "About {va} of every 100 students with IEPs received an out-of-school suspension in {a}, compared with about {vb} in {b}.",
                      comp=("n", r.oos_nodis if str(r.oos_nodis_status) == "ok" else None, "For students without disabilities, it was about {va} in {a} and about {vb} in {b}."))
    ot_pv = over_time("p", (2024, r.child_poverty if str(r.child_poverty_status) == "ok" else None), "Children ages 5 to 17 in poverty, per 100", "per100", str,
                      "Earlier years: Census Bureau Small Area Income and Poverty Estimates, 2003 onward.",
                      "About {va} of every 100 children in the district's area lived in poverty in {a}, and about {vb} in {b}.")

    order = sorted(CATEGORIES, key=lambda c: -(r[c[0]] if str(r[c[0] + "_status"]) == "ok" and pd.notna(r[c[0]]) else -1))
    cat_rows = [[label, cell(r[k], str(r[k + "_status"]), "per100")] for k, label in order]
    cats_args = ("Disability categories, largest first, per 100 school-age students with IEPs", ["Federal category", "This district"], cat_rows, "cat-cap", "profile narrow")

    check = ""
    if bool(r.crdc_count_check) if pd.notna(r.crdc_count_check) else False:
        check = ('<p class="note"><strong>Please check with the district.</strong> The number of students with IEPs in the civil rights data '
                 f"({r.crdc_enr_idea:,.0f}) is very different from the IDEA count ({r.idea_count:,.0f}). "
                 "The figures in this section use the civil rights count, so they may not be reliable.</p>")
    partial = ""
    if bool(r.crdc_partial) if pd.notna(r.crdc_partial) else False:
        partial = '<p class="note">Some schools in this district withheld or did not report an item, so the figures in this section are minimums.</p>'

    def q(x):
        return None if x is None or pd.isna(x) else round(float(x), 1)
    cd = {"st": st_name, "m": {}, "id": r.leaid, "s2": r.state}
    if GROUPS_BY.get(r.leaid):
        cd["rg"] = GROUPS_BY[r.leaid]
    for k in [m[0] for m in MEASURES]:
        code = STATUS.get(str(r[k + "_status"]), ("5", ""))[0]
        cd["m"][k] = [q(r[k]) if code in ("0", "1") else None, code,
                      q(st_med["_q"][k][0].get(r.state)), q(st_med[k].get(r.state)), q(st_med["_q"][k][1].get(r.state)), q(nat_med[k])]
    cd["cats"] = [[lbl, q(r[k])] for k, lbl in CATEGORIES if STATUS.get(str(r[k + "_status"]), ("5",))[0] == "0" and pd.notna(r[k])]
    if dr is not None:
        def n(c):
            x = num(dr.get(c))
            return None if x is None else int(x)
        ev = lambda c: n("ev|School Age " + c)
        parts = [ev("Inside regular class 80% or more of the day"), ev("Inside regular class 40% through 79% of the day"),
                 ev("Inside regular class less than 40% of the day")]
        sep = [ev("Separate School"), ev("Residential Facility"), ev("Homebound/Hospital")]
        oth = [ev("Correctional Facilities"), ev("Parentally placed in private schools")]
        if all(x is not None for x in parts + sep):
            cd["set"] = parts + [sum(sep), sum(x or 0 for x in oth)]
        ex = lambda c: n("ex|All Disabilities " + c)
        xs = [ex("Graduated With Regular High School Diploma"), ex("Graduated With an Alternate Diploma"), ex("Received a Certificate"),
              ex("Reached Maximum Age"), ex("Dropped Out"), ex("Died")]
        if all(x is not None for x in xs) and sum(xs) >= 10:
            cd["ex"] = [xs[0], xs[1] + xs[2], xs[3], xs[4], xs[5]]
    det = r.determination_2026.strip().capitalize() if isinstance(r.determination_2026, str) else "Not available"
    state_note = f'<p class="note">{E(STATE_NOTES[r.state])}</p>' if r.state in STATE_NOTES else ""
    body = f"""
<h1 data-name="{E(name)}">Special education in {E(name)}</h1>
{__import__("seo_pages").lead(r, name, (r.city.title() + ", " + st_full) if isinstance(r.city, str) and r.city else st_full, (gl if gl == gh else f"{gl} to {gh}") if gl and gh else "", st_med["id_rate"].get(r.state), "en")}
<dl class="facts">{''.join(f'<div><dt>{E(a)}</dt><dd>{E(b)}</dd></div>' for a, b in meta)}</dl>
{enrich.byline_html("en")}
{__import__('agency_section').section(r.leaid, 'en', r, BASE)}
<div class="page-tools"><button type="button" data-print>Print this page</button>
  <button type="button" data-expand>Show all detail</button>
  <a class="button secondary" href="{BASE}compare/?ids={r.leaid}">Compare with other districts</a>
  {pwa.save_button("en")}</div>
{parent}{kids}
{brief_}
<aside class="mtg-cta" aria-label="IEP meeting companion"><p><span class="mtg-cta-k">Getting ready for an IEP meeting?</span> Turn this page into a guide to bring with you: what these numbers mean, questions to ask, and free help in {E(st_name)}.</p>
<a class="button" href="{BASE}meeting/?id={r.leaid}">Open the meeting companion</a></aside>
{glance_html}
{howto}
{sec("Who is served", state_note, ["id_rate", "pct_504"], ["idea_cc", "ccd", "crdc"], "s-who", "per 100 students enrolled", full_who(dr) + grp_block("iep", cd), ("typical", "504", "categories"), trend=ot_iep, more=chart("cats", "Students with IEPs by federal category, per 100 school-age students with IEPs") + detail_table(*cats_args))}
{__import__('schools_section').el_section(r.leaid, 'en', r.state, st_name, BASE)}
{sec("Where students learn", "<p>School-age students with IEPs, 2024–25.</p>", ["env_80plus", "env_lt40", "env_separate"], ["idea_env"], "s-where", "per 100 students with IEPs, ages 5 to 21", full_where(dr), ("settings",), pic=chart("settings", "Time in a general class, school-age students with IEPs"), pic2=rng(["env_80plus", "env_lt40", "env_separate"]))}
{__import__('preschool_section').section(r.leaid, 'en', r.state, st_name, BASE)}
{sec("Leaving school", "<p>Students with IEPs, ages 14 to 21, who left school in 2023–24.</p>", ["grad_regular", "dropout"], ["idea_exit"], "s-leave", "per 100 students with IEPs who left school", full_leave(dr), ("leaving",), pic=chart("exit", "How students with IEPs left school, 2023–24"), pic2=rng(["grad_regular", "dropout"]))}
{__import__('access_section').section(r.leaid, 'en', r.state, st_name, BASE)}
{__import__('support_section').section(r.leaid, 'en', r.state, st_name, BASE)}
{__import__('ceis_section').section(r.leaid, 'en', r.state, st_name, BASE)}
{sec("Discipline and safety", "<p>School year 2023–24.</p>" + check + partial, ["oos_idea", "oos_nodis", "oos_504", "expulsion_idea", "restraint_physical_idea", "restraint_mechanical_idea", "seclusion_idea", "referral_idea", "arrest_idea"], ["crdc"], "s-disc", "per 100 students in each group", full_disc(dr) + grp_block("oos", cd), ("discipline", "504"), trend=(ot_dc[0] + disc_hist.block(r.leaid, "en", dh_rows), ot_dc[1]))}
{sec("Funding", "<p>Fiscal year 2024.</p>", ["spend_per_pupil", "idea_federal_per_student"], ["fin", "idea_cc"], "s-fund", "dollars", full_fund(dr), ("spending", "idea_money"), trend=ot_sp)}
{sec("Community", "<p>2024 estimate.</p>", ["child_poverty"], ["saipe"], "s-comm", "per 100 children ages 5 to 17", full_comm(dr), ("poverty",), trend=ot_pv)}
<section aria-labelledby="s-state">
  <h2 id="s-state">State IDEA rating</h2>
  <p>Each year the U.S. Department of Education rates how each state carries out IDEA. In 2026, {E(st_name)} was rated <strong>{E(det)}</strong>.
  The rating describes the state, not this district.</p>
  {explain("rating")}
  <p class="source">Source: {E(SOURCES['det'][0])}, {E(SOURCES['det'][1])}.</p>
</section>
{__import__('schools_section').section(r.leaid, 'en', name, BASE)}
<section aria-labelledby="s-like" class="like">
  <h2 id="s-like">Districts like this one</h2>
  <p>Find districts in {E(st_name)} with a similar number of students and a similar level of child poverty, then compare them side by side.</p>
  <button type="button" class="secondary" data-like>Find districts like this one</button>
  <div class="like-out" aria-live="polite"></div>
  {enrich.links_html(r, "en")}
</section>
<section aria-labelledby="s-rpt" class="rpt-cta">
  <h2 id="s-rpt">Make a printable report</h2>
  <p>Answer a few questions and get a report about this district written for a family, a school leader, or a researcher, with charts, ready to print or save as a PDF.</p>
  <p><a class="button" href="{BASE}report/?id={r.leaid}">Make a report for this district</a> <a class="button secondary" href="{BASE}meeting/?id={r.leaid}">Get ready for an IEP meeting</a></p>
</section>
{enrich.faq_html(faq_, "en")}
<section aria-labelledby="s-ask">
  <h2 id="s-ask">Questions you could ask</h2>
  <div data-shared="ask"></div>
</section>
<section aria-labelledby="s-more">
  <h2 id="s-more">Using these figures</h2>
  <p>These figures describe what was reported. They are not grades. See <a href="{BASE}methods/">methods and sources</a> for how each one is made.</p>
  {explain("median", "status", "years")}
  <p>Federal ID for this district: {r.leaid}. This is the National Center for Education Statistics (NCES) number, useful when looking up the district in other federal data.</p>
  {extra_pages.embed_snippet("en", leaid=r.leaid, name=name, ATLAS_ORIGIN=ATLAS_ORIGIN, BASE=BASE)}
  <p>Cite this page: Rath, S. (2026). <cite>IDEA Atlas: Special education data for every U.S. school district</cite> (Version {VERSION}). {E(name)}. {ATLAS_ORIGIN}{BASE}district/{r.leaid}/ https://doi.org/{DOI}</p>
</section>
"""
    if cd_tr:
        cd["tr"] = cd_tr
    if dh_rows:
        cd["dh"] = dh_rows
    cd = compact_cd(cd)
    LAST_CD.clear()
    LAST_CD.update(cd)
    SHORT_TERMS[0] = False
    chart_json = json.dumps(cd, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    body = f'<script type="application/json" id="chart-data">{chart_json}</script>' + body
    desc = f"Special education data for {name}, {st_full}: students with IEPs, settings, graduation, discipline, Section 504, funding, and child poverty."
    from measures import data_desc, STATUS as _ST
    desc = data_desc(r, name, st_full, "en", fmt, _ST, pd) or desc
    crumbs = [("IDEA Atlas", BASE), (STATE_NAMES[0].en[r.state], BASE + STATE_NAMES[0].path(r.state))] if STATE_NAMES[0] else [("IDEA Atlas", BASE)]
    ck = enrich.COUNTY.get(r.leaid)
    if ck and enrich.has_county_page(ck):
        crumbs.append((ck[1], BASE + enrich.county_path(ck, "en")))
    job = enrich.og_job(r, name, st_full, "en")
    if job:
        __import__("site_og").JOBS.append((enrich.og_rel(r.leaid, "en"), job))
    import seo_pages
    return page(f"{name}, {st_full}", body, seo_title=seo_pages.seo_title(name, st_full, r.state, "en"), desc=desc, path=f"{BASE}district/{r.leaid}/", scripts=("atlas.js",), alt=f"{BASE}es/distrito/{r.leaid}/",
                crumbs=crumbs, extra_head=seo_pages.robots(r.leaid) + enrich.district_ld(r, name, st_full, "en", desc, faq_),
                og_image=enrich.og_rel(r.leaid, "en") if job else "assets/og.png")


def methods_page() -> str:
    import extra_pages
    PRIVACY = extra_pages.privacy_section(bool(GOATCOUNTER))
    src_rows = "".join(f"<tr><th scope=\"row\">{E(v[0])}</th><td>{E(v[1])}</td><td>{E(v[2])}</td></tr>" for v in SOURCES.values())
    dict_rows = "".join(f"<tr><th scope=\"row\"><code>{m[0]}</code></th><td>{E(m[2])}</td><td>{E(m[6])}</td></tr>" for m in MEASURES)
    dict_rows += "".join(f"<tr><th scope=\"row\"><code>{c}</code></th><td>{E(en)}</td><td>{E(g)}</td></tr>" for c, en, g, _es in __import__("access_section").download_columns())
    status_rows = "".join(f"<tr><th scope=\"row\"><code>{k}</code></th><td>{E(v[1] or 'A real figure')}</td></tr>" for k, v in STATUS.items())
    body = f"""
<h1>Methods and sources</h1>
<p class="lede">How every figure in IDEA Atlas is made, where it comes from, and what it cannot tell you.</p>
<div class="page-tools"><button type="button" data-print>Print this page</button></div>

<nav aria-label="On this page" class="toc"><ul>
<li><a href="#what">What the tool shows</a></li><li><a href="#sources">Sources</a></li><li><a href="#rules">Data rules</a></li>
<li><a href="#measures">How each measure is calculated</a></li><li><a href="#zip">ZIP code search</a></li>
<li><a href="#det">State ratings</a></li><li><a href="#limits">Known limits</a></li><li><a href="#dictionary">Data dictionary</a></li>
<li><a href="#trends">History and trends</a></li><li><a href="#words">Words explained</a></li><li><a href="#updates">Updates and versions</a></li><li><a href="#privacy">Privacy</a></li><li><a href="#cite">How to cite</a></li></ul></nav>

<section aria-labelledby="what"><h2 id="what">What the tool shows</h2>
<p>I built IDEA Atlas so that families, educators, and researchers can see, in one place, what public federal data say about special education
in each school district. It shows who is served, where students learn, how students leave school, discipline and safety, Section 504 plans,
funding, and child poverty. It does not rank or grade districts. The figures describe what was reported.</p></section>

<section aria-labelledby="sources"><h2 id="sources">Sources</h2>
<p>Every figure comes from a public federal source. Each file is downloaded unchanged, dated, and checked, and a copy is kept.</p>
<div class="table-wrap" role="region" tabindex="0" aria-labelledby="src-cap"><table><caption id="src-cap">Sources and school years</caption>
<thead><tr><th scope="col">Source</th><th scope="col">Year</th><th scope="col">Agency</th></tr></thead><tbody>{src_rows}</tbody></table></div>
<p>The finance figures come from the Census Bureau's Annual Survey of School System Finances. It is the same district finance collection that the
National Center for Education Statistics publishes as the F-33 file, and the Census Bureau releases it about a year sooner.</p></section>

<section aria-labelledby="rules"><h2 id="rules">Data rules</h2>
<ul>
<li><strong>Rates per 100.</strong> Most figures are shown per 100 students in a group, so districts of different sizes can be read the same way.</li>
<li><strong>Minimum group of 10.</strong> A rate is not shown when the group it describes has fewer than 10 students.</li>
<li><strong>Withheld for privacy.</strong> Agencies withhold small numbers to protect students. These cells are never estimated.</li>
<li><strong>At least.</strong> When a small part of a figure is withheld, the rest is shown as a minimum ("at least").</li>
<li><strong>Civil rights skip codes.</strong> In the 2023–24 civil rights files, a student count of -9 means the question was skipped because the school reported no incidents. It is read as zero.</li>
<li><strong>Combined records.</strong> New York City is reported as one district in some files and as 32 geographic districts in others. IDEA Atlas shows one combined New York City record and keeps the 32 districts as linked records.</li>
<li><strong>Count check.</strong> When a district's civil rights count of students with IEPs is very different from its IDEA count, its discipline figures carry a note.</li>
</ul>
<div class="table-wrap" role="region" tabindex="0" aria-labelledby="st-cap"><table><caption id="st-cap">Status words used in the data</caption>
<thead><tr><th scope="col">Status</th><th scope="col">Meaning on the site</th></tr></thead><tbody>{status_rows}</tbody></table></div></section>

<section aria-labelledby="measures"><h2 id="measures">How each measure is calculated</h2>
<p>Each rate is the number of students in a category divided by the number in the group, times 100. The group for each measure is listed in the
<a href="#dictionary">data dictionary</a>. Discipline rates count students, not incidents, and add students who received one suspension to those who received more than one.
Spending per student is current spending divided by fall enrollment from the finance survey. Federal IDEA money per student is federal IDEA revenue the district received through the state, divided by its IDEA count.</p>
<p><strong>Advanced courses and gifted programs</strong> use the 2023–24 civil rights data. For each program (Advanced Placement courses, gifted and talented programs,
dual enrollment, and calculus), the counts are added up over the district's schools that offer the program. The page shows how many of every 100 students in the program have IEPs,
beside how many of every 100 students at those same schools have IEPs. Comparing within the same schools keeps elementary schools, which offer no AP courses, out of the comparison.
A figure is not shown when fewer than 10 students took part in the program.</p>
<p><strong>Significant disproportionality and early intervening services</strong> uses the newest IDEA Part B LEA Maintenance of Effort Reduction and Coordinated
Early Intervening Services file from the U.S. Department of Education (one row per district that received IDEA Part B funds), matched to district pages by NCES district ID;
agencies without an NCES ID are left out. For each district the page says whether the state identified it as having significant disproportionality and so required it to set aside
15% of its IDEA Part B funds for comprehensive coordinated early intervening services (CEIS), which areas the file names (identification, identification by disability category, placement, or discipline),
the amount reserved as dollars of every $100 of the district's IDEA Part B allocation (Sections 611 and 619), and any voluntary CEIS. The number of children who received CEIS is shown only when it is 10 or more.
The state count is the number of districts in the file for that state that were required to set aside funds. The file does not say which group of children a finding was about,
and each state sets its own method and limits. <strong>State dispute resolution</strong> on state pages uses the IDEA Part B Dispute Resolution file for the newest year:
written, signed complaints, mediation requests, due process complaints, and expedited due process complaints filed with the state during the year (July 1 to June 30), and how they ended.
"Of every 10" or "of every 100" figures are shown only when at least 10 cases are counted, beside the figure for the nation (all states, outlying areas, and freely associated states).</p>
<p><strong>Preschool special education (ages 3 to 5)</strong> uses the 2024–25 IDEA Part B educational environments and child count files. For each district it shows,
per 100 children ages 3 to 5 with IEPs: those who attend a regular early childhood program for at least 10 hours a week and get most of their services there (the federal measure for this, often called indicator 6A);
those who attend a regular program for fewer hours or get most services elsewhere; those in a separate class, separate school or residential facility (indicator 6B); and those served at home or at a service provider's location.
Disability categories are per 100 children ages 3 to 5 with IEPs in the child count. Withheld cells are never estimated. When part of a combined figure was withheld, the figure is shown as "at least".
A figure is not shown when fewer than 10 children are counted. The typical district is the median of districts in the state with a full figure, shown when at least 5 districts have one.</p>
<p><strong>English learners with IEPs</strong> uses the 2023–24 civil rights data, added up over all of the district's schools: students with IEPs who are English learners per 100 students with IEPs,
beside English learners per 100 students (the English learner enrollment count), and, when at least 10 English learners have IEPs, how many of them per 100 were enrolled in an English language program.
The figure is not shown when fewer than 10 students have IEPs. <strong>Schools in this district</strong> lists each school in the same data with students in kindergarten to grade 12, largest first,
up to 40 schools on the page (the <a href="{BASE}download/#schools">full school list</a> has them all): students enrolled, students with IEPs per 100 students, students with IEPs given one or more
out-of-school suspensions per 100 students with IEPs, and the number of students with IEPs physically restrained. A school rate is not shown when its group has fewer than 10 students.</p>
<p><strong>Safety, support and staying on track</strong> also uses the 2023–24 civil rights data, added up over all of the district's schools. Harassment and bullying count students
that schools reported as harassed or bullied: those harassed because of a disability per 1,000 students, and reports about students with and without IEPs (because of sex, race or disability, so a student
harassed for two reasons counts twice) per 1,000 students in each group, with students disciplined for harassing others (also counted once for each reason). Support staff are full-time-equivalent school counselors,
psychologists, social workers and nurses per 1,000 students. Special education teachers are full-time-equivalent teachers fully certified in special education, whatever they teach,
per 100 students with IEPs. Because the data have no enrollment by grade, Algebra I in grades 7 and 8 is compared like the advanced courses: students with IEPs per 100 Algebra I students,
beside students with IEPs per 100 students at the same schools. Being held back a grade (kindergarten to grade 12) and corporal punishment are per 100 students with IEPs and per 100 other students;
corporal punishment is shown only for districts that report using it, and it is left out where fewer than 3 districts in a state report using it, since a lone report is likely to be a reporting error. "Students without IEPs" includes students with only a 504 plan.
A figure is not shown when a group has fewer than 10 students.</p>
<p>The map sorts districts into five shades from light to dark. Each shade holds about the same number of districts. When many districts report zero, zero has its own shade.
Shades show more or less of something. They do not mean better or worse.</p></section>

<section aria-labelledby="zip"><h2 id="zip">ZIP code search</h2>
<p>ZIP codes and school districts do not share borders. IDEA Atlas uses the Census ZIP code areas and the NCES district boundary files to list every district
that covers part of a ZIP code, starting with the one that covers the most land. Charter school districts have no boundary, so search them by name.</p></section>

<section aria-labelledby="det"><h2 id="det">State ratings</h2>
<p>Each year the U.S. Department of Education reviews how each state carries out IDEA and gives one of four ratings: meets requirements,
needs assistance, needs intervention, or needs substantial intervention. The 2026 ratings are based on federal fiscal year 2024 data.
A rating describes the state, not any one district.</p></section>

<section aria-labelledby="limits"><h2 id="limits">Known limits</h2>
<ul>
<li>Sources cover different school years. Each figure shows its own year.</li>
<li>Federal files reflect what states and districts reported. Reporting errors carry through, and agencies sometimes revise files.</li>
<li>The IDEA count can include children the district serves who are not enrolled, such as preschoolers and students placed in private schools by their parents. This raises the rate per 100 enrolled in some places.</li>
<li>Small districts often have withheld figures.</li>
{''.join(f'<li>{E(v)}</li>' for v in STATE_NOTES.values())}
<li>In the 2023–24 civil rights data, counts of nonbinary students were withheld by the Department of Education. Totals include students reported as male or female.</li>
<li>ZIP code areas are approximations of mail routes.</li>
<li>The figures describe what was reported, not the quality of a district's services.</li>
<li>This is general information, not legal advice.</li>
</ul></section>

<section aria-labelledby="dictionary"><h2 id="dictionary">Data dictionary</h2>
<div class="table-wrap" role="region" tabindex="0" aria-labelledby="dd-cap"><table><caption id="dd-cap">Measures in the download file</caption>
<thead><tr><th scope="col">Column</th><th scope="col">Measure</th><th scope="col">Group it is counted against</th></tr></thead><tbody>{dict_rows}</tbody></table></div></section>

<section aria-labelledby="trends"><h2 id="trends">History and trends</h2>
<p>The <a href="{BASE}history/">History page</a> uses the Digest of Education Statistics (National Center for Education Statistics), which gathers the counts states report each year,
tables 204.30, 204.60, 204.70, 219.90, and 203.20, editions 2013 to 2023. Where editions overlap, the newest is used. Years the tables do not report are shown as dashed lines, never filled in.</p>
<p>The <strong>Over time</strong> lines on district pages use:</p>
<ul>
<li><strong>Students with IEPs per 100 enrolled:</strong> Common Core of Data district files, 1991–92 to 2019–20, then the Department of Education's district child count files, 2020–21 to 2024–25.
Before using a year, I check each state: if its districts' combined rate that year is more than 35% away from the state's official share served (Digest of Education Statistics), which usually means the state reported
IEP counts differently that year (for example, at a regional agency), the whole state-year is left out.
A single year that both neighbouring years contradict is also left out.</li>
<li><strong>Spending per student:</strong> NCES school district finance surveys (F-33), fiscal years 1990, 1992, and 1995 to 2018, and the Census Bureau's Annual Survey of School System Finances, fiscal years 2019 to 2024.
Earlier years are adjusted to 2024 dollars with the Consumer Price Index for All Urban Consumers (Bureau of Labor Statistics), averaged over each July to June school year.</li>
<li><strong>Child poverty:</strong> Census Bureau Small Area Income and Poverty Estimates for school districts, 2003 to 2024.</li>
<li><strong>Out-of-school suspension:</strong> Civil Rights Data Collection, 2013–14, 2015–16, 2017–18, 2020–21, 2021–22, and 2023–24, with school counts summed to the district.
Students with IEPs and students without disabilities are each counted per 100 students in that group. 2020–21 was a pandemic year with much remote learning, so suspensions were far lower that year.
Where a district took part, 2009–10 and 2011–12 come first. 2009–10 covered a sample of about 7,000 districts, not every district, and its public file rounded each school's counts to multiples of 5;
from 2011–12 on, every public school district is included. In the 2011–12 public file, a school's counts of 1 to 3 students appear as 2.</li>
<li><strong>Restraint, seclusion, and referrals to law enforcement:</strong> the same Civil Rights Data Collection years, 2009–10 to 2023–24: students with IEPs (IDEA) who were physically restrained,
mechanically restrained, secluded, or referred to law enforcement, summed from schools to the district. These are counts of students, not incidents. A year is not shown when the district counted fewer than 10 students with IEPs;
a figure per 100 students with IEPs is added only when the district had at least 100 students with IEPs that year, because a count of one or two students would swing it.
A district-year is left out when its civil rights count of students with IEPs is more than 35% away from its screened IEP share for that year.
In each year, codes for withheld or not applicable items count as 0 for a school, as for the suspension line.</li>
</ul>
<p>Districts sometimes merge, split, or change ID numbers. Trend lines follow the district's current federal ID, so a district that changed shape may show a jump. The trend file can be downloaded on the <a href="{BASE}download/">download page</a>.</p></section>

<section aria-labelledby="words"><h2 id="words">Words explained</h2>
<dl class="glossary">{''.join(f'<dt id="term-{k}">{E(v[0])}</dt><dd>{E(v[1])}</dd>' for k, v in TERMS.items())}</dl></section>

<section aria-labelledby="updates"><h2 id="updates">Updates and versions</h2>
<p>A check runs every month. When an agency posts a new file, IDEA Atlas is rebuilt and reviewed before it goes live, and the version number changes.
This is version {VERSION}.</p></section>

{PRIVACY}
<section aria-labelledby="cite"><h2 id="cite">How to cite</h2>
<p>Rath, S. (2026). <cite>IDEA Atlas: Special education data for every U.S. school district</cite> (Version {VERSION}) [Online tool and data set]. https://doi.org/{DOI}</p>
<p>Online tool: <a href="{ATLAS_ORIGIN}{BASE}">{ATLAS_ORIGIN}{BASE}</a>. The data files for each version are kept permanently at <a href="https://doi.org/{DOI}">doi.org/{DOI}</a>.</p>
<p>To report an error, please use the <a href="{SITE}/contact/">contact page</a>.</p></section>
"""
    return page("Methods and sources", body, desc="How IDEA Atlas figures are made: sources, data rules, calculations, limits, and data dictionary.",
                path=BASE + "methods/", scripts=("atlas.js",), crumbs=[("IDEA Atlas", BASE)], alt=BASE + "es/acerca-de-los-datos/")


if __name__ == "__main__":
    sys.exit(main())
