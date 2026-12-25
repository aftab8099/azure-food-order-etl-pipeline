"""Generate reproducible synthetic food-order data.

The data is 100% synthetic (no real customers or orders). A fixed seed makes
every run produce exactly the same files, which keeps tests and the README
run numbers honest and repeatable.

A small number of bad rows are injected on purpose (duplicates, missing
customer, negative amount, invalid status, bad date) so the data-quality
checks and quarantine path can be demonstrated and tested.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

CITIES = ["Delhi", "Mumbai", "Bengaluru", "Hyderabad", "Pune", "Chennai", "Kolkata", "Jaipur"]
CUISINES = ["North Indian", "South Indian", "Chinese", "Italian", "Biryani", "Fast Food", "Desserts"]
STATUSES = ["DELIVERED", "DELIVERED", "DELIVERED", "DELIVERED", "CANCELLED", "REFUNDED"]
PAYMENT_METHODS = ["UPI", "CARD", "CASH", "WALLET"]

MENU = [
    ("Butter Chicken", 349), ("Paneer Tikka", 249), ("Masala Dosa", 149),
    ("Idli Sambar", 99), ("Hakka Noodles", 199), ("Manchurian", 179),
    ("Margherita Pizza", 299), ("White Sauce Pasta", 279),
    ("Chicken Biryani", 299), ("Veg Biryani", 219), ("Burger Combo", 249),
    ("Peri Peri Fries", 129), ("Gulab Jamun (4 pc)", 99), ("Cold Coffee", 149),
]


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def generate_dataset(output_dir: Path, n_orders: int = 5000, seed: int = 42,
                     inject_errors: bool = True) -> dict:
    """Write customers/restaurants/orders CSVs into ``output_dir`` (bronze)."""
    rng = random.Random(seed)
    output_dir = Path(output_dir)

    restaurants = [
        {
            "restaurant_id": f"R{i:03d}",
            "restaurant_name": f"{rng.choice(['Spice', 'Royal', 'Urban', 'Green', 'Golden', 'Little'])} "
                               f"{rng.choice(['Kitchen', 'Dhaba', 'Bites', 'Cafe', 'House'])} {i}",
            "city": rng.choice(CITIES),
            "cuisine": rng.choice(CUISINES),
            "rating": round(rng.uniform(3.2, 4.9), 1),
        }
        for i in range(1, 26)
    ]

    customers = [
        {
            "customer_id": f"C{i:04d}",
            "customer_name": f"Customer {i}",
            "city": rng.choice(CITIES),
            "signup_date": (date(2024, 1, 1) + timedelta(days=rng.randint(0, 364))).isoformat(),
        }
        for i in range(1, 801)
    ]

    start = date(2025, 1, 1)
    orders = []
    for i in range(1, n_orders + 1):
        item, unit_price = rng.choice(MENU)
        quantity = rng.randint(1, 4)
        delivery_fee = rng.choice([0, 20, 30, 40])
        discount = rng.choice([0, 0, 0, 30, 50, 80])
        total = max(quantity * unit_price + delivery_fee - discount, 1)
        order_date = start + timedelta(days=rng.randint(0, 180))
        orders.append({
            "order_id": f"ORD{i:06d}",
            "customer_id": rng.choice(customers)["customer_id"],
            "restaurant_id": rng.choice(restaurants)["restaurant_id"],
            "item_name": item,
            "quantity": quantity,
            "unit_price": unit_price,
            "delivery_fee": delivery_fee,
            "discount": discount,
            "total_amount": total,
            "status": rng.choice(STATUSES),
            "payment_method": rng.choice(PAYMENT_METHODS),
            "order_date": order_date.isoformat(),
            "order_hour": rng.choice([8, 9, 12, 13, 13, 14, 19, 19, 20, 20, 21, 22]),
        })

    injected = {"duplicate_rows": 0, "mutated_rows": 0}
    if inject_errors and n_orders >= 200:
        # 40 mutated (invalid) rows, each with exactly one defect.
        for row in orders[0:15]:
            row["customer_id"] = ""                      # missing customer
        for row in orders[15:25]:
            row["total_amount"] = -abs(int(row["total_amount"]))  # negative amount
        for row in orders[25:35]:
            row["status"] = "UNKNOWN_STATUS"            # invalid status
        for row in orders[35:40]:
            row["order_date"] = "2025-13-45"            # invalid date
        injected["mutated_rows"] = 40
        # 25 exact duplicates of valid rows (indices 100-124 are untouched).
        orders.extend(dict(row) for row in orders[100:125])
        injected["duplicate_rows"] = 25

    _write_csv(output_dir / "restaurants.csv",
               ["restaurant_id", "restaurant_name", "city", "cuisine", "rating"], restaurants)
    _write_csv(output_dir / "customers.csv",
               ["customer_id", "customer_name", "city", "signup_date"], customers)
    _write_csv(output_dir / "orders.csv",
               ["order_id", "customer_id", "restaurant_id", "item_name", "quantity",
                "unit_price", "delivery_fee", "discount", "total_amount", "status",
                "payment_method", "order_date", "order_hour"], orders)

    return {
        "customers": len(customers),
        "restaurants": len(restaurants),
        "orders_written": len(orders),
        "injected": injected,
    }
