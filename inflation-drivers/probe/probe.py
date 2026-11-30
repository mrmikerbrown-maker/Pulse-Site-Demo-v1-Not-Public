import json, urllib.request, csv, io
def get(url, ua="pulse-site-data-job/1.0 (github actions)", t=120):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=t) as r: return r.read()
j = json.loads(get("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_ctr?format=JSON&geo=EA&lastTimePeriod=2"))
for k, v in j["dimension"].items():
    labs = v["category"]["label"]
    print("DIM", k, len(labs), [(a, b) for a, b in labs.items() if k != "coicop18" and k != "coicop" or len(a) <= 4 or not a.startswith("CP")][:80])
print("SIZE", j["size"], j["id"])
b = get("https://www.ons.gov.uk/file?uri=/economy/inflationandpriceindices/datasets/consumerpriceindices/current/mm23.csv").decode("utf-8", "replace")
rows = list(csv.reader(io.StringIO(b)))
T, C = rows[0], rows[1]
kw = ["SPECIAL", "ENERGY", "GOODS", "SERVICES", "FOOD", "WEIGHT"]
for i, t in enumerate(T):
    u = t.upper()
    if u.startswith("CPI ") or u.startswith("CPI:"):
        if any(k in u for k in ["ENERGY", "SERVICES", "GOODS", "CORE", "EXCLUDING", "ALL ITEMS"]) and ("WEIGHT" in u or "INDEX" in u or "ANNUAL RATE" in u) and "CPIH" not in u:
            print("ONS", C[i], t[:110])
