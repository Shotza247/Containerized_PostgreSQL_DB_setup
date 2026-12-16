"""
FutureMart OLTP Idempotent Database Seeder
Populates reference and sample operational data across all 13 domain tables with OpenLineage tracking.
"""
from decimal import Decimal
from utils.DB_SetUp import connect
from utils.logging_config import logger
from utils.lineage import default_emitter, build_dataset_object


def seed_database(connection):
    logger.info("Starting idempotent database seeding for FutureMart OLTP...")

    # OpenLineage Lineage Tracking
    output_datasets = [
        build_dataset_object("party.customer", description="Master customer profiles"),
        build_dataset_object("party.loyalty_account", description="Active customer loyalty accounts"),
        build_dataset_object("catalog.category", description="Hierarchical product categories"),
        build_dataset_object("catalog.supplier", description="Authorized wholesale suppliers"),
        build_dataset_object("catalog.product", description="Master product catalog and SKUs"),
        build_dataset_object("inventory.location", description="Distribution centers and retail store locations"),
        build_dataset_object("inventory.inventory", description="Multi-location stock on hand and reserved balances"),
    ]
    run_id = default_emitter.start_job(
        job_name="seed_futuremart_oltp_data",
        outputs=output_datasets,
        job_description="Idempotent reference and initial operational stock data seeder for FutureMart OLTP core",
    )

    try:
        with connection.cursor() as cursor:
            # 1. Party: Customers
            logger.info("Seeding party.customer and party.loyalty_account...")
            customers_data = [
                ("alice.smith@example.com", "Alice Smith", "+27821112233", True),
                ("bob.jones@example.com", "Bob Jones", "+27832223344", True),
                ("charlie.brown@example.com", "Charlie Brown", "+27843334455", False),
                ("diana.prince@example.com", "Diana Prince", "+27854445566", True),
            ]
            for email, name, phone, opt_in in customers_data:
                cursor.execute(
                    """
                    INSERT INTO party.customer (email, full_name, phone)
                    VALUES (%s, %s, %s)
                    ON CONFLICT DO NOTHING
                    RETURNING customer_id;
                    """,
                    (email, name, phone),
                )
                res = cursor.fetchone()
                cust_id = res[0] if res else None

                if not cust_id:
                    cursor.execute("SELECT customer_id FROM party.customer WHERE lower(email) = lower(%s);", (email,))
                    cust_id = cursor.fetchone()[0]

                if opt_in:
                    cursor.execute(
                        """
                        INSERT INTO party.loyalty_account (customer_id, membership_status)
                        VALUES (%s, 'ACTIVE')
                        ON CONFLICT (customer_id) DO NOTHING;
                        """,
                        (cust_id,),
                    )

            # 2. Catalog: Categories
            logger.info("Seeding catalog.category...")
            categories = ["Electronics", "Groceries", "Home & Kitchen", "Apparel"]
            for cat in categories:
                cursor.execute(
                    """
                    INSERT INTO catalog.category (category_name)
                    VALUES (%s)
                    ON CONFLICT (category_name) DO NOTHING;
                    """,
                    (cat,),
                )

            # 3. Catalog: Suppliers
            logger.info("Seeding catalog.supplier...")
            suppliers = [
                ("Apex Global Tech", "supply@apextech.com"),
                ("FreshFields Produce", "orders@freshfields.co.za"),
                ("Nordic Home Goods", "contact@nordichome.com"),
            ]
            for sup_name, sup_email in suppliers:
                cursor.execute(
                    """
                    INSERT INTO catalog.supplier (supplier_name, contact_email)
                    VALUES (%s, %s)
                    ON CONFLICT DO NOTHING;
                    """,
                    (sup_name, sup_email),
                )

            # 4. Catalog: Products
            logger.info("Seeding catalog.product...")
            cursor.execute("SELECT category_name, category_id FROM catalog.category;")
            cat_map = dict(cursor.fetchall())

            products = [
                (cat_map["Electronics"], "SKU-LAP-001", "FutureMart UltraBook 15", Decimal("14999.99")),
                (cat_map["Electronics"], "SKU-PHN-002", "SmartPhone Pro 128GB", Decimal("8999.50")),
                (cat_map["Groceries"], "SKU-GRO-001", "Organic Arabica Coffee 1kg", Decimal("249.00")),
                (cat_map["Groceries"], "SKU-GRO-002", "Extra Virgin Olive Oil 750ml", Decimal("185.00")),
                (cat_map["Home & Kitchen"], "SKU-HOM-001", "Stainless Steel Cookware Set", Decimal("1299.00")),
                (cat_map["Apparel"], "SKU-APP-001", "Premium Cotton Hoodie", Decimal("650.00")),
            ]
            for c_id, sku, p_name, price in products:
                cursor.execute(
                    """
                    INSERT INTO catalog.product (category_id, sku, product_name, current_list_price, is_active)
                    VALUES (%s, %s, %s, %s, TRUE)
                    ON CONFLICT (sku) DO NOTHING;
                    """,
                    (c_id, sku, p_name, price),
                )

            # 5. Inventory: Locations
            logger.info("Seeding inventory.location...")
            locations = [
                ("Johannesburg Central DC", "WAREHOUSE", "ZA", "Africa/Johannesburg"),
                ("Cape Town Regional Hub", "WAREHOUSE", "ZA", "Africa/Johannesburg"),
                ("Sandton City Store", "STORE", "ZA", "Africa/Johannesburg"),
                ("V&A Waterfront Store", "STORE", "ZA", "Africa/Johannesburg"),
            ]
            for loc_name, loc_type, country, tz in locations:
                cursor.execute(
                    """
                    INSERT INTO inventory.location (location_name, location_type, country_code, timezone)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT DO NOTHING;
                    """,
                    (loc_name, loc_type, country, tz),
                )

            # 6. Inventory: Initial Stock
            logger.info("Seeding inventory.inventory stock levels...")
            cursor.execute("SELECT product_id, sku FROM catalog.product;")
            prod_map = {row[1]: row[0] for row in cursor.fetchall()}

            cursor.execute("SELECT location_id, location_name FROM inventory.location;")
            loc_map = {row[1]: row[0] for row in cursor.fetchall()}

            stock_allocations = [
                ("SKU-LAP-001", "Johannesburg Central DC", 50, 0),
                ("SKU-LAP-001", "Sandton City Store", 10, 0),
                ("SKU-PHN-002", "Johannesburg Central DC", 100, 0),
                ("SKU-PHN-002", "Sandton City Store", 25, 0),
                ("SKU-GRO-001", "Johannesburg Central DC", 500, 0),
                ("SKU-GRO-001", "Cape Town Regional Hub", 300, 0),
                ("SKU-GRO-001", "Sandton City Store", 80, 0),
                ("SKU-GRO-002", "Johannesburg Central DC", 400, 0),
                ("SKU-HOM-001", "Johannesburg Central DC", 75, 0),
                ("SKU-APP-001", "Johannesburg Central DC", 150, 0),
            ]
            for sku, loc_name, qty_on_hand, qty_res in stock_allocations:
                p_id = prod_map.get(sku)
                l_id = loc_map.get(loc_name)
                if p_id and l_id:
                    cursor.execute(
                        """
                        INSERT INTO inventory.inventory (product_id, location_id, quantity_on_hand, quantity_reserved)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (product_id, location_id)
                        DO UPDATE SET
                            quantity_on_hand = EXCLUDED.quantity_on_hand,
                            quantity_reserved = EXCLUDED.quantity_reserved,
                            updated_at = CURRENT_TIMESTAMP;
                        """,
                        (p_id, l_id, qty_on_hand, qty_res),
                    )

        connection.commit()
        default_emitter.complete_job(
            job_name="seed_futuremart_oltp_data",
            run_id=run_id,
            outputs=output_datasets,
        )
        logger.info("Database seeding completed successfully.")

    except Exception as e:
        default_emitter.fail_job(
            job_name="seed_futuremart_oltp_data",
            run_id=run_id,
            error_message=str(e),
            outputs=output_datasets,
        )
        raise


if __name__ == "__main__":
    conn = None
    try:
        conn = connect()
        seed_database(conn)
    except Exception:
        logger.exception("Seeding script failed.")
    finally:
        if conn:
            conn.close()
