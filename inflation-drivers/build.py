"""Inflation drivers: how much food, energy, goods and services each add to yearly inflation.

US  : BLS CPI-U indices (not seasonally adjusted). BLS does not publish ready-made contributions for these
      four groups, so we work them out: each group's share of the basket (worked out from the indices
      themselves, see weights()) times its own price change.
UK  : ONS CPI (mm23 dataset), same method.
EA  : Eurostat publishes the contributions directly (prc_hicp_ctr), so we use those as they are.
Headline and core rates are always the official published figures.
"""
import csv, io, json, os, sys, time, urllib.request, datetime as dt

UA = "pulse-site-data-job/1.0 (github actions)"
START = "2019-01"           # first month shown on the page
GROUPS = ["food", "energy", "goods", "services"]


def get(url, data=None, headers=None, tries=3, t=120):
    h = {"User-Agent": UA}
    h.update(headers or {})
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=t) as r:
                return r.read()
        except Exception as e:
            print("retry", k, url[:90], e)
            time.sleep(5 * (k + 1))
    raise RuntimeError("failed " + url)


def ym_add(m, n):
    y, mo = int(m[:4]), int(m[5:7]) - 1 + n
    return "%04d-%02d" % (y + mo // 12, mo % 12 + 1)


def solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c and M[c][c]:
                f = M[r][c] / M[c][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def weights(idx, link_month, GROUPS=GROUPS):
    """Basket shares for each yearly segment.

    Both BLS and ONS fix the basket once a year at a 'link' month (Dec for BLS, Jan for ONS). Between links,
    all-items / all-items[link] = sum over groups of share * group / group[link], exactly, apart from
    rounding in the published indices. With 4 groups and up to 12 months per segment we can solve for the
    shares (least squares, shares add up to 1). Returns {link month: {group: share}}."""
    months = sorted(idx["all"])
    links = [m for m in months if m[5:7] == link_month]
    out = {}
    for L in links:
        seg = [ym_add(L, k) for k in range(1, 13) if ym_add(L, k) in idx["all"]]
        if len(seg) < len(GROUPS):
            continue
        rows, ys = [], []
        for m in seg:
            x = [idx[g][m] / idx[g][L] for g in GROUPS]
            y = idx["all"][m] / idx["all"][L]
            # substitute last share = 1 - others
            rows.append([x[i] - x[-1] for i in range(len(GROUPS) - 1)])
            ys.append(y - x[-1])
        n = len(GROUPS) - 1
        A = [[sum(r[i] * r[j] for r in rows) for j in range(n)] for i in range(n)]
        b = [sum(r[i] * y for r, y in zip(rows, ys)) for i in range(n)]
        w = solve(A, b)
        w.append(1 - sum(w))
        out[L] = dict(zip(GROUPS, w))
    return out


def contributions(idx, link_month, headline, GROUPS=GROUPS):
    """Contribution of each group to the 12-month rate, in percentage points.

    y/y = A*B - 1, where A = all[L]/all[t-12] (old basket) and B = all[t]/all[L] (new basket), L = the link
    between t-12 and t. Split exactly: (A-1) + A*(B-1), each part a weighted sum over groups."""
    W = weights(idx, link_month, GROUPS)
    links = sorted(W)

    def wfor(L):  # shares for the segment starting at link L (falls back to the latest known)
        if L in W:
            return W[L]
        prev = [k for k in links if k <= L]
        return W[prev[-1]] if prev else W[links[0]]

    def link_before(m):  # the link month at or before m-1 (the base of the segment holding m)
        L = ym_add(m, -1)
        while L[5:7] != link_month:
            L = ym_add(L, -1)
        return L

    res = {}
    for t in sorted(idx["all"]):
        p = ym_add(t, -12)
        if t < START or p not in idx["all"]:
            continue
        L = link_before(t)                   # base of t's segment
        L0 = link_before(p)                   # base of t-12's segment
        if L0 not in idx["all"]:
            continue
        w1, w2 = wfor(L0), wfor(L)
        g_all = lambda m: idx["all"][m]
        # shares at t-12 (price-updated from L0)
        s = {g: w1[g] * (idx[g][p] / idx[g][L0]) / (g_all(p) / g_all(L0)) for g in GROUPS}
        A = g_all(L) / g_all(p)
        c = {}
        for g in GROUPS:
            c[g] = s[g] * (idx[g][L] / idx[g][p] - 1) + A * w2[g] * (idx[g][t] / idx[g][L] - 1)
        res[t] = {g: 100 * c[g] for g in GROUPS}
        res[t]["_sum"] = sum(res[t][g] for g in GROUPS)
        res[t]["_share"] = {g: w2[g] for g in GROUPS}
    return res, W


def yoy(series, m):
    p = ym_add(m, -12)
    return 100 * (series[m] / series[p] - 1) if m in series and p in series else None


def mom(series, m):
    p = ym_add(m, -1)
    return 100 * (series[m] / series[p] - 1) if m in series and p in series else None


def add_mom(o, rates):
    """rates: {"headline": {month: %}, "core": {...}, group: {...}} -> o["mom"], one value per month, 1dp."""
    o["mom"] = {k: [None if v.get(m) is None else round(v[m], 1) for m in o["months"]] for k, v in rates.items()}
    return o


# ---------------------------------------------------------------- US (BLS)
def us():
    ids = {"all": "CUUR0000SA0", "food": "CUUR0000SAF1", "energy": "CUUR0000SA0E", "goods": "CUUR0000SACL1E",
           "services": "CUUR0000SASLE", "core": "CUUR0000SA0L1E", "shelter": "CUUR0000SAH1",
           # seasonally adjusted versions, for monthly rates (the monthly figures the BLS headlines and markets trade on)
           "sa_all": "CUSR0000SA0", "sa_food": "CUSR0000SAF1", "sa_energy": "CUSR0000SA0E", "sa_goods": "CUSR0000SACL1E",
           "sa_services": "CUSR0000SASLE", "sa_core": "CUSR0000SA0L1E"}
    y1 = dt.date.today().year
    body = json.dumps({"seriesid": list(ids.values()), "startyear": str(y1 - 9), "endyear": str(y1)}).encode()
    j = json.loads(get("https://api.bls.gov/publicAPI/v2/timeseries/data/", data=body, headers={"Content-Type": "application/json"}))
    if j.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError("BLS: %s" % j.get("message"))
    rev = {v: k for k, v in ids.items()}
    idx = {k: {} for k in ids}
    for s in j["Results"]["series"]:
        for d in s["data"]:
            if d["period"].startswith("M") and d["period"] != "M13" and d["value"] not in ("-", ""):
                idx[rev[s["seriesID"]]]["%s-%s" % (d["year"], d["period"][1:])] = float(d["value"])
    # months where every group exists
    common = set(idx["all"])
    for g in GROUPS:
        common &= set(idx[g])
    sa = {k[3:]: idx.pop(k) for k in list(idx) if k.startswith("sa_")}
    for k in idx:
        idx[k] = {m: v for m, v in idx[k].items() if m in common}
    con, W = contributions(idx, "12", None)
    out = pack(con, {m: round(yoy(idx["all"], m), 1) for m in con}, {m: round(yoy(idx["core"], m), 1) for m in con if yoy(idx["core"], m) is not None},
               {g: {m: yoy(idx[g], m) for m in con} for g in GROUPS})
    add_mom(out, {"headline": {m: mom(sa["all"], m) for m in con}, "core": {m: mom(sa["core"], m) for m in con},
                  **{g: {m: mom(sa[g], m) for m in con} for g in GROUPS}})
    out["mom_sa"] = True
    out["extra"] = {"shelter_yoy": {m: round(yoy(idx["shelter"], m), 2) for m in con if yoy(idx["shelter"], m) is not None}}
    out["weights_by_year"] = {L: {g: round(100 * w, 1) for g, w in v.items()} for L, v in W.items()}
    return out


# ---------------------------------------------------------------- UK (ONS)
def uk():
    b = get("https://www.ons.gov.uk/file?uri=/economy/inflationandpriceindices/datasets/consumerpriceindices/current/mm23.csv", t=180)
    rows = list(csv.reader(io.StringIO(b.decode("utf-8", "replace"))))
    T, C = rows[0], rows[1]
    col = {c: i for i, c in enumerate(C)}
    want = {"all": "D7BT", "food1": "D7BU", "food2": "D7BV", "energy": "DK9T", "goods": "DK9J", "services": "D7F5",
            "core": "DKC6", "rate": "D7G7", "core_rate": "DKO8"}
    for k, c in want.items():
        print("UK", k, c, T[col[c]] if c in col else "MISSING")
    mon = {m: "%02d" % (i + 1) for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
    data = {k: {} for k in want}
    for r in rows:
        if len(r[0]) == 8 and r[0][5:] in mon:
            m = r[0][:4] + "-" + mon[r[0][5:]]
            for k, c in want.items():
                if c in col and r[col[c]].strip():
                    try:
                        data[k][m] = float(r[col[c]])
                    except ValueError:
                        pass
    # weights at January of each year from the official division weights for food & alcohol is not needed:
    # food = 01 + 02, combined using their own shares solved below as part of the basket.
    idx = {"all": data["all"], "energy": data["energy"], "goods": data["goods"], "services": data["services"]}
    # combine food 01 and 02 into one index by solving their shares too: treat them as separate groups first
    G5 = ["food1", "food2", "energy", "goods", "services"]
    idx.update({"food1": data["food1"], "food2": data["food2"]})
    common = set(idx["all"])
    for g in G5:
        common &= set(idx[g])
    for k in idx:
        idx[k] = {m: v for m, v in idx[k].items() if m in common}
    con5, W = contributions(idx, "01", None, G5)
    con = {}
    rates = {g: {} for g in GROUPS}
    for m, v in con5.items():
        con[m] = {"food": v["food1"] + v["food2"], "energy": v["energy"], "goods": v["goods"], "services": v["services"], "_sum": v["_sum"]}
        sh = v["_share"]
        con[m]["_share"] = {"food": sh["food1"] + sh["food2"], "energy": sh["energy"], "goods": sh["goods"], "services": sh["services"]}
        for g in ["energy", "goods", "services"]:
            rates[g][m] = yoy(idx[g], m)
        # food rate: share-weighted (approximation used only for the label)
        f1, f2 = yoy(idx["food1"], m), yoy(idx["food2"], m)
        rates["food"][m] = (sh["food1"] * f1 + sh["food2"] * f2) / (sh["food1"] + sh["food2"])
    mm = {"headline": {}, "core": {}, **{g: {} for g in GROUPS}}
    for m, v in con5.items():
        sh = v["_share"]
        mm["headline"][m] = mom(data["all"], m)
        mm["core"][m] = mom(data["core"], m)
        for g in ["energy", "goods", "services"]:
            mm[g][m] = mom(idx[g], m)
        f1, f2 = mom(idx["food1"], m), mom(idx["food2"], m)
        mm["food"][m] = None if f1 is None or f2 is None else (sh["food1"] * f1 + sh["food2"] * f2) / (sh["food1"] + sh["food2"])
    out = pack(con, {m: data["rate"].get(m) for m in con}, {m: (round(yoy(data["core"], m), 1) if yoy(data["core"], m) is not None else None) for m in con}, rates)
    out["weights_by_year"] = {L: {g: round(100 * w, 1) for g, w in v.items()} for L, v in W.items()}
    add_mom(out, mm)
    out["mom_sa"] = False
    # cross-check against the ONS official food & alcohol contribution (WUMA + WUMB)
    chk = {}
    for r in rows:
        if len(r[0]) == 8 and r[0][5:] in mon:
            m = r[0][:4] + "-" + mon[r[0][5:]]
            try:
                chk[m] = float(r[col["WUMA"]]) + float(r[col["WUMB"]])
            except Exception:
                pass
    out["check_food_official"] = {m: chk.get(m) for m in list(con)[-24:]}
    return out


def contributions_n(idx, link):
    return contributions(idx, link, None)


# ---------------------------------------------------------------- Euro area (Eurostat)
def es(ds, q):
    j = json.loads(get("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/%s?format=JSON&%s" % (ds, q)))
    ids, size = j["id"], j["size"]
    cats = {d: j["dimension"][d]["category"] for d in ids}
    pos = {d: {v: k for k, v in cats[d]["index"].items()} for d in ids}
    out = {}
    for k, v in j["value"].items():
        k = int(k)
        coord = {}
        for d, s in zip(reversed(ids), reversed(size)):
            coord[d] = pos[d][k % s]
            k //= s
        out[(coord.get("coicop18") or coord.get("coicop"), coord["time"])] = v
    return out, cats


def ea():
    q = "geo=EA&sinceTimePeriod=%s" % START + "".join("&coicop18=" + c for c in ["FOOD", "NRG", "IGD_NNRG", "SERV"])
    c, _ = es("prc_hicp_ctr", q)
    m_all, cats = es("prc_hicp_minr", "geo=EA&unit=RCH_A&sinceTimePeriod=%s" % ymadd_s(START, -1))
    labels = cats.get("coicop18", cats.get("coicop"))["label"]
    tot = [k for k in ["CP00", "TOTAL", "TOT"] if k in labels] + [k for k, v in labels.items() if "all-items" in v.lower() or "overall index" == v.lower()]
    print("EA label sample", [(k, v) for k, v in labels.items() if not k.startswith("CP")][:40])
    core = [k for k, v in labels.items() if "excluding energy, food, alcohol" in v.lower()]
    print("EA all-items codes", tot[:3], "core", core[:3], "n codes", len(labels))
    tot, core = tot[0], (core[0] if core else None)
    months = sorted({t for (_, t) in c})
    con, head, cr = {}, {}, {}
    rates = {g: {} for g in GROUPS}
    m2 = {"food": "FOOD", "energy": "NRG", "goods": "IGD_NNRG", "services": "SERV"}
    # group rates for labels
    gr, _ = es("prc_hicp_minr", "geo=EA&unit=RCH_A&sinceTimePeriod=%s" % START + "".join("&coicop18=" + x for x in m2.values()))
    for m in months:
        if not all((m2[g], m) in c for g in GROUPS):
            continue
        con[m] = {g: c[(m2[g], m)] for g in GROUPS}
        con[m]["_sum"] = sum(con[m][g] for g in GROUPS)
        con[m]["_share"] = None
        head[m] = m_all.get((tot, m))
        cr[m] = m_all.get((core, m)) if core else None
        for g in GROUPS:
            rates[g][m] = gr.get((m2[g], m))
    o = pack(con, head, cr, rates)
    try:
        mr, _ = es("prc_hicp_minr", "geo=EA&unit=RCH_M&sinceTimePeriod=%s" % START + "".join("&coicop18=" + x for x in [tot] + ([core] if core else []) + list(m2.values())))
        add_mom(o, {"headline": {m: mr.get((tot, m)) for m in con}, "core": {m: mr.get((core, m)) for m in con},
                    **{g: {m: mr.get((m2[g], m)) for m in con} for g in GROUPS}})
        o["mom_sa"] = False
        print("EA mom last", {k: v[-1] for k, v in o["mom"].items()})
    except Exception as e:
        print("EA monthly rates failed", e)
    # Shares of spending: Eurostat item weights (parts per 1,000), latest year published.
    try:
        w, _ = es("prc_hicp_iw", "geo=EA&lastTimePeriod=1" + "".join("&coicop18=" + x for x in m2.values()))
        print("EA weights", w)
        sh = {g: w[(m2[g], t)] for (code, t) in w for g in GROUPS if code == m2[g]}
        tot = sum(sh.values())
        if len(sh) == 4 and 900 < tot < 1100:
            o["share"] = {g: round(100 * sh[g] / tot, 1) for g in GROUPS}
    except Exception as e:
        print("EA weights failed", e)
    return o


def ymadd_s(m, n):
    return ym_add(m, n)


def pack(con, head, core, rates):
    months = sorted(con)
    o = {"months": months, "headline": [head.get(m) for m in months], "core": [core.get(m) for m in months],
         "contrib": {g: [round(con[m][g], 2) for m in months] for g in GROUPS},
         "rate": {g: [None if rates[g].get(m) is None else round(rates[g][m], 1) for m in months] for g in GROUPS},
         "sum": [round(con[m]["_sum"], 2) for m in months]}
    last = con[months[-1]].get("_share")
    o["share"] = {g: round(100 * last[g], 1) for g in GROUPS} if last else None
    return o


def main():
    prev = {}
    try:
        prev = json.load(open("data.json"))
    except Exception:
        pass
    out = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "countries": {}, "problems": []}
    names = {"us": "US", "uk": "UK", "ea": "Euro area"}
    for k, f in [("us", us), ("uk", uk), ("ea", ea)]:
        try:
            d = f()
            gap = abs(d["sum"][-1] - (d["headline"][-1] or 0))
            print(k, "MOM", {x: v[-3:] for x, v in (d.get("mom") or {}).items()})
            print(k, d["months"][-1], "headline", d["headline"][-1], "sum", d["sum"][-1],
                  {g: d["contrib"][g][-1] for g in GROUPS}, "share", d["share"])
            if gap > 0.3:
                raise RuntimeError("the four groups add up to %.2f but the official rate is %s" % (d["sum"][-1], d["headline"][-1]))
            for x in ("check_food_official", "weights_by_year"):
                d.pop(x, None)
            out["countries"][k] = d
        except Exception as e:
            import traceback; traceback.print_exc()
            out["problems"].append("%s figures could not be updated (%s)" % (names[k], str(e)[:120]))
            if k in prev.get("countries", {}):
                out["countries"][k] = prev["countries"][k]
                out["countries"][k]["stale"] = True
    json.dump(out, open("data.json", "w"), separators=(",", ":"))

if __name__ == "__main__":
    main()
