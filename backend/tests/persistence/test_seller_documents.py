"""Isolated synthetic evidence only; no external scanner/storage or real identity."""
import base64,io,secrets
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select,text
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.core.security import hash_password
from app.models import User
from app.main import create_app
from app.api.dependencies import get_session
from test_service_concurrency import concurrency_engine

PASSWORD=secrets.token_urlsafe(28)
HASH=hash_password(PASSWORD)

class SyntheticStore:
 def __init__(self):self.objects={};self.fail_delete=False
 def put(self,key,data):
  assert key not in self.objects;self.objects[key]=data;return None
 def get(self,key,version_id=None):return self.objects[key]
 def delete(self,key,version_id=None):
  if self.fail_delete:raise OSError('Synthetic storage failure')
  self.objects.pop(key,None)

class SyntheticScanner:
 def __init__(self):self.outcome='clean';self.calls=0
 def scan(self,raw):
  self.calls+=1
  from app.documents.scanner import ScannerUnavailable,MalwareDetected
  if self.outcome=='unavailable':raise ScannerUnavailable()
  if self.outcome=='infected':raise MalwareDetected()

def image():
 out=io.BytesIO();Image.new('RGB',(8,8),(20,40,60)).save(out,'PNG');return out.getvalue()

@pytest.fixture
def runtime(concurrency_engine,tmp_path):
 from app.services.seller_documents import DocumentCoordinator
 engine=concurrency_engine
 with Session(engine,expire_on_commit=False) as session,session.begin():
  users={role:User(name='SYNTHETIC '+role,email=role+'@synthetic.example',phone='synthetic-'+role,password_hash=HASH,role='ADMIN' if role in {'reviewer','unassigned'} else 'SELLER') for role in ('owner','other','reviewer','unassigned')}
  session.add_all(users.values());session.flush();ids={key:u.id for key,u in users.items()}
 category=dict(label='Synthetic registration evidence',explanation='Synthetic test image only; no real identity.',allowed_for=['INDIVIDUAL','REGISTERED_BUSINESS'],required_for=['REGISTERED_BUSINESS'],formats=['image/png','image/jpeg'],max_bytes=5*1024*1024,retention_seconds={'REJECTED':60,'SUPERSEDED':60,'EXPIRED':60})
 settings=Settings(_env_file=None,environment='test',jwt_secret_key=secrets.token_urlsafe(48),mfa_active_key='synthetic-mfa',mfa_encryption_keys={'synthetic-mfa':base64.b64encode(secrets.token_bytes(32)).decode()},document_security=dict(collection_enabled=True,policy_version='synthetic-v1',policy_approval_reference='synthetic-policy-only',privacy_notice_reference='synthetic-privacy-only',privacy_notice_version='synthetic-v1',retention_policy_reference='synthetic-retention-only',categories={'synthetic-registration':category},reviewer_assignments={str(ids['reviewer']):{str(ids['owner']):['synthetic-registration','gst-manual']}},active_key='synthetic-doc',encryption_keys={'synthetic-doc':base64.b64encode(secrets.token_bytes(32)).decode()},local_directory=str(tmp_path/'encrypted'),scanner_port=3310))
 store=SyntheticStore();scanner=SyntheticScanner();coordinator=DocumentCoordinator(engine,settings,storage=store,scanner=scanner)
 app=create_app(settings)
 def storage():
  with Session(engine,expire_on_commit=False) as session:yield session
 app.dependency_overrides[get_session]=storage
 from app.api.routes.seller_documents import document_coordinator
 app.dependency_overrides[document_coordinator]=lambda:coordinator
 with TestClient(app,base_url='https://testserver',headers={'Origin':'https://testserver','X-WhatNot-CSRF':'1'}) as client:
  yield SimpleNamespace(engine=engine,settings=settings,store=store,scanner=scanner,service=coordinator,ids=ids,client=client)

def enroll(r,role='reviewer'):
 from app.services.admin_mfa import AdminMfaService
 from cryptography.hazmat.primitives.twofactor.totp import TOTP
 from cryptography.hazmat.primitives.hashes import SHA1
 from urllib.parse import urlparse,parse_qs
 response=r.client.post('/api/v1/auth/login',json={'email':role+'@synthetic.example','password':PASSWORD});assert response.status_code==200
 challenge=response.json()['challenge']
 with Session(r.engine) as session,session.begin():assert AdminMfaService(session,r.settings).authorize_bootstrap(r.ids[role],challenge,'Synthetic independent identity reference')
 setup=r.client.post('/api/v1/auth/mfa/enroll',json={'challenge':challenge});assert setup.status_code==200
 encoded=parse_qs(urlparse(setup.json()['setup_uri']).query)['secret'][0];secret=base64.b32decode(encoded+'='*((-len(encoded))%8))
 code=TOTP(secret,6,SHA1(),30).generate(int(datetime.now(timezone.utc).timestamp())).decode()
 verified=r.client.post('/api/v1/auth/mfa/confirm',json={'challenge':challenge,'code':code});assert verified.status_code==200
 from app.models.auth_session import AuthSession
 with Session(r.engine) as session:
  family=session.scalar(select(AuthSession).where(AuthSession.user_id==r.ids[role],AuthSession.revoked_at.is_(None)))
  return SimpleNamespace(token=verified.json()['access_token'],sid=family.id,codes=verified.json()['recovery_codes'],secret=secret)

def submit(r):
 if not r.service.summary(r.ids['owner'])['entity_type']:r.service.classify(r.ids['owner'],'INDIVIDUAL',0)
 version=r.service.summary(r.ids['owner'])['head_versions'].get('synthetic-registration',0)
 return r.service.upload(r.ids['owner'],'synthetic-registration',version,image(),'image/png','synthetic.png',source='synthetic-'+secrets.token_hex(4))

def test_document_collection_disabled_by_default():
 assert Settings(_env_file=None).document_security.collection_enabled is False

def test_disabled_intake_has_no_categories_or_upload_side_effect(runtime):
 r=runtime;r.settings.document_security.collection_enabled=False
 assert not r.service.summary(r.ids['owner'])['collection_enabled']
 with pytest.raises(HTTPException) as error:r.service.classify(r.ids['owner'],'INDIVIDUAL',0)
 assert error.value.status_code==503 and not r.store.objects

def test_scan_encrypts_and_canonicalizes_without_granting_other_approvals(runtime):
 r=runtime;doc=submit(r)
 assert doc['status']=='PENDING_REVIEW' and doc['scan_status']=='CLEAN' and r.scanner.calls==2
 assert all(image() not in blob for blob in r.store.objects.values())
 assert not any(key in doc for key in ('key','ciphertext','filename','blob_key','storage_path'))

@pytest.mark.parametrize('outcome,status',[('unavailable','SCAN_FAILED'),('infected','QUARANTINED')])
def test_scanner_fail_closed_and_unscanned_content_denied(runtime,outcome,status):
 r=runtime;r.scanner.outcome=outcome;doc=submit(r);assert doc['status']==status
 with pytest.raises(HTTPException):r.service.content(r.ids['owner'],None,doc['id'])

def test_authorized_real_mfa_review_and_replacement_do_not_transfer_approval(runtime):
 r=runtime;auth=enroll(r);first=submit(r)
 approved=r.service.review(r.ids['reviewer'],auth.sid,first['id'],first['revision'],'APPROVED')
 assert approved['status']=='APPROVED'
 second=submit(r);assert second['status']=='PENDING_REVIEW' and second['version']==2
 with pytest.raises(HTTPException) as error:r.service.review(r.ids['reviewer'],auth.sid,first['id'],approved['revision'],'APPROVED')
 assert error.value.status_code==409

def test_cross_owner_and_unassigned_reviewer_cannot_read_or_review(runtime):
 r=runtime;doc=submit(r);auth=enroll(r,'unassigned')
 with pytest.raises(HTTPException):r.service.content(r.ids['other'],None,doc['id'])
 with pytest.raises(HTTPException):r.service.content(r.ids['unassigned'],auth.sid,doc['id'])
 with pytest.raises(HTTPException):r.service.review(r.ids['owner'],None,doc['id'],doc['revision'],'APPROVED')

def test_rejection_requires_reason_and_stale_revision_is_rejected(runtime):
 r=runtime;auth=enroll(r);doc=submit(r)
 with pytest.raises(HTTPException):r.service.review(r.ids['reviewer'],auth.sid,doc['id'],doc['revision'],'REJECTED')
 rejected=r.service.review(r.ids['reviewer'],auth.sid,doc['id'],doc['revision'],'REJECTED','Synthetic file is unreadable')
 assert rejected['reason']=='Synthetic file is unreadable'
 with pytest.raises(HTTPException):r.service.review(r.ids['reviewer'],auth.sid,doc['id'],doc['revision'],'APPROVED')

def test_hold_blocks_deletion_and_failure_remains_pending(runtime):
 r=runtime;auth=enroll(r);doc=submit(r)
 requested=r.service.request_deletion(r.ids['owner'],doc['id'],doc['revision'])
 held=r.service.hold(r.ids['reviewer'],auth.sid,doc['id'],requested['revision'],True,'Synthetic preservation reference')
 with pytest.raises(HTTPException):r.service.delete(r.ids['reviewer'],auth.sid,doc['id'],held['revision'],'Synthetic deletion approval')
 released=r.service.hold(r.ids['reviewer'],auth.sid,doc['id'],held['revision'],False,'Synthetic hold release reference')
 r.store.fail_delete=True
 pending=r.service.delete(r.ids['reviewer'],auth.sid,doc['id'],released['revision'],'Synthetic deletion approval')
 assert pending['status']=='DELETION_PENDING'
 r.store.fail_delete=False;r.service.cleanup(apply=True)
 assert r.service.summary(r.ids['owner'])['documents'][0]['status']=='DELETED'

def test_access_audit_is_append_only_and_does_not_contain_contents(runtime):
 r=runtime;doc=submit(r);result=r.service.content(r.ids['owner'],None,doc['id']);assert result[0]
 with r.engine.begin() as connection:
  assert connection.scalar(text("SELECT count(*) FROM document_audit_events WHERE action='CONTENT_READ'"))==1
  with pytest.raises(Exception),connection.begin_nested():connection.execute(text('DELETE FROM document_audit_events'))

def test_classification_change_supersedes_prior_current_evidence(runtime):
 r=runtime;doc=submit(r);summary=r.service.summary(r.ids['owner'])
 updated=r.service.classify(r.ids['owner'],'REGISTERED_BUSINESS',summary['classification_version'])
 assert updated['documents'][0]['status']=='SUPERSEDED' and not updated['documents'][0]['is_current']

def test_retention_cleanup_does_not_trap_inactive_seller_data(runtime):
 r=runtime;auth=enroll(r);doc=submit(r)
 rejected=r.service.review(r.ids['reviewer'],auth.sid,doc['id'],doc['revision'],'REJECTED','Synthetic outdated evidence')
 with r.engine.begin() as c:
  c.execute(text("UPDATE seller_documents SET state_changed_at=now()-interval '120 seconds' WHERE id=:id"),{'id':doc['id']})
  c.execute(text('UPDATE users SET is_active=false WHERE id=:id'),{'id':r.ids['owner']})
 r.service.cleanup(apply=True)
 with Session(r.engine) as s:assert s.execute(text('SELECT status FROM seller_documents WHERE id=:id'),{'id':doc['id']}).scalar()=='DELETED'

def test_expired_retention_is_measured_from_expiry_not_approval(runtime):
 r=runtime;auth=enroll(r);doc=submit(r)
 r.service.review(r.ids['reviewer'],auth.sid,doc['id'],doc['revision'],'APPROVED')
 with r.engine.begin() as c:c.execute(text("UPDATE seller_documents SET state_changed_at=now()-interval '120 seconds',expires_at=now()-interval '1 second' WHERE id=:id"),{'id':doc['id']})
 r.service.cleanup(apply=True)
 with Session(r.engine) as s:assert s.execute(text('SELECT status FROM seller_documents WHERE id=:id'),{'id':doc['id']}).scalar()=='EXPIRED'

def test_http_policy_upload_and_authenticated_attachment(runtime):
 r=runtime
 login=r.client.post('/api/v1/auth/login',json={'email':'owner@synthetic.example','password':PASSWORD});token=login.json()['access_token'];headers={'Authorization':'Bearer '+token}
 assert r.client.get('/api/v1/sellers/me/documents').status_code==401
 assert r.client.get('/api/v1/sellers/me/documents',headers=headers).status_code==200
 assert r.client.put('/api/v1/sellers/me/documents/classification',json={'entity_type':'INDIVIDUAL','expected_version':0},headers=headers).status_code==200
 uploaded=r.client.post('/api/v1/sellers/me/documents/upload?category=synthetic-registration&expected_version=0',content=image(),headers=headers|{'Content-Type':'image/png','X-Document-Filename':'synthetic.png'})
 assert uploaded.status_code==200;doc=uploaded.json();assert doc['status']=='PENDING_REVIEW'
 url='/api/v1/sellers/me/documents/'+doc['id']+'/content'
 assert r.client.get(url).status_code==401
 response=r.client.get(url,headers=headers)
 assert response.status_code==200 and response.content.startswith(b'\x89PNG')
 assert 'attachment' in response.headers['content-disposition'] and 'no-store' in response.headers['cache-control']
 assert r.client.get('/api/v1/admin/documents',headers=headers).status_code==403

def test_http_old_admin_and_recovery_ticket_cannot_access_documents(runtime):
 r=runtime;auth=enroll(r);doc=submit(r)
 primary=r.client.post('/api/v1/auth/login',json={'email':'reviewer@synthetic.example','password':PASSWORD}).json()
 recovery=r.client.post('/api/v1/auth/mfa/verify',json={'challenge':primary['challenge'],'code':auth.codes[0],'method':'recovery'}).json()
 assert recovery.get('recovery_required') is True
 assert r.client.get('/api/v1/admin/documents',headers={'Authorization':'Bearer '+recovery['challenge']}).status_code==401
 assert r.client.get('/api/v1/admin/documents',headers={'Authorization':'Bearer '+auth.token}).status_code==401

def test_manual_gst_is_a_separate_outcome_and_never_grants_nationwide(runtime):
 from app.models.seller_business import SellerBusiness
 from app.services.gst import gst_checksum
 from app.services.seller_business import BusinessService
 r=runtime;auth=enroll(r);prefix='27ABCDE1234F1Z';gstin=prefix+gst_checksum(prefix);checked=now=datetime.now(timezone.utc).isoformat()
 gst=dict(gstin=gstin,checked_at=checked,status='UNAVAILABLE',source='NONE',ownership_status='PENDING',eligibility_status='PENDING')
 with Session(r.engine) as s,s.begin():s.add(SellerBusiness(user_id=r.ids['owner'],details={},gst=gst,media={},availability={}))
 result=r.service.manual_gst(r.ids['reviewer'],auth.sid,r.ids['owner'],gstin,checked,0,'APPROVED','Synthetic external-check reference')
 assert result['method']=='MANUAL' and result['outcome']=='APPROVED'
 with Session(r.engine) as s:
  row=s.get(SellerBusiness,r.ids['owner']);assert row.gst==gst and not BusinessService.nationwide_eligible(row)
 with pytest.raises(HTTPException):r.service.manual_gst(r.ids['reviewer'],auth.sid,r.ids['owner'],gstin,checked,0,'APPROVED','Synthetic stale review reference')

def test_durable_upload_limit_counts_invalid_requests(runtime):
 from app.services.abuse import RateLimitExceeded
 r=runtime
 for i in range(20):
  with pytest.raises(HTTPException):r.service.upload(r.ids['owner'],'synthetic-registration',0,image(),'image/png','../unsafe.png',source='synthetic-limit')
 with pytest.raises(RateLimitExceeded):r.service.upload(r.ids['owner'],'synthetic-registration',0,image(),'image/png','../unsafe.png',source='synthetic-limit')

def test_incomplete_storage_write_is_discoverable_and_cleaned(runtime):
 r=runtime
 original=r.store.put
 def crash_after_write(key,data):original(key,data);raise OSError('Synthetic crash after encrypted write')
 r.store.put=crash_after_write
 doc=submit(r);assert doc['status']=='SCAN_FAILED' and len(r.store.objects)==1
 with r.engine.begin() as c:
  c.execute(text("UPDATE seller_documents SET created_at=now()-interval '2 hours' WHERE id=:id"),{'id':doc['id']})
  c.execute(text("UPDATE document_blob_intents SET created_at=now()-interval '2 hours' WHERE document_id=:id"),{'id':doc['id']})
 dry=r.service.cleanup();assert dry['dry_run'] and r.store.objects
 r.service.cleanup(apply=True);assert not r.store.objects

def test_audit_commit_failure_never_returns_document_bytes(runtime):
 from sqlalchemy import event
 r=runtime;doc=submit(r)
 def fail_audit(conn,cursor,statement,params,context,many):
  if statement.lstrip().startswith('INSERT INTO document_audit_events'):raise RuntimeError('Synthetic audit persistence failure')
 event.listen(r.engine,'before_cursor_execute',fail_audit)
 try:
  with pytest.raises(RuntimeError):r.service.content(r.ids['owner'],None,doc['id'])
 finally:event.remove(r.engine,'before_cursor_execute',fail_audit)

def test_disabled_intake_still_allows_version_specific_deletion_request(runtime):
 r=runtime;doc=submit(r);r.settings.document_security.collection_enabled=False
 requested=r.service.request_deletion(r.ids['owner'],doc['id'],doc['revision'])
 assert requested['deletion_requested_at'] and r.store.objects

def test_sensitive_file_contents_do_not_enter_audit_or_logs(runtime,caplog):
 from PIL.PngImagePlugin import PngInfo
 r=runtime;info=PngInfo();marker='SYNTHETIC PRIVATE EVIDENCE NOT REAL';info.add_text('Comment',marker)
 out=io.BytesIO();Image.new('RGB',(4,4)).save(out,'PNG',pnginfo=info)
 r.service.classify(r.ids['owner'],'INDIVIDUAL',0)
 doc=r.service.upload(r.ids['owner'],'synthetic-registration',0,out.getvalue(),'image/png','synthetic.png')
 result=r.service.content(r.ids['owner'],None,doc['id']);assert marker.encode() not in result[0]
 with Session(r.engine) as s:
  audit=s.execute(text('SELECT action,outcome,reason FROM document_audit_events')).all()
 assert marker not in str(audit) and marker not in caplog.text

def test_queue_exposes_assigned_failed_and_historical_versions(runtime):
 r=runtime;auth=enroll(r);r.scanner.outcome='unavailable';first=submit(r);second=submit(r)
 rows=r.service.queue(r.ids['reviewer'],auth.sid)['items']
 assert {row['id'] for row in rows}=={first['id'],second['id']}
 assert {row['status'] for row in rows}=={'SUPERSEDED','SCAN_FAILED'}

def test_owner_metadata_reads_are_audited(runtime):
 r=runtime;doc=submit(r);r.service.summary(r.ids['owner'])
 with Session(r.engine) as s:assert s.scalar(text("SELECT count(*) FROM document_audit_events WHERE document_id=:id AND action='OWNER_METADATA_READ'"),{'id':doc['id']})>=1

def test_cleanup_pages_are_bounded_and_reach_later_candidates(runtime):
 r=runtime;doc=submit(r)
 assert r.service.cleanup(offset=0)['next_offset'] is None
 with pytest.raises(HTTPException):r.service.cleanup(offset=-1)

def test_cleanup_cursor_reaches_newer_pending_record_after_100_held_rows(runtime):
 from app.models.seller_document import SellerDocument
 r=runtime
 with Session(r.engine) as s,s.begin():
  for index in range(101):
   s.add(SellerDocument(id=f'{index:032x}',owner_id=r.ids['owner'],category='synthetic-registration',entity_type='INDIVIDUAL',version=index+1,revision=1,is_current=False,status='SUPERSEDED' if index<100 else 'DELETION_PENDING',scan_status='ERROR',policy_version='synthetic-v1',retention={},blobs=[],legal_hold=index<100,created_at=datetime.now(timezone.utc)-timedelta(days=1,seconds=101-index)))
 first=r.service.cleanup(apply=True,limit=1,offset=0)
 assert first['next_offset']==100 and first['count']==0
 second=r.service.cleanup(apply=True,limit=1,offset=first['next_offset'])
 assert second['candidates']==[f'{100:032x}']
 with Session(r.engine) as s:assert s.get(SellerDocument,f'{100:032x}').status=='DELETED'

@pytest.mark.parametrize('operation',['content','classify','upload','delete','summary'])
def test_owner_revocation_committed_during_lock_wait_denies_document_operation(runtime,operation):
 from app.models.auth_session import AuthSession
 r=runtime;doc=submit(r)
 r.client.post('/api/v1/auth/login',json={'email':'owner@synthetic.example','password':PASSWORD})
 with Session(r.engine) as s:sid=s.scalar(select(AuthSession.id).where(AuthSession.user_id==r.ids['owner']))
 def revoke():
  with Session(r.engine) as s,s.begin():s.get(AuthSession,sid).revoked_at=datetime.now(timezone.utc)
 operations={
  'content':lambda:r.service.content(r.ids['owner'],sid,doc['id']),
  'classify':lambda:r.service.classify(r.ids['owner'],'INDIVIDUAL',1,sid=sid),
  'upload':lambda:r.service.upload(r.ids['owner'],'synthetic-registration',1,image(),'image/png','synthetic.png',sid=sid),
  'delete':lambda:r.service.request_deletion(r.ids['owner'],doc['id'],doc['revision'],sid=sid),
  'summary':lambda:r.service.summary(r.ids['owner'],sid=sid),
 }
 assert document_race(r,[operations[operation]],after_wait=revoke)==[401]

@pytest.mark.parametrize('status',['SCAN_FAILED','SUPERSEDED'])
def test_cleanup_reconciles_crash_after_attached_canonical_before_promotion(runtime,status):
 from app.models.seller_document import SellerDocument,DocumentBlobIntent
 r=runtime;doc=submit(r)
 with Session(r.engine) as s,s.begin():
  row=s.get(SellerDocument,doc['id']);row.status=status;row.scan_status='ERROR'
  if status=='SUPERSEDED':row.is_current=False
  s.query(DocumentBlobIntent).filter(DocumentBlobIntent.document_id==row.id).update({DocumentBlobIntent.created_at:datetime.now(timezone.utc)-timedelta(hours=2)})
 r.service.cleanup(apply=True)
 assert not r.store.objects

def test_rescan_cleans_previous_unpromoted_canonical(runtime):
 from app.models.seller_document import SellerDocument
 r=runtime;auth=enroll(r);doc=submit(r)
 # Simulate a stored canonical stage interrupted before promotion; preserve
 # quarantine by suppressing the normal post-promotion cleanup on a new upload.
 original=r.service._cleanup_document;r.service._cleanup_document=lambda _:False
 doc=submit(r);r.service._cleanup_document=original
 with Session(r.engine) as s,s.begin():
  row=s.get(SellerDocument,doc['id']);row.status='SCAN_FAILED';row.scan_status='ERROR'
  from app.models.seller_document import DocumentBlobIntent
  for intent in s.scalars(select(DocumentBlobIntent).where(DocumentBlobIntent.document_id==row.id,DocumentBlobIntent.purpose=='quarantine')):intent.state='ATTACHED'
 before=set(r.store.objects)
 result=r.service.rescan(r.ids['reviewer'],auth.sid,doc['id'],doc['revision'])
 assert result['status']=='PENDING_REVIEW'
 with Session(r.engine) as s:
  attached=s.scalars(select(DocumentBlobIntent).where(DocumentBlobIntent.document_id==doc['id'],DocumentBlobIntent.state=='ATTACHED')).all()
 assert len(attached)==1 and attached[0].id not in before

def test_cleanup_preserves_clean_historical_content_until_explicit_retention(runtime):
 from app.models.seller_document import SellerDocument,DocumentBlobIntent
 r=runtime;first=submit(r);submit(r)
 with Session(r.engine) as s,s.begin():
  row=s.get(SellerDocument,first['id']);row.retention={'durations':{'SUPERSEDED':86400}}
  row.state_changed_at=datetime.now(timezone.utc)-timedelta(hours=2)
  for intent in s.scalars(select(DocumentBlobIntent).where(DocumentBlobIntent.document_id==row.id)):
   intent.created_at=datetime.now(timezone.utc)-timedelta(hours=2)
  canonical=s.scalar(select(DocumentBlobIntent.id).where(DocumentBlobIntent.document_id==row.id,DocumentBlobIntent.purpose=='canonical'))
 assert canonical in r.store.objects
 r.service.cleanup(apply=True)
 assert canonical in r.store.objects

def test_upload_under_hold_reconciles_quarantine_after_authorized_release(runtime):
 from app.models.seller_document import SellerDocument,DocumentBlobIntent
 r=runtime;auth=enroll(r)
 scan=r.scanner.scan
 def held_scan(raw):
  scan(raw)
  with Session(r.engine) as s,s.begin():
   for row in s.scalars(select(SellerDocument)):row.legal_hold=True
 r.scanner.scan=held_scan;doc=submit(r)
 with Session(r.engine) as s:
  quarantine=s.scalar(select(DocumentBlobIntent.id).where(DocumentBlobIntent.document_id==doc['id'],DocumentBlobIntent.purpose=='quarantine'))
 assert quarantine in r.store.objects
 r.service.hold(r.ids['reviewer'],auth.sid,doc['id'],doc['revision'],False,'Synthetic authorized hold release')
 r.service.cleanup(apply=True)
 assert quarantine not in r.store.objects

def test_http_malformed_and_unauthorized_uploads_fail_before_storage(runtime):
 r=runtime;url='/api/v1/sellers/me/documents/upload?category=synthetic-registration&expected_version=0'
 assert r.client.post(url,content=image(),headers={'Content-Type':'image/png'}).status_code==401
 token=r.client.post('/api/v1/auth/login',json={'email':'owner@synthetic.example','password':PASSWORD}).json()['access_token'];headers={'Authorization':'Bearer '+token,'Content-Type':'image/png'}
 assert r.client.post(url,content=b'not an image',headers=headers).status_code==422
 assert r.client.post(url,content=image(),headers=headers|{'X-Document-Filename':'../private.png'}).status_code==422
 assert r.client.post(url,content=image(),headers=headers|{'Content-Length':str(5*1024*1024+1)}).status_code==413
 assert not r.store.objects

def document_race(r,operations,after_wait=None):
 """Observe actual coordinator PG sessions waiting on the owner row."""
 from concurrent.futures import ThreadPoolExecutor
 from threading import Barrier,local
 from queue import Queue
 import time
 from sqlalchemy import event
 state=local();pids=Queue();barrier=Barrier(len(operations)+1)
 def before(conn,cursor,statement,params,context,many):
  if getattr(state,'capture',False) and 'FROM users' in statement and 'FOR UPDATE' in statement:
   state.capture=False;pids.put(conn.connection.driver_connection.info.backend_pid)
 def worker(operation):
  state.capture=True;barrier.wait(timeout=15)
  try:return operation()
  except HTTPException as error:return error.status_code
 event.listen(r.engine,'before_cursor_execute',before)
 try:
  with ThreadPoolExecutor(max_workers=len(operations)) as pool:
   with r.engine.begin() as blocker:
    blocker.execute(select(User).where(User.id==r.ids['owner']).with_for_update())
    futures=[pool.submit(worker,op) for op in operations];barrier.wait(timeout=15)
    workers=[pids.get(timeout=15) for _ in operations];deadline=time.monotonic()+8
    with r.engine.connect() as observer:
     while time.monotonic()<deadline:
      waiting=observer.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE pid=ANY(:pids) AND wait_event_type='Lock'"),{'pids':workers});observer.commit()
      if waiting==len(workers):break
      time.sleep(.02)
     else:pytest.fail('Coordinator sessions did not demonstrably wait on owner locks')
    if after_wait:after_wait()
   return [future.result(timeout=20) for future in futures]
 finally:event.remove(r.engine,'before_cursor_execute',before)

def test_concurrent_reviews_have_one_winner(runtime):
 r=runtime;auth=enroll(r);doc=submit(r)
 operation=lambda:r.service.review(r.ids['reviewer'],auth.sid,doc['id'],doc['revision'],'APPROVED')
 results=document_race(r,[operation,operation]);assert sum(isinstance(result,dict) for result in results)==1 and 409 in results

def test_concurrent_review_replacement_never_transfers_approval(runtime):
 r=runtime;auth=enroll(r);doc=submit(r)
 results=document_race(r,[lambda:r.service.review(r.ids['reviewer'],auth.sid,doc['id'],doc['revision'],'APPROVED'),lambda:r.service.upload(r.ids['owner'],'synthetic-registration',1,image(),'image/png','synthetic.png',source='synthetic-race')])
 rows=r.service.summary(r.ids['owner'])['documents'];current=next(row for row in rows if row['is_current'])
 assert current['version']==2 and current['status']=='PENDING_REVIEW' and current['reviewer_id'] is None
 assert next(row for row in rows if row['id']==doc['id'])['status']=='SUPERSEDED'

def test_scanner_completion_cannot_promote_superseded_version(runtime):
 from concurrent.futures import ThreadPoolExecutor
 from threading import Event
 r=runtime;entered=Event();release=Event();original=r.scanner.scan
 def paused(raw):
  if not entered.is_set():entered.set();assert release.wait(15)
  original(raw)
 r.scanner.scan=paused;r.service.classify(r.ids['owner'],'INDIVIDUAL',0)
 with ThreadPoolExecutor(max_workers=1) as pool:
  old=pool.submit(lambda:r.service.upload(r.ids['owner'],'synthetic-registration',0,image(),'image/png','synthetic.png',source='synthetic-paused'))
  try:
   assert entered.wait(10);new=submit(r);assert new['status']=='PENDING_REVIEW'
  finally:release.set()
  assert old.result(timeout=15)['status']=='SUPERSEDED'

def test_mfa_reset_committed_while_review_waits_is_rechecked(runtime):
 from app.services.admin_mfa import AdminMfaService
 r=runtime;auth=enroll(r);doc=submit(r)
 def reset():
  with Session(r.engine) as s,s.begin():assert AdminMfaService(s,r.settings).reset(s.get(User,r.ids['reviewer']),reference='Synthetic independent reset reference')
 result=document_race(r,[lambda:r.service.review(r.ids['reviewer'],auth.sid,doc['id'],doc['revision'],'APPROVED')],after_wait=reset)
 assert result==[401]
 assert r.service.summary(r.ids['owner'])['documents'][0]['status']=='PENDING_REVIEW'

def test_concurrent_hold_and_delete_cannot_delete_a_held_version(runtime):
 r=runtime;auth=enroll(r);doc=submit(r);requested=r.service.request_deletion(r.ids['owner'],doc['id'],doc['revision'])
 results=document_race(r,[lambda:r.service.hold(r.ids['reviewer'],auth.sid,doc['id'],requested['revision'],True,'Synthetic preservation authority'),lambda:r.service.delete(r.ids['reviewer'],auth.sid,doc['id'],requested['revision'],'Synthetic deletion authority')])
 row=r.service.summary(r.ids['owner'])['documents'][0]
 assert 409 in results
 assert (row['legal_hold'] and row['status']!='DELETED' and r.store.objects) or (row['status']=='DELETED' and not row['legal_hold'] and not r.store.objects)
