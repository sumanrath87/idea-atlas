"""Extra public files for version 3 of the 504 and district wealth study.

python research/v3_extract.py
Writes to research/data/:
  v3_report.txt           what was searched, found and saved (read this first)
  acsed_<code>.csv.gz     ACS-ED school district tables (latest 5-year vintage), no geometry
  edge_lea_locale.csv.gz  EDGE locale code for each school district
  ccd_sch_lunch.csv.gz    CCD 2023-24 school free and reduced-price lunch counts
Each part is independent: a failure in one is written to the report and the rest still run.
"""
import io, json, re, sys, time, traceback, zipfile
from pathlib import Path
import pandas as pd, requests

OUT = Path(__file__).parent / "data"; OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (research extract; atlas.sumanrath.org)"}
LOG = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s); LOG.append(s)
def get(url, **kw):
    return requests.get(url, headers=UA, timeout=kw.pop("timeout", 300), **kw)

def read_table_from_zip(content, prefer=None):
    z = zipfile.ZipFile(io.BytesIO(content))
    names = [n for n in z.namelist() if re.search(r"\.(csv|txt|xlsx|dbf)$", n, re.I)]
    log("  zip members:", names[:20])
    if prefer: names = sorted(names, key=lambda n: (not re.search(prefer, n, re.I), len(n)))
    for n in names:
        if n.lower().endswith(".xlsx"):
            return pd.read_excel(z.open(n), dtype=str), n
        if n.lower().endswith((".csv", ".txt")):
            raw = z.open(n).read()
            sep = "\t" if raw[:2000].count(b"\t") > raw[:2000].count(b",") else ","
            return pd.read_csv(io.BytesIO(raw), dtype=str, sep=sep, encoding="latin-1", keep_default_na=False), n
    raise RuntimeError("no table in zip")

# ---------------- 1. ACS-ED district tables via data.gov catalog ----------------
def acsed():
    log("\n== ACS-ED ==")
    api = "https://catalog.data.gov/api/3/action/package_search"
    seen = {}
    for q in ["ACS-ED Total Population Economic Characteristics DP03",
              "ACS-ED Parents Economic Characteristics", "ACS-ED Parents Social Characteristics",
              "ACS-ED Total Population Social Characteristics DP02", "ACS-ED 2019-2023", "ACS-ED 2018-2022"]:
        for start in (0, 100):
            r = get(api, params={"q": q, "rows": 100, "start": start}, timeout=60)
            if r.status_code != 200: log("  catalog", q, r.status_code); break
            res = r.json()["result"]["results"]
            for p in res:
                seen[p["title"]] = p
            if len(res) < 100: break
    titles = sorted(t for t in seen if t.startswith("ACS-ED"))
    log("  ACS-ED titles found:", len(titles))
    for t in titles: log("   ", t)
    # vintage and table code
    rx = re.compile(r"ACS-ED (\d{4})-(\d{4}) (.+?): (\w+) Characteristics \((\w+)\)")
    cands = [(m, seen[t]) for t in titles if (m := rx.match(t))]
    if not cands: raise RuntimeError("no ACS-ED titles parsed")
    last = max(int(m.group(2)) for m, _ in cands)
    want = {"DP03", "DP02", "PDP03", "PDP02", "CDP03"}
    for m, p in cands:
        if int(m.group(2)) != last or m.group(5) not in want: continue
        code = m.group(5); pop = re.sub(r"\W+", "_", m.group(3))
        tag = f"acsed_{m.group(1)}_{m.group(2)}_{code}_{pop}"
        dists = p.get("resources", [])
        csvs = [d["url"] for d in dists if (d.get("format") or "").upper() == "CSV" and d.get("url")]
        rest = [d["url"] for d in dists if "FeatureServer" in (d.get("url") or "") or "MapServer" in (d.get("url") or "")]
        log(f"  {p['title']}\n    csv: {csvs}\n    rest: {rest}")
        df = None
        for u in csvs:
            for attempt in range(12):
                try:
                    r = get(u, timeout=300)
                    ct = r.headers.get("content-type", "")
                    if r.status_code == 200 and ("csv" in ct or r.content[:200].count(b",") > 5):
                        df = pd.read_csv(io.BytesIO(r.content), dtype=str, keep_default_na=False, encoding="utf-8-sig"); break
                    log("    csv status", r.status_code, ct[:40]); time.sleep(15)
                except Exception as e:
                    log("    csv error", e); time.sleep(15)
            if df is not None: break
        if df is None and rest:
            base = rest[0].rstrip("/")
            if not re.search(r"/\d+$", base): base += "/0"
            rows, off = [], 0
            while True:
                r = get(base + "/query", params={"where": "1=1", "outFields": "*", "returnGeometry": "false",
                                                 "f": "json", "resultOffset": off, "resultRecordCount": 2000}, timeout=120)
                feats = r.json().get("features", [])
                rows += [f["attributes"] for f in feats]
                if len(feats) < 2000: break
                off += 2000
            df = pd.DataFrame(rows).astype(str)
        if df is None: log("    FAILED", tag); continue
        df = df[[c for c in df.columns if c.lower() not in ("shape", "geometry", "the_geom")]]
        df.to_csv(OUT / f"{tag}.csv.gz", index=False)
        log(f"    saved {tag}.csv.gz", df.shape, "columns:", list(df.columns)[:12])

# ---------------- 2. EDGE locale for each school district ----------------
def edge_locale():
    log("\n== EDGE locale ==")
    for yy in ("2324", "2425", "2223", "2122"):
        for u in (f"https://nces.ed.gov/programs/edge/data/EDGE_GEOCODE_PUBLICLEA_{yy}.zip",
                  f"https://nces.ed.gov/programs/edge/data/EDGE_GEOCODE_PUBLICLEA_{yy}_1.zip"):
            r = get(u); log(" ", u, r.status_code, len(r.content))
            if r.status_code != 200 or not r.content.startswith(b"PK"): continue
            df, n = read_table_from_zip(r.content, prefer=r"\.(csv|txt|xlsx)$")
            log("  read", n, df.shape, list(df.columns))
            keep = [c for c in df.columns if c.upper() in ("LEAID", "NAME", "STFIP", "LOCALE", "CNTY", "NMCNTY", "LAT", "LON", "SCHOOLYEAR")]
            df[keep].to_csv(OUT / "edge_lea_locale.csv.gz", index=False)
            log("  saved edge_lea_locale.csv.gz", df[keep].shape, "year", yy); return
    raise RuntimeError("no EDGE LEA geocode file found")

# ---------------- 3. CCD school lunch, 2023-24 ----------------
def ccd_lunch():
    log("\n== CCD school lunch 2023-24 ==")
    urls = []
    for path in ["0/6/0/8/0/0", "0/4/0/8/0/0", "0/6/0/0/0/0", "0/7/0/8/0/0", "0/6/38/8/0/0", "0/3/0/8/0/0"]:
        try:
            r = get("https://nces.ed.gov/ccd/datatables/api/File/" + path, timeout=60)
            s = r.text
            found = re.findall(r"https?://[^\"']*ccd_sch_033_2324[^\"']*?\.zip", s)
            log("  api", path, r.status_code, len(s), found[:4]); urls += found
        except Exception as e: log("  api", path, e)
    for d in ("073124", "080124", "081524", "082224", "091124", "073025", "080625", "083023"):
        for case in ("Data", "data"):
            urls.append(f"https://nces.ed.gov/ccd/{case}/zip/ccd_sch_033_2324_l_1a_{d}.zip")
    for u in dict.fromkeys(urls):
        try:
            r = get(u, timeout=600)
        except Exception as e:
            log("  ", u, e); continue
        log(" ", u, r.status_code, len(r.content))
        if r.status_code != 200 or not r.content.startswith(b"PK"): continue
        df, n = read_table_from_zip(r.content, prefer=r"\.csv$")
        log("  read", n, df.shape, list(df.columns))
        df.columns = [c.strip().upper() for c in df.columns]
        if "LUNCH_PROGRAM" in df.columns:
            df = df[df["LUNCH_PROGRAM"].str.contains("free|reduced|No Category", case=False, regex=True)]
        keep = [c for c in ("NCESSCH", "LEAID", "ST", "LUNCH_PROGRAM", "DATA_GROUP", "STUDENT_COUNT", "TOTAL_INDICATOR", "DMS_FLAG") if c in df.columns]
        df[keep].to_csv(OUT / "ccd_sch_lunch.csv.gz", index=False)
        log("  saved ccd_sch_lunch.csv.gz", df[keep].shape)
        if "LUNCH_PROGRAM" in df.columns: log("  programs:", df["LUNCH_PROGRAM"].value_counts().to_dict())
        if "DATA_GROUP" in df.columns: log("  groups:", df["DATA_GROUP"].value_counts().to_dict())
        return
    raise RuntimeError("no CCD school lunch file found")

for part in (acsed, edge_locale, ccd_lunch):
    try: part()
    except Exception: log("PART FAILED", part.__name__, traceback.format_exc()[-1500:])
(OUT / "v3_report.txt").write_text("\n".join(LOG))
