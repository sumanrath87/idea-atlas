"""Enrollment, IDEA and Section 504 counts by race for any Civil Rights Data Collection year, for the EEPA study.

python research/race504_any.py 2011-12 2013-14 2015-16 2023-24
The yearly zips differ in layout (one big school file in 2015-16, a folder of topic files from 2017-18), so this looks in
every csv of the zip for the school-level columns LEAID, COMBOKEY and SCH_(ENR|IDEAENR|504ENR)_<race>_<sex> and joins
what it finds by COMBOKEY. Writes research/data/race504_<year>.csv.gz in the same layout as race504_extract.py.
A year that fails is reported and skipped.
"""
import io, re, sys, zipfile, tempfile
from pathlib import Path
import pandas as pd, requests

OUT = Path(__file__).parent / "data"; OUT.mkdir(parents=True, exist_ok=True)
URLS = {
    "2011-12": ["https://civilrightsdata.ed.gov/assets/ocr/docs/2011-12-crdc-data.zip"],
    "2013-14": ["https://civilrightsdata.ed.gov/assets/ocr/docs/2013-14-crdc-data.zip"],
    "2015-16": ["https://civilrightsdata.ed.gov/assets/ocr/docs/2015-16-crdc-data.zip",
                "https://data.ed.gov/dataset/66f14d3b-a54a-4a91-9bfa-5b12188b7141/resource/c7dd7d7c-63ee-442f-bd03-71e772e93ed9/download/2015-16-crdc-data.zip"],
    "2023-24": ["https://civilrightsdata.ed.gov/assets/ocr/docs/2023-24-crdc-data.zip"],
}
UA = {"User-Agent": "Mozilla/5.0 (research extract; atlas.sumanrath.org)"}
KEEP = re.compile(r"^(SCH_(ENR|IDEAENR|504ENR)_(HI|AM|AS|HP|BL|WH|TR)_[MF])$", re.I)
ID = re.compile(r"^(LEAID|COMBOKEY)$", re.I)


def one_year(year: str) -> None:
    tmp = Path(tempfile.mkdtemp()) / f"{year}.zip"
    for url in URLS.get(year, [f"https://civilrightsdata.ed.gov/assets/ocr/docs/{year}-crdc-data.zip"]):
        try:
            with requests.get(url, headers=UA, timeout=1800, stream=True) as r:
                r.raise_for_status()
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            if zipfile.is_zipfile(tmp):
                print(year, "downloaded", url, tmp.stat().st_size); break
        except Exception as e:  # noqa: BLE001
            print(year, "FAILED", url, str(e)[:150])
    else:
        print(year, "no download worked"); return
    z = zipfile.ZipFile(tmp)
    parts = []
    for n in z.namelist():
        u = n.replace("\\", "/")
        if not u.lower().endswith(".csv") or "/lea" in "/" + u.lower() and "school" not in u.lower():
            continue
        for enc in ("latin-1",):
            head = pd.read_csv(z.open(n), nrows=0, encoding=enc).columns
        cols = [c for c in head if KEEP.match(c.strip())]
        ids = [c for c in head if ID.match(c.strip())]
        if not cols or len(ids) < 2:
            continue
        df = pd.read_csv(z.open(n), dtype=str, encoding="latin-1", keep_default_na=False, usecols=ids + cols)
        df.columns = [c.strip().upper() for c in df.columns]
        print(year, n, df.shape)
        parts.append(df.set_index(["LEAID", "COMBOKEY"]))
    if not parts:
        print(year, "no csv with the needed columns"); return
    out = parts[0]
    for p in parts[1:]:
        out = out.join(p[[c for c in p.columns if c not in out.columns]], how="outer")
    out.reset_index().to_csv(OUT / f"race504_{year}.csv.gz", index=False)
    print(year, "saved", out.shape)


for y in sys.argv[1:]:
    try:
        one_year(y)
    except Exception as e:  # noqa: BLE001
        print(y, "FAILED", str(e)[:200])
