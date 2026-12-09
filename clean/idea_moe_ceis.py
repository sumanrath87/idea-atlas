"""Clean the IDEA Part B LEA MOE reduction and CEIS file into clean/output/moe_ceis.csv.

Input: the newest fetch/raw/idea_moe_ceis__<year>.(csv|xlsx) (from fetch/idea_moe_ceis.py).
Layout (data documentation for the public file, for example SY 2017-18, and the EMAPS user guide): a few title lines,
then one row per LEA/ESA with Reporting Year, StateName, LEAName, New/Closed LEA/ESA, NCESID, and coded items, among them
  A4    total LEA/ESA allocations for Sections 611 and 619 of IDEA (the district's IDEA Part B subgrant)
  B3    reduction of local and/or State funds under Section 613(a)(2)(C)  (MOE reduction amount)
  C2A   required to use 15% of funds for comprehensive CEIS due to significant disproportionality (0/1)
  C2A.1 to C2A.4  significant disproportionality in identification / identification by disability category /
        placement in a particular educational setting / disciplinary action (0/1)
  C2B   amount reserved for comprehensive CEIS
  C3A   voluntarily used up to 15% of funds for CEIS (0/1);  C3B  amount
  D2    children receiving CEIS during the year
The public file may label columns with the codes, with the descriptions, or both, so each column is found by code
first and then by words. Values may be 0/1, Yes/No, Y/N; M (missing), NA, a dagger, and blanks become empty.
NCESID is the 7-character NCES LEA ID; agencies without one carry a placeholder such as 12F3456, and those rows are dropped
(they cannot be matched to a district page). The two-letter state comes from the state name.

Output columns: year, state, leaid, lea_name, ceis_required, sd_identification, sd_category, sd_placement,
sd_discipline, ceis_required_amount, ceis_voluntary, ceis_voluntary_amount, idea_allocation, moe_reduction_amount, children_ceis.
Also writes clean/reports/moe_ceis.md (which source column fed each output column).
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from idea_dispute import STATES  # noqa: E402  state name -> two-letter code

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "fetch" / "raw"
OUT = ROOT / "clean" / "output" / "moe_ceis.csv"
REPORT = ROOT / "clean" / "reports" / "moe_ceis.md"


def norm(c) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[_\-/]", " ", str(c))).strip().lower()


def read_table(p: Path, must: tuple[str, ...]) -> pd.DataFrame:
    """Read a csv or Excel file whose header may sit below a few title lines: the header is the first row that
    contains every word in must."""
    if p.suffix.lower() in (".xlsx", ".xls"):
        raw = pd.read_excel(p, header=None, dtype=str)
    else:
        raw = None   # csv module, because title lines above the header have fewer fields than the table
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                rows = list(csv.reader(p.read_text(encoding=enc).splitlines()))
            except UnicodeDecodeError:
                continue
            width = max((len(r) for r in rows), default=0)
            raw = pd.DataFrame([r + [""] * (width - len(r)) for r in rows], dtype=str)
            break
    for i in range(min(40, len(raw))):
        row = " | ".join(norm(x) for x in raw.iloc[i].tolist())
        if all(w in row for w in must):
            df = raw.iloc[i + 1:].reset_index(drop=True)
            df.columns = [str(x).strip() for x in raw.iloc[i].tolist()]
            return df.loc[:, [c for c in df.columns if c and c.lower() != "nan"]]
    raise SystemExit(f"{p.name}: no header row with {must}")


def code_of(c: str) -> str | None:
    """The EMAPS item code in a column name: 'C2A', 'C2A.1', '(C2A)', 'C2A - Required ...'."""
    m = re.match(r"^\(?\s*([a-d]\d[a-z]?(?:\.\d)?)\s*\)?(?:\s|$|[:\-])", c.strip(), re.I) or re.search(r"\(([a-d]\d[a-z]?(?:\.\d)?)\)\s*$", c.strip(), re.I)
    return m.group(1).upper() if m else None


# output column -> (EMAPS code, words test)
WANT = {
    "state": (None, lambda n: n in ("state", "state name", "statename", "state abbreviation", "state abbr") or n.startswith("state name")),
    "lea_name": ("D", lambda n: ("lea" in n or "esa" in n or "district" in n or n == "entity name") and "name" in n),
    "leaid": ("E", lambda n: "nces" in n and ("id" in n or "number" in n) and "previous" not in n and "prior" not in n),
    "year": (None, lambda n: n in ("year", "school year", "sy", "data year", "reporting year")),
    "sd_identification": ("C2A.1", lambda n: "disproportional" in n and "categor" not in n
                          and ("identif" in n or "child with disab" in n or "idwdis" in n)),   # 2023-24: "Reason - Child with disability (IDWDIS)"
    "sd_category": ("C2A.2", lambda n: "disproportional" in n and "categor" in n),
    "sd_placement": ("C2A.3", lambda n: "disproportional" in n and ("placement" in n or "setting" in n)),
    "sd_discipline": ("C2A.4", lambda n: "disproportional" in n and "disciplin" in n),
    "ceis_required_amount": ("C2B", lambda n: "amount" in n and ("required" in n or "comprehensive" in n or "cceis" in n)),
    "ceis_required": ("C2A", lambda n: ("required" in n or "comprehensive" in n or "cceis" in n) and ("ceis" in n or "15" in n)
                      and not any(w in n for w in ("amount", "identif", "categor", "placement", "setting", "disciplin"))),
    "ceis_voluntary_amount": ("C3B", lambda n: "voluntar" in n and "amount" in n),
    "ceis_voluntary": ("C3A", lambda n: "voluntar" in n and "amount" not in n),
    "idea_allocation": ("A4", lambda n: ("total" in n or n.startswith("sum of")) and "611" in n and "619" in n and "15" not in n.replace("2015", "")),
    "moe_reduction_amount": ("B3", lambda n: "reduc" in n and "eligib" not in n and "determin" not in n),
    "children_ceis": ("D2", lambda n: "child" in n and "ceis" in n and "two" not in n and "special education" not in n),
}
FLAGS = ["ceis_required", "sd_identification", "sd_category", "sd_placement", "sd_discipline", "ceis_voluntary"]
MONEY = ["ceis_required_amount", "ceis_voluntary_amount", "idea_allocation", "moe_reduction_amount", "children_ceis"]


def match(cols: list[str]) -> dict[str, str]:
    got, used = {}, set()
    codes = {c: code_of(c) for c in cols}
    for k, (code, _) in WANT.items():   # codes first, but D and E are only trusted with words (see below)
        if code and len(code) > 1:
            for c in cols:
                if codes[c] == code and c not in used:
                    got[k] = c; used.add(c); break
    for k, (_, test) in WANT.items():
        if k in got:
            continue
        for c in cols:
            if c not in used and test(norm(c)):
                got[k] = c; used.add(c); break
    return got


def flag(v) -> float | None:
    s = str(v).strip().lower()
    if s in ("1", "1.0", "yes", "y", "true"):
        return 1
    if s in ("0", "0.0", "no", "n", "false"):
        return 0
    return None


def num(v) -> float | None:
    s = re.sub(r"[$,\s]", "", str(v))
    try:
        return float(s)
    except ValueError:
        return None


def clean(p: Path) -> pd.DataFrame:
    df = read_table(p, ("nces",))
    got = match(list(df.columns))
    if "leaid" not in got or "ceis_required" not in got:
        raise SystemExit(f"{p.name}: could not find the NCES ID and the required-CEIS column; columns: {list(df.columns)}")
    out = pd.DataFrame()
    year = re.search(r"__(20\d\d-\d\d)", p.name)
    out["year"] = (df[got["year"]].astype(str).str.strip().str.replace(r"^(?:SY\s*)?(20\d\d)\s*-\s*20(\d\d)$", r"\1-\2", regex=True)
                   if "year" in got else (year.group(1) if year else ""))
    # "Reporting Year" is the fall year alone (2023 = school year 2023-24) in every file so far
    out["year"] = out["year"].astype(str).str.replace(r"^(20\d\d)$", lambda m_: f"{m_.group(1)}-{(int(m_.group(1)) + 1) % 100:02d}", regex=True)
    st = df[got["state"]].fillna("").astype(str).str.strip() if "state" in got else pd.Series([""] * len(df))
    out["state"] = st.map(lambda s: s.upper() if len(s) == 2 and s.isalpha() else STATES.get(s.lower()))
    ids = df[got["leaid"]].fillna("").astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    ok = ids.str.fullmatch(r"\d{5,7}").fillna(False).astype(bool)   # placeholders such as 12F3456 have no district page
    out["leaid"] = ids.where(ok).str.zfill(7)
    out["lea_name"] = df[got["lea_name"]].astype(str).str.strip() if "lea_name" in got else ""
    for k in FLAGS:
        out[k] = df[got[k]].map(flag) if k in got else None
    for k in MONEY:
        out[k] = df[got[k]].map(num) if k in got else None
    out = out[out.leaid.notna()].drop_duplicates("leaid", keep="first")
    for k in FLAGS:
        out[k] = out[k].astype("Int64")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(f"# moe_ceis.csv\n\nSource file: `{p.name}`, {len(df):,} rows; {len(out):,} districts with an NCES ID ({int((~ok).sum()):,} rows without one left out).\n\n"
                      "| Output column | Source column |\n|---|---|\n"
                      + "".join(f"| {k} | {got.get(k, '(not found)')} |\n" for k in WANT)
                      + f"\nDistricts required to reserve 15% for comprehensive CEIS: {int((out.ceis_required == 1).sum()):,}. "
                        f"Voluntary CEIS: {int((out.ceis_voluntary == 1).sum()):,}.\n")
    return out


def main(argv: list[str]) -> int:
    files = [Path(a) for a in argv] or sorted(RAW.glob("idea_moe_ceis__*"))
    if not files:
        print("No fetch/raw/idea_moe_ceis__* file; run fetch/idea_moe_ceis.py first.")
        return 0
    p = files[-1]
    out = clean(p)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    print(f"{OUT.relative_to(ROOT)}: {len(out):,} districts from {p.name}; required comprehensive CEIS: {int((out.ceis_required == 1).sum()):,}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
