from typing import List, Optional
from models.party import Customer, LoyaltyAccount, LoyaltyTransaction


class PartyRepository:
    def __init__(self, connection):
        self.connection = connection

    # Customer operations
    def create_customer(self, customer: Customer) -> Customer:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO party.customer (email, full_name, phone)
                VALUES (%s, %s, %s)
                RETURNING customer_id, registered_at, updated_at;
                """,
                (customer.email, customer.full_name, customer.phone),
            )
            row = cursor.fetchone()
            customer.customer_id = row[0]
            customer.registered_at = row[1]
            customer.updated_at = row[2]
            return customer

    def get_customer_by_id(self, customer_id: int) -> Optional[Customer]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT customer_id, email, full_name, phone, registered_at, updated_at
                FROM party.customer
                WHERE customer_id = %s;
                """,
                (customer_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return Customer(
                customer_id=row[0],
                email=row[1],
                full_name=row[2],
                phone=row[3],
                registered_at=row[4],
                updated_at=row[5],
            )

    def get_customer_by_email(self, email: str) -> Optional[Customer]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT customer_id, email, full_name, phone, registered_at, updated_at
                FROM party.customer
                WHERE lower(email) = lower(%s);
                """,
                (email,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return Customer(
                customer_id=row[0],
                email=row[1],
                full_name=row[2],
                phone=row[3],
                registered_at=row[4],
                updated_at=row[5],
            )

    def list_customers(self, limit: int = 50, offset: int = 0) -> List[Customer]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT customer_id, email, full_name, phone, registered_at, updated_at
                FROM party.customer
                ORDER BY customer_id
                LIMIT %s OFFSET %s;
                """,
                (limit, offset),
            )
            rows = cursor.fetchall()
            return [
                Customer(
                    customer_id=r[0],
                    email=r[1],
                    full_name=r[2],
                    phone=r[3],
                    registered_at=r[4],
                    updated_at=r[5],
                )
                for r in rows
            ]

    # Loyalty Account operations
    def create_loyalty_account(self, loyalty: LoyaltyAccount) -> LoyaltyAccount:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO party.loyalty_account (customer_id, membership_status)
                VALUES (%s, %s)
                RETURNING loyalty_account_id, opted_in_at, updated_at;
                """,
                (loyalty.customer_id, loyalty.membership_status),
            )
            row = cursor.fetchone()
            loyalty.loyalty_account_id = row[0]
            loyalty.opted_in_at = row[1]
            loyalty.updated_at = row[2]
            return loyalty

    def get_loyalty_account_by_customer_id(self, customer_id: int) -> Optional[LoyaltyAccount]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT loyalty_account_id, customer_id, opted_in_at, membership_status, updated_at
                FROM party.loyalty_account
                WHERE customer_id = %s;
                """,
                (customer_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return LoyaltyAccount(
                loyalty_account_id=row[0],
                customer_id=row[1],
                opted_in_at=row[2],
                membership_status=row[3],
                updated_at=row[4],
            )

    # Loyalty Transactions
    def create_loyalty_transaction(self, tx: LoyaltyTransaction) -> LoyaltyTransaction:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO party.loyalty_transaction (
                    loyalty_account_id, order_id, points_delta, transaction_type
                )
                VALUES (%s, %s, %s, %s)
                RETURNING loyalty_transaction_id, occurred_at;
                """,
                (tx.loyalty_account_id, tx.order_id, tx.points_delta, tx.transaction_type),
            )
            row = cursor.fetchone()
            tx.loyalty_transaction_id = row[0]
            tx.occurred_at = row[1]
            return tx

    def get_loyalty_balance(self, loyalty_account_id: int) -> int:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COALESCE(SUM(points_delta), 0)
                FROM party.loyalty_transaction
                WHERE loyalty_account_id = %s;
                """,
                (loyalty_account_id,),
            )
            row = cursor.fetchone()
            return int(row[0]) if row else 0
