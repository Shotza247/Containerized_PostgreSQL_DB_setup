from typing import List, Optional
from models.inventory import Location, InventoryItem


class InventoryRepository:
    def __init__(self, connection):
        self.connection = connection

    # Location operations
    def create_location(self, loc: Location) -> Location:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO inventory.location (location_name, location_type, country_code, timezone)
                VALUES (%s, %s, %s, %s)
                RETURNING location_id, updated_at;
                """,
                (loc.location_name, loc.location_type, loc.country_code, loc.timezone),
            )
            row = cursor.fetchone()
            loc.location_id = row[0]
            loc.updated_at = row[1]
            return loc

    def get_location_by_id(self, location_id: int) -> Optional[Location]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT location_id, location_name, location_type, country_code, timezone, updated_at
                FROM inventory.location
                WHERE location_id = %s;
                """,
                (location_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return Location(
                location_id=row[0],
                location_name=row[1],
                location_type=row[2],
                country_code=row[3],
                timezone=row[4],
                updated_at=row[5],
            )

    def list_locations(self) -> List[Location]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT location_id, location_name, location_type, country_code, timezone, updated_at
                FROM inventory.location
                ORDER BY location_id;
                """
            )
            return [
                Location(
                    location_id=r[0],
                    location_name=r[1],
                    location_type=r[2],
                    country_code=r[3],
                    timezone=r[4],
                    updated_at=r[5],
                )
                for r in cursor.fetchall()
            ]

    # Inventory Item operations
    def set_inventory(self, item: InventoryItem) -> InventoryItem:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO inventory.inventory (product_id, location_id, quantity_on_hand, quantity_reserved)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (product_id, location_id)
                DO UPDATE SET
                    quantity_on_hand = EXCLUDED.quantity_on_hand,
                    quantity_reserved = EXCLUDED.quantity_reserved,
                    updated_at = CURRENT_TIMESTAMP
                RETURNING inventory_id, updated_at;
                """,
                (item.product_id, item.location_id, item.quantity_on_hand, item.quantity_reserved),
            )
            row = cursor.fetchone()
            item.inventory_id = row[0]
            item.updated_at = row[1]
            return item

    def get_inventory(self, product_id: int, location_id: int) -> Optional[InventoryItem]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT inventory_id, product_id, location_id, quantity_on_hand, quantity_reserved, updated_at
                FROM inventory.inventory
                WHERE product_id = %s AND location_id = %s;
                """,
                (product_id, location_id),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return InventoryItem(
                inventory_id=row[0],
                product_id=row[1],
                location_id=row[2],
                quantity_on_hand=row[3],
                quantity_reserved=row[4],
                updated_at=row[5],
            )

    def get_inventory_for_update(self, product_id: int, location_id: int) -> Optional[InventoryItem]:
        """Pessimistic row lock (SELECT ... FOR UPDATE) inside an open transaction."""
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT inventory_id, product_id, location_id, quantity_on_hand, quantity_reserved, updated_at
                FROM inventory.inventory
                WHERE product_id = %s AND location_id = %s
                FOR UPDATE;
                """,
                (product_id, location_id),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return InventoryItem(
                inventory_id=row[0],
                product_id=row[1],
                location_id=row[2],
                quantity_on_hand=row[3],
                quantity_reserved=row[4],
                updated_at=row[5],
            )

    def reserve_stock(self, product_id: int, location_id: int, quantity: int) -> bool:
        """Atomically reserve stock if available using row locking."""
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory.inventory
                SET quantity_reserved = quantity_reserved + %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE product_id = %s
                  AND location_id = %s
                  AND (quantity_on_hand - quantity_reserved) >= %s
                RETURNING inventory_id;
                """,
                (quantity, product_id, location_id, quantity),
            )
            return cursor.fetchone() is not None

    def release_stock(self, product_id: int, location_id: int, quantity: int) -> bool:
        """Atomically release reserved stock."""
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory.inventory
                SET quantity_reserved = GREATEST(0, quantity_reserved - %s),
                    updated_at = CURRENT_TIMESTAMP
                WHERE product_id = %s
                  AND location_id = %s
                RETURNING inventory_id;
                """,
                (quantity, product_id, location_id),
            )
            return cursor.fetchone() is not None

    def fulfill_reserved_stock(self, product_id: int, location_id: int, quantity: int) -> bool:
        """Deduct both on_hand and reserved stock upon fulfillment."""
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE inventory.inventory
                SET quantity_on_hand = quantity_on_hand - %s,
                    quantity_reserved = quantity_reserved - %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE product_id = %s
                  AND location_id = %s
                  AND quantity_reserved >= %s
                  AND quantity_on_hand >= %s
                RETURNING inventory_id;
                """,
                (quantity, quantity, product_id, location_id, quantity, quantity),
            )
            return cursor.fetchone() is not None

    def list_inventory_by_location(self, location_id: int) -> List[InventoryItem]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT inventory_id, product_id, location_id, quantity_on_hand, quantity_reserved, updated_at
                FROM inventory.inventory
                WHERE location_id = %s
                ORDER BY product_id;
                """,
                (location_id,),
            )
            return [
                InventoryItem(
                    inventory_id=r[0],
                    product_id=r[1],
                    location_id=r[2],
                    quantity_on_hand=r[3],
                    quantity_reserved=r[4],
                    updated_at=r[5],
                )
                for r in cursor.fetchall()
            ]
