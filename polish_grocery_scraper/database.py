import sqlite3
from typing import List, Dict, Any
import pandas as pd


class Database:
    def __init__(self, db_path: str = "prices.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES)
        self.conn.row_factory = sqlite3.Row
        self._initialize()

    def _initialize(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS prices (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                store      TEXT    NOT NULL,
                product_id TEXT    NOT NULL,
                name       TEXT    NOT NULL,
                category   TEXT    DEFAULT '',
                price      REAL    NOT NULL,
                unit       TEXT    DEFAULT '',
                scraped_at TEXT    NOT NULL
            )
        """)
        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_store_product_date
            ON prices(store, product_id, scraped_at)
        """)
        self.conn.commit()

    def save_prices(self, records: List[Dict[str, Any]]):
        if not records:
            return
        self.conn.executemany(
            """
            INSERT INTO prices (store, product_id, name, category, price, unit, scraped_at)
            VALUES (:store, :product_id, :name, :category, :price, :unit, :scraped_at)
            """,
            records,
        )
        self.conn.commit()

    def get_dataframe(self) -> pd.DataFrame:
        df = pd.read_sql_query(
            "SELECT * FROM prices ORDER BY scraped_at",
            self.conn,
            parse_dates=["scraped_at"],
        )
        return df

    def has_data(self) -> bool:
        cursor = self.conn.execute("SELECT COUNT(*) FROM prices")
        return cursor.fetchone()[0] > 0

    def close(self):
        self.conn.close()
