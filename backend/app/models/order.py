from __future__ import annotations

from decimal import Decimal
from datetime import datetime
from uuid import UUID
from typing import TYPE_CHECKING
from sqlalchemy import Boolean, true, BigInteger, DateTime, CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, IdMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.seller_profile import SellerProfile
    from app.models.address import Address
    from app.models.order_item import OrderItem


class Order(IdMixin, TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("id", "seller_id", name="uq_orders_id_seller_id"),
        UniqueConstraint('buyer_id', 'idempotency_key', name='uq_orders_buyer_id_idempotency_key'),
        CheckConstraint('(idempotency_key IS NULL AND request_fingerprint IS NULL) OR '
                        '(idempotency_key IS NOT NULL AND request_fingerprint IS NOT NULL)', name='idempotency_pair'),
        CheckConstraint("status IN ('PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED','COMPLETED','DELIVERY_DISPUTED','CANCELLED','REJECTED')", name="status"),
        CheckConstraint("subtotal >= 0 AND subtotal != 'NaN'::numeric", name="subtotal"),
        CheckConstraint("delivery_fee >= 0 AND delivery_fee != 'NaN'::numeric", name="delivery_fee"),
        CheckConstraint("total_amount >= 0 AND total_amount != 'NaN'::numeric", name="total_amount"),
    )

    buyer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    seller_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("seller_profiles.id", ondelete="RESTRICT"), index=True)
    address_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("addresses.id", ondelete="RESTRICT"), index=True)
    idempotency_key: Mapped[UUID | None] = mapped_column(Uuid)
    request_fingerprint: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), server_default="PLACED")
    business_approval_required: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmation_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completion_source: Mapped[str | None] = mapped_column(String(32))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    delivery_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    buyer: Mapped[User] = relationship(back_populates="orders")
    seller: Mapped[SellerProfile] = relationship(back_populates="orders")
    address: Mapped[Address] = relationship(back_populates="orders")
    items: Mapped[list[OrderItem]] = relationship(back_populates="order", cascade="all, delete-orphan", passive_deletes=True)
