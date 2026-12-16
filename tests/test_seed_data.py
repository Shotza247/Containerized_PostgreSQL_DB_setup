import unittest
from unittest.mock import MagicMock
from decimal import Decimal

from seed.seed_data import seed_database
from utils.DB_SetUp import connect


class TestSeedDatabaseUnit(unittest.TestCase):
    """
    Unit test verifying the SQL statements and execution flow of seed_database
    using mock connection and cursor.
    """

    def setUp(self):
        self.mock_conn = MagicMock()
        self.mock_cursor = MagicMock()
        self.mock_conn.cursor.return_value.__enter__.return_value = self.mock_cursor

    def test_seed_database_execution_flow(self):
        # Mock cursor fetchone and fetchall for category/product/location mappings
        self.mock_cursor.fetchone.return_value = (1,)
        self.mock_cursor.fetchall.side_effect = [
            # 1. catalog.category mapping
            [("Electronics", 1), ("Groceries", 2), ("Home & Kitchen", 3), ("Apparel", 4)],
            # 2. catalog.product mapping (product_id, sku)
            [(1, "SKU-LAP-001"), (2, "SKU-PHN-002"), (3, "SKU-GRO-001"),
             (4, "SKU-GRO-002"), (5, "SKU-HOM-001"), (6, "SKU-APP-001")],
            # 3. inventory.location mapping (location_id, location_name)
            [(1, "Johannesburg Central DC"), (2, "Cape Town Regional Hub"),
             (3, "Sandton City Store"), (4, "V&A Waterfront Store")],
        ]

        seed_database(self.mock_conn)

        self.mock_conn.commit.assert_called_once()
        self.assertGreater(self.mock_cursor.execute.call_count, 15)


class TestDatabasePreflightAndSeeding(unittest.TestCase):
    """
    Pre-flight integration test verifying that all 13 schema tables exist
    and data seeding populates required baseline operational data.
    """

    @classmethod
    def setUpClass(cls):
        try:
            cls.conn = connect()
        except Exception:
            cls.conn = None

    @classmethod
    def tearDownClass(cls):
        if cls.conn:
            cls.conn.close()

    def setUp(self):
        if not self.conn:
            self.skipTest("PostgreSQL database is not reachable. Skipping live database pre-flight test.")

    def test_01_schema_tables_exist(self):
        """Verify all 13 base tables across domain schemas are created."""
        expected_tables = {
            ("party", "customer"),
            ("party", "loyalty_account"),
            ("party", "loyalty_transaction"),
            ("catalog", "category"),
            ("catalog", "supplier"),
            ("catalog", "product"),
            ("catalog", "product_supplier"),
            ("inventory", "location"),
            ("inventory", "inventory"),
            ("sales", "customer_order"),
            ("sales", "order_item"),
            ("sales", "shipment"),
            ("finance", "payment"),
        }

        with self.conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT table_schema, table_name
                FROM information_schema.tables
                WHERE table_schema IN ('party', 'catalog', 'inventory', 'sales', 'finance')
                  AND table_type = 'BASE TABLE';
                """
            )
            actual_tables = set(cursor.fetchall())

        missing_tables = expected_tables - actual_tables
        self.assertEqual(
            missing_tables,
            set(),
            f"Database is missing expected schema tables: {missing_tables}",
        )

    def test_02_idempotent_seeding_and_row_counts(self):
        """Execute seeding and ensure table baseline records are present."""
        # Run seeding
        seed_database(self.conn)

        table_checks = [
            ("party.customer", 4),
            ("party.loyalty_account", 3),
            ("catalog.category", 4),
            ("catalog.supplier", 3),
            ("catalog.product", 6),
            ("inventory.location", 4),
            ("inventory.inventory", 10),
        ]

        with self.conn.cursor() as cursor:
            for table_name, min_expected_count in table_checks:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
                count = cursor.fetchone()[0]
                self.assertGreaterEqual(
                    count,
                    min_expected_count,
                    f"Table {table_name} has {count} rows, expected at least {min_expected_count}",
                )

    def test_03_seeding_idempotency(self):
        """Ensure re-running the seeder does not fail or violate constraints."""
        try:
            seed_database(self.conn)
        except Exception as e:
            self.fail(f"Re-running seed_database failed with exception: {e}")

    def test_04_finance_payment_columns_metadata(self):
        """Verify column names, data types, and nullability for finance.payment."""
        expected_columns = {
            "payment_id": ("bigint", "NO"),
            "order_id": ("bigint", "NO"),
            "amount": ("numeric", "NO"),
            "currency_code": ("character", "NO"),
            "payment_status": ("character varying", "NO"),
            "payment_method": ("character varying", "NO"),
            "processed_at": ("timestamp with time zone", "YES"),
            "provider_reference": ("character varying", "YES"),
            "updated_at": ("timestamp with time zone", "NO"),
        }

        with self.conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema = 'finance' AND table_name = 'payment'
                ORDER BY ordinal_position;
                """
            )
            rows = cursor.fetchall()

        actual_columns = {row[0]: (row[1], row[2]) for row in rows}
        for col_name, (expected_type, expected_null) in expected_columns.items():
            self.assertIn(col_name, actual_columns)
            self.assertEqual(actual_columns[col_name][0], expected_type)
            self.assertEqual(actual_columns[col_name][1], expected_null)

    def test_05_anonymous_guest_order_transaction(self):
        """Verify customer_id is nullable for guest orders and transaction rollback works."""
        with self.conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO sales.customer_order (
                    customer_id, purchase_channel, currency_code, order_status
                )
                VALUES (NULL, 'WEB', 'ZAR', 'CREATED')
                RETURNING order_id, customer_id, purchase_channel, order_status;
                """
            )
            order = cursor.fetchone()
            self.assertIsNotNone(order[0])
            self.assertIsNone(order[1])
            self.assertEqual(order[2], "WEB")
            self.assertEqual(order[3], "CREATED")

        # Rollback so test leaves no artifacts
        self.conn.rollback()


if __name__ == "__main__":
    unittest.main()
