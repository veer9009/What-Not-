"""Persistent seller working hours and engagement scheduling."""
from alembic import op
import sqlalchemy as sa
revision='0018'
down_revision='0017'
branch_labels=None
depends_on=None
def upgrade():
    op.add_column('seller_businesses',sa.Column('availability',sa.JSON(),nullable=False,server_default=sa.text("'{}'")))
    op.create_table('seller_bookings',sa.Column('id',sa.BigInteger(),primary_key=True),
        sa.Column('user_id',sa.BigInteger(),sa.ForeignKey('users.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('engagement_id',sa.BigInteger(),sa.ForeignKey('creative_engagements.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('starts_at',sa.DateTime(timezone=True),nullable=False),sa.Column('ends_at',sa.DateTime(timezone=True),nullable=False),
        sa.Column('status',sa.String(12),nullable=False),sa.Column('request_key',sa.String(36),nullable=False),sa.Column('fingerprint',sa.String(64),nullable=False),
        sa.Column('created_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),sa.Column('updated_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.UniqueConstraint('engagement_id',name='uq_seller_bookings_engagement'),sa.UniqueConstraint('user_id','request_key',name='uq_seller_bookings_request'),sa.CheckConstraint('ends_at > starts_at',name='ordered'),sa.CheckConstraint("status IN ('SCHEDULED','CANCELLED')",name='status'))
    op.create_index('ix_seller_bookings_user_id','seller_bookings',['user_id'])
    op.create_index('ix_seller_bookings_starts_at','seller_bookings',['starts_at'])
def downgrade():raise RuntimeError('Booking history requires an explicit reviewed restore')
