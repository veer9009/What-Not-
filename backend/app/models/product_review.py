from sqlalchemy import BigInteger,ForeignKey,String,Text,CheckConstraint,UniqueConstraint
from sqlalchemy.orm import Mapped,mapped_column
from app.db.base import Base,IdMixin,CreatedMixin
class ProductReview(IdMixin,CreatedMixin,Base):
    __tablename__='product_reviews'
    __table_args__=(UniqueConstraint('order_id','product_id',name='uq_product_reviews_transaction'),CheckConstraint('rating BETWEEN 1 AND 5',name='rating'))
    buyer_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'))
    order_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('orders.id',ondelete='RESTRICT'))
    product_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('products.id',ondelete='RESTRICT'),index=True)
    rating:Mapped[int]
    text:Mapped[str]=mapped_column(Text)
