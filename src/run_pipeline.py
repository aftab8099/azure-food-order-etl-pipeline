"""Run the full local simulation of the Azure pipeline.

Local folders mimic ADLS Gen2 containers:
    data/bronze/     raw CSVs            (ADLS container: bronze)
    data/silver/     cleaned orders      (ADLS container: silver)
    data/gold/       aggregates          (ADLS container: gold)
    data/quarantine/ rejected rows + reason
    data/warehouse.db  SQLite star schema (stand-in for Azure SQL Database)

Usage:
    python -m src.run_pipeline
"""

from __future__ import annotations

import csv
import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from src.generate_data import generate_dataset
from src.load import load_star_schema, run_analytics
from src.transform import build_gold, clean_orders

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def _read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run(data_dir: Path = DATA, n_orders: int = 5000, seed: int = 42) -> dict:
    started = time.perf_counter()
    bronze, silver, gold, quarantine_dir = (
        data_dir / "bronze", data_dir / "silver",
        data_dir / "gold", data_dir / "quarantine")

    # 1) Ingest (ADF Copy activity equivalent)
    generated = generate_dataset(bronze, n_orders=n_orders, seed=seed)
    raw_orders = _read_csv(bronze / "orders.csv")
    customers = _read_csv(bronze / "customers.csv")
    restaurants = _read_csv(bronze / "restaurants.csv")

    # 2) Clean + data-quality checks (ADF Mapping Data Flow equivalent)
    clean, quarantine = clean_orders(raw_orders)
    _write_csv(silver / "orders_clean.csv", clean)
    _write_csv(quarantine_dir / "orders_quarantine.csv", quarantine)

    # 3) Gold aggregates
    gold_tables = build_gold(clean, restaurants)
    for name, rows in gold_tables.items():
        _write_csv(gold / f"{name}.csv", rows)

    # 4) Load star schema (Azure SQL equivalent)
    db_path = data_dir / "warehouse.db"
    table_counts = load_star_schema(db_path, clean, customers, restaurants)

    # 5) Analytics queries (what Power BI would read)
    analytics = run_analytics(db_path)
    (gold / "analytics_summary.json").write_text(
        json.dumps(analytics, indent=2, default=str), encoding="utf-8")

    log = {
        "run_started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": seed,
        "generated": generated,
        "raw_order_rows": len(raw_orders),
        "clean_rows_loaded": len(clean),
        "quarantined_rows": len(quarantine),
        "quarantine_by_reason": dict(sorted(Counter(
            row["quarantine_reason"] for row in quarantine).items())),
        "gold_rows": {name: len(rows) for name, rows in gold_tables.items()},
        "warehouse_table_counts": table_counts,
        "analytics": analytics,
        "duration_seconds": round(time.perf_counter() - started, 2),
    }
    (data_dir / "run_log.json").write_text(
        json.dumps(log, indent=2, default=str), encoding="utf-8")
    return log


def main() -> None:
    log = run()
    print("Pipeline finished.")
    print(f"  raw order rows     : {log['raw_order_rows']}")
    print(f"  clean rows loaded  : {log['clean_rows_loaded']}")
    print(f"  quarantined rows   : {log['quarantined_rows']} {log['quarantine_by_reason']}")
    print(f"  warehouse tables   : {log['warehouse_table_counts']}")
    print(f"  delivered revenue  : Rs {log['analytics']['total_revenue_delivered']}")
    print(f"  duration           : {log['duration_seconds']}s")
    print(f"  run log            : {DATA / 'run_log.json'}")


if __name__ == "__main__":
    main()
