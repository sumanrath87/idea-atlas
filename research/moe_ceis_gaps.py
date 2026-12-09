"""The missing years of the IDEA Part B LEA MOE reduction and CEIS file, for the significant disproportionality study (EEPA).

python research/moe_ceis_gaps.py
Fills research/data/moe_ceis_<year>.<ext> for 2009-10 to 2012-13 (csv), 2020-21 (published as xlsx only) and 2022-23
(address looked up in the data.ed.gov and data.gov catalogs). A year whose file already exists is skipped, never
overwritten. Files are kept exactly as published. data.ed.gov refused the last run with HTTP 403, so each address is
tried up to 5 times with growing pauses, with a pause between files. Writes research/data/moe_ceis_gaps_found.txt.
Nothing is published to the site.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

import requests

OUT = Path(__file__).parent / "data"
OUT.mkdir(parents=True, exist_ok=True)
DS = "8b48c377-6361-4c2f-bc38-4afc4e5be46c"
BASE = f"https://data.ed.gov/dataset/{DS}/resource/"
# Addresses as listed on catalog-beta.data.gov and catalog.data.gov harvest record ab7f0569 (checked 2026-12-09)
KNOWN = {
    "2009-10": "8e4938b2-47c2-468b-90f7-ec3ee3726c62/download/bmaintenancedistrict2009-10.csv",
    "2010-11": "e10dc86d-7088-4c48-ace3-eacbec2f7675/download/bmaintenancedistrict2010-11.csv",
    "2011-12": "a347be28-4e21-4cf4-ab62-f3fc49bbcba6/download/bmaintenancedistrict2011-12.csv",
    "2012-13": "c30c2620-1e4d-4f29-9281-f12325511e33/download/bmaintenancedistrict2012-13.csv",
    "2020-21": "22d2f68a-f991-4806-9dc8-0c95b68abbea/download/bmaintenancedistrict2020-21.xlsx",
}
WANT = ["2009-10", "2010-11", "2011-12", "2012-13", "2020-21", "2022-23"]
PATTERN = re.compile(r"bmaintenancedistrict(20\d\d)-(\d\d)\.(csv|xlsx|zip)$", re.I)
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
                  "Accept": "text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/octet-stream,*/*;q=0.8",
                  "Accept-Language": "en-US,en;q=0.9"})
log: list[str] = []


def have(year: str) -> Path | None:
    hits = sorted(OUT.glob(f"moe_ceis_{year}.*"))
    return hits[0] if hits else None


def get(url: str, tries: int = 5, **kw):
    """GET with retries and backoff (15, 30, 60, 120 s); returns the response or None."""
    r = None
    for i in range(tries):
        try:
            r = S.get(url, timeout=300, **kw)
            if r.status_code == 200:
                return r
            log.append(f"  try {i + 1}: HTTP {r.status_code} {url}")
            if r.status_code == 404:
                return None
        except Exception as e:  # noqa: BLE001
            log.append(f"  try {i + 1}: {str(e)[:120]} {url}")
        time.sleep(15 * 2 ** i)
    return None


def catalog() -> dict[str, list[str]]:
    """Every bmaintenancedistrict<year> address the catalogs list, by year."""
    found: dict[str, list[str]] = {}
    apis = [("https://data.ed.gov/api/3/action/package_show", {"id": DS}),
            ("https://catalog.data.gov/api/3/action/package_search", {"q": "bmaintenancedistrict", "rows": 100}),
            ("https://catalog.data.gov/api/3/action/package_search", {"q": "Maintenance of Effort Reduction Coordinated Early Intervening Services", "rows": 100})]
    for api, params in apis:
        r = get(api, tries=3, params=params)
        if r is None:
            log.append(f"catalog {api} {params}: no answer")
            continue
        try:
            res = r.json().get("result") or {}
        except Exception:  # noqa: BLE001
            log.append(f"catalog {api}: not JSON ({r.text[:80]!r})")
            continue
        pkgs = res.get("results", [res]) if isinstance(res, dict) else []
        n = 0
        for p in pkgs:
            for x in p.get("resources", []) or []:
                u = str(x.get("url") or x.get("downloadURL") or "")
                m = PATTERN.search(u)
                if m:
                    found.setdefault(f"{m.group(1)}-{m.group(2)}", []).append(u)
                    n += 1
        log.append(f"catalog {api} {params.get('q', params.get('id'))}: {n} bmaintenancedistrict addresses")
    return found


def main() -> None:
    cat = catalog()
    for y in sorted(cat):
        log.append(f"  listed {y}: {', '.join(dict.fromkeys(cat[y]))}")
    for year in WANT:
        if (p := have(year)) is not None:
            log.append(f"{year} already have {p.name}; not downloaded")
            continue
        urls = ([BASE + KNOWN[year]] if year in KNOWN else []) + cat.get(year, [])
        urls = list(dict.fromkeys(urls))
        if not urls:
            log.append(f"{year} NOT FOUND: no address in the known list or the catalogs")
            continue
        for url in urls:
            r = get(url)
            ok = r is not None and len(r.content) > 500 and b"<html" not in r.content[:400].lower()
            if ok:
                ext = PATTERN.search(url).group(3).lower()
                dest = OUT / f"moe_ceis_{year}.{ext}"
                dest.write_bytes(r.content)
                try:
                    import pandas as pd
                    df = pd.read_csv(dest, dtype=str, encoding="latin-1") if ext == "csv" else pd.read_excel(dest, dtype=str)
                    shape = f"{len(df):,} rows; columns: {', '.join(map(str, df.columns))[:400]}"
                except Exception as e:  # noqa: BLE001
                    shape = f"not read: {str(e)[:80]}"
                log.append(f"{year} saved {dest.name} ({len(r.content):,} bytes) from {url}; {shape}")
                break
            log.append(f"{year} FAILED {url}")
        time.sleep(20)                              # pause between files
    (OUT / "moe_ceis_gaps_found.txt").write_text("\n".join(log) + "\n")
    print("\n".join(log))


main()
