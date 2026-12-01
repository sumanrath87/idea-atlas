"""Advanced courses and gifted programs for students with IEPs, from the Civil Rights Data Collection 2023-24.

For each program (Advanced Placement, gifted and talented, dual enrollment, calculus) this sums, over the
district's schools that OFFER the program:
  part      students in the program
  part_idea students with IEPs in the program
  enr       all students enrolled at those schools
  enr_idea  students with IEPs enrolled at those schools
and reports two shares per district, both per 100 students:
  <p>_share     students with IEPs among students in the program  = 100 * part_idea / part
  <p>_enr_share students with IEPs among all students at the same schools = 100 * enr_idea / enr
If students with IEPs took part at the same rate as everyone else, the two would be about equal.

Codes: -9 = skipped (school does not offer or reported none) read as 0; -6/-11 withheld; -5/-3 not reported.
A district whose program schools withheld or did not report a needed count gets status "ok_partial"
(figure is a minimum) unless every program school is missing, which gives "hidden" or "not_reported".
Shares need at least 10 students in the program, otherwise status "small".

Run: python clean/access.py  (reads fetch/raw/crdc__*.zip, writes clean/output/access.csv)
"""
from __future__ import annotations

import glob
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MIN_PART = 10

# program key: (file, school offers indicator or None, total stem, IEP stem)
PROGRAMS = {
    "ap": ("SCH/Advanced Placement.csv", "SCH_APENR_IND", "TOT_APENR", "SCH_APENR_IDEA"),
    "gt": ("SCH/Gifted and Talented.csv", "SCH_GT_IND", "TOT_GTENR", "SCH_GTENR_IDEA"),
    "dual": ("SCH/Dual Enrollment.csv", "SCH_DUAL_IND", "TOT_DUALENR", "SCH_DUALENR_IDEA"),
    "calc": ("SCH/Calculus.csv", None, "TOT_MATHENR_CALC", "SCH_MATHENR_CALC_IDEA"),
}


def leaid(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.zfill(7)


def count(df: pd.DataFrame, stem: str) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Sum of _M, _F, _X columns; flags for withheld and not-reported (X never flags: nonbinary is often -10)."""
    total = pd.Series(0.0, index=df.index)
    hid = pd.Series(False, index=df.index)
    mis = pd.Series(False, index=df.index)
    for sex in ("M", "F", "X"):
        c = f"{stem}_{sex}"
        if c not in df.columns:
            continue
        v = pd.to_numeric(df[c], errors="coerce")
        if sex != "X":
            hid |= v.isin([-6, -11])
            mis |= v.isna() | v.isin([-5, -3]) | ((v < 0) & ~v.isin([-9, -6, -11, -10]))
        total += v.where(v >= 0, 0).fillna(0)
    return total, hid, mis


def main() -> None:
    zips = sorted(glob.glob(str(ROOT / "fetch/raw/crdc__*.zip")))
    if not zips:
        sys.exit("No CRDC file in fetch/raw")
    z = zipfile.ZipFile(zips[-1])

    def read(short: str) -> pd.DataFrame:
        n = next(x for x in z.namelist() if x.replace("\\", "/").endswith(short))
        return pd.read_csv(z.open(n), dtype=str, encoding="latin-1", keep_default_na=False)

    enr = read("SCH/Enrollment.csv")
    e_all, e_h, e_m = count(enr, "TOT_ENR")
    e_iep, i_h, i_m = count(enr, "TOT_IDEAENR")
    enr = pd.DataFrame({"COMBOKEY": enr.COMBOKEY, "enr": e_all, "enr_idea": e_iep, "e_bad": e_h | e_m | i_h | i_m})

    out = None
    for p, (fname, ind, tot, iep) in PROGRAMS.items():
        d = read(fname)
        part, ph, pm = count(d, tot)
        piep, qh, qm = count(d, iep)
        offers = d[ind].eq("Yes") if ind else part.gt(0)
        s = pd.DataFrame({"leaid": leaid(d.LEAID), "COMBOKEY": d.COMBOKEY, "offers": offers,
                          "part": part, "part_idea": piep, "hid": ph | qh, "mis": pm | qm})
        s = s[s.offers].merge(enr, on="COMBOKEY", how="left")
        s["mis"] |= s.enr.isna() | s.e_bad.fillna(True).astype(bool)
        s[["enr", "enr_idea"]] = s[["enr", "enr_idea"]].fillna(0)
        g = s.groupby("leaid").agg(schools=("part", "size"), part=("part", "sum"), part_idea=("part_idea", "sum"),
                                   enr=("enr", "sum"), enr_idea=("enr_idea", "sum"), hid=("hid", "sum"), mis=("mis", "sum"))
        bad = g.hid + g.mis
        status = np.where(bad >= g.schools, np.where(g.hid > 0, "hidden", "not_reported"),
                          np.where(g.part < MIN_PART, "small", np.where(bad > 0, "ok_partial", "ok")))
        ok = np.isin(status, ["ok", "ok_partial"])
        r = pd.DataFrame(index=g.index)
        r[f"{p}_schools"] = g.schools
        r[f"{p}_part"] = g.part
        r[f"{p}_part_idea"] = g.part_idea
        r[f"{p}_share"] = np.where(ok, (100 * g.part_idea / g.part.where(g.part > 0)).round(1), np.nan)
        r[f"{p}_enr_share"] = np.where(ok & (g.enr > 0), (100 * g.enr_idea / g.enr.where(g.enr > 0)).round(1), np.nan)
        r[f"{p}_status"] = status
        out = r if out is None else out.join(r, how="outer")
        print(f"{p}: {len(g):,} districts offer it; usable {int(ok.sum()):,}; "
              f"national share with IEPs {100 * g.part_idea.sum() / g.part.sum():.1f} in program vs "
              f"{100 * g.enr_idea.sum() / g.enr.sum():.1f} enrolled at the same schools")

    out = out.reset_index()
    dst = ROOT / "clean/output/access.csv"
    out.to_csv(dst, index=False)
    print(f"wrote {dst} ({len(out):,} districts)")


if __name__ == "__main__":
    main()
