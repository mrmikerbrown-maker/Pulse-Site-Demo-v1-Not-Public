"""One-off source test for the planned Rate Differentials page (runs on GitHub Actions).
Pulls ~3 years of daily 2-year yields and FX closes from TradingView's free chart service and
checks the official end-of-day backups. Writes probe.json + probe-report.txt."""
import json, sys, time, requests
sys.path.insert(0, "../cross-asset")
from feeds import tradingview as tv

YIELDS = ["TVC:US02Y", "TVC:DE02Y", "TVC:GB02Y", "TVC:JP02Y", "TVC:CA02Y", "TVC:AU02Y", "TVC:CH02Y", "TVC:NZ02Y"]
FX = ["FX:EURUSD", "FX:GBPUSD", "FX:USDJPY", "FX:AUDUSD", "FX:USDCAD", "FX:USDCHF", "FX:NZDUSD", "FX:EURGBP"]
rep, out = [], {}
for t in YIELDS + FX:
    for attempt in range(3):
        try:
            h = tv.history(t, 800)
            break
        except Exception as e:
            h = []; err = repr(e); time.sleep(3)
    out[t] = h
    rep.append(f"{t}: {len(h)} bars" + (f" {time.strftime('%Y-%m-%d', time.gmtime(h[0][0]))} .. {time.strftime('%Y-%m-%d', time.gmtime(h[-1][0]))} last={h[-1][1]}" if h else " FAILED"))

q = tv.quotes(YIELDS + FX)
rep.append("scanner quotes: %d of %d" % (len(q), len(YIELDS + FX)))

UA = {"User-Agent": "Mozilla/5.0"}
tests = {
  "US Treasury 2y (par curve)": "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv",
  "Bundesbank 2y zero": "https://api.statistiken.bundesbank.de/rest/data/BBSIS/D.I.ZST.ZI.EUR.S1311.B.A604.R02XX.R.A.A._Z._Z.A?format=csv&startPeriod=2026-11-01",
  "BoE IADB 2y? (IUDSNZC=5y zero; try IUDB2YZ none)": "https://www.bankofengland.co.uk/boeapps/iadb/fromshowcolumns.asp?csv.x=yes&Datefrom=01/Nov/2026&Dateto=now&SeriesCodes=IUDSNPY&CSVF=TN&UsingCodes=Y",
  "Japan MoF JGB yields": "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv",
  "Bank of Canada 2y": "https://www.bankofcanada.ca/valet/observations/BD.CDN.2YR.DQ.YLD/json?recent=5",
  "ECB FX reference rates": "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip",
}
for name, url in tests.items():
    try:
        r = requests.get(url, headers=UA, timeout=30)
        rep.append(f"{name}: HTTP {r.status_code}, {len(r.content)} bytes, starts {r.content[:80]!r}")
    except Exception as e:
        rep.append(f"{name}: ERROR {e!r}")

json.dump(out, open("probe.json", "w"))
open("probe-report.txt", "w").write("\n".join(rep) + "\n")
print("\n".join(rep))
