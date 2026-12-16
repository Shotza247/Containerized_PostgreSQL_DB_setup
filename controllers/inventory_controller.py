from typing import List, Optional, Dict, Any
from models.inventory import Location, InventoryItem
from repositories.inventory_repo import InventoryRepository
from repositories.catalog_repo import CatalogRepository
from utils.logging_config import logger


class InventoryController:
    def __init__(self, connection):
        self.connection = connection
        self.inventory_repo = InventoryRepository(connection)
        self.catalog_repo = CatalogRepository(connection)

    def create_location(self, name: str, location_type: str, country_code: str, timezone: str) -> Location:
        if location_type not in ("STORE", "WAREHOUSE"):
            raise ValueError(f"Invalid location_type '{location_type}'. Must be 'STORE' or 'WAREHOUSE'.")
        loc = Location(
            location_name=name,
            location_type=location_type,
            country_code=country_code,
            timezone=timezone,
        )
        saved = self.inventory_repo.create_location(loc)
        self.connection.commit()
        logger.info("Created location: %s (ID: %s)", name, saved.location_id)
        return saved

    def list_locations(self) -> List[Location]:
        return self.inventory_repo.list_locations()

    def set_stock(self, product_id: int, location_id: int, quantity: int) -> InventoryItem:
        if quantity < 0:
            raise ValueError("Stock quantity cannot be negative.")
        item = InventoryItem(
            product_id=product_id,
            location_id=location_id,
            quantity_on_hand=quantity,
            quantity_reserved=0,
        )
        saved = self.inventory_repo.set_inventory(item)
        self.connection.commit()
        logger.info("Set stock for Product %s at Location %s: %s units", product_id, location_id, quantity)
        return saved

    def check_availability(self, product_id: int, location_id: int) -> Dict[str, Any]:
        item = self.inventory_repo.get_inventory(product_id, location_id)
        if not item:
            return {
                "product_id": product_id,
                "location_id": location_id,
                "quantity_on_hand": 0,
                "quantity_reserved": 0,
                "available": 0,
            }
        return {
            "product_id": product_id,
            "location_id": location_id,
            "quantity_on_hand": item.quantity_on_hand,
            "quantity_reserved": item.quantity_reserved,
            "available": item.available_quantity,
        }

    def list_location_inventory(self, location_id: int) -> List[InventoryItem]:
        return self.inventory_repo.list_inventory_by_location(location_id)
