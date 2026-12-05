"""Keep the school-level CRDC columns needed for the English learner and IEP study.

python research/crdc_extract.py 2017-18 2020-21
Writes research/out/<year>_<table>.csv.gz and research/out/<year>_files.txt (the archive's file list).
"""
import io, re, sys, zipfile
from pathlib import Path
import pandas as pd, requests

OUT = Path(__file__).parent / "out"; OUT.mkdir(parents=True, exist_ok=True)
URL = "https://civilrightsdata.ed.gov/assets/ocr/docs/{}-crdc-data.zip"
UA = {"User-Agent": "Mozilla/5.0 (research extract; atlas.sumanrath.org)"}
KEEP = re.compile(r"^(LEAID|COMBOKEY|LEA_STATE|SCH_NAME|SCH_GRADE_\w+|SCH_STATUS_\w+|TOT_ENR_\w|SCH_ENR_(LEP|EL|IDEA|504)_\w|"
                  r"TOT_(IDEA|504|LEP|EL)ENR_\w|SCH_(IDEA|504)ENR_(LEP|EL)_\w|SCH_(LEP|EL)PROGENR_IDEA_\w|"
                  r"(TOT|SCH)_DISCW(O)?DIS_(SING|MULT)OOS_\w+)$")
TABLES = {"enrollment": r"(^|/)Enrollment\.csv$", "suspensions": r"(^|/)Suspensions\.csv$",
          "characteristics": r"(^|/)School Characteristics\.csv$", "school_data": r"School Data\.csv$"}

for year in sys.argv[1:]:
    r = requests.get(URL.format(year), headers=UA, timeout=600); r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = z.namelist()
    (OUT / f"{year}_files.txt").write_text("\n".join(names))
    for tab, pat in TABLES.items():
        hits = [n for n in names if re.search(pat, n.replace("\\", "/"), re.I)]
        if tab != "school_data":
            hits = [n for n in hits if "SCH" in n.replace("\\", "/").upper().split("/")[-2:][0] or "/SCH/" in n.replace("\\", "/").upper()]
        hits = [n for n in hits if not n.lower().endswith((".xlsx", ".pdf"))]
        if not hits:
            print(year, tab, "not found"); continue
        n = sorted(hits, key=len)[0]
        df = pd.read_csv(z.open(n), dtype=str, encoding="latin-1", keep_default_na=False, usecols=lambda c: bool(KEEP.match(c.strip())))
        df.to_csv(OUT / f"{year}_{tab}.csv.gz", index=False)
        print(year, tab, n, df.shape)
