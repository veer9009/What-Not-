"""Synthetic approval fixtures for tests of existing commerce; no identity verification."""
from datetime import datetime,timezone
from app.models.seller_business import SellerBusiness
from app.services.business_review import BusinessReviewService,VerifiedReviewAuthority

def approve_commerce_owner(session,owner):
    """Opt-in admission for legacy commerce fixtures; never used by denial tests."""
    from uuid import uuid4
    from app.models import User
    row=session.get(SellerBusiness,owner)
    if row is not None and row.review_status=='APPROVED':return row
    suffix=uuid4().hex
    admin=User(name='Synthetic commerce reviewer',email=f'review-{suffix}@example.test',
        phone=suffix,role='ADMIN',password_hash='synthetic-unused',is_active=True)
    session.add(admin);session.flush()
    if row is not None and row.review_status=='DRAFT':row.review_status='PENDING_REVIEW'
    return approved_business(session,owner,admin)

def approved_business(session,owner,admin):
    row=session.get(SellerBusiness,owner)
    if row is None:
        row=SellerBusiness(user_id=owner,details={},gst={},media={},availability={},review_status='PENDING_REVIEW')
        session.add(row);session.flush()
    if row.review_status!='APPROVED':
        assert row.review_status=='PENDING_REVIEW'
        BusinessReviewService(session).review(VerifiedReviewAuthority(admin.id,datetime.now(timezone.utc)),owner,row.review_version,'APPROVED')
    return row
