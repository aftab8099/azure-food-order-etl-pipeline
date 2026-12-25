import csv
import sqlite3

from src.generate_data import generate_dataset
from src.run_pipeline import run


def test_generator_is_reproducible(tmp_path):
    generate_dataset(tmp_path / "a", n_orders=200, seed=42)
    generate_dataset(tmp_path / "b", n_orders=200, seed=42)
    assert (tmp_path / "a" / "orders.csv").read_bytes() == \
           (tmp_path / "b" / "orders.csv").read_bytes()


def test_generator_injects_known_errors(tmp_path):
    result = generate_dataset(tmp_path, n_orders=500, seed=42)
    assert result["orders_written"] == 525  # 500 + 25 duplicates
    assert result["injected"] == {"duplicate_rows": 25, "mutated_rows": 40}


def test_end_to_end_counts(tmp_path):
    log = run(data_dir=tmp_path, n_orders=500, seed=42)
    assert log["raw_order_rows"] == 525
    assert log["quarantined_rows"] == 65
    assert log["clean_rows_loaded"] == 460
    assert log["warehouse_table_counts"]["fact_orders"] == 460
    assert log["quarantine_by_reason"]["duplicate_order_id"] == 25


def test_quarantine_file_has_reasons(tmp_path):
    run(data_dir=tmp_path, n_orders=500, seed=42)
    with (tmp_path / "quarantine" / "orders_quarantine.csv").open() as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 65
    assert all(row["quarantine_reason"] for row in rows)


def test_star_schema_foreign_keys_resolve(tmp_path):
    run(data_dir=tmp_path, n_orders=500, seed=42)
    conn = sqlite3.connect(tmp_path / "warehouse.db")
    orphans = conn.execute("""
        SELECT COUNT(*) FROM fact_orders f
        LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
        LEFT JOIN dim_restaurant r ON r.restaurant_id = f.restaurant_id
        LEFT JOIN dim_date d ON d.date_key = f.date_key
        WHERE c.customer_id IS NULL OR r.restaurant_id IS NULL OR d.date_key IS NULL
    """).fetchone()[0]
    conn.close()
    assert orphans == 0


def test_analytics_revenue_matches_gold(tmp_path):
    log = run(data_dir=tmp_path, n_orders=500, seed=42)
    with (tmp_path / "gold" / "city_performance.csv").open() as fh:
        gold_revenue = sum(float(row["revenue"]) for row in csv.DictReader(fh))
    assert abs(gold_revenue - log["analytics"]["total_revenue_delivered"]) < 0.01
