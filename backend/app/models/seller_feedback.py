"""Private seller-to-platform feedback, separate from customer reviews."""
from sqlalchemy import BigInteger, ForeignKey, Integer, String, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, TimestampMixin
class SellerFeedback(TimestampMixin,Base):
    __tablename__='seller_feedback'
    __table_args__=(CheckConstraint('rating BETWEEN 1 AND 5',name='seller_feedback_rating'),)
    user_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'),primary_key=True)
    rating:Mapped[int]=mapped_column(Integer)
    comment:Mapped[str]=mapped_column(String(2000),default='')
