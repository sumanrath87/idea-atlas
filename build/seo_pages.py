"""Search helpers for district pages, shared by the English and Spanish builders.

- mark_thin(): a district page with almost no reported figures (FEW). Each one opens with "About this
  organization" (build/agency_section.py): what the organization is, where its students' figures are counted,
  and how to reach it. reindex() then keeps "noindex, follow" (and leaves out of the sitemaps, THIN) every
  few-figure page without content of its own beyond that template: indexable only with a linked list of member
  districts, civil rights figures, or at least one open school and a working website.
- lead(): a plain opening sentence built from the district's own figures, so no two pages open alike and the
  words people search with ("special education", "IEP", the district's name and town) come first.
- seo_title(): the browser and search-result title, with "IEP" where it fits.
"""
from __future__ import annotations

import html

import pandas as pd

E = html.escape
MIN_FIGURES = 3          # fewer reported figures than this = a thin page
FEW: set[str] = set()    # fewer than MIN_FIGURES reported figures; filled by site.py main()
THIN: set[str] = set()   # noindex and left out of the sitemaps: FEW pages with nothing else of substance


def count_figures(r, keys, STATUS) -> int:
    n = 0
    for k in keys:
        code = STATUS.get(str(r[k + "_status"]), ("5", ""))[0]
        if code in ("0", "1") and pd.notna(r[k]):
            n += 1
    return n


def mark_thin(d, keys, STATUS) -> int:
    FEW.clear(); THIN.clear()
    for r in d.itertuples(index=False):
        rr = r._asdict()
        if count_figures(rr, keys, STATUS) < MIN_FIGURES:
            FEW.add(rr["leaid"])
    THIN.update(FEW)
    return len(FEW)


def reindex(substantive) -> tuple[int, int]:
    """substantive(leaid) -> True when a few-figure page has content of its own (agency_section.substantive).
    Returns (indexable, noindex)."""
    THIN.clear()
    THIN.update(x for x in FEW if not substantive(x))
    return len(FEW) - len(THIN), len(THIN)


def robots(leaid: str) -> str:
    return '<meta name="robots" content="noindex, follow">' if leaid in THIN else ""


def _n(v: float) -> str:
    return f"{v:,.1f}"


def lead(r, name: str, place: str, grades: str, med_id, lang: str) -> str:
    """One or two sentences; only figures the district reported. place = 'City, State' (may be '')."""
    es = lang == "es"
    enr = r.enrollment if pd.notna(r.enrollment) else None
    idr = r.id_rate if (pd.notna(r.id_rate) and str(r.id_rate_status) == "ok") else None   # only a complete figure
    if es:
        s = f"Datos de educación especial de {E(name)}"
        s += f", en {E(place)}" if place else ""
        s += f" ({E(grades)})" if grades else ""
        s += "."
        if enr and idr is not None:
            s += f" En 2024–25 tenía {enr:,.0f} estudiantes, y {_n(idr)} de cada 100 tenían un IEP"
            s += f" (el distrito típico del estado: {_n(med_id)})." if med_id is not None and not pd.isna(med_id) else "."
        elif enr:
            s += f" En 2024–25 tenía {enr:,.0f} estudiantes."
        s += " Aquí verá dónde aprenden los estudiantes con IEP, cómo terminan la escuela, la disciplina, los fondos y la pobreza infantil, cada cifra explicada."
    else:
        s = f"Special education data for {E(name)}"
        s += f" in {E(place)}" if place else ""
        s += f" ({E(grades)})" if grades else ""
        s += "."
        if enr and idr is not None:
            s += f" In 2024–25 it enrolled {enr:,.0f} students, and {_n(idr)} of every 100 had an IEP"
            s += f" (typical district in the state: {_n(med_id)})." if med_id is not None and not pd.isna(med_id) else "."
        elif enr:
            s += f" In 2024–25 it enrolled {enr:,.0f} students."
        s += " Below: where students with IEPs learn, how they leave school, discipline, funding and child poverty, each figure explained."
    return f'<p class="lede">{s}</p>'


def seo_title(name: str, st_full: str, st_abbr: str, lang: str) -> str:
    """Longest title that fits about 60 characters (the site adds ' | IDEA Atlas')."""
    if lang == "es":
        opts = [f"{name}, {st_full}: educación especial e IEP", f"{name}, {st_abbr}: educación especial e IEP",
                f"{name}, {st_abbr}: datos de educación especial"]
    else:
        opts = [f"{name}, {st_full}: Special Education and IEP Data", f"{name}, {st_abbr}: Special Education and IEP Data",
                f"{name}, {st_abbr}: Special Education Data"]
    for t in opts:
        if len(t) <= 70:
            return t
    return opts[-1]
