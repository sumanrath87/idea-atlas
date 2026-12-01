"""Advanced courses and gifted programs: one district-page section in English and Spanish.

Reads clean/output/access.csv (made by clean/access.py from the Civil Rights Data Collection 2023-24).
Each program shows two figures per 100 students: students with IEPs among students in the program, and
students with IEPs among all students at the same schools. The bars are plain HTML, drawn without scripts,
and hidden from screen readers because the sentences above them say the same thing.
"""
from __future__ import annotations

import html
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
E = html.escape

# key, English name in a sentence, English short label, Spanish name, Spanish short label
PROGRAMS = [
    ("ap", "Advanced Placement (AP) courses", "AP courses", "cursos de Colocación Avanzada (AP)", "Cursos AP"),
    ("gt", "gifted and talented programs", "Gifted programs", "programas para estudiantes dotados y talentosos", "Programas para dotados"),
    ("dual", "dual enrollment (college courses in high school)", "Dual enrollment", "inscripción dual (cursos universitarios en la secundaria)", "Inscripción dual"),
    ("calc", "calculus", "Calculus", "cálculo", "Cálculo"),
]
_DATA: dict[str, dict] = {}
_STATE_MED: dict[str, dict] = {}

CSS = ("ul.hbars.acc li{grid-template-columns:14rem 1fr 3rem}ul.hbars.acc li.acc-ctx .ht span{background:var(--nodata)}"
       "ul.hbars.acc li.acc-ctx{padding-top:0}ul.hbars.acc li.acc-ctx .hl{font-size:.8rem;color:var(--muted)}"
       "ul.hbars.acc li.acc-ctx .hv{font-weight:400;color:var(--muted)}ul.hbars.acc li+li:not(.acc-ctx){margin-top:.55rem}"
       "@media (max-width:640px){ul.hbars.acc li{grid-template-columns:9rem 1fr 2.6rem}}")


def load(states: dict[str, str] | None = None) -> None:
    """Read the district file once. states maps leaid -> two-letter state, for the state's typical figures."""
    p = ROOT / "clean/output/access.csv"
    if not p.exists():
        return
    a = pd.read_csv(p, dtype={"leaid": str})
    for r in a.itertuples(index=False):
        d = r._asdict()
        _DATA[d["leaid"]] = d
    if states:
        a["st"] = a.leaid.map(states)
        for key, *_ in PROGRAMS:
            ok = a[a[key + "_status"].isin(["ok", "ok_partial"])]
            for st, g in ok.groupby("st"):
                if len(g) >= 5:
                    _STATE_MED.setdefault(st, {})[key] = round(float(g[key + "_share"].median()), 1)


def has(leaid: str) -> bool:
    d = _DATA.get(leaid)
    return bool(d) and any(str(d.get(k + "_status")) in ("ok", "ok_partial") for k, *_ in PROGRAMS)


def _usable(d: dict) -> list:
    return [p for p in PROGRAMS if str(d.get(p[0] + "_status")) in ("ok", "ok_partial")]


def _f(v: float) -> str:
    return f"{v:,.1f}"


def _ratio_words(r: float, es: bool) -> str | None:
    """How often students with IEPs take part, compared with their share of the same schools, in everyday words.
    None means about as often (within about a tenth either way); otherwise the end of the sentence."""
    if r > 1.11:
        return ("más de lo que se esperaría según su proporción en esas escuelas" if es
                else "more often than their share of those schools would suggest")
    if r >= 0.9:
        return None
    for cut, en, sp in [(0.7, "about three-quarters as often", "aproximadamente tres cuartas partes de lo"),
                        (0.55, "about two-thirds as often", "aproximadamente dos tercios de lo"),
                        (0.42, "about half as often", "aproximadamente la mitad de lo"),
                        (0.29, "about a third as often", "aproximadamente un tercio de lo"),
                        (0.22, "about a quarter as often", "aproximadamente una cuarta parte de lo"),
                        (0.15, "about a fifth as often", "aproximadamente una quinta parte de lo"),
                        (0.075, "about a tenth as often", "aproximadamente una décima parte de lo"),
                        (-1, "less than a tenth as often", "menos de una décima parte de lo")]:
        if r >= cut:
            return (sp + " que se esperaría según su proporción en esas escuelas") if es else (en + " as their share of those schools would suggest")


def section(leaid: str, lang: str, state: str, st_name: str, base: str) -> str:
    """The whole <section>, or "" when the district has no usable figure."""
    d = _DATA.get(leaid)
    if not d:
        return ""
    progs = _usable(d)
    if not progs:
        return ""
    es = lang == "es"
    lines, bars = [], []
    vals = [float(d[p[0] + "_share"]) for p in progs] + [float(d[p[0] + "_enr_share"]) for p in progs if pd.notna(d[p[0] + "_enr_share"])]
    mx = max(max(vals) * 1.1, 5.0)   # one scale for every bar, so programs can be compared
    for key, en_long, en_short, es_long, es_short in progs:
        sh, en = float(d[key + "_share"]), d[key + "_enr_share"]
        en = None if pd.isna(en) else float(en)
        med = _STATE_MED.get(state, {}).get(key)
        rw = _ratio_words(sh / en, es) if en else None
        n0 = int(d[key + "_part_idea"]) == 0
        mostly_iep = en is not None and en >= 90   # schools where nearly every student has an IEP: no "other students" to compare with
        if es:
            s = (f"En {es_long}, <span class=\"fig\">ninguno</span> de los estudiantes tiene un IEP." if n0 else
                 f"En {es_long}, alrededor de <span class=\"fig\">{_f(sh)}</span> de cada 100 estudiantes tienen un IEP.")
            if en is not None:
                s += f" En las mismas escuelas, {_f(en)} de cada 100 estudiantes tienen un IEP."
                if not n0 and not mostly_iep:
                    s += (" Es decir, los estudiantes con IEP participan más o menos tanto como los demás." if rw is None else
                          f" Es decir, los estudiantes con IEP participan {rw}.")
            if med is not None:
                s += (f" En el distrito típico de {E(st_name)}, <span class=\"med\">ninguno</span> de los estudiantes en este programa tiene un IEP." if med == 0 else
                      f" En el distrito típico de {E(st_name)}, alrededor de <span class=\"med\">{_f(med)}</span> de cada 100 estudiantes en este programa tienen un IEP.")
        else:
            s = (f"In {en_long}, <span class=\"fig\">none</span> of the students have IEPs." if n0 else
                 f"In {en_long}, about <span class=\"fig\">{_f(sh)}</span> of every 100 students have IEPs.")
            if en is not None:
                s += f" At the same schools, {_f(en)} of every 100 students have IEPs."
                if not n0 and not mostly_iep:
                    s += (" In other words, students with IEPs take part about as often as other students." if rw is None else
                          f" In other words, students with IEPs take part {rw}.")
            if med is not None:
                s += (f" In the typical district in {E(st_name)}, <span class=\"med\">none</span> of the students in this program have IEPs." if med == 0 else
                      f" In the typical district in {E(st_name)}, about <span class=\"med\">{_f(med)}</span> of every 100 students in this program have IEPs.")
        if str(d.get(key + "_status")) == "ok_partial":
            s += (" Algunas escuelas no informaron, así que la cifra del distrito puede estar incompleta." if es
                  else " Some schools did not report, so the district's figure may be incomplete.")
        lines.append(f"<li>{s}</li>")
        lab = es_short if es else en_short
        ctx = "Todos, mismas escuelas" if es else "All students, same schools"
        bars.append(f'<li><span class="hl">{E(lab)}</span><span class="ht"><span style="width:{100 * sh / mx:.1f}%"></span></span>'
                    f'<span class="hv">{_f(sh)}</span></li>')
        if en is not None:
            bars.append(f'<li class="acc-ctx"><span class="hl">{E(ctx)}</span><span class="ht"><span style="width:{100 * en / mx:.1f}%"></span></span>'
                        f'<span class="hv">{_f(en)}</span></li>')
    if es:
        h2, intro = "Cursos avanzados y programas para dotados", (
            "<p>Año escolar 2023–24. Cuántos de los estudiantes en cada programa tienen un IEP, frente a cuántos de todos los "
            "estudiantes en las mismas escuelas tienen un IEP. Si los estudiantes con IEP participaran como los demás, las dos cifras serían parecidas.</p>")
        cap = "Estudiantes con IEP por cada 100 estudiantes, en cada programa y en las mismas escuelas, 2023–24"
        src = (f'<p class="source">Fuente: Civil Rights Data Collection (Colección de Datos de Derechos Civiles), 2023–24, sumada de las escuelas que '
               f'ofrecen cada programa. <a href="{base}acerca-de-los-datos/">Sobre los datos</a></p>')
        sid = "s-acc"
    else:
        h2, intro = "Advanced courses and gifted programs", (
            "<p>School year 2023–24. How many of the students in each program have IEPs, compared with how many of all students at the "
            "same schools have IEPs. If students with IEPs took part as often as other students, the two figures would be about the same.</p>")
        cap = "Students with IEPs per 100 students, in each program and at the same schools, 2023–24"
        src = (f'<p class="source">Source: Civil Rights Data Collection, 2023–24, summed over the schools that offer each program. '
               f'<a href="{base}methods/#sources">About the sources</a></p>')
        sid = "s-acc"
    note = ("<p class=\"note\">Qué no muestran estas cifras: cuentan quién está inscrito, no cómo les va a los estudiantes. Un estudiante puede tener un IEP y estar en un "
            "programa avanzado al mismo tiempo, y algunos reciben trabajo avanzado de otras formas. Las escuelas que no ofrecen un programa quedan fuera de su cifra. "
            "Si su hijo o hija tiene un IEP y está listo para un curso avanzado, el equipo del IEP puede planear los apoyos para ese curso.</p>") if es else (
            "<p class=\"note\">What these figures cannot show: they count who is enrolled, not how students do. A student can have an IEP and be in an "
            "advanced program at the same time, and some students get advanced work in other ways. Schools that do not offer a program are left out of its figure. "
            "If your child has an IEP and is ready for an advanced course, the IEP team can plan the supports for that course.</p>")
    fig = (f'<figure class="chart" aria-hidden="true"><figcaption>{E(cap)}</figcaption><div class="chart-body">'
           f'<ul class="hbars acc">{"".join(bars)}</ul></div></figure>')
    return (f'<section aria-labelledby="{sid}"><h2 id="{sid}">{E(h2)}</h2>{intro}<ul class="plain">{"".join(lines)}</ul>'
            f'{fig}{_explainers([p[0] for p in progs], es, base)}{note}{src}</section>')


# Glossary keys (TERMS in measures.py, TERMS_ES in es_site.py) explained under the figures.
TERM_KEYS = {"ap": "ap", "gt": "gifted", "dual": "dual_enroll"}


def _explainers(progs: list[str], es: bool, base: str) -> str:
    """The same compact marker that explain() and explain_es() write on district pages: atlas.js fills in the
    open/close questions from data/terms_q*.json and data/terms*.json; without scripts the link leads to the glossary."""
    keys = ["in_program"] + [TERM_KEYS[k] for k in progs if k in TERM_KEYS]
    if es:
        home = base if base.endswith("es/") else base + "es/"
        fb = f'<a href="{home}#words-h">Qué significan estas palabras</a>'
    else:
        fb = f'<a href="{base}methods/#words">What these words mean</a>'
    return f'<div class="explainers" data-terms="{" ".join(keys)}"><p class="terms-fallback">{fb}</p></div>'


def faq(leaid: str, lang: str, name: str) -> tuple[str, str] | None:
    """One question and answer for the page's common questions and its FAQ structured data."""
    d = _DATA.get(leaid)
    if not d or str(d.get("ap_status")) not in ("ok", "ok_partial"):
        return None
    sh, en = float(d["ap_share"]), d["ap_enr_share"]
    if pd.isna(en) or not en:
        return None
    rw = _ratio_words(sh / float(en), lang == "es")
    n0 = int(d["ap_part_idea"]) == 0
    if lang == "es":
        tail = ("más o menos tanto como los demás estudiantes." if rw is None else f"{rw}.")
        return (f"¿Cuántos estudiantes con IEP toman cursos AP en {name}?",
                f"En 2023–24, ninguno de los estudiantes en cursos de Colocación Avanzada (AP) de {name} tenía un IEP, "
                f"frente a {_f(float(en))} de cada 100 de todos los estudiantes en las mismas escuelas." if n0 else
                f"En 2023–24, alrededor de {_f(sh)} de cada 100 estudiantes en cursos de Colocación Avanzada (AP) de {name} tenían un IEP, "
                f"frente a {_f(float(en))} de cada 100 de todos los estudiantes en las mismas escuelas. Es decir, los estudiantes con IEP participan {tail}")
    tail = ("about as often as other students." if rw is None else f"{rw}.")
    return (f"How many students with IEPs take AP courses in {name}?",
            f"In 2023–24, none of the students in Advanced Placement (AP) courses in {name} had IEPs, "
            f"compared with {_f(float(en))} of every 100 students at the same schools." if n0 else
            f"In 2023–24, about {_f(sh)} of every 100 students in Advanced Placement (AP) courses in {name} had IEPs, "
            f"compared with {_f(float(en))} of every 100 students at the same schools. In other words, students with IEPs take part {tail}")


# ---------------------------------------------------------------- download file and data dictionary

_ACC_FIELDS = [  # suffix, English, Spanish ({p} = program name)
    ("schools", "Schools in the district that offer {p}", "Escuelas del distrito que ofrecen {p}"),
    ("part", "Students in {p}", "Estudiantes en {p}"),
    ("part_idea", "Students with IEPs in {p}", "Estudiantes con IEP en {p}"),
    ("share", "Students with IEPs per 100 students in {p}", "Estudiantes con IEP por cada 100 estudiantes en {p}"),
    ("enr_share", "Students with IEPs per 100 students enrolled at the schools that offer {p}",
     "Estudiantes con IEP por cada 100 inscritos en las escuelas que ofrecen {p}"),
    ("status", "Whether the {p} figures are shown, or why not (ok, ok_partial = a minimum, small, hidden, not_reported)",
     "Si se muestran las cifras de {p}, o por qué no (ok, ok_partial = un mínimo, small, hidden, not_reported)"),
]
_MORE_WORDS = {  # plain words for column-name pieces in crdc_more.csv, English and Spanish
    "harass": ("harassment or bullying", "acoso o intimidación"), "bully": ("bullying", "intimidación"),
    "support": ("support staff", "personal de apoyo"), "counsel": ("counselors", "consejeros"),
    "psych": ("psychologists", "psicólogos"), "social": ("social workers", "trabajadores sociales"),
    "nurse": ("nurses", "enfermeros"), "alg": ("Algebra I", "Álgebra I"), "algebra": ("Algebra I", "Álgebra I"),
    "retain": ("students held back a grade", "estudiantes que repitieron un grado"),
    "retention": ("students held back a grade", "estudiantes que repitieron un grado"),
}


def _more_desc(col: str) -> tuple[str, str]:
    base = col[:-7] if col.endswith("_status") else col
    hit = next((v for k, v in _MORE_WORDS.items() if k in base.lower()), None)
    en_t, es_t = (hit or (base.replace("_", " "), base.replace("_", " ")))
    if col.endswith("_status"):
        return (f"Whether the {en_t} figure ({base}) is shown, or why not", f"Si se muestra la cifra de {es_t} ({base}), o por qué no")
    if "idea" in base.lower() or "iep" in base.lower():
        return (f"{en_t.capitalize()}: students with IEPs ({base})", f"{es_t.capitalize()}: estudiantes con IEP ({base})")
    return (f"{en_t.capitalize()} ({base})", f"{es_t.capitalize()} ({base})")


def download_columns() -> list[tuple[str, str, str, str]]:
    """Extra columns for the main download file, in file order: (column, English, group, Spanish).
    Read from the headers of clean/output/access.csv and, if present, clean/output/crdc_more.csv."""
    cols: list[tuple[str, str, str, str]] = []
    p = ROOT / "clean/output/access.csv"
    if p.exists():
        head = pd.read_csv(p, nrows=0).columns
        for key, en_p, _s, es_p, _ss in PROGRAMS:
            for suf, en, es in _ACC_FIELDS:
                c = f"{key}_{suf}"
                if c in head:
                    grp = ("Students in the program" if suf == "share"
                           else "All students at schools that offer the program" if suf == "enr_share" else "")
                    cols.append((c, en.format(p=en_p) + " (Civil Rights Data Collection 2023–24)", grp, es.format(p=es_p)))
    m = ROOT / "clean/output/crdc_more.csv"
    if m.exists():
        have = {c[0] for c in cols}
        for c in pd.read_csv(m, nrows=0).columns:
            if c != "leaid" and c not in have:
                en, es = _more_desc(c)
                cols.append((c, en + " (Civil Rights Data Collection 2023–24)", "", es))
    return cols


def add_download(out: pd.DataFrame) -> pd.DataFrame:
    """Append the access.csv and crdc_more.csv columns to the end of the district download, matched on leaid.
    Columns already in the file are left alone, so older columns keep their place."""
    for fn in ("access.csv", "crdc_more.csv"):
        p = ROOT / "clean/output" / fn
        if not p.exists():
            continue
        x = pd.read_csv(p, dtype={"leaid": str})
        x = x[[c for c in x.columns if c == "leaid" or c not in out.columns]].drop_duplicates("leaid")
        if x.shape[1] > 1:
            out = out.merge(x, on="leaid", how="left")
    for c in out.columns:  # counts read as floats because of blanks; write them as whole numbers
        if c.endswith(("_schools", "_part", "_part_idea")) and out[c].dtype.kind == "f":
            out[c] = out[c].round().astype("Int64")
    return out
