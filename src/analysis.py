"""Analyse orders.csv and write the aggregates the dashboard displays to data/metrics.json."""
import json
import pandas as pd

df = pd.read_csv("data/orders.csv", parse_dates=["order_date"])
df["revenue"] = df.units * df.unit_price * (1 - df.discount)
df["cost"] = df.units * df.unit_cost
df["profit"] = df.revenue - df.cost
df["gross_sales"] = df.units * df.unit_price
df["month"] = df.order_date.dt.to_period("M").astype(str)
df["year"] = df.order_date.dt.year


def r(x, n=0):
    return round(float(x), n)


def kpis(d):
    return dict(revenue=r(d.revenue.sum()), profit=r(d.profit.sum()), orders=int(d.order_id.nunique()),
                customers=int(d.customer_id.nunique()), aov=r(d.revenue.sum() / d.order_id.nunique(), 2),
                margin=r(d.profit.sum() / d.revenue.sum() * 100, 1))


out = {"kpi": {str(y): kpis(g) for y, g in df.groupby("year")}}

# Monthly trend
m = df.groupby("month").agg(revenue=("revenue", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique")).reset_index()
out["monthly"] = [dict(month=x.month, revenue=r(x.revenue), profit=r(x.profit), orders=int(x.orders)) for x in m.itertuples()]


def seg(col):
    g = df.groupby(col).agg(revenue=("revenue", "sum"), profit=("profit", "sum"), gross=("gross_sales", "sum"),
                            orders=("order_id", "nunique"), customers=("customer_id", "nunique")).reset_index()
    g["margin"] = g.profit / g.revenue * 100
    g["discount_pct"] = (1 - g.revenue / g.gross) * 100
    return [dict(name=x[col] if isinstance(x, dict) else getattr(x, col), revenue=r(x.revenue), profit=r(x.profit),
                 margin=r(x.margin, 1), discount=r(x.discount_pct, 1), orders=int(x.orders))
            for x in g.sort_values("revenue", ascending=False).itertuples()]


out["category"], out["channel"] = seg("category"), seg("channel")

# Region YoY
reg = df.pivot_table(index="region", columns="year", values="revenue", aggfunc="sum")
out["region"] = [dict(name=i, y2024=r(row[2024]), y2025=r(row[2025]), yoy=r((row[2025] / row[2024] - 1) * 100, 1))
                 for i, row in reg.iterrows()]

# Customer concentration (Pareto)
cust = df.groupby("customer_id").revenue.sum().sort_values(ascending=False)
cum = cust.cumsum() / cust.sum()
n = len(cust)
out["pareto"] = [dict(pct_customers=p, pct_revenue=r(cum.iloc[int(n * p / 100) - 1] * 100, 1)) for p in range(5, 101, 5)]
out["top20_share"] = r(cum.iloc[int(n * .2) - 1] * 100, 1)

# Repeat rate and retention by channel
oc = df.groupby(["channel", "customer_id"]).order_id.nunique().reset_index()
rep = oc.groupby("channel").apply(lambda g: (g.order_id > 1).mean() * 100, include_groups=False)
out["repeat"] = {k: r(v, 1) for k, v in rep.items()}
out["repeat_overall"] = r((df.groupby("customer_id").order_id.nunique() > 1).mean() * 100, 1)

# Discount band vs margin
df["band"] = pd.cut(df.discount, [-.01, .05, .10, .20, .40], labels=["0–5%", "5–10%", "10–20%", "20%+"])
b = df.groupby("band", observed=True).agg(revenue=("revenue", "sum"), profit=("profit", "sum"), lines=("order_id", "count"))
out["discount_bands"] = [dict(band=str(i), margin=r(x.profit / x.revenue * 100, 1), share=r(x.revenue / df.revenue.sum() * 100, 1))
                         for i, x in b.iterrows()]

# Q4 vs rest share
q4 = df[df.order_date.dt.month >= 10].revenue.sum() / df.revenue.sum() * 100
out["q4_share"] = r(q4, 1)

# Category margin in Nov-Dec vs rest
hol = df.order_date.dt.month >= 11
cm = lambda d: (d.profit.sum() / d.revenue.sum() * 100)
out["holiday_margin"] = {c: dict(holiday=r(cm(g[hol.loc[g.index]]), 1), rest=r(cm(g[~hol.loc[g.index]]), 1))
                         for c, g in df.groupby("category")}

# Cohort retention: quarterly acquisition cohorts, % of cohort active in each later quarter
df["q"] = df.order_date.dt.to_period("Q")
first = df.groupby("customer_id").q.min().rename("cohort")
cq = df.join(first, on="customer_id")
cq["age"] = (cq.q - cq.cohort).apply(lambda x: x.n)
size = cq.groupby("cohort").customer_id.nunique()
act = cq.groupby(["cohort", "age"]).customer_id.nunique().unstack()
last_q = df.q.max()
cohorts = []
for c in act.index:
    max_age = (last_q - c).n
    cohorts.append(dict(cohort=str(c), size=int(size[c]),
                        ret=[r(act.loc[c, a] / size[c] * 100, 1) if a in act.columns and a <= max_age and not pd.isna(act.loc[c, a]) else (0.0 if a <= max_age else None) for a in range(8)]))
out["cohorts"] = cohorts
# average retention by age, weighted by cohort size, only cohorts old enough
avg = []
for a in range(8):
    cs = [x for x in cohorts if x["ret"][a] is not None]
    avg.append(r(sum(x["ret"][a] * x["size"] for x in cs) / sum(x["size"] for x in cs), 1))
out["cohort_avg"] = avg

# Sized opportunities (simple, transparent what-ifs)
eq = df[(df.category == "Equipment") & hol]
eq_gap = (out["holiday_margin"]["Equipment"]["rest"] - out["holiday_margin"]["Equipment"]["holiday"]) / 100
ps = df[df.channel == "Paid Social"]
ps_gap = (out["channel"][0]["margin"] - [c for c in out["channel"] if c["name"] == "Paid Social"][0]["margin"]) / 100
west_loss = reg.loc["West", 2024] - reg.loc["West", 2025]
out["opportunities"] = dict(
    equipment_holiday_revenue=r(eq.revenue.sum()), equipment_profit_uplift=r(eq.revenue.sum() * eq_gap),
    paid_social_revenue=r(ps.revenue.sum()), paid_social_profit_uplift=r(ps.revenue.sum() * ps_gap * 0.5),
    west_revenue_lost=r(west_loss), west_profit_at_risk=r(west_loss * out["kpi"]["2025"]["margin"] / 100))

json.dump(out, open("data/metrics.json", "w"), indent=1)
print(json.dumps({k: out[k] for k in ["kpi", "top20_share", "repeat", "repeat_overall", "q4_share", "region", "channel", "category", "discount_bands", "holiday_margin"]}, indent=1))
