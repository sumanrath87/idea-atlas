"""What an organization is, where its students' special education figures are counted, and how to reach it:
one district-page section in English and Spanish.

Reads clean/output/lea_directory.csv (made by clean/lea_directory.py from the NCES Common Core of Data
district directory, 2024-25): website, phone, address, number of schools, and supervisory union membership.

section() returns
  - on a page with few figures (seo_pages.FEW), and on a supervisory union that lists member districts: a full
    <section> "About this organization": a plain explanation by kind (service agency, cooperative, career and
    technical center, supervisory union, charter, state-run program and so on), what the federal files show about
    its special education count, the member districts (for a supervisory union) with one key figure each,
    contact details, links to the county and state pages, and what a family can ask;
  - on every other district page: one compact contact line (website, phone, address), or "" without directory data.

The kind comes from the directory's LEA type, refined by words in the name (for example "BOCES", "Career",
"Special Education Coop"). Every sentence about a particular organization says only what the data show
(0 schools, 0 students, a count withheld or not reported); general sentences about a kind say "usually"/"generally".
"""
from __future__ import annotations

import html
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
E = html.escape
_DIR: dict[str, dict] = {}       # leaid -> directory row
_ROW: dict[str, dict] = {}       # leaid -> display name, state, id_rate (when complete), enrollment
_LOADED = [False]

# ---------- kinds ----------
_RX = lambda p: re.compile(p, re.I)
KW_JUSTICE = _RX(r"correction|juvenile|\bJDC\b|detention|youth dev|youth serv|youth center|sheriff|jail|judicial|\bDJJ\b|youth authority|probation|reformator")
KW_HOSP = _RX(r"hosp\b|hospital|mental health|psychiatric|training cent|developmental c|developmental ctr|treatment|department of health|disabilities and special needs")
KW_SENSE = _RX(r"\bdeaf|\bblind")
KW_COLLEGE = _RX(r"college|universit|univeristy|\bASU\b|\bUA\b")
KW_CTE = _RX(r"career|technical|vocational|\bvoc\b|vo-tech|\bROP\b|occupational|\bCTE|\bCTC\b|\bAVTS\b|skill center|tech\.? (ctr|center|campus)|"
             r"tech(nology)?\.?\s+(ctr|center|centre|district|campus)|institute for technology|\bJTED\b|area tech|tech ed")
KW_COOP = _RX(r"spec(ial)?\.? ?ed|special educ|sp\.? ?ed\b|special serv|\bSELPA\b|exceptional|\bSEDOL\b|\bSPED\b")
KW_DISTRICT = _RX(r"school district|board of education|public schools?|\bSD\b|\bschool dept")
KW_SERVICE = _RX(r"BOCES|\bESC\b|\bESD\b|\bESA\b|\bRESA\b|\bRESC\b|\bROE\b|\bIU\b|intermediate|educational service|education service|"
                 r"service center|service unit|service agency|regional office|county office|\bAEA\b|\bCESA\b|\bISD\b|\bRSD\b|collaborative|"
                 r"\bco-?op\b|cooperative|interlocal|consortium|\bISC\b")
KW_DOD = _RX(r"\bfort\b|\bcamp\b|air force|naval|\bbase\b|DoDEA|marine corps")


def _rname(r) -> str:
    """The district's name as reported (a pandas row's .name is its index label, so read the column)."""
    return str(r.get("name") if hasattr(r, "get") else r.name)


def kind(lid: str, r) -> str:
    dr = _DIR.get(lid, {})
    t = str(dr.get("lea_type") or "")
    if not t:
        t = {"Supervisory union": "3", "Independent charter district": "7", "Service agency": "4", "Specialized public school district": "9",
             "Other local education agency": "8", "State operated agency": "5", "Federal operated agency": "6",
             "Regular public school district that is a component of a supervisory union": "2"}.get(str(r.district_type), "1")
    nm = _rname(r)
    if t == "3":
        return "su"
    if t == "2":
        return "member"
    if t == "7":
        return "charter"
    if t == "6":
        return "dod" if KW_DOD.search(nm) else "federal"
    if t == "8" and _schools(lid) == 0 and KW_DISTRICT.search(nm):
        return "noschool"
    if t in ("4", "5", "8", "9"):
        if KW_SENSE.search(nm):
            return "sense"
        if KW_JUSTICE.search(nm):
            return "justice"
        if KW_HOSP.search(nm):
            return "hospital"
        if t == "5":
            return "state"
        if KW_COLLEGE.search(nm):
            return "college"
        if KW_CTE.search(nm):
            return "cte"
        if KW_COOP.search(nm):
            return "coop"
        if t == "4" or KW_SERVICE.search(nm):
            return "service"
        return "specialized" if t == "9" else "other"
    if r.state == "BI":
        return "bie"
    if _schools(lid) == 0:
        return "noschool"
    return "regular"


# ---------- data ----------

def load(d: pd.DataFrame) -> None:
    """d: the districts table with 'display'. Reads the directory once."""
    p = ROOT / "clean/output/lea_directory.csv"
    _DIR.clear(); _ROW.clear()
    if p.exists():
        a = pd.read_csv(p, dtype=str, keep_default_na=False)
        a["leaid"] = a.leaid.str.zfill(7)
        for x in a.to_dict("records"):
            _DIR[x["leaid"]] = x
    for lid, disp, st, idr, ids, enr, ens in zip(d.leaid, d.display, d.state, d.id_rate, d.id_rate_status.astype(str), d.enrollment, d.enrollment_status.astype(str)):
        _ROW[lid] = {"name": disp, "state": st, "id_rate": float(idr) if ids == "ok" and pd.notna(idr) else None,
                     "enr": float(enr) if ens == "ok" and pd.notna(enr) else None}
    _LOADED[0] = True


def _schools(lid: str):
    v = str(_DIR.get(lid, {}).get("schools", "")).strip()
    return int(float(v)) if v not in ("", "nan", "<NA>") else None


def _members(lid: str) -> list[str]:
    m = str(_DIR.get(lid, {}).get("members", "") or "")
    return sorted((x for x in m.split(";") if x in _ROW), key=lambda x: _ROW[x]["name"].lower())


def _union(lid: str) -> str:
    u = str(_DIR.get(lid, {}).get("union_leaid", "") or "")
    return u if u in _ROW else ""


def contact(lid: str) -> dict:
    """Website, phone, address and number of schools, as cleaned; empty values left out."""
    x = _DIR.get(lid)
    if not x:
        return {}
    out = {}
    for k in ("website", "phone", "street", "city", "state", "zip"):
        v = str(x.get(k) or "").strip()
        if v:
            out[k] = v
    s = _schools(lid)
    if s is not None:
        out["schools"] = s
    return out


def substantive(lid: str) -> bool:
    """A page with few figures has content of its own beyond the template (the general explanation, phone and
    address are not enough): a linked list of member districts, any civil rights figures shown (the support or
    access section), or at least one open school and a working website."""
    import access_section
    import support_section
    if _DIR.get(lid, {}).get("lea_type") == "3" and _members(lid):
        return True
    if support_section.has(lid) or access_section.has(lid):
        return True
    c = contact(lid)
    return bool(c.get("website")) and (c.get("schools") or 0) >= 1


# ---------- sentences ----------

def _n(v) -> str:
    return f"{int(round(float(v))):,}"


def _count_sentence(r, es: bool) -> str:
    """What the federal special education count (IDEA child count, 2024-25) shows for this organization."""
    st = str(r.idea_count_status)
    if st == "ok" and pd.notna(r.idea_count):
        n = _n(r.idea_count)
        if es:
            return (f"En el conteo federal de educación especial de 2024–25, informó <span class=\"fig\">{n}</span> "
                    f"{'estudiante' if n == '1' else 'estudiantes'} con IEP, de 3 a 21 años.")
        return f"In the 2024–25 federal special education count, it reported <span class=\"fig\">{n}</span> {'student' if n == '1' else 'students'} with IEPs, ages 3 to 21."
    if st == "hidden":
        return ("Su conteo de educación especial se ocultó para proteger la privacidad de los estudiantes, algo que ocurre cuando las cifras son pequeñas." if es else
                "Its special education count was withheld to protect students’ privacy, which happens when the numbers are small.")
    if st == "quality":
        return ("Su conteo de educación especial se marcó por un problema de calidad de los datos y no se muestra." if es else
                "Its special education count was flagged for a data-quality problem and is not shown.")
    return ("Los archivos federales de educación especial de 2024–25 no incluyen ningún conteo para esta organización." if es else
            "The 2024–25 federal special education files include no count for this organization.")


def _size_sentence(r, lid: str, es: bool) -> str:
    """0 schools, 0 students, or a very small enrollment, as the directory and enrollment file show."""
    s = _schools(lid)
    enr = r.enrollment if str(r.enrollment_status) == "ok" and pd.notna(r.enrollment) else None
    bits = []
    if s == 0 and kind(lid, r) != "noschool":
        bits.append("el directorio federal no le asigna ninguna escuela abierta" if es else "the federal directory lists no open schools for it")
    if enr == 0:
        bits.append("informó 0 estudiantes inscritos en 2024–25" if es else "it reported 0 students enrolled in 2024–25")
    elif enr is not None and enr < 10 and s != 0:
        bits.append((f"tenía {_n(enr)} {'estudiante inscrito' if _n(enr) == '1' else 'estudiantes inscritos'} en 2024–25" if es else
                     f"it had {_n(enr)} {'student' if _n(enr) == '1' else 'students'} enrolled in 2024–25"))
    if not bits:
        return ""
    s = (" y " if es else " and ").join(bits)
    return s[0].upper() + s[1:] + "."


def _what(k: str, lid: str, r, name: str, es: bool, base: str) -> list[str]:
    """Plain sentences: what the organization is (general sentences about its kind say "usually")."""
    N = f"<strong>{E(name)}</strong>"
    nm = _rname(r)
    if k == "su":
        if es:
            return [f"El directorio federal clasifica a {N} como una unión de supervisión: una oficina central que se encarga de la administración de un grupo de distritos escolares miembros.",
                    "Por lo general, las cifras de educación especial se informan para los distritos miembros, no para la unión de supervisión."]
        return [f"The federal directory lists {N} as a supervisory union: a central office that handles administration for a group of member school districts.",
                "Special education figures are usually reported for the member districts, not for the supervisory union."]
    if k == "member":
        u = _union(lid)
        link = (f'<a href="{base}{"es/distrito" if es else "district"}/{u}/">{E(_ROW[u]["name"])}</a>' if u else "")
        if es:
            return [f"{N} es un distrito escolar que forma parte de una unión de supervisión" + (f", {link}" if link else "") +
                    ". Una unión de supervisión es una oficina central que se encarga de la administración de un grupo de distritos."]
        return [f"{N} is a school district that belongs to a supervisory union" + (f", {link}" if link else "") +
                ". A supervisory union is a central office that handles administration for a group of districts."]
    if k == "charter":
        out = [f"{N} es una escuela chárter que el directorio federal clasifica como su propio distrito escolar." if es else
               f"{N} is a charter school that the federal directory lists as its own school district."]
        if str(r.charter) in ("Not LEA for federal programs", "LEA for ESEA and Perkins"):
            out.append("El directorio también indica que no es su propio distrito para los fines de la ley federal de educación especial (IDEA), así que sus estudiantes con IEP suelen contarse en otro distrito o agencia." if es else
                       "The directory also says it is not its own district under the federal special education law (IDEA), so its students with IEPs are generally counted by another district or agency.")
        return out
    if k == "service":
        return [f"{N} es una agencia regional de servicios educativos. Estas agencias suelen ofrecer servicios que comparten varios distritos escolares, como programas de educación especial, terapeutas, capacitación para maestros y tecnología." if es else
                f"{N} is a regional education service agency. Agencies like this usually provide services that several school districts share, such as special education programs, therapists, teacher training and technology."]
    if k == "coop":
        return [f"{N} es una cooperativa de educación especial u organización parecida. En estos grupos, varios distritos escolares suelen unirse para ofrecer programas y servicios de educación especial, como clases especializadas, terapeutas y psicólogos." if es else
                f"{N} is a special education cooperative or a similar group. In groups like this, several school districts usually work together to provide special education programs and services, such as specialized classes, therapists and psychologists."]
    if k == "cte":
        return [f"{N} es un centro de educación técnica y profesional. Por lo general, los estudiantes de secundaria asisten parte del día para formarse en un oficio y siguen inscritos en su escuela secundaria de origen." if es else
                f"{N} is a career and technical education center. High school students usually attend part of the day for career training while staying enrolled at their home high school."]
    if k == "college":
        return [f"{N} está vinculada a una universidad o institución de educación superior, y el directorio federal la clasifica como agencia educativa local. Por lo general, esto significa que ofrece un programa para estudiantes en edad escolar, como un programa de secundaria o de formación profesional." if es else
                f"{N} is connected to a college or university, and the federal directory lists it as a local education agency. This usually means it runs a program for school-age students, such as a high school or career program."]
    if k == "justice":
        return [f"{N} ofrece educación a jóvenes en un entorno de justicia juvenil o correccional." if es else
                f"{N} provides schooling for young people in a juvenile justice or correctional setting."]
    if k == "hospital":
        return [f"{N} ofrece educación a niños y jóvenes en un hospital o en un centro de tratamiento o de atención residencial." if es else
                f"{N} provides schooling for children and young people in a hospital, treatment or residential care setting."]
    if k == "sense":
        deaf, blind = bool(re.search(r"deaf", nm, re.I)), bool(re.search(r"blind", nm, re.I))
        what_es = "sordos o con pérdida auditiva" if deaf and not blind else "ciegos o con baja visión" if blind and not deaf else "sordos o ciegos"
        what_en = "deaf or hard of hearing" if deaf and not blind else "blind or have low vision" if blind and not deaf else "deaf or blind"
        return [f"{N} es una escuela para estudiantes {what_es}." if es else f"{N} is a school for students who are {what_en}."]
    if k == "state":
        return [f"{N} es un programa escolar dirigido por el estado, no por un distrito escolar local. Los programas estatales pueden incluir escuelas que atienden a estudiantes de todo el estado, escuelas en hospitales y centros de tratamiento, y escuelas en entornos de justicia juvenil." if es else
                f"{N} is a school program run by the state rather than by a local school district. State-run programs can include schools that serve students from the whole state, schools in hospitals and treatment centers, and schools in juvenile justice settings."]
    if k == "dod":
        return [f"{N} es un sistema escolar federal en una base militar. El Departamento de Defensa dirige escuelas para los hijos de familias militares en algunas bases." if es else
                f"{N} is a federal school system on a military base. The Department of Defense runs schools for children of military families on some bases."]
    if k == "federal":
        return [f"El directorio federal clasifica a {N} como una agencia escolar federal: escuelas dirigidas por una agencia federal o por medio de ella, no por un distrito escolar local." if es else
                f"The federal directory lists {N} as a federally operated agency: schools run by or through a federal agency rather than a local school district."]
    if k == "specialized":
        return [f"{N} es un distrito escolar público especializado: dirige ciertos tipos de escuelas o programas, como escuelas alternativas, escuelas de educación especial o programas regionales, en lugar de atender a todos los niños de una zona." if es else
                f"{N} is a specialized public school district: it runs particular kinds of schools or programs, such as alternative schools, special education schools or regional programs, rather than serving all children in an area."]
    if k == "other":
        return [f"El directorio federal clasifica a {N} como «otra agencia educativa local»: una organización que dirige escuelas o programas educativos pero no es un distrito escolar común." if es else
                f"The federal directory lists {N} as an “other local education agency”: an organization that runs schools or education programs but is not a regular school district."]
    if k == "bie":
        return [f"{N} es una escuela financiada por la Oficina de Educación Indígena (BIE), que forma parte del Departamento del Interior de EE. UU. El directorio federal clasifica cada escuela financiada por la BIE como su propia agencia." if es else
                f"{N} is a school funded by the Bureau of Indian Education (BIE), part of the U.S. Department of the Interior. The federal directory lists each BIE-funded school as its own agency."]
    if k == "noschool":
        return [f"{N} es un distrito escolar público sin escuelas propias en el directorio federal. Un distrito sin escuelas suele enviar a sus estudiantes a escuelas de distritos cercanos, y a veces paga la matrícula. El directorio no indica a qué escuelas asisten los estudiantes de este distrito." if es else
                f"{N} is a public school district with no schools of its own in the federal directory. A district without schools often sends its students to schools in nearby districts, and may pay tuition for them. The directory does not say where this district’s students attend."]
    return [f"{N} es un distrito escolar público." if es else f"{N} is a public school district."]


def _where(k: str, r, lid: str, es: bool) -> list[str]:
    """Where the figures are: the count sentence, plus a general note for agencies that serve other districts' students."""
    out = []
    size = _size_sentence(r, lid, es)
    if size and k not in ("su",):
        out.append(size)
    if k == "su":
        return out
    out.append(_count_sentence(r, es))
    reported = str(r.idea_count_status) == "ok"
    if k in ("service", "coop", "cte", "college"):
        if reported:
            out.append("Los demás estudiantes que atiende suelen contarse en las cifras de sus distritos de origen, los distritos donde están inscritos." if es else
                       "Other students it serves are generally counted in the figures of their home districts, the districts where they are enrolled.")
        else:
            out.append("Los estudiantes que atiende suelen contarse en las cifras de sus distritos de origen, donde están inscritos." if es else
                       "Students it serves are generally counted in the figures of their home districts, where they are enrolled.")
    enr = r.enrollment if str(r.enrollment_status) == "ok" and pd.notna(r.enrollment) else None
    if enr is not None and 0 < enr < 10:
        out.append("Este sitio no muestra una tasa cuando un grupo tiene menos de 10 estudiantes." if es else
                   "This site does not show a rate when a group has fewer than 10 students.")
    out.append("Por eso la mayoría de las secciones de esta página no tienen cifras." if es else
               "That is why most sections on this page have no figures.")
    return out


def _ask(k: str, es: bool) -> str:
    if k in ("su", "member"):
        return ("Si su hijo o hija vive en esta zona, pregunte en la oficina central de la unión de supervisión quién coordina la educación especial en su escuela." if es else
                "If your child lives in this area, ask the supervisory union’s central office who coordinates special education for your child’s school.")
    if k in ("service", "coop", "cte", "college", "specialized", "other"):
        return ("Si su hijo o hija recibe servicios aquí, la oficina de educación especial de su distrito de origen (el distrito donde está inscrito) es el contacto principal para evaluaciones, reuniones del IEP y expedientes. "
                "También puede preguntar a esta organización por los servicios que ofrece." if es else
                "If your child receives services here, the special education office of your home district (the district where your child is enrolled) is the main contact for evaluations, IEP meetings and records. "
                "You can also ask this organization about the services it provides.")
    if k == "charter":
        return ("Si su hijo o hija asiste a esta escuela, pregunte en la escuela quién coordina la educación especial y qué distrito o agencia es responsable del IEP." if es else
                "If your child attends this school, ask the school who coordinates special education and which district or agency is responsible for your child’s IEP.")
    if k in ("justice", "hospital", "sense", "state", "dod", "federal"):
        return ("Si su hijo o hija asiste a este programa, pregunte al personal educativo quién es responsable de su IEP, y comuníquese también con la oficina de educación especial de su distrito de origen." if es else
                "If your child attends or is placed here, ask the education staff who is responsible for your child’s IEP, and contact your home district’s special education office as well.")
    if k == "noschool":
        return ("Si vive aquí, comuníquese con la oficina del distrito para saber a qué escuela asistiría su hijo o hija y quién organiza los servicios de educación especial." if es else
                "If you live here, contact the district office to find out which school your child would attend and who arranges special education services.")
    return ("Para preguntar por evaluaciones, IEP o servicios, comuníquese con la oficina de educación especial o con la dirección de la escuela." if es else
            "To ask about evaluations, IEPs or services, contact the special education office or the school’s principal.")


def _site_label(url: str) -> str:
    s = re.sub(r"^https://", "", url).rstrip("/")
    return s if len(s) <= 40 else s.split("/")[0]


def _contact_html(c: dict, es: bool) -> str:
    items = []
    if c.get("website"):
        items.append(("Sitio web" if es else "Website", f'<a href="{E(c["website"])}">{E(_site_label(c["website"]))}</a>'))
    if c.get("phone"):
        tel = "+1" + re.sub(r"\D", "", c["phone"])
        items.append(("Teléfono" if es else "Phone", f'<a href="tel:{tel}">{E(c["phone"])}</a>'))
    addr = ", ".join(x for x in (c.get("street"), c.get("city")) if x)
    stz = " ".join(x for x in (c.get("state"), c.get("zip")) if x)
    if addr or stz:
        items.append(("Dirección" if es else "Address", E(", ".join(x for x in (addr, stz) if x))))
    if "schools" in c:
        n = c["schools"]
        items.append(("Escuelas abiertas" if es else "Open schools", f"{n:,}"))
    if not items:
        return ""
    return '<dl class="org-contact">' + "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in items) + "</dl>"


def _places(r, lid: str, es: bool, base: str) -> str:
    import enrich
    links = []
    ck = enrich.COUNTY.get(lid)
    if ck and enrich.has_county_page(ck):
        links.append(f'<a href="{base}{enrich.county_path(ck, "es" if es else "en")}">'
                     + E(f"Distritos con sede en {ck[1]}" if es else f"Districts based in {ck[1]}") + "</a>")
    sn = enrich.C.get("SN", [None])[0] if hasattr(enrich, "C") else None
    if sn and r.state in sn.en:
        stn = sn.es[r.state] if es else sn.en[r.state]
        lab = (("Todas las escuelas de la Oficina de Educación Indígena" if es else "All Bureau of Indian Education schools") if r.state == "BI" else
               (f"Todos los distritos de {stn}" if es else f"All districts in {stn}"))
        links.append(f'<a href="{base}{sn.path(r.state, es=es)}">' + E(lab) + "</a>")
    if not links:
        return ""
    return '<p class="org-places">' + ("Vea también: " if es else "See also: ") + " · ".join(links) + "</p>"


def section(leaid: str, lang: str, r, base: str) -> str:
    """base: the site root (BASE), the same for both languages. r: the district row."""
    import seo_pages
    es = lang == "es"
    k = kind(leaid, r)
    members = _members(leaid) if k == "su" else []
    full = leaid in seo_pages.FEW or bool(members)
    c = contact(leaid)
    if not full:
        return _line(leaid, c, k, es, base)
    name = _ROW.get(leaid, {}).get("name") or _rname(r)
    sid = "s-org"
    h2 = "Sobre esta organización" if es else "About this organization"
    what = _what(k, leaid, r, name, es, base)
    where = _where(k, r, leaid, es)
    parts = [f'<p>{" ".join(what)}</p>']
    if where:
        parts.append(f'<p>{" ".join(where)}</p>')
    if k == "su":
        if members:
            def fig(x):
                v = _ROW[x]["id_rate"]
                if v is None:
                    return "sin cifra completa" if es else "no complete figure"
                return f"{v:,.1f} por cada 100" if es else f"{v:,.1f} per 100"
            lis = "".join(f'<li><a href="{base}{"es/distrito" if es else "district"}/{x}/">{E(_ROW[x]["name"])}</a>'
                          f'<span class="near-meta">{E(fig(x))}</span></li>' for x in members)
            parts.append(f'<h3>{"Distritos miembros" if es else "Member districts"} ({len(members)})</h3>'
                         + ('<p class="org-hint">Junto a cada distrito: estudiantes con IEP por cada 100 estudiantes inscritos, 2024–25.</p>' if es else
                            '<p class="org-hint">Beside each district: students with IEPs per 100 students enrolled, 2024–25.</p>')
                         + f'<ul class="near-list org-members">{lis}</ul>')
        else:
            parts.append("<p>El directorio federal no indica sus distritos miembros.</p>" if es else
                         "<p>The federal directory does not list its member districts.</p>")
    ch = _contact_html(c, es)
    if ch:
        parts.append(f'<h3>{"Cómo comunicarse" if es else "Contact"}</h3>{ch}')
    parts.append(f"<p>{_ask(k, es)}</p>")
    parts.append(_places(r, leaid, es, base))
    src = ('<p class="source">Fuentes: directorio de distritos escolares del Common Core of Data (NCES), 2024–25, para el tipo de organización y los datos de contacto; '
           'conteo de niños de IDEA Parte B por distrito, 2024–25. Confirme los datos de contacto en el sitio web de la organización.</p>' if es else
           '<p class="source">Sources: NCES Common Core of Data school district directory, 2024–25, for the kind of organization and the contact details; '
           'IDEA Part B child count by district, 2024–25. Check current contact details on the organization’s website.</p>')
    return f'<section aria-labelledby="{sid}" class="sup-sec org-sec"><h2 id="{sid}">{h2}</h2>{"".join(p for p in parts if p)}{src}</section>'


def _line(leaid: str, c: dict, k: str, es: bool, base: str) -> str:
    """One compact contact line for a page with figures."""
    bits = []
    if c.get("website"):
        bits.append(f'<a href="{E(c["website"])}">{E(_site_label(c["website"]))}</a>')
    if c.get("phone"):
        bits.append(f'<a href="tel:+1{re.sub(r"[^0-9]", "", c["phone"])}">{E(c["phone"])}</a>')
    addr = ", ".join(x for x in (c.get("street"), c.get("city"), " ".join(y for y in (c.get("state"), c.get("zip")) if y)) if x)
    if addr:
        bits.append(E(addr))
    u = _union(leaid) if k == "member" else ""
    if u:
        bits.append(("Parte de la unión de supervisión " if es else "Part of the supervisory union ") + f'<a href="{base}{"es/distrito" if es else "district"}/{u}/">{E(_ROW[u]["name"])}</a>')
    if not bits:
        return ""
    lab = "Contacto (directorio federal)" if es else "Contact (federal directory)"
    sep = '<span class="visually-hidden">;</span> <span aria-hidden="true">·</span> '   # a pause for screen readers, a dot on screen
    return f'<p class="org-line"><span class="org-line-k">{lab}:</span> ' + sep.join(bits) + "</p>"
