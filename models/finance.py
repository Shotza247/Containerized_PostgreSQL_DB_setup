from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Optional


@dataclass
class Payment:
    order_id: int
    amount: Decimal
    currency_code: str
    payment_method: str  # e.g., 'CREDIT_CARD', 'EFT', 'CASH'
    payment_status: str = "PENDING"  # 'PENDING','AUTHORIZED','CAPTURED','FAILED','VOIDED','REFUNDED'
    processed_at: Optional[datetime] = None
    provider_reference: Optional[str] = None
    payment_id: Optional[int] = None
    updated_at: Optional[datetime] = None
