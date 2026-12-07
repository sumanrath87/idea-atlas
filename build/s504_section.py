"""Section 504 on district pages, in English and Spanish: the district beside districts with similar child poverty in its state.

Districts in each state are split into five equal groups (fifths) by child poverty, using the same figures the page shows:
Section 504 plans per 100 students enrolled (Civil Rights Data Collection, 2023-24) and children ages 5 to 17 in poverty
(Census Bureau SAIPE). For each fifth the typical (median) district's 504 rate is shown as a small bar chart, with this
district's own rate marked. Only states with at least 25 districts that report both figures get the chart.

Also reads build/history/district_504.json.gz (504 plans per 100 enrolled in 2017-18 and 2020-21, made from the same
civil rights collection, summed from schools to the district) so the page can show the rate over time.
"""
from __future__ import annotations

import gzip
import html
import json
from pathlib import Path

import pandas as pd

E = html.escape
MIN_STATE = 25
_FIFTH: dict[str, int] = {}                     # leaid -> 1 (least poor) .. 5 (poorest)
_MED: dict[str, list[float]] = {}               # state -> median 504 rate in fifths 1..5
_N: dict[str, int] = {}                         # state -> districts in the comparison
_POV: dict[str, list[tuple[float, float]]] = {} # state -> poverty range of each fifth

NAMES_EN = ["Least poor fifth", "Second fifth", "Middle fifth", "Fourth fifth", "Poorest fifth"]
NAMES_ES = ["Quinto menos pobre", "Segundo quinto", "Quinto del medio", "Cuarto quinto", "Quinto más pobre"]
PHRASE_EN = ["the least poor fifth", "the second-least poor fifth", "the middle fifth", "the second-poorest fifth", "the poorest fifth"]
PHRASE_ES = ["el quinto menos pobre", "el segundo quinto menos pobre", "el quinto del medio", "el segundo quinto más pobre", "el quinto más pobre"]


def history() -> dict:
    p = Path(__file__).resolve().parent / "history" / "district_504.json.gz"
    return json.loads(gzip.open(p).read()) if p.exists() else {}


def load(d: pd.DataFrame) -> int:
    ok = d[(d.pct_504_status.astype(str) == "ok") & (d.child_poverty_status.astype(str) == "ok")
           & d.pct_504.notna() & d.child_poverty.notna()]
    if "part_of" in ok:
        ok = ok[ok.part_of.isna()]
    for st, g in ok.groupby("state"):
        if len(g) < MIN_STATE:
            continue
        q = pd.qcut(g.child_poverty.rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
        _FIFTH.update(dict(zip(g.leaid, q)))
        _MED[st] = [round(float(g.pct_504[q == k].median()), 1) for k in range(1, 6)]
        _POV[st] = [(float(g.child_poverty[q == k].min()), float(g.child_poverty[q == k].max())) for k in range(1, 6)]
        _N[st] = len(g)
    return len(_FIFTH)


def _f(v: float) -> str:
    return f"{v:,.1f}"


def _svg(st: str, k: int, v: float, es: bool) -> str:
    """Five quiet bars (the typical district in each poverty fifth) with this district's fifth in the accent colour and its
    own rate as a gold mark. Drawn on the server so it works without scripts; colours follow the light and dark themes."""
    med = _MED[st]
    names = NAMES_ES if es else NAMES_EN
    top = max(max(med), 0.1)
    hi = top * 1.18
    off = v > hi
    W, L, R, RH, T = 600, 140, 48, 32, 30
    span = W - L - R
    x = lambda val: L + span * min(val, hi) / hi
    rows = []
    for i, m in enumerate(med):
        y = T + i * RH
        mine = i + 1 == k
        fill = "var(--accent)" if mine else "var(--rule)"
        wt = "600" if mine else "400"
        col = "var(--ink)" if mine else "var(--muted)"
        rows.append(
            f'<text x="{L - 12}" y="{y + 15}" text-anchor="end" font-size="13" font-weight="{wt}" fill="{col}">{E(names[i])}</text>'
            f'<rect x="{L}" y="{y + 4}" width="{span}" height="16" rx="3" fill="var(--wash)"/>'
            f'<rect x="{L}" y="{y + 4}" width="{max(x(m) - L, 2):.1f}" height="16" rx="3" fill="{fill}"/>'
            f'<text x="{x(m) + 7:.1f}" y="{y + 16}" font-size="12.5" font-weight="{wt}" fill="{col}" '
            f'style="font-variant-numeric:tabular-nums">{_f(m)}</text>')
    yk = T + (k - 1) * RH
    xv = x(v)
    you = ("Este distrito" if es else "This district") + f", {_f(v)}" + (" (fuera de la escala)" if es and off else " (off the scale)" if off else "")
    peer = ("Mediana de los distritos de su quinto" if es else "Typical district in its fifth")
    px = L + 9 + int(len(you) * 7.3) + 26
    legend = (f'<line x1="{L}" x2="{L}" y1="2" y2="16" stroke="var(--gold)" stroke-width="3" stroke-linecap="round"/>'
              f'<text x="{L + 9}" y="13" font-size="12.5" font-weight="700" fill="var(--gold-ink)">{E(you)}</text>'
              f'<rect x="{px}" y="3" width="14" height="12" rx="2" fill="var(--accent)"/>'
              f'<text x="{px + 21}" y="13" font-size="12.5" fill="var(--ink-2)">{E(peer)}</text>')
    mark = (f'<line x1="{xv:.1f}" x2="{xv:.1f}" y1="{yk}" y2="{yk + 24}" stroke="var(--gold)" stroke-width="3.5" stroke-linecap="round"/>')
    H = T + 5 * RH
    return (f'<svg class="s504-svg" viewBox="0 0 {W} {H}" width="100%" role="presentation" aria-hidden="true" focusable="false" '
            f'style="max-width:{W}px;display:block;font-family:inherit;overflow:visible">{legend}{"".join(rows)}{mark}</svg>')


def section(leaid: str, lang: str, r, st_name: str) -> str:
    """The visible block for the Who is served section. Empty when the state is too small or the district lacks a figure."""
    st = r.state
    k = _FIFTH.get(leaid)
    if not k or st not in _MED or str(r.pct_504_status) != "ok" or pd.isna(r.pct_504):
        return ""
    es = lang == "es"
    v = float(r.pct_504)
    m = _MED[st][k - 1]
    lo, hi = _POV[st][k - 1]
    ratio = v / m if m > 0 else None
    if es:
        h = "Comparado con distritos de pobreza similar"
        if ratio is None or 0.85 <= ratio <= 1.15:
            rel = "aproximadamente lo mismo que"
        else:
            rel = "más que" if v > m else "menos que"
        say = (f"Este distrito está en {PHRASE_ES[k - 1]} de los distritos de {E(st_name)} según la pobreza infantil "
               f"(de {lo:.0f} a {hi:.0f} de cada 100 niños en pobreza). Allí, el distrito típico tenía {_f(m)} estudiantes con plan 504 "
               f"por cada 100 inscritos. Este distrito tenía {_f(v)}, {rel} el típico.")
        bars = "; ".join(f"{NAMES_ES[i].lower()}, {_f(x)}" for i, x in enumerate(_MED[st]))
        alt = f"Distrito típico de {E(st_name)} por quinto de pobreza, planes 504 por cada 100: {bars}."
        note = (f"Los {_N[st]:,} distritos de {E(st_name)} con ambas cifras se dividen en cinco grupos iguales según la pobreza infantil. "
                "Las barras muestran la mediana de cada grupo; la marca dorada es este distrito. Las cifras describen lo que se informó, no son calificaciones.")
    else:
        h = "Compared with districts of similar poverty"
        if ratio is None or 0.85 <= ratio <= 1.15:
            rel = "about the same as"
        else:
            rel = "more than" if v > m else "fewer than"
        say = (f"This district is in {PHRASE_EN[k - 1]} of {E(st_name)} districts by child poverty "
               f"({lo:.0f} to {hi:.0f} of every 100 children in poverty). There, the typical district had {_f(m)} students "
               f"with 504 plans per 100 enrolled. This district had {_f(v)}, {rel} the typical district.")
        bars = "; ".join(f"{NAMES_EN[i].lower()}, {_f(x)}" for i, x in enumerate(_MED[st]))
        alt = f"Typical {E(st_name)} district by poverty fifth, 504 plans per 100: {bars}."
        note = (f"The {_N[st]:,} {E(st_name)} districts with both figures are split into five equal groups by child poverty. "
                "Bars show each group's median; the gold mark is this district. The figures describe what was reported; they are not grades.")
    return (f'<div class="s504"><h3 class="ot-h">{h}</h3><ul class="plain"><li>{say}</li></ul>'
            f'<figure class="s504-fig"><figcaption class="visually-hidden">{alt}</figcaption>{_svg(st, k, v, es)}'
            f'<p class="hint">{note}</p></figure></div>')
