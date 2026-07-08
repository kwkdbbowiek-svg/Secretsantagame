from .start import router as start_router
from .event_creation import router as event_router
from .admin import router as admin_router
from .payment import router as payment_router

__all__ = ["start_router", "event_router", "admin_router", "payment_router"]
