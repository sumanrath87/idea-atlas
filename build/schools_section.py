"""Schools in this district, and English learners with IEPs: two district-page sections in English and Spanish.

Reads clean/output/schools.csv.gz and clean/output/el_iep.csv (made by clean/schools.py from the Civil Rights
Data Collection 2023-24).

Schools: a plain HTML table inside a collapsed <details>, so it is in the page for search engines and works without
scripts. Up to 40 schools, largest first; for bigger districts the page says how many more there are and points to the
full school list on the download page (written here by write_download). Each row: the school and its grades (row
header), students, students with IEPs per 100 students, out-of-school suspension per 100 students with IEPs, and
students with IEPs physically restrained (a count, since the numbers are small). A rate needs at least 10 students
in its group, otherwise a dash.

English learners with IEPs: English learners per 100 students with IEPs, beside English learners per 100 students,
the state's typical district, and an "In other words" line. Its own short section right after "Who is served",
because it describes who is served but needs its own comparison and caution, which would crowd that section.
"""
from __future__ import annotations

import html
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
E = html.escape
MAX_ROWS = 40
MIN_N = 10
_SCH: dict[str, list] = {}
_EL: dict[str, dict] = {}
_EL_MED: dict[str, float] = {}
_EL_VALS: dict[str, list] = {}
_NICE = [lambda s: s]
_DL = [""]   # file name of the full school list on the download page, once written


def load(states: dict[str, str] | None = None, nice=None) -> None:
    """Read both files once. states maps leaid -> two-letter state (typical figures); nice tidies all-capital names."""
    if nice:
        _NICE[0] = nice
    p = ROOT / "clean/output/schools.csv.gz"
    if p.exists():
        s = pd.read_csv(p, dtype=str, keep_default_na=False)
        for lid, g in s.groupby("leaid", sort=False):
            _SCH[lid] = list(g[["name", "grades", "enr", "iep", "oos", "rphys"]].itertuples(index=False, name=None))
    q = ROOT / "clean/output/el_iep.csv"
    if q.exists():
        a = pd.read_csv(q, dtype={"leaid": str})
        for r in a.itertuples(index=False):
            _EL[r.leaid] = r._asdict()
        if states:
            a["st"] = a.leaid.map(states)
            ok = a[a.el_status.isin(["ok", "ok_partial"]) & a.el_iep_share.notna()]
            for st, g in ok.groupby("st"):
                _EL_VALS[st] = [float(x) for x in g.el_iep_share]
                if len(g) >= 5:
                    _EL_MED[st] = round(float(g.el_iep_share.median()), 1)


def _num(v: str):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _f(v: float) -> str:
    return f"{v:,.1f}"


def _cnt(v: str, es: bool) -> str:
    if v == "withheld":
        return "retenido" if es else "withheld"
    x = _num(v)
    return ("no se informó" if es else "not reported") if x is None else f"{int(x):,}"


def _rate(a: str, b: str, es: bool) -> str:
    """a per 100 b; a dash when the group has fewer than 10 students."""
    if "withheld" in (a, b):
        return "retenido" if es else "withheld"
    x, y = _num(a), _num(b)
    if x is None or y is None:
        return "no se informó" if es else "not reported"
    if y < MIN_N:
        return "—"
    return _f(100 * x / y)


def _grades(g: str, es: bool) -> str:
    if not g:
        return ""
    if g == "Ungraded":
        return "Sin grados" if es else "Ungraded"
    g = g.replace("-", "–")
    return (f"Grados {g}" if es else f"Grades {g}") if ("–" in g or "," in g) else (f"Grado {g}" if es else f"Grade {g}")


# ---------------------------------------------------------------- schools

def section(leaid: str, lang: str, name: str, base: str) -> str:
    """The "Schools in this district" <section>, or "" when the district reported no schools with students.
    base: the site root for this language (Spanish pages pass BASE + "es/"); the download page is on the English root."""
    rows = _SCH.get(leaid)
    if not rows:
        return ""
    es = lang == "es"
    n, shown = len(rows), rows[:MAX_ROWS]
    root = base[:-3] if base.endswith("es/") else base
    nm = E(name)
    more = n - len(shown)
    if es:
        h2 = "Escuelas de este distrito"
        cnt = "1 escuela" if n == 1 else f"{n:,} escuelas"
        lead = (f"<p>Año escolar 2023–24. {nm} informó {cnt} con estudiantes de kínder a 12.º grado. La tabla muestra, para cada escuela, cuántos estudiantes tiene, "
                f"cuántos de cada 100 tienen un IEP y con qué frecuencia los estudiantes con IEP fueron suspendidos fuera de la escuela o sujetados físicamente"
                + (", empezando por la más grande." if n > 1 else ".") + "</p>")
        if more:
            lead += (f'<p>Aquí aparecen las {MAX_ROWS} escuelas más grandes. Las otras {more:,} están en la '
                     f'<a href="{root}download/#schools">lista completa de escuelas</a> de la página de descargas (en inglés).</p>')
        summ = (f"Ver las {len(shown)} escuelas más grandes" if more else "Ver la escuela" if n == 1 else f"Ver las {n:,} escuelas")
        cap = f"Escuelas de {name}, de la más grande a la más pequeña, 2023–24"
        head = ["Escuela y grados", "Estudiantes", "Con IEP, por cada 100 estudiantes", "Suspendidos fuera de la escuela, por cada 100 estudiantes con IEP",
                "Estudiantes con IEP sujetados físicamente"]
        hint = "Una raya (—) quiere decir que el grupo tiene menos de 10 estudiantes, así que no se calcula una tasa."
        note = ("<p class=\"note\">Qué no muestran estas cifras: en una sola escuela, los grupos son pequeños, así que un estudiante más o menos puede cambiar mucho una tasa, "
                "y las cifras de un solo año pueden subir o bajar bastante de un año a otro. Cuentan lo que las escuelas informaron, no por qué ocurrió. "
                "«Retenido» quiere decir que la cifra se mantuvo en privado, y «no se informó» quiere decir que la escuela no la dio. "
                "Si tiene preguntas sobre la escuela de su hijo o hija, puede pedirle los datos a la escuela o hablar con el equipo del IEP.</p>")
        src = (f'<p class="source">Fuente: Civil Rights Data Collection (Colección de Datos de Derechos Civiles), 2023–24, datos de cada escuela. '
               f'<a href="{base}acerca-de-los-datos/">Sobre los datos</a></p>')
    else:
        h2 = "Schools in this district"
        cnt = "1 school" if n == 1 else f"{n:,} schools"
        lead = (f"<p>School year 2023–24. {nm} reported {cnt} with students in kindergarten to grade 12. The table shows, for each school, how many students it has, "
                f"how many of every 100 have IEPs, and how often students with IEPs were suspended out of school or physically restrained"
                + (", largest school first." if n > 1 else ".") + "</p>")
        if more:
            lead += (f'<p>The {MAX_ROWS} largest schools are listed here. The other {more:,} are in the '
                     f'<a href="{root}download/#schools">full school list</a> on the download page.</p>')
        summ = (f"Show the {len(shown)} largest schools" if more else "Show the school" if n == 1 else f"Show all {n:,} schools")
        cap = f"Schools in {name}, largest first, 2023–24"
        head = ["School and grades", "Students", "With IEPs, per 100 students", "Suspended out of school, per 100 students with IEPs",
                "Students with IEPs physically restrained"]
        hint = "A dash (—) means the group has fewer than 10 students, so no rate is worked out."
        note = ("<p class=\"note\">What these figures cannot show: groups at a single school are small, so one student more or fewer can change a rate a lot, "
                "and one year’s figures can swing up or down from year to year. They count what schools reported, not why it happened. "
                "“Withheld” means the figure was kept private, and “not reported” means the school did not give it. "
                "If you have questions about your child’s school, you can ask the school for its figures or talk with the IEP team.</p>")
        src = (f'<p class="source">Source: Civil Rights Data Collection, 2023–24, school-level files. '
               f'<a href="{base}methods/#sources">About the sources</a></p>')
    body = []
    short = (["Estudiantes", "Con IEP, por cada 100", "Suspendidos, por cada 100 con IEP", "Sujetados físicamente"] if es
             else ["Students", "With IEPs, per 100", "Suspended, per 100 with IEPs", "Physically restrained"])
    for sname, gr, enr, iep, oos, rp in shown:
        g = _grades(gr, es)
        g = f'<span class="sg">{E(g)}</span>' if g else ""
        vals = [_cnt(enr, es), _rate(iep, enr, es), _rate(oos, iep, es), _cnt(rp, es)]
        e_, i_, o_, r_ = _num(enr), _num(iep), _num(oos), _num(rp)
        # Numbers for the sorter (atlas.js); empty when there is no figure, so those rows sort last.
        nums = [e_, 100 * i_ / e_ if (e_ and i_ is not None and e_ >= MIN_N) else None,
                100 * o_ / i_ if (i_ and o_ is not None and i_ >= MIN_N) else None, r_]
        dv = lambda x: "" if x is None else f"{x:.4f}".rstrip("0").rstrip(".")
        tds = "".join(f'<td data-label="{E(short[i])}" data-v="{dv(nums[i])}">{v}</td>' for i, v in enumerate(vals))
        body.append(f'<tr><th scope="row">{E(_NICE[0](sname))}{g}</th>{tds}</tr>')
    th = "".join(f'<th scope="col">{E(h)}</th>' for h in head)
    table = (f'<div class="table-wrap" role="region" tabindex="0" aria-labelledby="sch-cap"><table class="profile sch" data-sort="{'es' if es else 'en'}">'
             f'<caption id="sch-cap">{E(cap)}</caption><thead><tr>{th}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')
    import meaning
    mrows = []
    for sname, gr, enr, iep, oos, rp in rows:
        e_, i_, o_, r_ = _num(enr), _num(iep), _num(oos), _num(rp)
        share = 100 * i_ / e_ if (e_ and i_ is not None and e_ >= MIN_N) else None
        osh = 100 * o_ / i_ if (i_ and o_ is not None and i_ >= MIN_N) else None
        mrows.append((_NICE[0](sname), e_ or 0, share, osh, r_))
    lead += meaning.schools_card(mrows, es, leaid)
    det = f'<details class="full sch-d"><summary>{E(summ)}</summary><p class="hint">{E(hint)}</p>{table}</details>'
    return f'<section aria-labelledby="s-sch" class="sch-sec"><h2 id="s-sch">{h2}</h2>{lead}{det}{note}{src}</section>'


# ---------------------------------------------------------------- English learners with IEPs

def _times(a: float, b: float, es: bool) -> str | None:
    import support_section
    return support_section._times(a, b, es)


def el_section(leaid: str, lang: str, state: str, st_name: str, base: str) -> str:
    """The "English learners with IEPs" <section>, or "" when there is no usable figure or no English learners."""
    d = _EL.get(leaid)
    if not d or str(d.get("el_status")) not in ("ok", "ok_partial") or pd.isna(d.get("el_iep_share")):
        return ""
    if not d["el"] and not d["iep_el"]:
        return ""   # no English learners reported: nothing to compare
    es = lang == "es"
    a, b = float(d["el_iep_share"]), d["el_share"]
    b = None if pd.isna(b) else float(b)
    med = _EL_MED.get(state)
    tw = _times(a, b, es) if (b and d["iep_el"] >= 5 and d["el"] >= MIN_N) else None
    ep = d["elprog_share"]
    S = E(st_name)
    from plain_words import ev, versus
    if es:
        s1 = (f"<span class=\"fig\">Ninguno</span> de los estudiantes con IEP aprende inglés." if not d["iep_el"] else
              f"Alrededor de <span class=\"fig\">{_f(a)}</span> de cada 100 estudiantes con IEP están aprendiendo inglés{ev(a, True)}.")
        s1 += versus(a, med, st_name, True)
        lines = [s1]
        if b is not None:
            s2 = f"Entre todos los estudiantes del distrito, alrededor de <span class=\"fig\">{_f(b)}</span> de cada 100 están aprendiendo inglés{ev(b, True)}."
            if tw:
                s2 += f" Es decir, los estudiantes que aprenden inglés tienen un IEP {tw} los estudiantes en general."
            elif 0 < d["iep_el"] < 5:
                s2 += " Con tan pocos casos, uno más o uno menos cambiaría mucho esta cifra."
            lines.append(s2)
        if not pd.isna(ep):
            lines.append(f"De los estudiantes con IEP que aprenden inglés, alrededor de <span class=\"fig\">{_f(float(ep))}</span> de cada 100 "
                         f"estaban inscritos en un programa para aprender inglés{ev(float(ep), True)}.")
        h2 = "Estudiantes con IEP que aprenden inglés"
        intro = ("<p>Año escolar 2023–24. Un estudiante que está aprendiendo inglés también puede tener una discapacidad, y tiene derecho a recibir ayuda con el inglés "
                 "y educación especial al mismo tiempo.</p>")
        note = ("<p class=\"note\">Qué no muestran estas cifras: no dicen si cada estudiante recibe la ayuda que necesita. Aprender inglés no es una discapacidad, "
                "pero a veces una discapacidad pasa desapercibida porque se confunde con el aprendizaje del idioma, así que tanto una cifra alta como una baja pueden merecer preguntas. "
                "Si el inglés no es su primer idioma, puede pedir un intérprete para las reuniones del IEP.</p>")
        src = (f'<p class="source">Fuente: Civil Rights Data Collection (Colección de Datos de Derechos Civiles), 2023–24, sumada de todas las escuelas del distrito. '
               f'<a href="{base}acerca-de-los-datos/">Sobre los datos</a></p>')
        partial = " Algunas escuelas no informaron, así que la cifra del distrito puede estar incompleta."
    else:
        s1 = (f"<span class=\"fig\">None</span> of the students with IEPs are English learners." if not d["iep_el"] else
              f"About <span class=\"fig\">{_f(a)}</span> of every 100 students with IEPs are English learners{ev(a, False)}.")
        s1 += versus(a, med, st_name, False)
        lines = [s1]
        if b is not None:
            s2 = f"Among all students in the district, about <span class=\"fig\">{_f(b)}</span> of every 100 are English learners{ev(b, False)}."
            if tw:
                s2 += f" In other words, English learners have IEPs {tw} students overall."
            elif 0 < d["iep_el"] < 5:
                s2 += " With so few cases, one more or one fewer would change this figure a lot."
            lines.append(s2)
        if not pd.isna(ep):
            lines.append(f"Of the English learners with IEPs, about <span class=\"fig\">{_f(float(ep))}</span> of every 100 "
                         f"were enrolled in a program to learn English{ev(float(ep), False)}.")
        h2 = "English learners with IEPs"
        intro = ("<p>School year 2023–24. A student who is still learning English can also have a disability, and has a right to help with English "
                 "and to special education at the same time.</p>")
        note = ("<p class=\"note\">What these figures cannot show: they do not say whether each student gets the help they need. Learning English is not a disability, "
                "but a disability is sometimes missed because it is mistaken for learning the language, so both a high and a low figure can be worth asking about. "
                "If English is not your first language, you can ask for an interpreter at IEP meetings.</p>")
        src = (f'<p class="source">Source: Civil Rights Data Collection, 2023–24, summed over all of the district’s schools. '
               f'<a href="{base}methods/#sources">About the sources</a></p>')
        partial = " Some schools did not report, so the district's figure may be incomplete."
    if str(d.get("el_status")) == "ok_partial":
        lines[0] += partial
    lis = "".join(f"<li>{x}</li>" for x in lines)
    # Making sense of this: the meaning engine, with the comparison to all students as its own sentence
    import meaning
    side = ""
    if b is not None and d["iep_el"] >= 5 and d["el"] >= MIN_N and b > 0:
        r = a / b
        if es:
            side = ("Entre todos los estudiantes del distrito, la proporción que aprende inglés es casi la misma, así que tener un IEP no es ni más ni menos común entre ellos." if 0.8 <= r <= 1.25 else
                    "Entre todos los estudiantes del distrito, la proporción que aprende inglés es mayor, así que los estudiantes que aprenden inglés tienen un IEP con menos frecuencia que los demás." if r < 0.8 else
                    "Entre todos los estudiantes del distrito, la proporción que aprende inglés es menor, así que los estudiantes que aprenden inglés tienen un IEP con más frecuencia que los demás.")
        else:
            side = ("Among all students the English learner share is about the same, so having an IEP is no more or less common among English learners." if 0.8 <= r <= 1.25 else
                    "Among all students the English learner share is larger, so English learners have IEPs less often than other students." if r < 0.8 else
                    "Among all students the English learner share is smaller, so English learners have IEPs more often than other students.")
    card = meaning.card("el_iep", meaning.Facts(v=a, group=("students with IEPs", "estudiantes con IEP"), st_name=st_name,
                                                state_vals=_EL_VALS.get(state, []), side=side, leaid=leaid), es) if d["iep_el"] else ""
    bars = []
    rowsb = [((("Estudiantes con IEP" if es else "Students with IEPs"), a, False)),
             ((("Todos los estudiantes" if es else "All students"), b, True)),
             (((f"Típico en {st_name}, estudiantes con IEP") if es else f"Typical in {st_name}, students with IEPs"), med, True)]
    rowsb = [x for x in rowsb if x[1] is not None]
    if len(rowsb) > 1 and d["iep_el"]:
        mx = max(max(x[1] for x in rowsb) * 1.1, 5.0)
        for lab, v, ctx in rowsb:
            bars.append(f'<li{" class=\"acc-ctx\"" if ctx else ""}><span class="hl">{E(lab)}</span><span class="ht"><span style="width:{100 * v / mx:.1f}%"></span></span>'
                        f'<span class="hv">{_f(v)}</span></li>')
    cap = ("Estudiantes que aprenden inglés por cada 100, 2023–24" if es else "English learners per 100 students, 2023–24")
    fig = (f'<figure class="chart" aria-hidden="true"><figcaption>{E(cap)}</figcaption><div class="chart-body">'
           f'<ul class="hbars acc">{"".join(bars)}</ul></div></figure>') if bars else ""
    return (f'<section aria-labelledby="s-el" class="sup-sec el-sec"><h2 id="s-el">{h2}</h2>{intro}{card}<ul class="plain">{lis}</ul>'
            f'{fig}{note}{src}</section>')


def el_faq(leaid: str, lang: str, name: str) -> tuple[str, str] | None:
    """One question and answer for the page's common questions and its FAQ structured data."""
    d = _EL.get(leaid)
    if not d or str(d.get("el_status")) not in ("ok", "ok_partial") or pd.isna(d.get("el_iep_share")) or pd.isna(d.get("el_share")):
        return None
    if not d["iep_el"] or not d["el"]:
        return None
    a, b = float(d["el_iep_share"]), float(d["el_share"])
    if lang == "es":
        return (f"¿Cuántos estudiantes con IEP de {name} están aprendiendo inglés?",
                f"En 2023–24, alrededor de {_f(a)} de cada 100 estudiantes con IEP de {name} estaban aprendiendo inglés, "
                f"frente a {_f(b)} de cada 100 de todos los estudiantes del distrito.")
    return (f"How many students with IEPs in {name} are English learners?",
            f"In 2023–24, about {_f(a)} of every 100 students with IEPs in {name} were English learners, "
            f"compared with {_f(b)} of every 100 students in the district.")


def faq(leaid: str, lang: str, name: str) -> tuple[str, str] | None:
    """Schools: how many schools, and the largest, for the page's common questions."""
    rows = _SCH.get(leaid)
    if not rows or len(rows) < 2:
        return None
    big = _NICE[0](rows[0][0])
    n = len(rows)
    if lang == "es":
        return (f"¿Cuántas escuelas tiene {name}?",
                f"En 2023–24, {name} informó {n:,} escuelas con estudiantes de kínder a 12.º grado. La más grande era {big}.")
    return (f"How many schools does {name} have?",
            f"In 2023–24, {name} reported {n:,} schools with students in kindergarten to grade 12. The largest was {big}.")


# ---------------------------------------------------------------- download

def write_download(dl: Path, version: str, names: dict[str, tuple[str, str]] | None = None) -> str:
    """Write the full school list to the download folder as a zip. names maps leaid -> (district name, state)."""
    p = ROOT / "clean/output/schools.csv.gz"
    if not p.exists():
        return ""
    s = pd.read_csv(p, dtype=str, keep_default_na=False)
    if names:
        s.insert(1, "state", s.leaid.map(lambda x: names.get(x, ("", ""))[1]))
        s.insert(1, "district", s.leaid.map(lambda x: names.get(x, ("", ""))[0]))
    s = s.rename(columns={"combokey": "school_id", "name": "school", "enr": "students_enrolled", "iep": "students_with_ieps",
                          "oos": "students_with_ieps_out_of_school_suspension", "rphys": "students_with_ieps_physically_restrained"})
    fn = f"idea-atlas-schools-v{version}.zip"
    with zipfile.ZipFile(dl / fn, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"idea-atlas-schools-v{version}.csv", s.to_csv(index=False))
    _DL[0] = fn
    return fn


def download_html(base: str) -> str:
    """The block on the download page, or "" when the school list was not written."""
    if not _DL[0]:
        return ""
    return (f'<h2 id="schools">School list</h2>\n<p>Every school in the Civil Rights Data Collection 2023–24 with students in kindergarten to grade 12, one row per school: '
            f'its district (<code>leaid</code>), grades, students enrolled, students with IEPs, students with IEPs given one or more out-of-school suspensions, '
            f'and students with IEPs physically restrained. “withheld” means the figure was kept private; a blank means it was not reported.</p>\n'
            f'<p><a class="button" href="{base}download/{_DL[0]}" download>Download {E(_DL[0])}</a></p>\n')
