"""Controlled seller beta lifecycle; generated PostgreSQL schemas only."""
from datetime import timedelta
from uuid import uuid4
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app.models.seller_business import SellerBusiness
from app.models.seller_booking import SellerBooking
from app.models.events import AuditEvent
from app.services.seller_business import BusinessService
from app.services.business_review import require_business_approved,approval_clause
from app.services.seller_availability import AvailabilityService
from app.schemas.seller_availability import BookingInput
from test_seller_module import profile,engagement,future_slot
from test_authentication import auth_client
from test_authorization import bearer
from test_service_concurrency import concurrency_engine,race_while_locked

def approved(db,records):
 actor=records['seller_user'].id;BusinessService(db).save(actor,profile())
 from test_seller_phase7b import reviewer,review
 admin=reviewer(db);review(db,admin,actor,'APPROVED');row=db.get(SellerBusiness,actor)
 return actor,row

def test_pause_is_separate_from_review_and_survives_profile_edits(db,records):
 actor,row=approved(db,records);service=BusinessService(db)
 result=service.set_paused(actor,True,row.review_version)
 assert result['paused'] and not result['commercial_actions_allowed'] and row.review_status=='APPROVED'
 with pytest.raises(HTTPException) as error:require_business_approved(db,actor)
 assert error.value.status_code==409
 assert not db.scalar(select(approval_clause(actor)))
 service.save(actor,profile())
 assert service.get(actor)['paused'] and 'business_paused' not in service.get(actor)['details']
 assert records['order'].id is not None and db.get(SellerBooking,-1) is None
 result=service.set_paused(actor,False,row.review_version)
 assert not result['paused'] and result['commercial_actions_allowed']
 assert db.scalar(select(approval_clause(actor)))

def test_reactivation_requires_current_review_and_expected_version(db,records):
 actor,row=approved(db,records);service=BusinessService(db);version=row.review_version
 service.set_paused(actor,True,version)
 with pytest.raises(HTTPException) as error:service.set_paused(actor,False,version)
 assert error.value.status_code==409
 row.review_status='SUSPENDED';row.review_reason='Synthetic suspension';db.flush()
 from app.services.errors import InactiveUser
 with pytest.raises(HTTPException):service.set_paused(actor,False,row.review_version)
 assert service.get(actor)['paused']
 records['seller_user'].is_active=False;db.flush()
 with pytest.raises(InactiveUser):service.set_paused(actor,False,row.review_version)

def test_paused_business_can_fulfill_and_reschedule_existing_accepted_work(db,records):
 from app.schemas.seller_availability import BookingRescheduleInput
 actor,row=approved(db,records);work=engagement(db,records);start,end=future_slot()
 service=AvailabilityService(db)
 original=service.schedule(actor,BookingInput(engagement_id=work.id,starts_at=start,ends_at=end,request_key=uuid4()))[0]
 BusinessService(db).set_paused(actor,True,row.review_version)
 body=BookingRescheduleInput(starts_at=start+timedelta(hours=2),ends_at=end+timedelta(hours=2),expected_starts_at=start,expected_ends_at=end,request_key=uuid4())
 result=service.reschedule(actor,int(original['id']),body)
 assert len(result)==1 and result[0]['id']==original['id']
 assert service.reschedule(actor,int(original['id']),body)==result
 assert db.scalar(select(AuditEvent).where(AuditEvent.action=='BOOKING_RESCHEDULED')) is not None
 with pytest.raises(HTTPException):service.reschedule(actor,int(original['id']),body.model_copy(update={'request_key':uuid4()}))
 service.cancel(actor,int(original['id']))
 next_body=body.model_copy(update={'starts_at':start+timedelta(hours=3),'ends_at':end+timedelta(hours=3),'expected_starts_at':body.starts_at,'expected_ends_at':body.ends_at,'request_key':uuid4()})
 assert service.reschedule(actor,int(original['id']),next_body)[0]['status']=='SCHEDULED'
 assert db.get(SellerBooking,int(original['id'])) is not None

def test_reschedule_checks_ownership_completion_hours_and_conflicts(db,records):
 from app.schemas.seller_availability import BookingRescheduleInput
 actor,row=approved(db,records);a=engagement(db,records);b=engagement(db,records,'second');start,end=future_slot()
 service=AvailabilityService(db)
 first=service.schedule(actor,BookingInput(engagement_id=a.id,starts_at=start,ends_at=end,request_key=uuid4()))[0]
 service.schedule(actor,BookingInput(engagement_id=b.id,starts_at=start+timedelta(hours=2),ends_at=end+timedelta(hours=2),request_key=uuid4()))
 body=BookingRescheduleInput(starts_at=start+timedelta(hours=2),ends_at=end+timedelta(hours=2),expected_starts_at=start,expected_ends_at=end,request_key=uuid4())
 with pytest.raises(HTTPException) as error:service.reschedule(actor,int(first['id']),body)
 assert error.value.status_code==409
 from app.services.errors import InvalidRole
 with pytest.raises(InvalidRole):service.reschedule(records['buyer'].id,int(first['id']),body)
 with pytest.raises(HTTPException):service.reschedule(actor,int(first['id']),body.model_copy(update={'starts_at':start+timedelta(hours=20),'ends_at':end+timedelta(hours=20)}))
 a.status='COMPLETED';db.flush()
 with pytest.raises(HTTPException):service.reschedule(actor,int(first['id']),body)

def test_http_pause_has_strict_state_ownership_and_real_session_checks(auth_client,db,records):
 actor,row=approved(db,records);headers=bearer(actor)
 assert auth_client.put('/api/v1/sellers/me/business/state',headers=headers,json={'paused':'yes','expected_version':row.review_version}).status_code==422
 assert auth_client.put('/api/v1/sellers/me/business/state',headers=bearer(records['buyer'].id),json={'paused':True,'expected_version':row.review_version}).status_code==403
 assert auth_client.put('/api/v1/sellers/me/business',headers=headers,json=profile().model_dump(mode='json')|{'business_paused':False}).status_code==422
 result=auth_client.put('/api/v1/sellers/me/business/state',headers=headers,json={'paused':True,'expected_version':row.review_version})
 assert result.status_code==200 and result.json()['paused']
 assert auth_client.patch(f"/api/v1/products/{records['product'].id}/activation",headers=headers,json={'is_active':True}).status_code==409

def test_completed_booking_cannot_be_cancelled_and_duplicate_cancel_is_noop(db,records):
 actor,row=approved(db,records);work=engagement(db,records);start,end=future_slot();service=AvailabilityService(db)
 booking=service.schedule(actor,BookingInput(engagement_id=work.id,starts_at=start,ends_at=end,request_key=uuid4()))[0];booking_id=int(booking['id'])
 work.status='COMPLETED';db.flush()
 with pytest.raises(HTTPException):service.cancel(actor,booking_id)
 assert db.get(SellerBooking,booking_id).status=='SCHEDULED'
 work.status='ACCEPTED';db.flush();service.cancel(actor,booking_id);service.cancel(actor,booking_id)
 assert len(db.scalars(select(AuditEvent).where(AuditEvent.action=='BOOKING_CANCELLED',AuditEvent.entity_id==booking_id)).all())==1

def test_booking_history_pages_are_owned_and_reach_older_records(db,records):
 actor,row=approved(db,records);service=AvailabilityService(db);start,end=future_slot()
 for index in range(2):
  work=engagement(db,records,str(index));service.schedule(actor,BookingInput(engagement_id=work.id,starts_at=start+timedelta(hours=index),ends_at=end+timedelta(hours=index),request_key=uuid4()))
 first=service.bookings(actor,offset=0,limit=1);second=service.bookings(actor,offset=1,limit=1)
 assert len(first)==len(second)==1 and first[0]['id']!=second[0]['id']
 assert service.bookings(actor,offset=2,limit=1)==[]
 with pytest.raises(HTTPException):service.bookings(actor,offset=-1,limit=1)

def test_concurrent_reschedules_have_one_current_schedule(concurrency_engine):
 from types import SimpleNamespace
 from sqlalchemy.orm import Session
 from app.models import User
 from app.schemas.seller_availability import BookingRescheduleInput
 engine=concurrency_engine
 with Session(engine,expire_on_commit=False) as db,db.begin():
  owner=User(name='Synthetic owner',email=f'{uuid4().hex}@example.com',phone=uuid4().hex,password_hash='unused',role='SELLER')
  buyer=User(name='Synthetic buyer',email=f'{uuid4().hex}@example.com',phone=uuid4().hex,password_hash='unused',role='BUYER')
  db.add_all([owner,buyer]);db.flush();actor=owner.id;BusinessService(db).save(actor,profile())
  work=engagement(db,dict(seller_user=owner,buyer=buyer));start,end=future_slot()
  booking=AvailabilityService(db).schedule(actor,BookingInput(engagement_id=work.id,starts_at=start,ends_at=end,request_key=uuid4()))[0];booking_id=int(booking['id'])
 def operation(shift):
  def run(db):
   try:
    AvailabilityService(db).reschedule(actor,booking_id,BookingRescheduleInput(starts_at=start+timedelta(hours=shift),ends_at=end+timedelta(hours=shift),expected_starts_at=start,expected_ends_at=end,request_key=uuid4()));return 'SCHEDULED'
   except HTTPException as error:return error.status_code
  return run
 result=race_while_locked(engine,select(User).where(User.id==actor).with_for_update(),[operation(1),operation(2)],expected_query='users')
 assert sorted(map(str,result))==['409','SCHEDULED']
 with Session(engine) as db:
  assert len(db.scalars(select(SellerBooking)).all())==1

@pytest.mark.parametrize('operation',['pause','availability','schedule','reschedule','cancel'])
def test_seller_mutation_rechecks_a_previously_loaded_session_after_revocation(concurrency_engine,operation):
 from sqlalchemy.orm import Session
 from app.models import User
 from app.models.auth_session import AuthSession
 from app.services.refresh_sessions import RefreshSessionService
 engine=concurrency_engine
 with Session(engine,expire_on_commit=False) as db,db.begin():
  owner=User(name='Synthetic owner',email=f'{uuid4().hex}@example.com',phone=uuid4().hex,password_hash='unused',role='SELLER')
  buyer=User(name='Synthetic buyer',email=f'{uuid4().hex}@example.com',phone=uuid4().hex,password_hash='unused',role='BUYER')
  db.add_all([owner,buyer]);db.flush();actor=owner.id;BusinessService(db).save(actor,profile());family,_=RefreshSessionService(db).create(owner);sid=family.id
  work=engagement(db,dict(seller_user=owner,buyer=buyer));work_id=work.id;start,end=future_slot()
  booking=AvailabilityService(db).schedule(actor,BookingInput(engagement_id=work_id,starts_at=start,ends_at=end,request_key=uuid4()))[0]
 with Session(engine) as db,db.begin():
  cached=db.get(AuthSession,sid)
  with Session(engine) as other,other.begin():
   from datetime import datetime,timezone
   other.get(AuthSession,sid).revoked_at=datetime.now(timezone.utc)
  assert cached.revoked_at is None
  from app.schemas.seller_availability import AvailabilityInput,BookingRescheduleInput
  mutations={
   'pause':lambda:BusinessService(db).set_paused(actor,True,db.get(SellerBusiness,actor).review_version,sid=sid),
   'availability':lambda:AvailabilityService(db).save(actor,AvailabilityInput(),sid=sid),
   'schedule':lambda:AvailabilityService(db).schedule(actor,BookingInput(engagement_id=work_id,starts_at=start,ends_at=end,request_key=uuid4()),sid=sid),
   'reschedule':lambda:AvailabilityService(db).reschedule(actor,int(booking['id']),BookingRescheduleInput(starts_at=start+timedelta(hours=2),ends_at=end+timedelta(hours=2),expected_starts_at=start,expected_ends_at=end,request_key=uuid4()),sid=sid),
   'cancel':lambda:AvailabilityService(db).cancel(actor,int(booking['id']),sid=sid),
  }
  with pytest.raises(HTTPException) as error:mutations[operation]()
  assert error.value.status_code==401

def test_old_reschedule_key_cannot_replay_after_window_returns_to_original(db,records):
 from app.schemas.seller_availability import BookingRescheduleInput
 actor,row=approved(db,records);work=engagement(db,records);start,end=future_slot();service=AvailabilityService(db)
 booking_id=int(service.schedule(actor,BookingInput(engagement_id=work.id,starts_at=start,ends_at=end,request_key=uuid4()))[0]['id'])
 first=BookingRescheduleInput(starts_at=start+timedelta(hours=1),ends_at=end+timedelta(hours=1),expected_starts_at=start,expected_ends_at=end,request_key=uuid4())
 service.reschedule(actor,booking_id,first)
 second=BookingRescheduleInput(starts_at=start,ends_at=end,expected_starts_at=first.starts_at,expected_ends_at=first.ends_at,request_key=uuid4())
 service.reschedule(actor,booking_id,second)
 with pytest.raises(HTTPException) as error:service.reschedule(actor,booking_id,first)
 assert error.value.status_code==409 and db.get(SellerBooking,booking_id).starts_at==start

def test_http_old_cancel_cannot_cancel_a_new_reservation(auth_client,db,records):
 from app.schemas.seller_availability import BookingRescheduleInput
 actor,row=approved(db,records);work=engagement(db,records);start,end=future_slot();service=AvailabilityService(db)
 booking_id=int(service.schedule(actor,BookingInput(engagement_id=work.id,starts_at=start,ends_at=end,request_key=uuid4()))[0]['id'])
 old_key=db.get(SellerBooking,booking_id).request_key;headers=bearer(actor);url=f'/api/v1/sellers/me/business/bookings/{booking_id}/cancel'
 assert auth_client.post(url,headers=headers,json={'expected_schedule_key':old_key}).status_code==200
 service.reschedule(actor,booking_id,BookingRescheduleInput(starts_at=start+timedelta(hours=1),ends_at=end+timedelta(hours=1),expected_starts_at=start,expected_ends_at=end,request_key=uuid4()))
 assert auth_client.post(url,headers=headers,json={'expected_schedule_key':old_key}).status_code==409
 assert db.get(SellerBooking,booking_id).status=='SCHEDULED'
