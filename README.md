# Sales up, profit down: a BI investigation

Northlane Home sells furniture and homeware across Malaysia from four fulfilment sites: Selangor, Johor, Pulau Pinang and Sabah. In 2025 its net sales grew, but contribution profit fell. This project finds out why and recommends what to fix first.

**The company is fictional and its data is simulated** (`generate_data.py`, fixed random seed). Market figures are real official statistics from OpenDOSM.

Any link between the simulated company and the real statistics comes from how the simulation was built. It is not evidence about real Malaysian businesses. Trends within the OpenDOSM data are real.

## Business questions

1. **Finance:** Where did the profit go between 2024 and 2025?
2. **Sales:** Did deeper discounts bring in enough extra sales to pay for themselves?
3. **Operations:** Which sites and suppliers cause late deliveries, and what do they cost?
4. **People:** Is staff turnover linked to late deliveries?
5. **Market:** Did the company grow faster than Malaysian retail, and how much of that is price inflation?
6. **Decision:** Which fix should management fund first?

## Company data (simulated)

| Table | One row per | Joins to |
|---|---|---|
| orders | order | customers |
| states | state, with the site that serves it | customers, OpenDOSM tables |
| order_lines | product on an order | orders, products |
| returns | returned order line | order_lines |
| products | product | suppliers |
| suppliers | supplier | |
| purchase_orders | purchase order | products, suppliers |
| customers | customer | |
| employees | warehouse employee | orders, by site and month |
| budget | month and category (2025) | products, by category |

`northlane.db` holds the same raw tables, ready to copy into PostgreSQL.

## Market data (real)

Run `load_opendosm.py` with internet access to add these tables to `northlane.db`.

| Table | OpenDOSM dataset | Detail |
|---|---|---|
| dosm_retail | [iowrt_3d](https://open.dosm.gov.my/data-catalogue/iowrt_3d) | Monthly, national, by MSIC group |
| dosm_cpi_state | [cpi_state](https://open.dosm.gov.my/data-catalogue/cpi_state) | Monthly, by state |
| dosm_ppi | [ppi](https://open.dosm.gov.my/data-catalogue/ppi) | Monthly, national |
| dosm_labour_state | [lfs_qtr_state](https://open.dosm.gov.my/data-catalogue/lfs_qtr_state) | Quarterly, by state |
| dosm_wages_state | [formal_wages_state](https://open.dosm.gov.my/data-catalogue/formal_wages_state) | Monthly, by state of employer |

Source: Department of Statistics Malaysia (OpenDOSM), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The loader keeps data from 2023 onwards and renames `index` to `index_value` and `group` to `msic_group`.

## Data quality problems to clean

- `order_lines` contains exact duplicate rows
- `customers.state` mixes spellings, such as KL, Penang and Malacca
- Some `orders.delivered_date` values are missing

Cleaning results from `02_clean_data.sql`:

| Problem | Rows | Decision |
|---|---|---|
| State spelled differently | 584 customers | Mapped to the official OpenDOSM name |
| Duplicate order lines | 793 | Kept one copy; the extra rows overstated net sales by RM271K |
| No delivery date | 324 orders | Kept in sales, left out of late-delivery rates |

## How to run

The analysis SQL is written for PostgreSQL. `northlane.db` (SQLite) is only used to carry the raw tables.

1. Run `pip install pandas sqlalchemy psycopg2-binary`.
2. Optional: run `python load_opendosm.py` to add the real market data to `northlane.db`.
3. Run `python load_postgres.py` to create the `northlane` database in PostgreSQL.
4. Run `01_profit_headline.sql` to see the problem: sales up, profit down.
5. Run `02_clean_data.sql` to create the `clean_*` views. All nine checks should say PASS.
6. Run `03_profit_bridge.sql` to split the profit change into its causes.
7. Run `04_order_report.sql` to create `order_report`, one row per order, for Power BI.

## Findings so far

| Step | RM |
|---|---|
| 2024 profit | 4,285,487 |
| Gain from selling more | +605,565 |
| Lost to deeper discounts | -462,051 |
| Lost to more refunds | -172,712 |
| Change in shipping cost | -16,784 |
| Change in product cost | -4,769 |
| 2025 profit | 4,234,735 |

Each loss is the amount by which that cost grew faster than full-price sales. Some of the extra sales may have come from the discounts, so the discount figure is not proof that they failed. Steps may differ from the total by RM1 because of rounding.

## Definitions

- **Contribution** = net sales - refunds - product cost - shipping. It excludes payroll and overheads.
- **Refunds** count in the year of the original order.
- **Returned goods** are treated as written off.
- **Late** = delivered after the promised date. Orders with no delivery date are excluded.
- Amounts are in ringgit (RM). Taxes such as SST are not modelled.
- Demand peaks before Hari Raya and Chinese New Year and on double-digit sale days. Raya fell on 10 April 2024 and 31 March 2025, so compare March and April together.
