# Brightleaf Coffee Co. — Sales & Profitability Analysis

A business-analysis case study on two years of (synthetic) e-commerce orders: where does a growing
online retailer make money, and where does margin leak?

**Open `index.html`** for the interactive report.

## Key findings
- Revenue grew ~29% YoY, but **Equipment** (#1 by revenue) earns only ~24% margin vs ~49% for Subscriptions.
- **Holiday discounting** cuts Equipment margin from ~25% to ~15%.
- **Paid Social** has the lowest margin (~32%) and repeat rate (~41%) of any channel.
- **West** is the only shrinking region (−15% YoY).
- **Retention:** only ~39% of new customers reorder the next quarter, ~9% a year on; early-cohort return rates are slipping.
- The top 20% of customers drive ~50% of revenue.

## Reproduce
```bash
pip install pandas numpy
python src/generate_data.py   # -> data/orders.csv
python src/analysis.py        # -> data/metrics.json
python src/build.py           # -> index.html
python sql/run_sql.py         # runs the SQL queries and checks them against the pandas results
```

## SQL version
`sql/queries.sql` has the same analysis as 10 standalone SQL queries (SQLite dialect): KPIs, monthly trend,
category and channel margin, discount bands, holiday margin, regional growth, customer concentration and
cohort retention (CTEs and window functions). Run `python sql/run_sql.py` to execute them on
`data/orders.csv` and verify every result matches the pandas output (add `--show` to print the tables).

## Notes
The dataset is synthetic (fixed seed) with realistic patterns built in; no real company data is used.
Profit is gross profit (revenue − product cost). Recommendations are simple what-ifs, not forecasts.
