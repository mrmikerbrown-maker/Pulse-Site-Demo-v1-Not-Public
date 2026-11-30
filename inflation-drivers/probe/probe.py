import json, urllib.request
def get(url, ua="pulse-site-data-job/1.0 (github actions)", t=90):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=t) as r: return r.read()
def p(name, fn):
    try: print("##", name, "\n", fn())
    except Exception as e: print("##", name, "ERR", repr(e))
def toc():
    t = get("https://ec.europa.eu/eurostat/api/dissemination/catalogue/toc/txt?lang=en").decode("utf-8", "replace")
    return "\n".join(l[:200] for l in t.splitlines() if "hicp" in l.lower() or "HICP" in l)[:8000]
p("eurostat toc", toc)
def ecb(key):
    def f():
        j = json.loads(get("https://data-api.ecb.europa.eu/service/data/ICP/%s?lastNObservations=2&format=jsondata" % key))
        out = []
        sdims = j["structure"]["dimensions"]["series"]; tdim = j["structure"]["dimensions"]["observation"][0]["values"]
        for sk, s in j["dataSets"][0]["series"].items():
            idx = [int(x) for x in sk.split(":")]
            lab = ".".join(sdims[i]["values"][v]["id"] for i, v in enumerate(idx))
            out.append((lab, {tdim[int(k)]["id"]: v[0] for k, v in s["observations"].items()}))
        return out
    return f
p("ecb ANR", ecb("M.U2.N.000000+FOOD00+NRGY00+IGXE00+SERV00+XEF000.4.ANR"))
p("ecb INW", ecb("M.U2.N.000000+FOOD00+NRGY00+IGXE00+SERV00.4.INW"))
p("ecb CTG?", ecb("M.U2.N.FOOD00+NRGY00+IGXE00+SERV00.4.CTG"))
for ua in ["Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36", "curl/8.5.0"]:
    def ri(ua=ua):
        t = get("https://www.bls.gov/cpi/tables/relative-importance/2025.htm", ua=ua).decode("utf-8", "replace")
        i = t.find("Services less energy"); return t[i-200:i+300]
    p("bls ri " + ua[:10], ri)
def blsxls():
    b = get("https://download.bls.gov/pub/time.series/cu/cu.series", ua="pulse-site-data-job/1.0"); return len(b)
p("bls download", blsxls)
