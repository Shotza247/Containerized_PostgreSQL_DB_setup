from decimal import Decimal
from typing import List, Dict, Any, Optional
from datetime import datetime

from models.sales import CustomerOrder, OrderItem, Shipment
from models.finance import Payment
from models.party import LoyaltyTransaction
from repositories.sales_repo import SalesRepository
from repositories.inventory_repo import InventoryRepository
from repositories.catalog_repo import CatalogRepository
from repositories.finance_repo import FinanceRepository
from repositories.party_repo import PartyRepository
from utils.logging_config import logger
from utils.lineage import default_emitter, build_dataset_object


class CheckoutError(Exception):
    """Base exception for all checkout transaction failures."""
    pass


class InsufficientStockError(CheckoutError):
    """Raised when requested product quantity exceeds available unreserved stock."""
    pass


class EmptyCartError(CheckoutError):
    """Raised when checkout is attempted with no items."""
    pass


class InvalidProductError(CheckoutError):
    """Raised when a product ID does not exist or is marked inactive."""
    pass


class InvalidChannelConfigurationError(CheckoutError):
    """Raised when channel requirements (e.g. store location or invalid channel enum) are violated."""
    pass


class InvalidCurrencyError(CheckoutError):
    """Raised when currency code violates ISO-4217 (3-character format)."""
    pass


class InvalidDiscountError(CheckoutError):
    """Raised when discount is negative or exceeds line total."""
    pass


class CustomerNotFoundError(CheckoutError):
    """Raised when customer_id does not exist in party.customer."""
    pass


class StockReservationError(CheckoutError):
    """Raised when atomic inventory reservation update fails."""
    pass


class OrderController:
    def __init__(self, connection):
        self.connection = connection
        self.sales_repo = SalesRepository(connection)
        self.inventory_repo = InventoryRepository(connection)
        self.catalog_repo = CatalogRepository(connection)
        self.finance_repo = FinanceRepository(connection)
        self.party_repo = PartyRepository(connection)

    def checkout(
        self,
        customer_id: Optional[int],
        location_id: int,
        purchase_channel: str,
        currency_code: str,
        cart_items: List[Dict[str, Any]],  # [{"product_id": int, "quantity": int, "discount": Decimal}]
        payment_method: str = "CREDIT_CARD",
        provider_reference: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Executes an atomic checkout transaction with OpenLineage tracking:
        1. Validates channel, currency, discount, and location constraints.
        2. Idempotency guard: checks if idempotency_key has already been processed.
        3. Pessimistically locks stock rows (SELECT ... FOR UPDATE) and reserves stock.
        4. Creates CustomerOrder and OrderItem records.
        5. Processes and Captures Payment.
        6. Fulfills reserved stock and creates a Shipment.
        7. Awards loyalty points if customer has an active loyalty membership.
        8. Commits the transaction atomically or rolls back on any error.
        """
        if not cart_items:
            raise EmptyCartError("Cart cannot be empty for checkout.")

        allowed_channels = {"WEB", "APP", "STORE", "POS"}
        if purchase_channel.upper() not in allowed_channels:
            raise InvalidChannelConfigurationError(
                f"Invalid purchase channel '{purchase_channel}'. Must be one of: {', '.join(sorted(allowed_channels))}."
            )

        if len(currency_code) != 3:
            raise InvalidCurrencyError(f"Currency code '{currency_code}' is invalid; must be 3-letter ISO-4217 code.")

        if purchase_channel.upper() == "STORE" and not location_id:
            raise InvalidChannelConfigurationError("Store orders require a valid origin location ID.")

        # Customer existence check if customer_id is supplied
        if customer_id is not None:
            customer = self.party_repo.get_customer_by_id(customer_id)
            if not customer:
                raise CustomerNotFoundError(f"Customer ID {customer_id} does not exist.")

        # Idempotency Replay Guard: check if transaction with idempotency_key already exists
        if idempotency_key:
            existing_payment = self.finance_repo.get_payment_by_provider_reference(idempotency_key)
            if existing_payment:
                existing_order = self.sales_repo.get_order_by_id(existing_payment.order_id)
                logger.info(
                    "Idempotent checkout replay detected for idempotency key '%s'. Returning Order #%s.",
                    idempotency_key,
                    existing_payment.order_id,
                )
                return {
                    "status": "REPLAY",
                    "is_idempotent_replay": True,
                    "order_id": existing_payment.order_id,
                    "order": existing_order,
                    "payment": existing_payment,
                    "total_amount": existing_payment.amount,
                }

        # Lineage Datasets
        lineage_inputs = [
            build_dataset_object("catalog.product", description="Product pricing and active status"),
            build_dataset_object("inventory.inventory", description="Location inventory availability"),
        ]
        lineage_outputs = [
            build_dataset_object("sales.customer_order", description="Confirmed customer order header"),
            build_dataset_object("sales.order_item", description="Confirmed order line items"),
            build_dataset_object("finance.payment", description="Captured order payment record"),
            build_dataset_object("sales.shipment", description="Generated dispatch shipment"),
            build_dataset_object("party.loyalty_transaction", description="Loyalty points reward ledger entry"),
        ]
        run_id = default_emitter.start_job(
            job_name="process_customer_checkout",
            inputs=lineage_inputs,
            outputs=lineage_outputs,
            job_description="Synchronous atomic checkout transaction: lock, reserve, capture payment, fulfill stock, and earn points",
        )

        try:
            order_items_to_create: List[OrderItem] = []
            total_amount = Decimal("0.00")

            # 1. Lock and Reserve stock for all items
            for item in cart_items:
                p_id = item["product_id"]
                qty = item["quantity"]
                discount = Decimal(str(item.get("discount", "0.00")))

                if qty <= 0:
                    raise CheckoutError(f"Quantity for product {p_id} must be greater than zero.")

                # Pessimistic locking of inventory row
                inv = self.inventory_repo.get_inventory_for_update(p_id, location_id)
                if not inv or inv.available_quantity < qty:
                    available = inv.available_quantity if inv else 0
                    raise InsufficientStockError(
                        f"Insufficient stock for Product ID {p_id} at Location {location_id}. "
                        f"Requested: {qty}, Available: {available}"
                    )

                # Reserve stock
                reserved = self.inventory_repo.reserve_stock(p_id, location_id, qty)
                if not reserved:
                    raise StockReservationError(f"Failed to atomically reserve {qty} units for Product ID {p_id}.")

                # Fetch product pricing
                product = self.catalog_repo.get_product_by_id(p_id)
                if not product or not product.is_active:
                    raise InvalidProductError(f"Product ID {p_id} is invalid or inactive.")

                unit_price = product.current_list_price
                if discount < Decimal("0.00") or discount > (Decimal(qty) * unit_price):
                    raise InvalidDiscountError(
                        f"Discount amount R{discount} cannot be negative or exceed line total R{Decimal(qty) * unit_price}."
                    )

                line_item = OrderItem(
                    product_id=p_id,
                    quantity=qty,
                    unit_price_at_sale=unit_price,
                    discount_amount=discount,
                )
                order_items_to_create.append(line_item)
                total_amount += line_item.line_total

            # 2. Create Order in sales schema
            order = CustomerOrder(
                customer_id=customer_id,
                origin_location_id=location_id,
                purchase_channel=purchase_channel,
                currency_code=currency_code,
                order_status="PENDING_PAYMENT",
                items=order_items_to_create,
            )
            saved_order = self.sales_repo.create_order(order)
            assert saved_order.order_id is not None

            # 3. Create & Capture Payment in finance schema
            active_provider_ref = idempotency_key or provider_reference or f"AUTH-{int(datetime.now().timestamp() * 1000)}"
            payment = Payment(
                order_id=saved_order.order_id,
                amount=total_amount,
                currency_code=currency_code,
                payment_method=payment_method,
                payment_status="CAPTURED",
                processed_at=datetime.now(),
                provider_reference=active_provider_ref,
            )
            saved_payment = self.finance_repo.create_payment(payment)

            # 4. Advance Order status to PAID
            self.sales_repo.update_order_status(saved_order.order_id, "PAID")
            saved_order.order_status = "PAID"

            # 5. Fulfill reserved stock and create Shipment
            for item in order_items_to_create:
                self.inventory_repo.fulfill_reserved_stock(item.product_id, location_id, item.quantity)

            shipment = Shipment(
                order_id=saved_order.order_id,
                dispatch_location_id=location_id,
                shipment_status="PENDING",
                tracking_reference=f"TRK-{saved_order.order_id}-{int(datetime.now().timestamp())}",
            )
            saved_shipment = self.sales_repo.create_shipment(shipment)

            # 6. Award Loyalty Points if customer has an active loyalty account
            points_awarded = 0
            if customer_id:
                loyalty = self.party_repo.get_loyalty_account_by_customer_id(customer_id)
                if loyalty and loyalty.membership_status == "ACTIVE" and loyalty.loyalty_account_id:
                    # 1 point per 10 currency units spent
                    points_awarded = int(total_amount // Decimal("10"))
                    if points_awarded > 0:
                        tx = LoyaltyTransaction(
                            loyalty_account_id=loyalty.loyalty_account_id,
                            order_id=saved_order.order_id,
                            points_delta=points_awarded,
                            transaction_type="EARN",
                        )
                        self.party_repo.create_loyalty_transaction(tx)

            # 7. Commit atomic transaction
            self.connection.commit()
            default_emitter.complete_job(
                job_name="process_customer_checkout",
                run_id=run_id,
                inputs=lineage_inputs,
                outputs=lineage_outputs,
            )
            logger.info(
                "Order #%s placed successfully. Total: %s %s. Payment ID: %s. Shipment ID: %s.",
                saved_order.order_id,
                total_amount,
                currency_code,
                saved_payment.payment_id,
                saved_shipment.shipment_id,
            )

            return {
                "status": "SUCCESS",
                "order_id": saved_order.order_id,
                "order": saved_order,
                "payment": saved_payment,
                "shipment": saved_shipment,
                "loyalty_points_awarded": points_awarded,
                "total_amount": total_amount,
            }

        except Exception as e:
            self.connection.rollback()
            error_type = type(e).__name__
            default_emitter.fail_job(
                job_name="process_customer_checkout",
                run_id=run_id,
                error_message=f"[{error_type}] {str(e)}",
                inputs=lineage_inputs,
                outputs=lineage_outputs,
            )
            logger.error("Checkout transaction aborted and rolled back [%s]: %s", error_type, str(e))
            raise

    def get_order_details(self, order_id: int) -> Optional[Dict[str, Any]]:
        order = self.sales_repo.get_order_by_id(order_id)
        if not order:
            return None
        payments = self.finance_repo.get_payments_by_order_id(order_id)
        shipments = self.sales_repo.get_shipments_by_order_id(order_id)
        return {
            "order": order,
            "payments": payments,
            "shipments": shipments,
        }
