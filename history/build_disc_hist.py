"""Discipline and safety for students with IEPs over time, by district, from the Civil Rights Data Collection (CRDC).
School files summed to districts, as the atlas does for 2023-24 and as build_discipline.py does for suspensions.

Years (fall of the school year): 2009 (2009-10), 2011, 2013, 2015, 2017, 2020, 2021.
2009-10 was a sample of about 7,000 districts (with all their schools); later years cover every public school district.
In the 2009-10 public file, every school count is rounded to a multiple of 5; in the 2011-12 public file, school counts
of 1 to 3 appear as 2 (no 1s or 3s occur), and "‡" marks a withheld figure. A negative code (not applicable, withheld, not reported) is read
as 0 for a school, matching build_discipline.py.

Per district and year, counts of students (not incidents):
  [students with IEPs (IDEA), with IEPs given one or more out-of-school suspensions, with IEPs physically restrained,
   with IEPs mechanically restrained, with IEPs secluded, with IEPs referred to law enforcement,
   students without disabilities, students without disabilities given one or more out-of-school suspensions,
   all students enrolled]
A count is null when no school in the district reported the item that year.

A district-year is left out when its share of students with IEPs in the CRDC is more than 35% away from the atlas's
screened IEP share for that year (district_trends.json.gz, measure "i"), the check build_groups_hist.py uses; years with
no screened share are kept.

Usage: python history/build_disc_hist.py RAW_DIR   (RAW_DIR holds 2009-10.zip, 2011-12.zip, ... as downloaded by
fetch/history/download_history.py; the files are the "YYYY-YY-crdc-data.zip" bundles renamed, or pass --names crdc)
Writes build/history/district_disc_hist.json.gz: {leaid: {fall_year: [9 counts]}}."""
import gzip
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "history" / "district_disc_hist.json.gz"
YEARS = (2009, 2011, 2013, 2015, 2017, 2020, 2021)
FIELDS = ("e", "o", "rp", "rm", "sc", "rf", "en", "on", "et")


def leaid(s):
    return s.astype(str).str.strip().str.replace(r"\.0$", "", regex=True).str.zfill(7)


def zip_for(raw: Path, year: int) -> zipfile.ZipFile:
    tag = f"{year}-{str(year + 1)[2:]}"
    for name in (f"{tag}.zip", f"{tag}-crdc-data.zip"):
        if (raw / name).exists():
            return zipfile.ZipFile(raw / name)
    raise FileNotFoundError(f"no CRDC archive for {tag} in {raw}")


def num(df, cols):
    """Sum of the given columns per school; codes below zero and text (such as "-" or "‡") count as 0.
    Also says, per school, whether any of the columns held a usable number."""
    v = df[cols].apply(pd.to_numeric, errors="coerce")
    return v.where(v > 0, 0).sum(axis=1), v.notna().any(axis=1)


def by_district(lid, parts: dict) -> pd.DataFrame:
    """parts: field -> (per-school sum, per-school reported flag). Reported flags become null counts at district level."""
    cols = {}
    for k, (s, ok) in parts.items():
        cols[k] = s
        cols[k + "_ok"] = ok.astype(int)
    d = pd.DataFrame(cols).assign(leaid=lid.values).groupby("leaid").sum()
    for k in parts:
        d.loc[d[k + "_ok"] == 0, k] = float("nan")
        d = d.drop(columns=k + "_ok")
    return d


# ---------------------------------------------------------------- 2009-10 and 2011-12: one workbook per item

def early(year: int, z: zipfile.ZipFile) -> pd.DataFrame:
    names = [n for n in z.namelist() if n.endswith(".xlsx") and "$" not in n.rsplit("/", 1)[-1]]

    def book(pattern: str) -> pd.DataFrame:
        hits = [n for n in names if re.search(pattern, n, re.I)]
        if not hits:
            raise FileNotFoundError(f"{year}: no file matching {pattern}")
        print(f"  {year}: reading {hits[0].rsplit('/', 1)[-1]}", flush=True)
        df = pd.read_excel(io.BytesIO(z.read(hits[0])), sheet_name=0, dtype=str)
        df = df[df.LEAID.notna()]
        df.index = df.COMBOKEY.astype(str).str.strip()
        return df[~df.index.duplicated()]

    def tot(df, stem_re: str):
        cols = [c for c in df.columns if re.fullmatch(stem_re, c)]
        if not cols:
            raise KeyError(f"{year}: no columns matching {stem_re}")
        return num(df, cols)

    enr = book(r"Overall Enrollment\.xlsx$")
    lid = leaid(enr.LEAID)
    e, e_ok = tot(enr, r"[MF]_DIS_IDEA_[57]_ENROL")
    et, et_ok = tot(enr, r"[MF]_TOT_[57]_ENROL")
    e5, _ = tot(enr, r"[MF]_DIS_504_[57]_ENROL")
    parts = {"e": (e, e_ok), "et": (et, et_ok), "en": ((et - e - e5).clip(lower=0), et_ok)}
    if year == 2009:
        files = {"o1": (r"W Dis Receiving only one out-of-school", r"[MF]_TOT_IDEA_[57]_SINGLE_SUS_DIS"),
                 "o2": (r"W Dis Receiving more than 1 out-of-school", r"[MF]_TOT_IDEA_[57]_MULT_SUS_DIS"),
                 "rp": (r"\(idea\) subj to physical restraint", r"[MF]_TOT_[57]_PHYS_REST_IDEA"),
                 "rm": (r"\(idea\) subj to mechanic", r"[MF]_TOT_[57]_MECH_REST_IDEA"),
                 "sc": (r"\(idea\) subj to seclusion", r"[MF]_TOT_[57]_SECL\w*_IDEA"),
                 "rf": (r"W Dis Referral to law enforcement", r"[MF]_TOT_IDEA_[57]_LAW_DIS"),
                 "n1": (r"Wo Dis Receiving only one out-of-school", r"[MF]_TOT_[57]_SINGLE_SUS_NO_DIS"),
                 "n2": (r"Wo Dis Receiving more than 1 out-of-school", r"[MF]_TOT_[57]_MULT_SUS_NO_DIS")}
    else:
        files = {"o1": (r"_36-3 ", r"[MF]_TOT_IDEA_7_SINGLE_SUS_DIS"),
                 "o2": (r"_36-4 ", r"[MF]_TOT_IDEA_7_MULT_SUS_DIS"),
                 "rp": (r"41-2 - w dis IDEA subj to phys", r"[MF]_TOT_7_PHYS_REST_IDEA"),
                 "rm": (r"41-1 - w dis IDEA subj to mech", r"[MF]_TOT_7_MECH_REST_IDEA"),
                 "sc": (r"41-3 - w dis IDEA subj to secl", r"[MF]_TOT_7_SECL\w*_IDEA"),
                 "rf": (r"_36-8 ", r"[MF]_TOT_IDEA_7_LAW_DIS"),
                 "n1": (r"_35-3 ", r"[MF]_TOT_7_SINGLE_SUS_NO_DIS"),
                 "n2": (r"_35-4 ", r"[MF]_TOT_7_MULT_SUS_NO_DIS")}
    got = {}
    for k, (fpat, cpat) in files.items():
        df = book(fpat).reindex(enr.index)
        got[k] = tot(df, cpat)
    parts["o"] = (got["o1"][0] + got["o2"][0], got["o1"][1] | got["o2"][1])
    parts["on"] = (got["n1"][0] + got["n2"][0], got["n1"][1] | got["n2"][1])
    for k in ("rp", "rm", "sc", "rf"):
        parts[k] = got[k]
    return by_district(lid, parts)


# ---------------------------------------------------------------- 2013-14 onward: the layout build_discipline.py reads

STEMS = {"e": ["TOT_IDEAENR"], "et": ["TOT_ENR"], "e5": ["TOT_504ENR"],
         "o": ["TOT_DISCWDIS_SINGOOS_IDEA", "TOT_DISCWDIS_MULTOOS_IDEA"], "on": ["TOT_DISCWODIS_SINGOOS", "TOT_DISCWODIS_MULTOOS"],
         "rp": ["TOT_RS_IDEA_PHYS"], "rm": ["TOT_RS_IDEA_MECH"], "sc": ["TOT_RS_IDEA_SECL"], "rf": ["TOT_DISCWDIS_REF_IDEA"]}
RACE_STEMS = {"e": ["SCH_IDEAENR"], "o": ["SCH_DISCWDIS_SINGOOS_IDEA", "SCH_DISCWDIS_MULTOOS_IDEA"], "on": ["SCH_DISCWODIS_SINGOOS", "SCH_DISCWODIS_MULTOOS"],
              "rp": ["SCH_RS_IDEA_PHYS"], "rm": ["SCH_RS_IDEA_MECH"], "sc": ["SCH_RS_IDEA_SECL"], "rf": ["SCH_DISCWDIS_REF_IDEA"]}
RACES = ("HI", "AM", "AS", "HP", "BL", "WH", "TR")
KEEP = re.compile(r"^(LEAID|SCHID|COMBOKEY|(TOT|SCH)_(IDEAENR|ENR|504ENR|ENR_IDEA|ENR_504|DISCWDIS_(SING|MULT)OOS_IDEA|DISCWODIS_(SING|MULT)OOS|RS_IDEA_(PHYS|MECH|SECL)|DISCWDIS_REF_IDEA)(_[A-Z]{2})?_[MFX])$")


def total(df, k):
    cols = [f"{s}_{x}" for s in STEMS.get(k, []) for x in ("M", "F", "X") if f"{s}_{x}" in df.columns]
    if not cols:
        cols = [f"{s}_{r}_{x}" for s in RACE_STEMS.get(k, []) for r in RACES for x in ("M", "F", "X") if f"{s}_{r}_{x}" in df.columns]
    if not cols and k in ("e", "e5"):
        alt = {"e": "SCH_ENR_IDEA", "e5": "SCH_ENR_504"}[k]
        cols = [f"{alt}_{x}" for x in ("M", "F", "X") if f"{alt}_{x}" in df.columns]
    if not cols:
        return None
    return num(df, cols)


def later(year: int, z: zipfile.ZipFile) -> pd.DataFrame:
    names = z.namelist()

    def rd_csv(n):
        print(f"  {year}: reading {n.rsplit('/', 1)[-1]}", flush=True)
        head = pd.read_csv(z.open(n), nrows=0, encoding="latin-1").columns
        return pd.read_csv(z.open(n), dtype=str, encoding="latin-1", usecols=[c for c in head if KEEP.match(c)])

    if year == 2013:
        def rd(end):
            n = next(n for n in names if n.endswith(end))
            print(f"  {year}: reading {end}", flush=True)
            df = pd.read_excel(io.BytesIO(z.read(n)), dtype=str)
            return df[[c for c in df.columns if KEEP.match(c)]]
        frames = [rd("03 Enrollment.xlsx"), rd("11-2 Suspensions (required elements).xlsx"), rd("12 Student Referrals and Arrests.xlsx"),
                  rd("15 Restraint and Seclusion.xlsx")]
    elif year == 2015:
        frames = [rd_csv(next(n for n in names if n.endswith("CRDC 2015-16 School Data.csv")))]
    else:
        frames = [rd_csv(next(n for n in names if re.search(rf"(SCH|School)/(CRDC/CSV/)?{f}\.csv$", n)))
                  for f in ("Enrollment", "Suspensions", "Referrals and Arrests", "Restraint and Seclusion")]
    out = []
    for df in frames:
        lid = leaid(df.LEAID)
        parts = {}
        for k in ("e", "et", "e5", "o", "on", "rp", "rm", "sc", "rf"):
            t = total(df, k)
            if t is not None:
                parts[k] = t
        out.append(by_district(lid, parts))
    d = pd.concat(out, axis=1)
    d = d.loc[:, ~d.columns.duplicated()]
    d["en"] = (d.et - d.e - d.get("e5", 0)).clip(lower=0)
    return d


def main():
    raw = Path(sys.argv[1] if len(sys.argv) > 1 else "raw/crdc")
    years = [int(a) for a in sys.argv[2:]] or list(YEARS)
    tpath = ROOT / "build" / "history" / "district_trends.json.gz"
    screen = json.loads(gzip.open(tpath).read()) if tpath.exists() else {}
    res: dict = {}
    if OUT.exists() and sys.argv[2:]:             # rebuilding some years only: keep the others
        res = json.loads(gzip.open(OUT).read())
    for y in years:
        z = zip_for(raw, y)
        d = early(y, z) if y < 2013 else later(y, z)
        d = d.reindex(columns=list(FIELDS))
        dropped = 0
        for lid, row in d.iterrows():
            e, et = row.e, row.et
            if pd.isna(e) or e <= 0:
                continue
            ref = (screen.get(lid, {}).get("i") or {}).get(str(y))
            if ref and pd.notna(et) and et > 0 and abs(100 * e / et - ref) > 0.35 * ref:
                dropped += 1
                continue
            res.setdefault(lid, {})[str(y)] = [None if pd.isna(row[k]) else int(row[k]) for k in FIELDS]
        n = d.e.notna() & (d.e > 0)
        tot = d[n].sum()
        print(f"{y}: {int(n.sum()):,} districts with students with IEPs ({dropped:,} left out by the IEP-share check); national per 100 with IEPs: "
              f"OOS {100 * tot.o / tot.e:.1f}, physical restraint {100 * tot.rp / tot.e:.2f}, mechanical {100 * tot.rm / tot.e:.2f}, "
              f"seclusion {100 * tot.sc / tot.e:.2f}, referral {100 * tot.rf / tot.e:.2f}", flush=True)
    for lid in list(res):
        res[lid] = dict(sorted(res[lid].items()))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        json.dump(res, f, separators=(",", ":"))
    print(f"Wrote {OUT} ({OUT.stat().st_size:,} bytes, {len(res):,} districts)")


if __name__ == "__main__":
    main()
