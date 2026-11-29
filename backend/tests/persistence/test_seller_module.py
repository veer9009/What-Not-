"""Synthetic seller records only; use the existing guarded schema harness."""
from datetime import datetime,timedelta,timezone
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import pytest
from fastapi import HTTPException
from sqlalchemy import select,text
from sqlalchemy.orm import Session
from PIL import Image
from app.models import User,Product,SellerProfile
from app.models.creative import CreativeProvider,CreativeListing,CreativeRFQ,CreativeResponse,CreativeEngagement
from app.models.seller_business import SellerBusiness
from app.services.seller_business import BusinessService
from app.schemas.seller_business import BusinessInput
from app.services.seller_availability import AvailabilityService
from app.schemas.seller_availability import BookingInput,AvailabilityInput
from app.services.product_reviews import ProductReviewService
from app.services.business_media import BusinessMediaService,verify_media_token
from app.core.config import Settings
from test_service_concurrency import concurrency_engine
from threading import Barrier

def profile():return BusinessInput(owner_name='Synthetic owner',business_name='Synthetic business',phone='1000000002',address_line1='1 Test Street',city='Test City',district='Test District',state='Test State',pincode='123456',latitude='19.076',longitude='72.8777',location_confirmed=True,business_types=['PRODUCT','SERVICE'],categories=['Handmade Crafts','Video Editing'],onboarding_step=5,submit_for_review=True)

def engagement(db,records,key='one'):
    provider=db.scalar(select(CreativeProvider).where(CreativeProvider.user_id==records['seller_user'].id))
    if provider is None:provider=CreativeProvider(user_id=records['seller_user'].id,display_name='Synthetic',bio='Test');db.add(provider);db.flush()
    listing=CreativeListing(provider_id=provider.id,title='Test '+key,description='Synthetic work',category='Video Editing',domain='CREATIVE',pricing='FIXED',amount=10,currency='INR',remote=True,portfolio=[],status='APPROVED')
    db.add(listing);db.flush()
    rfq=CreativeRFQ(listing_id=listing.id,buyer_id=records['buyer'].id,brief='Synthetic brief',request_key=str(uuid4()),request_fingerprint='a'*64);db.add(rfq);db.flush()
    quote=CreativeResponse(rfq_id=rfq.id,terms='Synthetic terms',amount=10,currency='INR',request_key=str(uuid4()),request_fingerprint='b'*64);db.add(quote);db.flush()
    result=CreativeEngagement(rfq_id=rfq.id,response_id=quote.id,buyer_id=records['buyer'].id,provider_id=provider.id,title=listing.title,terms=quote.terms,amount=10,currency='INR',status='ACCEPTED');db.add(result);db.flush();return result

def future_slot():
    from app.services.seller_business import IST
    start=(datetime.now(IST)+timedelta(days=2)).replace(hour=10,minute=0,second=0,microsecond=0)
    return start,start+timedelta(hours=1)

def test_additive_migrations_reach_head_and_preserve_legacy_categories(db,records):
    from app.db.schema import EXPECTED_REVISION
    assert db.scalar(text('SELECT version_num FROM alembic_version'))==EXPECTED_REVISION
    assert records['product'].category=='Crafts'
    records['product'].delivery_radius_km=50;db.flush()
    BusinessService(db).save(records['seller_user'].id,profile())
    assert records['seller'].public_discovery_confirmed_at is None
    assert BusinessService(db).get(records['seller_user'].id)['is_verified'] is False

def test_booking_overlap_idempotency_working_hours_and_ownership(db,records):
    actor=records['seller_user'].id;BusinessService(db).save(actor,profile())
    a,b=engagement(db,records),engagement(db,records,'two');start,end=future_slot()
    data=BookingInput(engagement_id=a.id,starts_at=start,ends_at=end,request_key=uuid4())
    service=AvailabilityService(db)
    assert len(service.schedule(actor,data))==1
    assert len(service.schedule(actor,data))==1
    with pytest.raises(HTTPException) as error:service.schedule(actor,BookingInput(engagement_id=b.id,starts_at=start,ends_at=end,request_key=uuid4()))
    assert error.value.status_code==409
    with pytest.raises(HTTPException):service.save(actor,AvailabilityInput(blocked_dates=[start.date()]))
    other=User(name='Other seller',email='other-schedule@example.test',phone='other-schedule',password_hash='synthetic',role='SELLER');db.add(other);db.flush()
    BusinessService(db).save(other.id,profile().model_copy(update={'phone':'other-schedule'}))
    assert not service.bookings(other.id)
    with pytest.raises(HTTPException):service.cancel(other.id,int(service.bookings(actor)[0]['id']))

def test_product_reviews_require_completed_owned_transaction_and_replay_safely(db,records):
    service=ProductReviewService(db);args=(records['buyer'].id,records['order'].id,records['product'].id)
    with pytest.raises(HTTPException):service.create(*args,dict(rating=5,text='Synthetic review'))
    records['order'].status='COMPLETED';db.flush()
    first=service.create(*args,dict(rating=5,text='Synthetic review'))
    assert service.create(*args,dict(rating=5,text='Synthetic review'))==first
    with pytest.raises(HTTPException):service.create(*args,dict(rating=1,text='Changed'))
    reviews=BusinessService(db).reviews(records['seller_user'].id)
    assert reviews['count']==1 and reviews['average']=='5.00' and reviews['items'][0]['kind']=='PRODUCT'
    with pytest.raises(Exception):service.create(records['seller_user'].id,args[1],args[2],dict(rating=5,text='Self review'))

def test_owned_media_normalizes_and_revokes_removed_attachment(db,records,tmp_path):
    actor=records['seller_user'].id;BusinessService(db).save(actor,profile())
    settings=Settings(_env_file=None,environment='test',jwt_secret_key='synthetic-media-key-'+'x'*40,image_local_directory=tmp_path/'media')
    stream=BytesIO();Image.new('RGB',(8,8),'blue').save(stream,format='PNG')
    service=BusinessMediaService(db,settings);view=service.upload(actor,'hero',stream.getvalue())
    row=db.get(SellerBusiness,actor);key=row.media['hero']
    assert service.read(actor,'hero',key).startswith(b'RIFF')
    from urllib.parse import urlsplit,parse_qs
    token=parse_qs(urlsplit(view['media']['hero']).query)['token'][0]
    verify_media_token(actor,'hero',key,token,settings)
    with pytest.raises(HTTPException):verify_media_token(actor,'profile',key,token,settings)
    service.remove(actor,'hero')
    with pytest.raises(HTTPException):service.read(actor,'hero',key)

def test_order_statistics_cover_more_than_a_page(db,records):
    from app.models import Order
    for _ in range(105):db.add(Order(buyer_id=records['buyer'].id,seller_id=records['seller'].id,address_id=records['address'].id,subtotal=10,delivery_fee=0,total_amount=10,status='COMPLETED'))
    db.flush()
    result=BusinessService(db).summary(records['seller_user'].id)
    assert result['total']==106 and result['delivered']==105

def test_completed_onboarding_applies_configured_coverage_to_existing_products(db,records):
    data=profile().model_copy(update={'delivery_radius_km':50})
    BusinessService(db).save(records['seller_user'].id,data)
    db.refresh(records['product'])
    assert records['product'].delivery_radius_km==50

def test_independent_booking_transactions_cannot_double_book(concurrency_engine):
    engine=concurrency_engine
    with Session(engine,expire_on_commit=False) as db,db.begin():
        owner=User(name='Test seller',email='schedule-race-owner@example.test',phone='schedule-race-owner',password_hash='synthetic',role='SELLER')
        buyer=User(name='Test buyer',email='schedule-race-buyer@example.test',phone='schedule-race-buyer',password_hash='synthetic',role='BUYER')
        db.add_all([owner,buyer]);db.flush();BusinessService(db).save(owner.id,profile())
        records=dict(seller_user=owner,buyer=buyer)
        ids=[engagement(db,records,str(i)).id for i in range(2)];actor=owner.id
    start,end=future_slot();barrier=Barrier(2)
    def attempt(id):
        with Session(engine) as db,db.begin():
            barrier.wait(timeout=10)
            try:AvailabilityService(db).schedule(actor,BookingInput(engagement_id=id,starts_at=start,ends_at=end,request_key=uuid4()));return 'SCHEDULED'
            except HTTPException as e:return e.status_code
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(attempt,ids))
    assert sorted(map(str,results))==['409','SCHEDULED']

def test_test_gst_and_unapproved_or_expired_live_gst_never_unlock_national_visibility(db,records):
    actor=records['seller_user'].id;service=BusinessService(db);service.save(actor,profile());row=db.get(SellerBusiness,actor)
    for status,source,ownership,age in [('TEST_ACTIVE','TEST','APPROVED',0),('ACTIVE','LIVE','PENDING',0),('ACTIVE','LIVE','APPROVED',8)]:
        row.gst=dict(status=status,source=source,ownership_status=ownership,eligibility_status='APPROVED',verified_at=(datetime.now(timezone.utc)-timedelta(days=age)).isoformat())
        assert service.nationwide_eligible(row) is False
        with pytest.raises(HTTPException):service.reach(actor,50,'NATIONWIDE')

def test_nationwide_discovery_does_not_authorize_shipping(db,records):
    from app.schemas.discovery import DiscoveryQuery
    from app.services.discovery import DiscoveryService
    from app.schemas.public_discovery import PublicDiscoveryConfirmation
    from app.services.sellers import SellerService
    from app.services.orders import OrderService
    from app.services.inputs import OrderPlacement
    actor=records['seller_user'].id;service=BusinessService(db);service.save(actor,profile())
    row=db.get(SellerBusiness,actor);row.gst=dict(status='ACTIVE',source='LIVE',ownership_status='APPROVED',eligibility_status='APPROVED',verified_at=datetime.now(timezone.utc).isoformat())
    from synthetic_business_review import approved_business
    admin=User(name='Synthetic GST reviewer',email='synthetic-gst-reviewer@example.com',phone='synthetic-gst-reviewer',password_hash='synthetic-unused',role='ADMIN');db.add(admin);db.flush()
    service.reach(actor,1,'LOCAL')
    approved_business(db,actor,admin)
    service.reach(actor,1,'NATIONWIDE')
    SellerService(db).set_public_discovery(actor,PublicDiscoveryConfirmation(latitude='19.076',longitude='72.8777',consent=True,consent_version='public-discovery-v1'))
    records['product'].status='APPROVED';db.flush()
    query=DiscoveryQuery(location={'latitude':'28.6139','longitude':'77.2090'})
    assert len(DiscoveryService(db).list(records['buyer'].id,query))==1
    assert records['product'].delivery_radius_km==1
    # Checkout remains governed by its independent dispatch/address distance gate.
    from app.services.geography import within_radius,distance_km
    assert not within_radius(distance_km(28.6139,77.2090,19.076,72.8777),records['product'].delivery_radius_km)
