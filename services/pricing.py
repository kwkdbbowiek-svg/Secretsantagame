"""
Narxlash tizimi va balansdan pul yechish
"""

from database.models import EventType, User, SpendLog
from sqlalchemy.ext.asyncio import AsyncSession


# ──────────────────────────────────────────────────────────────────────────────
# Narxlar (so'm)
# ──────────────────────────────────────────────────────────────────────────────

PRICES = {
    # Tadbir yaratish narxi
    "event_create_regular": 1000.0,   # Oddiy guruh
    "event_create_vip": 3000.0,       # VIP guruh
    
    # Ishtirokchi qo'shish narxi
    "participant_add_regular": 200.0,  # Oddiy guruhga
    "participant_add_vip": 300.0,      # VIP guruhga
}


def get_event_creation_price(event_type: EventType) -> float:
    """Tadbir yaratish narxini qaytaradi"""
    if event_type == EventType.VIP:
        return PRICES["event_create_vip"]
    return PRICES["event_create_regular"]


def get_participant_add_price(event_type: EventType) -> float:
    """Ishtirokchi qo'shish narxini qaytaradi"""
    if event_type == EventType.VIP:
        return PRICES["participant_add_vip"]
    return PRICES["participant_add_regular"]


async def deduct_balance(
    session: AsyncSession,
    user: User,
    amount: float,
    description: str
) -> tuple[bool, str]:
    """
    Foydalanuvchi balansidan pul yechadi.
    
    Returns:
        (success: bool, message: str)
    """
    if user.balance < amount:
        return False, f"❌ Balansingizda mablag' yetarli emas!\n\nKerak: {amount:,.0f} so'm\nMavjud: {user.balance:,.0f} so'm"
    
    user.balance -= amount
    
    # Sarflangan pulni logga yozish
    log = SpendLog(
        user_id=user.user_id,
        amount=amount,
        description=description
    )
    session.add(log)
    await session.flush()
    
    return True, f"✅ Balansingizdan {amount:,.0f} so'm yechildi."
