from src.transform import build_gold, clean_orders, validate_row

VALID = {
    "order_id": "ORD000001", "customer_id": "C0001", "restaurant_id": "R001",
    "item_name": "Masala Dosa", "quantity": "2", "unit_price": "149",
    "delivery_fee": "30", "discount": "0", "total_amount": "328",
    "status": "DELIVERED", "payment_method": "UPI",
    "order_date": "2025-03-10", "order_hour": "13",
}


def test_valid_row_passes():
    assert validate_row(VALID) is None


def test_missing_customer_rejected():
    assert validate_row({**VALID, "customer_id": ""}) == "missing_customer_id"


def test_negative_amount_rejected():
    assert validate_row({**VALID, "total_amount": "-328"}) == "negative_amount"


def test_invalid_status_rejected():
    assert validate_row({**VALID, "status": "UNKNOWN"}) == "invalid_status"


def test_invalid_date_rejected():
    assert validate_row({**VALID, "order_date": "2025-13-45"}) == "invalid_order_date"


def test_amount_mismatch_rejected():
    # 2*149 + 30 = 328, not 999
    assert validate_row({**VALID, "total_amount": "999"}) == "amount_mismatch"


def test_duplicate_order_quarantined_first_kept():
    clean, quarantine = clean_orders([VALID, dict(VALID)])
    assert len(clean) == 1
    assert len(quarantine) == 1
    assert quarantine[0]["quarantine_reason"] == "duplicate_order_id"


def test_clean_row_types_are_converted():
    clean, _ = clean_orders([VALID])
    assert clean[0]["quantity"] == 2
    assert clean[0]["total_amount"] == 328.0


def test_gold_revenue_counts_delivered_only():
    delivered = {**VALID}
    cancelled = {**VALID, "order_id": "ORD000002", "status": "CANCELLED"}
    clean, _ = clean_orders([delivered, cancelled])
    restaurants = [{"restaurant_id": "R001", "restaurant_name": "Test Place",
                    "city": "Delhi", "cuisine": "South Indian", "rating": "4.2"}]
    gold = build_gold(clean, restaurants)
    city = gold["city_performance"][0]
    assert city["orders"] == 2
    assert city["delivered_orders"] == 1
    assert city["revenue"] == 328.0
    assert city["avg_order_value"] == 328.0
