"""Load diabetic_data.csv into hospital.db (SQLite) as a cleaned 'encounters' table."""
import sqlite3
from pathlib import Path

import pandas as pd

CSV_PATH = Path(__file__).parent / "diabetic_data.csv"
DB_PATH = Path(__file__).parent / "hospital.db"
TABLE_NAME = "encounters"


def load_data() -> pd.DataFrame:
    df = pd.read_csv(CSV_PATH, na_values=["?"], low_memory=False)
    df.columns = [c.strip() for c in df.columns]
    return df


def main() -> None:
    df = load_data()

    conn = sqlite3.connect(DB_PATH)
    try:
        df.to_sql(TABLE_NAME, conn, if_exists="replace", index=False)
        row_count = conn.execute(f"SELECT COUNT(*) FROM {TABLE_NAME}").fetchone()[0]
    finally:
        conn.close()

    print(f"Loaded {row_count} rows into {DB_PATH.name}:{TABLE_NAME}")


if __name__ == "__main__":
    main()
