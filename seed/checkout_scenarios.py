"""
Runs labelled checkout scenarios through the real OrderController so that both successful and
failed runs of the `process_customer_checkout` job (with distinct error messages) appear in Marquez
and, for successes, in the sales/finance tables.

Usage:  python -m seed.checkout_scenarios [--repeat N]
Note:   successful scenarios consume a little stock and create orders each time they are run.
"""
import argparse
from decimal import Decimal

from controllers import OrderController
from utils.DB_SetUp import connect
from utils.logging_config import logger

# (label, customer_id|None, location_name, sku|product_id, quantity, channel, currency, discount)
SCENARIOS = [
    ("OK   web order, loyalty member", 1, "Johannesburg Central DC", "SKU-GRO-001", 2, "WEB", "ZAR", "0.00"),
    ("OK   guest app order", None, "Johannesburg Central DC", "SKU-GRO-002", 1, "APP", "ZAR", "0.00"),
    ("OK   store order, customer without loyalty", 3, "Sandton City Store", "SKU-PHN-002", 1, "STORE", "ZAR", "0.00"),
    ("FAIL requested more than available", 1, "Sandton City Store", "SKU-LAP-001", 11, "WEB", "ZAR", "0.00"),
    ("FAIL product not stocked at location", 1, "Cape Town Regional Hub", "SKU-HOM-001", 1, "WEB", "ZAR", "0.00"),
    ("FAIL unknown product id", 1, "Johannesburg Central DC", 999999, 1, "WEB", "ZAR", "0.00"),
    ("FAIL zero quantity", 1, "Johannesburg Central DC", "SKU-GRO-001", 0, "WEB", "ZAR", "0.00"),
    ("FAIL discount exceeds line total", 1, "Johannesburg Central DC", "SKU-GRO-001", 1, "WEB", "ZAR", "1000.00"),
    ("FAIL unknown customer id", 999999, "Johannesburg Central DC", "SKU-GRO-001", 1, "WEB", "ZAR", "0.00"),
    ("FAIL invalid purchase channel", 1, "Johannesburg Central DC", "SKU-GRO-001", 1, "FAX", "ZAR", "0.00"),
    ("FAIL currency code too long", 1, "Johannesburg Central DC", "SKU-GRO-001", 1, "WEB", "ZARR", "0.00"),
]


def _lookups(conn):
    with conn.cursor() as cur:
        # Seeding can create duplicate location rows; the lowest id per name is the original.
        cur.execute("SELECT min(location_id), location_name FROM inventory.location GROUP BY location_name")
        locations = {name: loc_id for loc_id, name in cur.fetchall()}
        cur.execute("SELECT sku, product_id FROM catalog.product")
        products = dict(cur.fetchall())
    return locations, products


def run(repeat: int = 1) -> None:
    conn = connect()
    try:
        locations, products = _lookups(conn)
        controller = OrderController(conn)
        results = []
        for _ in range(repeat):
            for label, customer_id, loc_name, product, qty, channel, currency, discount in SCENARIOS:
                product_id = products[product] if isinstance(product, str) else product
                try:
                    res = controller.checkout(
                        customer_id=customer_id,
                        location_id=locations[loc_name],
                        purchase_channel=channel,
                        currency_code=currency,
                        cart_items=[{"product_id": product_id, "quantity": qty, "discount": Decimal(discount)}],
                    )
                    results.append((label, f"SUCCESS order #{res['order_id']}"))
                except Exception as exc:  # checkout already rolled back and emitted FAIL
                    results.append((label, f"FAILED {type(exc).__name__}: {str(exc).splitlines()[0]}"))
    finally:
        conn.close()

    logger.info("--- Checkout scenario results ---")
    for label, outcome in results:
        logger.info("%-45s -> %s", label, outcome)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--repeat", type=int, default=1, help="how many times to run the full scenario set")
    run(parser.parse_args().repeat)
