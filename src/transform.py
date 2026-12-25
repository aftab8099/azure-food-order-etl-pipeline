"""Cleaning + data-quality checks (bronze -> silver) and gold aggregates.

Every rejected row goes to quarantine with a human-readable reason instead of
being silently dropped. That is the behaviour an interviewer expects to hear
about: bad data is isolated, counted and inspectable.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date

ALLOWED_STATUSES = {"DELIVERED", "CANCELLED", "REFUNDED"}


def validate_row(row: dict) -> str | None:
    """Return a rejection reason, or None if the row is clean."""
    if not str(row.get("order_id", "")).strip():
        return "missing_order_id"
    if not str(row.get("customer_id", "")).strip():
        return "missing_customer_id"
    if not str(row.get("restaurant_id", "")).strip():
        return "missing_restaurant_id"
    if str(row.get("status", "")).strip().upper() not in ALLOWED_STATUSES:
        return "invalid_status"
    try:
        quantity = int(row["quantity"])
        unit_price = float(row["unit_price"])
        total = float(row["total_amount"])
        delivery_fee = float(row.get("delivery_fee") or 0)
        discount = float(row.get("discount") or 0)
    except (KeyError, TypeError, ValueError):
        return "non_numeric_amount"
    if quantity <= 0:
        return "invalid_quantity"
    if unit_price <= 0 or total < 0:
        return "negative_amount"
    # Money check: total must equal quantity*price + delivery - discount.
    expected = quantity * unit_price + delivery_fee - discount
    if abs(expected - total) > 1.0:
        return "amount_mismatch"
    try:
        date.fromisoformat(str(row["order_date"]))
    except (KeyError, TypeError, ValueError):
        return "invalid_order_date"
    return None


def clean_orders(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split raw order rows into (clean, quarantine).

    Duplicate order_ids keep the first occurrence; later copies are
    quarantined with reason ``duplicate_order_id``.
    """
    clean: list[dict] = []
    quarantine: list[dict] = []
    seen: set[str] = set()

    for row in rows:
        order_id = str(row.get("order_id", "")).strip()
        if order_id and order_id in seen:
            quarantine.append({**row, "quarantine_reason": "duplicate_order_id"})
            continue
        reason = validate_row(row)
        if reason:
            quarantine.append({**row, "quarantine_reason": reason})
            continue
        seen.add(order_id)
        clean.append({
            "order_id": order_id,
            "customer_id": str(row["customer_id"]).strip(),
            "restaurant_id": str(row["restaurant_id"]).strip(),
            "item_name": str(row["item_name"]).strip(),
            "quantity": int(row["quantity"]),
            "unit_price": float(row["unit_price"]),
            "delivery_fee": float(row.get("delivery_fee") or 0),
            "discount": float(row.get("discount") or 0),
            "total_amount": float(row["total_amount"]),
            "status": str(row["status"]).strip().upper(),
            "payment_method": str(row["payment_method"]).strip().upper(),
            "order_date": str(row["order_date"]),
            "order_hour": int(row.get("order_hour") or 0),
        })
    return clean, quarantine


def build_gold(clean: list[dict], restaurants: list[dict]) -> dict[str, list[dict]]:
    """Business-ready aggregates for the gold layer / Power BI.

    Revenue counts DELIVERED orders only; cancelled/refunded orders are
    counted separately so the cancellation rate stays visible.
    """
    rest_city = {r["restaurant_id"]: r["city"] for r in restaurants}
    rest_name = {r["restaurant_id"]: r["restaurant_name"] for r in restaurants}

    daily: dict[str, dict] = defaultdict(lambda: {"orders": 0, "delivered_orders": 0, "revenue": 0.0})
    by_restaurant: dict[str, dict] = defaultdict(lambda: {"orders": 0, "delivered_orders": 0, "revenue": 0.0})
    by_city: dict[str, dict] = defaultdict(lambda: {"orders": 0, "delivered_orders": 0, "revenue": 0.0})

    for row in clean:
        for bucket, key in ((daily, row["order_date"]),
                            (by_restaurant, row["restaurant_id"]),
                            (by_city, rest_city.get(row["restaurant_id"], "Unknown"))):
            bucket[key]["orders"] += 1
            if row["status"] == "DELIVERED":
                bucket[key]["delivered_orders"] += 1
                bucket[key]["revenue"] += row["total_amount"]

    def finish(bucket: dict, key_name: str, extra=None) -> list[dict]:
        out = []
        for key in sorted(bucket):
            stats = bucket[key]
            record = {key_name: key, **stats}
            record["revenue"] = round(stats["revenue"], 2)
            record["avg_order_value"] = (
                round(stats["revenue"] / stats["delivered_orders"], 2)
                if stats["delivered_orders"] else 0.0
            )
            if extra:
                record.update(extra(key))
            out.append(record)
        return out

    return {
        "daily_sales": finish(daily, "order_date"),
        "restaurant_performance": finish(
            by_restaurant, "restaurant_id",
            extra=lambda rid: {"restaurant_name": rest_name.get(rid, ""),
                               "city": rest_city.get(rid, "")}),
        "city_performance": finish(by_city, "city"),
    }
