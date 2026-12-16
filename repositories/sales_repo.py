from decimal import Decimal
from typing import List, Optional
from models.sales import CustomerOrder, OrderItem, Shipment


class SalesRepository:
    def __init__(self, connection):
        self.connection = connection

    # Order operations
    def create_order(self, order: CustomerOrder) -> CustomerOrder:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO sales.customer_order (
                    customer_id, origin_location_id, purchase_channel, order_status, currency_code
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING order_id, ordered_at, updated_at;
                """,
                (
                    order.customer_id,
                    order.origin_location_id,
                    order.purchase_channel,
                    order.order_status,
                    order.currency_code,
                ),
            )
            row = cursor.fetchone()
            order.order_id = row[0]
            order.ordered_at = row[1]
            order.updated_at = row[2]

            # If items are present, insert them in the same transaction
            if order.items:
                for item in order.items:
                    item.order_id = order.order_id
                    cursor.execute(
                        """
                        INSERT INTO sales.order_item (
                            order_id, product_id, quantity, unit_price_at_sale, discount_amount
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING order_item_id;
                        """,
                        (
                            item.order_id,
                            item.product_id,
                            item.quantity,
                            item.unit_price_at_sale,
                            item.discount_amount,
                        ),
                    )
                    item.order_item_id = cursor.fetchone()[0]

            return order

    def get_order_by_id(self, order_id: int) -> Optional[CustomerOrder]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT order_id, customer_id, origin_location_id, purchase_channel, ordered_at, order_status, currency_code, updated_at
                FROM sales.customer_order
                WHERE order_id = %s;
                """,
                (order_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None

            order = CustomerOrder(
                order_id=row[0],
                customer_id=row[1],
                origin_location_id=row[2],
                purchase_channel=row[3],
                ordered_at=row[4],
                order_status=row[5],
                currency_code=row[6],
                updated_at=row[7],
            )

            # Fetch order items
            cursor.execute(
                """
                SELECT order_item_id, order_id, product_id, quantity, unit_price_at_sale, discount_amount
                FROM sales.order_item
                WHERE order_id = %s
                ORDER BY order_item_id;
                """,
                (order_id,),
            )
            items = []
            for item_row in cursor.fetchall():
                items.append(
                    OrderItem(
                        order_item_id=item_row[0],
                        order_id=item_row[1],
                        product_id=item_row[2],
                        quantity=item_row[3],
                        unit_price_at_sale=Decimal(str(item_row[4])),
                        discount_amount=Decimal(str(item_row[5])),
                    )
                )
            order.items = items
            return order

    def update_order_status(self, order_id: int, new_status: str) -> bool:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE sales.customer_order
                SET order_status = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE order_id = %s
                RETURNING order_id;
                """,
                (new_status, order_id),
            )
            return cursor.fetchone() is not None

    def list_orders_by_customer(self, customer_id: int) -> List[CustomerOrder]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT order_id, customer_id, origin_location_id, purchase_channel, ordered_at, order_status, currency_code, updated_at
                FROM sales.customer_order
                WHERE customer_id = %s
                ORDER BY ordered_at DESC;
                """,
                (customer_id,),
            )
            return [
                CustomerOrder(
                    order_id=r[0],
                    customer_id=r[1],
                    origin_location_id=r[2],
                    purchase_channel=r[3],
                    ordered_at=r[4],
                    order_status=r[5],
                    currency_code=r[6],
                    updated_at=r[7],
                )
                for r in cursor.fetchall()
            ]

    # Shipment operations
    def create_shipment(self, shipment: Shipment) -> Shipment:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO sales.shipment (
                    order_id, dispatch_location_id, shipment_status, tracking_reference, dispatched_at, delivered_at
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING shipment_id, updated_at;
                """,
                (
                    shipment.order_id,
                    shipment.dispatch_location_id,
                    shipment.shipment_status,
                    shipment.tracking_reference,
                    shipment.dispatched_at,
                    shipment.delivered_at,
                ),
            )
            row = cursor.fetchone()
            shipment.shipment_id = row[0]
            shipment.updated_at = row[1]
            return shipment

    def get_shipments_by_order_id(self, order_id: int) -> List[Shipment]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT shipment_id, order_id, dispatch_location_id, shipment_status, tracking_reference, dispatched_at, delivered_at, updated_at
                FROM sales.shipment
                WHERE order_id = %s;
                """,
                (order_id,),
            )
            return [
                Shipment(
                    shipment_id=r[0],
                    order_id=r[1],
                    dispatch_location_id=r[2],
                    shipment_status=r[3],
                    tracking_reference=r[4],
                    dispatched_at=r[5],
                    delivered_at=r[6],
                    updated_at=r[7],
                )
                for r in cursor.fetchall()
            ]
