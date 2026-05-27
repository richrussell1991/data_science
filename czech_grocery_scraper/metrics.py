"""
Price change metrics: DoD, WoW, MoM, YoY.

For each (store, product) pair we find the closest historical data point to
1 / 7 / 30 / 365 days ago (within a ±3-day tolerance) and compute the
percentage change from that baseline to the current price.
"""
from datetime import timedelta
from typing import Optional

import pandas as pd


def calculate_metrics(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    df = df.copy()
    df["date"] = df["scraped_at"].dt.normalize()

    # One average price per product/store/day
    daily = (
        df.groupby(["store", "product_id", "name", "category", "unit", "date"])["price"]
        .mean()
        .reset_index()
    )

    latest_date: pd.Timestamp = daily["date"].max()
    rows = []

    for (store, pid), group in daily.groupby(["store", "product_id"]):
        group = group.sort_values("date")

        latest_row = group[group["date"] == latest_date]
        if latest_row.empty:
            latest_row = group.iloc[[-1]]

        current_price: float = latest_row["price"].values[0]
        current_date: pd.Timestamp = pd.Timestamp(latest_row["date"].values[0])
        name: str = latest_row["name"].values[0]
        category: str = latest_row["category"].values[0]
        unit: str = latest_row["unit"].values[0]

        def historical(days: int) -> Optional[float]:
            target = current_date - timedelta(days=days)
            window = group[
                (group["date"] >= target - timedelta(days=3))
                & (group["date"] <= target + timedelta(days=3))
            ].copy()
            if window.empty:
                return None
            window["delta"] = (window["date"] - target).abs().dt.days
            return float(window.nsmallest(1, "delta")["price"].values[0])

        def pct(old: Optional[float]) -> Optional[float]:
            if old is None or old == 0:
                return None
            return round((current_price - old) / old * 100, 2)

        p_dod = historical(1)
        p_wow = historical(7)
        p_mom = historical(30)
        p_yoy = historical(365)

        rows.append(
            {
                "store": store,
                "product_id": pid,
                "name": name,
                "category": category,
                "unit": unit,
                "current_price": round(current_price, 2),
                "current_date": current_date.strftime("%Y-%m-%d"),
                "price_dod": p_dod,
                "price_wow": p_wow,
                "price_mom": p_mom,
                "price_yoy": p_yoy,
                "dod": pct(p_dod),
                "wow": pct(p_wow),
                "mom": pct(p_mom),
                "yoy": pct(p_yoy),
            }
        )

    return pd.DataFrame(rows)


def get_store_summary(metrics_df: pd.DataFrame) -> pd.DataFrame:
    if metrics_df.empty:
        return pd.DataFrame()

    rows = []
    for store, g in metrics_df.groupby("store"):
        def avg(col: str) -> Optional[float]:
            s = g[col].dropna()
            return round(float(s.mean()), 2) if not s.empty else None

        rows.append(
            {
                "store": store,
                "products_tracked": len(g),
                "avg_price_czk": round(float(g["current_price"].mean()), 2),
                "dod_avg": avg("dod"),
                "wow_avg": avg("wow"),
                "mom_avg": avg("mom"),
                "yoy_avg": avg("yoy"),
            }
        )
    return pd.DataFrame(rows)
