"""Schools in each district, and English learners with IEPs, from the Civil Rights Data Collection 2023-24.

Writes two files:

clean/output/schools.csv.gz  one row per school (COMBOKEY) with K-12 students enrolled:
  leaid, combokey, name, grades (for example "K-5", "PK-8", "9-12", "Ungraded"),
  enr      students enrolled (TOT_ENR)
  iep      students with IEPs (TOT_IDEAENR, students served under IDEA)
  oos      students with IEPs given one or more out-of-school suspensions
           (TOT_DISCWDIS_SINGOOS_IDEA + TOT_DISCWDIS_MULTOOS_IDEA)
  rphys    students with IEPs physically restrained (TOT_RS_IDEA_PHYS)
  Each count is a whole number, "withheld" (-6/-11) or blank (not reported, -5/-3 or missing file row).

clean/output/el_iep.csv  one row per district (LEAID, 7 digits), summed over its schools:
  enr, el          all students; English learners among them (TOT_ELENR, the English learner enrollment)
  iep, iep_el      students with IEPs; those who are English learners (SCH_IDEAENR_EL)
  iep_elprog       students with IEPs enrolled in an English language instruction program (SCH_ELPROGENR_IDEA)
  el_iep_share     English learners per 100 students with IEPs   = 100 * iep_el / iep
  el_share         English learners per 100 students             = 100 * el / enr
  elprog_share     in an English language program, per 100 English learners with IEPs = 100 * iep_elprog / iep_el
  el_status        ok, ok_partial (some schools missing: a minimum), small (fewer than 10 students with IEPs),
                   hidden, not_reported, as in clean/access.py.
  National check (2023-24): 7,186,767 students with IEPs, 894,365 of them English learners (12.4 per 100);
  5,963,504 English learners among 48,153,584 students (12.4 per 100).

Codes: -9 = skipped, read as 0; -6/-11 withheld; -5/-3 not reported; _X (nonbinary) never flags.

Run: python clean/schools.py  (reads fetch/raw/crdc__*.zip)
"""
from __future__ import annotations

import glob
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MIN_N = 10
GRADES = ["PS", "KG"] + [f"G{g:02d}" for g in range(1, 13)]
SHORT = {"PS": "PK", "KG": "K", **{f"G{g:02d}": str(g) for g in range(1, 13)}}


def leaid(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.zfill(7)


def count(df: pd.DataFrame, stem: str) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Sum of _M, _F, _X columns; flags for withheld and not reported (X never flags: nonbinary is often -10)."""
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


def cell(total: pd.Series, hid: pd.Series, mis: pd.Series) -> pd.Series:
    """A count as text for the school file: whole number, "withheld", or blank (not reported)."""
    out = total.round().astype(int).astype(str)
    out = out.where(~mis, "")
    return out.where(~hid, "withheld")


def grades(row: pd.Series) -> str:
    """'K-5', 'PK-8', '6-8', '9-12'; gaps listed ('K-2, 6'); 'Ungraded' when only ungraded students."""
    on = [i for i, g in enumerate(GRADES) if row.get(f"SCH_GRADE_{g}") == "Yes"]
    if not on:
        return "Ungraded" if row.get("SCH_GRADE_UG") == "Yes" else ""
    runs, start, prev = [], on[0], on[0]
    for i in on[1:] + [None]:
        if i is not None and i == prev + 1:
            prev = i
            continue
        a, b = SHORT[GRADES[start]], SHORT[GRADES[prev]]
        runs.append(a if a == b else f"{a}-{b}")
        if i is not None:
            start = prev = i
    return ", ".join(runs)


def main() -> None:
    zips = sorted(glob.glob(str(ROOT / "fetch/raw/crdc__*.zip")))
    if not zips:
        sys.exit("No CRDC file in fetch/raw")
    z = zipfile.ZipFile(zips[-1])

    def read(short: str) -> pd.DataFrame:
        n = next(x for x in z.namelist() if x.replace("\\", "/").endswith(short))
        return pd.read_csv(z.open(n), dtype=str, encoding="latin-1", keep_default_na=False)

    ch = read("SCH/School Characteristics.csv")
    ch = pd.DataFrame({"combokey": ch.COMBOKEY, "name": ch.SCH_NAME.str.strip(), "grades": ch.apply(grades, axis=1)})

    enr = read("SCH/Enrollment.csv")
    e, eh, em = count(enr, "TOT_ENR")
    i, ih, im = count(enr, "TOT_IDEAENR")
    el, lh, lm = count(enr, "TOT_ELENR")
    ie, qh, qm = count(enr, "SCH_IDEAENR_EL")
    ip, ph, pm = count(enr, "SCH_ELPROGENR_IDEA")
    base = pd.DataFrame({"leaid": leaid(enr.LEAID), "combokey": enr.COMBOKEY, "enr_n": e, "enr": cell(e, eh, em), "iep": cell(i, ih, im)})

    # ---- English learners with IEPs, per district
    s = pd.DataFrame({"leaid": base.leaid, "enr": e, "el": el, "iep": i, "iep_el": ie, "iep_elprog": ip,
                      "hid": eh | ih | lh | qh, "mis": em | im | lm | qm})
    g = s.groupby("leaid").agg(schools=("enr", "size"), enr=("enr", "sum"), el=("el", "sum"), iep=("iep", "sum"),
                               iep_el=("iep_el", "sum"), iep_elprog=("iep_elprog", "sum"), hid=("hid", "sum"), mis=("mis", "sum"))
    bad = g.hid + g.mis
    st = np.where(bad >= g.schools, np.where(g.hid > 0, "hidden", "not_reported"),
                  np.where(g.iep < MIN_N, "small", np.where(bad > 0, "ok_partial", "ok")))
    ok = np.isin(st, ["ok", "ok_partial"])
    r = g[["schools", "enr", "el", "iep", "iep_el", "iep_elprog"]].round().astype(int)
    r["el_iep_share"] = np.where(ok, (100 * g.iep_el / g.iep.where(g.iep > 0)).round(1), np.nan)
    r["el_share"] = np.where(ok & (g.enr > 0), (100 * g.el / g.enr.where(g.enr > 0)).round(1), np.nan)
    r["elprog_share"] = np.where(ok & (g.iep_el >= MIN_N), (100 * g.iep_elprog / g.iep_el.where(g.iep_el > 0)).round(1), np.nan)
    r["el_status"] = st
    dst = ROOT / "clean/output/el_iep.csv"
    r.reset_index().to_csv(dst, index=False)
    print(f"wrote {dst} ({len(r):,} districts; usable {int(ok.sum()):,}); national: {100 * g.iep_el.sum() / g.iep.sum():.1f} English learners "
          f"per 100 students with IEPs, {100 * g.el.sum() / g.enr.sum():.1f} per 100 students")

    # ---- one row per school
    sus = read("SCH/Suspensions.csv")
    a, ah, am = count(sus, "TOT_DISCWDIS_SINGOOS_IDEA")
    b, bh, bm = count(sus, "TOT_DISCWDIS_MULTOOS_IDEA")
    sus = pd.DataFrame({"combokey": sus.COMBOKEY, "oos": cell(a + b, ah | bh, am | bm)})
    rs = read("SCH/Restraints and Seclusion.csv")
    p, rh, rm = count(rs, "TOT_RS_IDEA_PHYS")
    rs = pd.DataFrame({"combokey": rs.COMBOKEY, "rphys": cell(p, rh, rm)})
    out = (base.merge(ch, on="combokey", how="left").merge(sus, on="combokey", how="left").merge(rs, on="combokey", how="left"))
    out = out[(out.enr_n > 0) | (out.enr == "withheld")]   # schools with no K-12 students (for example preschool only) are left out
    out = out.sort_values(["leaid", "enr_n", "name"], ascending=[True, False, True])
    out = out[["leaid", "combokey", "name", "grades", "enr", "iep", "oos", "rphys"]].fillna("")
    dst = ROOT / "clean/output/schools.csv.gz"
    out.to_csv(dst, index=False, compression={"method": "gzip", "mtime": 0})
    print(f"wrote {dst} ({len(out):,} schools in {out.leaid.nunique():,} districts; "
          f"withheld: oos {int((out.oos == 'withheld').sum())}, restraint {int((out.rphys == 'withheld').sum())}; "
          f"not reported: oos {int((out.oos == '').sum())}, restraint {int((out.rphys == '').sum())})")


if __name__ == "__main__":
    main()
