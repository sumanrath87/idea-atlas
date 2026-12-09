"""Every year of the IDEA Part B LEA MOE reduction and CEIS file, for the significant disproportionality study (EEPA).

python research/sigdisp_extract.py
Asks the data.ed.gov catalog for every bmaintenancedistrict<YYYY-YY> file, downloads each one, and writes
research/data/moe_ceis_<year>.<ext> (the federal file as published) plus research/data/moe_ceis_found.txt
(which years were listed and which downloaded). Nothing is published to the site.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "fetch"))
from edgov_find import UA, find_newest  # noqa: E402

OUT = Path(__file__).parent / "data"
OUT.mkdir(parents=True, exist_ok=True)
PATTERN = r"^bmaintenancedistrict(20\d\d)-\d\d\.(csv|xlsx|zip)$"
QUERIES = ["bmaintenancedistrict", "Maintenance of Effort Reduction", "Coordinated Early Intervening Services LEA",
           "IDEA Section 618 Part B Maintenance of Effort"]

BASE = "https://data.ed.gov/dataset/8b48c377-6361-4c2f-bc38-4afc4e5be46c/resource/"
# Addresses as listed on catalog-beta.data.gov (checked 2026-12-09); 2020-21 is published as xlsx
KNOWN = {
    "2013-14": "c32b1aee-32fa-4887-a204-b3e04788f4a6/download/bmaintenancedistrict2013-14.csv",
    "2014-15": "b4596f90-5a36-4f8e-a600-fe882468d738/download/bmaintenancedistrict2014-15.csv",
    "2015-16": "e18cb9f5-77b5-4464-88b2-875a57a55983/download/bmaintenancedistrict2015-16.csv",
    "2016-17": "a7c26279-b95a-401f-9f62-a8de92ae8f52/download/bmaintenancedistrict2016-17.csv",
    "2017-18": "059088c3-81a4-4a70-bdfe-35485566dc94/download/bmaintenancedistrict2017-18.csv",
    "2018-19": "686bb7da-9124-4471-95ac-70ecf0a55aa4/download/bmaintenancedistrict2018-19.csv",
    "2019-20": "7ae0d834-cb9d-4605-8ced-0eaabfaa0c77/download/bmaintenancedistrict2019-20.csv",
    "2021-22": "2da73b12-e458-48a0-94d5-b9f7fa92e1fb/download/bmaintenancedistrict2021-22.csv",
    "2023-24": "42c4d1ae-93ff-49e3-8866-c95b1a5d7235/download/bmaintenancedistrict2023-24.csv",
}
found = find_newest(PATTERN, QUERIES)
log = [f"catalog search listed {len(found)} files"]
# The dataset's own resource list finds the years not above (2020-21 xlsx, 2022-23)
try:
    pk = requests.get("https://data.ed.gov/api/3/action/package_show", params={"id": "8b48c377-6361-4c2f-bc38-4afc4e5be46c"},
                      headers=UA, timeout=60).json()["result"]["resources"]
    for res in pk:
        u = str(res.get("url") or "")
        m = re.search(PATTERN, u.rsplit("/", 1)[-1], re.I)
        if m:
            y = int(m.group(1)); found.append((f"{y}-{str(y + 1)[-2:]}", u))
    log.append(f"package_show listed {len(pk)} resources")
except Exception as e:  # noqa: BLE001
    log.append(f"package_show failed: {str(e)[:120]}")
found = [(y, BASE + p) for y, p in KNOWN.items()] + found
done: set[str] = set()
for year, url in found:            # newest first; csv before xlsx within a year
    if year in done:
        continue
    ext = re.search(r"\.(csv|xlsx|zip)$", url, re.I).group(1).lower()
    try:
        r = requests.get(url, headers=UA, timeout=300)
        ok = r.status_code == 200 and len(r.content) > 500 and b"<html" not in r.content[:400].lower()
    except Exception as e:  # noqa: BLE001
        ok, r = False, None
        log.append(f"{year} FAILED {url}: {str(e)[:120]}")
    if ok:
        (OUT / f"moe_ceis_{year}.{ext}").write_bytes(r.content)
        done.add(year)
        log.append(f"{year} saved moe_ceis_{year}.{ext} ({len(r.content):,} bytes) from {url}")
    elif r is not None:
        log.append(f"{year} FAILED {url}: HTTP {r.status_code}")
(OUT / "moe_ceis_found.txt").write_text("\n".join(log) + "\n")
print("\n".join(log))
