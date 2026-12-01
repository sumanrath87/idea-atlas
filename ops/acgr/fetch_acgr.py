"""Download the EDFacts four-year adjusted cohort graduation rate (ACGR), LEA level.

Source: ED Data Express (eddataexpress.ed.gov), EDFacts FS150 / DG695 (rate) and
FS151 / DG696 (cohort count). The Data Library ZIPs live at

  https://eddataexpress.ed.gov/sites/default/files/data_download/EID_<n>/SY<yyyy>_FS<fs>_DG<dg>_LEA_data_files.zip

(the pattern is confirmed for other files, e.g. EID_11718/SY2122_FS118_DG655_LEA_data_files.zip),
but the EID number for each file is only listed on the JavaScript-built Data Library page.
So this script:

  1. tries any URLs given in the ACGR_URLS environment variable (comma-separated),
  2. tries the known direct URLs in KNOWN (fill in once the EID is known),
  3. looks for matching links in fetch/reports/discovery.json, in the plain HTML of the
     Data Library, and in the Data Library rendered by headless Chromium (Playwright),
  4. falls back to the retired legacy ed.gov CSVs (newest SY 2020-21).

The newest school year found wins. Files are saved as fetch/raw/acgr__<year>.csv (rate) and
fetch/raw/acgr__<year>_cohort.csv (cohort count, when a separate FS151 file exists).
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
import zipfile
from pathlib import Path
from urllib.parse import urljoin

import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "fetch" / "raw"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36 IDEA-Atlas-data-check/0.2"}
EDE = "https://eddataexpress.ed.gov"
LIBRARY_PAGES = [
    f"{EDE}/download/data-library",
    f"{EDE}/download/data-library?search_api_fulltext=FS150",
    f"{EDE}/download/data-library?search_api_fulltext=graduation",
    f"{EDE}/download/data-library?search_api_fulltext=FS151",
]
# Direct links known to work. Add the 2022-23 Data Library links here once seen, e.g.
# f"{EDE}/sites/default/files/data_download/EID_<n>/SY2223_FS150_DG695_LEA_data_files.zip"
KNOWN: list[str] = []
LEGACY = []
for sy in ("2020-21", "2019-20", "2018-19"):
    for base in ("https://www.ed.gov/sites/ed/files/about/inits/ed/edfacts/data-files/",
                 "https://www2.ed.gov/about/inits/ed/edfacts/data-files/"):
        LEGACY.append(f"{base}acgr-lea-sy{sy}.csv")

# SY2223_FS150_DG695_LEA..., acgr-lea-sy2020-21.csv, ...
EDE_NAME = re.compile(r"SY(\d{2})(\d{2})_FS(150|151)_DG(695|696)_LEA", re.I)
LEGACY_NAME = re.compile(r"acgr-lea-sy(\d{4})-(\d{2})", re.I)


def describe(url: str) -> tuple[str, str] | None:
    """Return (year 'YYYY-YY', kind 'rate'|'cohort') for an LEA ACGR file URL, else None."""
    m = EDE_NAME.search(url)
    if m:
        year = f"20{m.group(1)}-{m.group(2)}"
        return year, ("rate" if m.group(3) == "150" else "cohort")
    m = LEGACY_NAME.search(url)
    if m:
        return f"{m.group(1)}-{m.group(2)}", "rate"
    return None


def links_in_html(html: str, base: str) -> list[str]:
    found = re.findall(r"""(?:href|src|data-[\w-]+)\s*=\s*["']([^"']+)["']""", html, re.I)
    found += re.findall(r"""(?:https?:)?//?[\w./%-]*data_download/EID_\d+/[\w.%-]+\.zip""", html, re.I)
    return [urljoin(base, u.replace("\\/", "/")) for u in found]


def from_discovery() -> list[str]:
    p = ROOT / "fetch" / "reports" / "discovery.json"
    if not p.exists():
        return []
    try:
        disc = json.loads(p.read_text())
        return [f["url"] for s in disc.get("sources", []) for f in s.get("files", [])]
    except Exception:  # noqa: BLE001
        return []


def from_static() -> list[str]:
    out = []
    for page in LIBRARY_PAGES:
        try:
            r = requests.get(page, headers=UA, timeout=60)
            print(f"  static {page}: HTTP {r.status_code}, {len(r.text)} chars")
            out += links_in_html(r.text, page)
        except Exception as e:  # noqa: BLE001
            print(f"  static {page}: {str(e)[:120]}")
    return out


def from_browser() -> list[str]:
    """Render the Data Library in headless Chromium and collect every ZIP it links to or loads."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("  playwright not installed; skipping browser search")
        return []
    out: list[str] = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(user_agent=UA["User-Agent"])
            pg.on("response", lambda r: out.append(r.url))
            for page in LIBRARY_PAGES:
                try:
                    pg.goto(page, wait_until="networkidle", timeout=120_000)
                    pg.wait_for_timeout(5000)
                    # Page through the listing, if it is paged.
                    for _ in range(40):
                        html = pg.content()
                        out.extend(links_in_html(html, page))
                        nxt = pg.query_selector("a[rel=next], li.pager__item--next a, a[title*='next' i]")
                        if not nxt:
                            break
                        nxt.click()
                        pg.wait_for_load_state("networkidle", timeout=60_000)
                        pg.wait_for_timeout(1500)
                    print(f"  browser {page}: {len(out)} links so far")
                except Exception as e:  # noqa: BLE001
                    print(f"  browser {page}: {str(e)[:160]}")
            b.close()
    except Exception as e:  # noqa: BLE001
        print(f"  browser failed: {str(e)[:160]}")
    return out


def download(url: str) -> bytes | None:
    try:
        r = requests.get(url, headers=UA, timeout=300)
        if r.status_code == 200 and len(r.content) > 1000 and not r.content[:200].lstrip().lower().startswith(b"<"):
            return r.content
        print(f"    {url}: HTTP {r.status_code}, {len(r.content)} bytes (not a data file)")
    except Exception as e:  # noqa: BLE001
        print(f"    {url}: {str(e)[:160]}")
    # Some ED hosts answer scripts with an empty 202; retry through a real browser session.
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(user_agent=UA["User-Agent"])
            ctx.new_page().goto(EDE, wait_until="networkidle", timeout=90_000)
            r = ctx.request.get(url, timeout=300_000)
            body = r.body()
            b.close()
            if r.status == 200 and len(body) > 1000 and not body[:200].lstrip().lower().startswith(b"<"):
                return body
            print(f"    browser retry {url}: HTTP {r.status}, {len(body)} bytes")
    except Exception as e:  # noqa: BLE001
        print(f"    browser retry {url}: {str(e)[:160]}")
    return None


def to_csv_bytes(blob: bytes, url: str) -> bytes:
    """Return CSV bytes; for a ZIP, the largest CSV inside (the data file, not the notes)."""
    if blob[:2] != b"PK":
        return blob
    z = zipfile.ZipFile(io.BytesIO(blob))
    members = [i for i in z.infolist() if i.filename.lower().endswith((".csv", ".txt"))]
    print(f"    ZIP members: {[ (i.filename, i.file_size) for i in z.infolist() ]}")
    if not members:
        raise ValueError(f"no CSV in {url}")
    best = max(members, key=lambda i: i.file_size)
    return z.read(best)


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    print("Looking for LEA ACGR files")
    env = [u.strip() for u in os.environ.get("ACGR_URLS", "").split(",") if u.strip()]
    found = env + KNOWN + from_discovery()
    if not any(describe(u) and "eddataexpress" in u for u in found):
        found += from_static()
    if not any(describe(u) and "eddataexpress" in u for u in found):
        found += from_browser()
    found += LEGACY

    cands: dict[str, dict[str, list[str]]] = {}
    for u in dict.fromkeys(found):
        d = describe(u)
        if d:
            cands.setdefault(d[0], {}).setdefault(d[1], []).append(u)
    print("Candidates by year:")
    for y in sorted(cands, reverse=True):
        for k, us in cands[y].items():
            for u in us:
                print(f"  {y} {k}: {u}")

    for year in sorted(cands, reverse=True):
        got_rate = False
        for kind in ("rate", "cohort"):
            for url in cands[year].get(kind, []):
                print(f"Trying {year} {kind}: {url}")
                blob = download(url)
                if blob is None:
                    continue
                try:
                    data = to_csv_bytes(blob, url)
                except Exception as e:  # noqa: BLE001
                    print(f"    unreadable: {e}")
                    continue
                name = f"acgr__{year}.csv" if kind == "rate" else f"acgr__{year}_cohort.csv"
                (RAW / name).write_bytes(data)
                print(f"WORKED: {url} -> fetch/raw/{name} ({len(data):,} bytes)")
                print("  header:", data.split(b"\n", 1)[0][:400].decode("latin-1"))
                got_rate |= kind == "rate"
                break
        if got_rate:
            return 0
        print(f"No usable rate file for {year}; trying an older year")
    print("FAILED: no LEA ACGR file could be downloaded. Set ACGR_URLS to the Data Library ZIP link(s).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
