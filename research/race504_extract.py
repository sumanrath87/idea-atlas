"""School-level enrollment, IDEA and Section 504 counts by race, for the 504 and district wealth study.

python research/race504_extract.py 2017-18 2020-21
Writes research/data/race504_<year>.csv.gz: LEAID, COMBOKEY and, for each race group, enrollment,
students with IEPs and 504-only students (male + female; negative CRDC codes kept as they are).
"""
import io, re, sys, zipfile
from pathlib import Path
import pandas as pd, requests

OUT = Path(__file__).parent / "data"; OUT.mkdir(parents=True, exist_ok=True)
URL = "https://civilrightsdata.ed.gov/assets/ocr/docs/{}-crdc-data.zip"
UA = {"User-Agent": "Mozilla/5.0 (research extract; atlas.sumanrath.org)"}
KEEP = re.compile(r"^(LEAID|COMBOKEY|SCH_(ENR|IDEAENR|504ENR)_(HI|AM|AS|HP|BL|WH|TR)_[MF])$")

for year in sys.argv[1:]:
    r = requests.get(URL.format(year), headers=UA, timeout=600); r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    hits = [n for n in z.namelist() if re.search(r"(^|/)Enrollment\.csv$", n.replace("\\", "/"), re.I)
            and "/LEA/" not in "/" + n.replace("\\", "/").upper()]
    print(year, "candidates:", hits)
    hits = [n for n in hits if "dual" not in n.lower()] or hits
    n = sorted(hits, key=len)[0]
    df = pd.read_csv(z.open(n), dtype=str, encoding="latin-1", keep_default_na=False,
                     usecols=lambda c: bool(KEEP.match(c.strip())))
    df.columns = [c.strip() for c in df.columns]
    df.to_csv(OUT / f"race504_{year}.csv.gz", index=False)
    print(year, n, df.shape)
