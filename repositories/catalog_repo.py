from decimal import Decimal
from typing import List, Optional
from models.catalog import Category, Product, Supplier, ProductSupplier


class CatalogRepository:
    def __init__(self, connection):
        self.connection = connection

    # Category operations
    def create_category(self, category: Category) -> Category:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO catalog.category (category_name)
                VALUES (%s)
                RETURNING category_id, updated_at;
                """,
                (category.category_name,),
            )
            row = cursor.fetchone()
            category.category_id = row[0]
            category.updated_at = row[1]
            return category

    def get_category_by_id(self, category_id: int) -> Optional[Category]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT category_id, category_name, updated_at
                FROM catalog.category
                WHERE category_id = %s;
                """,
                (category_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return Category(category_id=row[0], category_name=row[1], updated_at=row[2])

    def list_categories(self) -> List[Category]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT category_id, category_name, updated_at
                FROM catalog.category
                ORDER BY category_name;
                """
            )
            return [Category(category_id=r[0], category_name=r[1], updated_at=r[2]) for r in cursor.fetchall()]

    # Product operations
    def create_product(self, product: Product) -> Product:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO catalog.product (category_id, sku, product_name, current_list_price, is_active)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING product_id, updated_at;
                """,
                (
                    product.category_id,
                    product.sku,
                    product.product_name,
                    product.current_list_price,
                    product.is_active,
                ),
            )
            row = cursor.fetchone()
            product.product_id = row[0]
            product.updated_at = row[1]
            return product

    def get_product_by_id(self, product_id: int) -> Optional[Product]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT product_id, category_id, sku, product_name, current_list_price, is_active, updated_at
                FROM catalog.product
                WHERE product_id = %s;
                """,
                (product_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return Product(
                product_id=row[0],
                category_id=row[1],
                sku=row[2],
                product_name=row[3],
                current_list_price=Decimal(str(row[4])),
                is_active=row[5],
                updated_at=row[6],
            )

    def get_product_by_sku(self, sku: str) -> Optional[Product]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT product_id, category_id, sku, product_name, current_list_price, is_active, updated_at
                FROM catalog.product
                WHERE sku = %s;
                """,
                (sku,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return Product(
                product_id=row[0],
                category_id=row[1],
                sku=row[2],
                product_name=row[3],
                current_list_price=Decimal(str(row[4])),
                is_active=row[5],
                updated_at=row[6],
            )

    def list_products(self, category_id: Optional[int] = None, active_only: bool = True) -> List[Product]:
        with self.connection.cursor() as cursor:
            query = "SELECT product_id, category_id, sku, product_name, current_list_price, is_active, updated_at FROM catalog.product WHERE 1=1"
            params = []
            if category_id is not None:
                query += " AND category_id = %s"
                params.append(category_id)
            if active_only:
                query += " AND is_active = TRUE"
            query += " ORDER BY product_id"
            cursor.execute(query, tuple(params))
            return [
                Product(
                    product_id=r[0],
                    category_id=r[1],
                    sku=r[2],
                    product_name=r[3],
                    current_list_price=Decimal(str(r[4])),
                    is_active=r[5],
                    updated_at=r[6],
                )
                for r in cursor.fetchall()
            ]

    # Supplier operations
    def create_supplier(self, supplier: Supplier) -> Supplier:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO catalog.supplier (supplier_name, contact_email)
                VALUES (%s, %s)
                RETURNING supplier_id, updated_at;
                """,
                (supplier.supplier_name, supplier.contact_email),
            )
            row = cursor.fetchone()
            supplier.supplier_id = row[0]
            supplier.updated_at = row[1]
            return supplier

    def link_product_supplier(self, link: ProductSupplier) -> ProductSupplier:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO catalog.product_supplier (product_id, supplier_id, supplier_product_code)
                VALUES (%s, %s, %s)
                RETURNING product_supplier_id;
                """,
                (link.product_id, link.supplier_id, link.supplier_product_code),
            )
            row = cursor.fetchone()
            link.product_supplier_id = row[0]
            return link
