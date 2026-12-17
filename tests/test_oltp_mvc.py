import unittest
from unittest.mock import MagicMock
from decimal import Decimal
from datetime import datetime

from models.party import Customer, LoyaltyAccount, LoyaltyTransaction
from models.catalog import Category, Product, Supplier
from models.inventory import Location, InventoryItem
from models.sales import CustomerOrder, OrderItem, Shipment
from models.finance import Payment

from repositories.party_repo import PartyRepository
from repositories.catalog_repo import CatalogRepository
from repositories.inventory_repo import InventoryRepository
from repositories.sales_repo import SalesRepository
from repositories.finance_repo import FinanceRepository

from controllers.customer_controller import CustomerController
from controllers.order_controller import OrderController, InsufficientStockError
from controllers.inventory_controller import InventoryController


class TestDomainModels(unittest.TestCase):
    def test_order_and_line_item_totals(self):
        item1 = OrderItem(
            product_id=1,
            quantity=2,
            unit_price_at_sale=Decimal("100.00"),
            discount_amount=Decimal("10.00"),
        )
        self.assertEqual(item1.line_total, Decimal("190.00"))

        item2 = OrderItem(
            product_id=2,
            quantity=1,
            unit_price_at_sale=Decimal("50.00"),
            discount_amount=Decimal("0.00"),
        )
        self.assertEqual(item2.line_total, Decimal("50.00"))

        order = CustomerOrder(
            purchase_channel="WEB",
            currency_code="ZAR",
            items=[item1, item2],
        )
        self.assertEqual(order.total_amount, Decimal("240.00"))

    def test_inventory_item_available_quantity(self):
        inv = InventoryItem(
            product_id=1,
            location_id=1,
            quantity_on_hand=50,
            quantity_reserved=15,
        )
        self.assertEqual(inv.available_quantity, 35)

        # Test overdraft prevention
        inv_over = InventoryItem(
            product_id=1,
            location_id=1,
            quantity_on_hand=10,
            quantity_reserved=15,
        )
        self.assertEqual(inv_over.available_quantity, 0)


class TestControllersAndWorkflows(unittest.TestCase):
    def setUp(self):
        self.mock_conn = MagicMock()
        self.mock_cursor = MagicMock()
        self.mock_conn.cursor.return_value.__enter__.return_value = self.mock_cursor

    def test_customer_registration_with_loyalty(self):
        # Setup mock responses
        # 1. Check existing email -> None
        # 2. Insert customer -> customer_id=1, dates
        # 3. Insert loyalty -> loyalty_account_id=10, dates
        self.mock_cursor.fetchone.side_effect = [
            None,
            (1, datetime.now(), datetime.now()),
            (10, datetime.now(), datetime.now()),
        ]

        controller = CustomerController(self.mock_conn)
        result = controller.register_customer(
            full_name="Alice Smith",
            email="alice@example.com",
            phone="+27821112233",
            opt_in_loyalty=True,
        )

        self.assertEqual(result["status"], "SUCCESS")
        self.assertEqual(result["customer"].customer_id, 1)
        self.assertEqual(result["loyalty_account"].loyalty_account_id, 10)
        self.mock_conn.commit.assert_called()

    def test_order_checkout_insufficient_stock_rollback(self):
        # 1. Customer lookup -> Alice (id=1)
        # 2. Inventory row returns 2 available units, but customer requests 5
        self.mock_cursor.fetchone.side_effect = [
            (1, "alice@example.com", "Alice Smith", "+27821112233", datetime.now(), datetime.now()),
            (100, 1, 1, 2, 0, datetime.now()),  # inv: on_hand=2, reserved=0
        ]

        controller = OrderController(self.mock_conn)
        cart = [{"product_id": 1, "quantity": 5}]

        with self.assertRaises(InsufficientStockError):
            controller.checkout(
                customer_id=1,
                location_id=1,
                purchase_channel="WEB",
                currency_code="ZAR",
                cart_items=cart,
            )

        self.mock_conn.rollback.assert_called()

    def test_order_checkout_atomic_success(self):
        # 1. inv row for update: on_hand=10, reserved=0
        # 2. reserve_stock -> returning inventory_id=100
        # 3. catalog_repo.get_product_by_id -> (1, 1, 'SKU1', 'Laptop', 1000.00, True, date)
        # 4. sales_repo.create_order -> order_id=50, dates
        # 5. sales_repo.create_order_item -> order_item_id=200
        # 6. finance_repo.create_payment -> payment_id=300, date
        # 7. update_order_status -> order_id=50
        # 8. fulfill_reserved_stock -> inventory_id=100
        # 9. create_shipment -> shipment_id=400, date
        # 10. party_repo.get_loyalty_account_by_customer_id -> (10, 1, date, 'ACTIVE', date)
        # 11. party_repo.create_loyalty_transaction -> loyalty_transaction_id=500, date
        self.mock_cursor.fetchone.side_effect = [
            (1, "alice@example.com", "Alice Smith", "+27821112233", datetime.now(), datetime.now()),  # customer lookup
            (100, 1, 1, 10, 0, datetime.now()),  # inv for update
            (100,),  # reserve stock
            (1, 1, "SKU1", "Laptop", Decimal("1000.00"), True, datetime.now()),  # product lookup
            (50, datetime.now(), datetime.now()),  # create order
            (200,),  # create order item
            (300, datetime.now()),  # create payment
            (50,),  # update order status
            (100,),  # fulfill reserved stock
            (400, datetime.now()),  # create shipment
            (10, 1, datetime.now(), "ACTIVE", datetime.now()),  # loyalty lookup
            (500, datetime.now()),  # create loyalty tx
        ]

        controller = OrderController(self.mock_conn)
        cart = [{"product_id": 1, "quantity": 2, "discount": Decimal("0.00")}]

        res = controller.checkout(
            customer_id=1,
            location_id=1,
            purchase_channel="WEB",
            currency_code="ZAR",
            cart_items=cart,
            payment_method="CREDIT_CARD",
        )

        self.assertEqual(res["status"], "SUCCESS")
        self.assertEqual(res["order_id"], 50)
        self.assertEqual(res["total_amount"], Decimal("2000.00"))
        self.assertEqual(res["loyalty_points_awarded"], 200)  # 2000 // 10
        self.mock_conn.commit.assert_called()


if __name__ == "__main__":
    unittest.main()
