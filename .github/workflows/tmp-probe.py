import re, requests
B = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates"
for q in ["field_tdr_date_value=2026", "field_tdr_date_value=2024", "field_tdr_date_value_month=202612"]:
    h = requests.get(f"{B}/TextView?type=daily_treasury_yield_curve&{q}", headers={"User-Agent": "Mozilla/5.0"}, timeout=60).text
    print("Q", q, "ROWS", h.count("<tr"))
    t = h[h.find("<thead"):h.find("</thead>")]
    print("HEAD", re.sub(r"\s+", " ", re.sub("<[^>]+>", "|", t))[:700])
    b = h.find("<tbody")
    print("ROW1", re.sub(r"\s+", " ", re.sub("<[^>]+>", "|", h[b:b + 2500]))[:700])
    print("PAGER", sorted(set(re.findall(r"page=\d+", h)))[:8], re.findall(r'href="[^"]*(?:csv|download|xml)[^"]*"', h, re.I)[:8])
