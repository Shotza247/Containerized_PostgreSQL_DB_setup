from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from models.finance import Payment


class FinanceRepository:
    def __init__(self, connection):
        self.connection = connection

    def create_payment(self, payment: Payment) -> Payment:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO finance.payment (
                    order_id, amount, currency_code, payment_status, payment_method, processed_at, provider_reference
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING payment_id, updated_at;
                """,
                (
                    payment.order_id,
                    payment.amount,
                    payment.currency_code,
                    payment.payment_status,
                    payment.payment_method,
                    payment.processed_at or datetime.now(),
                    payment.provider_reference,
                ),
            )
            row = cursor.fetchone()
            payment.payment_id = row[0]
            payment.updated_at = row[1]
            return payment

    def get_payment_by_id(self, payment_id: int) -> Optional[Payment]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT payment_id, order_id, amount, currency_code, payment_status, payment_method, processed_at, provider_reference, updated_at
                FROM finance.payment
                WHERE payment_id = %s;
                """,
                (payment_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return Payment(
                payment_id=row[0],
                order_id=row[1],
                amount=Decimal(str(row[2])),
                currency_code=row[3],
                payment_status=row[4],
                payment_method=row[5],
                processed_at=row[6],
                provider_reference=row[7],
                updated_at=row[8],
            )

    def get_payments_by_order_id(self, order_id: int) -> List[Payment]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT payment_id, order_id, amount, currency_code, payment_status, payment_method, processed_at, provider_reference, updated_at
                FROM finance.payment
                WHERE order_id = %s;
                """,
                (order_id,),
            )
            return [
                Payment(
                    payment_id=r[0],
                    order_id=r[1],
                    amount=Decimal(str(r[2])),
                    currency_code=r[3],
                    payment_status=r[4],
                    payment_method=r[5],
                    processed_at=r[6],
                    provider_reference=r[7],
                    updated_at=r[8],
                )
                for r in cursor.fetchall()
            ]

    def get_payment_by_provider_reference(self, provider_reference: str) -> Optional[Payment]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT payment_id, order_id, amount, currency_code, payment_status, payment_method, processed_at, provider_reference, updated_at
                FROM finance.payment
                WHERE provider_reference = %s
                ORDER BY payment_id DESC
                LIMIT 1;
                """,
                (provider_reference,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return Payment(
                payment_id=row[0],
                order_id=row[1],
                amount=Decimal(str(row[2])),
                currency_code=row[3],
                payment_status=row[4],
                payment_method=row[5],
                processed_at=row[6],
                provider_reference=row[7],
                updated_at=row[8],
            )

    def update_payment_status(self, payment_id: int, new_status: str) -> bool:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE finance.payment
                SET payment_status = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE payment_id = %s
                RETURNING payment_id;
                """,
                (new_status, payment_id),
            )
            return cursor.fetchone() is not None
