"""Clean the EDFacts four-year adjusted cohort graduation rate (ACGR) for children with
disabilities (CWD), LEA level.

Reads fetch/raw/acgr__<year>.csv (and acgr__<year>_cohort.csv when present), written by
fetch/acgr.py, and writes clean/output/acgr.csv with one row per LEA and year:

  leaid, year, cohort, rate_low, rate_high, rate_mid, status

Handles both layouts:
  - ED Data Express long format: School Year, State, NCES LEA ID, LEA, School, NCES SCH ID,
    Data Group, Data Description, Value, Denominator, Numerator, Population, Subgroup, ...
    (disability rows: Subgroup like "Children with disabilities")
  - legacy ed.gov files: LEAID, CATEGORY (CWD), COHORT, RATE; or wide CWD_COHORT_* / CWD_RATE_*.

Rates are published as ranges: exact numbers, "85-89", "GE90", "LT50", "LE5", "PS" / "S".
status: ok (exact), ok_range (range 10 points wide or less), ok_wide (wider range: show as a
range, never as a midpoint), hidden (PS / S / suppressed), not_reported (blank, ".", n/a).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "fetch" / "raw"
OUT = ROOT / "clean" / "output"
COLS = ["leaid", "year", "cohort", "rate_low", "rate_high", "rate_mid", "status"]


def norm(c: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(c).lower())


def pick(df: pd.DataFrame, *names: str, contains: tuple[str, ...] = ()) -> str | None:
    cols = {norm(c): c for c in df.columns}
    for n in names:
        if norm(n) in cols:
            return cols[norm(n)]
    for part in contains:
        for k, c in cols.items():
            if part in k:
                return c
    return None


def leaid(s: pd.Series) -> pd.Series:
    s = s.astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    s = s.where(s.str.fullmatch(r"\d{1,7}"), "")
    return s.where(s == "", s.str.zfill(7))


def parse_rate(x) -> tuple[float, float, str]:
    """Return (low, high, kind) where kind is exact / range / hidden / not_reported."""
    s = "" if pd.isna(x) else str(x).strip().upper().replace("%", "").replace(" ", "")
    s = s.replace("≥", "GE").replace("≤", "LE").replace(">=", "GE").replace("<=", "LE")
    s = s.replace(">", "GT").replace("<", "LT")
    if s in ("", ".", "N/A", "NA", "NAN", "-", "–", "MISSING", "NONE"):
        return np.nan, np.nan, "not_reported"
    if s in ("PS", "S", "SUPPRESSED", "*", "DS", "-8", "-12") or s.startswith("PS"):
        return np.nan, np.nan, "hidden"
    if re.fullmatch(r"\d+(\.\d+)?", s):
        v = float(s)
        return v, v, "exact"
    m = re.fullmatch(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(1)), float(m.group(2)), "range"
    m = re.fullmatch(r"(GE|GT)(\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(2)), 100.0, "range"
    m = re.fullmatch(r"(LE|LT)(\d+(?:\.\d+)?)", s)
    if m:
        return 0.0, float(m.group(2)), "range"
    return np.nan, np.nan, "unparsed:" + s


def to_num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.strip(), errors="coerce")


def year_from(name: str, df: pd.DataFrame) -> str:
    m = re.search(r"acgr__(\d{4}-\d{2})", name)
    if m:
        return m.group(1)
    c = pick(df, "School Year", "SchoolYear", "SY")
    if c is not None and df[c].notna().any():
        y = str(df[c].dropna().iloc[0])
        m = re.search(r"(\d{4})\D+(\d{2,4})", y)
        if m:
            return f"{m.group(1)}-{m.group(2)[-2:]}"
    return ""


def read(path: Path) -> pd.DataFrame:
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(path, dtype=str, encoding=enc, keep_default_na=False, low_memory=False)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"cannot read {path}")


def is_cwd(s: pd.Series) -> pd.Series:
    t = s.astype(str).str.strip().str.lower()
    return (t.isin(["cwd", "wdis", "swd"]) |
            (t.str.contains("disabilit") & ~t.str.contains(r"without|\bnot\b|\bnon|no disab")))


def lea_level(df: pd.DataFrame, lea_col: str) -> pd.DataFrame:
    df = df[leaid(df[lea_col]) != ""]
    sch = pick(df, "NCES SCH ID", "NCESSCH", "School ID", "SCHID")
    if sch is not None:
        df = df[df[sch].astype(str).str.strip().isin(["", "nan", "NaN", "-", "."])]
    lvl = pick(df, "Level", "Reporting Level")
    if lvl is not None:
        v = df[lvl].astype(str).str.upper()
        if v.str.contains("LEA").any():
            df = df[v.str.contains("LEA")]
    return df


def clean_long_ede(df: pd.DataFrame, cohort_df: pd.DataFrame | None) -> pd.DataFrame:
    """ED Data Express long layout."""
    lea = pick(df, "NCES LEA ID", "LEAID", "NCESLEAID", contains=("leaid",))
    sub = pick(df, "Subgroup", "Population", "Category", contains=("subgroup",))
    val = pick(df, "Value", "Rate")
    dg = pick(df, "Data Group", "DataGroup", contains=("datagroup",))
    den = pick(df, "Denominator", "Cohort")
    df = lea_level(df, lea)
    # Some exports put the disability label in another column (e.g. Population or Characteristics).
    mask = is_cwd(df[sub]) if sub is not None else pd.Series(False, index=df.index)
    if not mask.any():
        for c in df.columns:
            if df[c].dtype == object and is_cwd(df[c]).any():
                sub, mask = c, is_cwd(df[c])
                break
    df = df[mask].copy()
    df["leaid"] = leaid(df[lea])
    cohort = pd.Series(dtype=float)
    if dg is not None:
        g = df[dg].astype(str)
        is_cohort = g.str.contains(r"696|cohort count", case=False, regex=True)
        cohort = to_num(df.loc[is_cohort, val]).groupby(df.loc[is_cohort, "leaid"]).first()
        df = df[~is_cohort]
    rate = df.groupby("leaid").first()
    out = pd.DataFrame({"leaid": rate.index, "value": rate[val].values})
    if den is not None:
        out["cohort"] = to_num(rate[den]).values
    else:
        out["cohort"] = np.nan
    if len(cohort):
        out["cohort"] = out["cohort"].fillna(out["leaid"].map(cohort))
    if cohort_df is not None:
        c = clean_cohort_file(cohort_df)
        out["cohort"] = out["cohort"].fillna(out["leaid"].map(c))
    return out


def clean_cohort_file(df: pd.DataFrame) -> pd.Series:
    lea = pick(df, "NCES LEA ID", "LEAID", "NCESLEAID", contains=("leaid",))
    sub = pick(df, "Subgroup", "Population", "Category", contains=("subgroup",))
    val = pick(df, "Value", "Cohort", "Denominator")
    df = lea_level(df, lea)
    if sub is not None:
        df = df[is_cwd(df[sub])]
    return to_num(df[val]).groupby(leaid(df[lea])).first()


def clean_legacy_long(df: pd.DataFrame) -> pd.DataFrame:
    lea = pick(df, "LEAID", "NCES LEA ID", contains=("leaid",))
    cat = pick(df, "CATEGORY", "Subgroup")
    rate = pick(df, "RATE", contains=("rate",))
    coh = pick(df, "COHORT", contains=("cohort",))
    df = df[is_cwd(df[cat])]
    df = df[leaid(df[lea]) != ""]
    return pd.DataFrame({"leaid": leaid(df[lea]).values, "value": df[rate].values,
                         "cohort": to_num(df[coh]).values if coh else np.nan})


def clean_legacy_wide(df: pd.DataFrame) -> pd.DataFrame:
    lea = pick(df, "LEAID", "NCES LEA ID", contains=("leaid",))
    rate = next(c for c in df.columns if norm(c).startswith("cwdrate"))
    coh = next((c for c in df.columns if norm(c).startswith("cwdcohort")), None)
    df = df[leaid(df[lea]) != ""]
    return pd.DataFrame({"leaid": leaid(df[lea]).values, "value": df[rate].values,
                         "cohort": to_num(df[coh]).values if coh else np.nan})


def clean_file(path: Path) -> pd.DataFrame:
    df = read(path)
    df.columns = [str(c).strip() for c in df.columns]
    print(f"{path.name}: {len(df):,} rows; columns: {list(df.columns)}")
    year = year_from(path.name, df)
    cohort_path = path.with_name(path.stem + "_cohort.csv")
    cohort_df = read(cohort_path) if cohort_path.exists() else None
    n = {norm(c) for c in df.columns}
    if any(c.startswith("cwdrate") for c in n):
        out = clean_legacy_wide(df)
    elif "category" in n and any("rate" in c for c in n) and "value" not in n:
        out = clean_legacy_long(df)
    else:
        out = clean_long_ede(df, cohort_df)
    parsed = out["value"].map(parse_rate)
    out["rate_low"] = [p[0] for p in parsed]
    out["rate_high"] = [p[1] for p in parsed]
    kind = pd.Series([p[2] for p in parsed], index=out.index)
    # Rates given as proportions (0-1) rather than percentages.
    if out["rate_high"].notna().any() and out["rate_high"].max() <= 1.0:
        out[["rate_low", "rate_high"]] *= 100
        print("  note: rates looked like proportions; multiplied by 100")
    width = out["rate_high"] - out["rate_low"]
    out["status"] = np.select(
        [kind == "exact", (kind == "range") & (width <= 10), kind == "range", kind == "hidden"],
        ["ok", "ok_range", "ok_wide", "hidden"], default="not_reported")
    out["rate_mid"] = (out["rate_low"] + out["rate_high"]) / 2
    unparsed = kind[kind.str.startswith("unparsed")]
    if len(unparsed):
        print(f"  WARNING: {len(unparsed)} values not understood, e.g. {unparsed.value_counts().head(8).to_dict()}")
    print("  most common raw values:", out["value"].value_counts().head(15).to_dict())
    out["year"] = year
    out["cohort"] = pd.to_numeric(out["cohort"], errors="coerce").round().astype("Int64")
    return out[COLS]


def main() -> int:
    files = sorted(p for p in RAW.glob("acgr__*.csv") if not p.stem.endswith("_cohort"))
    if not files:
        print("No fetch/raw/acgr__*.csv files; run fetch/acgr.py first")
        return 1
    out = pd.concat([clean_file(p) for p in files], ignore_index=True)
    out = out.drop_duplicates(["leaid", "year"]).sort_values(["year", "leaid"])
    for c in ("rate_low", "rate_high", "rate_mid"):
        out[c] = out[c].round(1)
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT / "acgr.csv", index=False)

    print(f"\nWrote clean/output/acgr.csv: {len(out):,} rows")
    for y, g in out.groupby("year"):
        print(f"\nYear {y}: {g['leaid'].nunique():,} LEAs")
        print("  status:", g["status"].value_counts().to_dict())
        shown = g[g["status"].isin(["ok", "ok_range"])]
        print(f"  LEAs with an exact or narrow rate: {len(shown):,}")
        if len(shown):
            print(f"  median midpoint (narrow/exact): {shown['rate_mid'].median():.1f}")
            w = shown["cohort"].astype(float)
            if w.notna().any():
                ok = w.notna()
                print(f"  cohort-weighted midpoint: {np.average(shown.loc[ok, 'rate_mid'], weights=w[ok]):.1f}")
        print(f"  cohort known for {g['cohort'].notna().sum():,} LEAs; total CWD cohort {g['cohort'].sum():,}")
        print(f"  LEAs by state FIPS (top 5): {g['leaid'].str[:2].value_counts().head(5).to_dict()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
