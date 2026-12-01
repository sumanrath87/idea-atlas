"""Preschool special education (children ages 3 to 5 with IEPs), from the IDEA Part B files for 2024-25.

Reads, in the same way as clean/build_districts.py (latin-1, header row after a block of notes, -8 and -9 codes):
  fetch/raw/idea_environments__*.csv  where preschoolers with IEPs get their services
  fetch/raw/idea_child_count__*.csv   preschoolers with IEPs by disability category
Writes clean/output/preschool.csv, one row per district:
  ec_total        children ages 3 to 5 with IEPs (educational environments file)
  reg_share       per 100: in a regular early childhood program at least 10 hours a week and getting most
                  services there (federal indicator 6A)
  regoth_share    per 100: in a regular early childhood program but fewer than 10 hours a week, or getting most
                  services somewhere else
  sep_share       per 100: separate special education class, separate school or residential facility (indicator 6B)
  home_share      per 100: services at home
  spl_share       per 100: services at a service provider's location
  dd_share, speech_share, autism_share, other_share
                  per 100 preschoolers with IEPs (child count file) in each disability category
Each figure has a _status column: ok, ok_minimum (some parts withheld, so the figure is "at least"),
hidden (-8, withheld for privacy), quality (-9, flagged), small_group (fewer than 10 children),
none (no children), not_reported. Withheld cells are never estimated.

Run: python clean/preschool.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_districts import MIN, PER, RULES, idea_val, read_idea  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "clean" / "output"

EC = "Early Childhood "
ENV = {  # key: column names (without the "Early Childhood " prefix) that are added together
    "reg": ["Services in Regular Early Childhood Program (at least 10 hours)"],
    "regoth": ["Other Location Regular Early Childhood Program (at least 10 hours)",
               "Services in Regular Early Childhood Program (less than 10 hours)",
               "Other Location Regular Early Childhood Program (less than 10 hours)"],
    "sep": ["Separate Class", "Separate School", "Residential Facility"],
    "home": ["Home"],
    "spl": ["Service Provider Location"],
}
PARTIAL: set[tuple[str, str]] = set()   # (leaid, column) of combined cells where some component was withheld
CATS = {"dd": ["Developmental delay"], "speech": ["Speech or language impairment"], "autism": ["Autism"]}


def combine(df: pd.DataFrame) -> pd.DataFrame:
    """Add the combined records in config/rules.yml (New York City) as a sum of their component districts,
    matched by name within the same state, as clean/build_districts.py does. A cell withheld in any component
    is left out of the sum; when no component has a figure the cell stays withheld."""
    rows = []
    for cmb in RULES.get("combined_districts", []):
        kids = df[df.leaid.str[:2].eq(cmb["leaid"][:2]) & df["LEA Name"].str.contains(cmb["components_match"], case=False, regex=True)]
        if kids.empty:
            continue
        r = kids.iloc[0].copy()
        for c in [c for c in df.columns if c.startswith(EC)]:
            vals = [idea_val(v) for v in kids[c]]
            oks = [v for v, st in vals if st == "ok"]
            r[c] = str(int(sum(oks))) if oks else ("-8" if vals[0][1] == "hidden" else "")
            if oks and len(oks) < len(vals):
                PARTIAL.add((cmb["leaid"], c))
        r["leaid"], r["LEA Name"] = cmb["leaid"], "Combined record"
        rows.append(r)
    df = df[~df.leaid.isin([c["leaid"] for c in RULES.get("combined_districts", [])])]
    return pd.concat([df, pd.DataFrame(rows)], ignore_index=True) if rows else df


def part(r, cols: list[str], den: float, den_st: str, den_col: str) -> tuple[float, str]:
    """Share per 100 of the denominator, for one or more columns added together."""
    if (r.leaid, EC + den_col) in PARTIAL:   # a combined total with withheld parts: no share can be trusted
        return np.nan, "hidden"
    if den_st != "ok":
        return np.nan, den_st
    if den == 0:
        return np.nan, "none"
    if den < MIN:
        return np.nan, "small_group"
    vals = [idea_val(r[EC + c]) for c in cols]
    oks = [v for v, st in vals if st == "ok"]
    bad = [st for _, st in vals if st != "ok"] + ["hidden" for c in cols if (r.leaid, EC + c) in PARTIAL]
    if bad and not sum(oks):          # nothing known except zeros: never shown as "at least 0"
        return np.nan, bad[0]
    return round(PER * sum(oks) / den, 1), ("ok_minimum" if bad else "ok")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    ev = combine(read_idea("idea_environments__"))
    cc = combine(read_idea("idea_child_count__"))
    for df, need in ((ev, [c for v in ENV.values() for c in v] + ["All Educational Environments"]),
                     (cc, [c for v in CATS.values() for c in v] + ["All Disabilities"])):
        missing = [c for c in need if EC + c not in df.columns]
        if missing:
            sys.exit(f"Missing columns: {missing}")
    rows = {}
    for _, r in ev.iterrows():
        tot, st = idea_val(r[EC + "All Educational Environments"])
        rec = {"leaid": r.leaid, "ec_total": tot, "ec_total_status": st if st != "ok" else ("none" if tot == 0 else "small_group" if tot < MIN else "ok")}
        for k, cols in ENV.items():
            rec[k + "_share"], rec[k + "_status"] = part(r, cols, tot, st, "All Educational Environments")
        rows[r.leaid] = rec
    for _, r in cc.iterrows():
        tot, st = idea_val(r[EC + "All Disabilities"])
        rec = rows.setdefault(r.leaid, {"leaid": r.leaid, "ec_total": np.nan, "ec_total_status": "not_reported"})
        rec["cc_total"] = tot
        for k, cols in CATS.items():
            rec[k + "_share"], rec[k + "_status"] = part(r, cols, tot, st, "All Disabilities")
    out = pd.DataFrame(rows.values())
    for k in CATS:   # districts missing from the child count file
        out[k + "_status"] = out[k + "_status"].fillna("not_reported")
    out["ec_total"] = out.ec_total.round().astype("Int64")
    out["cc_total"] = out.cc_total.round().astype("Int64")
    out = out.sort_values("leaid")
    out.to_csv(OUT / "preschool.csv", index=False)

    # national check (combined records not double-counted)
    combos = {c["leaid"] for c in RULES.get("combined_districts", [])}
    raw_ev = read_idea("idea_environments__")
    def tot(c):
        v = pd.to_numeric(raw_ev[EC + c], errors="coerce")
        return int(v[v >= 0].sum())
    all_ = tot("All Educational Environments")
    print(f"Districts: {len(out):,}; with a usable preschool count: {(out.ec_total_status == 'ok').sum():,}")
    print(f"Children ages 3 to 5 with IEPs, summed from district rows (withheld cells left out): {all_:,}")
    for k, cols in ENV.items():
        s = sum(tot(c) for c in cols)
        print(f"  {k}: {s:,} = {100 * s / all_:.1f} per 100 (a minimum: withheld cells left out)")
    for k in ENV:
        print(f"  {k}: status " + ", ".join(f"{a} {b:,}" for a, b in out[k + '_status'].value_counts().items()))
    ok = out[out.reg_status == "ok"]
    print(f"  median district reg_share {ok.reg_share.median():.1f}; sep_share {out[out.sep_status == 'ok'].sep_share.median():.1f}")
    print(f"  combined records present: {sorted(combos & set(out.leaid))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
