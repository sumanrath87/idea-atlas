"""Shared helper for fetch/idea_moe_ceis.py and fetch/idea_dispute.py.

data.ed.gov runs CKAN, so its catalog API lists every file (resource) with its address. find_newest() asks the API
for files whose name matches a pattern such as bdispres2023-24.csv and returns them newest year first; download()
tries a list of addresses in order and saves the first one that works, printing what happened with each.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "fetch" / "raw"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36 IDEA-Atlas-data-check/0.2"}
API = "https://data.ed.gov/api/3/action/"


def _api(action: str, **params) -> list[dict]:
    try:
        r = requests.get(API + action, params=params, headers=UA, timeout=60)
        r.raise_for_status()
        res = r.json().get("result") or {}
    except Exception as e:  # noqa: BLE001
        print(f"  catalog {action} {params}: {str(e)[:160]}")
        return []
    if isinstance(res, dict) and "results" in res:
        res = res["results"]
    out = []
    for x in res if isinstance(res, list) else []:
        out += x.get("resources", [x]) if isinstance(x, dict) else []
    return out


def find_newest(file_re: str, queries: list[str]) -> list[tuple[str, str]]:
    """(year 'YYYY-YY', url) pairs from the catalog whose file name matches file_re (one group: the 4-digit start year), newest first."""
    rx = re.compile(file_re, re.I)
    seen: dict[str, str] = {}
    for q in queries:
        for res in _api("package_search", q=q, rows=200) + _api("resource_search", query=f"url:{q}", limit=500):
            u = str(res.get("url") or "")
            m = rx.search(u.rsplit("/", 1)[-1])
            if m:
                y = int(m.group(1))
                seen.setdefault(u, f"{y}-{str(y + 1)[-2:]}")
    found = sorted(((y, u) for u, y in seen.items()), key=lambda t: (t[0], t[1].endswith(".csv")), reverse=True)
    for y, u in found[:6]:
        print(f"  catalog lists {y}: {u}")
    return found


def download(name: str, candidates: list[tuple[str, str]]) -> Path | None:
    """Try each (year, url) in order; save the first good one as fetch/raw/<name>__<year>.<ext>."""
    RAW.mkdir(parents=True, exist_ok=True)
    for year, url in candidates:
        ext = (re.search(r"\.(csv|xlsx|xls|zip|txt)(\?|$)", url, re.I) or [None, "csv"])[1].lower()
        try:
            r = requests.get(url, headers=UA, timeout=180)
        except Exception as e:  # noqa: BLE001
            print(f"  FAILED {url}: {str(e)[:160]}")
            continue
        head = r.content[:400].lower()
        if r.status_code != 200 or len(r.content) < 500 or b"<html" in head or b"<!doctype" in head:
            print(f"  FAILED {url}: HTTP {r.status_code}, {len(r.content):,} bytes")
            continue
        out = RAW / f"{name}__{year}.{ext}"
        out.write_bytes(r.content)
        print(f"  WORKED {url}\n  saved {out.relative_to(ROOT)} ({len(r.content):,} bytes)")
        return out
    print(f"  no candidate worked for {name}", file=sys.stderr)
    return None
