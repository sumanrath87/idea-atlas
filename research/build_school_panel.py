"""One compact school file per CRDC year for the English learner and IEP study.

python research/build_school_panel.py 2017-18 2020-21
Reads research/out/<year>_{enrollment,suspensions,characteristics}.csv.gz (from crdc_extract.py) and writes
research/data/schools_<year>.csv.gz with the same columns for every year, plus research/data/columns_<year>.txt
naming the source columns used. English learners are "LEP" in older files and "EL" in newer ones.
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "clean"))
from schools import count, grades  # same suppression rules as the atlas

CAND = {
    "enr": [["TOT_ENR"]],
    "el": [["TOT_ELENR"], ["TOT_LEPENR"], ["SCH_ENR_EL"], ["SCH_ENR_LEP"]],
    "iep": [["TOT_IDEAENR"], ["SCH_ENR_IDEA"]],
    "s504": [["TOT_504ENR"], ["SCH_ENR_504"]],
    "iep_el": [["SCH_IDEAENR_EL"], ["SCH_IDEAENR_LEP"]],
    "el504": [["SCH_504ENR_EL"], ["SCH_504ENR_LEP"]],
    "iep_elprog": [["SCH_ELPROGENR_IDEA"], ["SCH_LEPPROGENR_IDEA"]],
    "oos_iep": [["TOT_DISCWDIS_SINGOOS_IDEA", "TOT_DISCWDIS_MULTOOS_IDEA"]],
    "oos_iep_el": [["SCH_DISCWDIS_SINGOOS_EL", "SCH_DISCWDIS_MULTOOS_EL"], ["SCH_DISCWDIS_SINGOOS_LEP", "SCH_DISCWDIS_MULTOOS_LEP"]],
    "oos_wodis": [["TOT_DISCWODIS_SINGOOS", "TOT_DISCWODIS_MULTOOS"]],
    "oos_wodis_el": [["SCH_DISCWODIS_SINGOOS_EL", "SCH_DISCWODIS_MULTOOS_EL"], ["SCH_DISCWODIS_SINGOOS_LEP", "SCH_DISCWODIS_MULTOOS_LEP"]],
}


def level(s):
    if not isinstance(s, str) or not s or s == "Ungraded":
        return "other"
    v = {"PK": -1, "K": 0}
    parts = s.replace(",", "-").split("-")
    lo, hi = parts[0].strip(), parts[-1].strip()
    lo = v.get(lo, int(lo) if lo.isdigit() else 99); hi = v.get(hi, int(hi) if hi.isdigit() else 99)
    if hi <= 6: return "elementary"
    if lo >= 9: return "high"
    if lo >= 5 and hi <= 9: return "middle"
    return "other"


def build(year, src=HERE / "out"):
    rd = lambda t: pd.read_csv(src / f"{year}_{t}.csv.gz", dtype=str, keep_default_na=False).rename(columns=str.strip)
    enr, sus, ch = rd("enrollment"), rd("suspensions"), rd("characteristics")
    sus = sus.set_index("COMBOKEY").reindex(enr.COMBOKEY).reset_index()
    S = pd.DataFrame({"leaid": enr.LEAID.str.zfill(7), "combokey": enr.COMBOKEY, "state": enr.LEA_STATE})
    bad = np.zeros(len(S), bool); used = []
    for name, options in CAND.items():
        df = sus if name.startswith("oos") else enr
        for stems in options:
            if all(any(c.startswith(st + "_") for c in df.columns) for st in stems):
                tot = 0
                for st in stems:
                    t, h, m = count(df, st); tot = tot + t; bad |= (h | m).values
                S[name] = np.asarray(tot); used.append(f"{name}: {' + '.join(stems)}"); break
        else:
            S[name] = np.nan; used.append(f"{name}: NOT FOUND")
    S["bad"] = bad
    chi = ch.set_index("COMBOKEY")
    for c, col in [("sped_school", "SCH_STATUS_SPED"), ("alt_school", "SCH_STATUS_ALT"), ("charter", "SCH_STATUS_CHARTER")]:
        S[c] = S.combokey.map(chi[col]).eq("Yes") if col in chi.columns else False
    S["grades"] = S.combokey.map(chi.apply(grades, axis=1))
    S["level"] = S.grades.map(level)
    return S, used


if __name__ == "__main__":
    out = HERE / "data"; out.mkdir(exist_ok=True)
    for y in sys.argv[1:]:
        S, used = build(y)
        S.to_csv(out / f"schools_{y}.csv.gz", index=False)
        (out / f"columns_{y}.txt").write_text("\n".join(used) + "\n")
        print(y, S.shape, *used, sep="\n  ")
