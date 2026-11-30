"""Sketch only: turns the probe's TradingView history into data.json for sketch.html."""
import json, time
raw = json.load(open("probe.json"))
def day(t): return time.strftime("%Y-%m-%d", time.gmtime(t + 12 * 3600))   # Sunday-evening Asian/FX bars belong to Monday
ser = {k.split(":")[1]: {day(t): c for t, c in v} for k, v in raw.items()}
dates = sorted(d for d in set().union(*[set(s) for s in ser.values()])
               if time.strptime(d, "%Y-%m-%d").tm_wday < 5 and d >= "2023-11-06")
out = {"dates": dates, "s": {}}
for k, s in ser.items():
    last, col = None, []
    for d in dates:
        last = s.get(d, last); col.append(last)
    out["s"][k[:2] if k.endswith("02Y") else k] = col
out["asof"] = dates[-1]
json.dump(out, open("data.json", "w"), separators=(",", ":"))
print(len(dates), dates[0], dates[-1], {k: v[-1] for k, v in out["s"].items()})
