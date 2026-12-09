"""Significant disproportionality findings over time: which school years each district was required to set aside 15%
of its IDEA Part B funds for comprehensive CEIS, and for which reasons, plus national counts by year.

python history/build_ceis_hist.py [OUT]

Reads the yearly federal files research/data/moe_ceis_<year>.csv (or .xlsx) (IDEA Part B LEA Maintenance of Effort Reduction and
Coordinated Early Intervening Services, Section 618) with clean/idea_moe_ceis.py's clean(), one file per school year.
Years with no federal file in research/data (2020-21 and 2022-23 at the time of writing) are listed under "gaps", so
pages can say so instead of hiding the gap.

Writes build/history/ceis_hist.json.gz:
  {"years": [2013, ...],                     fall years with a file, in order
   "gaps": [2020, 2022],                     fall years between the first and last with no file
   "national": {"2013": {"lea": n, "answered": n, "no_answer": n, "required": n, "id": n, "cat": n, "place": n, "disc": n,
                         "states_answered": n, "states_required": n, "states_no_answer": ["AZ", ...]}, ...},
   "d": {leaid: "0a.0-...", ...}}            one character per year in "years":
        "."  district not in that year's file;  "-"  in the file with no yes/no (blank, +, *, M);
        "0"  not required;  "a".."p"  required, with the reasons as a bit mask added to "a"
        (1 identification, 2 disability category, 4 placement, 8 discipline; "a" = required, no reason given).
Only districts in at least one file are kept. Nothing here is per child, and no counts are suppressed or needed.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "clean"))
import idea_moe_ceis as m  # noqa: E402

SRC = ROOT / "research" / "data"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "history" / "ceis_hist.json.gz"
REASONS = [("sd_identification", 1, "id"), ("sd_category", 2, "cat"), ("sd_placement", 4, "place"), ("sd_discipline", 8, "disc")]


def one(p: Path):
    m.REPORT = Path(tempfile.mkdtemp()) / "moe_ceis.md"     # clean() writes a report; keep it out of the repository
    out = m.clean(p)
    if out.sd_identification.isna().all():
        # 2023-24 layout: "Significant disproportionality Reason - Child with disability (IDWDIS)" has no word "identif",
        # so clean() does not find it. Read it here until clean/idea_moe_ceis.py knows the new name.
        raw = m.read_table(p, ("nces",))
        col = next((c for c in raw.columns if "idwdis" in c.lower() or "child with disability" in c.lower()), None)
        idc = m.match(list(raw.columns))["leaid"]
        if col:
            ids = raw[idc].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
            ok = ids.str.fullmatch(r"\d{5,7}")
            look = dict(zip(ids[ok].str.zfill(7), raw.loc[ok, col].map(m.flag)))
            out["sd_identification"] = out.leaid.map(look).astype("Int64")
            print(f"{p.name}: identification read from '{col[:60]}'")
    return out


def code(r) -> str:
    req = str(r.ceis_required)
    if req not in ("0", "1"):                 # <NA>: no yes/no in the file
        return "-"
    if req == "0":
        return "0"
    bits = sum(b for k, b, _ in REASONS if str(getattr(r, k)) == "1")
    return chr(ord("a") + bits)


def main() -> int:
    files = {}
    for p in sorted(SRC.glob("moe_ceis_20*-*.*")):          # csv, or xlsx (2020-21 and 2022-23 may come as xlsx)
        mt = re.search(r"moe_ceis_(20\d\d)-\d\d\.(csv|xlsx)$", p.name)
        if mt and int(mt.group(1)) not in files:
            files[int(mt.group(1))] = p
    if not files:
        print("No research/data/moe_ceis_<year>.csv files; nothing written.")
        return 0
    years = sorted(files)
    gaps = [y for y in range(years[0], years[-1] + 1) if y not in files]
    per: dict[str, dict[int, str]] = {}
    nat = {}
    for y in years:
        out = one(files[y])
        yn = out[out.ceis_required.isin([0, 1])]
        req = yn[yn.ceis_required == 1]
        all_states = set(out.state.dropna())
        nat[str(y)] = {"lea": len(out), "answered": len(yn), "no_answer": len(out) - len(yn), "required": len(req),
                       **{lab: int((req[k] == 1).sum()) for k, _, lab in REASONS},
                       "states_answered": int(yn.state.nunique()), "states_required": int(req.state.nunique()),
                       "states_no_answer": sorted(all_states - set(yn.state.dropna()))}
        for r in out.itertuples(index=False):
            per.setdefault(r.leaid, {})[y] = code(r)
        print(f"{y}: {len(out):,} districts, {len(yn):,} with a yes/no, {len(req):,} required; no answer at all: {nat[str(y)]['states_no_answer']}")
    d = {lid: "".join(v.get(y, ".") for y in years) for lid, v in sorted(per.items())}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        json.dump({"years": years, "gaps": gaps, "national": nat, "d": d}, f, separators=(",", ":"))
    print(f"{OUT}: {len(d):,} districts, {OUT.stat().st_size / 1e3:,.0f} kB; years {years}; gaps {gaps}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
