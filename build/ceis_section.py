"""Significant disproportionality and coordinated early intervening services (CEIS): one district-page section in
English and Spanish.

Reads clean/output/moe_ceis.csv (made by clean/idea_moe_ceis.py from the IDEA Part B LEA Maintenance of Effort
Reduction and Coordinated Early Intervening Services file, Section 618). For each district in the file the section
says, in plain sentences, whether the state identified the district as having significant disproportionality and so
required it to set aside 15% of its IDEA Part B funds for comprehensive CEIS; which areas the finding was about; the
amount reserved, as dollars of every $100 of the district's IDEA Part B subgrant; any voluntary CEIS; and how many
districts in the state were identified. The number of children who received CEIS is shown only when it is 10 or more.
Nothing is said about which group of children a finding was about, because the file does not say.
When the csv is missing, every function returns nothing and the page is unchanged.
"""
from __future__ import annotations

import html
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
E = html.escape
MIN_KIDS = 10
_DATA: dict[str, dict] = {}
_STATE: dict[str, tuple[int, int]] = {}   # state -> (districts required, districts in the file with a yes/no)
_AREAS = [("sd_identification", "identifying children for special education",
           "la identificación de niños para educación especial"),
          ("sd_category", "identifying children in a particular disability category",
           "la identificación de niños en una categoría de discapacidad en particular"),
          ("sd_placement", "placing children in a particular educational setting",
           "la ubicación de niños en un ambiente educativo en particular"),
          ("sd_discipline", "disciplinary actions, such as suspensions and expulsions",
           "las medidas disciplinarias, como suspensiones y expulsiones")]
TERM_KEYS = ["sig_disp", "ceis"]


def load(states: dict[str, str] | None = None) -> None:
    """Read the district file once. states maps leaid -> two-letter state (used when the file has no state)."""
    p = ROOT / "clean/output/moe_ceis.csv"
    if not p.exists():
        return
    a = pd.read_csv(p, dtype={"leaid": str, "state": str, "year": str})
    a = a[a.leaid.notna()]
    if states:
        a["state"] = a.state.where(a.state.notna(), a.leaid.map(states))
    for r in a.itertuples(index=False):
        _DATA[r.leaid] = r._asdict()
    yn = a[a.ceis_required.isin([0, 1])]
    for st, g in yn.groupby("state"):
        _STATE[st] = (int((g.ceis_required == 1).sum()), len(g))


def _v(d: dict, k: str):
    v = d.get(k)
    return None if v is None or pd.isna(v) else float(v)


def has(leaid: str) -> bool:
    d = _DATA.get(leaid)
    return bool(d) and _v(d, "ceis_required") in (0.0, 1.0)


def _yr(d: dict) -> str:
    y = str(d.get("year") or "").strip()
    return y.replace("-", "–") if y and y.lower() != "nan" else ""


def _usd(v: float) -> str:
    return f"${v:,.0f}"


def _join(items: list[str], es: bool) -> str:
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + (" y " if es else (" and " if len(items) == 2 else ", and ")) + items[-1]


def _per100(amount: float | None, total: float | None) -> float | None:
    if not amount or not total or total <= 0 or amount <= 0:
        return None
    return 100 * amount / total


def section(leaid: str, lang: str, state: str, st_name: str, base: str) -> str:
    """The whole <section>, or "" when the district is not in the file."""
    if not has(leaid):
        return ""
    d = _DATA[leaid]
    es = lang == "es"
    req = _v(d, "ceis_required") == 1
    vol = _v(d, "ceis_voluntary") == 1
    y = _yr(d)
    lines = []
    fig = lambda s: f'<span class="fig">{s}</span>'
    if req:
        lines.append(f"{E(st_name)} identificó a este distrito con una desproporción significativa, así que el distrito tuvo que reservar "
                     f"el {fig('15%')} de sus fondos de IDEA Parte B para servicios integrales de intervención temprana coordinada (CEIS)." if es else
                     f"{E(st_name)} identified this district as having significant disproportionality, so the district was required to set aside "
                     f"{fig('15%')} of its IDEA Part B funds for comprehensive coordinated early intervening services (CEIS).")
        areas = [(a[2] if es else a[1]) for a in _AREAS if _v(d, a[0]) == 1]
        if areas:
            lines.append((f"Según el archivo federal, la determinación fue sobre {_join(areas, es)}." if es else
                          f"The federal file says the finding was about {_join(areas, es)}."))
        lines.append("Es decir, la revisión del estado encontró en este distrito una diferencia que pasó el límite fijado por el estado, y una parte del dinero federal "
                     "de educación especial del distrito tuvo que usarse para ayuda adicional que busca atender esa diferencia." if es else
                     "In other words, the state's review found a gap in this district beyond the limit the state set, and part of the district's federal special education "
                     "money had to go to extra help meant to address it.")
        amt, tot = _v(d, "ceis_required_amount"), _v(d, "idea_allocation")
        if amt and amt > 0:
            p = _per100(amt, tot)
            s = (f"El distrito reservó {fig(_usd(amt))} para CEIS integrales." if es else
                 f"The district reserved {fig(_usd(amt))} for comprehensive CEIS.")
            if p is not None:
                s += (f" Es decir, alrededor de {fig(_usd(p))} de cada $100 de sus fondos de IDEA Parte B ({_usd(tot)} en total) se destinaron a estos servicios en lugar de a otros gastos de educación especial." if es else
                      f" In other words, about {fig(_usd(p))} of every $100 of its IDEA Part B funds ({_usd(tot)} in all) went to these services instead of other special education costs.")
            lines.append(s)
    else:
        lines.append(f"{E(st_name)} no identificó a este distrito con una desproporción significativa, así que el distrito no tuvo que reservar fondos para CEIS integrales." if es else
                     f"{E(st_name)} did not identify this district as having significant disproportionality, so the district was not required to set aside funds for comprehensive CEIS.")
    if vol:
        amt, tot = _v(d, "ceis_voluntary_amount"), _v(d, "idea_allocation")
        s = ("Por decisión propia, el distrito también usó parte de sus fondos de IDEA Parte B para CEIS (CEIS voluntarios)" if es and req else
             "Por decisión propia, el distrito usó parte de sus fondos de IDEA Parte B para CEIS (CEIS voluntarios)" if es else
             "The district also chose on its own to use part of its IDEA Part B funds for CEIS (voluntary CEIS)" if req else
             "The district chose on its own to use part of its IDEA Part B funds for CEIS (voluntary CEIS)")
        if amt and amt > 0:
            s += f": {fig(_usd(amt))}"
            p = _per100(amt, tot)
            if p is not None:
                s += (f", o alrededor de {_usd(p)} de cada $100" if es else f", or about {_usd(p)} of every $100")
        lines.append(s + ".")
    kids = _v(d, "children_ceis")
    if (req or vol) and kids is not None and kids > 0:
        if kids >= MIN_KIDS:
            k = int(kids)
            lines.append(f"{fig(f'{k:,}')} {'niño recibió' if k == 1 else 'niños recibieron'} CEIS en el distrito durante el año." if es else
                         f"{fig(f'{k:,}')} {'child' if k == 1 else 'children'} received CEIS in the district during the year.")
        else:
            lines.append("Menos de 10 niños recibieron CEIS en el distrito durante el año." if es else
                         "Fewer than 10 children received CEIS in the district during the year.")
    st = _STATE.get(state)
    if st and st[1] >= 2:
        k, m = st
        if es:
            s = (f"En {E(st_name)}, {fig(f'{k:,}')} de los {m:,} distritos con respuesta en el archivo federal tuvieron que reservar fondos para CEIS integrales ese año."
                 if k else f"En {E(st_name)}, ninguno de los {m:,} distritos con respuesta en el archivo federal tuvo que reservar fondos para CEIS integrales ese año.")
        else:
            s = (f"In {E(st_name)}, {fig(f'{k:,}')} of the {m:,} districts with an answer in the federal file {'was' if k == 1 else 'were'} required to set aside funds for comprehensive CEIS that year."
                 if k else f"In {E(st_name)}, none of the {m:,} districts with an answer in the federal file were required to set aside funds for comprehensive CEIS that year.")
        if k and m >= 10:
            s += (f" Es decir, alrededor de {round(100 * k / m):,} de cada 100 distritos." if es else f" In other words, about {round(100 * k / m):,} of every 100 districts.")
        lines.append(s)
    if not req:
        lines.append("Es decir, ese año el dinero de IDEA Parte B de este distrito no tuvo que destinarse a estos servicios." if es else
                     "In other words, this district's IDEA Part B money did not have to go to these services that year.")
    sid = "s-ceis"
    yr_en = f"School year {y}. " if y else ""
    yr_es = f"Año escolar {y}. " if y else ""
    if es:
        h2 = "Desproporción significativa y servicios de intervención temprana"
        intro = (f"<p>{yr_es}Cada año, cada estado revisa las cifras de sus distritos por raza y etnia. Este archivo federal dice si el estado identificó al distrito con una "
                 f"desproporción significativa, lo que exige que el distrito reserve el 15% de sus fondos de IDEA Parte B para servicios integrales de intervención temprana coordinada.</p>")
        note = ("<p class=\"note\">Qué no muestran estas cifras: el archivo no dice qué grupo de niños estuvo en la determinación, qué límites usó el estado, "
                "ni cómo se usó el dinero. Cada estado fija su propio método y sus propios límites, así que las determinaciones no se pueden comparar de un estado a otro.</p>")
        src = (f'<p class="source">Fuente: IDEA Parte B, reducción del esfuerzo de mantenimiento y servicios de intervención temprana coordinada por distrito{", " + y if y else ""}. '
               f'<a href="{base}acerca-de-los-datos/">Sobre los datos</a></p>')
        fb = f'<a href="{base if base.endswith("es/") else base + "es/"}#words-h">Qué significan estas palabras</a>'
    else:
        h2 = "Significant disproportionality and early intervening services"
        intro = (f"<p>{yr_en}Each year, every state reviews its districts' numbers by race and ethnicity. This federal file says whether the state identified the district "
                 f"as having significant disproportionality, which requires the district to set aside 15% of its IDEA Part B funds for comprehensive coordinated early intervening services.</p>")
        note = ("<p class=\"note\">What these figures cannot show: the file does not say which group of children the finding was about, what limits the state used, "
                "or how the money was spent. Each state sets its own method and limits, so findings cannot be compared from state to state.</p>")
        src = (f'<p class="source">Source: IDEA Part B LEA maintenance of effort reduction and coordinated early intervening services file{", " + y if y else ""}. '
               f'<a href="{base}methods/#sources">About the sources</a></p>')
        fb = f'<a href="{base}methods/#words">What these words mean</a>'
    exp = f'<div class="explainers" data-terms="{" ".join(TERM_KEYS)}"><p class="terms-fallback">{fb}</p></div>'
    hist = __import__("ceis_history").district_block(leaid, lang)   # "" when build/history/ceis_hist.json.gz is missing
    return (f'<section aria-labelledby="{sid}" class="ceis-sec"><h2 id="{sid}">{E(h2)}</h2>{intro}'
            f'<ul class="plain">{"".join(f"<li>{x}</li>" for x in lines)}</ul>{hist}{exp}{note}{src}</section>')


def faq(leaid: str, lang: str, name: str) -> tuple[str, str] | None:
    """One question and answer for the page's common questions and its FAQ structured data."""
    if not has(leaid):
        return None
    d = _DATA[leaid]
    y = _yr(d)
    req = _v(d, "ceis_required") == 1
    if lang == "es":
        q = f"¿Fue identificado {name} con una desproporción significativa en educación especial?"
        when = f"En {y}, " if y else ""
        a = (f"{when}el estado identificó a {name} con una desproporción significativa, así que el distrito tuvo que reservar el 15% de sus fondos de IDEA Parte B "
             f"para servicios integrales de intervención temprana coordinada (CEIS)." if req else
             f"{when}el estado no identificó a {name} con una desproporción significativa, así que el distrito no tuvo que reservar fondos de IDEA Parte B para CEIS integrales.")
        return (q, a[0].upper() + a[1:])
    q = f"Was {name} identified as having significant disproportionality in special education?"
    when = f"In {y}, " if y else ""
    a = (f"{when}the state identified {name} as having significant disproportionality, so the district was required to set aside 15% of its IDEA Part B funds "
         f"for comprehensive coordinated early intervening services (CEIS)." if req else
         f"{when}the state did not identify {name} as having significant disproportionality, so the district was not required to set aside IDEA Part B funds for comprehensive CEIS.")
    return (q, a[0].upper() + a[1:])
