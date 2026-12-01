"""Safety, support staff, early algebra, retention and corporal punishment for students with IEPs,
from the Civil Rights Data Collection 2023-24. Summed from schools to districts (LEAID, 7 digits).

Measures (all counts sum the _M, _F and _X columns):
  hbdis   students reported harassed or bullied on the basis of disability (TOT_HBREPORTED_DIS), per 1,000 students
  hbiep   students with IEPs reported harassed or bullied on the basis of sex, race or disability
          (SCH_HBREPORTED_{SEX,RAC,DIS}_IDEA), per 1,000 students with IEPs; hbnon = the same for students without IEPs.
          A student harassed on two bases is counted under each, so these are reports, not unique students.
  hbdisc  students with IEPs disciplined for harassment or bullying (SCH_HBDISCIPLINED_{SEX,RAC,DIS}_IDEA),
          per 1,000 students with IEPs; hbdiscnon = the same for students without IEPs.
  staff   school counselors, psychologists, social workers and nurses (FTE), per 1,000 students
  sped    FTE teachers fully certified in special education (SCH_FTETEACH_SPEDCERT: the CRDC asks for teachers
          "certified in" special education, whatever they teach), per 100 students with IEPs
  alg     Algebra I in grades 7-8 at schools that offer it: students with IEPs per 100 Algebra I takers
          (alg_share) beside students with IEPs per 100 students at the same schools (alg_enr_share).
          The CRDC has no enrollment by grade, so this is the same comparison clean/access.py makes.
  ret     students held back a grade (K-12), per 100 students with IEPs; retnon = per 100 students without IEPs
  corp    students given corporal punishment, per 100 students with IEPs; corpnon = per 100 students without
          disabilities. Only for districts with at least one school reporting that it uses corporal punishment.

"Students without IEPs" includes students with only a Section 504 plan.
Codes: -9 = skipped, read as 0; -6/-11 withheld; -5/-3 not reported. Status per measure as in clean/access.py:
ok, ok_partial (some schools missing, figure may be a minimum), small (fewer than 10 students in the group),
hidden, not_reported.

Run: python clean/crdc_more.py  (reads fetch/raw/crdc__*.zip, writes clean/output/crdc_more.csv)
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
# Corporal punishment is shown as reported. When fewer than 3 districts in a state report using it, the page
# leaves it out: a lone report in a state is too likely to be a reporting error to show (no legal claims are made).
CORP_RARE = 3
GRADES = ["KG"] + [f"G{g:02d}" for g in range(1, 13)]


def leaid(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.zfill(7)


def _flags(v: pd.Series, check: bool) -> tuple[pd.Series, pd.Series]:
    if not check:
        f = pd.Series(False, index=v.index)
        return f, f
    hid = v.isin([-6, -11])
    mis = v.isna() | v.isin([-5, -3]) | ((v < 0) & ~v.isin([-9, -6, -11, -10]))
    return hid, mis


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
        h, m = _flags(v, sex != "X")
        hid |= h
        mis |= m
        total += v.where(v >= 0, 0).fillna(0)
    return total, hid, mis


def plain(df: pd.DataFrame, col: str) -> tuple[pd.Series, pd.Series, pd.Series]:
    """A single numeric column (staff FTE)."""
    v = pd.to_numeric(df[col], errors="coerce")
    h, m = _flags(v, True)
    return v.where(v >= 0, 0).fillna(0), h, m


def many(df: pd.DataFrame, stems: list[str]) -> tuple[pd.Series, pd.Series, pd.Series]:
    t = pd.Series(0.0, index=df.index)
    hid = pd.Series(False, index=df.index)
    mis = pd.Series(False, index=df.index)
    for s in stems:
        a, h, m = count(df, s)
        t += a
        hid |= h
        mis |= m
    return t, hid, mis


def status(g: pd.DataFrame, den: str) -> np.ndarray:
    bad = g.hid + g.mis
    return np.where(bad >= g.schools, np.where(g.hid > 0, "hidden", "not_reported"),
                    np.where(g[den] < MIN_N, "small", np.where(bad > 0, "ok_partial", "ok")))


def main() -> None:
    zips = sorted(glob.glob(str(ROOT / "fetch/raw/crdc__*.zip")))
    if not zips:
        sys.exit("No CRDC file in fetch/raw")
    z = zipfile.ZipFile(zips[-1])

    def read(short: str, want=None) -> pd.DataFrame:
        n = next(x for x in z.namelist() if x.replace("\\", "/").endswith(short))
        keep = (lambda c: c in ("LEAID", "COMBOKEY") or want(c)) if want else None
        return pd.read_csv(z.open(n), dtype=str, encoding="latin-1", keep_default_na=False, usecols=keep)

    enr = read("SCH/Enrollment.csv")
    e_all, e_h, e_m = count(enr, "TOT_ENR")
    e_iep, i_h, i_m = count(enr, "TOT_IDEAENR")
    enr = pd.DataFrame({"COMBOKEY": enr.COMBOKEY, "enr": e_all, "enr_idea": e_iep, "e_bad": e_h | e_m | i_h | i_m})

    def attach(d: pd.DataFrame, cols: dict, hid, mis, keep=None) -> pd.DataFrame:
        s = pd.DataFrame({"leaid": leaid(d.LEAID), "COMBOKEY": d.COMBOKEY, "hid": hid, "mis": mis, **cols})
        if keep is not None:
            s = s[keep.values]
        s = s.merge(enr, on="COMBOKEY", how="left")
        s["mis"] |= s.enr.isna() | s.e_bad.fillna(True).astype(bool)
        s[["enr", "enr_idea"]] = s[["enr", "enr_idea"]].fillna(0)
        s["enr_non"] = (s.enr - s.enr_idea).clip(lower=0)
        return s

    def agg(s: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
        spec = {"schools": ("enr", "size"), "hid": ("hid", "sum"), "mis": ("mis", "sum"),
                "enr": ("enr", "sum"), "enr_idea": ("enr_idea", "sum"), "enr_non": ("enr_non", "sum")}
        spec.update({c: (c, "sum") for c in cols})
        return s.groupby("leaid").agg(**spec)

    def rate(num, den, ok, per):
        return np.where(ok & (den > 0), (per * num / den.where(den > 0)).round(1), np.nan)

    parts = []
    nat = {}

    # 1. Harassment or bullying
    h = read("SCH/Harassment or Bullying.csv", lambda c: "HBREPORTED" in c or "HBDISCIPLINED" in c)
    dis, dh, dm = count(h, "TOT_HBREPORTED_DIS")
    iep, ih, im = many(h, [f"SCH_HBREPORTED_{b}_IDEA" for b in ("SEX", "RAC", "DIS")])
    allr, ah, am = many(h, [f"TOT_HBREPORTED_{b}" for b in ("SEX", "RAC", "DIS")])
    dsi, sh_, sm = many(h, [f"SCH_HBDISCIPLINED_{b}_IDEA" for b in ("SEX", "RAC", "DIS")])
    dsa, th, tm = many(h, [f"TOT_HBDISCIPLINED_{b}" for b in ("SEX", "RAC", "DIS")])
    s = attach(h, {"hb_dis": dis, "hb_iep": iep, "hb_all": allr, "hd_iep": dsi, "hd_all": dsa},
               dh | ih | ah | sh_ | th, dm | im | am | sm | tm)
    s["hb_non"] = (s.hb_all - s.hb_iep).clip(lower=0)
    s["hd_non"] = (s.hd_all - s.hd_iep).clip(lower=0)
    g = agg(s, ["hb_dis", "hb_iep", "hb_non", "hd_iep", "hd_non"])
    r = pd.DataFrame(index=g.index)
    st_all, st_iep = status(g, "enr"), status(g, "enr_idea")
    ok_all, ok_iep = np.isin(st_all, ["ok", "ok_partial"]), np.isin(st_iep, ["ok", "ok_partial"])
    ok_non = ok_iep & (g.enr_non >= MIN_N)
    r["hb_schools"] = g.schools
    r["hb_enr"] = g.enr
    r["hb_enr_idea"] = g.enr_idea
    r["hbdis_n"] = g.hb_dis
    r["hbdis_rate"] = rate(g.hb_dis, g.enr, ok_all, 1000)
    r["hbdis_status"] = st_all
    r["hbiep_n"] = g.hb_iep
    r["hbiep_rate"] = rate(g.hb_iep, g.enr_idea, ok_iep, 1000)
    r["hbnon_rate"] = rate(g.hb_non, g.enr_non, ok_non, 1000)
    r["hbdisc_n"] = g.hd_iep
    r["hbdisc_rate"] = rate(g.hd_iep, g.enr_idea, ok_iep, 1000)
    r["hbdiscnon_rate"] = rate(g.hd_non, g.enr_non, ok_non, 1000)
    r["hbiep_status"] = st_iep
    parts.append(r)
    nat["hb"] = g.sum()

    # 2. Support staff
    d = read("SCH/School Support.csv", lambda c: c.startswith(("SCH_FTECOUNSELORS", "SCH_FTESERVICES", "SCH_FTETEACH_SPEDCERT", "SCH_FTETEACH_TOT")))
    cols, hid, mis = {}, pd.Series(False, index=d.index), pd.Series(False, index=d.index)
    for k, c in [("couns", "SCH_FTECOUNSELORS"), ("psy", "SCH_FTESERVICES_PSY"), ("soc", "SCH_FTESERVICES_SOC"),
                 ("nur", "SCH_FTESERVICES_NUR")]:
        cols[k], h_, m_ = plain(d, c)
        hid |= h_
        mis |= m_
    sped, sh2, sm2 = plain(d, "SCH_FTETEACH_SPEDCERT")
    s = attach(d, cols, hid, mis)
    g = agg(s, list(cols))
    st = status(g, "enr")
    ok = np.isin(st, ["ok", "ok_partial"])
    r = pd.DataFrame(index=g.index)
    r["staff_schools"] = g.schools
    for k in cols:
        r[f"{k}_fte"] = g[k].round(2)
    r["staff_fte"] = g[list(cols)].sum(axis=1).round(2)
    r["staff_enr"] = g.enr
    r["staff_rate"] = rate(r.staff_fte, g.enr, ok, 1000)
    r["staff_status"] = st
    parts.append(r)
    nat["staff"] = g.sum()

    s = attach(d, {"sped": sped}, sh2, sm2)
    g = agg(s, ["sped"])
    st = status(g, "enr_idea")
    ok = np.isin(st, ["ok", "ok_partial"])
    r = pd.DataFrame(index=g.index)
    r["sped_fte"] = g.sped.round(2)
    r["sped_enr_idea"] = g.enr_idea
    r["sped_rate"] = rate(g.sped, g.enr_idea, ok, 100)
    r["sped_status"] = st
    parts.append(r)
    nat["sped"] = g.sum()

    # 3. Algebra I in grades 7-8
    a = read("SCH/Algebra I.csv", lambda c: c in ("SCH_ALGENR_G07_IND", "SCH_ALGENR_G08_IND") or c.startswith(("TOT_ALGENR_G0708", "SCH_ALGENR_G0708_IDEA")))
    part, ph, pm = count(a, "TOT_ALGENR_G0708")
    piep, qh, qm = count(a, "SCH_ALGENR_G0708_IDEA")
    offers = a.SCH_ALGENR_G07_IND.eq("Yes") | a.SCH_ALGENR_G08_IND.eq("Yes") | part.gt(0)
    s = attach(a, {"part": part, "part_idea": piep}, ph | qh, pm | qm, keep=offers)
    g = agg(s, ["part", "part_idea"])
    st = status(g, "part")
    ok = np.isin(st, ["ok", "ok_partial"])
    r = pd.DataFrame(index=g.index)
    r["alg_schools"] = g.schools
    r["alg_part"] = g.part
    r["alg_part_idea"] = g.part_idea
    r["alg_share"] = rate(g.part_idea, g.part, ok, 100)
    r["alg_enr_share"] = rate(g.enr_idea, g.enr, ok, 100)
    r["alg_status"] = st
    parts.append(r)
    nat["alg"] = g.sum()

    # 4. Retention
    t = read("SCH/Retention.csv", lambda c: c.startswith("TOT_RET_") or (c.startswith("SCH_RET_") and "_IDEA_" in c))
    ra, rh, rm = many(t, [f"TOT_RET_{gr}" for gr in GRADES])
    ri, qh, qm = many(t, [f"SCH_RET_{gr}_IDEA" for gr in GRADES])
    s = attach(t, {"ret_all": ra, "ret_iep": ri}, rh | qh, rm | qm)
    s["ret_non"] = (s.ret_all - s.ret_iep).clip(lower=0)
    g = agg(s, ["ret_iep", "ret_non"])
    st = status(g, "enr_idea")
    ok = np.isin(st, ["ok", "ok_partial"])
    r = pd.DataFrame(index=g.index)
    r["ret_n"] = g.ret_iep
    r["ret_rate"] = rate(g.ret_iep, g.enr_idea, ok, 100)
    r["retnon_rate"] = rate(g.ret_non, g.enr_non, ok & (g.enr_non >= MIN_N), 100)
    r["ret_status"] = st
    parts.append(r)
    nat["ret"] = g.sum()

    # 5. Corporal punishment
    c = read("SCH/Corporal Punishment.csv", lambda c: c in ("SCH_CORP_IND", "LEA_STATE") or c.startswith(("TOT_DISCWDIS_CORP_IDEA", "TOT_DISCWODIS_CORP")))
    ci, ch, cm = count(c, "TOT_DISCWDIS_CORP_IDEA")
    cn, nh, nm = count(c, "TOT_DISCWODIS_CORP")
    uses = c.SCH_CORP_IND.eq("Yes") | (ci + cn).gt(0)
    s = attach(c, {"corp_iep": ci, "corp_non": cn, "uses": uses.astype(int)}, ch | nh, cm | nm)
    g = agg(s, ["corp_iep", "corp_non", "uses"])
    g = g[g.uses > 0]
    lea_st = pd.Series(c.LEA_STATE.values, index=leaid(c.LEAID)).groupby(level=0).first()
    g_st = lea_st.reindex(g.index)
    n_by_st = g_st.value_counts()
    rare = g_st.map(n_by_st).fillna(0).lt(CORP_RARE).values
    banned = np.zeros(len(g), dtype=bool)
    st = status(g, "enr_idea")
    ok = np.isin(st, ["ok", "ok_partial"])
    r = pd.DataFrame(index=g.index)
    r["corp_schools_using"] = g.uses
    r["corp_n"] = g.corp_iep
    r["corp_rate"] = rate(g.corp_iep, g.enr_idea, ok, 100)
    r["corpnon_rate"] = rate(g.corp_non, g.enr_non, ok & (g.enr_non >= MIN_N), 100)
    r["corp_status"] = np.where(rare, "not_shown", st)
    r["corp_check"] = rare
    parts.append(r)
    nat["corp"] = g[~banned].sum()

    out = parts[0]
    for p in parts[1:]:
        out = out.join(p, how="outer")
    out = out.reset_index()
    dst = ROOT / "clean/output/crdc_more.csv"
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(dst, index=False)

    # National check (all schools, including those with missing pieces)
    n = nat["hb"]
    print(f"students enrolled {n.enr:,.0f}; with IEPs {n.enr_idea:,.0f}")
    print(f"harassed on the basis of disability: {n.hb_dis:,.0f} students, {1000 * n.hb_dis / n.enr:.2f} per 1,000")
    print(f"reports of harassment (sex, race, disability) per 1,000: with IEPs {1000 * n.hb_iep / n.enr_idea:.2f}, "
          f"without {1000 * n.hb_non / n.enr_non:.2f}")
    print(f"disciplined for harassment per 1,000: with IEPs {1000 * n.hd_iep / n.enr_idea:.2f}, without {1000 * n.hd_non / n.enr_non:.2f}")
    n = nat["staff"]
    print(f"support staff FTE: counselors {n.couns:,.0f}, psychologists {n.psy:,.0f}, social workers {n.soc:,.0f}, "
          f"nurses {n.nur:,.0f}; {1000 * (n.couns + n.psy + n.soc + n.nur) / n.enr:.2f} per 1,000 students")
    n = nat["sped"]
    print(f"teachers certified in special education {n.sped:,.0f} FTE; {100 * n.sped / n.enr_idea:.2f} per 100 students with IEPs")
    n = nat["alg"]
    print(f"Algebra I grades 7-8: {n.part:,.0f} students, {n.part_idea:,.0f} with IEPs = {100 * n.part_idea / n.part:.1f} per 100 "
          f"vs {100 * n.enr_idea / n.enr:.1f} per 100 at the same schools")
    n = nat["ret"]
    print(f"held back: {n.ret_iep:,.0f} with IEPs ({100 * n.ret_iep / n.enr_idea:.2f} per 100) vs "
          f"{n.ret_non:,.0f} without ({100 * n.ret_non / n.enr_non:.2f} per 100)")
    n = nat["corp"]
    print(f"corporal punishment: districts reporting it where fewer than {CORP_RARE} districts in the state do: {int(rare.sum())}")
    print(f"corporal punishment (districts that report using it): {n.corp_iep:,.0f} with IEPs ({100 * n.corp_iep / n.enr_idea:.2f} per 100) vs "
          f"{n.corp_non:,.0f} without disabilities ({100 * n.corp_non / n.enr_non:.2f} per 100)")
    for m in ["hbdis", "hbiep", "staff", "sped", "alg", "ret", "corp"]:
        print(f"  {m}: usable districts {int(out[m + '_status'].isin(['ok', 'ok_partial']).sum()):,}")
    print(f"wrote {dst} ({len(out):,} districts)")


if __name__ == "__main__":
    main()
