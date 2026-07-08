from datetime import datetime
import enum

from sqlalchemy import (
    BigInteger, Boolean, DateTime, Float,
    ForeignKey, Integer, String,
    Enum as SQLEnum, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .engine import Base


class EventType(enum.Enum):
    REGULAR = "regular"
    VIP     = "vip"


class PaymentStatus(enum.Enum):
    PENDING   = "pending"
    CONFIRMED = "confirmed"
    REJECTED  = "rejected"


class User(Base):
    __tablename__ = "users"

    user_id:     Mapped[int]          = mapped_column(BigInteger, primary_key=True)
    username:    Mapped[str | None]   = mapped_column(String(64),  nullable=True)
    full_name:   Mapped[str]          = mapped_column(String(256), nullable=False)
    balance:     Mapped[float]        = mapped_column(Float,   default=0.0)
    is_blocked:  Mapped[bool]         = mapped_column(Boolean, default=False)
    joined_at:   Mapped[datetime]     = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_active: Mapped[datetime]     = mapped_column(DateTime(timezone=True), server_default=func.now())

    events:   Mapped[list["Event"]]   = relationship("Event",   back_populates="creator",  cascade="all, delete-orphan")
    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="user",     cascade="all, delete-orphan")


class Event(Base):
    __tablename__ = "events"

    id:          Mapped[int]        = mapped_column(Integer, primary_key=True, autoincrement=True)
    creator_id:  Mapped[int]        = mapped_column(BigInteger, ForeignKey("users.user_id", ondelete="CASCADE"))
    event_name:  Mapped[str]        = mapped_column(String(256))
    event_type:  Mapped[EventType]  = mapped_column(SQLEnum(EventType, native_enum=False), default=EventType.REGULAR)
    is_finished: Mapped[bool]       = mapped_column(Boolean, default=False)
    created_at:  Mapped[datetime]   = mapped_column(DateTime(timezone=True), server_default=func.now())

    creator:      Mapped["User"]             = relationship("User",        back_populates="events")
    participants: Mapped[list["Participant"]] = relationship("Participant", back_populates="event", cascade="all, delete-orphan")


class Participant(Base):
    """
    Tadbir ishtirokchisi.
    - telegram_user_id: agar bot bilan avval gaplashgan bo'lsa (xabar uchun)
    - telegram_username: ko'rsatish uchun
    """
    __tablename__ = "participants"

    id:                 Mapped[int]        = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id:           Mapped[int]        = mapped_column(Integer, ForeignKey("events.id", ondelete="CASCADE"))
    # Ishtirokchi ma'lumotlari
    full_name:          Mapped[str]        = mapped_column(String(256))
    telegram_username:  Mapped[str]        = mapped_column(String(64))    # @ siz
    telegram_user_id:   Mapped[int | None] = mapped_column(BigInteger, nullable=True)  # xabar yuborish uchun
    # Sovg'a manzili (draw dan keyin to'ldiriladi)
    target_username:    Mapped[str | None] = mapped_column(String(64),  nullable=True)
    target_full_name:   Mapped[str | None] = mapped_column(String(256), nullable=True)
    # Xabar holati: draw bo'lgach yuborilganmi?
    notification_sent:  Mapped[bool]       = mapped_column(Boolean, default=False)

    event: Mapped["Event"] = relationship("Event", back_populates="participants")


class Payment(Base):
    __tablename__ = "payments"

    id:              Mapped[int]             = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id:         Mapped[int]             = mapped_column(BigInteger, ForeignKey("users.user_id", ondelete="CASCADE"))
    amount:          Mapped[float]           = mapped_column(Float)
    status:          Mapped[PaymentStatus]   = mapped_column(SQLEnum(PaymentStatus, native_enum=False), default=PaymentStatus.PENDING)
    receipt_file_id: Mapped[str | None]      = mapped_column(String(256), nullable=True)
    admin_note:      Mapped[str | None]      = mapped_column(String(512), nullable=True)
    created_at:      Mapped[datetime]        = mapped_column(DateTime(timezone=True), server_default=func.now())
    confirmed_at:    Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="payments")


class BankCard(Base):
    __tablename__ = "bank_cards"

    id:          Mapped[int]        = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_number: Mapped[str]        = mapped_column(String(32))
    card_holder: Mapped[str]        = mapped_column(String(128))
    bank_name:   Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active:   Mapped[bool]       = mapped_column(Boolean, default=True)
    added_at:    Mapped[datetime]   = mapped_column(DateTime(timezone=True), server_default=func.now())


class SpendLog(Base):
    __tablename__ = "spend_logs"

    id:          Mapped[int]      = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id:     Mapped[int]      = mapped_column(BigInteger, ForeignKey("users.user_id", ondelete="CASCADE"))
    amount:      Mapped[float]    = mapped_column(Float)
    description: Mapped[str]      = mapped_column(String(256))
    created_at:  Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
