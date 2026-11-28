"""User-owned business extension; legacy seller profiles remain unchanged."""
from sqlalchemy import BigInteger, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, TimestampMixin

class SellerBusiness(TimestampMixin, Base):
    __tablename__ = 'seller_businesses'
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id', ondelete='RESTRICT'), primary_key=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    gst: Mapped[dict] = mapped_column(JSON, default=dict)
    media: Mapped[dict] = mapped_column(JSON, default=dict)
    availability: Mapped[dict] = mapped_column(JSON,default=dict)
