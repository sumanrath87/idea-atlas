"""Significant disproportionality over time, for district pages (inside the CEIS section) and the History page.
English and Spanish.

Reads build/history/ceis_hist.json.gz (made by history/build_ceis_hist.py from the yearly federal MOE/CEIS files in
research/data). When the file is missing, every function returns "" and the pages are unchanged.

Accessibility: everything is server-rendered HTML that needs no script. Every picture (the year strip on district pages,
the charts on the History page) is hidden from screen readers (aria-hidden, focusable=false), and everything it shows is
also given in sentences and in a table with a caption and row and column headers. A screen reader user hears the
sentences first, then can move into the table; nothing depends on color, and the year strip also uses shape (filled,
outlined, striped, dashed).
"""
from __future__ import annotations

import gzip
import html
import json
from pathlib import Path

E = html.escape
P = Path(__file__).resolve().parent / "history" / "ceis_hist.json.gz"
H: dict = {}
REASONS = [(1, "identification of children for special education", "identificación de niños para educación especial"),
           (2, "identification in a particular disability category", "identificación en una categoría de discapacidad"),
           (4, "placement in a particular setting", "ubicación en un ambiente en particular"),
           (8, "discipline", "disciplina")]
RULE_YEAR = 2018      # 2018-19: compliance date of the 2016 rule (July 1, 2018); a federal delay was set aside by a court in March 2019
FIRST_REASON_YEAR = 2012   # the federal files give the areas of the finding from 2012-13 on

SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#6250d6"]


def load() -> int:
    if not H and P.exists():
        H.update(json.loads(gzip.open(P).read()))
    return len(H.get("d", {}))


def sy(y: int) -> str:
    return f"{y}–{str(y + 1)[-2:]}"


def _join(xs: list[str], es: bool) -> str:
    if len(xs) <= 1:
        return "".join(xs)
    return ", ".join(xs[:-1]) + (" y " if es else (" and " if len(xs) == 2 else ", and ")) + xs[-1]


def _years(leaid: str) -> list[tuple[int, str]]:
    s = H.get("d", {}).get(leaid, "")
    return list(zip(H.get("years", []), s))


def _runs(req: list[int], gaps: list[int]) -> int:
    """Longest run of consecutive school years identified (a year with no federal file does not break a run)."""
    best = cur = 0
    prev = None
    for y in req:
        cur = cur + 1 if prev is not None and all(z in gaps for z in range(prev + 1, y)) else 1
        best, prev = max(best, cur), y
    return best


def _strip(cells: list[tuple[int, str]], es: bool) -> str:
    """A row of squares, one per school year. Hidden from screen readers: the table below says the same."""
    w, s, gap, top = 34, 26, 6, 4
    W = len(cells) * w
    out = [f'<svg class="sd-strip" viewBox="0 0 {W} 52" width="{W}" height="52" aria-hidden="true" focusable="false">',
           f'<defs><pattern id="sd-hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
           f'<line x1="0" y1="0" x2="0" y2="5" class="sd-hl"/></pattern></defs>']
    for i, (y, kind) in enumerate(cells):
        x = i * w + gap / 2
        if kind == "yes":
            out.append(f'<rect x="{x}" y="{top}" width="{s}" height="{s}" rx="4" class="sd-yes"/>')
        elif kind == "no":
            out.append(f'<rect x="{x + .75}" y="{top + .75}" width="{s - 1.5}" height="{s - 1.5}" rx="4" class="sd-no"/>')
        elif kind == "none":
            out.append(f'<rect x="{x + .75}" y="{top + .75}" width="{s - 1.5}" height="{s - 1.5}" rx="4" fill="url(#sd-hatch)" class="sd-none"/>')
        else:   # no federal file
            out.append(f'<rect x="{x + .75}" y="{top + .75}" width="{s - 1.5}" height="{s - 1.5}" rx="4" class="sd-gap"/>')
        if y == RULE_YEAR:
            out.append(f'<line x1="{x - gap / 2 - .5}" x2="{x - gap / 2 - .5}" y1="0" y2="{top + s + 4}" class="sd-rule"/>')
        out.append(f'<text x="{x + s / 2}" y="{top + s + 16}" text-anchor="middle" class="ax">{"’" + str(y)[-2:]}</text>')
    out.append("</svg>")
    key = ([("yes", "Tuvo que reservar el 15%"), ("no", "No"), ("none", "Sin respuesta o no está en el archivo"), ("gap", "No hay archivo federal"), ("rule", "Regla de 2016")] if es else
           [("yes", "Required to set aside 15%"), ("no", "Not required"), ("none", "No answer, or not in the file"), ("gap", "No federal file"), ("rule", "2016 rule")])
    k = "".join(f'<li><span class="sd-k sd-k-{c}"></span>{E(t)}</li>' for c, t in key)
    cap = "Cada cuadro es un año escolar, empezando en el otoño del año indicado." if es else "Each square is one school year, starting in the fall of the year shown."
    return f'<div class="sd-vis" aria-hidden="true"><div class="sd-scroll">{"".join(out)}</div><ul class="sd-key">{k}</ul><p class="sd-cap">{E(cap)}</p></div>'


def district_block(leaid: str, lang: str) -> str:
    """Heading, plain sentences, a year strip (hidden from screen readers) and a table of every school year from the first
    to the last federal file. Shown only when the district has a yes or no in at least two years."""
    if not load():
        return ""
    es = lang == "es"
    ys = _years(leaid)
    gaps = H.get("gaps", [])
    answered = [(y, c) for y, c in ys if c not in ".-"]
    if len(answered) < 2:
        return ""
    req = [y for y, c in answered if c != "0"]
    n = len(answered)
    says = []
    if req:
        says.append(f"El estado identificó a este distrito en {len(req)} de los {n} años escolares con una respuesta en los archivos federales: {_join([sy(y) for y in req], True)}." if es else
                    f"The state identified this district in {len(req)} of the {n} school years with an answer in the federal files: {_join([sy(y) for y in req], False)}.")
        run = _runs(req, gaps)
        if run >= 2:
            says.append(f"La racha más larga fue de {run} años seguidos." if es else f"The longest stretch was {run} years in a row.")
    else:
        says.append(f"El estado no identificó a este distrito en ninguno de los {n} años escolares con una respuesta en los archivos federales, de {sy(answered[0][0])} a {sy(answered[-1][0])}." if es else
                    f"The state did not identify this district in any of the {n} school years with an answer in the federal files, {sy(answered[0][0])} to {sy(answered[-1][0])}.")
    before = [(y, c) for y, c in answered if y < RULE_YEAR]
    after = [(y, c) for y, c in answered if y >= RULE_YEAR]
    if before and after and req:
        rb, ra = sum(c != "0" for _, c in before), sum(c != "0" for _, c in after)
        says.append(f"Antes de la regla federal de 2016 (hasta {sy(RULE_YEAR - 1)}): identificado en {rb} de {len(before)} años. "
                    f"Desde {sy(RULE_YEAR)}: identificado en {ra} de {len(after)} años." if es else
                    f"Before the 2016 federal rule (through {sy(RULE_YEAR - 1)}): identified in {rb} of {len(before)} years. "
                    f"From {sy(RULE_YEAR)} on: identified in {ra} of {len(after)} years.")
    head = ["Año escolar", "¿Tuvo que reservar el 15%?", "Áreas de la determinación"] if es else ["School year", "Required to set aside 15%?", "Areas of the finding"]
    trs, cells = [], []
    code = dict(ys)
    for y in range(H["years"][0], H["years"][-1] + 1):
        c = code.get(y)
        if y in gaps:
            a, b, k = ("No hay archivo federal de este año", "", "gap") if es else ("No federal file for this year", "", "gap")
        elif c is None or c == ".":
            a, b, k = ("El distrito no está en el archivo", "", "none") if es else ("District not in the file", "", "none")
        elif c == "-":
            a, b, k = ("Sin respuesta en el archivo", "", "none") if es else ("No answer in the file", "", "none")
        elif c == "0":
            a, b, k = "No", "", "no"
        else:
            bits = ord(c) - ord("a")
            a, k = ("Sí" if es else "Yes"), "yes"
            if y < FIRST_REASON_YEAR:
                b = "El archivo de este año no da las áreas" if es else "This year's file does not give the areas"
            else:
                b = _join([(r[2] if es else r[1]) for r in REASONS if bits & r[0]], es) or ("No se indica" if es else "Not given")
                b = b[0].upper() + b[1:]
        cells.append((y, k))
        trs.append(f'<tr><th scope="row">{sy(y)}</th><td>{E(a)}</td><td>{E(b)}</td></tr>')
    tid = f"ceis-hist-{leaid}"
    cap = ("Desproporción significativa, por año escolar" if es else "Significant disproportionality findings, by school year")
    th = "".join(f'<th scope="col">{E(x)}</th>' for x in head)
    notes = [("Desde 2018–19, todos los estados tuvieron que usar el mismo método básico que fija una regla federal de 2016, aunque cada estado sigue fijando sus propios límites. "
              "Las determinaciones de antes y después de ese cambio no se pueden comparar del todo." if es else
              "From 2018–19 on, every state had to use the same basic method set by a 2016 federal rule, though each state still sets its own limits. "
              "Findings before and after that change cannot be compared exactly."),
             ("Los archivos federales dan las áreas de la determinación desde 2012–13." if es else "The federal files give the areas of the finding from 2012–13 on.")]
    if gaps:
        g = _join([sy(y) for y in gaps], es)
        notes.append(f"No hay archivo federal público de {g}." if es else f"There is no public federal file for {g}.")
    h3 = "A lo largo del tiempo" if es else "Over time"
    return (f'<h3 class="ot-h">{h3}</h3><ul class="plain">{"".join(f"<li>{E(x)}</li>" for x in says)}</ul>'
            f'{_strip(cells, es)}'
            f'<div class="table-wrap" role="region" tabindex="0" aria-labelledby="{tid}"><table class="profile">'
            f'<caption id="{tid}">{E(cap)}</caption><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'
            f'<ul class="ot-notes">{"".join(f"<li>{E(x)}</li>" for x in notes)}</ul>')


def _mean(xs):
    return sum(xs) / len(xs) if xs else 0


def national_section(lang: str, line_chart, table, numbers, accent: str, key=None) -> str:
    """History page section: what the rule changed, key points, a chart of the rate, a chart by area of the finding,
    and the full table."""
    if not load():
        return ""
    es = lang == "es"
    nat = {int(k): v for k, v in H["national"].items()}
    ys = sorted(nat)
    per100 = {y: 100 * nat[y]["required"] / nat[y]["answered"] for y in ys if nat[y]["answered"]}
    a, b = ys[0], ys[-1]
    pre = [y for y in ys if y < RULE_YEAR]
    post = [y for y in ys if y >= RULE_YEAR + 1]          # from the second year under the rule
    peak = max(ys, key=lambda y: per100[y])
    pre_rate, pre_st = _mean([per100[y] for y in pre]), (min(nat[y]["states_required"] for y in pre), max(nat[y]["states_required"] for y in pre))
    post_st = (min(nat[y]["states_required"] for y in post), max(nat[y]["states_required"] for y in post))
    ry = [y for y in ys if y >= FIRST_REASON_YEAR]
    ratio = per100[peak] / pre_rate
    times_en = "twice" if ratio < 2.5 else f"{ratio:.0f} times"
    times_es = "más del doble" if ratio < 2.5 else f"unas {ratio:.0f} veces más"
    lab = "Distritos que tuvieron que reservar el 15%" if es else "Districts required to set aside 15%"
    chart = line_chart([{"label": lab, "color": accent, "points": per100}], ymax=8, xmin=a, xmax=b, ticks=[0, 2, 4, 6, 8], gap_years=1,
                       marks=[(RULE_YEAR, "Regla de 2016" if es else "2016 rule")])
    rlab = ([("id", "Identificación"), ("cat", "Categoría de discapacidad"), ("place", "Ubicación"), ("disc", "Disciplina")] if es else
            [("id", "Identification"), ("cat", "Disability category"), ("place", "Placement"), ("disc", "Discipline")])
    s2 = [{"label": t, "color": SERIES[i], "points": {y: float(nat[y][k]) for y in ry}} for i, (k, t) in enumerate(rlab)]
    chart2 = line_chart(s2, ymax=650, xmin=ry[0], xmax=b, ticks=[0, 200, 400, 600], gap_years=1, dec=0, marks=[(RULE_YEAR, "Regla de 2016" if es else "2016 rule")])
    head = (["Año escolar", "Distritos con respuesta", "Tuvieron que reservar el 15%", "Por cada 100 con respuesta", "Estados con al menos un distrito",
             "Identificación", "Categoría de discapacidad", "Ubicación", "Disciplina", "Distritos sin respuesta"] if es else
            ["School year", "Districts with an answer", "Required to set aside 15%", "Per 100 with an answer", "States with at least one district",
             "Identification", "Disability category", "Placement", "Discipline", "Districts with no answer"])
    rows = []
    nr = "No informado" if es else "Not reported"
    for y in range(a, b + 1):
        if y not in nat:
            rows.append([sy(y)] + ["No hay archivo federal" if es else "No federal file"] + [""] * 8)
            continue
        v = nat[y]
        rs = [f"{v[k]:,}" for k in ("id", "cat", "place", "disc")] if y >= FIRST_REASON_YEAR else [nr] * 4
        rows.append([sy(y), f"{v['answered']:,}", f"{v['required']:,}", f"{per100[y]:.1f}", f"{v['states_required']:,}", *rs, f"{v['no_answer']:,}"])
    t = table("Distritos con desproporción significativa, por año escolar" if es else "Districts identified with significant disproportionality, by school year",
              "h-sd-t", head, rows)
    gaps = _join([sy(y) for y in H.get("gaps", [])], es)
    c_last, c_prev = nat[b]["disc"], nat[max(y for y in ys if y < b)]["disc"]
    pb = max(y for y in ys if y < b)
    if es:
        h2 = "Desproporción significativa"
        what = ("<p>La ley IDEA pide a cada estado revisar cada año si sus distritos identifican, ubican o disciplinan a niños de un grupo racial o étnico mucho más que a otros niños. "
                "Si el estado encuentra una desproporción significativa, el distrito debe revisar sus políticas y prácticas y reservar el 15% de sus fondos de IDEA Parte B para "
                "servicios integrales de intervención temprana coordinada (CEIS).</p>"
                "<p>Durante muchos años, cada estado decidía por su cuenta qué contaba como “significativa”, y pocos distritos fueron identificados. Una regla federal de 2016 "
                "pidió a todos los estados usar el mismo método básico: comparar cada grupo con todos los demás niños del distrito, en 14 áreas, con límites que fija cada estado. "
                "Los estados tuvieron que empezar a usarlo en 2018–19; un tribunal federal anuló en 2019 un intento de retrasarlo.</p>")
        pts = [f"Antes de la regla, unos {pre_rate:.1f} de cada 100 distritos con respuesta fueron identificados cada año. La cifra más alta fue {per100[peak]:.1f} de cada 100 en {sy(peak)}, {times_es}.",
               f"El número de estados con al menos un distrito identificado pasó de entre {pre_st[0]} y {pre_st[1]} a entre {post_st[0]} y {post_st[1]}.",
               f"La mayor parte del aumento vino de determinaciones por categoría de discapacidad: {nat[RULE_YEAR]['cat']:,} distritos en {sy(RULE_YEAR)} y {nat[b]['cat']:,} en {sy(b)}.",
               f"Las determinaciones por disciplina bajaron de {c_prev:,} en {sy(pb)} a {c_last:,} en {sy(b)}."]
        cap = f"Distritos que tuvieron que reservar el 15%, por cada 100 distritos con respuesta, de {sy(a)} a {sy(b)}. La línea vertical marca el primer año de la regla de 2016; la línea punteada une años sin archivo federal ({gaps})."
        cap2 = f"Distritos identificados según el área de la determinación, de {sy(ry[0])} a {sy(b)}. Un distrito puede contar en más de un área."
        note = ("Cada estado fija sus propios límites, y en algunos años estados enteros no dieron respuesta, así que los cambios nacionales pueden deberse a unos pocos estados. "
                "Una determinación no dice qué grupo de niños estuvo en ella. Busque un distrito para ver su historia año por año.")
        src = "Fuente: archivos federales de IDEA Parte B sobre reducción del esfuerzo de mantenimiento y servicios de intervención temprana coordinada, por distrito (Sección 618)."
        summ, kh, hh = "Las cifras, año por año", "Lo principal", "Qué cambió en 2016"
    else:
        h2 = "Significant disproportionality"
        what = ("<p>IDEA asks every state to check each year whether its districts identify, place, or discipline children of one racial or ethnic group far more than other children. "
                "When a state finds significant disproportionality, the district must review its policies and practices and set aside 15% of its IDEA Part B funds for "
                "comprehensive coordinated early intervening services (CEIS).</p>"
                "<p>For many years, each state decided for itself what counted as “significant,” and few districts were identified. A 2016 federal rule asked every state to use "
                "the same basic method: compare each group with all other children in the district, in 14 areas, against limits each state sets. States had to start using it "
                "in 2018–19; a federal court struck down an attempt to delay it in 2019.</p>")
        pts = [f"Before the rule, about {pre_rate:.1f} of every 100 districts with an answer were identified each year. The highest rate was {per100[peak]:.1f} of every 100 in {sy(peak)}, about {times_en} as many.",
               f"The number of states with at least one identified district went from between {pre_st[0]} and {pre_st[1]} to between {post_st[0]} and {post_st[1]}.",
               f"Most of the rise came from findings about a disability category: {nat[RULE_YEAR]['cat']:,} districts in {sy(RULE_YEAR)} and {nat[b]['cat']:,} in {sy(b)}.",
               f"Findings about discipline fell from {c_prev:,} in {sy(pb)} to {c_last:,} in {sy(b)}."]
        cap = f"Districts required to set aside 15%, per 100 districts with an answer, {sy(a)} to {sy(b)}. The vertical line marks the first year of the 2016 rule; the dashed line joins years with no federal file ({gaps})."
        cap2 = f"Districts identified, by area of the finding, {sy(ry[0])} to {sy(b)}. A district can count in more than one area."
        note = ("Each state sets its own limits, and in some years whole states gave no answer, so national changes can come from a few states. "
                "A finding does not say which group of children it was about. Look up a district to see its own year-by-year history.")
        src = "Source: IDEA Part B LEA maintenance of effort reduction and coordinated early intervening services files, by district (Section 618)."
        summ, kh, hh = "The numbers, year by year", "Key points", "What changed in 2016"
    k2 = key(s2) if key else ""
    return (f'<section aria-labelledby="h-sd"><h2 id="h-sd">{E(h2)}</h2>'
            f'<h3>{E(hh)}</h3>{what}'
            f'<h3>{E(kh)}</h3><ul class="plain">{"".join(f"<li>{E(x)}</li>" for x in pts)}</ul>'
            f'<figure class="chart wide explorable"><figcaption>{E(cap)}</figcaption>{chart}</figure>'
            f'<figure class="chart wide explorable"><figcaption>{E(cap2)}</figcaption>{k2}{chart2}</figure>'
            f'{numbers(t, summ)}<p class="note">{E(note)}</p><p class="source">{E(src)}</p></section>')
