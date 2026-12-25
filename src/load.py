"""Load the silver layer into a star schema.

Locally this writes to SQLite, which stands in for Azure SQL Database.
The table/column design is identical to ``sql/azure_sql_ddl.sql`` so the
same model can be created in Azure SQL without changes to the logic.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

DDL = """
DROP TABLE IF EXISTS fact_orders;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_restaurant;
DROP TABLE IF EXISTS dim_date;

CREATE TABLE dim_date (
    date_key     INTEGER PRIMARY KEY,   -- YYYYMMDD
    full_date    TEXT NOT NULL,
    day          INTEGER NOT NULL,
    month        INTEGER NOT NULL,
    month_name   TEXT NOT NULL,
    quarter      INTEGER NOT NULL,
    year         INTEGER NOT NULL,
    day_of_week  TEXT NOT NULL,
    is_weekend   INTEGER NOT NULL
);

CREATE TABLE dim_customer (
    customer_id   TEXT PRIMARY KEY,
    customer_name TEXT NOT NULL,
    city          TEXT NOT NULL,
    signup_date   TEXT NOT NULL
);

CREATE TABLE dim_restaurant (
    restaurant_id   TEXT PRIMARY KEY,
    restaurant_name TEXT NOT NULL,
    city            TEXT NOT NULL,
    cuisine         TEXT NOT NULL,
    rating          REAL NOT NULL
);

CREATE TABLE fact_orders (
    order_id       TEXT PRIMARY KEY,
    date_key       INTEGER NOT NULL REFERENCES dim_date(date_key),
    customer_id    TEXT NOT NULL REFERENCES dim_customer(customer_id),
    restaurant_id  TEXT NOT NULL REFERENCES dim_restaurant(restaurant_id),
    item_name      TEXT NOT NULL,
    quantity       INTEGER NOT NULL,
    unit_price     REAL NOT NULL,
    delivery_fee   REAL NOT NULL,
    discount       REAL NOT NULL,
    total_amount   REAL NOT NULL,
    status         TEXT NOT NULL,
    payment_method TEXT NOT NULL,
    order_hour     INTEGER NOT NULL
);

CREATE INDEX idx_fact_date ON fact_orders(date_key);
CREATE INDEX idx_fact_restaurant ON fact_orders(restaurant_id);
CREATE INDEX idx_fact_status ON fact_orders(status);
"""


def _date_row(iso_date: str) -> tuple:
    d = date.fromisoformat(iso_date)
    return (
        int(d.strftime("%Y%m%d")), iso_date, d.day, d.month,
        d.strftime("%B"), (d.month - 1) // 3 + 1, d.year,
        d.strftime("%A"), 1 if d.weekday() >= 5 else 0,
    )


def load_star_schema(db_path: Path, clean_orders: list[dict],
                     customers: list[dict], restaurants: list[dict]) -> dict:
    """(Re)create the star schema and load dimensions + fact. Returns counts."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(DDL)
        dates = sorted({row["order_date"] for row in clean_orders})
        conn.executemany("INSERT INTO dim_date VALUES (?,?,?,?,?,?,?,?,?)",
                         [_date_row(d) for d in dates])
        conn.executemany(
            "INSERT INTO dim_customer VALUES (?,?,?,?)",
            [(c["customer_id"], c["customer_name"], c["city"], c["signup_date"])
             for c in customers])
        conn.executemany(
            "INSERT INTO dim_restaurant VALUES (?,?,?,?,?)",
            [(r["restaurant_id"], r["restaurant_name"], r["city"], r["cuisine"],
              float(r["rating"])) for r in restaurants])
        conn.executemany(
            """INSERT INTO fact_orders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(row["order_id"], int(row["order_date"].replace("-", "")),
              row["customer_id"], row["restaurant_id"], row["item_name"],
              row["quantity"], row["unit_price"], row["delivery_fee"],
              row["discount"], row["total_amount"], row["status"],
              row["payment_method"], row["order_hour"]) for row in clean_orders])
        conn.commit()
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("dim_date", "dim_customer", "dim_restaurant", "fact_orders")
        }
    finally:
        conn.close()
    return counts


ANALYTICS_QUERIES = {
    "total_revenue_delivered": """
        SELECT ROUND(SUM(total_amount), 2) FROM fact_orders WHERE status = 'DELIVERED'
    """,
    "delivered_orders": """
        SELECT COUNT(*) FROM fact_orders WHERE status = 'DELIVERED'
    """,
    "cancellation_rate_pct": """
        SELECT ROUND(100.0 * SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)
                     / COUNT(*), 2) FROM fact_orders
    """,
    "avg_order_value_delivered": """
        SELECT ROUND(AVG(total_amount), 2) FROM fact_orders WHERE status = 'DELIVERED'
    """,
    "top_city_by_revenue": """
        SELECT r.city, ROUND(SUM(f.total_amount), 2) AS revenue
        FROM fact_orders f JOIN dim_restaurant r ON r.restaurant_id = f.restaurant_id
        WHERE f.status = 'DELIVERED'
        GROUP BY r.city ORDER BY revenue DESC LIMIT 1
    """,
    "top_restaurant_by_revenue": """
        SELECT r.restaurant_name, r.city, ROUND(SUM(f.total_amount), 2) AS revenue
        FROM fact_orders f JOIN dim_restaurant r ON r.restaurant_id = f.restaurant_id
        WHERE f.status = 'DELIVERED'
        GROUP BY r.restaurant_name, r.city ORDER BY revenue DESC LIMIT 1
    """,
    "peak_order_hour": """
        SELECT order_hour, COUNT(*) AS orders FROM fact_orders
        GROUP BY order_hour ORDER BY orders DESC LIMIT 1
    """,
    "revenue_by_payment_method": """
        SELECT payment_method, ROUND(SUM(total_amount), 2) AS revenue
        FROM fact_orders WHERE status = 'DELIVERED'
        GROUP BY payment_method ORDER BY revenue DESC
    """,
}


def run_analytics(db_path: Path) -> dict:
    conn = sqlite3.connect(db_path)
    try:
        results = {}
        for name, sql in ANALYTICS_QUERIES.items():
            rows = conn.execute(sql).fetchall()
            results[name] = rows[0][0] if len(rows) == 1 and len(rows[0]) == 1 else rows
        return results
    finally:
        conn.close()
