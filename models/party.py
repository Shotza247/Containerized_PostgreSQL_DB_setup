from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Optional


@dataclass
class Customer:
    email: str
    full_name: str
    phone: Optional[str] = None
    customer_id: Optional[int] = None
    registered_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class LoyaltyAccount:
    customer_id: int
    membership_status: str = "ACTIVE"
    loyalty_account_id: Optional[int] = None
    opted_in_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class LoyaltyTransaction:
    loyalty_account_id: int
    points_delta: int
    transaction_type: str  # 'EARN', 'REDEEM', 'ADJUSTMENT', 'EXPIRE'
    order_id: Optional[int] = None
    loyalty_transaction_id: Optional[int] = None
    occurred_at: Optional[datetime] = None
