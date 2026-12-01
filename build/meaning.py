"""The meaning engine: turns a section's figures into one plain paragraph that says what they really mean.

Every section hands the engine the same kind of facts, and the engine writes, in English or Spanish:
  1. a picture of the number at human scale ("In a group of 25 preschoolers with IEPs, that would be about 21.")
  2. where the district stands among the districts of its state ("higher than about 8 in 10 New Jersey districts")
  3. how it has moved, when a trend is given
  4. how sure the reader can be (small groups, withheld cells)
  5. what the figure can and cannot mean, from the topic's own text, never a verdict on the district
  6. one question a family could ask
and the section shows it in a "Making sense of this" card.

Nothing here invents a cause. The interpretive text for each topic is written once in TOPICS, in both languages,
and is general: what the measure is about and why both a high and a low figure can be worth a question.
"""
from __future__ import annotations

import bisect
import html
from dataclasses import dataclass, field

E = html.escape


@dataclass
class Facts:
    v: float                                  # the district's figure, per 100 of the group
    group: tuple[str, str]                    # who the 100 are: ("preschoolers with IEPs", "niños de preescolar con IEP")
    st_name: str = ""
    state_vals: list[float] = field(default_factory=list)   # the same figure for every district in the state with a full figure
    n: int | None = None                      # how many are in the group (for the small-numbers warning)
    minimum: bool = False                     # part of the figure was withheld, so it is a floor
    trend: tuple[str, float, str, float] | None = None       # (first year, value, last year, value)
    side: str = ""                            # optional: a second figure the topic compares against, already in words
    leaid: str = ""                           # the district, so the text can name it (NAMES is filled by the build)
    unit: str = "per100"


# Each topic: what "more" and "fewer" can mean, in neutral words, and a question. {S} is the state name.
TOPICS = {
    "pre_reg": dict(deg=("far ", "muchos "),
        en=dict(hi="In {P}, {deg}more preschoolers with IEPs spend their days alongside children without disabilities than in most {S} districts.",
                lo="In {P}, {deg}fewer preschoolers with IEPs spend their days in a regular early childhood program than in most {S} districts.",
                mid="In {P}, where preschoolers with IEPs spend their days looks much like most {S} districts.",
                why="A regular early childhood program is a class where at least half of the children do not have disabilities, such as public prekindergarten, Head Start or child care. "
                    "IDEA asks that children with disabilities learn alongside children without disabilities as much as is appropriate for each child, and that applies in preschool too. "
                    "A low figure can reflect how many regular preschool places a community has, not only decisions about individual children, and a high figure says where children are, not how much help they get there. "
                    "Read it beside “Where students learn”, which shows whether the same pattern continues once children start school.",
                ask="Which regular early childhood programs can my child attend, and what support would help my child there?"),
        es=dict(hi="En {P}, {deg}más niños de preescolar con IEP pasan sus días junto a niños sin discapacidades que en la mayoría de los distritos de {S}.",
                lo="En {P}, {deg}menos niños de preescolar con IEP pasan sus días en un programa regular de educación infantil que en la mayoría de los distritos de {S}.",
                mid="En {P}, los lugares donde pasan sus días los niños de preescolar con IEP se parecen a los de la mayoría de los distritos de {S}.",
                why="Un programa regular de educación infantil es una clase en la que al menos la mitad de los niños no tienen discapacidades, como el prekínder público, Head Start o una guardería. "
                    "La ley IDEA pide que los niños con discapacidades aprendan junto a niños sin discapacidades tanto como sea apropiado para cada niño, y eso también vale en preescolar. "
                    "Una cifra baja puede reflejar cuántos lugares de preescolar regular hay en la comunidad, no solo decisiones sobre cada niño, y una cifra alta dice dónde están los niños, no cuánta ayuda reciben allí. "
                    "Léala junto a «Dónde aprenden», que muestra si el mismo patrón sigue cuando los niños empiezan la escuela.",
                ask="¿En qué programas regulares de educación infantil puede participar mi hijo o hija, y qué apoyos le ayudarían allí?")),
    "el_iep": dict(deg=("much ", "mucho "),
        en=dict(hi="In {P}, a {deg}larger share of students with IEPs are English learners than in most {S} districts.",
                lo="In {P}, a {deg}smaller share of students with IEPs are English learners than in most {S} districts.",
                mid="In {P}, the share of students with IEPs who are English learners is close to most {S} districts.",
                why="Much of this figure follows how many English learners live in the district, so the more telling comparison is with all students, in the paragraph above. "
                    "When English learners have IEPs much less often than other students, a disability may be going unnoticed because it is mistaken for learning the language; "
                    "when they have IEPs much more often, learning English may be mistaken for a disability. The numbers alone cannot say which, if either, is happening. "
                    "Read it beside “Who is served”, which shows how many of all students in the district have IEPs.",
                ask="When my child is evaluated, how does the school tell the difference between learning English and a disability?"),
        es=dict(hi="En {P}, una proporción {deg}mayor de los estudiantes con IEP aprende inglés que en la mayoría de los distritos de {S}.",
                lo="En {P}, una proporción {deg}menor de los estudiantes con IEP aprende inglés que en la mayoría de los distritos de {S}.",
                mid="En {P}, la proporción de estudiantes con IEP que aprenden inglés se parece a la de la mayoría de los distritos de {S}.",
                why="Esta cifra depende en gran parte de cuántos estudiantes que aprenden inglés viven en el distrito, así que la comparación más reveladora es con todos los estudiantes, en el párrafo anterior. "
                    "Cuando los estudiantes que aprenden inglés tienen un IEP con mucha menos frecuencia que los demás, una discapacidad puede estar pasando desapercibida porque se confunde con aprender el idioma; "
                    "cuando lo tienen con mucha más frecuencia, aprender inglés puede estar confundiéndose con una discapacidad. Las cifras por sí solas no pueden decir cuál de las dos cosas ocurre, si es que ocurre alguna. "
                    "Léala junto a «Quiénes reciben servicios», que muestra cuántos de todos los estudiantes del distrito tienen un IEP.",
                ask="Cuando evalúan a mi hijo o hija, ¿cómo distingue la escuela entre aprender inglés y tener una discapacidad?")),
}

NAMES: dict[str, str] = {}   # leaid -> district name, set once by build/site.py

LAB = {"en": ("Making sense of this", "A question you could ask"), "es": ("Para entender estas cifras", "Una pregunta que puede hacer")}


def _one(v: float) -> str:
    return f"{v:,.1f}"


def picture(v: float, group: tuple[str, str], es: bool) -> str:
    """The number at human scale: a group of 25, or of 100 when 25 would round to nothing."""
    size = 25 if v * 25 / 100 >= 1 else 100
    k = round(v * size / 100)
    g = group[1] if es else group[0]
    if k == 0:
        return (f"En un grupo de {size} {g}, eso sería menos de uno." if es else f"In a group of {size} {g}, that would be fewer than one.")
    if es:
        return f"En un grupo de {size} {g}, eso sería {'alrededor de ' if k != v * size / 100 else ''}{k}."
    return f"In a group of {size} {g}, that would be {'about ' if k != v * size / 100 else ''}{k}."


def standing(v: float, vals: list[float], st_name: str, es: bool) -> tuple[str, str]:
    """('higher than about 8 in 10 New Jersey districts', 'hi'|'lo'|'mid'), or ('', '') with too few districts."""
    vals = sorted(x for x in vals if x == x)
    if len(vals) < 10:
        return "", ""
    below = bisect.bisect_left(vals, v) / len(vals)
    above = 1 - bisect.bisect_right(vals, v) / len(vals)
    S = E(st_name)
    if below >= 0.6:
        k = round(below * 10)
        if k >= 10:
            return (f"más alta que en casi todos los distritos de {S}" if es else f"higher than in nearly every {S} district"), "hi"
        return (f"más alta que en aproximadamente {k} de cada 10 distritos de {S}" if es else f"higher than in about {k} in 10 {S} districts"), "hi"
    if above >= 0.6:
        k = round(above * 10)
        if k >= 10:
            return (f"más baja que en casi todos los distritos de {S}" if es else f"lower than in nearly every {S} district"), "lo"
        return (f"más baja que en aproximadamente {k} de cada 10 distritos de {S}" if es else f"lower than in about {k} in 10 {S} districts"), "lo"
    return (f"cerca del medio de los distritos de {S}" if es else f"near the middle of {S} districts"), "mid"


def paragraph(topic: str, f: Facts, es: bool) -> list[str]:
    """Two paragraphs, as HTML text: what the numbers show, then what they can and cannot mean."""
    t = TOPICS[topic]["es" if es else "en"]
    S = E(f.st_name)
    out = []
    pos, band = standing(f.v, f.state_vals, f.st_name, es) if not f.minimum else ("", "")
    P = E(NAMES.get(f.leaid, "")) or ("este distrito" if es else "this district")
    vals = sorted(x for x in f.state_vals if x == x)
    strong = False
    if band and vals:
        share_below = bisect.bisect_left(vals, f.v) / len(vals)
        share_above = 1 - bisect.bisect_right(vals, f.v) / len(vals)
        strong = (share_below >= 0.9) if band == "hi" else (share_above >= 0.9) if band == "lo" else False
    deg = (TOPICS[topic].get("deg", ("far ", "muchos "))[1 if es else 0]) if strong else ""
    if band:
        out.append(t[band].format(S=S, P=P, deg=deg))
    if f.unit == "per100":
        out.append(picture(f.v, f.group, es))
    if pos:
        sent = f"Esa cifra es {pos}" if es else f"That figure is {pos}"
        med = vals[len(vals) // 2] if len(vals) % 2 else (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2 if vals else None
        if med and med > 0 and not f.minimum:
            _one_ = (lambda x: f"${x:,.0f}") if f.unit == "usd" else _one
            r = f.v / med
            if r >= 1.8:
                sent += (f", y alrededor de {round(r)} veces la del distrito típico ({_one_(med)})" if es and r >= 2.5 else
                         f", y casi el doble que la del distrito típico ({_one_(med)})" if es else
                         f", and about {round(r)} times the typical district ({_one_(med)})" if r >= 2.5 else
                         f", and nearly twice the typical district ({_one_(med)})")
            elif r <= 0.55 and f.unit == "per100":
                sent += (f", y cerca de la mitad o menos que la del distrito típico ({_one_(med)})" if es else
                         f", and about half or less of the typical district ({_one_(med)})")
            else:
                sent += f" (el distrito típico: {_one_(med)})" if es else f" (typical district: {_one_(med)})"
        out.append(sent + ".")
    if f.side:
        out.append(f.side)
    if f.trend:
        y0, a, y1, b = f.trend
        d = b - a
        if abs(d) < max(0.1 * max(abs(a), 0.1), 0.5):
            out.append(f"Ha cambiado poco desde {y0}." if es else f"It has changed little since {y0}.")
        else:
            out.append((f"Era {_one(a)} en {y0}, así que {'ha subido' if d > 0 else 'ha bajado'}." if es
                        else f"It was {_one(a)} in {y0}, so it has {'risen' if d > 0 else 'fallen'}."))
    if f.minimum:
        out.append("Parte de la cifra se retuvo para proteger la privacidad, así que el número real puede ser más alto." if es
                   else "Part of the figure was withheld to protect privacy, so the true number may be higher.")
    elif f.n is not None and f.n < 30:
        out.append((f"Como solo se cuentan {f.n} {f.group[1]}, unos pocos más o menos cambiarían mucho esta cifra." if es
                    else f"Because only {f.n} {f.group[0]} are counted, a few more or fewer would move this figure a lot."))
    return [" ".join(out), t["why"]]


def raw_card(paras: list[str], ask: str, es: bool, leaid: str = "") -> str:
    lab, q = LAB["es" if es else "en"]
    nm = NAMES.get(leaid, "")
    if nm:
        lab = f"¿Qué significan estas cifras para {nm}?" if es else f"What do these numbers mean for {nm}?"
    paras = [x for x in paras if x]
    if not paras:
        return ""
    body = "".join(f'<p class="mk-p">{x}</p>' for x in paras)
    return (f'<aside class="mk" aria-label="{E(lab)}"><h3 class="mk-l">{E(lab)}</h3>{body}'
            + (f'<p class="mk-q"><span class="mk-k">{q}:</span> <q>{ask}</q></p>' if ask else "") + '</aside>')


def card(topic: str, f: Facts, es: bool) -> str:
    """The 'Making sense of this' card: the paragraph, then a question to ask."""
    return raw_card(paragraph(topic, f, es), TOPICS[topic]["es" if es else "en"].get("ask", ""), es, f.leaid)


def schools_card(rows: list[tuple[str, float, float, float | None, float | None]], es: bool, leaid: str = "") -> str:
    """Making sense of a district's school list. rows: (school, students, iep_share or None, oos_share or None, restrained count or None),
    only schools whose groups are big enough for a rate (10 or more). Says how much schools differ, where suspensions
    and restraint were reported, and why schools in one district can differ."""
    allsh = [(n, s) for n, _, s, _, _ in rows if s is not None]
    special = [n for n, s in allsh if s >= 80]          # schools where nearly everyone has an IEP: special education schools
    sh = [(n, s) for n, s in allsh if s < 80]
    if len(sh) < 3:
        return ""
    lo, hi = min(sh, key=lambda x: x[1]), max(sh, key=lambda x: x[1])
    out = []

    def kid(v: float) -> str:
        k = round(v / 4)
        return ("menos de 1" if es else "fewer than 1") if k == 0 else str(k)
    if es:
        out.append(f"Las escuelas de este distrito son muy distintas entre sí. En {E(lo[0])}, alrededor de {_one(lo[1])} de cada 100 estudiantes tienen un IEP; "
                   f"en {E(hi[0])}, alrededor de {_one(hi[1])}. En un salón de 25, eso sería {kid(lo[1])} frente a cerca de {kid(hi[1])}." if hi[1] - lo[1] >= 5 else
                   f"Las escuelas de este distrito se parecen bastante: en todas, entre {_one(lo[1])} y {_one(hi[1])} de cada 100 estudiantes tienen un IEP.")
    else:
        out.append(f"Schools in this district differ a lot. At {E(lo[0])}, about {_one(lo[1])} of every 100 students have IEPs; "
                   f"at {E(hi[0])}, about {_one(hi[1])}. In a class of 25, that is {kid(lo[1])} compared with about {kid(hi[1])}." if hi[1] - lo[1] >= 5 else
                   f"Schools in this district are fairly alike: at each one, between {_one(lo[1])} and {_one(hi[1])} of every 100 students have IEPs.")
    if special:
        nm = E(special[0]) + ((" y otra escuela" if len(special) == 2 else f" y otras {len(special) - 1} escuelas") if es else (" and one other school" if len(special) == 2 else f" and {len(special) - 1} other schools")) if len(special) > 1 else E(special[0])
        out.append(f"En {nm}, casi todos los estudiantes tienen un IEP, como ocurre en una escuela de educación especial." if es
                   else f"At {nm}, nearly every student has an IEP, as at a special education school.")
    oo = [(n, x) for n, _, _, x, _ in rows if x is not None]
    some = [t for t in oo if t[1] > 0]
    if oo:
        if not some:
            if len(oo) == 1:
                out.append("La única escuela con una cifra no informó suspensiones fuera de la escuela de estudiantes con IEP." if es
                           else "The one school with a figure reported no out-of-school suspensions of students with IEPs.")
            else:
                out.append(f"Ninguna de las {len(oo)} escuelas con una cifra informó suspensiones fuera de la escuela de estudiantes con IEP." if es
                           else f"None of the {len(oo)} schools with a figure reported an out-of-school suspension of a student with IEPs.")
        else:
            top = max(some, key=lambda t: t[1])
            if len(oo) == 1:
                out.append(f"La única escuela con una cifra, {E(top[0])}, informó que {_one(top[1])} de cada 100 estudiantes con IEP fueron suspendidos fuera de la escuela." if es
                           else f"The one school with a figure, {E(top[0])}, reported that {_one(top[1])} of every 100 students with IEPs were suspended out of school.")
                some = []
            if some: out.append((f"{len(some)} de las {len(oo)} escuelas con una cifra {'informó' if len(some) == 1 else 'informaron'} suspensiones fuera de la escuela de estudiantes con IEP; la cifra más alta fue "
                        f"{_one(top[1])} de cada 100 en {E(top[0])}." if es else
                        f"{len(some)} of the {len(oo)} schools with a figure reported out-of-school suspensions of students with IEPs; the highest was "
                        f"{_one(top[1])} of every 100 at {E(top[0])}."))
    rp = [(n, x) for n, _, _, _, x in rows if x is not None]
    tot = sum(x for _, x in rp)
    if rp:
        k = sum(1 for _, x in rp if x > 0)
        out.append((f"Se informó que estudiantes con IEP fueron sujetados físicamente en {k} {'escuela' if k == 1 else 'escuelas'}, {int(tot)} {'estudiante' if tot == 1 else 'estudiantes'} en total." if k and es else
                    f"Physical restraint of students with IEPs was reported at {k} {'school' if k == 1 else 'schools'}, {int(tot)} {'student' if tot == 1 else 'students'} in all." if k else
                    "Ninguna escuela informó que se sujetara físicamente a estudiantes con IEP." if es else
                    "No school reported physically restraining a student with IEPs."))
    why = ("Escuelas del mismo distrito pueden atender a grupos muy distintos. Una escuela puede tener un programa especial que reúne a estudiantes con IEP de todo el distrito, "
           "lo que sube su proporción, y en una escuela pequeña uno o dos estudiantes pueden producir una tasa de suspensiones alta. "
           "La cifra de una escuela dice más cuando se lee junto a las del distrito en «Disciplina y seguridad» y junto a las de otros años. "
           "Las cifras cuentan lo que las escuelas informaron, no por qué ocurrió." if es else
           "Schools in one district can serve very different groups. One school may host a special program that draws students with IEPs from across the district, "
           "which raises its share, and at a small school one or two students can make a suspension rate look high. "
           "A school's figure says most when it is read beside the district's figures in “Discipline and safety” and beside other years. "
           "The figures count what schools reported, not why it happened.")
    out2 = why
    ask = ("¿Tiene la escuela de mi hijo o hija un programa especial, y cómo se comparan allí las suspensiones y las sujeciones con el resto del distrito?" if es else
           "Does my child's school host a special program, and how do its suspension and restraint figures compare with the rest of the district?")
    return raw_card([" ".join(out), out2], ask, es, leaid)


# ---------------------------------------------------------------- the main sections
# The lead measure of each main section. A measure with no entry here still gets a card from generic(), so a new
# data source only has to add an entry to read well; it never has to touch the engine.
TOPICS.update({
    "id_rate": dict(deg=("much ", "mucho "), group=("students", "estudiantes"),
        en=dict(hi="In {P}, a {deg}larger share of students have IEPs than in most {S} districts.",
                lo="In {P}, a {deg}smaller share of students have IEPs than in most {S} districts.",
                mid="In {P}, the share of students with IEPs is close to most {S} districts.",
                why="How many students have IEPs depends on how a district finds and evaluates students, on the students who live there, and on whether it runs programs that draw students from nearby districts. "
                    "A higher figure does not mean more children with disabilities live there, and a lower one does not mean fewer; it can also mean students are identified more or less often. "
                    "Read it beside the federal categories and “Where students learn”, which show what kinds of help those students get.",
                ask="How does the district decide which students to evaluate for special education, and how long does an evaluation take?"),
        es=dict(hi="En {P}, una proporción {deg}mayor de estudiantes tiene un IEP que en la mayoría de los distritos de {S}.",
                lo="En {P}, una proporción {deg}menor de estudiantes tiene un IEP que en la mayoría de los distritos de {S}.",
                mid="En {P}, la proporción de estudiantes con IEP se parece a la de la mayoría de los distritos de {S}.",
                why="Cuántos estudiantes tienen un IEP depende de cómo el distrito identifica y evalúa a los estudiantes, de quiénes viven allí y de si tiene programas que reciben estudiantes de distritos cercanos. "
                    "Una cifra más alta no quiere decir que allí vivan más niños con discapacidades, ni una más baja que vivan menos; también puede indicar que se identifica a los estudiantes con más o menos frecuencia. "
                    "Léala junto a las categorías federales y «Dónde aprenden», que muestran qué tipo de ayuda reciben esos estudiantes.",
                ask="¿Cómo decide el distrito a qué estudiantes evaluar para la educación especial, y cuánto tarda una evaluación?")),
    "env_80plus": dict(deg=("far ", "muchos "), group=("students with IEPs", "estudiantes con IEP"),
        en=dict(hi="In {P}, {deg}more students with IEPs spend most of the school day in general classes than in most {S} districts.",
                lo="In {P}, {deg}fewer students with IEPs spend most of the school day in general classes than in most {S} districts.",
                mid="In {P}, about as many students with IEPs spend most of the school day in general classes as in most {S} districts.",
                why="IDEA expects students with disabilities to learn alongside classmates without disabilities as much as is appropriate for each student, which is why this figure is watched closely. "
                    "It reflects the students a district serves and the services it builds, as well as decisions about individual students. "
                    "A high figure says where students are, not whether they get enough support there. Read it beside the share in separate settings and beside “Leaving school”.",
                ask="What supports would let my child spend more of the day in general classes, and how will the team know they are working?"),
        es=dict(hi="En {P}, {deg}más estudiantes con IEP pasan la mayor parte del día escolar en clases generales que en la mayoría de los distritos de {S}.",
                lo="En {P}, {deg}menos estudiantes con IEP pasan la mayor parte del día escolar en clases generales que en la mayoría de los distritos de {S}.",
                mid="En {P}, más o menos los mismos estudiantes con IEP pasan la mayor parte del día escolar en clases generales que en la mayoría de los distritos de {S}.",
                why="La ley IDEA espera que los estudiantes con discapacidades aprendan junto a compañeros sin discapacidades tanto como sea apropiado para cada estudiante, por eso esta cifra se sigue de cerca. "
                    "Refleja a los estudiantes que atiende el distrito y los servicios que ofrece, además de las decisiones sobre cada estudiante. "
                    "Una cifra alta dice dónde están los estudiantes, no si reciben suficiente apoyo allí. Léala junto a la proporción en lugares separados y junto a «Al terminar la escuela».",
                ask="¿Qué apoyos permitirían que mi hijo o hija pase más tiempo en clases generales, y cómo sabrá el equipo si funcionan?")),
    "grad_regular": dict(deg=("far ", "muchos "), group=("students with IEPs who left school", "estudiantes con IEP que salieron de la escuela"),
        en=dict(hi="In {P}, {deg}more students with IEPs who left school earned a regular diploma than in most {S} districts.",
                lo="In {P}, {deg}fewer students with IEPs who left school earned a regular diploma than in most {S} districts.",
                mid="In {P}, about as many students with IEPs who left school earned a regular diploma as in most {S} districts.",
                why="This counts students with IEPs, ages 14 to 21, who left school during the year and how they left; it is not the four-year graduation rate a state publishes, so the two can differ. "
                    "States set their own diploma rules, and some offer other certificates, which affects the figure. "
                    "When only a few students leave in a year, the figure can swing a lot from one year to the next. Read it beside the share who dropped out.",
                ask="What diploma is my child working toward, and what will it open after high school?"),
        es=dict(hi="En {P}, {deg}más estudiantes con IEP que salieron de la escuela obtuvieron un diploma regular que en la mayoría de los distritos de {S}.",
                lo="En {P}, {deg}menos estudiantes con IEP que salieron de la escuela obtuvieron un diploma regular que en la mayoría de los distritos de {S}.",
                mid="En {P}, más o menos los mismos estudiantes con IEP que salieron de la escuela obtuvieron un diploma regular que en la mayoría de los distritos de {S}.",
                why="Esto cuenta a los estudiantes con IEP, de 14 a 21 años, que salieron de la escuela durante el año y cómo salieron; no es la tasa de graduación de cuatro años que publica el estado, así que las dos pueden ser distintas. "
                    "Cada estado fija sus propias reglas para el diploma, y algunos ofrecen otros certificados, lo que afecta la cifra. "
                    "Cuando salen pocos estudiantes en un año, la cifra puede cambiar mucho de un año a otro. Léala junto a la proporción que abandonó la escuela.",
                ask="¿Qué diploma busca obtener mi hijo o hija, y qué le permitirá hacer después de la secundaria?")),
    "oos_idea": dict(deg=("far ", "mucha "), group=("students with IEPs", "estudiantes con IEP"),
        en=dict(hi="In {P}, students with IEPs were suspended out of school {deg}more often than in most {S} districts.",
                lo="In {P}, students with IEPs were suspended out of school {deg}less often than in most {S} districts.",
                mid="In {P}, students with IEPs were suspended out of school about as often as in most {S} districts.",
                why="Suspensions take time away from learning. Comparing students with IEPs with students without disabilities in the same district, as this section does, says more than the district's rank alone. "
                    "IDEA adds protections when a student with a disability is removed for more than 10 school days, including a review of whether the behavior was caused by the disability. "
                    "A low figure can also reflect other ways of sending students home that this count does not include.",
                ask="What is the school doing to support my child's behavior, and is it written into the IEP?"),
        es=dict(hi="En {P}, los estudiantes con IEP fueron suspendidos fuera de la escuela con {deg}más frecuencia que en la mayoría de los distritos de {S}.",
                lo="En {P}, los estudiantes con IEP fueron suspendidos fuera de la escuela con {deg}menos frecuencia que en la mayoría de los distritos de {S}.",
                mid="En {P}, los estudiantes con IEP fueron suspendidos fuera de la escuela más o menos con la misma frecuencia que en la mayoría de los distritos de {S}.",
                why="Las suspensiones quitan tiempo de aprendizaje. Comparar a los estudiantes con IEP con los estudiantes sin discapacidades del mismo distrito, como hace esta sección, dice más que la posición del distrito por sí sola. "
                    "La ley IDEA añade protecciones cuando se aparta a un estudiante con discapacidad por más de 10 días escolares, incluida una revisión de si la conducta se debió a la discapacidad. "
                    "Una cifra baja también puede reflejar otras formas de mandar a los estudiantes a casa que este conteo no incluye.",
                ask="¿Qué está haciendo la escuela para apoyar la conducta de mi hijo o hija, y está escrito en el IEP?")),
    "child_poverty": dict(deg=("far ", "muchos "), group=("children ages 5 to 17", "niños de 5 a 17 años"),
        en=dict(hi="In {P}, {deg}more children live in poverty than in most {S} districts.",
                lo="In {P}, {deg}fewer children live in poverty than in most {S} districts.",
                mid="In {P}, about as many children live in poverty as in most {S} districts.",
                why="Poverty is context, not a measure of the schools. It can shape how many students need extra help and how much money a community can raise for its schools. "
                    "Read it beside “Funding” and “Who is served”."),
        es=dict(hi="En {P}, {deg}más niños viven en pobreza que en la mayoría de los distritos de {S}.",
                lo="En {P}, {deg}menos niños viven en pobreza que en la mayoría de los distritos de {S}.",
                mid="En {P}, más o menos los mismos niños viven en pobreza que en la mayoría de los distritos de {S}.",
                why="La pobreza es contexto, no una medida de las escuelas. Puede influir en cuántos estudiantes necesitan ayuda adicional y en cuánto dinero puede reunir una comunidad para sus escuelas. "
                    "Léala junto a «Financiamiento» y «Quiénes reciben servicios».")),
})

STATE_VALS: dict[str, dict[str, list[float]]] = {}   # measure -> state -> every full district figure, set by the build


def generic(key: str, label: tuple[str, str]) -> dict:
    """A neutral topic for any measure that has no wording of its own yet."""
    le, ls = label
    return dict(deg=("far ", "mucho "),
                en=dict(hi="In {P}, the figure for " + le.lower() + " is {deg}higher than in most {S} districts.",
                        lo="In {P}, the figure for " + le.lower() + " is {deg}lower than in most {S} districts.",
                        mid="In {P}, the figure for " + le.lower() + " is close to most {S} districts.",
                        why="One figure cannot say why a district differs from others. It counts what was reported for one year, and reading it beside other districts in the state, "
                            "and beside the other figures in this section, is the most useful way to use it."),
                es=dict(hi="En {P}, la cifra de " + ls.lower() + " es {deg}más alta que en la mayoría de los distritos de {S}.",
                        lo="En {P}, la cifra de " + ls.lower() + " es {deg}más baja que en la mayoría de los distritos de {S}.",
                        mid="En {P}, la cifra de " + ls.lower() + " se parece a la de la mayoría de los distritos de {S}.",
                        why="Una sola cifra no puede decir por qué un distrito es distinto de otros. Cuenta lo que se informó en un año, y leerla junto a otros distritos del estado "
                            "y junto a las demás cifras de esta sección es la forma más útil de usarla."))


def section_card(key: str, r, st_name: str, es: bool, label: tuple[str, str] = ("", ""), unit: str = "per100", group=None) -> str:
    """A card for one of the main sections, from the district's row: works for any measure the build knows."""
    v, st = r.get(key) if hasattr(r, "get") else getattr(r, key, None), str((r.get(key + "_status") if hasattr(r, "get") else getattr(r, key + "_status", "")))
    if v is None or v != v or st not in ("ok", "0", "ok_partial", "ok_minimum", "1"):
        return ""
    state = getattr(r, "state", None) if not hasattr(r, "get") else r.get("state")
    if key not in TOPICS:
        if not label[0]:
            return ""
        TOPICS[key] = generic(key, label)
    g = group or TOPICS[key].get("group") or ("students", "estudiantes")
    f = Facts(v=float(v), group=g, st_name=st_name, state_vals=STATE_VALS.get(key, {}).get(state, []),
              minimum=st not in ("ok", "0"), leaid=str(getattr(r, "leaid", "") if not hasattr(r, "get") else r.get("leaid")), unit=unit)
    return card(key, f, es)
