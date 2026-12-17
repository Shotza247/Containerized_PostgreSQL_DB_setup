import unittest
from decimal import Decimal
from unittest.mock import MagicMock, patch

from controllers.order_controller import (
    OrderController,
    CheckoutError,
    InsufficientStockError,
    EmptyCartError,
    InvalidProductError,
    InvalidChannelConfigurationError,
    InvalidCurrencyError,
    InvalidDiscountError,
    CustomerNotFoundError,
    StockReservationError,
)
from models.catalog import Product
from models.inventory import InventoryItem
from utils.DB_SetUp import connect
from utils.lineage import LineageEmitter


class TestCheckoutEdgeCasesUnit(unittest.TestCase):
    """
    Unit test suite asserting that OrderController raises specific domain
    exceptions on edge-case / invalid checkout requests, safely aborts,
    rolls back the transaction, and emits OpenLineage FAIL events.
    """

    def setUp(self):
        self.mock_conn = MagicMock()
        self.mock_cursor = MagicMock()
        self.mock_conn.cursor.return_value.__enter__.return_value = self.mock_cursor
        self.mock_emitter = MagicMock(spec=LineageEmitter)
        self.mock_emitter.start_job.return_value = "mock-run-id-123"

    @patch("controllers.order_controller.default_emitter")
    def test_empty_cart_raises_empty_cart_error(self, mock_emitter):
        mock_emitter.start_job.return_value = "run-empty-cart"
        controller = OrderController(self.mock_conn)

        with self.assertRaises(EmptyCartError) as ctx:
            controller.checkout(
                customer_id=1,
                location_id=1,
                purchase_channel="WEB",
                currency_code="ZAR",
                cart_items=[],
            )

        self.assertIn("Cart cannot be empty", str(ctx.exception))

    @patch("controllers.order_controller.default_emitter")
    def test_store_order_missing_location_raises_channel_error(self, mock_emitter):
        mock_emitter.start_job.return_value = "run-channel-err"
        controller = OrderController(self.mock_conn)

        with self.assertRaises(InvalidChannelConfigurationError) as ctx:
            controller.checkout(
                customer_id=1,
                location_id=0,  # Invalid location for store order
                purchase_channel="STORE",
                currency_code="ZAR",
                cart_items=[{"product_id": 1, "quantity": 1}],
            )

        self.assertIn("Store orders require a valid origin location ID", str(ctx.exception))

    @patch("controllers.order_controller.default_emitter")
    def test_zero_or_negative_quantity_raises_checkout_error(self, mock_emitter):
        mock_emitter.start_job.return_value = "run-zero-qty"
        controller = OrderController(self.mock_conn)

        with self.assertRaises(CheckoutError) as ctx:
            controller.checkout(
                customer_id=1,
                location_id=1,
                purchase_channel="WEB",
                currency_code="ZAR",
                cart_items=[{"product_id": 1, "quantity": 0}],
            )

        self.assertIn("must be greater than zero", str(ctx.exception))
        self.mock_conn.rollback.assert_called_once()
        mock_emitter.fail_job.assert_called_once()

    @patch("controllers.order_controller.default_emitter")
    def test_insufficient_stock_raises_insufficient_stock_error_and_rolls_back(self, mock_emitter):
        mock_emitter.start_job.return_value = "run-insufficient-stock"
        controller = OrderController(self.mock_conn)

        # Mock inventory with only 2 available units
        controller.inventory_repo.get_inventory_for_update = MagicMock(
            return_value=InventoryItem(inventory_id=1, product_id=1, location_id=1, quantity_on_hand=5, quantity_reserved=3)
        )

        with self.assertRaises(InsufficientStockError) as ctx:
            controller.checkout(
                customer_id=1,
                location_id=1,
                purchase_channel="WEB",
                currency_code="ZAR",
                cart_items=[{"product_id": 1, "quantity": 10}],
            )

        self.assertIn("Insufficient stock", str(ctx.exception))
        self.mock_conn.rollback.assert_called_once()
        mock_emitter.fail_job.assert_called_once_with(
            job_name="process_customer_checkout",
            run_id="run-insufficient-stock",
            error_message="[InsufficientStockError] Insufficient stock for Product ID 1 at Location 1. Requested: 10, Available: 2",
            inputs=unittest.mock.ANY,
            outputs=unittest.mock.ANY,
        )

    @patch("controllers.order_controller.default_emitter")
    def test_inactive_product_raises_invalid_product_error(self, mock_emitter):
        mock_emitter.start_job.return_value = "run-inactive-prod"
        controller = OrderController(self.mock_conn)

        # Available stock exists
        controller.inventory_repo.get_inventory_for_update = MagicMock(
            return_value=InventoryItem(inventory_id=1, product_id=1, location_id=1, quantity_on_hand=50, quantity_reserved=0)
        )
        controller.inventory_repo.reserve_stock = MagicMock(return_value=True)

        # But product is inactive
        controller.catalog_repo.get_product_by_id = MagicMock(
            return_value=Product(
                product_id=1,
                category_id=1,
                sku="SKU-DISCONTINUED",
                product_name="Old Laptop",
                current_list_price=Decimal("9999.00"),
                is_active=False,
            )
        )

        with self.assertRaises(InvalidProductError) as ctx:
            controller.checkout(
                customer_id=1,
                location_id=1,
                purchase_channel="WEB",
                currency_code="ZAR",
                cart_items=[{"product_id": 1, "quantity": 1}],
            )

        self.assertIn("invalid or inactive", str(ctx.exception))
        self.mock_conn.rollback.assert_called_once()
        mock_emitter.fail_job.assert_called_once()

    @patch("controllers.order_controller.default_emitter")
    def test_invalid_currency_code_raises_invalid_currency_error(self, mock_emitter):
        mock_emitter.start_job.return_value = "run-curr-err"
        controller = OrderController(self.mock_conn)

        with self.assertRaises(InvalidCurrencyError) as ctx:
            controller.checkout(
                customer_id=1,
                location_id=1,
                purchase_channel="WEB",
                currency_code="ZARR",  # 4 characters instead of 3
                cart_items=[{"product_id": 1, "quantity": 1}],
            )

        self.assertIn("must be 3-letter ISO-4217", str(ctx.exception))

    @patch("controllers.order_controller.default_emitter")
    def test_invalid_channel_enum_raises_channel_error(self, mock_emitter):
        mock_emitter.start_job.return_value = "run-chan-err"
        controller = OrderController(self.mock_conn)

        with self.assertRaises(InvalidChannelConfigurationError) as ctx:
            controller.checkout(
                customer_id=1,
                location_id=1,
                purchase_channel="FAX",  # Invalid channel
                currency_code="ZAR",
                cart_items=[{"product_id": 1, "quantity": 1}],
            )

        self.assertIn("Invalid purchase channel 'FAX'", str(ctx.exception))

    @patch("controllers.order_controller.default_emitter")
    def test_nonexistent_customer_raises_customer_not_found_error(self, mock_emitter):
        mock_emitter.start_job.return_value = "run-cust-err"
        controller = OrderController(self.mock_conn)
        controller.party_repo.get_customer_by_id = MagicMock(return_value=None)

        with self.assertRaises(CustomerNotFoundError) as ctx:
            controller.checkout(
                customer_id=999999,
                location_id=1,
                purchase_channel="WEB",
                currency_code="ZAR",
                cart_items=[{"product_id": 1, "quantity": 1}],
            )

        self.assertIn("Customer ID 999999 does not exist", str(ctx.exception))

    @patch("controllers.order_controller.default_emitter")
    def test_excessive_discount_raises_invalid_discount_error(self, mock_emitter):
        mock_emitter.start_job.return_value = "run-disc-err"
        controller = OrderController(self.mock_conn)

        controller.inventory_repo.get_inventory_for_update = MagicMock(
            return_value=InventoryItem(inventory_id=1, product_id=1, location_id=1, quantity_on_hand=10, quantity_reserved=0)
        )
        controller.inventory_repo.reserve_stock = MagicMock(return_value=True)
        controller.catalog_repo.get_product_by_id = MagicMock(
            return_value=Product(
                product_id=1, category_id=1, sku="SKU-1", product_name="Item", current_list_price=Decimal("100.00")
            )
        )

        with self.assertRaises(InvalidDiscountError) as ctx:
            controller.checkout(
                customer_id=None,
                location_id=1,
                purchase_channel="WEB",
                currency_code="ZAR",
                cart_items=[{"product_id": 1, "quantity": 1, "discount": Decimal("150.00")}],
            )

        self.assertIn("cannot be negative or exceed line total", str(ctx.exception))


class TestCheckoutIntegrationRollbackSafety(unittest.TestCase):
    """
    Integration tests verifying database state remains completely clean
    and uncorrupted after failed checkout attempts.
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
            self.skipTest("Database is unreachable; skipping live integration rollback test.")

    def test_failed_checkout_persists_no_records(self):
        controller = OrderController(self.conn)

        with self.conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM sales.customer_order;")
            initial_orders = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM finance.payment;")
            initial_payments = cursor.fetchone()[0]

        # Attempt impossible checkout
        with self.assertRaises(InsufficientStockError):
            controller.checkout(
                customer_id=1,
                location_id=1,
                purchase_channel="WEB",
                currency_code="ZAR",
                cart_items=[{"product_id": 1, "quantity": 9999999}],
            )

        # Confirm zero records were persisted
        with self.conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM sales.customer_order;")
            final_orders = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM finance.payment;")
            final_payments = cursor.fetchone()[0]

        self.assertEqual(initial_orders, final_orders, "Rollback failed: customer_order count increased.")
        self.assertEqual(initial_payments, final_payments, "Rollback failed: payment count increased.")

    def test_idempotent_checkout_replay(self):
        """Verifies that re-submitting with the same idempotency_key replays the order without duplicate writes."""
        controller = OrderController(self.conn)
        import time
        test_key = f"IDEMP-KEY-{int(time.time() * 1000)}"

        # 1. First checkout
        res1 = controller.checkout(
            customer_id=None,
            location_id=1,
            purchase_channel="WEB",
            currency_code="ZAR",
            cart_items=[{"product_id": 3, "quantity": 1}],
            idempotency_key=test_key,
        )
        self.assertEqual(res1["status"], "SUCCESS")
        order_id_1 = res1["order_id"]

        # 2. Second checkout with identical idempotency_key (replay)
        res2 = controller.checkout(
            customer_id=None,
            location_id=1,
            purchase_channel="WEB",
            currency_code="ZAR",
            cart_items=[{"product_id": 3, "quantity": 1}],
            idempotency_key=test_key,
        )
        self.assertEqual(res2["status"], "REPLAY")
        self.assertTrue(res2["is_idempotent_replay"])
        self.assertEqual(res2["order_id"], order_id_1)


if __name__ == "__main__":
    unittest.main()
