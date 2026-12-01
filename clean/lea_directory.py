"""Contact details and supervisory union membership for every district, from the NCES Common Core of Data
district directory, 2024-25 (fetch/raw/ccd_directory__ccd_lea_029_*.zip).

Output: clean/output/lea_directory.csv, one row per district (LEAID, 7 digits):
  leaid, website, phone, street, city, state, zip, schools, union, lea_type,
  union_leaid   for a district that is a component of a supervisory union (LEA_TYPE 2): the union's LEAID
  members       for a supervisory union (LEA_TYPE 3): its component districts' LEAIDs, joined by ";"

Cleaning:
  website  normalized to https://host/path; dropped when it is not a web address (blank, "N/A", "none",
           an e-mail address, a street address, two addresses run together without a usable first one)
  phone    "(xxx) xxx-xxxx"; dropped unless it has 10 digits with a valid area code and exchange
  street   location address (LSTREET1); city as listed; both changed from ALL CAPS to title case
  schools  OPERATIONAL_SCHOOLS, the number of open schools the directory lists for the district
Membership: a component (LEA_TYPE 2) belongs to the supervisory union (LEA_TYPE 3) with the same state
(FIPST) and the same UNION number. The directory gives no union number to other kinds of districts.

Run: python clean/lea_directory.py
"""
from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "fetch" / "raw"
OUT = ROOT / "clean" / "output"

JUNK_HOSTS = {"n", "na", "n/a", "none", "null", "www", "tbd", "test", "website", "unknown"}
HOST_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")
SMALL = {"of", "and", "the", "at", "on", "in", "for", "de", "la", "del"}
KEEP_UP = {"NE", "NW", "SE", "SW", "N", "S", "E", "W", "PO", "US", "II", "III", "IV", "ROE", "ISD", "USD", "HC", "RR", "FM", "SR", "CR"}


def website(v: str) -> str:
    s = str(v or "").strip()
    if not s:
        return ""
    # repeated or broken schemes: "http://http:www.x.org", "http://htt://x", "http:///www.x", "http://http/x.org/"
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r"^(?:https?|htt)(?::/*|/+)", "", s, flags=re.I).lstrip("/")
    s = s.split()[0] if s.split() else ""
    if "@" in s:
        return ""
    host, _, path = s.partition("/")
    host = re.sub(r"\.{2,}", ".", host.lower()).strip(".").split(":")[0]
    if host in JUNK_HOSTS or not HOST_RE.match(host):
        return ""
    path = path.strip()
    return f"https://{host}/" + path if path else f"https://{host}/"


def phone(v: str) -> str:
    d = re.sub(r"\D", "", str(v or ""))
    if len(d) == 11 and d[0] == "1":
        d = d[1:]
    if len(d) != 10 or d[0] in "01" or d[3] in "01" or len(set(d)) == 1:
        return ""
    return f"({d[:3]}) {d[3:6]}-{d[6:]}"


def tcase(s: str) -> str:
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if not s or not s.isupper():
        return s
    out = []
    for i, w in enumerate(s.split(" ")):
        core = w.strip(".,#")
        if core in KEEP_UP:
            out.append(w)
        elif re.fullmatch(r"\d+(ST|ND|RD|TH)", core):
            out.append(w.lower())
        elif i and core.lower() in SMALL:
            out.append(w.lower())
        else:
            out.append("-".join(p[:1].upper() + p[1:].lower() for p in w.split("-")))
    return " ".join(out)


def main() -> int:
    hits = sorted(RAW.glob("ccd_directory__ccd_lea_029*.zip"))
    if not hits:
        print("No CCD district directory in fetch/raw", file=sys.stderr)
        return 1
    with zipfile.ZipFile(hits[0]) as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        d = pd.read_csv(z.open(name), dtype=str, encoding="latin-1", keep_default_na=False)
    d["leaid"] = d.LEAID.str.strip().str.zfill(7)
    out = pd.DataFrame({
        "leaid": d.leaid,
        "website": d.WEBSITE.map(website),
        "phone": d.PHONE.map(phone),
        "street": d.LSTREET1.map(tcase),
        "city": d.LCITY.map(tcase),
        "state": d.LSTATE.str.strip(),
        "zip": d.LZIP.str.strip().str[:5],
        "schools": pd.to_numeric(d.OPERATIONAL_SCHOOLS, errors="coerce").astype("Int64"),
        "union": d.UNION.str.strip(),
        "lea_type": d.LEA_TYPE.str.strip(),
    })
    # supervisory union membership: same state FIPS and union number
    key = d.FIPST.str.strip() + "|" + d.UNION.str.strip()
    su = d[(d.LEA_TYPE == "3") & (d.UNION.str.strip() != "")]
    su_of_key = dict(zip(key[su.index], su.leaid))
    comp = d[(d.LEA_TYPE == "2") & (d.UNION.str.strip() != "")]
    union_leaid = {lid: su_of_key.get(k, "") for lid, k in zip(comp.leaid, key[comp.index])}
    members: dict[str, list[str]] = {}
    for lid, u in union_leaid.items():
        if u:
            members.setdefault(u, []).append(lid)
    out["union_leaid"] = out.leaid.map(union_leaid).fillna("")
    out["members"] = out.leaid.map(lambda x: ";".join(sorted(members.get(x, [])))).fillna("")
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT / "lea_directory.csv", index=False)
    n_su = (out.lea_type == "3").sum()
    print(f"lea_directory.csv: {len(out):,} districts; website {(out.website != '').sum():,} "
          f"(dropped {((d.WEBSITE.str.strip() != '') & (out.website == '')).sum()} unusable), phone {(out.phone != '').sum():,}; "
          f"{n_su} supervisory unions, {sum(1 for m in out.members if m)} with members listed; "
          f"{sum(1 for u in union_leaid.values() if u)} of {len(union_leaid)} components matched to a union")
    return 0


if __name__ == "__main__":
    sys.exit(main())
