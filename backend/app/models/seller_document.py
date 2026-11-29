"""Private evidence metadata; ciphertext lives outside marketplace media."""
from datetime import datetime
from sqlalchemy import BigInteger,Boolean,CheckConstraint,DateTime,ForeignKey,Index,JSON,String,UniqueConstraint,text,func
from sqlalchemy.orm import Mapped,mapped_column
from app.db.base import Base,IdMixin,CreatedMixin

STATES="'QUARANTINED','SCAN_FAILED','PENDING_REVIEW','APPROVED','REJECTED','SUPERSEDED','EXPIRED','DELETION_PENDING','DELETED'"

class SellerDocumentProfile(Base):
 __tablename__='seller_document_profiles'
 __table_args__=(CheckConstraint("entity_type IN ('INDIVIDUAL','REGISTERED_BUSINESS')",name='entity_type'),CheckConstraint('version>0',name='positive_version'))
 owner_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'),primary_key=True)
 entity_type:Mapped[str]=mapped_column(String(24))
 version:Mapped[int]=mapped_column(default=1)

class DocumentHead(Base):
 __tablename__='seller_document_heads'
 __table_args__=(CheckConstraint('version>=0',name='nonnegative_version'),)
 owner_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'),primary_key=True)
 category:Mapped[str]=mapped_column(String(48),primary_key=True)
 version:Mapped[int]=mapped_column(default=0)

class SellerDocument(CreatedMixin,Base):
 __tablename__='seller_documents'
 __table_args__=(UniqueConstraint('owner_id','category','version',name='uq_document_owner_category_version'),
  Index('uq_document_current','owner_id','category',unique=True,postgresql_where=text('is_current')),
  Index('ix_document_owner_state','owner_id','status'),
  CheckConstraint('version>0 AND revision>0',name='positive_versions'),
  CheckConstraint("entity_type IN ('INDIVIDUAL','REGISTERED_BUSINESS')",name='entity_type'),
  CheckConstraint('status IN ('+STATES+')',name='status'),
  CheckConstraint("scan_status IN ('PENDING','CLEAN','INFECTED','ERROR','INVALID')",name='scan_status'),
  CheckConstraint("status NOT IN ('PENDING_REVIEW','APPROVED','REJECTED') OR scan_status='CLEAN'",name='review_requires_clean'),
  CheckConstraint("status<>'REJECTED' OR (reason IS NOT NULL AND length(trim(reason))>0)",name='rejection_reason'),
  CheckConstraint('(reviewer_id IS NULL)=(reviewed_at IS NULL)',name='review_pair'),
  CheckConstraint("status NOT IN ('APPROVED','REJECTED') OR (reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL)",name='decision_authority'),
  CheckConstraint('reviewer_id IS NULL OR reviewer_id<>owner_id',name='no_self_review'),
  CheckConstraint("status NOT IN ('SUPERSEDED','DELETED','DELETION_PENDING') OR NOT is_current",name='retired_not_current'))
 id:Mapped[str]=mapped_column(String(32),primary_key=True)
 owner_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'))
 category:Mapped[str]=mapped_column(String(48))
 entity_type:Mapped[str]=mapped_column(String(24))
 version:Mapped[int]=mapped_column()
 revision:Mapped[int]=mapped_column(default=1)
 is_current:Mapped[bool]=mapped_column(Boolean,default=True)
 status:Mapped[str]=mapped_column(String(24),default='QUARANTINED')
 scan_status:Mapped[str]=mapped_column(String(16),default='PENDING')
 policy_version:Mapped[str]=mapped_column(String(80))
 retention:Mapped[dict]=mapped_column(JSON,default=dict)
 blobs:Mapped[list]=mapped_column(JSON,default=list)
 media_type:Mapped[str|None]=mapped_column(String(24))
 reason:Mapped[str|None]=mapped_column(String(1200))
 reviewer_id:Mapped[int|None]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'))
 reviewed_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
 expires_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
 legal_hold:Mapped[bool]=mapped_column(Boolean,default=False)
 deletion_requested_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
 state_changed_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())

class DocumentBlobIntent(CreatedMixin,Base):
 __tablename__='document_blob_intents'
 __table_args__=(CheckConstraint("state IN ('RESERVED','ATTACHED','DELETE_PENDING','DELETED')",name='state'),
  CheckConstraint("purpose IN ('quarantine','canonical')",name='purpose'))
 id:Mapped[str]=mapped_column(String(32),primary_key=True)
 document_id:Mapped[str]=mapped_column(String(32),ForeignKey('seller_documents.id',ondelete='RESTRICT'),index=True)
 owner_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'))
 purpose:Mapped[str]=mapped_column(String(16))
 key_id:Mapped[str]=mapped_column(String(48))
 storage_version:Mapped[str|None]=mapped_column(String(1024))
 state:Mapped[str]=mapped_column(String(16),default='RESERVED',index=True)

class DocumentAudit(IdMixin,CreatedMixin,Base):
 __tablename__='document_audit_events'
 owner_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'),index=True)
 document_id:Mapped[str|None]=mapped_column(String(32),ForeignKey('seller_documents.id',ondelete='RESTRICT'))
 actor_id:Mapped[int|None]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'))
 action:Mapped[str]=mapped_column(String(80))
 outcome:Mapped[str]=mapped_column(String(24),default='SUCCESS')
 reason:Mapped[str|None]=mapped_column(String(1200))

class ManualGstReview(IdMixin,CreatedMixin,Base):
 __tablename__='manual_gst_reviews'
 __table_args__=(UniqueConstraint('owner_id','version',name='uq_manual_gst_owner_version'),
  CheckConstraint("method='MANUAL'",name='manual_method'),CheckConstraint('version>0',name='positive_version'),
  CheckConstraint("outcome IN ('APPROVED','REJECTED')",name='outcome'),
  CheckConstraint("outcome<>'REJECTED' OR (reason IS NOT NULL AND length(trim(reason))>0)",name='reason'),
  CheckConstraint('reviewer_id<>owner_id',name='no_self_review'))
 owner_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'),index=True)
 version:Mapped[int]=mapped_column()
 gstin:Mapped[str]=mapped_column(String(15))
 checked_at:Mapped[str]=mapped_column(String(64))
 method:Mapped[str]=mapped_column(String(16),default='MANUAL')
 outcome:Mapped[str]=mapped_column(String(16))
 reviewer_id:Mapped[int]=mapped_column(BigInteger,ForeignKey('users.id',ondelete='RESTRICT'))
 reviewed_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
 reference:Mapped[str]=mapped_column(String(200))
 reason:Mapped[str|None]=mapped_column(String(1200))
