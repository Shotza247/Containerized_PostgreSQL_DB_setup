from typing import Dict, Any, Optional
from models.party import Customer, LoyaltyAccount, LoyaltyTransaction
from repositories.party_repo import PartyRepository
from utils.logging_config import logger


class CustomerController:
    def __init__(self, connection):
        self.connection = connection
        self.party_repo = PartyRepository(connection)

    def register_customer(
        self, full_name: str, email: str, phone: Optional[str] = None, opt_in_loyalty: bool = True
    ) -> Dict[str, Any]:
        """Registers a new customer and optionally establishes an active loyalty account."""
        try:
            # Check if customer already exists
            existing = self.party_repo.get_customer_by_email(email)
            if existing:
                raise ValueError(f"Customer with email '{email}' already exists (ID: {existing.customer_id}).")

            customer = Customer(full_name=full_name, email=email, phone=phone)
            saved_customer = self.party_repo.create_customer(customer)

            loyalty = None
            if opt_in_loyalty and saved_customer.customer_id:
                loyalty = LoyaltyAccount(customer_id=saved_customer.customer_id, membership_status="ACTIVE")
                loyalty = self.party_repo.create_loyalty_account(loyalty)

            self.connection.commit()
            logger.info("Successfully registered customer: %s (ID: %s)", full_name, saved_customer.customer_id)
            return {
                "status": "SUCCESS",
                "customer": saved_customer,
                "loyalty_account": loyalty,
            }
        except Exception as e:
            self.connection.rollback()
            logger.error("Failed to register customer '%s': %s", email, str(e))
            raise

    def get_customer_profile(self, customer_id: int) -> Optional[Dict[str, Any]]:
        """Retrieves customer details, loyalty status, and point balance."""
        customer = self.party_repo.get_customer_by_id(customer_id)
        if not customer:
            return None

        loyalty = self.party_repo.get_loyalty_account_by_customer_id(customer_id)
        balance = 0
        if loyalty and loyalty.loyalty_account_id:
            balance = self.party_repo.get_loyalty_balance(loyalty.loyalty_account_id)

        return {
            "customer": customer,
            "loyalty_account": loyalty,
            "points_balance": balance,
        }

    def award_points(self, customer_id: int, points: int, order_id: Optional[int] = None) -> Optional[LoyaltyTransaction]:
        """Awards loyalty points to the customer's loyalty account."""
        if points <= 0:
            raise ValueError("Awarded points must be greater than zero.")

        loyalty = self.party_repo.get_loyalty_account_by_customer_id(customer_id)
        if not loyalty or loyalty.membership_status != "ACTIVE" or not loyalty.loyalty_account_id:
            logger.warning("No active loyalty account found for customer ID: %s", customer_id)
            return None

        tx = LoyaltyTransaction(
            loyalty_account_id=loyalty.loyalty_account_id,
            order_id=order_id,
            points_delta=points,
            transaction_type="EARN",
        )
        saved_tx = self.party_repo.create_loyalty_transaction(tx)
        self.connection.commit()
        return saved_tx
