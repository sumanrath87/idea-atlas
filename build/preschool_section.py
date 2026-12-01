"""Preschool special education (children ages 3 to 5 with IEPs): one district-page section in English and Spanish.

Reads clean/output/preschool.csv (made by clean/preschool.py from the IDEA Part B educational environments and
child count files, 2024-25). Plain sentences say, per 100 preschoolers with IEPs, where children got most of
their services, with the typical district in the state (the median, when at least 5 districts have a figure).
The bars are plain HTML, drawn without scripts and hidden from screen readers, because the sentences carry
every number. A figure is not shown when fewer than 10 children are counted, and withheld cells are never estimated.
"""
from __future__ import annotations

import html
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
E = html.escape
OK = ("ok", "ok_minimum")
_DATA: dict[str, dict] = {}
_STATE_MED: dict[str, dict] = {}
_STATE_VALS: dict[str, dict] = {}   # every full figure in the state, for "higher than about 8 in 10 districts"
_KEYS = ["reg", "regoth", "sep", "home", "spl", "dd", "speech", "autism"]
# chart rows: key, English label, Spanish label
_BARS = [("reg", "Regular program", "Programa regular"), ("sep", "Separate class or school", "Clase o escuela separada"),
         ("home", "At home", "En el hogar"), ("spl", "Service provider", "Proveedor de servicios")]
# disability categories: key, English, Spanish
_CATS = [("dd", "developmental delay", "retraso en el desarrollo"), ("speech", "speech or language impairment", "impedimento del habla o del lenguaje"),
         ("autism", "autism", "autismo")]


def load(states: dict[str, str] | None = None) -> None:
    """Read the district file once. states maps leaid -> two-letter state, for the state's typical figures."""
    p = ROOT / "clean/output/preschool.csv"
    if not p.exists():
        return
    a = pd.read_csv(p, dtype={"leaid": str})
    for r in a.itertuples(index=False):
        d = r._asdict()
        _DATA[d["leaid"]] = d
    if states:
        a["st"] = a.leaid.map(states)
        for k in _KEYS:   # "at least" figures are left out of the typical district
            ok = a[(a[k + "_status"] == "ok") & a[k + "_share"].notna()]
            for st, g in ok.groupby("st"):
                _STATE_VALS.setdefault(st, {})[k] = [float(x) for x in g[k + "_share"]]
                if len(g) >= 5:
                    _STATE_MED.setdefault(st, {})[k] = round(float(g[k + "_share"].median()), 1)


def _ok(d: dict, k: str) -> bool:
    return str(d.get(k + "_status")) in OK and pd.notna(d.get(k + "_share"))


def has(leaid: str) -> bool:
    d = _DATA.get(leaid)
    return bool(d) and str(d.get("ec_total_status")) == "ok" and (_ok(d, "reg") or _ok(d, "sep"))


def _f(v: float) -> str:
    return f"{v:,.1f}"


def _fig(d: dict, k: str, es: bool) -> str:
    """The figure as words: "about 12.5", "at least 12.5", "fewer than 0.1"."""
    v = float(d[k + "_share"])
    if v == 0 and str(d.get(k + "_status")) == "ok_minimum":
        return "menos de 0.1" if es else "fewer than 0.1"
    pre = ("al menos " if es else "at least ") if str(d.get(k + "_status")) == "ok_minimum" else ("alrededor de " if es else "about ")
    return f'{pre}<span class="fig">{_f(v)}</span>'


def _med_txt(state: str, k: str, st_name: str, es: bool) -> str:
    m = _STATE_MED.get(state, {}).get(k)
    if m is None:
        return ""
    if m == 0:
        return (f" En el distrito típico de {E(st_name)}: <span class=\"med\">ninguno</span>." if es
                else f" In the typical district in {E(st_name)}: <span class=\"med\">none</span>.")
    return (f" En el distrito típico de {E(st_name)}: alrededor de <span class=\"med\">{_f(m)}</span>." if es
            else f" In the typical district in {E(st_name)}: about <span class=\"med\">{_f(m)}</span>.")


from plain_words import ev, versus   # noqa: E402


def _vs(d: dict, state: str, k: str, st_name: str, es: bool) -> str:
    """The standard comparison sentence, only for a full figure (an "at least" figure cannot be ranked)."""
    if str(d.get(k + "_status")) != "ok":
        return ""
    return versus(float(d[k + "_share"]), _STATE_MED.get(state, {}).get(k), st_name, es)


def _compare(v: float, m: float, es: bool) -> str:
    """more / fewer / about the same, in plain words, from the gap in children per 100."""
    if abs(v - m) < 5:
        return "about the same" if not es else "más o menos la misma"
    return ("more" if v > m else "fewer") if not es else ("una mayor" if v > m else "una menor")


def section(leaid: str, lang: str, state: str, st_name: str, base: str) -> str:
    """The whole <section>, or "" when the district has no usable figure."""
    d = _DATA.get(leaid)
    if not d or not has(leaid):
        return ""
    es = lang == "es"
    n = int(d["ec_total"])
    lines = []

    def z(k: str) -> bool:   # a real zero
        return str(d.get(k + "_status")) == "ok" and float(d[k + "_share"]) == 0

    def cap(x: str) -> str:
        return x[0].upper() + x[1:]
    if _ok(d, "reg"):
        if z("reg"):
            s = ("De cada 100 niños de preescolar con IEP, <span class=\"fig\">ninguno</span> va a un programa regular de educación infantil al menos 10 horas a la semana "
                 "y recibe allí la mayor parte de sus servicios." if es else
                 "Of every 100 preschoolers with IEPs, <span class=\"fig\">none</span> attend a regular early childhood program for at least 10 hours a week "
                 "and get most of their services there.")
        else:
            v = float(d["reg_share"])
            s = cap(f"{_fig(d, 'reg', es)} de cada 100 niños de preescolar con IEP van a un programa regular de educación infantil al menos 10 horas a la semana "
                    f"y reciben allí la mayor parte de sus servicios{ev(v, es)}." if es else
                    f"{_fig(d, 'reg', es)} of every 100 preschoolers with IEPs attend a regular early childhood program for at least 10 hours a week "
                    f"and get most of their services there{ev(v, es)}.")
        lines.append(s + _vs(d, state, "reg", st_name, es))
    if _ok(d, "regoth") and not z("regoth"):
        lines.append(cap(f"{_fig(d, 'regoth', es)} más van a un programa regular, pero menos de 10 horas a la semana o reciben la mayor parte de sus servicios en otro lugar." if es else
                         f"{_fig(d, 'regoth', es)} more attend a regular program, but for fewer than 10 hours a week or with most of their services somewhere else."))
    if _ok(d, "sep"):
        s = (("<span class=\"fig\">Ninguno</span> está en una clase de educación especial separada, una escuela separada ni un centro residencial." if es else
              "<span class=\"fig\">None</span> are in a separate special education class, a separate school, or a residential facility.") if z("sep") else
             cap(f"{_fig(d, 'sep', es)} están en una clase de educación especial separada, una escuela separada o un centro residencial{ev(float(d['sep_share']), es)}." if es else
                 f"{_fig(d, 'sep', es)} are in a separate special education class, a separate school, or a residential facility{ev(float(d['sep_share']), es)}."))
        lines.append(s + _vs(d, state, "sep", st_name, es))
    where = {"home": ("en el hogar", "at home"), "spl": ("en el lugar de un proveedor de servicios, como el consultorio de un terapeuta",
                                                       "at a service provider's location, such as a therapist's office")}
    some = [k for k in ("home", "spl") if _ok(d, k) and not z(k)]
    none = [k for k in ("home", "spl") if z(k)]
    if some:
        if es:
            s = " y ".join(f"{_fig(d, k, es)} {'reciben sus servicios ' if i == 0 else ''}{where[k][0]}" for i, k in enumerate(some))
        else:
            s = ", and ".join(f"{_fig(d, k, es)} {'get their services ' if i == 0 else ''}{where[k][1]}" for i, k in enumerate(some))
        lines.append(cap(s) + ".")
    if none:
        w = " ni ".join(where[k][0] for k in none) if es else " or ".join(where[k][1] for k in none)
        lines.append(f"<span class=\"fig\">Ninguno</span> recibe sus servicios {w}." if es else f"<span class=\"fig\">None</span> get their services {w}.")
    # In other words: the district's share in regular programs beside the typical district in the state
    iow = ""
    m = _STATE_MED.get(state, {}).get("reg")
    if _ok(d, "reg") and m is not None and str(d["reg_status"]) == "ok":
        w = _compare(float(d["reg_share"]), m, es)
        iow = (f"Es decir, {w} proporción de los niños de preescolar con IEP de este distrito aprenden junto a otros niños pequeños en un programa regular, "
               f"comparado con el distrito típico de {E(st_name)}." if es else
               f"In other words, {w} of this district's preschoolers with IEPs learn alongside other young children in a regular program, "
               f"compared with the typical district in {E(st_name)}.")
        if w in ("about the same", "más o menos la misma"):
            iow = (f"Es decir, la proporción de niños de preescolar con IEP que aprenden en un programa regular es más o menos la misma que en el distrito típico de {E(st_name)}." if es
                   else f"In other words, about as many of this district's preschoolers with IEPs learn in a regular program as in the typical district in {E(st_name)}.")
    if n < 20:
        iow += (f" Con solo {n} niños, uno o dos más o menos cambiarían mucho estas cifras." if es
                else f" With only {n} children, one or two more or fewer would change these figures a lot.")
    if iow:
        lines.append(iow.strip())
    cats = sorted([c for c in _CATS if _ok(d, c[0]) and float(d[c[0] + "_share"]) > 0], key=lambda c: -float(d[c[0] + "_share"]))
    if len(cats) == 1 and float(d[cats[0][0] + "_share"]) >= 99.5:
        nm = cats[0][2] if es else cats[0][1]
        lines.append((f"Todos los niños de preescolar con IEP de este distrito se cuentan en una sola categoría federal: {nm}." if es
                      else f"All of this district's preschoolers with IEPs are counted in one federal category: {nm}."))
    elif cats:
        items =[f"{c[2] if es else c[1]} ({_fig(d, c[0], es)})" for c in cats]
        joined = items[0] if len(items) == 1 else (", ".join(items[:-1]) + (" y " if es or len(items) == 2 else ", and ") + items[-1])
        lines.append((f"Por categoría federal, de cada 100 niños de preescolar con IEP: {joined}." if es
                      else f"By federal category, of every 100 preschoolers with IEPs: {joined}."))
    least = ""
    if any(str(d.get(k + "_status")) == "ok_minimum" for k in _KEYS):
        least = ('<p class="hint">«Al menos» quiere decir que parte de la cifra fue retenida para proteger la privacidad, así que el número real es igual o mayor.</p>' if es
                 else '<p class="hint">“At least” means part of the figure was withheld to protect privacy, so the true number is the same or higher.</p>')
    bars = []
    vals = [float(d[k + "_share"]) for k, *_ in _BARS if _ok(d, k)] + [_STATE_MED.get(state, {}).get(k) or 0 for k, *_ in _BARS]
    mx = max(max(vals) * 1.1, 5.0)   # one scale for every bar
    ctx = f"Típico en {st_name}" if es else f"Typical in {st_name}"
    for k, en_l, es_l in _BARS:
        if not _ok(d, k):
            continue
        v = float(d[k + "_share"])
        m = _STATE_MED.get(state, {}).get(k)
        if v == 0 and not m:   # two empty bars say nothing the sentences have not said
            continue
        bars.append(f'<li><span class="hl">{E(es_l if es else en_l)}</span><span class="ht"><span style="width:{100 * v / mx:.1f}%"></span></span>'
                    f'<span class="hv">{_f(v)}</span></li>')
        if m is not None:
            bars.append(f'<li class="acc-ctx"><span class="hl">{E(ctx)}</span><span class="ht"><span style="width:{100 * m / mx:.1f}%"></span></span>'
                        f'<span class="hv">{_f(m)}</span></li>')
    sid = "s-pre"
    if es:
        h2 = "Educación especial en preescolar (de 3 a 5 años)"
        intro = (f"<p>Año escolar 2024–25. IDEA atiende a los niños que califican desde los 3 años. Este distrito atendió a "
                 f"<span class=\"fig\">{n:,}</span> {'niño' if n == 1 else 'niños'} de 3 a 5 años con IEP. Aquí se muestra dónde recibieron la mayor parte de sus servicios.</p>")
        cap = "Niños de preescolar con IEP por cada 100, según dónde reciben la mayor parte de sus servicios, 2024–25"
        src = (f'<p class="source">Fuente: IDEA Parte B, ambientes educativos y conteo de niños por distrito, 2024–25. '
               f'<a href="{base}acerca-de-los-datos/">Sobre los datos</a></p>')
        note = ("<p class=\"note\">Qué no muestran estas cifras: vienen de un conteo que se hace una vez al año. Dicen dónde recibe cada niño la mayor parte de sus servicios, "
                "no cuántas horas de servicios recibe, la calidad del programa, ni si ese lugar es el adecuado para un niño en particular. "
                "El equipo del IEP decide los servicios y el lugar para cada niño.</p>")
    else:
        h2 = "Preschool special education (ages 3 to 5)"
        intro = (f"<p>School year 2024–25. IDEA serves eligible children from age 3. This district served "
                 f"<span class=\"fig\">{n:,}</span> {'child' if n == 1 else 'children'} ages 3 to 5 with IEPs. This shows where they got most of their services.</p>")
        cap = "Preschoolers with IEPs per 100, by where they get most of their services, 2024–25"
        src = (f'<p class="source">Source: IDEA Part B educational environments and child count by district, 2024–25. '
               f'<a href="{base}methods/#sources">About the sources</a></p>')
        note = ("<p class=\"note\">What these figures cannot show: they come from a count taken once a year. They show where each child gets most of their services, "
                "not how many hours of services a child gets, how good a program is, or whether a setting is right for one child. "
                "The IEP team decides each child's services and setting.</p>")
    card = _card(d, state, st_name, es)
    fig = (f'<figure class="chart" aria-hidden="true"><figcaption>{E(cap)}</figcaption><div class="chart-body">'
           f'<ul class="hbars acc">{"".join(bars)}</ul></div></figure>') if bars else ""
    return (f'<section aria-labelledby="{sid}" class="pre-sec"><h2 id="{sid}">{E(h2)}</h2>{intro}{card}<ul class="plain">{"".join(f"<li>{x}</li>" for x in lines)}</ul>{least}'
            f'{fig}{_explainers(es, base)}{note}{src}</section>')


def _card(d: dict, state: str, st_name: str, es: bool) -> str:
    """Making sense of this: the meaning engine's paragraph about where preschoolers with IEPs learn."""
    import meaning
    if not _ok(d, "reg"):
        return ""
    f = meaning.Facts(v=float(d["reg_share"]), group=("preschoolers with IEPs", "niños de preescolar con IEP"), st_name=st_name,
                      state_vals=_STATE_VALS.get(state, {}).get("reg", []), n=int(d["ec_total"]),
                      minimum=str(d["reg_status"]) != "ok", leaid=str(d["leaid"]))
    return meaning.card("pre_reg", f, es)


# Glossary keys (TERMS in measures.py, TERMS_ES in es_site.py) explained under the figures.
TERM_KEYS = ["ec_program", "ec_separate", "dev_delay"]


def _explainers(es: bool, base: str) -> str:
    """The same compact marker that access_section writes: atlas.js fills in the open/close questions from
    data/terms_q*.json and data/terms*.json; without scripts the link leads to the glossary."""
    if es:
        home = base if base.endswith("es/") else base + "es/"
        fb = f'<a href="{home}#words-h">Qué significan estas palabras</a>'
    else:
        fb = f'<a href="{base}methods/#words">What these words mean</a>'
    return f'<div class="explainers" data-terms="{" ".join(TERM_KEYS)}"><p class="terms-fallback">{fb}</p></div>'


def faq(leaid: str, lang: str, name: str) -> tuple[str, str] | None:
    """One question and answer for the page's common questions and its FAQ structured data."""
    d = _DATA.get(leaid)
    if not d or not has(leaid) or str(d.get("reg_status")) != "ok":
        return None
    v = _f(float(d["reg_share"]))
    sep = _f(float(d["sep_share"])) if str(d.get("sep_status")) == "ok" else None
    if lang == "es":
        a = (f"En 2024–25, alrededor de {v} de cada 100 niños de 3 a 5 años con IEP en {name} iban a un programa regular de educación infantil "
             f"al menos 10 horas a la semana y recibían allí la mayor parte de sus servicios.")
        if sep:
            a += f" Alrededor de {sep} de cada 100 estaban en una clase separada, una escuela separada o un centro residencial."
        return (f"¿Dónde reciben servicios de educación especial los niños de preescolar en {name}?", a)
    a = (f"In 2024–25, about {v} of every 100 children ages 3 to 5 with IEPs in {name} attended a regular early childhood program "
         f"for at least 10 hours a week and got most of their services there.")
    if sep:
        a += f" About {sep} of every 100 were in a separate class, a separate school, or a residential facility."
    return (f"Where do preschoolers in special education get services in {name}?", a)
