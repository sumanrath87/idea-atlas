"""Safety, support staff, early algebra, being held back and corporal punishment: one district-page section
in English and Spanish.

Reads clean/output/crdc_more.csv (made by clean/crdc_more.py from the Civil Rights Data Collection 2023-24).
Each part has plain sentences with a comparison (students without IEPs, or all students at the same schools,
and the typical district in the state when the state has at least 5 districts with a figure), then a small
bar chart drawn in plain HTML and hidden from screen readers, because the sentences say the same thing.
A figure is not shown when fewer than 10 students are in the group.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
E = html.escape
OK = ("ok", "ok_partial")
_DATA: dict[str, dict] = {}
_STATE_MED: dict[str, dict] = {}
# rate column -> status column, for the state's typical district
_MED_COLS = {"hbdis_rate": "hbdis_status", "hbiep_rate": "hbiep_status", "hbdisc_rate": "hbiep_status",
             "staff_rate": "staff_status", "sped_rate": "sped_status", "alg_share": "alg_status",
             "ret_rate": "ret_status", "corp_rate": "corp_status"}


def load(states: dict[str, str] | None = None) -> None:
    """Read the district file once. states maps leaid -> two-letter state, for the state's typical figures."""
    p = ROOT / "clean/output/crdc_more.csv"
    if not p.exists():
        return
    a = pd.read_csv(p, dtype={"leaid": str})
    for r in a.itertuples(index=False):
        d = r._asdict()
        _DATA[d["leaid"]] = d
    if states:
        a["st"] = a.leaid.map(states)
        for col, stc in _MED_COLS.items():
            ok = a[a[stc].isin(OK) & a[col].notna()]
            for st, g in ok.groupby("st"):
                if len(g) >= 5:
                    _STATE_MED.setdefault(st, {})[col] = round(float(g[col].median()), 1)


def _ok(d: dict, key: str) -> bool:
    return str(d.get(key + "_status")) in OK


def _v(d: dict, col: str):
    v = d.get(col)
    return None if v is None or pd.isna(v) else float(v)


def has(leaid: str) -> bool:
    d = _DATA.get(leaid)
    return bool(d) and any(_ok(d, k) for k in ("hbdis", "hbiep", "staff", "sped", "alg", "ret", "corp"))


def _f(v: float) -> str:
    return f"{v:,.1f}"


def _n(v) -> str:
    return f"{int(round(float(v))):,}"


def _students(v, es: bool) -> str:
    """"1 student" or "12 students"."""
    k = int(round(float(v)))
    return (f"{k:,} estudiante" if es else f"{k:,} student") if k == 1 else (f"{k:,} estudiantes" if es else f"{k:,} students")


def _fl(v: float, es: bool) -> str:
    """A rate that rounds to 0.0 although the count is not zero reads as "fewer than 0.1"."""
    return ("menos de 0.1" if es else "fewer than 0.1") if v == 0 else _f(v)


def _times(a: float, b: float, es: bool) -> str | None:
    """How often one group is affected compared with another, in everyday words. None when b is 0."""
    if not b:
        return None
    r = a / b
    if 0.9 <= r <= 1.1:
        return "con más o menos la misma frecuencia que" if es else "about as often as"
    if r > 1.1:
        if r < 1.35:
            w = ("con algo más de frecuencia que", "somewhat more often than")
        elif r < 1.75:
            w = ("con aproximadamente una vez y media la frecuencia de", "about one and a half times as often as")
        elif r < 2.5:
            w = ("con aproximadamente el doble de frecuencia que", "about twice as often as")
        elif r < 3.5:
            w = ("con aproximadamente el triple de frecuencia que", "about three times as often as")
        else:
            k = int(round(r))
            w = (f"con aproximadamente {k} veces la frecuencia de", f"about {k} times as often as")
        return w[0] if es else w[1]
    if r >= 0.6:
        return "con algo menos de frecuencia que" if es else "somewhat less often than"
    if r >= 0.4:
        return "con aproximadamente la mitad de frecuencia que" if es else "about half as often as"
    return "con mucha menos frecuencia que" if es else "much less often than"


def _iow(n, a, b, es: bool, subj_es: str, other_es: str, subj_en: str, other_en: str) -> str:
    """The "In other words" sentence comparing two rates; a caution instead when the count is very small."""
    if not n:
        return ""
    if n < 5:
        return (" Con tan pocos casos, uno más o uno menos cambiaría mucho esta cifra." if es
                else " With so few cases, one more or one fewer would change this figure a lot.")
    tw = _times(a, b, es) if (a is not None and b is not None) else None
    if not tw:
        return ""
    return f" Es decir, {subj_es} {tw} {other_es}." if es else f" In other words, {subj_en} {tw} {other_en}."


def _share_words(r: float, es: bool) -> str | None:
    """Algebra I: how often students with IEPs take part compared with their share of the same schools.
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


def _one_in(num, den) -> int:
    """1 in how many, from the unrounded counts; rounded to a plain number."""
    try:
        num, den = float(num), float(den)
    except (TypeError, ValueError):
        return 0
    if not num or not den:
        return 0
    k = den / num
    step = 1 if k < 20 else 5 if k < 100 else 10 if k < 1000 else 100
    return max(1, int(round(k / step) * step))


def _bars(rows: list[tuple[str, float, bool]], fmt=_f) -> str:
    """rows: (label, value, context?). One scale per group, so the two bars of a group can be compared."""
    vals = [v for _, v, _ in rows if v is not None]
    if not vals:
        return ""
    mx = max(max(vals) * 1.15, 1e-9)
    out = []
    for lab, v, ctx in rows:
        if v is None:
            continue
        w = 0 if mx <= 0 else 100 * v / mx
        cls = ' class="acc-ctx"' if ctx else ""
        out.append(f'<li{cls}><span class="hl">{E(lab)}</span><span class="ht">'
                   f'<span style="width:{w:.1f}%"></span></span><span class="hv">{fmt(v)}</span></li>')
    return f'<ul class="hbars acc sup">{"".join(out)}</ul>'


def _part(h3: str, lines: list[str], unit: str, rows: list) -> str:
    if not lines:
        return ""
    # a chart of nothing but zeros says nothing the sentences have not already said
    bars = _bars(rows) if any(r[1] for r in rows) else ""
    fig = (f'<figure class="chart sup-chart" aria-hidden="true"><figcaption>{E(unit)}</figcaption>'
           f'<div class="chart-body">{bars}</div></figure>') if bars else ""
    return f'<h3>{E(h3)}</h3><ul class="plain">{"".join(f"<li>{x}</li>" for x in lines)}</ul>{fig}'


def _med(state: str, col: str):
    return _STATE_MED.get(state, {}).get(col)


def section(leaid: str, lang: str, state: str, st_name: str, base: str) -> str:
    """The whole <section>, or "" when the district has no usable figure."""
    d = _DATA.get(leaid)
    if not d or not has(leaid):
        return ""
    es = lang == "es"
    S = E(st_name)
    partial = (" Algunas escuelas no informaron, así que la cifra del distrito puede estar incompleta." if es
               else " Some schools did not report, so the district's figure may be incomplete.")
    typ = "Distrito típico del estado" if es else "Typical district in the state"
    parts = []

    # 1. Harassment and bullying
    lines, rows = [], []
    if _ok(d, "hbdis"):
        n, rt, m = d["hbdis_n"], _v(d, "hbdis_rate"), _med(state, "hbdis_rate")
        if es:
            s = (f"Las escuelas informaron que <span class=\"fig\">{_n(n)}</span> {'estudiante sufrió' if n == 1 else 'estudiantes sufrieron'} acoso o intimidación por motivo de una discapacidad, "
                 f"o {_fl(rt, es)} por cada 1,000 estudiantes.") if n else ("Las escuelas no informaron <span class=\"fig\">ningún</span> caso de estudiantes que sufrieran "
                 "acoso o intimidación por motivo de una discapacidad.")
            if n and _one_in(n, d.get("hb_enr")):
                s += f" Es decir, aproximadamente 1 de cada {_one_in(n, d.get('hb_enr')):,} estudiantes."
            if m == 0 and not n:
                s += f" Lo mismo ocurre en el distrito típico de {S}."
            elif m == 0:
                s += f" En el distrito típico de {S}, las escuelas no informaron <span class=\"med\">ninguno</span>."
            elif m is not None:
                s += f" En el distrito típico de {S}, la cifra es <span class=\"med\">{_f(m)} por cada 1,000</span>."
        else:
            s = (f"Schools reported <span class=\"fig\">{_n(n)}</span> {'student' if n == 1 else 'students'} harassed or bullied because of a disability, "
                 f"or {_fl(rt, es)} for every 1,000 students.") if n else ("Schools reported <span class=\"fig\">no</span> students harassed or bullied "
                 "because of a disability.")
            if n and _one_in(n, d.get("hb_enr")):
                s += f" In other words, about 1 in every {_one_in(n, d.get('hb_enr')):,} students."
            if m == 0 and not n:
                s += f" The same is true of the typical district in {S}."
            elif m == 0:
                s += f" In the typical district in {S}, schools reported <span class=\"med\">none</span>."
            elif m is not None:
                s += f" In the typical district in {S}, the figure is <span class=\"med\">{_f(m)} per 1,000</span>."
        if d["hbdis_status"] == "ok_partial":
            s += partial
        lines.append(s)
    if _ok(d, "hbiep"):
        a, b = _v(d, "hbiep_rate"), _v(d, "hbnon_rate")
        n = d["hbiep_n"]
        if es:
            s = (f"Hubo <span class=\"fig\">{_fl(a, es)}</span> informes de acoso o intimidación (por sexo, raza o discapacidad) por cada 1,000 estudiantes con IEP" if n else
                 "No hubo <span class=\"fig\">ningún</span> informe de acoso o intimidación (por sexo, raza o discapacidad) contra estudiantes con IEP")
            s += f", frente a {_f(b)} por cada 1,000 estudiantes sin IEP." if b is not None else "."
        else:
            s = (f"There were <span class=\"fig\">{_fl(a, es)}</span> reports of harassment or bullying (because of sex, race or disability) for every 1,000 students with IEPs" if n else
                 "There were <span class=\"fig\">no</span> reports of harassment or bullying (because of sex, race or disability) against students with IEPs")
            s += f", compared with {_f(b)} for every 1,000 students without IEPs." if b is not None else "."
        s += _iow(n, a, b, es, "se informó que los estudiantes con IEP sufrieron acoso", "los demás estudiantes",
                  "students with IEPs were reported as harassed or bullied", "other students")
        lines.append(s)
        c, cn = _v(d, "hbdisc_rate"), _v(d, "hbdiscnon_rate")
        if c is not None:
            n = d["hbdisc_n"]
            if es:
                s = (f"Por otro lado, <span class=\"fig\">{_f(c)}</span> de cada 1,000 estudiantes con IEP recibieron una medida disciplinaria por acosar o intimidar a otros" if n else
                     "Por otro lado, <span class=\"fig\">ningún</span> estudiante con IEP recibió una medida disciplinaria por acosar o intimidar a otros")
                s += f", frente a {_f(cn)} de cada 1,000 estudiantes sin IEP." if cn is not None else "."
            else:
                s = (f"Separately, <span class=\"fig\">{_f(c)}</span> of every 1,000 students with IEPs were disciplined for harassing or bullying others" if n else
                     "Separately, <span class=\"fig\">no</span> students with IEPs were disciplined for harassing or bullying others")
                s += f", compared with {_f(cn)} of every 1,000 students without IEPs." if cn is not None else "."
            s += _iow(n, c, cn, es, "los estudiantes con IEP fueron disciplinados por acoso", "los demás estudiantes",
                      "students with IEPs were disciplined for it", "other students")
            lines.append(s)
        if d["hbiep_status"] == "ok_partial":
            lines[-1] += partial
        rows = [("Con IEP, acosados" if es else "With IEPs, harassed", a, False),
                ("Sin IEP, acosados" if es else "Without IEPs, harassed", b, True),
                ("Con IEP, disciplinados" if es else "With IEPs, disciplined", c, False),
                ("Sin IEP, disciplinados" if es else "Without IEPs, disciplined", cn, True)]
    parts.append(_part("Acoso e intimidación" if es else "Harassment and bullying", lines,
                       "Por cada 1,000 estudiantes de cada grupo, 2023–24" if es else "Per 1,000 students in each group, 2023–24", rows))

    # 2. Support staff
    lines, rows = [], []
    if _ok(d, "staff"):
        rt, m = _v(d, "staff_rate"), _med(state, "staff_rate")
        if es:
            s = (f"Hay <span class=\"fig\">{_f(rt)}</span> consejeros escolares, psicólogos, trabajadores sociales y enfermeros (en equivalentes de tiempo completo) "
                 f"por cada 1,000 estudiantes. Es decir, aproximadamente 1 por cada {_one_in(d['staff_fte'], d.get('staff_enr')):,} estudiantes.") if rt else (
                 "Las escuelas no informaron <span class=\"fig\">ningún</span> consejero escolar, psicólogo, trabajador social ni enfermero.")
            if m is not None:
                s += f" En el distrito típico de {S}, la cifra es <span class=\"med\">{_f(m)} por cada 1,000</span>."
        else:
            s = (f"There are <span class=\"fig\">{_f(rt)}</span> school counselors, psychologists, social workers and nurses (counted as full-time) "
                 f"for every 1,000 students. In other words, about 1 for every {_one_in(d['staff_fte'], d.get('staff_enr')):,} students.") if rt else (
                 "The schools reported <span class=\"fig\">no</span> school counselors, psychologists, social workers or nurses.")
            if m is not None:
                s += f" In the typical district in {S}, the figure is <span class=\"med\">{_f(m)} per 1,000</span>."
        if d["staff_status"] == "ok_partial":
            s += partial
        lines.append(s)
        rows += [("Personal de apoyo, por 1,000" if es else "Support staff per 1,000", rt, False)]
        if m is not None:
            rows.append((typ, m, True))
    if _ok(d, "sped"):
        rt, m = _v(d, "sped_rate"), _med(state, "sped_rate")
        if es:
            s = (f"Hay <span class=\"fig\">{_fl(rt, es)}</span> maestros con certificación completa en educación especial (en equivalentes de tiempo completo) "
                 f"por cada 100 estudiantes con IEP. Es decir, aproximadamente 1 por cada {_one_in(d['sped_fte'], d.get('sped_enr_idea')):,} estudiantes con IEP.") if d.get("sped_fte") else (
                 "Las escuelas no informaron <span class=\"fig\">ningún</span> maestro con certificación completa en educación especial.")
            if m is not None:
                s += f" En el distrito típico de {S}, la cifra es <span class=\"med\">{_f(m)} por cada 100</span>."
        else:
            s = (f"There are <span class=\"fig\">{_fl(rt, es)}</span> teachers fully certified in special education (counted as full-time) "
                 f"for every 100 students with IEPs. In other words, about 1 for every {_one_in(d['sped_fte'], d.get('sped_enr_idea')):,} students with IEPs.") if d.get("sped_fte") else (
                 "The schools reported <span class=\"fig\">no</span> teachers fully certified in special education.")
            if m is not None:
                s += f" In the typical district in {S}, the figure is <span class=\"med\">{_f(m)} per 100</span>."
        if d["sped_status"] == "ok_partial":
            s += partial
        lines.append(s)
        rows += [("Maestros de ed. especial, por 100 con IEP" if es else "Special ed. teachers per 100 with IEPs", rt, False)]
        if m is not None:
            rows.append((typ, m, True))
    # the two staff figures use different units, so each pair is scaled on its own
    if lines:
        h3, unit = ("Personal de apoyo y maestros", "Personal de tiempo completo, 2023–24") if es else ("Support staff and teachers", "Full-time staff, 2023–24")
        figs = "".join(_bars(rows[i:j]) for i, j in _pairs(rows))
        parts.append(f'<h3>{E(h3)}</h3><ul class="plain">{"".join(f"<li>{x}</li>" for x in lines)}</ul>'
                     f'<figure class="chart sup-chart" aria-hidden="true"><figcaption>{E(unit)}</figcaption><div class="chart-body">{figs}</div></figure>')

    # 3. Algebra I in grades 7-8
    if _ok(d, "alg"):
        sh, en, m = _v(d, "alg_share"), _v(d, "alg_enr_share"), _med(state, "alg_share")
        n0 = not d["alg_part_idea"]
        rw = _share_words(sh / en, es) if en else None
        if es:
            s = ("En Álgebra I en 7.º y 8.º grado, <span class=\"fig\">ninguno</span> de los estudiantes tiene un IEP." if n0 else
                 f"En Álgebra I en 7.º y 8.º grado, alrededor de <span class=\"fig\">{_f(sh)}</span> de cada 100 estudiantes tienen un IEP.")
            if en is not None:
                s += f" En las mismas escuelas, {_f(en)} de cada 100 estudiantes tienen un IEP."
                if not n0:
                    s += (" Es decir, los estudiantes con IEP toman Álgebra I temprano más o menos tanto como los demás." if rw is None else
                          f" Es decir, los estudiantes con IEP toman Álgebra I temprano {rw}.")
            if m is not None:
                s += (f" En el distrito típico de {S}, <span class=\"med\">ninguno</span> de los estudiantes de Álgebra I en 7.º y 8.º grado tiene un IEP." if m == 0 else
                      f" En el distrito típico de {S}, alrededor de <span class=\"med\">{_f(m)}</span> de cada 100 estudiantes de Álgebra I en 7.º y 8.º grado tienen un IEP.")
        else:
            s = ("In Algebra I in grades 7 and 8, <span class=\"fig\">none</span> of the students have IEPs." if n0 else
                 f"In Algebra I in grades 7 and 8, about <span class=\"fig\">{_f(sh)}</span> of every 100 students have IEPs.")
            if en is not None:
                s += f" At the same schools, {_f(en)} of every 100 students have IEPs."
                if not n0:
                    s += (" In other words, students with IEPs take Algebra I early about as often as other students." if rw is None else
                          f" In other words, students with IEPs take Algebra I early {rw}.")
            if m is not None:
                s += (f" In the typical district in {S}, <span class=\"med\">none</span> of the Algebra I students in grades 7 and 8 have IEPs." if m == 0 else
                      f" In the typical district in {S}, about <span class=\"med\">{_f(m)}</span> of every 100 Algebra I students in grades 7 and 8 have IEPs.")
        if d["alg_status"] == "ok_partial":
            s += partial
        parts.append(_part("Álgebra I en 7.º y 8.º grado" if es else "Algebra I in grades 7 and 8", [s],
                           "Estudiantes con IEP por cada 100 estudiantes, 2023–24" if es else "Students with IEPs per 100 students, 2023–24",
                           [("En Álgebra I, 7.º–8.º" if es else "In Algebra I, grades 7–8", sh, False),
                            ("Todos, mismas escuelas" if es else "All students, same schools", en, True)]))

    # 4. Held back a grade, and corporal punishment
    lines, rows = [], []
    for key, non in (("ret", "retnon"), ("corp", "corpnon")):
        if not _ok(d, key):
            continue
        a, b, m, n = _v(d, key + "_rate"), _v(d, non + "_rate"), _med(state, key + "_rate"), d[key + "_n"]
        other_en = "students without IEPs" if key == "ret" else "students without disabilities"
        other_es = "estudiantes sin IEP" if key == "ret" else "estudiantes sin discapacidades"
        if key == "ret":
            if es:
                s = (f"{'Alrededor de' if a else 'Menos de'} <span class=\"fig\">{_f(a) if a else '0.1'}</span> de cada 100 estudiantes con IEP repitieron el grado ({_students(n, es)})" if n else
                     "<span class=\"fig\">Ningún</span> estudiante con IEP repitió el grado")
                verb = "repitieron el grado"
            else:
                s = (f"{'About' if a else 'Fewer than'} <span class=\"fig\">{_f(a) if a else '0.1'}</span> of every 100 students with IEPs were held back a grade ({_students(n, es)})" if n else
                     "<span class=\"fig\">No</span> students with IEPs were held back a grade")
                verb = "were held back"
        else:
            if es:
                s = (f"Este distrito informó que usa el castigo corporal (golpes con una paleta u otro castigo físico): <span class=\"fig\">{_fl(a, es)}</span> de cada 100 estudiantes con IEP lo recibieron ({_students(n, es)})" if n else
                     "Algunas escuelas del distrito informan que usan el castigo corporal, pero <span class=\"fig\">ningún</span> estudiante con IEP lo recibió")
                verb = "recibieron castigo corporal"
            else:
                s = (f"This district reported using corporal punishment (paddling or other physical punishment): <span class=\"fig\">{_fl(a, es)}</span> of every 100 students with IEPs received it ({_students(n, es)})" if n else
                     "Some schools in this district report using corporal punishment, but <span class=\"fig\">no</span> students with IEPs received it")
                verb = "received it"
        if b is not None:
            s += f", frente a {_f(b)} de cada 100 {other_es}." if es else f", compared with {_f(b)} of every 100 {other_en}."
        else:
            s += "."
        s += _iow(n, a, b, es, f"los estudiantes con IEP {verb}", f"los {other_es}", f"students with IEPs {verb}", other_en)
        if m == 0 and key == "ret":
            s += (f" En el distrito típico de {S}, <span class=\"med\">ningún</span> estudiante con IEP repitió el grado." if es else
                  f" In the typical district in {S}, <span class=\"med\">no</span> students with IEPs were held back.")
        elif m is not None and key == "ret":
            s += (f" En el distrito típico de {S}, la cifra para los estudiantes con IEP es de <span class=\"med\">{_f(m)} de cada 100</span>." if es else
                  f" In the typical district in {S}, the figure for students with IEPs is <span class=\"med\">{_f(m)} of every 100</span>.")
        elif m is not None:
            # the state's figure covers only districts that report using corporal punishment
            s += (f" Entre los distritos de {S} que informan usar el castigo corporal, la cifra típica para los estudiantes con IEP es de <span class=\"med\">{_f(m)} de cada 100</span>." if es else
                  f" Among districts in {S} that report using corporal punishment, the typical figure for students with IEPs is <span class=\"med\">{_f(m)} of every 100</span>.")
        if d[key + "_status"] == "ok_partial":
            s += partial
        if key == "corp" and str(d.get("corp_check")) in ("True", "true", "1", "1.0"):
            s += (" Muy pocos distritos de este estado informan que usan el castigo corporal, así que este informe podría ser un error. Consulte con el distrito." if es else
                  " Very few districts in this state report using corporal punishment, so this report may be an error. Please check with the district.")
        lines.append(s)
        if key == "ret":
            rows += [("Con IEP, repitieron" if es else "With IEPs, held back", a, False),
                     ("Sin IEP" if es else "Without IEPs", b, True)]
        else:
            rows += [("Con IEP, castigo corporal" if es else "With IEPs, corporal punishment", a, False),
                     ("Sin discapacidades" if es else "Without disabilities", b, True)]
    h3 = ("Repetir el grado y castigo corporal" if es else "Held back a grade, and corporal punishment") if _ok(d, "corp") else \
         ("Repetir el grado" if es else "Held back a grade")
    parts.append(_part(h3, lines, "Por cada 100 estudiantes de cada grupo, 2023–24" if es else "Per 100 students in each group, 2023–24", rows))

    body = "".join(p for p in parts if p)
    if not body:
        return ""
    sid = "s-sup"
    if es:
        h2 = "Seguridad, apoyo y avance escolar"
        intro = ("<p>Año escolar 2023–24, según lo que las escuelas informaron al gobierno federal. Cuando es posible, cada cifra se compara con los demás estudiantes "
                 "y con el distrito típico del estado. No se muestra una cifra si el grupo tiene menos de 10 estudiantes.</p>")
        note = ("<p class=\"note\">Qué no muestran estas cifras: cuentan lo que las escuelas informaron, y no todos los casos de acoso se informan, así que una cifra baja "
                "no prueba que no haya acoso. Un estudiante acosado por dos motivos se cuenta dos veces, y lo mismo pasa con un estudiante disciplinado por dos tipos de acoso. Las cifras de personal no dicen cuánto tiempo pasa cada persona con "
                "estudiantes con IEP, y un maestro certificado en educación especial puede enseñar otra materia. No hay datos de inscripción por grado, así que Álgebra I "
                "se compara con todos los estudiantes de las mismas escuelas. Los «estudiantes sin IEP» incluyen a quienes solo tienen un plan 504. "
                "Si le preocupa la seguridad o el progreso de su hijo o hija, puede pedir una reunión del equipo del IEP.</p>")
        src = (f'<p class="source">Fuente: Civil Rights Data Collection (Colección de Datos de Derechos Civiles), 2023–24, sumada de todas las escuelas del distrito. '
               f'<a href="{base}acerca-de-los-datos/">Sobre los datos</a></p>')
    else:
        h2 = "Safety, support and staying on track"
        intro = ("<p>School year 2023–24, as schools reported to the federal government. Where possible, each figure is compared with other "
                 "students and with the typical district in the state. A figure is not shown when a group has fewer than 10 students.</p>")
        note = ("<p class=\"note\">What these figures cannot show: they count what schools reported, and not all harassment is reported, so a low figure "
                "does not prove there is none. A student harassed for two reasons is counted twice; so is a student disciplined for two kinds of harassment. Staff figures do not say how much time each person spends "
                "with students with IEPs, and a teacher certified in special education may teach another subject. The data have no enrollment by grade, so Algebra I "
                "is compared with all students at the same schools. “Students without IEPs” includes students with only a 504 plan. "
                "If you are worried about your child’s safety or progress, you can ask for an IEP team meeting.</p>")
        src = (f'<p class="source">Source: Civil Rights Data Collection, 2023–24, summed over all of the district’s schools. '
               f'<a href="{base}methods/#sources">About the sources</a></p>')
    fb = (f'<a href="{base}#words-h">Qué significan estas palabras</a>' if es else f'<a href="{base}methods/#words">What these words mean</a>')
    terms = f'<div class="explainers" data-terms="harassment support_staff algebra8 retention"><p class="terms-fallback">{fb}</p></div>'
    # "no X, compared with 0.0 of every 100 Y" reads better as "no X, and the same is true of Y" (only after a "no"/"ningún" figure);
    # any other 0.0 comparison may be a small count rounded down, so it reads "fewer than 0.1"
    body = re.sub(r"(<span class=\"fig\">(?:[Nn]o|[Nn]ingún)</span>[^<]*?), compared with 0\.0 (?:for|of) every [\d,]+ (students without [a-zA-Z ]+)\.", r"\1, and the same is true of \2.", body)
    body = re.sub(r"(<span class=\"fig\">(?:[Nn]o|[Nn]ingún)</span>[^<]*?), frente a 0\.0 (?:por|de) cada [\d,]+ (estudiantes sin [a-zA-Záéíóúñ ]+)\.", r"\1, y lo mismo ocurre con los \2.", body)
    body = body.replace(", compared with 0.0 ", ", compared with fewer than 0.1 ").replace(", frente a 0.0 ", ", frente a menos de 0.1 ")
    return f'<section aria-labelledby="{sid}" class="sup-sec"><h2 id="{sid}">{E(h2)}</h2>{intro}{body}{terms}{note}{src}</section>'


def _pairs(rows: list) -> list[tuple[int, int]]:
    """Split staff rows into groups that each start with a district (non-context) row."""
    starts = [i for i, r in enumerate(rows) if not r[2]] + [len(rows)]
    return list(zip(starts[:-1], starts[1:]))


def faq(leaid: str, lang: str, name: str) -> tuple[str, str] | None:
    """One question and answer for the page's common questions and its FAQ structured data."""
    d = _DATA.get(leaid)
    if not d:
        return None
    es = lang == "es"
    if _ok(d, "hbiep") and _v(d, "hbnon_rate") and d["hbiep_n"] >= 5:
        a, b = _v(d, "hbiep_rate"), _v(d, "hbnon_rate")
        tw = _times(a, b, es)
        if es:
            return (f"¿Con qué frecuencia sufren acoso los estudiantes con IEP en {name}?",
                    f"En 2023–24, en {name} hubo {_f(a)} informes de acoso o intimidación (por sexo, raza o discapacidad) por cada 1,000 estudiantes con IEP, "
                    f"frente a {_f(b)} por cada 1,000 estudiantes sin IEP. Es decir, se informó que los estudiantes con IEP sufrieron acoso {tw} los demás estudiantes.")
        return (f"How often are students with IEPs harassed or bullied in {name}?",
                f"In 2023–24, {name} had {_f(a)} reports of harassment or bullying (because of sex, race or disability) for every 1,000 students with IEPs, "
                f"compared with {_f(b)} for every 1,000 students without IEPs. In other words, students with IEPs were reported as harassed or bullied {tw} other students.")
    if _ok(d, "ret") and _v(d, "retnon_rate") is not None:
        a, b = _v(d, "ret_rate"), _v(d, "retnon_rate")
        tw = _times(a, b, es) if d["ret_n"] >= 5 else None
        if es:
            t = f" Es decir, repitieron el grado {tw} los demás." if tw else ""
            lead = (f"{_fl(a, es)} de cada 100 estudiantes con IEP en {name} repitieron el grado" if d["ret_n"] else
                    f"ningún estudiante con IEP en {name} repitió el grado")
            comp = (", y lo mismo ocurre con los estudiantes sin IEP" if not d["ret_n"] and not b else
                    f", frente a {_fl(b, es)} de cada 100 estudiantes sin IEP")
            return (f"¿Cuántos estudiantes con IEP repiten el grado en {name}?", f"En 2023–24, {lead}{comp}.{t}")
        t = f" In other words, they were held back {tw} other students." if tw else ""
        lead = (f"{_fl(a, es)} of every 100 students with IEPs in {name} were held back a grade" if d["ret_n"] else
                f"no students with IEPs in {name} were held back a grade")
        comp = (", and the same is true of students without IEPs" if not d["ret_n"] and not b else
                f", compared with {_fl(b, es)} of every 100 students without IEPs")
        return (f"How many students with IEPs are held back a grade in {name}?", f"In 2023–24, {lead}{comp}.{t}")
    if _ok(d, "staff"):
        rt = _v(d, "staff_rate")
        if es:
            return (f"¿Cuántos consejeros, psicólogos, trabajadores sociales y enfermeros escolares hay en {name}?",
                    f"En 2023–24, {name} tenía {_f(rt)} consejeros escolares, psicólogos, trabajadores sociales y enfermeros (en equivalentes de tiempo completo) por cada 1,000 estudiantes." if rt else
                    f"En 2023–24, las escuelas de {name} no informaron ningún consejero escolar, psicólogo, trabajador social ni enfermero.")
        return (f"How many school counselors, psychologists, social workers and nurses does {name} have?",
                f"In 2023–24, {name} had {_f(rt)} school counselors, psychologists, social workers and nurses (counted as full-time) for every 1,000 students." if rt else
                f"In 2023–24, the schools in {name} reported no school counselors, psychologists, social workers or nurses.")
    return None
