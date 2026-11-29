from typing import Annotated, Literal
from fastapi import APIRouter, Request, Response, HTTPException, Depends,Query
from app.api.contracts import IdentifierPath
from datetime import datetime, timezone
from pydantic import Field
from app.schemas.common import ContractModel
from app.api.dependencies import Seller, Admin, TransactionSession, require_verified_business_reviewer,get_access_subject
from app.schemas.seller_business import BusinessInput
from app.services.seller_business import BusinessService
from app.schemas.seller_availability import AvailabilityInput,BookingInput,BookingRescheduleInput,BookingCancelInput
from app.services.seller_availability import AvailabilityService
from datetime import date

router=APIRouter(prefix='/sellers/me/business',tags=['Seller business'])

@router.get('/account')
def account_information(user:Seller,response:Response):
    """Private own-account information; never extend public seller responses."""
    response.headers['Cache-Control']='private, no-store'
    return dict(name=user.name,email=user.email,phone=user.phone or None,
                email_verified=user.email_verified_at is not None,
                phone_verified=user.phone_verified_at is not None)

@router.get('')
def get_business(user:Seller,session:TransactionSession,request:Request):
    return BusinessService(session,request.app.state.settings).get(user.id)

@router.put('')
def save_business(data:BusinessInput,user:Seller,session:TransactionSession,request:Request):
    return BusinessService(session,request.app.state.settings).save(user.id,data)

class PauseInput(ContractModel):
    paused:bool=Field(strict=True)
    expected_version:int=Field(strict=True,ge=0)

@router.put('/state')
def set_business_state(data:PauseInput,user:Seller,session:TransactionSession,request:Request,subject:dict=Depends(get_access_subject)):
    return BusinessService(session,request.app.state.settings).set_paused(user.id,data.paused,data.expected_version,subject['sid'])

@router.get('/summary')
def summary(user:Seller,session:TransactionSession,period:Literal['week','month','year','lifetime']='lifetime'):
    return BusinessService(session).summary(user.id,period)

@router.get('/reviews')
def reviews(user:Seller,session:TransactionSession):return BusinessService(session).reviews(user.id)

@router.get('/financials')
def seller_financials(user:Seller,session:TransactionSession):
    from app.services.seller_financials import financials
    return financials(session,user.id)

@router.get('/availability')
def availability(user:Seller,session:TransactionSession,date:date|None=None):return AvailabilityService(session).get(user.id,date)
@router.put('/availability')
def set_availability(data:AvailabilityInput,user:Seller,session:TransactionSession,subject:dict=Depends(get_access_subject)):return AvailabilityService(session).save(user.id,data,subject['sid'])
@router.get('/bookings')
def bookings(user:Seller,session:TransactionSession,offset:int=Query(0,ge=0,le=100000),limit:int=Query(50,ge=1,le=100)):return AvailabilityService(session).bookings(user.id,offset,limit)
@router.post('/bookings')
def schedule(data:BookingInput,user:Seller,session:TransactionSession,subject:dict=Depends(get_access_subject)):return AvailabilityService(session).schedule(user.id,data,subject['sid'])
@router.put('/bookings/{booking_id}')
def reschedule_booking(booking_id:IdentifierPath,data:BookingRescheduleInput,user:Seller,session:TransactionSession,subject:dict=Depends(get_access_subject)):return AvailabilityService(session).reschedule(user.id,booking_id,data,subject['sid'])
@router.post('/bookings/{booking_id}/cancel')
def cancel_booking(booking_id:IdentifierPath,data:BookingCancelInput,user:Seller,session:TransactionSession,subject:dict=Depends(get_access_subject)):return AvailabilityService(session).cancel(user.id,booking_id,data.expected_schedule_key,subject['sid'])

class GstInput(ContractModel):
    gstin:str=Field(max_length=15)

@router.post('/gst/verify')
def gst_verify(data:GstInput,user:Seller,session:TransactionSession,request:Request):
    from app.services.gst import verify_gst
    from app.services.abuse import check_action_limit
    from app.services.operations import write_operation
    settings=request.app.state.settings
    check_action_limit(session,settings,'gst_verify',user.id)
    service=BusinessService(session,settings)
    row=service.row(user.id,True)
    if row is None:raise HTTPException(409,'Save your business profile first')
    result=verify_gst(data.gstin,settings)
    now=datetime.now(timezone.utc).isoformat()
    # Every number/result change revokes previous ownership and eligibility approval.
    row.gst=result.model_dump()|dict(gstin=data.gstin.strip().upper(),checked_at=now,verified_at=now if result.status=='ACTIVE' and result.source=='LIVE' else None,ownership_status='PENDING',eligibility_status='PENDING')
    row.details=dict(row.details,visibility='LOCAL')
    session.flush()
    return row.gst

@router.post('/media/{slot}')
async def upload_media(slot:Literal['profile','logo','hero'],user:Seller,session:TransactionSession,request:Request):
    from starlette.concurrency import run_in_threadpool
    from app.api.routes.product_images import image_bytes
    from app.services.business_media import BusinessMediaService
    from app.services.abuse import check_action_limit
    from app.storage.product_images import ImageValidationError,ImageStorageError
    service=BusinessMediaService(session,request.app.state.settings)
    await run_in_threadpool(service.owned,user.id)
    await run_in_threadpool(check_action_limit,session,request.app.state.settings,'image_upload',user.id)
    raw=await image_bytes(request)
    try:return await run_in_threadpool(service.upload,user.id,slot,raw)
    except ImageValidationError:raise HTTPException(422,'Choose a static JPG, PNG or WebP image up to 5 MiB and 16 million pixels') from None
    except ImageStorageError:raise HTTPException(503,'Business image storage unavailable') from None

@router.post('/media/{slot}/remove')
def remove_media(slot:Literal['profile','logo','hero'],user:Seller,session:TransactionSession,request:Request):
    from app.services.business_media import BusinessMediaService
    return BusinessMediaService(session,request.app.state.settings).remove(user.id,slot)

class ReachInput(ContractModel):
    delivery_radius_km:int=Field(strict=True,ge=1,le=50)
    visibility:Literal['LOCAL','NATIONWIDE']='LOCAL'

@router.put('/reach')
def reach(data:ReachInput,user:Seller,session:TransactionSession,request:Request):
    return BusinessService(session,request.app.state.settings).reach(user.id,data.delivery_radius_km,data.visibility)

class GstApproval(ContractModel):
    gstin:str=Field(min_length=15,max_length=15)
    checked_at:str=Field(min_length=1,max_length=64)
    ownership_status:Literal['APPROVED','REJECTED']
    eligibility_status:Literal['APPROVED','REJECTED']
    evidence_reference:str=Field(min_length=10,max_length=1000)

from app.services.business_review import VerifiedReviewAuthority, lock_business_parties

@router.post('/admin/{seller_user_id}/gst-review')
def review_gst(seller_user_id:int,data:GstApproval,user:Admin,session:TransactionSession,request:Request,
        authority:Annotated[VerifiedReviewAuthority,Depends(require_verified_business_reviewer)]):
    from sqlalchemy import select
    from app.models.seller_business import SellerBusiness
    from app.models.events import AuditEvent
    from app.models import User
    lock_business_parties(session,user.id,seller_user_id)
    from app.services.admin_mfa import assurance
    assurance(session,session.get(User,user.id),authority.session_id,recent=True,settings=request.app.state.settings)
    row=session.scalar(select(SellerBusiness).where(SellerBusiness.user_id==seller_user_id).with_for_update().execution_options(populate_existing=True))
    gst=row.gst if row else {}
    if not row or gst.get('status')!='ACTIVE' or gst.get('source')!='LIVE' or gst.get('gstin')!=data.gstin or gst.get('checked_at')!=data.checked_at:
        raise HTTPException(409,'Review the current genuine active registration before approving')
    row.gst=gst|dict(ownership_status=data.ownership_status,eligibility_status=data.eligibility_status,reviewed_at=datetime.now(timezone.utc).isoformat())
    row.details=dict(row.details,visibility='LOCAL')
    session.add(AuditEvent(actor_id=user.id,entity_type='seller_business',entity_id=seller_user_id,action='GST_ELIGIBILITY_REVIEW',reason=data.evidence_reference))
    return {'reviewed':True}


class PlatformFeedbackInput(ContractModel):
    rating:int=Field(strict=True,ge=1,le=5)
    comment:str=Field(default='',max_length=2000)

def feedback_view(row):
    return dict(rating=row.rating,comment=row.comment,updated_at=row.updated_at) if row else None

@router.get('/platform-feedback')
def get_platform_feedback(user:Seller,session:TransactionSession,response:Response):
    from app.models.seller_feedback import SellerFeedback
    response.headers['Cache-Control']='private, no-store'
    return feedback_view(session.get(SellerFeedback,user.id))

@router.put('/platform-feedback')
def set_platform_feedback(data:PlatformFeedbackInput,user:Seller,session:TransactionSession,request:Request,response:Response):
    from sqlalchemy.dialects.postgresql import insert
    from sqlalchemy import func
    from app.models.seller_feedback import SellerFeedback
    from app.services.abuse import check_action_limit
    check_action_limit(session,request.app.state.settings,'seller_feedback',user.id)
    statement=insert(SellerFeedback).values(user_id=user.id,rating=data.rating,comment=data.comment)
    statement=statement.on_conflict_do_update(index_elements=[SellerFeedback.user_id],set_=dict(rating=data.rating,comment=data.comment,updated_at=func.now())).returning(SellerFeedback)
    response.headers['Cache-Control']='private, no-store'
    return feedback_view(session.scalar(statement))

@router.get('/platform-feedback/review')
def review_platform_feedback(user:Admin,session:TransactionSession,response:Response,offset:int=0):
    from sqlalchemy import select
    from app.models.seller_feedback import SellerFeedback
    if offset<0 or offset>1000000:raise HTTPException(422,'Invalid page')
    response.headers['Cache-Control']='private, no-store'
    return [dict(user_id=str(row.user_id),**feedback_view(row)) for row in session.scalars(select(SellerFeedback).order_by(SellerFeedback.updated_at.desc(),SellerFeedback.user_id).offset(offset).limit(50))]
