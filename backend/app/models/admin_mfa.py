"""Encrypted authenticators, digest-only challenges and high-entropy recovery codes."""
from datetime import datetime
from sqlalchemy import BigInteger,DateTime,ForeignKey,LargeBinary,String,Integer,CheckConstraint
from sqlalchemy.orm import Mapped,mapped_column
from app.db.base import Base

class AdminMfaCredential(Base):
    __tablename__='admin_mfa_credentials'
    __table_args__=(CheckConstraint('last_step >= -1',name='last_step'),)
    user_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'),primary_key=True)
    generation:Mapped[str]=mapped_column(String(32))
    key_id:Mapped[str]=mapped_column(String(32))
    ciphertext:Mapped[bytes]=mapped_column(LargeBinary)
    last_step:Mapped[int]=mapped_column(BigInteger,default=-1,server_default='-1')
    enabled_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    revoked_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))

class AdminMfaChallenge(Base):
    __tablename__='admin_mfa_challenges'
    __table_args__=(CheckConstraint("purpose IN ('ENROLL','LOGIN','REAUTH','RECOVERY')",name='purpose'),
        CheckConstraint('attempts >= 0 AND attempts <= 5',name='attempts'),
        CheckConstraint('expires_at > created_at',name='expiry'),
        CheckConstraint('(pending_generation IS NULL) = (ciphertext IS NULL) AND (ciphertext IS NULL) = (key_id IS NULL)',name='pending_pair'))
    digest:Mapped[str]=mapped_column(String(64),primary_key=True)
    user_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'),index=True)
    purpose:Mapped[str]=mapped_column(String(12))
    password_binding:Mapped[str]=mapped_column(String(64))
    credential_generation:Mapped[str|None]=mapped_column(String(32))
    session_id:Mapped[str|None]=mapped_column(String(32),ForeignKey('auth_sessions.id',ondelete='RESTRICT'))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    expires_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),index=True)
    attempts:Mapped[int]=mapped_column(Integer,default=0,server_default='0')
    used_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    authorized_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    authorization_reference:Mapped[str|None]=mapped_column(String(200))
    pending_generation:Mapped[str|None]=mapped_column(String(32))
    key_id:Mapped[str|None]=mapped_column(String(32))
    ciphertext:Mapped[bytes|None]=mapped_column(LargeBinary)

class AdminMfaRecoveryCode(Base):
    __tablename__='admin_mfa_recovery_codes'
    digest:Mapped[str]=mapped_column(String(64),primary_key=True)
    user_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'),index=True)
    generation:Mapped[str]=mapped_column(String(32),index=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    used_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
