from datetime import datetime
from sqlalchemy import BigInteger, ForeignKey, String, DateTime, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import Mapped,mapped_column
from app.db.base import Base,IdMixin,TimestampMixin

class SellerBooking(IdMixin,TimestampMixin,Base):
    __tablename__='seller_bookings'
    __table_args__=(UniqueConstraint('engagement_id',name='uq_seller_bookings_engagement'),UniqueConstraint('user_id','request_key',name='uq_seller_bookings_request'),CheckConstraint('ends_at > starts_at',name='ordered'),CheckConstraint("status IN ('SCHEDULED','CANCELLED')",name='status'))
    user_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'),index=True)
    engagement_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('creative_engagements.id',ondelete='RESTRICT'))
    starts_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),index=True)
    ends_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    status:Mapped[str]=mapped_column(String(12),default='SCHEDULED')
    request_key:Mapped[str]=mapped_column(String(36))
    fingerprint:Mapped[str]=mapped_column(String(64))
