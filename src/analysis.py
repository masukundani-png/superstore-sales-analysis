"""Analyse data/orders.csv (cleaned Sample - Superstore) and write the aggregates the report shows to data/metrics.json.

Definitions: revenue = Sales (already net of discount); profit = Profit (as supplied);
margin = profit / revenue; discount % = 1 - revenue / list-price sales, where list-price sales = Sales / (1 - Discount).
"""
import json
import pandas as pd

df = pd.read_csv("data/orders.csv", parse_dates=["order_date"])
df["yr"] = df.order_date.dt.year
df["mth"] = df.order_date.dt.month
df["list_sales"] = df.sales / (1 - df.discount)
LAST, PREV = int(df.yr.max()), int(df.yr.max()) - 1


def r(x, n=0):
    return round(float(x), n)


def kpis(d):
    return dict(revenue=r(d.sales.sum()), profit=r(d.profit.sum()), orders=int(d.order_id.nunique()),
                customers=int(d.customer_id.nunique()), aov=r(d.sales.sum() / d.order_id.nunique(), 2),
                margin=r(d.profit.sum() / d.sales.sum() * 100, 1))


out = {"years": [int(y) for y in sorted(df.yr.unique())], "kpi": {str(y): kpis(g) for y, g in df.groupby("yr")}, "kpi_all": kpis(df)}

# Monthly trend
df["month"] = df.order_date.dt.to_period("M").astype(str)
m = df.groupby("month").agg(revenue=("sales", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique")).reset_index()
out["monthly"] = [dict(month=x.month, revenue=r(x.revenue), profit=r(x.profit), orders=int(x.orders)) for x in m.itertuples()]
out["q4_share"] = r(df[df.mth >= 10].sales.sum() / df.sales.sum() * 100, 1)


def seg(col, key="name"):
    g = df.groupby(col).agg(revenue=("sales", "sum"), profit=("profit", "sum"), list_sales=("list_sales", "sum"),
                            lines=("sales", "size")).reset_index()
    g["margin"] = g.profit / g.revenue * 100
    g["discount"] = (1 - g.revenue / g.list_sales) * 100
    g = g.sort_values("revenue", ascending=False)
    return [{key: getattr(x, col), "revenue": r(x.revenue), "profit": r(x.profit), "margin": r(x.margin, 1),
             "discount": r(x.discount, 1), "lines": int(x.lines)} for x in g.itertuples()]


out["category"] = seg("category")
sub = seg("sub_category")
out["subcategory"] = sorted(sub, key=lambda x: x["margin"])
out["segment"] = seg("segment")

# Region: margin and growth
reg = df.pivot_table(index="region", columns="yr", values="sales", aggfunc="sum")
rm = {x["name"]: x for x in seg("region")}
out["region"] = [dict(name=i, revenue=rm[i]["revenue"], profit=rm[i]["profit"], margin=rm[i]["margin"], discount=rm[i]["discount"],
                      yoy=r((row[LAST] / row[PREV] - 1) * 100, 1)) for i, row in reg.iterrows()]
out["region"].sort(key=lambda x: -x["revenue"])

# Discount bands
bins = [-.01, 0, .10, .20, .40, 1]
labels = ["None", "1–10%", "11–20%", "21–40%", "Over 40%"]
df["band"] = pd.cut(df.discount, bins, labels=labels)
b = df.groupby("band", observed=True).agg(revenue=("sales", "sum"), profit=("profit", "sum"), lines=("sales", "size"))
out["discount_bands"] = [dict(band=str(i), margin=r(x.profit / x.revenue * 100, 1), profit=r(x.profit), lines=int(x.lines),
                              share=r(x.revenue / df.sales.sum() * 100, 1)) for i, x in b.iterrows()]
over20 = df[df.discount > .20]
out["over20"] = dict(lines=int(len(over20)), line_share=r(len(over20) / len(df) * 100, 1), revenue=r(over20.sales.sum()),
                     profit=r(over20.profit.sum()), margin=r(over20.profit.sum() / over20.sales.sum() * 100, 1))
out["loss_lines"] = dict(share=r((df.profit < 0).mean() * 100, 1), profit=r(df[df.profit < 0].profit.sum()))

# Customer concentration
cust = df.groupby("customer_id").sales.sum().sort_values(ascending=False)
cum = cust.cumsum() / cust.sum()
n = len(cust)
out["pareto"] = [dict(pct_customers=p, pct_revenue=r(cum.iloc[int(n * p / 100) - 1] * 100, 1)) for p in range(5, 101, 5)]
out["top20_share"] = r(cum.iloc[int(n * .2) - 1] * 100, 1)
opc = df.groupby("customer_id").order_id.nunique()
out["orders_per_customer"] = r(opc.mean(), 1)
out["repeat_overall"] = r((opc > 1).mean() * 100, 1)

# Cohort retention: annual acquisition cohorts; % of each cohort that ordered in each later year
first = df.groupby("customer_id").yr.min().rename("cohort")
cy = df.join(first, on="customer_id")
cy["age"] = cy.yr - cy.cohort
size = cy.groupby("cohort").customer_id.nunique()
act = cy.groupby(["cohort", "age"]).customer_id.nunique().unstack()
cohorts = []
for c in act.index:
    ret = []
    for a in range(len(out["years"])):
        if c + a > LAST:
            ret.append(None)
        else:
            v = act.loc[c, a] if a in act.columns else float("nan")
            ret.append(0.0 if pd.isna(v) else r(v / size[c] * 100, 1))
    cohorts.append(dict(cohort=str(int(c)), size=int(size[c]), ret=ret))
out["cohorts"] = cohorts
out["cohort_avg"] = [r(sum(c["ret"][a] * c["size"] for c in cohorts if c["ret"][a] is not None) /
                       sum(c["size"] for c in cohorts if c["ret"][a] is not None), 1) for a in range(len(out["years"]))]

# Sized opportunities: simple, transparent what-ifs on historical data
low = [x for x in sub if x["profit"] < 0]
central = next(x for x in out["region"] if x["name"] == "Central")
rest = df[df.region != "Central"]
rest_margin = rest.profit.sum() / rest.sales.sum() * 100
out["opportunities"] = dict(
    over20_loss=-out["over20"]["profit"],
    loss_subcats=[dict(name=x["name"], profit=x["profit"], margin=x["margin"]) for x in low],
    loss_subcat_total=-sum(x["profit"] for x in low),
    central_revenue=central["revenue"], central_margin=central["margin"], rest_margin=r(rest_margin, 1),
    central_uplift=r(central["revenue"] * (rest_margin - central["margin"]) / 100 * 0.5),
    total_profit=out["kpi_all"]["profit"])

json.dump(out, open("data/metrics.json", "w"), indent=1)
print("wrote data/metrics.json")
