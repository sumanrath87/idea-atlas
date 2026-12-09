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

found = find_newest(PATTERN, QUERIES)
log = [f"catalog listed {len(found)} files"]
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
