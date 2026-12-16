from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import List, Optional


@dataclass
class OrderItem:
    product_id: int
    quantity: int
    unit_price_at_sale: Decimal
    discount_amount: Decimal = Decimal("0.00")
    order_id: Optional[int] = None
    order_item_id: Optional[int] = None

    @property
    def line_total(self) -> Decimal:
        return (Decimal(self.quantity) * self.unit_price_at_sale) - self.discount_amount


@dataclass
class CustomerOrder:
    purchase_channel: str  # 'WEB', 'APP', 'STORE'
    currency_code: str  # e.g., 'USD', 'ZAR', 'EUR'
    customer_id: Optional[int] = None  # None for guest orders
    origin_location_id: Optional[int] = None  # Mandatory if purchase_channel == 'STORE'
    order_status: str = "CREATED"  # 'CREATED','PENDING_PAYMENT','PAID','PROCESSING','SHIPPED','DELIVERED','CANCELLED','REFUNDED'
    order_id: Optional[int] = None
    ordered_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    items: List[OrderItem] = field(default_factory=list)

    @property
    def total_amount(self) -> Decimal:
        return sum((item.line_total for item in self.items), Decimal("0.00"))


@dataclass
class Shipment:
    order_id: int
    dispatch_location_id: int
    shipment_status: str = "PENDING"  # 'PENDING','DISPATCHED','IN_TRANSIT','DELIVERED','RETURNED','CANCELLED'
    tracking_reference: Optional[str] = None
    dispatched_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    shipment_id: Optional[int] = None
    updated_at: Optional[datetime] = None
