"""Business review lifecycle; no existing seller becomes approved."""
from alembic import op
import sqlalchemy as sa
revision='0021'
down_revision='0020'
branch_labels=None
depends_on=None

def upgrade():
    # Preserve obligations placed before this approval policy existed.
    op.add_column('orders',sa.Column('business_approval_required',sa.Boolean(),nullable=False,server_default=sa.false()))
    op.alter_column('orders','business_approval_required',server_default=sa.true())
    for column in (
        sa.Column('review_status',sa.String(24),nullable=False,server_default='DRAFT'),
        sa.Column('review_version',sa.Integer(),nullable=False,server_default='0'),
        sa.Column('review_reason',sa.String(1200)),
        sa.Column('submitted_at',sa.DateTime(timezone=True)),
        sa.Column('reviewed_at',sa.DateTime(timezone=True)),
        sa.Column('reviewer_id',sa.BigInteger())):
        op.add_column('seller_businesses',column)
    op.create_foreign_key('fk_seller_businesses_reviewer_id_users','seller_businesses','users',['reviewer_id'],['id'],ondelete='RESTRICT')
    op.execute("UPDATE seller_businesses SET review_status='PENDING_REVIEW',submitted_at=updated_at WHERE details->>'submit_for_review'='true'")
    for name,expression in (
        ('review_status',"review_status IN ('DRAFT','PENDING_REVIEW','APPROVED','REJECTED','SUSPENDED')"),
        ('review_version','review_version >= 0'),
        ('review_reason',"review_status NOT IN ('REJECTED','SUSPENDED') OR length(trim(review_reason)) > 0 AND review_reason IS NOT NULL"),
        ('reviewer_pair','(reviewer_id IS NULL) = (reviewed_at IS NULL)'),
        ('review_authority',"review_status NOT IN ('APPROVED','REJECTED','SUSPENDED') OR reviewer_id IS NOT NULL"),
        ('no_self_review','reviewer_id IS NULL OR reviewer_id <> user_id')):
        op.create_check_constraint(name,'seller_businesses',expression)
    op.create_table('business_review_events',
        sa.Column('id',sa.BigInteger(),primary_key=True),
        sa.Column('business_user_id',sa.BigInteger(),sa.ForeignKey('seller_businesses.user_id',ondelete='RESTRICT'),nullable=False),
        sa.Column('actor_id',sa.BigInteger(),sa.ForeignKey('users.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('action',sa.String(40),nullable=False),
        sa.Column('previous_status',sa.String(24),nullable=False),
        sa.Column('next_status',sa.String(24),nullable=False),
        sa.Column('version',sa.Integer(),nullable=False),sa.Column('reason',sa.String(1200)),
        sa.Column('created_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.UniqueConstraint('business_user_id','version',name='uq_business_review_events_version'),
        sa.CheckConstraint('version > 0',name='version'),
        sa.CheckConstraint("next_status IN ('DRAFT','PENDING_REVIEW','APPROVED','REJECTED','SUSPENDED')",name='next_status'))
    op.create_index('ix_business_review_events_business_user_id','business_review_events',['business_user_id'])
    op.execute("""CREATE FUNCTION reject_business_review_event_change() RETURNS trigger
        LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Business review events are append-only'; END $$""")
    op.execute("""CREATE TRIGGER business_review_events_append_only BEFORE UPDATE OR DELETE ON business_review_events
        FOR EACH ROW EXECUTE FUNCTION reject_business_review_event_change()""")
    op.execute("""CREATE TRIGGER business_review_events_no_truncate BEFORE TRUNCATE ON business_review_events
        FOR EACH STATEMENT EXECUTE FUNCTION reject_business_review_event_change()""")

def downgrade():
    raise RuntimeError('Business review history requires an explicit reviewed restore')
