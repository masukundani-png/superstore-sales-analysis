"""Generate a synthetic order dataset for the fictional retailer "Brightleaf Coffee Co."

Seeded so results are reproducible. The data contains deliberate, realistic patterns
(seasonality, a discount-driven margin problem, a weak acquisition channel, a
declining region, customer concentration) for the analysis to uncover.
"""
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)

START, END = "2024-01-01", "2025-12-31"
days = pd.date_range(START, END, freq="D")

REGIONS = {"North": 0.30, "South": 0.25, "East": 0.28, "West": 0.17}
CHANNELS = {  # share of orders, repeat propensity, avg discount
    "Organic Search": (0.28, 0.45, 0.04),
    "Email": (0.22, 0.60, 0.06),
    "Paid Social": (0.30, 0.18, 0.16),
    "Marketplace": (0.12, 0.25, 0.10),
    "Referral": (0.08, 0.50, 0.05),
}
# category: (products with (name, price, cost ratio), popularity)
CATALOG = {
    "Whole Bean": ([("Ethiopia Light", 16, .52), ("Colombia Medium", 15, .50), ("Sumatra Dark", 15, .49)], 0.38),
    "Ground & Pods": ([("House Blend Pods x24", 21, .60), ("Espresso Ground", 14, .55)], 0.27),
    "Equipment": ([("Pour-Over Kit", 48, .66), ("Burr Grinder", 89, .70), ("Gooseneck Kettle", 62, .68)], 0.15),
    "Subscriptions": ([("Monthly Box", 28, .48), ("Quarterly Box", 74, .47)], 0.12),
    "Merch & Gifts": ([("Ceramic Mug", 18, .45), ("Gift Hamper", 55, .58)], 0.08),
}

# Seasonality: Q4 peak, summer dip
season = {1: .95, 2: .90, 3: .95, 4: 1.0, 5: 1.0, 6: .88, 7: .85, 8: .88, 9: 1.0, 10: 1.12, 11: 1.35, 12: 1.45}

rows, oid = [], 100000
n_customers = 4200
cust_region = rng.choice(list(REGIONS), n_customers, p=list(REGIONS.values()))
cust_channel = rng.choice(list(CHANNELS), n_customers, p=[v[0] for v in CHANNELS.values()])
# heavy-tailed customer activity => customer concentration
activity = rng.pareto(1.6, n_customers) + 0.3
cust_start = rng.choice(len(days), n_customers, p=np.array([season[d.month] for d in days]) / sum(season[d.month] for d in days))

for ci in range(n_customers):
    ch = cust_channel[ci]
    repeat_p = CHANNELS[ch][1]
    n_orders = 1 + rng.poisson(repeat_p * activity[ci] * 3.2)
    d0 = cust_start[ci]
    for k in range(n_orders):
        di = d0 + int(sum(rng.exponential(60, k)) if k else 0)
        if di >= len(days):
            break
        day = days[di]
        # West region declines through 2025
        if cust_region[ci] == "West" and day.year == 2025 and rng.random() < 0.18 + 0.02 * day.month:
            continue
        # seasonality thinning
        if rng.random() > season[day.month] / 1.45 + 0.35:
            continue
        cat = rng.choice(list(CATALOG), p=[v[1] for v in CATALOG.values()])
        name, price, cr = CATALOG[cat][0][rng.integers(len(CATALOG[cat][0]))]
        units = 1 + int(rng.random() < 0.35) + int(rng.random() < 0.1)
        if cat == "Equipment":
            units = 1
        disc = max(0.0, rng.normal(CHANNELS[ch][2], 0.03))
        # holiday promo pushes discounting up, esp. Equipment & Ground & Pods
        if day.month in (11, 12) and cat in ("Equipment", "Ground & Pods"):
            disc += rng.uniform(0.08, 0.16)
        disc = round(min(disc, 0.40), 2)
        oid += 1
        rows.append((oid, day.date(), f"C{ci:04d}", cust_region[ci], ch, cat, name, units, price,
                     disc, round(price * cr, 2)))

df = pd.DataFrame(rows, columns=["order_id", "order_date", "customer_id", "region", "channel", "category",
                                 "product", "units", "unit_price", "discount", "unit_cost"])
df = df.sort_values("order_date").reset_index(drop=True)
df.to_csv("data/orders.csv", index=False)
print(f"{len(df):,} order lines | {df.customer_id.nunique():,} customers | {df.order_date.min()} -> {df.order_date.max()}")
