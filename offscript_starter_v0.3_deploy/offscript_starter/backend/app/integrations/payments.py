from abc import ABC, abstractmethod
from decimal import Decimal

class PaymentGateway(ABC):
    @abstractmethod
    async def create_payment_link(self, amount: Decimal, currency: str, booking_ref: str) -> dict:
        raise NotImplementedError

    @abstractmethod
    def verify_webhook(self, raw_body: bytes, signature: str) -> bool:
        raise NotImplementedError

# Pay-at-property is a booking payment mode, not an online gateway transaction.
# Keep it separately labelled and apply property-specific deposit/cancellation policies.
