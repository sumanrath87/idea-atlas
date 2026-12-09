"""School counts by race from one Civil Rights Data Collection year, for the significant disproportionality study (EEPA).

python research/crdc_race_disc.py YEAR [--race504]
  YEAR       e.g. 2011-12
  --race504  also write research/data/race504_<year>.csv.gz (enrollment, IEP and Section 504 by race), as
             race504_any.py does, if that file does not exist yet.
Always writes research/data/disc_race_<year>.csv.gz: per school (LEAID, COMBOKEY), students with IEPs (IDEA) given
one out-of-school suspension (SINGOOS), more than one (MULTOOS) and, where the year has them, expulsions with
educational services (EXPWE), without (EXPWOE) and under zero-tolerance policies (EXPZT), by race and sex, plus the
TOT_ columns where published. Values are kept as published (negative codes = not applicable / suppressed).
Writes research/data/crdc_<year>_found.txt (files read, shapes) and, for the 2009-10 and 2011-12 layouts,
research/data/crdc_<year>_columns.txt (every school file's column names).

Layouts (as in history/build_groups_hist.py, history/build_disc_hist.py and fetch/history/download_history.py):
  2009-10, 2011-12: one xlsx workbook per item, columns like M_TOT_IDEA_7_SINGLE_SUS_DIS. Race columns are found by
                    race tokens in the name and kept under their published names (no renaming).
  2013-14: xlsx workbooks ("03 Enrollment.xlsx", "11-2 Suspensions (required elements).xlsx", ...), modern names.
  2015-16: one school csv. 2017-18 onward: a folder of topic csvs (SCH/.../Suspensions.csv, Expulsions.csv).
Existing output files are never overwritten. Nothing is published to the site.
"""
from __future__ import annotations

import io
import re
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests

OUT = Path(__file__).parent / "data"
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"}
EXTRA = {"2015-16": ["https://data.ed.gov/dataset/66f14d3b-a54a-4a91-9bfa-5b12188b7141/resource/c7dd7d7c-63ee-442f-bd03-71e772e93ed9/download/2015-16-crdc-data.zip"]}
R = r"(HI|AM|AS|HP|BL|WH|TR)"
RACE504 = re.compile(rf"^SCH_(ENR|IDEAENR|504ENR)_{R}_[MFX]$", re.I)
DISC = re.compile(rf"^(SCH_DISCWDIS_(SINGOOS|MULTOOS|EXPWE|EXPWOE|EXPZT)_IDEA_{R}_[MFX]|TOT_DISCWDIS_(SINGOOS|MULTOOS|EXPWE|EXPWOE|EXPZT)_IDEA_[MFX])$", re.I)
ID = re.compile(r"^(LEAID|COMBOKEY)$", re.I)
# Early layouts: race tokens as they may appear in a column name split on "_"
EARLY_RACE = {"HI", "AM", "AS", "HP", "BL", "WH", "TR", "HISP", "AMIND", "AMER", "ASIAN", "NHPI", "PI", "PAC", "BLACK", "WHITE", "TWO", "2MORE"}
log: list[str] = []


def say(s: str) -> None:
    print(s, flush=True)
    log.append(s)


def download(year: str) -> Path | None:
    tmp = Path(tempfile.mkdtemp()) / f"{year}.zip"
    urls = [f"https://civilrightsdata.ed.gov/assets/ocr/docs/{year}-crdc-data.zip"] + EXTRA.get(year, [])
    for url in urls:
        for i in range(3):
            try:
                with requests.get(url, headers=UA, timeout=1800, stream=True) as r:
                    r.raise_for_status()
                    with open(tmp, "wb") as f:
                        for chunk in r.iter_content(1 << 20):
                            f.write(chunk)
                if zipfile.is_zipfile(tmp):
                    say(f"downloaded {url} ({tmp.stat().st_size:,} bytes)")
                    return tmp
                say(f"try {i + 1}: not a zip from {url}")
            except Exception as e:  # noqa: BLE001
                say(f"try {i + 1}: FAILED {url}: {str(e)[:150]}")
            time.sleep(30 * (i + 1))
    return None


def school_member(n: str) -> bool:
    u = n.replace("\\", "/")
    low = u.lower()
    if not low.endswith((".csv", ".xlsx")) or u.rsplit("/", 1)[-1].startswith(("~$", "._")) or "__macosx" in low:
        return False
    return "/lea/" not in "/" + low                 # LEA-level folders hold no school rows


def header(z: zipfile.ZipFile, n: str) -> list[str]:
    if n.lower().endswith(".csv"):
        return [str(c).strip() for c in pd.read_csv(z.open(n), nrows=0, encoding="latin-1").columns]
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(z.read(n)), read_only=True)
    row = next(wb.worksheets[0].iter_rows(max_row=1, values_only=True), ())
    wb.close()
    return [str(c).strip() for c in row if c is not None]


def read(z: zipfile.ZipFile, n: str, cols: list[str]) -> pd.DataFrame:
    want = set(cols)
    if n.lower().endswith(".csv"):
        df = pd.read_csv(z.open(n), dtype=str, encoding="latin-1", keep_default_na=False, usecols=lambda c: str(c).strip() in want)
    else:
        df = pd.read_excel(io.BytesIO(z.read(n)), dtype=str, keep_default_na=False, usecols=lambda c: str(c).strip() in want)
    df.columns = [str(c).strip() for c in df.columns]
    df = df.rename(columns={c: c.upper() for c in df.columns if ID.match(c)})
    df = df[df.LEAID.astype(str).str.strip() != ""]
    # xlsx can store ids as numbers and drop leading zeros
    df["LEAID"] = df.LEAID.astype(str).str.strip().str.replace(r"\.0$", "", regex=True).str.zfill(7)
    df["COMBOKEY"] = df.COMBOKEY.astype(str).str.strip().str.replace(r"\.0$", "", regex=True).str.zfill(12)
    return df.drop_duplicates("COMBOKEY").set_index(["LEAID", "COMBOKEY"])


def early_race_cols(cols: list[str], kind: str, fname: str) -> list[str]:
    """2009-10 / 2011-12: columns with a race token. kind 'race504': enrollment columns; 'disc': IDEA suspensions/expulsions."""
    out = []
    for c in cols:
        t = set(c.upper().split("_"))
        if not t & EARLY_RACE:
            continue
        cu = c.upper()
        if kind == "race504" and re.search(r"enrol", fname, re.I) and "ENROL" in cu:
            out.append(c)
        elif kind == "disc" and "IDEA" in t and re.search(r"SUS|EXP", cu) and "IN_SCH" not in cu and "_ISS" not in cu:
            out.append(c)
    return out


def build(z: zipfile.ZipFile, heads: dict[str, list[str]], kind: str, early: bool) -> pd.DataFrame | None:
    rx = RACE504 if kind == "race504" else DISC
    parts: list[pd.DataFrame] = []
    got: set[str] = set()
    # csv before xlsx, so a zip that has both is read from the faster csv
    for n in sorted(heads, key=lambda n: (not n.lower().endswith(".csv"), n)):
        cols = heads[n]
        ids = [c for c in cols if ID.match(c)]
        if len(ids) < 2:
            continue
        if early:
            keep = early_race_cols(cols, kind, n.rsplit("/", 1)[-1])
            if kind == "disc":                      # early totals for checking: M_TOT_IDEA_..._SUS / EXP columns
                keep += [c for c in cols if c.upper().split("_")[1:2] == ["TOT"] and "IDEA" in c.upper().split("_") and re.search(r"SUS|EXP", c.upper())]
        else:
            keep = [c for c in cols if rx.match(c)]
        keep = [c for c in dict.fromkeys(keep) if c.upper() not in got]
        if not keep:
            continue
        df = read(z, n, ids + keep)
        say(f"  {kind}: {n} -> {df.shape[0]:,} schools, {df.shape[1]} columns")
        parts.append(df)
        got |= {c.upper() for c in keep}
    if not parts:
        return None
    out = parts[0]
    for p in parts[1:]:
        out = out.join(p[[c for c in p.columns if c not in out.columns]], how="outer")
    return out.reset_index()


def main() -> None:
    year = sys.argv[1]
    want504 = "--race504" in sys.argv
    early = year in ("2009-10", "2011-12")
    outs = {"disc": OUT / f"disc_race_{year}.csv.gz"}
    if want504:
        outs["race504"] = OUT / f"race504_{year}.csv.gz"
    todo = {k: p for k, p in outs.items() if not p.exists()}
    for k, p in outs.items():
        if p.exists():
            say(f"{p.name} already exists; not rebuilt")
    if todo:
        tmp = download(year)
        if tmp is None:
            say(f"{year}: no download worked")
        else:
            z = zipfile.ZipFile(tmp)
            heads = {}
            for n in z.namelist():
                if school_member(n):
                    try:
                        heads[n] = header(z, n)
                    except Exception as e:  # noqa: BLE001
                        say(f"  header not read: {n}: {str(e)[:100]}")
            say(f"{year}: {len(heads)} csv/xlsx files outside LEA folders")
            if early:
                (OUT / f"crdc_{year}_columns.txt").write_text(
                    "\n".join(f"## {n}\n" + " ".join(c) for n, c in heads.items()) + "\n")
            for k, p in todo.items():
                try:
                    df = build(z, heads, k, early)
                except Exception as e:  # noqa: BLE001
                    say(f"{k}: FAILED {str(e)[:200]}")
                    continue
                if df is None:
                    say(f"{k}: no school file had the needed columns")
                    continue
                df.to_csv(p, index=False)
                say(f"{k}: saved {p.name}: {len(df):,} schools, {df.shape[1] - 2} count columns: {' '.join(df.columns[2:])[:600]}")
    (OUT / f"crdc_{year}_found.txt").write_text("\n".join(log) + "\n")


main()
