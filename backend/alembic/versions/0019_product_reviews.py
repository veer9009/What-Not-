"""One customer review per completed order product; no synthetic backfill."""
from alembic import op
import sqlalchemy as sa
revision='0019'
down_revision='0018'
branch_labels=None
depends_on=None
def upgrade():
    op.create_table('product_reviews',sa.Column('id',sa.BigInteger(),primary_key=True),
        sa.Column('buyer_id',sa.BigInteger(),sa.ForeignKey('users.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('order_id',sa.BigInteger(),sa.ForeignKey('orders.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('product_id',sa.BigInteger(),sa.ForeignKey('products.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('rating',sa.Integer(),nullable=False),sa.Column('text',sa.Text(),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.UniqueConstraint('order_id','product_id',name='uq_product_reviews_transaction'),sa.CheckConstraint('rating BETWEEN 1 AND 5',name='rating'))
    op.create_index('ix_product_reviews_product_id','product_reviews',['product_id'])
def downgrade():raise RuntimeError('Customer review history requires an explicit reviewed restore')
