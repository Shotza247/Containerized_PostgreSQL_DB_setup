from decimal import Decimal
from typing import List, Optional
from models.catalog import Category, Product, Supplier, ProductSupplier
from repositories.catalog_repo import CatalogRepository
from utils.logging_config import logger


class CatalogController:
    def __init__(self, connection):
        self.connection = connection
        self.catalog_repo = CatalogRepository(connection)

    def create_category(self, name: str) -> Category:
        category = Category(category_name=name)
        saved = self.catalog_repo.create_category(category)
        self.connection.commit()
        logger.info("Created category: %s (ID: %s)", name, saved.category_id)
        return saved

    def create_product(
        self, category_id: int, sku: str, product_name: str, price: Decimal, is_active: bool = True
    ) -> Product:
        product = Product(
            category_id=category_id,
            sku=sku,
            product_name=product_name,
            current_list_price=Decimal(str(price)),
            is_active=is_active,
        )
        saved = self.catalog_repo.create_product(product)
        self.connection.commit()
        logger.info("Created product: %s [%s] (ID: %s)", product_name, sku, saved.product_id)
        return saved

    def get_product(self, sku_or_id: str) -> Optional[Product]:
        if str(sku_or_id).isdigit():
            return self.catalog_repo.get_product_by_id(int(sku_or_id))
        return self.catalog_repo.get_product_by_sku(str(sku_or_id))

    def list_products(self, category_id: Optional[int] = None) -> List[Product]:
        return self.catalog_repo.list_products(category_id=category_id)
