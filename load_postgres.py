"""Copy the project tables from northlane.db into PostgreSQL.

    pip install pandas sqlalchemy psycopg2-binary
    python load_postgres.py

It asks for your PostgreSQL password, creates a database called 'northlane'
if there isn't one, and fills it. Your password is not saved anywhere.
Running it again replaces the project tables, so run 02_clean_data.sql afterwards.
"""
import sqlite3
from getpass import getpass
from pathlib import Path

import pandas as pd
from sqlalchemy import Date, Numeric, create_engine, text
from sqlalchemy.engine import URL

DB_NAME = "northlane"
SOURCE = Path(__file__).parent / "northlane.db"
if not SOURCE.exists():
    raise SystemExit(f"Cannot find {SOURCE}. Keep this script beside northlane.db.")

print("Press Enter to accept the value in [brackets].")
host = input("Host [localhost]: ").strip() or "localhost"
port = int(input("Port [5432]: ").strip() or 5432)
user = input("User [postgres]: ").strip() or "postgres"
password = getpass("Password (nothing shows while you type): ")


def engine(database, **options):
    return create_engine(URL.create("postgresql+psycopg2", user, password, host, port, database),
                         **options)


# Step 1: create the database if it is missing
with engine("postgres", isolation_level="AUTOCOMMIT").connect() as con:
    found = con.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": DB_NAME})
    if not found.scalar():
        con.execute(text(f"CREATE DATABASE {DB_NAME}"))
        print(f"Created database '{DB_NAME}'")

# Step 2: copy each table, giving dates and money their proper types
source = sqlite3.connect(SOURCE)
tables = [r[0] for r in source.execute(
    "SELECT name FROM sqlite_master WHERE type = 'table' AND name <> 'state_alias' ORDER BY name")]
with engine(DB_NAME).begin() as con:      # all tables load, or none do
    for table in tables:
        df = pd.read_sql(f'SELECT * FROM "{table}"', source)
        types = {}
        for col in df.columns:
            if col in ("date", "month") or col.endswith("_date"):
                df[col] = pd.to_datetime(df[col]).dt.date
                types[col] = Date()
            elif df[col].dtype == "float64":
                types[col] = Numeric()    # exact decimals, important for money
        con.execute(text(f'DROP TABLE IF EXISTS "{table}" CASCADE'))
        df.to_sql(table, con, index=False, dtype=types, method="multi", chunksize=2000)
        print(f"loaded {table}: {len(df):,} rows")
source.close()
print(f"Done. Open the '{DB_NAME}' database in pgAdmin.")
