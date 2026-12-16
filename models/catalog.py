from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Optional


@dataclass
class Category:
    category_name: str
    category_id: Optional[int] = None
    updated_at: Optional[datetime] = None


@dataclass
class Product:
    category_id: int
    sku: str
    product_name: str
    current_list_price: Decimal
    is_active: bool = True
    product_id: Optional[int] = None
    updated_at: Optional[datetime] = None


@dataclass
class Supplier:
    supplier_name: str
    contact_email: Optional[str] = None
    supplier_id: Optional[int] = None
    updated_at: Optional[datetime] = None


@dataclass
class ProductSupplier:
    product_id: int
    supplier_id: int
    supplier_product_code: Optional[str] = None
    product_supplier_id: Optional[int] = None
