"""Add seller business extension without changing existing seller rows."""
from alembic import op
import sqlalchemy as sa
revision='0016'
down_revision='0015'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('seller_businesses',
        sa.Column('user_id',sa.BigInteger(),nullable=False),
        sa.Column('details',sa.JSON(),nullable=False),
        sa.Column('gst',sa.JSON(),nullable=False),
        sa.Column('media',sa.JSON(),nullable=False),
        sa.Column('created_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.Column('updated_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.ForeignKeyConstraint(['user_id'],['users.id'],ondelete='RESTRICT'),sa.PrimaryKeyConstraint('user_id'))

def downgrade():
    bind=op.get_bind();bind.execute(sa.text('LOCK TABLE seller_businesses IN ACCESS EXCLUSIVE MODE'))
    if bind.scalar(sa.text('SELECT EXISTS (SELECT 1 FROM seller_businesses)')):raise RuntimeError('Business records must be archived before downgrade')
    op.drop_table('seller_businesses')
