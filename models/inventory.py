from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Location:
    location_name: str
    location_type: str  # 'STORE', 'WAREHOUSE'
    country_code: str
    timezone: str
    location_id: Optional[int] = None
    updated_at: Optional[datetime] = None


@dataclass
class InventoryItem:
    product_id: int
    location_id: int
    quantity_on_hand: int = 0
    quantity_reserved: int = 0
    inventory_id: Optional[int] = None
    updated_at: Optional[datetime] = None

    @property
    def available_quantity(self) -> int:
        return max(0, self.quantity_on_hand - self.quantity_reserved)
