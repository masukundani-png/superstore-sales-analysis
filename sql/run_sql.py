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

q = lambda name: pd.read_sql_query(queries[name], con)
close = lambda a, b, tol=.06: abs(a - b) < tol
checks = []
def check(label, ok):
    checks.append(bool(ok)); print(("PASS  " if ok else "FAIL  ") + label)

k = q("kpis_by_year").set_index("yr")
check("KPIs by year (revenue, profit, orders, customers, margin)", all(
    close(k.loc[int(y), c], M["kpi"][y][m], 1 if c in ("revenue", "profit") else .06) for y in M["kpi"]
    for c, m in [("revenue", "revenue"), ("profit", "profit"), ("orders", "orders"), ("customers", "customers"), ("margin_pct", "margin")]))
mo = q("monthly_trend")
check("Monthly trend (48 months)", len(mo) == len(M["monthly"]) == 48 and all(close(a, b["revenue"], 1) for a, b in zip(mo.revenue, M["monthly"])))
check("Q4 share of revenue", close(q("q4_share").iloc[0, 0], M["q4_share"]))
cat = q("category_margin").set_index("category")
check("Category margin and discount", all(close(cat.loc[c["name"], "margin_pct"], c["margin"]) and close(cat.loc[c["name"], "avg_discount_pct"], c["discount"]) for c in M["category"]))
sub = q("subcategory_margin").set_index("sub_category")
check("Sub-category margin (17 sub-categories)", len(sub) == len(M["subcategory"]) == 17 and all(close(sub.loc[c["name"], "margin_pct"], c["margin"]) for c in M["subcategory"]))
sg = q("segment_margin").set_index("segment")
check("Segment margin", all(close(sg.loc[c["name"], "margin_pct"], c["margin"]) for c in M["segment"]))
rg = q("region_margin_yoy").set_index("region")
check("Region margin and year-over-year growth", all(close(rg.loc[c["name"], "margin_pct"], c["margin"]) and close(rg.loc[c["name"], "yoy_pct"], c["yoy"]) for c in M["region"]))
db = q("discount_bands").set_index("band")
check("Discount bands (lines, profit, margin)", all(db.loc[b["band"], "lines"] == b["lines"] and close(db.loc[b["band"], "profit"], b["profit"], 1) and close(db.loc[b["band"], "margin_pct"], b["margin"]) for b in M["discount_bands"]))
o20 = q("over20_discount_summary").iloc[0]
check("Lines discounted over 20%", o20.lines == M["over20"]["lines"] and close(o20.profit, M["over20"]["profit"], 1) and close(o20.margin_pct, M["over20"]["margin"]))
check("Top-20% customer share", close(q("top20_customer_share").iloc[0, 0], M["top20_share"]))
opc = q("orders_per_customer").iloc[0]
check("Orders per customer and repeat rate", close(opc.orders_per_customer, M["orders_per_customer"]) and close(opc.repeat_rate_pct, M["repeat_overall"]))
cr = q("cohort_retention")
ok = True
for c in M["cohorts"]:
    sub_ = cr[cr.cohort == int(c["cohort"])].set_index("age").retention_pct
    ok &= int(cr[cr.cohort == int(c["cohort"])].cohort_size.iloc[0]) == c["size"]
    for a, v in enumerate(c["ret"]):
        if v is None: ok &= a not in sub_.index
        else: ok &= (a in sub_.index and close(sub_[a], v)) or (v == 0 and a not in sub_.index)
check("Cohort retention matrix", ok)

if "--show" in sys.argv:
    for n in queries:
        if n != "setup":
            print(f"\n== {n} ==\n{q(n).to_string(index=False)}")
print(f"\n{sum(checks)}/{len(checks)} checks match the pandas results")
sys.exit(0 if all(checks) else 1)
