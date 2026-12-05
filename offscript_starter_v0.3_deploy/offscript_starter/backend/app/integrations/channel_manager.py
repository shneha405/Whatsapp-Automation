from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

@dataclass
class AvailabilityRequest:
    check_in: date
    check_out: date
    guests: int

@dataclass
class BookingRequest:
    property_id: str
    check_in: date
    check_out: date
    guests: int
    guest_name: str
    guest_phone: str

class ChannelManager(ABC):
    @abstractmethod
    async def availability(self, request: AvailabilityRequest) -> list[dict]:
        """Return live availability/rates from the provider. No mock data in production."""
        raise NotImplementedError

    @abstractmethod
    async def create_booking(self, request: BookingRequest) -> dict:
        """Create reservation and return provider booking ID/status."""
        raise NotImplementedError

# Implement a provider-specific adapter only after receiving official API documentation
# and sandbox credentials. Do not scrape the channel manager's website.
