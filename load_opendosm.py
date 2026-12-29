"""Load real Malaysian statistics from OpenDOSM into northlane.db.

Run on a computer with internet access:
    pip install pandas
    python load_opendosm.py

If a download fails, save the CSV from its page into an 'opendosm' folder
beside this script (keep the file name) and run again.
Source: Department of Statistics Malaysia (OpenDOSM), licensed CC BY 4.0.
"""
import sqlite3
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
BASE = "https://storage.dosm.gov.my/"
FILES = {  # table: (path, columns we rely on)
    "dosm_retail": ("iowrt/iowrt_3d.csv", ["series", "date", "group", "sales", "volume"]),
    "dosm_cpi_state": ("cpi/cpi_2d_state.csv", ["state", "date", "division", "index"]),
    "dosm_ppi": ("ppi/ppi.csv", ["series", "date", "index", "index_sa"]),
    "dosm_labour_state": ("labour/lfs_qtr_state.csv", ["date", "state", "lf", "u_rate", "p_rate"]),
    "dosm_wages_state": ("labour/formal_wages_state.csv", ["date", "state", "employees", "wages_median"]),
}

failed = []
with sqlite3.connect(HERE / "northlane.db") as db:
    names = set(pd.read_sql("SELECT state FROM states", db).state)
    for table, (path, needed) in FILES.items():
        local = HERE / "opendosm" / Path(path).name
        try:
            df = pd.read_csv(local if local.exists() else BASE + path,
                             dtype={"group": str, "division": str})
            missing = set(needed) - set(df.columns)
            if missing:
                raise ValueError(f"missing columns {sorted(missing)}")
        except Exception as e:
            failed.append(table)
            print(f"FAILED  {table}: {e}")
            continue
        df = df[df["date"] >= "2023-01-01"]
        df = df.rename(columns={"index": "index_value", "group": "msic_group"})
        df.to_sql(table, db, index=False, if_exists="replace")
        print(f"loaded  {table}: {len(df):,} rows, {df['date'].min()} to {df['date'].max()}")
        if "state" in df:
            unmatched = names - set(df["state"])
            if unmatched:
                print(f"        states with no match: {sorted(unmatched)}")
print("Done." if not failed else f"Not loaded: {', '.join(failed)}")
