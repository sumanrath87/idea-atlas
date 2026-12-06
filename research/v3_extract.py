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
    log("\n== ACS-ED (ArcGIS Online search) ==")
    items = {}
    for q in ['owner:OpenDataMgr_NCES ACS-ED', 'owner:OpenDataMgr_NCES ACS', 'owner:OpenDataMgr_NCES DP03', 'owner:OpenDataMgr_NCES 2019-2023', 'owner:OpenDataMgr_NCES 2018-2022']:
        for startn in (1, 101, 201):
            r = get("https://www.arcgis.com/sharing/rest/search",
                    params={"q": q, "num": 100, "start": startn, "f": "json"}, timeout=60)
            js = r.json(); res = js.get("results", [])
            for it in res:
                items[it["id"]] = it
            if js.get("nextStart", -1) == -1 or not res: break
    rx = re.compile(r"ACS-ED (\d{4})-(\d{4}) (.+?): (\w+) Characteristics \((\w+)\)")
    cands = []
    for it in items.values():
        m = rx.match(it.get("title", ""))
        if "ACS" in it.get("title", ""): log("   ", it.get("title"), "|", it.get("type"), "|", it.get("url"))
        if m and it.get("url"): cands.append((m, it))
    if not cands: raise RuntimeError("no ACS-ED services parsed")
    last = max(int(m.group(2)) for m, _ in cands)
    log("  latest vintage ends", last)
    want = {"DP03", "DP02", "PDP03", "PDP02", "CDP03"}
    done = set()
    for m, it in cands:
        code = m.group(5)
        if int(m.group(2)) != last or code not in want: continue
        pop = re.sub(r"\W+", "_", m.group(3)); tag = f"acsed_{m.group(1)}_{m.group(2)}_{code}_{pop}"
        if tag in done: continue
        base = it["url"].rstrip("/")
        try:
            meta = get(base, params={"f": "json"}, timeout=60).json()
            lyr = (meta.get("layers") or [{"id": 0}])[0]["id"]
            if re.search(r"/\d+$", base): lyrurl = base
            else: lyrurl = f"{base}/{lyr}"
            rows, off = [], 0
            while True:
                r = get(lyrurl + "/query", params={"where": "1=1", "outFields": "*", "returnGeometry": "false",
                                                   "f": "json", "resultOffset": off, "resultRecordCount": 1000}, timeout=180)
                js = r.json()
                if "error" in js: raise RuntimeError(str(js["error"])[:300])
                feats = js.get("features", [])
                rows += [f["attributes"] for f in feats]
                if not feats or (len(feats) < 1000 and not js.get("exceededTransferLimit")): break
                off += len(feats)
            df = pd.DataFrame(rows).astype(str)
            df = df[[c for c in df.columns if not c.lower().startswith("shape")]]
            df.to_csv(OUT / f"{tag}.csv.gz", index=False); done.add(tag)
            log(f"    saved {tag}.csv.gz", df.shape, "first columns:", list(df.columns)[:15])
        except Exception as e:
            log("    FAILED", tag, e)

# ---------------- 2. EDGE locale for each school district ----------------
def edge_locale():
    log("\n== EDGE locale ==")
    for yy in ("2324", "2425", "2223", "2122"):
        for u in (f"https://nces.ed.gov/programs/edge/data/EDGE_GEOCODE_PUBLICLEA_{yy}.zip",
                  f"https://nces.ed.gov/programs/edge/data/EDGE_GEOCODE_PUBLICLEA_{yy}_1.zip"):
            r = get(u); log(" ", u, r.status_code, len(r.content))
            if r.status_code != 200 or not r.content.startswith(b"PK"): continue
            df, n = read_table_from_zip(r.content, prefer=r"\.xlsx$")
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


# ---------------- 4. Census ACS 2019-2023 5-year, school district geography ----------------
def census_acs():
    log("\n== Census ACS 5-year by school district ==")
    vars_ = ["NAME", "B19013_001E", "B19125_002E", "B15003_001E", "B15003_022E", "B15003_023E", "B15003_024E", "B15003_025E"]
    for yr in ("2023", "2022"):
        frames = []
        fips = ["01","02","04","05","06","08","09","10","11","12","13","15","16","17","18","19","20","21","22","23","24","25","26","27","28","29","30","31","32","33","34","35","36","37","38","39","40","41","42","44","45","46","47","48","49","50","51","53","54","55","56"]
        ok_geo = 0
        for geo in ("school district (unified)", "school district (elementary)", "school district (secondary)"):
            got = 0
            for st in fips:
                url = f"https://api.census.gov/data/{yr}/acs/acs5?get={','.join(vars_)}&for={geo.replace(' ', '%20')}:*&in=state:{st}"
                r = get(url, timeout=120)
                if r.status_code == 204: continue
                if r.status_code != 200 or not r.text.lstrip().startswith("["):
                    log("  ", yr, geo, st, r.status_code, r.text[:200].replace("\n", " ")); continue
                js = r.json(); df = pd.DataFrame(js[1:], columns=js[0])
                code = [c for c in df.columns if c.startswith("school district")][0]
                df["LEAID"] = df["state"] + df[code]; df["geo"] = geo.split("(")[1].rstrip(")")
                frames.append(df.drop(columns=[code])); got += len(df)
                time.sleep(0.3)
            log(" ", yr, geo, "districts", got); ok_geo += got > 0
        if ok_geo >= 2:
            out = pd.concat(frames, ignore_index=True); out["acs_year"] = yr
            out.to_csv(OUT / "census_acs5_sd.csv.gz", index=False)
            log("  saved census_acs5_sd.csv.gz", out.shape, out.geo.value_counts().to_dict()); return
    raise RuntimeError("Census API failed")


# ---------------- 5. Census ACS 2019-2023 5-year table-based summary file (no key needed) ----------------
def census_sf():
    log("\n== Census ACS 2019-2023 table-based summary file ==")
    base = "https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/data/5YRData/acsdt5y2023-{}.dat"
    out = None
    for tb in ("b19013", "b19125", "b15003", "b17010"):
        r = get(base.format(tb), timeout=900); log(" ", tb, r.status_code, len(r.content))
        if r.status_code != 200: continue
        df = pd.read_csv(io.BytesIO(r.content), sep="|", dtype=str)
        idc = df.columns[0]
        df = df[df[idc].str[:3].isin(["950", "960", "970"])].copy()
        df["LEAID"] = df[idc].str[-7:]; df["sdtype"] = df[idc].str[:3]
        keep = [c for c in df.columns if c.endswith("_E001") or c.endswith("_E002") or c in ("LEAID", "sdtype")
                or (tb == "b15003" and any(c.endswith(f"_E{n:03d}") for n in (1, 22, 23, 24, 25)))]
        df = df[keep]
        log("   school-district rows", len(df), "columns", keep[:8])
        out = df if out is None else out.merge(df.drop(columns=["sdtype"]), on="LEAID", how="outer")
    if out is None: raise RuntimeError("no summary file tables")
    out.to_csv(OUT / "census_acs5_2023_sd.csv.gz", index=False)
    log("  saved census_acs5_2023_sd.csv.gz", out.shape)

PARTS = {"sf": census_sf, "acsed": acsed, "edge": edge_locale, "lunch": ccd_lunch, "census": census_acs}
for part in [PARTS[a] for a in sys.argv[1:]] or PARTS.values():
    try: part()
    except Exception: log("PART FAILED", part.__name__, traceback.format_exc()[-1500:])
(OUT / ("v3_report_" + "_".join(sys.argv[1:]) + ".txt" if sys.argv[1:] else "v3_report.txt")).write_text("\n".join(LOG))
