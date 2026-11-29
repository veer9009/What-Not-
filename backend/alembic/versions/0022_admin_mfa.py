"""Mandatory admin MFA; never enroll or assure existing sessions automatically."""
from alembic import op
import sqlalchemy as sa
revision='0022'
down_revision='0021'
branch_labels=None
depends_on=None

def upgrade():
    for c in (sa.Column('primary_authenticated_at',sa.DateTime(timezone=True)),
              sa.Column('mfa_verified_at',sa.DateTime(timezone=True)),sa.Column('mfa_generation',sa.String(32)),
              sa.Column('authentication_method',sa.String(16))):op.add_column('auth_sessions',c)
    op.create_check_constraint('mfa_assurance_pair','auth_sessions',
        "(primary_authenticated_at IS NULL AND mfa_verified_at IS NULL AND mfa_generation IS NULL AND authentication_method IS NULL) OR (primary_authenticated_at IS NOT NULL AND mfa_verified_at IS NOT NULL AND mfa_generation IS NOT NULL AND authentication_method IS NOT NULL AND authentication_method='TOTP' AND primary_authenticated_at <= mfa_verified_at AND mfa_verified_at < expires_at)")
    op.create_table('admin_mfa_credentials',
        sa.Column('user_id',sa.BigInteger(),sa.ForeignKey('users.id',ondelete='RESTRICT'),primary_key=True),
        sa.Column('generation',sa.String(32),nullable=False),sa.Column('key_id',sa.String(32),nullable=False),
        sa.Column('ciphertext',sa.LargeBinary(),nullable=False),sa.Column('last_step',sa.BigInteger(),nullable=False,server_default='-1'),
        sa.Column('enabled_at',sa.DateTime(timezone=True),nullable=False),sa.Column('revoked_at',sa.DateTime(timezone=True)),
        sa.CheckConstraint('last_step >= -1',name='last_step'))
    op.create_table('admin_mfa_challenges',
        sa.Column('digest',sa.String(64),primary_key=True),sa.Column('user_id',sa.BigInteger(),sa.ForeignKey('users.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('purpose',sa.String(12),nullable=False),sa.Column('password_binding',sa.String(64),nullable=False),
        sa.Column('credential_generation',sa.String(32)),sa.Column('session_id',sa.String(32),sa.ForeignKey('auth_sessions.id',ondelete='RESTRICT')),
        sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),sa.Column('expires_at',sa.DateTime(timezone=True),nullable=False),
        sa.Column('attempts',sa.Integer(),nullable=False,server_default='0'),sa.Column('used_at',sa.DateTime(timezone=True)),
        sa.Column('authorized_at',sa.DateTime(timezone=True)),sa.Column('authorization_reference',sa.String(200)),
        sa.Column('pending_generation',sa.String(32)),sa.Column('key_id',sa.String(32)),sa.Column('ciphertext',sa.LargeBinary()),
        sa.CheckConstraint("purpose IN ('ENROLL','LOGIN','REAUTH','RECOVERY')",name='purpose'),
        sa.CheckConstraint('attempts >= 0 AND attempts <= 5',name='attempts'),sa.CheckConstraint('expires_at > created_at',name='expiry'),
        sa.CheckConstraint('(pending_generation IS NULL) = (ciphertext IS NULL) AND (ciphertext IS NULL) = (key_id IS NULL)',name='pending_pair'))
    for col in ('user_id','expires_at'):op.create_index('ix_admin_mfa_challenges_'+col,'admin_mfa_challenges',[col])
    op.create_table('admin_mfa_recovery_codes',sa.Column('digest',sa.String(64),primary_key=True),
        sa.Column('user_id',sa.BigInteger(),sa.ForeignKey('users.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('generation',sa.String(32),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),
        sa.Column('used_at',sa.DateTime(timezone=True)))
    for col in ('user_id','generation'):op.create_index('ix_admin_mfa_recovery_codes_'+col,'admin_mfa_recovery_codes',[col])

def downgrade():
    raise RuntimeError('MFA credentials and security history require an explicitly reviewed restore')
