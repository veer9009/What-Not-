"""Private evidence transactions. Scanner I/O never runs under document locks."""
from datetime import datetime,timedelta,timezone
import re,secrets
from fastapi import HTTPException
from sqlalchemy import select,func,and_,or_
from sqlalchemy.orm import Session
from app.models import User
from app.models.seller_document import SellerDocumentProfile,DocumentHead,SellerDocument,DocumentBlobIntent,DocumentAudit,ManualGstReview
from app.services.admin_mfa import assurance
from app.services.abuse import consume_quota
from app.services.beta_policy import require_identity
from app.documents.scanner import ClamAvScanner,ScannerUnavailable,MalwareDetected
from app.documents.validation import canonical_document,validate_filename
from app.storage.documents import encrypt_document,decrypt_document,get_document_storage

def now():return datetime.now(timezone.utc)
def stamp(value):return value.isoformat() if value else None
def reject(code,message):raise HTTPException(code,message)
def opaque(value):
 if not isinstance(value,str) or not re.fullmatch('[a-f0-9]{32}',value):reject(404,'Document unavailable')
 return value
def safe_reason(value,required=False):
 value=value.strip() if isinstance(value,str) else None
 if required and not value or value and (len(value)>1200 or any(ord(c)<32 and c not in '\n\t' for c in value)):reject(422,'A non-sensitive review reason is required')
 return value or None
def reference(value):
 value=safe_reason(value,True)
 if not 10<=len(value)<=200:reject(422,'A non-sensitive authorization reference is required')
 return value
def metadata(row):
 return dict(id=row.id,seller_id=str(row.owner_id),category=row.category,entity_type=row.entity_type,version=row.version,revision=row.revision,is_current=row.is_current,status=row.status,scan_status=row.scan_status,policy_version=row.policy_version,reason=row.reason,created_at=stamp(row.created_at),reviewer_id=str(row.reviewer_id) if row.reviewer_id else None,reviewed_at=stamp(row.reviewed_at),expires_at=stamp(row.expires_at),legal_hold=row.legal_hold,deletion_requested_at=stamp(row.deletion_requested_at))
def event(session,row,actor,action,outcome='SUCCESS',reason=None):
 session.add(DocumentAudit(owner_id=row.owner_id,document_id=row.id,actor_id=actor,action=action,outcome=outcome,reason=reason))
def change(row,status):
 row.status=status;row.revision+=1;row.state_changed_at=now()
def manual_view(row):
 return dict(method='MANUAL',outcome=row.outcome,version=row.version,reviewer_id=str(row.reviewer_id),reviewed_at=stamp(row.reviewed_at),reference=row.reference,reason=row.reason) if row else None

class DocumentCoordinator:
 def __init__(self,engine,settings,storage=None,scanner=None):
  self.engine=engine;self.settings=settings;self.policy=settings.document_security;self._storage=storage;self._scanner=scanner
 def storage(self):
  if self._storage is None:self._storage=get_document_storage(self.policy,self.settings.environment)
  return self._storage
 def scanner(self):
  if self._scanner is None:self._scanner=ClamAvScanner(self.policy,self.settings.environment)
  return self._scanner
 def ready(self,intake=False):
  if intake and not self.policy.collection_enabled:reject(503,'Document collection is disabled')
  if not self.policy.ready():reject(503,'Approved document policy and security configuration are required')
 def budget(self,owner,source,action='upload'):
  consume_quota(self.engine,f'document:{action}:source:{source}',100,3600)
  consume_quota(self.engine,f'document:{action}:owner:{owner}',20,3600)
 def users(self,session,owner,actor=None,maintenance=False):
  ids={owner,actor} if actor else {owner}
  users={u.id:u for u in session.scalars(select(User).where(User.id.in_(ids)).order_by(User.id).with_for_update().execution_options(populate_existing=True))}
  user=users.get(owner)
  if not user or not maintenance and (not user.is_active or user.role!='SELLER'):reject(403,'Document operation is unavailable')
  if not maintenance:require_identity(self.settings,user.email,user.role)
  if actor and actor!=owner:
   admin=users.get(actor)
   if not admin or not admin.is_active or admin.role!='ADMIN':reject(403,'Document operation is unavailable')
   require_identity(self.settings,admin.email,admin.role)
  return users
 def authority(self,session,actor,sid,owner,category,users):
  if actor==owner or not self.policy.scoped(actor,owner,category):reject(403,'Document reviewer assignment is required')
  assurance(session,users[actor],sid,recent=True,settings=self.settings)
 def owner_authority(self,session,owner,sid,users):
  # Internal maintenance/tests have no bearer. Every HTTP owner route supplies
  # its authenticated family; re-read it only after the common user lock.
  if sid is not None:
   from app.services.refresh_sessions import RefreshSessionService
   if not RefreshSessionService(session).valid(sid,users[owner]):reject(401,'Invalid authentication credentials')
 def locked(self,session,doc_id,actor=None,sid=None,reviewer=False,maintenance=False):
  opaque(doc_id)
  initial=session.get(SellerDocument,doc_id)
  if not initial:reject(404,'Document unavailable')
  users=self.users(session,initial.owner_id,actor,maintenance=maintenance)
  session.scalar(select(DocumentHead).where(DocumentHead.owner_id==initial.owner_id,DocumentHead.category==initial.category).with_for_update())
  row=session.scalar(select(SellerDocument).where(SellerDocument.id==doc_id).with_for_update().execution_options(populate_existing=True))
  if reviewer:self.authority(session,actor,sid,row.owner_id,row.category,users)
  elif actor is not None and actor!=row.owner_id:reject(404,'Document unavailable')
  elif actor is not None:self.owner_authority(session,row.owner_id,sid,users)
  return row
 def revision(self,row,expected):
  if row.revision!=expected:reject(409,'Document version changed; reload its current status')
 def eligible(self,row):
  if not row.is_current or row.policy_version!=self.policy.policy_version:reject(409,'Review the current policy-bound document version')
  if row.expires_at and row.expires_at<=now():reject(409,'The document has expired')
 def _summary(self,session,owner):
  user=session.get(User,owner)
  if not user or not user.is_active or user.role!='SELLER':reject(403,'Document operation is unavailable')
  require_identity(self.settings,user.email,user.role)
  profile=session.get(SellerDocumentProfile,owner)
  docs=session.scalars(select(SellerDocument).where(SellerDocument.owner_id==owner).order_by(SellerDocument.created_at.desc(),SellerDocument.version.desc()).limit(50)).all()
  heads=session.scalars(select(DocumentHead).where(DocumentHead.owner_id==owner)).all()
  manual=session.scalar(select(ManualGstReview).where(ManualGstReview.owner_id==owner).order_by(ManualGstReview.version.desc()).limit(1))
  if manual:
   from app.models.seller_business import SellerBusiness
   business=session.get(SellerBusiness,owner)
   if not business or (business.gst or {}).get('gstin')!=manual.gstin or (business.gst or {}).get('checked_at')!=manual.checked_at:manual=None
  for doc in docs:event(session,doc,owner,'OWNER_METADATA_READ')
  return dict(collection_enabled=self.policy.collection_enabled,disabled_reason=None if self.policy.collection_enabled else 'Document collection is disabled pending approved privacy, eligibility and retention policies and operational security.',policy=self.policy.public(),entity_type=profile.entity_type if profile else None,classification_version=profile.version if profile else 0,head_versions={h.category:h.version for h in heads},documents=[metadata(r) for r in docs],manual_gst=manual_view(manual))
 def summary(self,owner,sid=None):
  with Session(self.engine) as session,session.begin():
   users=self.users(session,owner);self.owner_authority(session,owner,sid,users)
   return self._summary(session,owner)
 def classify(self,owner,entity_type,expected_version,sid=None):
  self.ready(True)
  if entity_type not in {'INDIVIDUAL','REGISTERED_BUSINESS'}:reject(422,'Choose an eligible seller classification')
  with Session(self.engine,expire_on_commit=False) as session,session.begin():
   users=self.users(session,owner);self.owner_authority(session,owner,sid,users)
   profile=session.get(SellerDocumentProfile,owner)
   if (profile.version if profile else 0)!=expected_version:reject(409,'Seller classification changed')
   if profile and profile.entity_type!=entity_type:
    for doc in session.scalars(select(SellerDocument).where(SellerDocument.owner_id==owner,SellerDocument.is_current.is_(True)).order_by(SellerDocument.category).with_for_update()):
     doc.is_current=False;change(doc,'SUPERSEDED');event(session,doc,owner,'CLASSIFICATION_CHANGED')
    profile.entity_type=entity_type;profile.version+=1
   elif not profile:session.add(SellerDocumentProfile(owner_id=owner,entity_type=entity_type,version=1))
   session.flush();return self._summary(session,owner)
 def _put(self,document_id,intent_id,raw):
  # Persisted intent predates this bounded storage operation. Lock prevents a
  # concurrent deletion from finishing before an in-flight put can complete.
  with Session(self.engine) as session,session.begin():
   doc=self.locked(session,document_id)
   intent=session.get(DocumentBlobIntent,intent_id,with_for_update=True)
   if doc.status in {'DELETED','DELETION_PENDING'} or intent.state!='RESERVED':return False
   kid,ciphertext=encrypt_document(self.policy,doc.owner_id,doc.id,doc.version,intent.purpose,raw)
   if kid!=intent.key_id:reject(409,'Document encryption configuration changed')
   intent.storage_version=self.storage().put(intent.id,ciphertext);intent.state='ATTACHED'
   doc.blobs=[*doc.blobs,intent.id]
   return True
 def _failed_scan(self,document_id,outcome):
  with Session(self.engine,expire_on_commit=False) as session,session.begin():
   doc=self.locked(session,document_id)
   if doc.is_current and doc.status in {'QUARANTINED','SCAN_FAILED'}:
    doc.scan_status=outcome;change(doc,'QUARANTINED' if outcome=='INFECTED' else 'SCAN_FAILED');event(session,doc,doc.owner_id,'SCAN_COMPLETED',outcome)
   return metadata(doc)
 def upload(self,owner,category,expected_version,raw,content_type,filename,source='unknown',sid=None):
  self.budget(owner,source);self.ready(True)
  try:validate_filename(filename)
  except ValueError:reject(422,'Choose a safe document filename')
  if not isinstance(raw,bytes) or not raw or len(raw)>5*1024*1024:reject(413,'Document exceeds the upload size limit')
  if content_type not in {'image/png','image/jpeg'} or not (raw.startswith(b'\x89PNG\r\n\x1a\n') if content_type=='image/png' else raw.startswith(b'\xff\xd8\xff')):reject(422,'Document signature or format is invalid')
  document_id=secrets.token_hex(16);key=secrets.token_hex(16)
  with Session(self.engine) as session,session.begin():
   users=self.users(session,owner);self.owner_authority(session,owner,sid,users);profile=session.get(SellerDocumentProfile,owner)
   if not profile:reject(409,'Select the seller classification first')
   try:policy=self.policy.category(category,profile.entity_type)
   except ValueError:reject(422,'Document category is not eligible')
   if len(raw)>policy.max_bytes:reject(413,'Document exceeds this category size limit')
   if content_type not in policy.formats:reject(422,'Document format is not permitted for this category')
   head=session.get(DocumentHead,(owner,category))
   if (head.version if head else 0)!=expected_version:reject(409,'Document submission changed; reload before replacing')
   count=session.scalar(select(func.count()).select_from(SellerDocument).where(SellerDocument.owner_id==owner,SellerDocument.status!='DELETED'))
   current=session.scalar(select(func.count()).select_from(SellerDocument).where(SellerDocument.owner_id==owner,SellerDocument.is_current.is_(True),SellerDocument.category!=category))
   if count>=self.policy.max_versions or current>=self.policy.max_current_categories:reject(409,'Document submission count limit reached')
   previous=session.scalar(select(SellerDocument).where(SellerDocument.owner_id==owner,SellerDocument.category==category,SellerDocument.is_current.is_(True)).with_for_update())
   if previous:
    previous.is_current=False;change(previous,'SUPERSEDED');event(session,previous,owner,'SUPERSEDED');session.flush()
   if not head:head=DocumentHead(owner_id=owner,category=category,version=0);session.add(head)
   head.version+=1
   retention=policy.retention_seconds
   if isinstance(retention,int):retention={state:retention for state in ('REJECTED','SUPERSEDED','EXPIRED')}
   doc=SellerDocument(id=document_id,owner_id=owner,category=category,entity_type=profile.entity_type,version=head.version,revision=1,is_current=True,status='QUARANTINED',scan_status='PENDING',policy_version=self.policy.policy_version,retention=dict(durations=retention or {},reference=self.policy.retention_policy_reference),blobs=[],legal_hold=False)
   session.add(doc);session.flush()
   session.add(DocumentBlobIntent(id=key,document_id=doc.id,owner_id=owner,purpose='quarantine',key_id=self.policy.active_key,state='RESERVED'));event(session,doc,owner,'UPLOAD_RESERVED')
  try:
   if not self._put(document_id,key,raw):return self._failed_scan(document_id,'ERROR')
   return self._process(document_id,raw,content_type)
  except HTTPException:raise
  except Exception:return self._failed_scan(document_id,'ERROR')
 def _process(self,document_id,raw,content_type):
  try:
   self.scanner().scan(raw)
   with Session(self.engine) as session:
    doc=session.get(SellerDocument,document_id)
    category=self.policy.category(doc.category,doc.entity_type)
   canonical,media_type=canonical_document(raw,content_type,category)
   self.scanner().scan(canonical)
  except MalwareDetected:return self._failed_scan(document_id,'INFECTED')
  except ScannerUnavailable:return self._failed_scan(document_id,'ERROR')
  except ValueError:return self._failed_scan(document_id,'INVALID')
  except Exception:return self._failed_scan(document_id,'ERROR')
  key=secrets.token_hex(16)
  with Session(self.engine) as session,session.begin():
   doc=self.locked(session,document_id)
   if not doc.is_current or doc.policy_version!=self.policy.policy_version or doc.status not in {'QUARANTINED','SCAN_FAILED'}:return metadata(doc)
   session.add(DocumentBlobIntent(id=key,document_id=doc.id,owner_id=doc.owner_id,purpose='canonical',key_id=self.policy.active_key,state='RESERVED'))
  try:
   if not self._put(document_id,key,canonical):return self._failed_scan(document_id,'ERROR')
   with Session(self.engine,expire_on_commit=False) as session,session.begin():
    doc=self.locked(session,document_id)
    if not doc.is_current or doc.policy_version!=self.policy.policy_version or doc.status not in {'QUARANTINED','SCAN_FAILED'}:
     session.get(DocumentBlobIntent,key).state='DELETE_PENDING'
    else:
     doc.media_type=media_type;doc.scan_status='CLEAN';change(doc,'PENDING_REVIEW');event(session,doc,doc.owner_id,'SCAN_COMPLETED','CLEAN')
     # Register obsolete ciphertext for eventual cleanup even under a hold;
     # _cleanup_document enforces the hold before any physical deletion.
     for intent in session.scalars(select(DocumentBlobIntent).where(DocumentBlobIntent.document_id==doc.id,DocumentBlobIntent.id!=key,DocumentBlobIntent.state=='ATTACHED')):intent.state='DELETE_PENDING'
    result=metadata(doc)
   self._cleanup_document(document_id)
   return result
  except HTTPException:raise
  except Exception:return self._failed_scan(document_id,'ERROR')
 def queue(self,actor,sid,offset=0):
  if not 0<=offset<=100000:reject(422,'Invalid page')
  self.ready()
  with Session(self.engine) as session,session.begin():
   user=session.scalar(select(User).where(User.id==actor).with_for_update())
   if not user or not user.is_active or user.role!='ADMIN':reject(403,'Document review is unavailable')
   require_identity(self.settings,user.email,user.role);assurance(session,user,sid,recent=True,settings=self.settings)
   scopes=self.policy.reviewer_assignments.get(str(actor),{})
   ids=[int(owner) for owner in scopes if str(owner).isdigit()]
   if not ids:return dict(items=[])
   clauses=[and_(SellerDocument.owner_id==owner,SellerDocument.category.in_(scopes[str(owner)])) for owner in ids]
   page=session.scalars(select(SellerDocument).where(or_(*clauses)).order_by(SellerDocument.created_at,SellerDocument.id).offset(offset).limit(50)).all()
   for doc in page:event(session,doc,actor,'REVIEW_METADATA_READ')
   return dict(items=[metadata(doc) for doc in page])
 def content(self,actor,sid,document_id):
  self.ready()
  with Session(self.engine) as session,session.begin():
   initial=session.get(SellerDocument,opaque(document_id))
   if not initial:reject(404,'Document unavailable')
   row=self.locked(session,document_id,actor,sid,reviewer=actor!=initial.owner_id)
   self.eligible(row)
   if row.status not in {'PENDING_REVIEW','APPROVED','REJECTED'} or row.scan_status!='CLEAN':reject(403,'Document is not available for retrieval')
   intent=session.scalar(select(DocumentBlobIntent).where(DocumentBlobIntent.document_id==row.id,DocumentBlobIntent.purpose=='canonical',DocumentBlobIntent.state=='ATTACHED',DocumentBlobIntent.id.in_(row.blobs)).order_by(DocumentBlobIntent.created_at.desc()))
   if not intent:reject(503,'Document content is unavailable')
   try:
    ciphertext=self.storage().get(intent.id,intent.storage_version)
    raw=decrypt_document(self.policy,row.owner_id,row.id,row.version,intent.purpose,intent.key_id,ciphertext)
   except Exception:
    event(session,row,actor,'CONTENT_READ','UNAVAILABLE');return None,None,503
   event(session,row,actor,'CONTENT_READ')
   result=(raw,row.media_type,200)
  # Context committed audit before bytes can reach the HTTP response.
  return result
 def review(self,actor,sid,document_id,expected,outcome,reason=None):
  self.ready();reason=safe_reason(reason,outcome=='REJECTED')
  if outcome not in {'APPROVED','REJECTED'}:reject(422,'Invalid review outcome')
  with Session(self.engine,expire_on_commit=False) as session,session.begin():
   row=self.locked(session,document_id,actor,sid,True);self.revision(row,expected);self.eligible(row)
   if row.status!='PENDING_REVIEW' or row.scan_status!='CLEAN':reject(409,'Only a clean pending current version can be reviewed')
   row.reason=reason;row.reviewer_id=actor;row.reviewed_at=now();change(row,outcome)
   validity=self.policy.category(row.category,row.entity_type).approval_validity_seconds
   row.expires_at=now()+timedelta(seconds=validity) if outcome=='APPROVED' and validity else None
   event(session,row,actor,'REVIEW_'+outcome,reason=reason);session.flush();return metadata(row)
 def request_deletion(self,owner,document_id,expected,sid=None):
  with Session(self.engine,expire_on_commit=False) as session,session.begin():
   row=self.locked(session,document_id,owner,sid);self.revision(row,expected)
   if row.status in {'DELETED','DELETION_PENDING'}:reject(409,'Document deletion is already in progress')
   row.deletion_requested_at=now();row.revision+=1;event(session,row,owner,'DELETION_REQUESTED');session.flush();return metadata(row)
 def hold(self,actor,sid,document_id,expected,enabled,ref):
  ref=reference(ref)
  with Session(self.engine,expire_on_commit=False) as session,session.begin():
   row=self.locked(session,document_id,actor,sid,True,maintenance=True);self.revision(row,expected)
   if row.status=='DELETED':reject(409,'Deleted content cannot be placed on hold')
   row.legal_hold=bool(enabled);row.revision+=1;event(session,row,actor,'HOLD_SET' if enabled else 'HOLD_RELEASED',reason=ref);session.flush();return metadata(row)
 def delete(self,actor,sid,document_id,expected,ref):
  ref=reference(ref)
  if not self.policy.retention_policy_reference:reject(503,'Approved deletion policy is required')
  with Session(self.engine) as session,session.begin():
   row=self.locked(session,document_id,actor,sid,True,maintenance=True);self.revision(row,expected)
   if row.legal_hold:reject(409,'Document is protected by a hold')
   if not row.deletion_requested_at:reject(409,'A version-specific deletion request is required')
   if row.status=='DELETED':reject(409,'Document is already deleted')
   row.is_current=False;change(row,'DELETION_PENDING');event(session,row,actor,'DELETION_AUTHORIZED',reason=ref)
   for intent in session.scalars(select(DocumentBlobIntent).where(DocumentBlobIntent.document_id==row.id,DocumentBlobIntent.state!='DELETED')):intent.state='DELETE_PENDING'
  self._cleanup_document(document_id)
  with Session(self.engine) as session:return metadata(session.get(SellerDocument,document_id))
 def _cleanup_document(self,document_id):
  with Session(self.engine) as session,session.begin():
   row=self.locked(session,document_id,maintenance=True)
   if row.legal_hold:return False
   failed=False
   for intent in session.scalars(select(DocumentBlobIntent).where(DocumentBlobIntent.document_id==row.id,DocumentBlobIntent.state=='DELETE_PENDING').order_by(DocumentBlobIntent.id).with_for_update()):
    try:self.storage().delete(intent.id,intent.storage_version)
    except Exception:failed=True;event(session,row,None,'BLOB_DELETE','UNAVAILABLE')
    else:intent.state='DELETED';event(session,row,None,'BLOB_DELETE')
   if row.status=='DELETION_PENDING' and not failed:
    remaining=session.scalar(select(func.count()).select_from(DocumentBlobIntent).where(DocumentBlobIntent.document_id==row.id,DocumentBlobIntent.state!='DELETED'))
    if remaining==0:row.blobs=[];change(row,'DELETED');event(session,row,None,'DELETION_COMPLETED')
   return not failed
 def rescan(self,actor,sid,document_id,expected):
  self.ready();self.budget(actor,'reviewer','rescan')
  with Session(self.engine) as session,session.begin():
   row=self.locked(session,document_id,actor,sid,True);self.revision(row,expected);self.eligible(row)
   if row.status not in {'QUARANTINED','SCAN_FAILED'} or row.scan_status=='INFECTED':reject(409,'Only an incomplete cleanable scan may be retried')
   intent=session.scalar(select(DocumentBlobIntent).where(DocumentBlobIntent.document_id==row.id,DocumentBlobIntent.purpose=='quarantine',DocumentBlobIntent.state=='ATTACHED'))
   if not intent:reject(409,'Upload content was not stored; replace this submission')
   try:raw=decrypt_document(self.policy,row.owner_id,row.id,row.version,'quarantine',intent.key_id,self.storage().get(intent.id,intent.storage_version))
   except Exception:reject(503,'Quarantined content is unavailable')
   event(session,row,actor,'RESCAN_REQUESTED');media_type='image/png' if raw.startswith(b'\x89PNG') else 'image/jpeg'
  return self._process(document_id,raw,media_type)
 def cleanup(self,*,apply=False,limit=20,offset=0):
  if not 1<=limit<=100:reject(422,'Invalid maintenance batch size')
  if not isinstance(offset,int) or not 0<=offset<=1000000:reject(422,'Invalid maintenance page')
  if not self.policy.retention_policy_reference:reject(503,'Approved retention policy is required')
  candidates=[]
  with Session(self.engine) as session:
   # Include tombstones so deletion cannot shift later offsets. Inserts sort
   # after existing rows. Operators must persist/follow next_offset to exhaustion.
   ids=session.scalars(select(SellerDocument.id).order_by(SellerDocument.created_at,SellerDocument.id).offset(offset).limit(101)).all()
  page=ids[:100];visited=0
  for doc_id in page:
   visited+=1
   with Session(self.engine) as session,session.begin():
    row=self.locked(session,doc_id,maintenance=True)
    if row.legal_hold:continue
    expired=row.status=='APPROVED' and row.expires_at and row.expires_at<=now()
    state='EXPIRED' if expired else row.status
    duration=(row.retention or {}).get('durations',{}).get(state)
    retention_start=row.expires_at if expired else row.state_changed_at
    due=bool(duration is not None and retention_start+timedelta(seconds=duration)<=now())
    pending=session.scalar(select(func.count()).select_from(DocumentBlobIntent).where(DocumentBlobIntent.document_id==row.id,DocumentBlobIntent.state=='DELETE_PENDING'))
    incomplete=row.status in {'QUARANTINED','SCAN_FAILED'} or row.status=='SUPERSEDED' and row.scan_status!='CLEAN'
    reserved=session.scalars(select(DocumentBlobIntent).where(DocumentBlobIntent.document_id==row.id,or_(DocumentBlobIntent.state=='RESERVED',and_(DocumentBlobIntent.state=='ATTACHED',DocumentBlobIntent.purpose=='canonical',incomplete)),DocumentBlobIntent.created_at<now()-timedelta(hours=1))).all()
    if not (expired or due or pending or reserved or row.status=='DELETION_PENDING'):continue
    candidates.append(row.id)
    if apply:
     if expired:
      change(row,'EXPIRED');row.state_changed_at=row.expires_at;event(session,row,None,'DOCUMENT_EXPIRED')
     if due:
      row.is_current=False;change(row,'DELETION_PENDING');event(session,row,None,'RETENTION_DELETE_AUTHORIZED')
      for intent in session.scalars(select(DocumentBlobIntent).where(DocumentBlobIntent.document_id==row.id,DocumentBlobIntent.state!='DELETED')):intent.state='DELETE_PENDING'
     else:
      for intent in reserved:intent.state='DELETE_PENDING';event(session,row,None,'INCOMPLETE_UPLOAD_CLEANUP')
   if apply:self._cleanup_document(doc_id)
   if len(candidates)>=limit:break
  return dict(dry_run=not apply,candidates=candidates,count=len(candidates),next_offset=offset+visited if visited<len(ids) else None)
 def manual_gst(self,actor,sid,owner,gstin,checked_at,expected,outcome,ref,reason=None):
  from app.services.gst import normalize_gstin
  from app.models.seller_business import SellerBusiness
  try:gstin=normalize_gstin(gstin)
  except ValueError:reject(422,'GSTIN syntax or checksum is invalid')
  ref=reference(ref);reason=safe_reason(reason,outcome=='REJECTED')
  if outcome not in {'APPROVED','REJECTED'}:reject(422,'Invalid review outcome')
  with Session(self.engine,expire_on_commit=False) as session,session.begin():
   users=self.users(session,owner,actor);self.authority(session,actor,sid,owner,'gst-manual',users)
   business=session.scalar(select(SellerBusiness).where(SellerBusiness.user_id==owner).with_for_update().execution_options(populate_existing=True))
   if not business or (business.gst or {}).get('gstin')!=gstin or (business.gst or {}).get('checked_at')!=checked_at:reject(409,'Review the current seller-provided GST record')
   version=session.scalar(select(func.max(ManualGstReview.version)).where(ManualGstReview.owner_id==owner)) or 0
   if expected!=version:reject(409,'Manual GST review version changed')
   row=ManualGstReview(owner_id=owner,version=version+1,gstin=gstin,checked_at=checked_at,method='MANUAL',outcome=outcome,reviewer_id=actor,reviewed_at=now(),reference=ref,reason=reason)
   session.add(row)
   session.add(DocumentAudit(owner_id=owner,actor_id=actor,action='GST_MANUAL_REVIEW',outcome=outcome,reason=ref))
   session.flush();return manual_view(row)
