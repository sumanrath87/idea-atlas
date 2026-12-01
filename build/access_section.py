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
        if es:
            s = f"En {es_long}, alrededor de <span class=\"fig\">{_f(sh)}</span> de cada 100 estudiantes tienen un IEP."
            if en is not None:
                s += f" En las mismas escuelas, {_f(en)} de cada 100 estudiantes tienen un IEP."
            if med is not None:
                s += f" En el distrito típico de {E(st_name)}: <span class=\"med\">({_f(med)})</span>."
        else:
            s = f"In {en_long}, about <span class=\"fig\">{_f(sh)}</span> of every 100 students have IEPs."
            if en is not None:
                s += f" At the same schools, {_f(en)} of every 100 students have IEPs."
            if med is not None:
                s += f" Typical district in {E(st_name)}: <span class=\"med\">({_f(med)})</span>."
        if str(d.get(key + "_status")) == "ok_partial":
            s += (" Algunas escuelas no informaron, así que la cifra puede ser incompleta." if es
                  else " Some schools did not report, so this figure may be incomplete.")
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
            "<p>Año escolar 2023–24. Cuántos de los estudiantes en cada programa tienen un IEP, junto a cuántos de todos los "
            "estudiantes en las mismas escuelas tienen un IEP. Si los estudiantes con IEP participaran como los demás, las dos cifras serían parecidas.</p>")
        cap = "Estudiantes con IEP por cada 100 estudiantes, en cada programa y en las mismas escuelas, 2023–24"
        src = (f'<p class="source">Fuente: Civil Rights Data Collection (Colección de Datos de Derechos Civiles), 2023–24, sumada de las escuelas que '
               f'ofrecen cada programa. <a href="{base}acerca-de-los-datos/">Sobre los datos</a></p>')
        sid = "s-acc"
    else:
        h2, intro = "Advanced courses and gifted programs", (
            "<p>School year 2023–24. How many of the students in each program have IEPs, beside how many of all students at the "
            "same schools have IEPs. If students with IEPs took part as often as other students, the two figures would be about the same.</p>")
        cap = "Students with IEPs per 100 students, in each program and at the same schools, 2023–24"
        src = (f'<p class="source">Source: Civil Rights Data Collection, 2023–24, summed over the schools that offer each program. '
               f'<a href="{base}methods/#sources">About the sources</a></p>')
        sid = "s-acc"
    fig = (f'<figure class="chart" aria-hidden="true"><figcaption>{E(cap)}</figcaption><div class="chart-body">'
           f'<ul class="hbars acc">{"".join(bars)}</ul></div></figure>')
    return (f'<section aria-labelledby="{sid}"><h2 id="{sid}">{E(h2)}</h2>{intro}<ul class="plain">{"".join(lines)}</ul>'
            f'{fig}{src}</section>')


def faq(leaid: str, lang: str) -> tuple[str, str] | None:
    """One question and answer for the page's common questions and its FAQ structured data."""
    d = _DATA.get(leaid)
    if not d or str(d.get("ap_status")) not in ("ok", "ok_partial"):
        return None
    sh, en = float(d["ap_share"]), d["ap_enr_share"]
    if pd.isna(en):
        return None
    if lang == "es":
        return ("¿Cuántos estudiantes con IEP toman cursos AP?",
                f"En 2023–24, alrededor de {_f(sh)} de cada 100 estudiantes en cursos de Colocación Avanzada tenían un IEP, "
                f"frente a {_f(float(en))} de cada 100 de todos los estudiantes en las mismas escuelas.")
    return ("How many students with IEPs take AP courses?",
            f"In 2023–24, about {_f(sh)} of every 100 students in Advanced Placement courses had IEPs, "
            f"compared with {_f(float(en))} of every 100 students at the same schools.")
