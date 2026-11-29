"""Business approval is separate from identity, GST and listing verification."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from fastapi import HTTPException
from sqlalchemy import select,func
from app.models.seller_business import SellerBusiness
from app.models.user import User
from app.models.business_review import BusinessReviewEvent
from app.services.users import require_user
from app.services.operations import write_operation

@dataclass(frozen=True)
class VerifiedReviewAuthority:
    """Trusted server proof, never request data. No HTTP issuer exists in 7B.

    The review dependency always denies while MFA is unavailable. Only isolated
    domain tests construct synthetic proof; Phase 7C must supply a real issuer.
    """
    actor_id: int
    verified_at: datetime
    session_id: str | None = None

def lock_business_parties(session,admin_id,owner_id):
    # All user rows sorted before business/listing, matching property operations.
    session.scalars(select(User).where(User.id.in_({admin_id,owner_id})).order_by(User.id)
        .with_for_update().execution_options(populate_existing=True)).all()
    require_user(session,admin_id,role='ADMIN')
    require_user(session,owner_id,role='SELLER')

def approval_clause(owner_id):
    return select(SellerBusiness.user_id).where(
        SellerBusiness.user_id==owner_id,SellerBusiness.review_status=='APPROVED',
        func.coalesce(SellerBusiness.details['business_paused'].as_boolean(),False).is_(False)).exists()

def require_business_approved(session,owner_id):
    require_user(session,owner_id,role='SELLER',lock='shared')
    row=session.scalar(select(SellerBusiness).where(SellerBusiness.user_id==owner_id)
        .with_for_update(read=True).execution_options(populate_existing=True))
    if row is None or row.review_status!='APPROVED':
        raise HTTPException(409,'Business approval is required for new selling or publication')
    if (row.details or {}).get('business_paused',False):
        raise HTTPException(409,'Business is paused; existing obligations remain available')
    return row

def review_view(row):
    return dict(status=row.review_status if row else 'DRAFT',version=row.review_version if row else 0,
        reason=row.review_reason if row else None,submitted_at=row.submitted_at if row else None,
        reviewed_at=row.reviewed_at if row else None,
        reviewer_id=str(row.reviewer_id) if row and row.reviewer_id else None)

def record_change(session,row,actor,previous,action,reason=None):
    row.review_version=(row.review_version or 0)+1
    session.add(BusinessReviewEvent(business_user_id=row.user_id,actor_id=actor,
        action=action,previous_status=previous,next_status=row.review_status,
        version=row.review_version,reason=reason))

def invalidate_business_review(session,owner,action,changes=None,*,force=False):
    """Owner must be locked first; every material edit invalidates stale decisions."""
    row=session.scalar(select(SellerBusiness).where(SellerBusiness.user_id==owner)
        .with_for_update().execution_options(populate_existing=True))
    if row is None:return
    changes=changes or {}
    def equivalent(left,right):
        if left is None or right is None:return left is right
        try:return Decimal(str(left))==Decimal(str(right))
        except InvalidOperation:return str(left)==str(right)
    if not force and all(equivalent((row.details or {}).get(k),v) for k,v in changes.items()):return
    previous=row.review_status
    if previous=='APPROVED':
        row.review_status='PENDING_REVIEW';row.submitted_at=datetime.now(timezone.utc)
        row.review_reason=None;row.reviewer_id=None;row.reviewed_at=None
    row.details=dict(row.details or {},**changes)
    if row.review_status!='APPROVED':row.details=dict(row.details,visibility='LOCAL')
    record_change(session,row,owner,previous,action)
    session.flush()

class BusinessReviewService:
    def __init__(self,session):self.session=session

    @write_operation
    def review(self,authority,owner,expected_version,status,reason=None):
        if not isinstance(authority,VerifiedReviewAuthority):
            raise HTTPException(403,'Verified MFA-backed review authority is required')
        now=datetime.now(timezone.utc)
        if authority.verified_at.tzinfo is None or not timedelta(0)<=now-authority.verified_at<=timedelta(minutes=5):
            raise HTTPException(403,'Fresh MFA-backed review authority is required')
        if authority.actor_id==owner:raise HTTPException(403,'Self review is forbidden')
        lock_business_parties(self.session,authority.actor_id,owner)
        if authority.session_id:
            from app.services.admin_mfa import assurance
            assurance(self.session,self.session.get(User,authority.actor_id),authority.session_id,recent=True)
        row=self.session.scalar(select(SellerBusiness).where(SellerBusiness.user_id==owner)
            .with_for_update().execution_options(populate_existing=True))
        if not row:raise HTTPException(404,'Business application not found')
        if type(expected_version) is not int or expected_version!=row.review_version:
            raise HTTPException(409,'Business changed after review; reload before deciding')
        allowed={'APPROVED':{'PENDING_REVIEW','SUSPENDED'},'REJECTED':{'PENDING_REVIEW'},
            'SUSPENDED':{'DRAFT','PENDING_REVIEW','APPROVED','REJECTED'}}
        if row.review_status not in allowed.get(status,set()):
            raise HTTPException(409,'Business review transition is not permitted')
        reason=reason.strip() if isinstance(reason,str) else None
        if reason and len(reason)>1200:raise HTTPException(422,'Review reason is too long')
        if (status in {'REJECTED','SUSPENDED'} or row.review_status=='SUSPENDED') and not reason:
            raise HTTPException(422,'A review reason is required')
        previous=row.review_status
        row.review_status=status;row.review_reason=reason
        row.reviewer_id=authority.actor_id;row.reviewed_at=now
        row.details=dict(row.details,visibility='LOCAL')
        record_change(self.session,row,authority.actor_id,previous,status,reason)
        self.session.flush()
        return review_view(row)
