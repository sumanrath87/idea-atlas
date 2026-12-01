"""State dispute resolution under IDEA Part B: one state-page section in English and Spanish.

Reads clean/output/dispute.csv (made by clean/idea_dispute.py from the IDEA Part B Dispute Resolution file,
Section 618, one row per state and one for the nation). Plain sentences give, for the whole state, the written
state complaints, mediation requests, due process complaints, and expedited due process complaints filed in the
year, and how they ended: reports issued and findings of noncompliance, mediation agreements, resolution meetings and
written settlement agreements, hearings decided, and complaints withdrawn, dismissed or still pending. An "In other
words" line turns each outcome into "of every 10" or "of every 100" with the nation beside it, but only when at least
10 cases are counted. When the csv is missing, section() returns "" and states.py keeps its shorter summary.
"""
from __future__ import annotations

import html
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
E = html.escape
MIN_N = 10
_DATA: dict[str, dict] = {}
_TRIED = [False]
TERM_KEYS = ["state_complaint", "mediation", "due_process"]


def load() -> None:
    """Read the state file once (section() calls this itself the first time)."""
    _TRIED[0] = True
    p = ROOT / "clean/output/dispute.csv"
    if not p.exists():
        return
    a = pd.read_csv(p, dtype={"state": str, "year": str}, keep_default_na=False, na_values=[""])
    for r in a.itertuples(index=False):
        _DATA[r.state] = r._asdict()


def _n(d: dict, k: str) -> int | None:
    v = d.get(k)
    return None if v is None or pd.isna(v) else int(v)


def _sum(d: dict, *ks: str) -> int | None:
    vals = [_n(d, k) for k in ks]
    return None if any(v is None for v in vals) else sum(vals)


def _fig(v: int) -> str:
    return f'<span class="fig">{v:,}</span>'


def _rate(a: int | None, b: int | None, per: int) -> int | None:
    """a of every per, when the base is big enough to say so."""
    if a is None or b is None or b < MIN_N:
        return None
    return round(per * a / b)


def has(code: str) -> bool:
    if not _TRIED[0]:
        load()
    d = _DATA.get(code)
    return bool(d) and _n(d, "wsc") is not None and _n(d, "dpc") is not None


def section(code: str, lang: str, name: str, base: str, guide: str | None = None, explain=None) -> str:
    """The whole <section>, or "" when the state is not in the file."""
    if not has(code):
        return ""
    d, us = _DATA[code], _DATA.get("US", {})
    es = lang == "es"
    y = str(d.get("year") or "").replace("-", "–")
    parts = []

    def block(h3: str, sents: list[str], hid: str):
        sents = [s for s in sents if s]
        if sents:
            parts.append(f'<h3 id="{hid}">{E(h3)}</h3><ul class="plain">{"".join(f"<li>{s}</li>" for s in sents)}</ul>')

    def iow(a, b, per, a_us, b_us, en_txt, es_txt):
        """In other words: 'X of every per' for the state, with the nation when it is in the file."""
        r = _rate(a, b, per)
        if r is None:
            return ""
        ru = _rate(a_us, b_us, per) if us else None
        rs = '<span class="fig">' + f"{r:,}" + "</span>"
        us_s = '<span class="med">' + f"{ru:,}" + "</span>" if ru is not None and code != "US" else None
        if es:
            return f"Es decir, {es_txt.format(r=rs, per=per)}" + (f". En todo el país: {us_s} de cada {per}." if us_s else ".")
        return f"In other words, {en_txt.format(r=rs, per=per)}" + (f". Nationwide: {us_s} of every {per}." if us_s else ".")

    g = lambda k: _n(d, k)
    gu = lambda k: _n(us, k) if us else None

    # ---- written state complaints
    w = g("wsc")
    if w == 0:
        s1 = ["No se presentó ninguna queja escrita firmada ante el estado." if es else "No written, signed complaints were filed with the state."]
    else:
        rep, fnd, wd, pend = g("wsc_reports"), g("wsc_findings"), g("wsc_withdrawn"), g("wsc_pending")
        timely = _sum(d, "wsc_timely", "wsc_ext")
        s1 = [f"Se presentaron {_fig(w)} {'queja escrita firmada' if w == 1 else 'quejas escritas firmadas'} ante el estado." if es else
              f"{_fig(w)} written, signed {'complaint was' if w == 1 else 'complaints were'} filed with the state."]
        if rep is not None:
            t = (f"El estado emitió un informe escrito sobre {_fig(rep)}" if es else f"The state issued a written report on {_fig(rep)}")
            if fnd is not None:
                t += (f", y {_fig(fnd)} de esos informes {'encontró' if fnd == 1 else 'encontraron'} que no se cumplió una regla (incumplimiento)" if es else
                      f", and {_fig(fnd)} of those reports found that a rule was not followed (noncompliance)")
            s1.append(t + ".")
        if rep and timely is not None and timely == rep:
            s1.append(f"Los {rep:,} informes se emitieron dentro del plazo o de una extensión permitida." if es and rep > 1 else
                      "El informe se emitió dentro del plazo o de una extensión permitida." if es else
                      f"All {rep:,} reports were issued within the timeline or an allowed extension." if rep > 1 else
                      "The report was issued within the timeline or an allowed extension.")
        elif rep and timely is not None:
            s1.append(f"{_fig(timely)} de los {rep:,} informes se emitieron dentro del plazo o de una extensión permitida." if es else
                      f"{_fig(timely)} of the {rep:,} reports were issued within the timeline or an allowed extension.")
        if wd is not None or pend is not None:
            bits = []
            if wd is not None:
                bits.append(f"{_fig(wd)} {'fue retirada o desestimada' if wd == 1 else 'fueron retiradas o desestimadas'}" if es else
                            f"{_fig(wd)} {'was' if wd == 1 else 'were'} withdrawn or dismissed")
            if pend is not None:
                bits.append(f"{_fig(pend)} {'seguía abierta' if pend == 1 else 'seguían abiertas'} cuando se informaron los datos" if es else f"{_fig(pend)} {'was' if pend == 1 else 'were'} still open when the data were reported")
            t = " y ".join(bits) if es else " and ".join(bits)
            s1.append(t[0].upper() + t[1:] + ".")
        s1.append(iow(fnd, rep, 10, gu("wsc_findings"), gu("wsc_reports"),
                      "of every {per} complaints that got a report, about {r} found noncompliance",
                      "de cada {per} quejas con informe, alrededor de {r} encontraron incumplimiento"))
    block("Quejas escritas ante el estado" if es else "Written complaints to the state", s1, "s-disp-wsc")

    # ---- mediation
    m = g("med")
    if m == 0:
        s2 = ["No hubo solicitudes de mediación." if es else "There were no mediation requests."]
    else:
        held, agree = g("med_held"), _sum(d, "med_dp_agree", "med_nodp_agree")
        nh, pend = g("med_notheld"), g("med_pending")
        s2 = [f"Hubo {_fig(m)} {'solicitud' if m == 1 else 'solicitudes'} de mediación." if es else
              f"There {'was' if m == 1 else 'were'} {_fig(m)} mediation {'request' if m == 1 else 'requests'}."]
        if held is not None:
            t = ((f"Se realizó {_fig(held)} mediación" if held == 1 else f"Se realizaron {_fig(held)} mediaciones") if es else f"{_fig(held)} {'mediation was' if held == 1 else 'mediations were'} held")
            if agree is not None:
                t += (f", y {_fig(agree)} {'terminó' if agree == 1 else 'terminaron'} en un acuerdo de mediación por escrito" if es else f", and {_fig(agree)} ended in a written mediation agreement")
            s2.append(t + ".")
        bits = []
        if nh is not None:
            bits.append(f"{_fig(nh)} {'se retiró o no se realizó' if nh == 1 else 'se retiraron o no se realizaron'}" if es else f"{_fig(nh)} {'was' if nh == 1 else 'were'} withdrawn or not held")
        if pend is not None:
            bits.append(f"{_fig(pend)} {'seguía pendiente' if pend == 1 else 'seguían pendientes'}" if es else f"{_fig(pend)} {'was' if pend == 1 else 'were'} still pending")
        if bits:
            t = " y ".join(bits) if es else " and ".join(bits)
            s2.append(t[0].upper() + t[1:] + ".")
        s2.append(iow(agree, held, 10, _sum(us, "med_dp_agree", "med_nodp_agree") if us else None, gu("med_held"),
                      "of every {per} mediations held, about {r} ended in an agreement",
                      "de cada {per} mediaciones realizadas, alrededor de {r} terminaron en un acuerdo"))
    block("Mediación" if es else "Mediation", s2, "s-disp-med")

    # ---- due process complaints
    c = g("dpc")
    if c == 0:
        s3 = ["No se presentó ninguna demanda de debido proceso." if es else "No due process complaints were filed."]
    else:
        rm, st, hr, wd, pend = g("dpc_res_meet"), g("dpc_settle"), g("dpc_hear"), g("dpc_withdrawn"), g("dpc_pending")
        s3 = [f"Se presentaron {_fig(c)} {'demanda' if c == 1 else 'demandas'} de debido proceso." if es else
              f"{_fig(c)} due process {'complaint was' if c == 1 else 'complaints were'} filed."]
        if rm is not None:
            t = (f"{_fig(rm)} {'llevó' if rm == 1 else 'llevaron'} a una reunión de resolución" if es else f"{_fig(rm)} led to a resolution meeting")
            if st is not None:
                t += (f", y {_fig(st)} de esas reuniones {'terminó' if st == 1 else 'terminaron'} en un acuerdo de conciliación por escrito" if es else
                      f", and {_fig(st)} of those meetings ended in a written settlement agreement")
            s3.append(t[0].upper() + t[1:] + ".")
        if hr is not None:
            s3.append(f"{_fig(hr)} {'llegó' if hr == 1 else 'llegaron'} hasta una audiencia con una decisión por escrito." if es else
                      f"{_fig(hr)} went all the way to a hearing with a written decision.")
        bits = []
        if wd is not None:
            bits.append(f"{_fig(wd)} {'se retiró o desestimó' if wd == 1 else 'se retiraron o desestimaron'}, incluidas las que se resolvieron sin audiencia" if es else
                        f"{_fig(wd)} {'was' if wd == 1 else 'were'} withdrawn or dismissed, including those resolved without a hearing")
        if pend is not None:
            bits.append(f"{_fig(pend)} {'seguía pendiente' if pend == 1 else 'seguían pendientes'}" if es else f"{_fig(pend)} {'was' if pend == 1 else 'were'} still pending")
        if bits:
            t = "; ".join(bits) if not es else "; ".join(bits)
            s3.append(t[0].upper() + t[1:] + ".")
        s3.append(iow(hr, c, 100, gu("dpc_hear"), gu("dpc"),
                      "of every {per} due process complaints, about {r} ended in a hearing decision",
                      "de cada {per} demandas de debido proceso, alrededor de {r} terminaron en una decisión de audiencia"))
        e = g("edpc")
        if e:
            eh, ch = g("edpc_hear"), g("edpc_change")
            t = (f"{_fig(e)} de las demandas {'fue expedita' if e == 1 else 'fueron expeditas'} (sobre decisiones de disciplina)" if es else
                 f"{_fig(e)} of the complaints {'was' if e == 1 else 'were'} expedited (about discipline decisions)")
            if eh is not None:
                t += (f"; {_fig(eh)} {'llegó' if eh == 1 else 'llegaron'} a una audiencia expedita con decisión" if es else f"; {_fig(eh)} went to an expedited hearing with a decision")
                if ch:
                    t += (f", y {_fig(ch)} {'ordenó' if ch == 1 else 'ordenaron'} un cambio de ubicación" if es else f", and {_fig(ch)} ordered a change of placement")
            s3.append(t[0].upper() + t[1:] + ".")
    block("Demandas de debido proceso" if es else "Due process complaints", s3, "s-disp-dpc")

    if es:
        gl = f' <a href="{guide}">Qué significan estas cifras</a>.' if guide else ""
        intro = (f"<p>Año escolar {E(y)} (del 1 de julio al 30 de junio). Cuando una familia y una escuela no están de acuerdo sobre la educación especial de un niño, "
                 f"IDEA ofrece varias maneras de resolverlo: una queja escrita ante el estado, la mediación y una demanda de debido proceso, que puede llevar a una audiencia. "
                 f"Estas cifras son de todo el estado.{gl}</p>")
        note = ("<p class=\"note\">Qué no muestran estas cifras: quién presentó cada caso, de qué se trataba ni quién tenía la razón. "
                "Las cifras dependen del tamaño del estado y de sus propios procedimientos, así que una cifra más alta no quiere decir por sí sola que haya más problemas. "
                "Solo cuentan los casos que empezaron durante el año.</p>")
        src = (f'<p class="source">Fuente: Departamento de Educación de EE. UU., datos de resolución de disputas de IDEA, Parte B, {E(y)}. '
               f'<a href="{base}acerca-de-los-datos/">Sobre los datos</a></p>')
        h2 = "Quejas, mediación y audiencias"
    else:
        gl = f' <a href="{guide}">What these numbers mean</a>.' if guide else ""
        intro = (f"<p>School year {E(y)} (July 1 to June 30). When a family and a school disagree about a child's special education, IDEA offers several ways to resolve it: "
                 f"a written complaint to the state, mediation, and a due process complaint, which can lead to a hearing. These counts are for the whole state.{gl}</p>")
        note = ("<p class=\"note\">What these counts cannot show: who filed each case, what it was about, or who was right. "
                "Counts depend on the state's size and its own procedures, so a higher count does not by itself mean more problems. "
                "Only cases that started during the year are counted.</p>")
        src = (f'<p class="source">Source: U.S. Department of Education, IDEA Part B Dispute Resolution data, {E(y)}. '
               f'<a href="{base}methods/#sources">About the sources</a></p>')
        h2 = "Complaints, mediation, and hearings"
    exp = explain(*TERM_KEYS) if explain else ""
    return (f'\n<section aria-labelledby="s-disp" class="disp-sec">\n  <h2 id="s-disp">{E(h2)}</h2>\n  {intro}\n  {"".join(parts)}\n  {exp}{note}\n  {src}\n</section>')
