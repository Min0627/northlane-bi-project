"""Generate the synthetic dataset for the Northlane Home BI project.

Northlane Home is a fictional Malaysian retailer. All data is simulated.
Run: python generate_data.py   ->  writes ./data/*.csv and northlane.db
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
OUT = Path(__file__).parent / "data"
OUT.mkdir(exist_ok=True)

MONTHS = pd.period_range("2024-01", "2025-12", freq="M")
SITES = ["Selangor", "Johor", "Pulau Pinang", "Sabah"]
SITE_SHARE = [0.38, 0.27, 0.22, 0.13]
CRISIS_SITE = "Johor"
TEAM = {"Selangor": 80, "Johor": 60, "Pulau Pinang": 50, "Sabah": 35}
PROMISE_DAYS = {"Selangor": 4, "Johor": 4, "Pulau Pinang": 4, "Sabah": 7}
SHIP_FACTOR = {"Selangor": 1.0, "Johor": 1.0, "Pulau Pinang": 1.0, "Sabah": 1.7}
# Customer states served by each site, with rough order weights.
# Names follow OpenDOSM spelling so the real data joins directly.
STATES = {
    "Selangor": {"Selangor": .5, "W.P. Kuala Lumpur": .27, "W.P. Putrajaya": .03,
                 "Negeri Sembilan": .1, "Pahang": .1},
    "Johor": {"Johor": .8, "Melaka": .2},
    "Pulau Pinang": {"Pulau Pinang": .4, "Perak": .24, "Kedah": .18, "Perlis": .03,
                     "Kelantan": .08, "Terengganu": .07},
    "Sabah": {"Sabah": .52, "Sarawak": .45, "W.P. Labuan": .03},
}

# ---------- daily demand: festive and online sale peaks ----------
days = pd.date_range("2024-01-01", "2025-12-31")
demand = pd.Series(1.0, index=days)
demand[days.dayofweek >= 5] *= 1.15
for raya in ["2024-04-10", "2025-03-31"]:          # Hari Raya Aidilfitri
    d = pd.Timestamp(raya)
    demand[d - pd.Timedelta(days=28):d - pd.Timedelta(days=3)] *= 1.6
    demand[d - pd.Timedelta(days=2):d + pd.Timedelta(days=4)] *= .45
for cny in ["2024-02-10", "2025-01-29"]:           # Chinese New Year
    d = pd.Timestamp(cny)
    demand[d - pd.Timedelta(days=21):d - pd.Timedelta(days=3)] *= 1.35
    demand[d - pd.Timedelta(days=2):d + pd.Timedelta(days=3)] *= .55
for y in (2024, 2025):                             # double-digit sale days
    for md, lift in [("09-09", 1.8), ("10-10", 1.8), ("11-11", 3.2), ("12-12", 2.8)]:
        d = pd.Timestamp(f"{y}-{md}")
        demand[d:d + pd.Timedelta(days=1)] *= lift

# ---------- suppliers and products ----------
suppliers = pd.DataFrame({
    "supplier_id": range(1, 11),
    "supplier_name": [f"Supplier {c}" for c in "ABCDEFGHIJ"],
    "agreed_lead_days": rng.integers(14, 36, 10),
})
CATS = {  # category: (min cost, max cost, markup, supplier ids)
    "Furniture": (150, 700, 1.75, [1, 2]),
    "Kitchen": (18, 160, 1.9, [3, 4, 5]),
    "Decor": (12, 100, 2.2, [6, 7]),
    "Bedding": (30, 190, 2.0, [8, 9]),
    "Storage": (14, 120, 1.8, [10]),
}
rows = []
for cat, (lo, hi, markup, sup) in CATS.items():
    for i in range(12):
        cost = round(rng.uniform(lo, hi), 2)
        rows.append((len(rows) + 1, f"{cat} item {i + 1:02d}", cat,
                     int(rng.choice(sup)), cost,
                     round(cost * markup * rng.uniform(0.95, 1.05), 2)))
products = pd.DataFrame(rows, columns=[
    "product_id", "product_name", "category", "supplier_id", "unit_cost", "list_price"])

# ---------- customers ----------
n_cust = 6000
customers = pd.DataFrame({
    "customer_id": range(1, n_cust + 1),
    "site": rng.choice(SITES, n_cust, p=SITE_SHARE),
    "segment": rng.choice(["Consumer", "Small business", "Trade"], n_cust, p=[.7, .2, .1]),
    "signup_date": pd.Timestamp("2022-01-01")
    + pd.to_timedelta(rng.integers(0, 730, n_cust), unit="D"),
})

customers.insert(1, "state", [
    rng.choice(list(STATES[s]), p=list(STATES[s].values())) for s in customers.site])

# ---------- warehouse employees: attrition jumps at Johor from March 2025 ----------
emps, active = [], {s: [] for s in SITES}


def hire(site, date):
    emps.append({"employee_id": len(emps) + 1, "site": site,
                 "role": rng.choice(["Picker", "Packer", "Dispatcher", "Team lead"],
                                    p=[.5, .28, .14, .08]),
                 "shift": rng.choice(["Day", "Night"], p=[.65, .35]),
                 "hire_date": date, "exit_date": pd.NaT, "exit_reason": None})
    active[site].append(len(emps) - 1)


for s in SITES:
    for _ in range(TEAM[s]):
        hire(s, pd.Timestamp("2023-12-31") - pd.Timedelta(days=int(rng.integers(5, 1500))))

headcount = {}
for m in MONTHS:
    for s in SITES:
        crisis = s == CRISIS_SITE and m >= pd.Period("2025-03")
        for idx in list(active[s]):
            rate = 0.075 if crisis else 0.02
            if crisis and emps[idx]["shift"] == "Night":
                rate *= 1.5
            if rng.random() < rate:
                emps[idx]["exit_date"] = m.start_time + pd.Timedelta(
                    days=int(rng.integers(0, m.days_in_month)))
                emps[idx]["exit_reason"] = rng.choice(
                    ["Workload", "Pay", "Career move", "Personal"],
                    p=[.45, .3, .15, .1] if crisis else [.15, .25, .35, .25])
                active[s].remove(idx)
        gap = round(TEAM[s] * (1 if m.year == 2024 else 1.1)) - len(active[s])
        for _ in range(min(max(gap, 0), 2 if crisis else 6)):
            hire(s, m.start_time + pd.Timedelta(days=int(rng.integers(0, m.days_in_month))))
        headcount[(s, m)] = len(active[s])
employees = pd.DataFrame(emps)
pay = {"Picker": 2000, "Packer": 1950, "Dispatcher": 2400, "Team lead": 3300}  # RM
employees["monthly_salary"] = (employees["role"].map(pay)
                               * rng.uniform(.94, 1.08, len(employees))).round(0)

# ---------- purchase orders: Supplier A slips in 2025 ----------
po = []
for m in MONTHS:
    for p in products.itertuples():
        lead = int(suppliers.agreed_lead_days[p.supplier_id - 1])
        ordered = m.start_time + pd.Timedelta(days=int(rng.integers(0, 27)))
        slip = rng.normal(13, 5) if (p.supplier_id == 1 and m.year == 2025) else rng.normal(0.5, 2.5)
        expected = ordered + pd.Timedelta(days=lead)
        po.append((len(po) + 1, p.product_id, p.supplier_id, ordered, expected,
                   expected + pd.Timedelta(days=int(round(slip))),
                   int(rng.integers(60, 200)), p.unit_cost))
purchase_orders = pd.DataFrame(po, columns=[
    "po_id", "product_id", "supplier_id", "order_date", "expected_date",
    "received_date", "quantity", "unit_cost"])

# ---------- orders, lines, returns ----------
by_site = {s: customers.loc[customers.site == s, "customer_id"].to_numpy() for s in SITES}
popularity = rng.uniform(.5, 1.5, len(products))
popularity /= popularity.sum()
P = products.to_dict("records")

orders, lines, returns = [], [], []
for m in MONTHS:
    base = 46 if m.year == 2024 else 52.5          # average orders per day
    month_days = days[days.to_period("M") == m]
    w = demand[month_days].to_numpy()
    for s, share in zip(SITES, SITE_SHARE):
        n = rng.poisson(base * share * w.sum())
        needed = TEAM[s] * (1 if m.year == 2024 else 1.1)
        shortfall = max(0, 1 - headcount[(s, m)] / needed)
        for _ in range(n):
            oid = len(orders) + 1
            date = month_days[rng.choice(len(w), p=w / w.sum())]
            picks = rng.choice(len(P), size=rng.choice([1, 2, 3, 4], p=[.4, .33, .18, .09]),
                               replace=False, p=popularity)
            slipped = m.year == 2025 and any(P[i]["supplier_id"] == 1 for i in picks)
            late = rng.random() < min(.85, .07 + 1.3 * shortfall + (.12 if slipped else 0))
            express = rng.random() < (.42 if late else .04)
            promised = date + pd.Timedelta(days=PROMISE_DAYS[s])
            delivered = promised + pd.Timedelta(
                days=int(rng.integers(1, 9)) if late else -int(rng.integers(0, 4)))
            promo = m.year == 2025 and m.month >= 4
            value = 0
            for i in picks:
                p = P[i]
                qty = int(rng.choice([1, 2, 3], p=[.72, .2, .08]))
                disc = float(rng.choice([0, .05, .1, .15, .2, .25],
                             p=[.38, .14, .18, .14, .1, .06] if promo
                             else [.6, .16, .13, .07, .03, .01]))
                net = round(qty * p["list_price"] * (1 - disc), 2)
                value += net
                lid = len(lines) + 1
                lines.append((lid, oid, p["product_id"], qty, p["list_price"], disc,
                              net, p["unit_cost"]))
                if rng.random() < (.17 if late else .045):
                    returns.append((len(returns) + 1, lid,
                                    delivered + pd.Timedelta(days=int(rng.integers(1, 21))),
                                    rng.choice(["Arrived late", "Damaged", "Changed mind", "Wrong item"],
                                               p=[.5, .2, .18, .12] if late else [0, .25, .5, .25]),
                                    net))
            ship = round((8 + .035 * value) * SHIP_FACTOR[s] * (2.4 if express else 1), 2)
            orders.append((oid, int(rng.choice(by_site[s])), s, date, promised, delivered,
                           "Express" if express else "Standard", ship,
                           rng.choice(["Website", "App", "Marketplace"], p=[.5, .3, .2])))

orders = pd.DataFrame(orders, columns=[
    "order_id", "customer_id", "fulfilment_site", "order_date", "promised_date",
    "delivered_date", "shipping_method", "shipping_cost", "channel"])
lines = pd.DataFrame(lines, columns=[
    "order_line_id", "order_id", "product_id", "quantity", "list_price",
    "discount_pct", "net_amount", "unit_cost"])
returns = pd.DataFrame(returns, columns=[
    "return_id", "order_line_id", "return_date", "return_reason", "refund_amount"])

# ---------- finance budget: 2024 actual revenue by month and category, +10% ----------
j = lines.merge(orders[["order_id", "order_date"]]).merge(products[["product_id", "category"]])
j = j[j.order_date.dt.year == 2024]
budget = (j.groupby([j.order_date.dt.month.rename("m"), "category"]).net_amount.sum() * 1.10
          ).round(0).reset_index()
budget["month"] = pd.to_datetime("2025-" + budget.m.astype(str).str.zfill(2) + "-01")
budget = budget[["month", "category", "net_amount"]].rename(columns={"net_amount": "budget_revenue"})

# ---------- deliberate data quality problems to clean ----------
aliases = {"W.P. Kuala Lumpur": ["KL", "Kuala Lumpur"], "Pulau Pinang": ["Penang", "P. Pinang"],
           "Melaka": ["Malacca"], "Negeri Sembilan": ["N. Sembilan"], "Johor": ["Johore", "JOHOR"],
           "Selangor": ["selangor", " Selangor "], "Sabah": ["SABAH"], "Sarawak": ["sarawak "]}
messy = customers[customers.state.isin(aliases)].sample(frac=.12, random_state=1).index
customers.loc[messy, "state"] = [rng.choice(aliases[x]) for x in customers.loc[messy, "state"]]
customers = customers.drop(columns="site")
states = pd.DataFrame([(st, s) for s in SITES for st in STATES[s]],
                      columns=["state", "fulfilment_site"])
lines = pd.concat([lines, lines.sample(frac=.01, random_state=2)]).sort_values("order_line_id")
orders.loc[orders.sample(frac=.008, random_state=3).index, "delivered_date"] = pd.NaT

db = sqlite3.connect(Path(__file__).parent / "northlane.db")
for name, df in dict(states=states, suppliers=suppliers, products=products, customers=customers,
                     employees=employees, purchase_orders=purchase_orders, orders=orders,
                     order_lines=lines, returns=returns, budget=budget).items():
    df.to_csv(OUT / f"{name}.csv", index=False, date_format="%Y-%m-%d")
    pd.read_csv(OUT / f"{name}.csv").to_sql(name, db, index=False, if_exists="replace")
    print(f"{name:16}{len(df):>8,} rows")
db.commit()
db.close()
