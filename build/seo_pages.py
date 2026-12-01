"""Search helpers for district pages, shared by the English and Spanish builders.

- thin(): a district page with almost no reported figures. It stays on the site for visitors, but carries
  "noindex, follow" and is left out of the sitemaps, so search engines spend their time on pages with data.
- lead(): a plain opening sentence built from the district's own figures, so no two pages open alike and the
  words people search with ("special education", "IEP", the district's name and town) come first.
- seo_title(): the browser and search-result title, with "IEP" where it fits.
"""
from __future__ import annotations

import html

import pandas as pd

E = html.escape
MIN_FIGURES = 3          # fewer reported figures than this = a thin page
THIN: set[str] = set()   # filled by site.py main()


def count_figures(r, keys, STATUS) -> int:
    n = 0
    for k in keys:
        code = STATUS.get(str(r[k + "_status"]), ("5", ""))[0]
        if code in ("0", "1") and pd.notna(r[k]):
            n += 1
    return n


def mark_thin(d, keys, STATUS) -> int:
    THIN.clear()
    for r in d.itertuples(index=False):
        rr = r._asdict()
        if count_figures(rr, keys, STATUS) < MIN_FIGURES:
            THIN.add(rr["leaid"])
    return len(THIN)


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
