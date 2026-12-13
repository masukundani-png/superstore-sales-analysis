# Superstore Sales & Profitability Analysis

A business-analysis case study on four years of orders from the public **Sample – Superstore** dataset
(a fictional US office-supplies retailer): where does it make money, and where does profit leak?

**Live report:** https://masukundani-png.github.io/brightleaf-sales-analysis/ (or open `index.html`)

## Key findings
- Revenue grew 20% in 2017 to $733k, but the profit margin is only ~12.7% (12.5% over four years).
- **Discounting is the biggest leak.** The 14% of order lines discounted by more than 20% lost about **$135k** in total (a −37% margin), against $286k total profit.
- **Furniture** earns a 2.5% margin against ~17% for the other categories. **Tables** (−8.6%), Bookcases and Supplies lose money outright.
- **Central** has the lowest margin (7.9%) and flat revenue while other regions grew 18–33%.
- Customers are loyal (~75% order again the next year) but **new customers collapsed**: 136 (2015) → 51 (2016) → 11 (2017).

## Data
`data/raw/superstore_raw.csv` is the original file (9,994 order lines, 5,009 orders, 793 customers, 2014–2017).
It is a widely used public sample dataset for a fictional retailer, not live company data. This copy came from a
public GitHub repository and its totals match the published figures ($2.30M sales, $286k profit).
`src/prepare_data.py` documents the cleaning (non-UTF-8 encoding, mixed month-first date formats) and writes `data/orders.csv`.

## Reproduce
```bash
pip install pandas numpy
python src/prepare_data.py    # data/raw/superstore_raw.csv -> data/orders.csv
python src/analysis.py        # -> data/metrics.json
python src/build.py           # -> index.html
python sql/run_sql.py         # runs the SQL queries and checks them against the pandas results
```

## SQL version
`sql/queries.sql` has the same analysis as 12 standalone SQL queries (SQLite dialect): KPIs, monthly trend,
category / sub-category / segment / region margins, discount bands, customer concentration and cohort
retention (CTEs and window functions). `python sql/run_sql.py` executes them on `data/orders.csv` and verifies
every result matches the pandas output (add `--show` to print the tables).

## Notes
Revenue is `Sales` (already net of discount); profit is as supplied. Recommendations are simple what-ifs on
historical data that ignore lost volume, not forecasts. The 2014 customer cohort includes every customer already
active when the data begins.
