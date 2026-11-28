"""Add private seller platform feedback; no existing rows are changed."""
from alembic import op
import sqlalchemy as sa
revision='0020'
down_revision='0019'
branch_labels=None
depends_on=None
def upgrade():
    op.create_table('seller_feedback',sa.Column('user_id',sa.BigInteger(),sa.ForeignKey('users.id',ondelete='RESTRICT'),primary_key=True),sa.Column('rating',sa.Integer(),nullable=False),sa.Column('comment',sa.String(2000),nullable=False,server_default=''),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),sa.Column('updated_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()),sa.CheckConstraint('rating BETWEEN 1 AND 5',name='seller_feedback_rating'))
def downgrade():
    raise RuntimeError('Feedback history requires an explicit reviewed restore')
