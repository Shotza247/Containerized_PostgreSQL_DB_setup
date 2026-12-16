"""
FutureMart OLTP Application Entry Point
Demonstrates MVC architecture, Repository pattern, seed data, and atomic transactions.
"""
from decimal import Decimal
from utils.DB_SetUp import connect
from utils.logging_config import logger
from seed.seed_data import seed_database
from controllers import (
    CustomerController,
    CatalogController,
    InventoryController,
    OrderController,
    InsufficientStockError,
)


def run_oltp_demo():
    logger.info("Initializing FutureMart OLTP System...")
    conn = None

    try:
        conn = connect()

        # Step 1: Seed base reference and operational data
        logger.info("--- Step 1: Idempotent Database Seeding ---")
        seed_database(conn)

        # Step 2: Initialize Controllers
        customer_ctrl = CustomerController(conn)
        catalog_ctrl = CatalogController(conn)
        inventory_ctrl = InventoryController(conn)
        order_ctrl = OrderController(conn)

        # Step 3: Browse Catalog & Inventory
        logger.info("--- Step 2: Catalog & Stock Inspection ---")
        products = catalog_ctrl.list_products()
        for p in products:
            logger.info("Product: %s (SKU: %s, Price: R%s)", p.product_name, p.sku, p.current_list_price)

        locations = inventory_ctrl.list_locations()
        for loc in locations:
            logger.info("Location: %s [%s] (%s)", loc.location_name, loc.location_type, loc.country_code)

        # Step 4: Customer Profile & Loyalty
        logger.info("--- Step 3: Customer & Loyalty Ledger ---")
        alice_profile = customer_ctrl.get_customer_profile(1)
        if alice_profile:
            logger.info(
                "Customer: %s (Email: %s, Loyalty Balance: %s pts)",
                alice_profile["customer"].full_name,
                alice_profile["customer"].email,
                alice_profile["points_balance"],
            )

        # Step 5: Place an Order (Atomic Transaction)
        logger.info("--- Step 4: Atomic Checkout Workflow ---")
        dc_loc_id = locations[0].location_id if locations else 1
        product_1 = products[0] if products else None

        if product_1 and product_1.product_id:
            cart = [
                {"product_id": product_1.product_id, "quantity": 2, "discount": Decimal("0.00")}
            ]
            checkout_res = order_ctrl.checkout(
                customer_id=1,
                location_id=dc_loc_id,
                purchase_channel="WEB",
                currency_code="ZAR",
                cart_items=cart,
                payment_method="CREDIT_CARD",
            )
            logger.info(
                "Checkout Complete -> Order ID: #%s, Status: %s, Total: R%s, Loyalty Points Awarded: %s",
                checkout_res["order_id"],
                checkout_res["order"].order_status,
                checkout_res["total_amount"],
                checkout_res["loyalty_points_awarded"],
            )

        # Step 6: Test Race-Condition / Overdraft Prevention (Rollback Demo)
        logger.info("--- Step 5: Concurrency / Insufficient Stock Rollback Guard ---")
        try:
            if product_1 and product_1.product_id:
                huge_cart = [{"product_id": product_1.product_id, "quantity": 999999}]
                order_ctrl.checkout(
                    customer_id=1,
                    location_id=dc_loc_id,
                    purchase_channel="WEB",
                    currency_code="ZAR",
                    cart_items=huge_cart,
                )
        except InsufficientStockError as e:
            logger.info("Expected stock constraint triggered and safely rolled back: %s", str(e))

        logger.info("--- FutureMart OLTP Demo Finished Successfully ---")

    except Exception:
        logger.exception("OLTP application demo execution failed.")
    finally:
        if conn:
            conn.close()
            logger.info("Database connection closed.")


if __name__ == "__main__":
    run_oltp_demo()
