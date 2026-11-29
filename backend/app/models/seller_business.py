"""User-owned business, with separate business and identity verification."""
from datetime import datetime
from sqlalchemy import BigInteger, ForeignKey, JSON, String, Integer, DateTime, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, TimestampMixin

class SellerBusiness(TimestampMixin,Base):
    __tablename__='seller_businesses'
    __table_args__=(
        CheckConstraint("review_status IN ('DRAFT','PENDING_REVIEW','APPROVED','REJECTED','SUSPENDED')",name='review_status'),
        CheckConstraint('review_version >= 0',name='review_version'),
        CheckConstraint("review_status NOT IN ('REJECTED','SUSPENDED') OR length(trim(review_reason)) > 0 AND review_reason IS NOT NULL",name='review_reason'),
        CheckConstraint('(reviewer_id IS NULL) = (reviewed_at IS NULL)',name='reviewer_pair'),
        CheckConstraint("review_status NOT IN ('APPROVED','REJECTED','SUSPENDED') OR reviewer_id IS NOT NULL",name='review_authority'),
        CheckConstraint('reviewer_id IS NULL OR reviewer_id <> user_id',name='no_self_review'))
    user_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'),primary_key=True)
    details:Mapped[dict]=mapped_column(JSON,default=dict)
    gst:Mapped[dict]=mapped_column(JSON,default=dict)
    media:Mapped[dict]=mapped_column(JSON,default=dict)
    availability:Mapped[dict]=mapped_column(JSON,default=dict)
    review_status:Mapped[str]=mapped_column(String(24),default='DRAFT',server_default='DRAFT')
    review_version:Mapped[int]=mapped_column(Integer,default=0,server_default='0')
    review_reason:Mapped[str|None]=mapped_column(String(1200))
    submitted_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    reviewed_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    reviewer_id:Mapped[int|None]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'))
