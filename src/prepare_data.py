"""Clean the raw Sample - Superstore file into data/orders.csv.

Cleaning steps (the raw file has 9,994 order lines and no missing values):
  * decode as latin-1 (the file is not valid UTF-8) and strip stray non-breaking spaces
  * normalise mixed date separators ("11-08-2016" and "4/15/2017", both month-first) to ISO dates;
    month-first is confirmed because every ship date falls 0-7 days after its order date
  * rename columns to snake_case
"""
import pandas as pd

raw = pd.read_csv("data/raw/superstore_raw.csv", encoding="latin-1")
for c in ["Order_ID", "Customer_ID", "Segment", "Region", "State", "Category", "Sub_Category", "Product_Name"]:
    raw[c] = raw[c].str.replace("\xa0", " ").str.strip()

def to_date(s):
    return pd.to_datetime(s.str.replace("-", "/"), format="%m/%d/%Y")

df = pd.DataFrame({
    "order_id": raw.Order_ID, "order_date": to_date(raw.Order_Date).dt.date, "ship_date": to_date(raw.Ship_Date).dt.date,
    "customer_id": raw.Customer_ID, "segment": raw.Segment, "region": raw.Region, "state": raw.State,
    "category": raw.Category, "sub_category": raw.Sub_Category, "product_name": raw.Product_Name,
    "sales": raw.Sales, "quantity": raw.Quantity, "discount": raw.Discount, "profit": raw.Profit,
})
assert (pd.to_datetime(df.ship_date) >= pd.to_datetime(df.order_date)).all(), "ship date before order date"
df = df.sort_values(["order_date", "order_id"]).reset_index(drop=True)
df.to_csv("data/orders.csv", index=False)
print(f"{len(df):,} lines | {df.order_id.nunique():,} orders | {df.customer_id.nunique()} customers | "
      f"{df.order_date.min()} to {df.order_date.max()} | sales ${df.sales.sum():,.0f} | profit ${df.profit.sum():,.0f}")
