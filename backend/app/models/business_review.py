"""Append-only review history; PostgreSQL trigger rejects updates and deletes."""
from sqlalchemy import BigInteger, ForeignKey, String, Integer, CheckConstraint, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, IdMixin, CreatedMixin

class BusinessReviewEvent(IdMixin, CreatedMixin, Base):
    __tablename__ = 'business_review_events'
    __table_args__ = (
        UniqueConstraint('business_user_id','version',name='uq_business_review_events_version'),
        CheckConstraint('version > 0',name='version'),
        CheckConstraint("next_status IN ('DRAFT','PENDING_REVIEW','APPROVED','REJECTED','SUSPENDED')",name='next_status'),
    )
    business_user_id: Mapped[int] = mapped_column(BigInteger,ForeignKey('seller_businesses.user_id',ondelete='RESTRICT'),index=True)
    actor_id: Mapped[int] = mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'))
    action: Mapped[str] = mapped_column(String(40))
    previous_status: Mapped[str] = mapped_column(String(24))
    next_status: Mapped[str] = mapped_column(String(24))
    version: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(String(1200))
