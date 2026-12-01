"""Clean the IDEA Part B Dispute Resolution state file into clean/output/dispute.csv (one row per state).

Input: the newest fetch/raw/idea_dispute__<year>.(csv|xlsx) (from fetch/idea_dispute.py), or a file named on the
command line. The public file (EMAPS "IDEA Part B Dispute Resolution Survey") has a few title lines, then a header row
with Year and State, then one row per state and one for the nation. Each count column ends with its section number in
parentheses, for example "Written, Signed Complaints (WSC) Total (1)" or "Mediations Held Total (2.1)", so columns
are found by that number; the words are a fallback. Marks: "-" data not available, "*" suppressed for data quality,
"+" not applicable. All of them become empty, never zero.

Output columns (counts, one row per state; state is the two-letter code, US for the nation):
  year, state, state_name,
  wsc (1), wsc_reports (1.1), wsc_findings (1.1a), wsc_timely (1.1b), wsc_ext (1.1c), wsc_pending (1.2), wsc_withdrawn (1.3),
  med (2), med_held (2.1), med_dp_held (2.1a), med_dp_agree (2.1ai), med_nodp_held (2.1b), med_nodp_agree (2.1bi),
  med_pending (2.2), med_notheld (2.3),
  dpc (3), dpc_res_meet (3.1), dpc_settle (3.1a), dpc_hear (3.2), dpc_hear_timely (3.2a), dpc_hear_ext (3.2b),
  dpc_pending (3.3), dpc_withdrawn (3.4),
  edpc (4), edpc_res_meet (4.1), edpc_settle (4.1a), edpc_hear (4.2), edpc_change (4.2a), edpc_pending (4.3), edpc_withdrawn (4.4)
Also writes clean/reports/dispute.md (which source column fed each output column).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "fetch" / "raw"
OUT = ROOT / "clean" / "output" / "dispute.csv"
REPORT = ROOT / "clean" / "reports" / "dispute.md"

# output column -> section number in the federal file
CODES = {
    "wsc": "1", "wsc_reports": "1.1", "wsc_findings": "1.1A", "wsc_timely": "1.1B", "wsc_ext": "1.1C", "wsc_pending": "1.2",
    "wsc_pending_dp": "1.2A", "wsc_withdrawn": "1.3",
    "med": "2", "med_held": "2.1", "med_dp_held": "2.1A", "med_dp_agree": "2.1AI", "med_nodp_held": "2.1B", "med_nodp_agree": "2.1BI",
    "med_pending": "2.2", "med_notheld": "2.3",
    "dpc": "3", "dpc_res_meet": "3.1", "dpc_settle": "3.1A", "dpc_hear": "3.2", "dpc_hear_timely": "3.2A", "dpc_hear_ext": "3.2B",
    "dpc_pending": "3.3", "dpc_withdrawn": "3.4",
    "edpc": "4", "edpc_res_meet": "4.1", "edpc_settle": "4.1A", "edpc_hear": "4.2", "edpc_change": "4.2A", "edpc_pending": "4.3",
    "edpc_withdrawn": "4.4",
}
# word fallbacks for files whose headers carry no section number (all words must appear; none of the "not" words)
WORDS = {
    "wsc": (("complaint", "total"), ("report", "pending", "withdraw", "due process", "mediation")),
    "med": (("mediation", "request"), ("held", "pending", "withdraw")),
    "dpc": (("due process", "complaint", "total"), ("expedited", "resolution", "hearing", "pending", "withdraw")),
    "dpc_hear": (("hearing", "adjudicated"), ("expedited",)),
}

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO", "connecticut": "CT",
    "delaware": "DE", "district of columbia": "DC", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID", "illinois": "IL",
    "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS", "missouri": "MO", "montana": "MT",
    "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
    "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT",
    "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
    "american samoa": "AS", "guam": "GU", "northern mariana islands": "MP", "northern marianas": "MP", "puerto rico": "PR",
    "virgin islands": "VI", "u.s. virgin islands": "VI", "us virgin islands": "VI", "bureau of indian education": "BI",
    "bureau of indian affairs": "BI", "federated states of micronesia": "FM", "republic of palau": "PW", "palau": "PW",
    "republic of the marshall islands": "MH", "marshall islands": "MH",
}


def norm(c) -> str:
    return re.sub(r"\s+", " ", str(c)).strip().lower()


def code_of(c: str) -> str | None:
    """The section number at the end of a header: '(1)', '(1.1a)', '(2.1ai)', '(1.1)(a)', '(2.1)(a)(i)'."""
    m = re.search(r"\(\s*(\d(?:\.\d)?)\s*\)?\s*(?:\(?\s*([a-d])\s*\)?)?\s*(?:\(?\s*(i)\s*\)?)?\s*$", str(c).strip(), re.I)
    if not m:
        return None
    return (m.group(1) + (m.group(2) or "") + (m.group(3) or "")).upper()


def read_raw(p: Path) -> pd.DataFrame:
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p, header=None, dtype=str, sheet_name=0)   # the first sheet; a second "suppressed" sheet repeats it
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return pd.read_csv(p, header=None, dtype=str, encoding=enc, keep_default_na=False, on_bad_lines="skip", engine="python")
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"{p.name}: cannot read")


def header_row(raw: pd.DataFrame) -> int:
    for i in range(min(40, len(raw))):
        cells = [norm(x) for x in raw.iloc[i].tolist()]
        if "state" in cells or "state name" in cells:
            if any("complaint" in x for x in cells):
                return i
    raise SystemExit("no header row with State and complaint columns")


def num(v) -> float | None:
    s = re.sub(r"[,\s]", "", str(v))
    if s in ("", "-", "*", "+", "nan", "None", "M", "NA", "n/a", "x"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def clean(p: Path) -> pd.DataFrame:
    raw = read_raw(p)
    h = header_row(raw)
    df = raw.iloc[h + 1:].reset_index(drop=True)
    df.columns = [str(x).strip() for x in raw.iloc[h].tolist()]
    cols = list(df.columns)
    got: dict[str, str] = {}
    for c in cols:
        k = code_of(c)
        for out, code in CODES.items():
            if k == code and out not in got:
                got[out] = c
    for out, (need, avoid) in WORDS.items():
        if out not in got:
            for c in cols:
                n = norm(c)
                if all(w in n for w in need) and not any(w in n for w in avoid):
                    got[out] = c
                    break
    st_col = next(c for c in cols if norm(c) in ("state", "state name"))
    yr_col = next((c for c in cols if norm(c) == "year"), None)
    if "wsc" not in got or "dpc" not in got:
        raise SystemExit(f"{p.name}: could not find the complaint columns; columns: {cols}")
    out = pd.DataFrame()
    names = df[st_col].astype(str).str.strip()
    out["state_name"] = names
    out["state"] = names.str.lower().map(lambda s: "US" if s.startswith("us") or s.startswith("united states") else STATES.get(s))
    m = re.search(r"(20\d\d)-(\d\d)", p.name)
    fy = f"{m.group(1)}-{m.group(2)}" if m else ""
    out["year"] = df[yr_col].astype(str).str.strip().str.replace(r"^(20\d\d)-20(\d\d)$", r"\1-\2", regex=True) if yr_col else fy
    for k in CODES:
        out[k] = df[got[k]].map(num).astype("Int64") if k in got else pd.array([pd.NA] * len(df), dtype="Int64")
    out = out[out.state.notna()].drop_duplicates("state", keep="first")
    out = out[["year", "state", "state_name"] + list(CODES)]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(f"# dispute.csv\n\nSource file: `{p.name}`, header on line {h + 1}; {len(out):,} rows (states, territories and the nation).\n\n"
                      "| Output column | Section | Source column |\n|---|---|---|\n"
                      + "".join(f"| {k} | {c} | {got.get(k, '(not found)')} |\n" for k, c in CODES.items())
                      + "\nUnmatched state names: " + (", ".join(sorted(set(names[~names.str.lower().isin(STATES) & ~names.str.lower().str.startswith(('us', 'united states'))]) - {'', 'nan'})) or "none") + "\n")
    return out


def main(argv: list[str]) -> int:
    files = [Path(a) for a in argv] or sorted(RAW.glob("idea_dispute__*"))
    if not files:
        print("No fetch/raw/idea_dispute__* file; run fetch/idea_dispute.py first.")
        return 0
    p = files[-1]
    out = clean(p)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    print(f"{OUT.relative_to(ROOT)}: {len(out):,} rows from {p.name}, year {out.year.iloc[0] if len(out) else '?'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
