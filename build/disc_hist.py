"""Restraint, seclusion and referrals to law enforcement over time for students with IEPs, and earlier years of the
out-of-school suspension line, for the Discipline and safety section of district pages (English and Spanish).

Reads build/history/district_disc_hist.json.gz (made by history/build_disc_hist.py from the Civil Rights Data
Collection, 2009-10 to 2021-22) and adds 2023-24 from the atlas's own civil rights counts.
- A year is not shown when fewer than 10 students with IEPs were counted in the district that year.
- Counts of students are always shown. A figure per 100 students with IEPs is added only when the district had at
  least 100 students with IEPs that year, so one or two students do not swing it.
- The year-by-year numbers go in the state's shared file (data/st/<state>.json, key "dh"), which the browser caches,
  and the table is built in the browser; the sentences are in the page itself.
"""
from __future__ import annotations

import gzip
import html
import json
from pathlib import Path

E = html.escape
DATA: dict = {}
LAST: list = []     # rows of the district page just built, reused by the Spanish page
MIN_GROUP = 10      # fewer students with IEPs than this: the year is not shown
RATE_GROUP = 100    # at least this many students with IEPs: a figure per 100 is shown beside the count
# index in the history file: e, o, rp, rm, sc, rf, en, on, et
IX = {"e": 0, "o": 1, "rp": 2, "rm": 3, "sc": 4, "rf": 5, "en": 6, "on": 7}
MEASURES = [("rp", "Physical restraint", "Restricción física", "rs_phys_idea", "restraint_physical_idea"),
            ("rm", "Mechanical restraint", "Restricción mecánica", "rs_mech_idea", "restraint_mechanical_idea"),
            ("sc", "Seclusion", "Aislamiento", "rs_secl_idea", "seclusion_idea"),
            ("rf", "Referral to law enforcement", "Remisión a la policía", "ref_idea", "referral_idea")]


VERB = {"rp": ("physically restrained", "sujetados físicamente"), "rm": ("mechanically restrained", "sujetados con medios mecánicos"),
        "sc": ("secluded", "puestos en aislamiento"), "rf": ("referred to law enforcement", "remitidos a la policía")}


def load() -> int:
    p = Path(__file__).resolve().parent / "history" / "district_disc_hist.json.gz"
    if p.exists():
        DATA.update(json.loads(gzip.open(p).read()))
    return len(DATA)


def sy(y: int) -> str:
    return f"{y}–{str(y + 1)[-2:]}"


def _n(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return None if x != x or x < 0 else int(round(x))


def oos_early(leaid: str) -> tuple[dict, dict]:
    """Out-of-school suspension per 100 for 2009-10 and 2011-12 (students with IEPs; students without disabilities),
    to put in front of the existing line, which starts in 2013-14."""
    d, n = {}, {}
    for y, row in (DATA.get(leaid) or {}).items():
        if int(y) >= 2013:
            continue
        e, o, en, on = row[IX["e"]], row[IX["o"]], row[IX["en"]], row[IX["on"]]
        if e is not None and e >= MIN_GROUP and o is not None and o <= e:
            d[y] = round(100 * o / e, 1)
        if en is not None and en >= MIN_GROUP and on is not None and on <= en:
            n[y] = round(100 * on / en, 1)
    return d, n


def rows(leaid: str, r=None, dr=None) -> list:
    """[[fall year, students with IEPs, physical, mechanical, seclusion, referral], ...]: shown years only, counts or None."""
    out = []
    for y, row in sorted((DATA.get(leaid) or {}).items(), key=lambda kv: int(kv[0])):
        e = row[IX["e"]]
        if e is None or e < MIN_GROUP:
            continue
        out.append([int(y), e] + [row[IX[k]] if row[IX[k]] is None or row[IX[k]] <= e else None for k, *_ in MEASURES])
    if dr is not None and str(dr.get("cr|enr_idea_status", "")) == "ok":
        e = _n(dr.get("cr|enr_idea"))
        if e is not None and e >= MIN_GROUP:
            cur = []
            for k, _, _, col, meas in MEASURES:
                ok = str(dr.get(f"cr|{col}_status", "")) == "ok" and (r is None or str(getattr(r, meas + "_status", "ok")) == "ok")
                c = _n(dr.get(f"cr|{col}")) if ok else None
                cur.append(c if c is not None and c <= e else None)
            if any(c is not None for c in cur):
                out.append([2023, e] + cur)
    # a measure needs a count in at least two shown years to say anything over time
    if sum(1 for x in out if any(c is not None for c in x[2:])) < 2:
        return []
    return out


def _cnt(c: int, es: bool) -> str:
    if es:
        return "1 estudiante" if c == 1 else f"{c:,} estudiantes"
    return "1 student" if c == 1 else f"{c:,} students"


def _way(a: float, b: float, floor: float) -> str:
    """Up, down, or about the same: a change within the floor (2 students, or 0.1 per 100) or 10% counts as the same."""
    if abs(a - b) <= max(floor, 0.1 * max(a, b)):
        return "same"
    return "up" if b > a else "down"


def _by_way(ways: list) -> list:
    """Measures grouped by direction, in the order they first appear."""
    out: dict = {}
    for lab, w, *_ in ways:
        out.setdefault(w, []).append(lab)
    return list(out.items())


def _join(xs: list, word: str) -> str:
    if len(xs) == 1:
        return xs[0]
    if len(xs) == 2:
        return f"{xs[0]} {word} {xs[1]}"
    return ", ".join(xs[:-1]) + (f", {word} " if word == "and" else f" {word} ") + xs[-1]


def block(leaid: str, lang: str, rs: list) -> str:
    """Heading, one plain line per measure, an "In other words" line, notes on the years shown, and the table slot."""
    if not rs:
        return ""
    es = lang == "es"
    lines, ways = [], []
    for i, (k, en_l, es_l, *_ ) in enumerate(MEASURES):
        pts = [(x[0], x[1], x[2 + i]) for x in rs if x[2 + i] is not None]
        if len(pts) < 2:
            continue
        lab = es_l if es else en_l
        if all(c == 0 for _, _, c in pts):
            lines.append(f"{lab}: ninguno informado en los años que se muestran." if es else f"{lab}: none reported in any year shown.")
            continue
        (ya, ea, ca), (yb, eb, cb) = pts[0], pts[-1]
        ym, _, cm = max(pts, key=lambda p: (p[2], p[0]))
        if ca == 0 and cb == 0:
            s = (f"{lab}: ninguno informado en {sy(ya)} ni en {sy(yb)}; la cifra más alta fue {_cnt(cm, True)} en {sy(ym)}" if es else
                 f"{lab}: none reported in {sy(ya)} or {sy(yb)}; the most in one year was {cm:,} in {sy(ym)}")
        else:
            s = (f"{lab}: {_cnt(ca, True)} con IEP en {sy(ya)} y {cb:,} en {sy(yb)}" if es else
                 f"{lab}: {_cnt(ca, False)} with IEPs in {sy(ya)} and {cb:,} in {sy(yb)}")
            if ea >= RATE_GROUP and eb >= RATE_GROUP:
                s += (f", o {100 * ca / ea:.1f} y {100 * cb / eb:.1f} de cada 100 estudiantes con IEP" if es
                      else f", or {100 * ca / ea:.1f} and {100 * cb / eb:.1f} of every 100 students with IEPs")
            if cm > max(ca, cb):
                s += f"; la cifra más alta fue {cm:,} en {sy(ym)}" if es else f"; the most in one year was {cm:,} in {sy(ym)}"
        lines.append(s + ".")
        rate = ea >= RATE_GROUP and eb >= RATE_GROUP
        way = _way(100 * ca / ea, 100 * cb / eb, 0.1) if rate else _way(ca, cb, 2)
        ways.append((VERB[k][1 if es else 0], way, ya, yb, rate))
    if not lines:
        return ""
    other = ""
    if ways:
        ya, yb = min(w[2] for w in ways), max(w[3] for w in ways)
        same_span = all(w[2] == ya and w[3] == yb for w in ways)
        rate = all(w[4] for w in ways)
        span = (f"comparando {sy(ya)} con {sy(yb)}" if same_span else "comparando el primer y el último año con cifra") if es else \
               (f"comparing {sy(ya)} with {sy(yb)}" if same_span else "comparing the first and last years with a figure")
        if es:
            word = ({"up": "una proporción mayor de estudiantes con IEP fueron", "down": "una proporción menor de estudiantes con IEP fueron", "same": "casi la misma proporción de estudiantes con IEP fueron"} if rate else
                    {"up": "más estudiantes con IEP fueron", "down": "menos estudiantes con IEP fueron", "same": "casi el mismo número de estudiantes con IEP fueron"})
            other = f"Es decir, {span}, " + _join([f"{word[w]} {_join(vs, 'y')}" for w, vs in _by_way(ways)], "y") + "."
        else:
            word = ({"up": "a larger share of students with IEPs were", "down": "a smaller share of students with IEPs were", "same": "about the same share of students with IEPs were"} if rate else
                    {"up": "more students with IEPs were", "down": "fewer students with IEPs were", "same": "about the same number of students with IEPs were"})
            other = f"In other words, {span}, " + _join([f"{word[w]} {_join(vs, 'and')}" for w, vs in _by_way(ways)], "and") + "."
        if not rate:
            other += " En un distrito pequeño, estas cifras pueden cambiar mucho de un año a otro." if es else " In a small district these counts can change a lot from one year to the next."
    years = {x[0] for x in rs}
    notes = []
    if 2009 in years:
        notes.append("2009–10: la recopilación incluyó una muestra de unos 7,000 distritos, no todos; este distrito estaba en la muestra. "
                     "El archivo público redondeó las cifras de cada escuela a múltiplos de 5, así que los números pequeños son aproximados. "
                     "Desde 2011–12, la recopilación cubre todos los distritos escolares públicos." if es else
                     "2009–10: the collection covered a sample of about 7,000 districts, not all of them; this district was in the sample. "
                     "The public file rounded each school's counts to multiples of 5, so small numbers are approximate. "
                     "From 2011–12 on, the collection covers every public school district.")
    if 2011 in years:
        notes.append("2011–12: para proteger la privacidad, el archivo público muestra como 2 las cifras de 1 a 3 estudiantes en una escuela, así que los números pequeños son aproximados." if es else
                     "2011–12: to protect privacy, the public file shows a school's counts of 1 to 3 students as 2, so small numbers are approximate.")
    if 2020 in years:
        notes.append("2020–21: año de la pandemia, con mucho aprendizaje a distancia; menos estudiantes estaban en los edificios escolares." if es else
                     "2020–21: a pandemic year with much remote learning, so fewer students were in school buildings.")
    head = "Restricción, aislamiento y remisiones a la policía a lo largo del tiempo" if es else "Restraint, seclusion, and police referrals over time"
    intro = ("Número de estudiantes con IEP (no de incidentes) en cada año de la recopilación de derechos civiles. "
             "No se muestra un año con menos de 10 estudiantes con IEP." if es else
             "Number of students with IEPs (not incidents) in each year of the civil rights collection. "
             "A year with fewer than 10 students with IEPs is not shown.")
    cap = ("Restricción, aislamiento y remisiones a la policía: estudiantes con IEP, por año" if es else
           "Restraint, seclusion, and police referrals: students with IEPs, by year")
    return (f'<h3 class="ot-h">{E(head)}</h3><p class="hint">{E(intro)}</p>'
            f'<ul class="plain">{"".join(f"<li>{E(x)}</li>" for x in lines)}</ul>'
            + (f'<p class="ot-words">{E(other)}</p>' if other else "")
            + f'<div class="jt-dh" data-cap="{E(cap)}"></div>'
            + (f'<ul class="ot-notes">{"".join(f"<li>{E(x)}</li>" for x in notes)}</ul>' if notes else ""))


def download_lines() -> list[str]:
    """Rows for the trends download (leaid,measure,year,value): earlier suspension years and the counts behind the table."""
    if not DATA:
        load()
    names = {"e": "crdc_students_with_ieps_count", "rp": "physical_restraint_students_with_ieps_count", "rm": "mechanical_restraint_students_with_ieps_count",
             "sc": "seclusion_students_with_ieps_count", "rf": "referral_to_law_enforcement_students_with_ieps_count"}
    out = []
    for lid in sorted(DATA):
        d, n = oos_early(lid)
        for y in sorted(d):
            out.append(f"{lid},out_of_school_suspension_students_with_ieps_per_100,{y},{d[y]}")
        for y in sorted(n):
            out.append(f"{lid},out_of_school_suspension_students_without_disabilities_per_100,{y},{n[y]}")
        for x in rows(lid):
            for k, v in zip(("e", "rp", "rm", "sc", "rf"), x[1:]):
                if v is not None:
                    out.append(f"{lid},{names[k]},{x[0]},{v}")
    return out
