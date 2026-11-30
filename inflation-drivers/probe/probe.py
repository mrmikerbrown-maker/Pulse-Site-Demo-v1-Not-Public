import json, os, re, sys, urllib.request, urllib.parse, io, csv
UA = {"User-Agent": "pulse-site-data-job/1.0 (github actions)"}
OUT = {}
def get(url, data=None, headers=None, t=60):
    h = dict(UA); h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=t) as r:
        return r.status, r.read()
def probe(name, fn):
    try:
        OUT[name] = fn(); print("OK", name)
    except Exception as e:
        OUT[name] = "ERR %r" % e; print("ERR", name, e)

def eurostat():
    res = {}
    for ds in ["prc_hicp_ctrb", "prc_hicp_manr"]:
        s, b = get("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/%s?format=JSON&geo=EA&lastTimePeriod=3" % ds)
        j = json.loads(b)
        dims = {k: list(v["category"]["label"].items())[:60] for k, v in j["dimension"].items()}
        res[ds] = {"status": s, "dims": dims, "n": len(j.get("value", {})), "sample": dict(list(j["value"].items())[:20]), "size": j.get("size"), "id": j.get("id")}
    return res
probe("eurostat", eurostat)

def eurostat_flash():
    s, b = get("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_fcst?format=JSON&geo=EA&lastTimePeriod=2")
    j = json.loads(b); return {"dims": {k: list(v["category"]["label"].items())[:40] for k, v in j["dimension"].items()}, "value": j.get("value")}
probe("eurostat_flash", eurostat_flash)

def ons():
    res = {}
    s, b = get("https://www.ons.gov.uk/file?uri=/economy/inflationandpriceindices/datasets/consumerpriceindices/current/mm23.csv", t=120)
    res["mm23_bytes"] = len(b)
    rows = list(csv.reader(io.StringIO(b.decode("utf-8", "replace"))))
    titles, cdids = rows[0], rows[1]
    hits = [(cdids[i], titles[i]) for i in range(len(titles)) if "ontribution" in titles[i] and "CPI " in titles[i][:5] or ("ontribution" in titles[i] and "CPI" in titles[i][:4])]
    res["contrib_cols"] = hits[:400]
    res["n_contrib"] = len(hits)
    res["last_rows"] = [r[0] for r in rows[-3:]]
    return res
probe("ons", ons)

def ons_ts():
    s, b = get("https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/d7g7/mm23/data")
    j = json.loads(b); return {"title": j["description"]["title"], "last": j["months"][-2:]}
probe("ons_ts", ons_ts)

def bls():
    body = json.dumps({"seriesid": ["CUUR0000SA0", "CUUR0000SAF1", "CUUR0000SA0E", "CUUR0000SACL1E", "CUUR0000SASLE", "CUUR0000SAH1", "CUUR0000SA0L1E"], "startyear": "2025", "endyear": "2026"}).encode()
    s, b = get("https://api.bls.gov/publicAPI/v2/timeseries/data/", data=body, headers={"Content-Type": "application/json"})
    j = json.loads(b)
    return {"status": j.get("status"), "msg": j.get("message"), "series": [(x["seriesID"], x["data"][:2]) for x in j.get("Results", {}).get("series", [])]}
probe("bls", bls)

def bls_ri():
    res = {}
    for u in ["https://www.bls.gov/cpi/tables/relative-importance/2025.htm", "https://www.bls.gov/cpi/tables/relative-importance/2025.txt"]:
        try:
            s, b = get(u, headers={"User-Agent": "Mozilla/5.0"}); t = b.decode("utf-8", "replace")
            i = t.find("Services less energy"); res[u] = [s, len(t), t[max(0, i-3000):i+400]]
        except Exception as e: res[u] = repr(e)
    return res
probe("bls_ri", bls_ri)

def fred():
    k = os.environ.get("FRED_API_KEY")
    if not k: return "no key"
    s, b = get("https://api.stlouisfed.org/fred/series/observations?series_id=CUSR0000SACL1E&file_type=json&api_key=%s&sort_order=desc&limit=2" % k)
    return json.loads(b)["observations"]
probe("fred", fred)

def statcan():
    s, b = get("https://www150.statcan.gc.ca/t1/wds/rest/getSeriesInfoFromVector", data=json.dumps([{"vectorId": 41690973}]).encode(), headers={"Content-Type": "application/json"})
    return json.loads(b)
probe("statcan", statcan)

def japan():
    s, b = get("https://api.e-stat.go.jp/rest/3.0/app/json/getStatsList?appId=&statsCode=00200573")
    return b[:300].decode("utf-8", "replace")
probe("estat_jp", japan)

json.dump(OUT, open("probe-out.json", "w"), indent=1, default=str)
print(json.dumps(OUT, indent=1, default=str)[:60000])
