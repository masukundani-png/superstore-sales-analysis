"""Run sql/queries.sql on data/orders.csv (in-memory SQLite) and check results against data/metrics.json.

Usage: python sql/run_sql.py          # run all queries, verify, print a summary
       python sql/run_sql.py --show   # also print every result table
"""
import json, re, sqlite3, sys
import pandas as pd

M = json.load(open("data/metrics.json"))
con = sqlite3.connect(":memory:")
pd.read_csv("data/orders.csv").to_sql("orders", con, index=False)

queries = {}
for block in re.split(r"^-- name: ", open("sql/queries.sql").read(), flags=re.M)[1:]:
    name, _, body = block.partition("\n")
    queries[name.strip()] = body
for stmt in queries["setup"].split(";"):
    if stmt.strip():
        con.execute(stmt)

def q(name):
    return pd.read_sql_query(queries[name], con)

checks = []
def check(label, ok):
    checks.append(ok); print(("PASS  " if ok else "FAIL  ") + label)

k = q("kpis_by_year").set_index("yr")
check("KPIs by year (revenue, profit, orders, margin)", all(
    abs(k.loc[int(y), c] - M["kpi"][y][m]) < 1 for y in M["kpi"] for c, m in
    [("revenue", "revenue"), ("profit", "profit"), ("orders", "orders"), ("margin_pct", "margin")]))
mo = q("monthly_trend")
check("Monthly trend (24 months)", len(mo) == len(M["monthly"]) and all(abs(a - b["revenue"]) <= 1 for a, b in zip(mo.revenue, M["monthly"])))
cat = q("category_margin").set_index("category")
check("Category margin", all(abs(cat.loc[c["name"], "margin_pct"] - c["margin"]) < .06 for c in M["category"]))
ch = q("channel_margin_and_repeat").set_index("channel")
check("Channel margin and repeat rate", all(abs(ch.loc[c["name"], "margin_pct"] - c["margin"]) < .06 and abs(ch.loc[c["name"], "repeat_rate_pct"] - M["repeat"][c["name"]]) < .06 for c in M["channel"]))
db = q("discount_bands")
check("Discount bands", all(abs(a - b["margin"]) < .06 for a, b in zip(db.margin_pct, M["discount_bands"])))
hol = q("holiday_vs_rest_margin").set_index("category")
check("Holiday vs rest margin", all(abs(hol.loc[c, "holiday_margin_pct"] - v["holiday"]) < .06 and abs(hol.loc[c, "rest_margin_pct"] - v["rest"]) < .06 for c, v in M["holiday_margin"].items()))
rg = q("region_yoy").set_index("region")
check("Region YoY", all(abs(rg.loc[r["name"], "yoy_pct"] - r["yoy"]) < .06 for r in M["region"]))
check("Top-20% customer share", abs(q("top20_customer_share").iloc[0, 0] - M["top20_share"]) < .06)
check("Overall repeat rate", abs(q("overall_repeat_rate").iloc[0, 0] - M["repeat_overall"]) < .06)
cr = q("cohort_retention")
ok = True
for c in M["cohorts"]:
    sub = cr[cr.cohort == c["cohort"]].set_index("age").retention_pct
    for a, v in enumerate(c["ret"]):
        if v is None: ok &= a not in sub.index
        else: ok &= a in sub.index and abs(sub[a] - v) < .06 or (v == 0 and a not in sub.index)
check("Cohort retention matrix", ok)

if "--show" in sys.argv:
    for n in queries:
        if n != "setup":
            print(f"\n== {n} ==\n{q(n).to_string(index=False)}")
print(f"\n{sum(checks)}/{len(checks)} checks match the pandas results")
sys.exit(0 if all(checks) else 1)
