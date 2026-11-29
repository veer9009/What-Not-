"""Phase 7B: synthetic identities in guarded, disposable PostgreSQL schemas."""
from datetime import datetime, timezone
from uuid import uuid4
import pytest
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from app.core.config import Settings
from app.models import User, SellerProfile
from app.models.seller_business import SellerBusiness
from app.services.seller_business import BusinessService
from test_authentication import auth_client, SECRET, PASSWORD, register, login
from test_authorization import bearer
from test_seller_module import profile
from test_service_concurrency import concurrency_engine


def enable_beta(client, sellers=('invited@example.com',)):
    client.app.state.settings = Settings(_env_file=None, environment='test',
        jwt_secret_key=SECRET, seller_only_beta_enabled=True,
        beta_allowed_emails=list(sellers), seller_beta_admin_emails=['operator@example.com'],
        mfa_active_key=client.app.state.settings.mfa_active_key,mfa_encryption_keys=client.app.state.settings.mfa_encryption_keys)


def reviewer(db):
    admin = User(name='Synthetic operator', email=f'operator-{uuid4().hex}@example.com',
                 phone=uuid4().hex, password_hash='synthetic-unused', role='ADMIN')
    db.add(admin); db.flush()
    return admin


def authority(admin):
    from app.services.business_review import VerifiedReviewAuthority
    # Domain-test authority only. No HTTP route issues this proof in Phase 7B.
    return VerifiedReviewAuthority(admin.id, datetime.now(timezone.utc))


def review(db, admin, owner, status, reason=None, version=None):
    from app.services.business_review import BusinessReviewService
    row = db.get(SellerBusiness, owner)
    return BusinessReviewService(db).review(authority(admin), owner,
        row.review_version if version is None else version, status, reason)


def test_invited_registration_succeeds_but_buyers_and_outsiders_fail(auth_client, db):
    enable_beta(auth_client)
    assert register(auth_client, email='invited@example.com').status_code == 201
    assert login(auth_client, email='invited@example.com').status_code == 200
    assert register(auth_client, email='outsider@example.com', phone='not-invited').status_code == 403
    assert register(auth_client, email='invited@example.com', role='BUYER').status_code == 403
    assert db.scalar(select(User).where(User.email == 'outsider@example.com')) is None


def test_existing_buyer_token_refresh_and_login_cannot_bypass_mode(auth_client, db):
    assert register(auth_client, role='BUYER', email='invited@example.com').status_code == 201
    token = login(auth_client, email='invited@example.com').json()['access_token']
    enable_beta(auth_client)
    headers = {'Authorization': 'Bearer '+token}
    assert auth_client.get('/api/v1/auth/me', headers=headers).status_code == 403
    assert auth_client.get('/api/v1/orders', headers=headers).status_code == 403
    assert auth_client.post('/api/v1/auth/refresh').status_code == 403
    assert login(auth_client, email='invited@example.com').status_code == 403
    assert db.scalar(select(User).where(User.email == 'invited@example.com')).role == 'BUYER'


def test_mode_change_revokes_uninvited_seller_and_preserves_operator_access(auth_client, db, records):
    headers = bearer(records['seller_user'].id)
    admin = reviewer(db); admin.email='operator@example.com'; db.flush()
    from synthetic_admin_mfa import synthetic_admin_session
    admin_headers = synthetic_admin_session(auth_client,db,admin)
    enable_beta(auth_client)
    assert auth_client.get('/api/v1/auth/me', headers=headers).status_code == 403
    assert auth_client.get('/api/v1/admin/users', headers=admin_headers).status_code == 200


def test_draft_and_pending_cannot_activate_or_self_assign_approval(auth_client, db, records):
    owner=records['seller_user'].id
    draft=BusinessService(db).save(owner, profile().model_copy(update={'submit_for_review':False}))
    assert draft['review']['status']=='DRAFT'
    pending=BusinessService(db).save(owner, profile())
    assert pending['review']['status']=='PENDING_REVIEW'
    headers=bearer(owner)
    assert auth_client.patch(f"/api/v1/products/{records['product'].id}/activation",headers=headers,json={'is_active':True}).status_code==409
    assert auth_client.put('/api/v1/sellers/me/business',headers=headers,json=profile().model_dump(mode='json')|{'review_status':'APPROVED'}).status_code==422
    assert auth_client.put('/api/v1/sellers/me/business',headers=headers,json=profile().model_dump(mode='json')|{'is_verified':True}).status_code==422
    assert auth_client.post(f'/api/v1/admin/businesses/{owner}/review',headers=headers,json={'status':'APPROVED','expected_version':1}).status_code==403


def test_http_reviews_require_mfa_and_no_client_header_can_enable_them(auth_client,db,records):
    owner=records['seller_user'].id; BusinessService(db).save(owner,profile())
    admin=reviewer(db); headers=bearer(admin.id)|{'X-MFA-Verified':'true'}
    from synthetic_admin_mfa import synthetic_admin_session
    queue_headers=synthetic_admin_session(auth_client,db,admin)
    queue=auth_client.get('/api/v1/admin/businesses/pending',headers=queue_headers)
    assert queue.status_code==200 and any(x['user_id']==str(owner) for x in queue.json())
    result=auth_client.post(f'/api/v1/admin/businesses/{owner}/review',headers=headers,
        json={'status':'APPROVED','expected_version':db.get(SellerBusiness,owner).review_version})
    assert result.status_code==401
    assert db.get(SellerBusiness,owner).review_status=='PENDING_REVIEW'


def test_rejection_correction_resubmission_and_stale_review(db,records):
    owner=records['seller_user'].id; service=BusinessService(db); service.save(owner,profile())
    admin=reviewer(db); old=db.get(SellerBusiness,owner).review_version
    review(db,admin,owner,'REJECTED','Synthetic review: address needs correction')
    assert service.get(owner)['review']['reason']=='Synthetic review: address needs correction'
    result=service.save(owner,profile().model_copy(update={'business_name':'Corrected synthetic business'}))
    assert result['review']['status']=='PENDING_REVIEW' and result['review']['version']>old
    with pytest.raises(HTTPException) as error:review(db,admin,owner,'APPROVED',version=old)
    assert error.value.status_code==409


def test_approval_separate_from_identity_gst_and_listing_moderation(db,records):
    owner=records['seller_user'].id; service=BusinessService(db); service.save(owner,profile())
    admin=reviewer(db); result=review(db,admin,owner,'APPROVED')
    assert result['status']=='APPROVED'
    assert records['seller'].is_verified is False
    assert records['product'].status=='PENDING'
    assert service.nationwide_eligible(db.get(SellerBusiness,owner)) is False
    with pytest.raises(HTTPException): service.reach(owner,50,'NATIONWIDE')


def test_suspension_cannot_be_cleared_by_seller_and_historical_order_remains(db,records):
    from app.services.orders import OrderService
    from app.services.products import ProductService
    owner=records['seller_user'].id; service=BusinessService(db); service.save(owner,profile())
    admin=reviewer(db); review(db,admin,owner,'APPROVED'); review(db,admin,owner,'SUSPENDED','Synthetic suspension reason')
    assert service.save(owner,profile())['review']['status']=='SUSPENDED'
    with pytest.raises(HTTPException):ProductService(db).set_active(owner,records['product'].id,True)
    orders=OrderService(db)
    assert orders.get(owner,records['order'].id).id==records['order'].id
    with pytest.raises(HTTPException):orders.transition(owner,records['order'].id,'ACCEPTED')
    assert orders.transition(owner,records['order'].id,'REJECTED').status=='REJECTED'


def test_material_profile_edit_revokes_approval_and_invalidates_review_version(db,records):
    owner=records['seller_user'].id; service=BusinessService(db);service.save(owner,profile())
    admin=reviewer(db);review(db,admin,owner,'APPROVED')
    result=service.save(owner,profile().model_copy(update={'business_name':'Changed synthetic name'}))
    assert result['review']['status']=='PENDING_REVIEW'
    assert not result['commercial_actions_allowed']


@pytest.mark.parametrize('status,reason',[('REJECTED',None),('SUSPENDED',''),('DRAFT','bad')])
def test_invalid_review_transition_or_missing_reason_is_rejected(db,records,status,reason):
    owner=records['seller_user'].id;BusinessService(db).save(owner,profile());admin=reviewer(db)
    with pytest.raises(HTTPException):review(db,admin,owner,status,reason)


def test_review_authority_cannot_be_missing_forged_or_self_granted(db,records):
    from app.services.business_review import BusinessReviewService,VerifiedReviewAuthority
    owner=records['seller_user'].id;BusinessService(db).save(owner,profile());service=BusinessReviewService(db)
    with pytest.raises(HTTPException):service.review(None,owner,1,'APPROVED',None)
    with pytest.raises(Exception):service.review(VerifiedReviewAuthority(owner,datetime.now(timezone.utc)),owner,1,'APPROVED',None)


def test_review_events_are_append_only_and_review_rolls_back_atomically(db,records):
    from app.models.business_review import BusinessReviewEvent
    owner=records['seller_user'].id;BusinessService(db).save(owner,profile());admin=reviewer(db)
    with pytest.raises(RuntimeError):
        with db.begin_nested():
            review(db,admin,owner,'APPROVED')
            raise RuntimeError('synthetic rollback')
    db.expire_all();assert db.get(SellerBusiness,owner).review_status=='PENDING_REVIEW'
    assert not list(db.scalars(select(BusinessReviewEvent).where(BusinessReviewEvent.action=='APPROVED')))
    event=db.scalar(select(BusinessReviewEvent).where(BusinessReviewEvent.business_user_id==owner))
    assert event is not None
    for statement in ('UPDATE business_review_events SET reason=:reason WHERE id=:id', 'DELETE FROM business_review_events WHERE id=:id', 'TRUNCATE business_review_events'):
        with pytest.raises(DBAPIError),db.begin_nested():db.execute(text(statement),{'id':event.id,'reason':'tampered'})


def test_database_rejects_invalid_review_state(db,records):
    owner=records['seller_user'].id;BusinessService(db).save(owner,profile())
    with pytest.raises(DBAPIError),db.begin_nested():
        db.execute(text("UPDATE seller_businesses SET review_status='FAKE' WHERE user_id=:id"),{'id':owner})


def test_unapproved_business_hidden_from_product_service_property_and_wishlist(db,records,auth_client):
    from app.services.discovery import DiscoveryService
    from app.schemas.discovery import DiscoveryQuery
    from app.services.wishlist import WishlistService
    from app.services.creative import CreativeService
    from test_seller_module import engagement
    from test_properties import listing
    owner=records['seller_user'].id;BusinessService(db).save(owner,profile())
    records['seller'].public_discovery_latitude=records['seller'].latitude
    records['seller'].public_discovery_longitude=records['seller'].longitude
    records['seller'].public_discovery_confirmed_at=datetime.now(timezone.utc)
    records['seller'].public_discovery_consent_version='public-discovery-v1'
    records['product'].status='APPROVED'
    engagement(db,records)
    _,_,_,prop=listing(db,records,approve_business=False);prop.status='APPROVED';db.flush()
    assert DiscoveryService(db).list(records['buyer'].id,DiscoveryQuery(location={'latitude':'19.076','longitude':'72.8777'}))==[]
    assert CreativeService(db).public_listings()==[]
    assert auth_client.get('/api/v1/properties').json()==[]
    assert auth_client.get(f'/api/v1/properties/{prop.id}').status_code==404
    assert WishlistService(db)._product(records['product'].id) is None


def test_historical_service_fulfillment_survives_business_suspension(db,records):
    from app.services.creative import CreativeService
    from test_seller_module import engagement
    owner=records['seller_user'].id;BusinessService(db).save(owner,profile())
    work=engagement(db,records);admin=reviewer(db)
    review(db,admin,owner,'APPROVED');review(db,admin,owner,'SUSPENDED','Synthetic suspension')
    service=CreativeService(db)
    assert service.deliver(owner,work.id).status=='DELIVERED'
    assert service.complete(records['buyer'].id,work.id).status=='COMPLETED'


def test_two_independent_review_transactions_cannot_both_decide_same_version(concurrency_engine):
    from sqlalchemy.orm import Session
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from app.services.business_review import BusinessReviewService
    engine=concurrency_engine
    with Session(engine,expire_on_commit=False) as session,session.begin():
        owner=User(name='Synthetic concurrent seller',email=f'{uuid4().hex}@example.com',phone=uuid4().hex,role='SELLER',password_hash='synthetic-unused')
        session.add(owner);session.flush();BusinessService(session).save(owner.id,profile())
        admins=[reviewer(session),reviewer(session)];owner_id=owner.id
        version=session.get(SellerBusiness,owner_id).review_version
        proofs=[authority(admin) for admin in admins]
    barrier=Barrier(2)
    def decide(proof):
        with Session(engine) as session,session.begin():
            barrier.wait(timeout=10)
            try:BusinessReviewService(session).review(proof,owner_id,version,'APPROVED');return 'APPROVED'
            except HTTPException as error:return str(error.status_code)
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(decide,proofs))
    assert sorted(results)==['409','APPROVED']


def test_invited_seller_keeps_own_history_but_buyer_mutations_are_denied(auth_client,db,records):
    owner=records['seller_user'];owner.email='invited@example.com';db.flush()
    seller_headers=bearer(owner.id);buyer_headers=bearer(records['buyer'].id)
    enable_beta(auth_client)
    assert auth_client.get('/api/v1/orders',headers=seller_headers).status_code==200
    assert auth_client.get(f"/api/v1/orders/{records['order'].id}",headers=seller_headers).status_code==200
    for path in ('/api/v1/creative/listings/1/rfqs','/api/v1/properties/1/enquiries','/api/v1/properties/1/visits','/api/v1/orders'):
        assert auth_client.post(path,headers=buyer_headers,json={}).status_code==403


def test_admin_cannot_publish_listing_before_business_approval(db,records):
    from app.services.moderation import ModerationService
    owner=records['seller_user'].id;BusinessService(db).save(owner,profile());admin=reviewer(db)
    with pytest.raises(HTTPException):ModerationService(db).approve(admin.id,records['product'].id)
    review(db,admin,owner,'APPROVED')
    assert records['product'].status=='PENDING'
    assert ModerationService(db).approve(admin.id,records['product'].id).status=='APPROVED'


def test_cross_seller_cannot_read_another_business_through_query_or_mutate_product(auth_client,db,records):
    owner=records['seller_user'].id;BusinessService(db).save(owner,profile())
    other=User(name='Synthetic other',email=f'{uuid4().hex}@example.com',phone=uuid4().hex,role='SELLER',password_hash='synthetic-unused')
    db.add(other);db.flush();headers=bearer(other.id)
    result=auth_client.get(f'/api/v1/sellers/me/business?user_id={owner}',headers=headers)
    assert result.status_code==200 and result.json()['details']['business_name']==''
    result=auth_client.patch(f"/api/v1/products/{records['product'].id}/activation",headers=headers,json={'is_active':True})
    assert result.status_code==403


def test_listing_approval_does_not_lock_product_before_business_owner(concurrency_engine):
    from concurrent.futures import ThreadPoolExecutor
    from queue import Queue
    from sqlalchemy.orm import Session
    from app.models import Product
    from app.schemas.product import ProductCreate
    from app.services.products import ProductService
    from app.services.moderation import ModerationService
    import time
    engine=concurrency_engine
    with Session(engine,expire_on_commit=False) as session,session.begin():
        owner=User(name='Synthetic lock owner',email=f'{uuid4().hex}@example.com',phone=uuid4().hex,role='SELLER',password_hash='synthetic-unused')
        session.add(owner);session.flush();BusinessService(session).save(owner.id,profile())
        admin=reviewer(session);review(session,admin,owner.id,'APPROVED')
        shop=session.scalar(select(SellerProfile).where(SellerProfile.user_id==owner.id))
        product=ProductService(session).create(owner.id,shop.id,ProductCreate(name='Synthetic',description='Synthetic listing',price='10',stock_quantity=1,category='Crafts',delivery_radius_km=1))
        owner_id,admin_id,product_id=owner.id,admin.id,product.id
    pids=Queue()
    def approve():
        with Session(engine) as session,session.begin():
            pids.put(session.scalar(text('SELECT pg_backend_pid()')))
            ModerationService(session).approve(admin_id,product_id)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with engine.connect() as blocker,blocker.begin():
            blocker.execute(select(User).where(User.id==owner_id).with_for_update())
            future=pool.submit(approve);pid=pids.get(timeout=10)
            with engine.connect() as observer:
                deadline=time.monotonic()+8
                while not observer.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE pid=:pid AND wait_event_type='Lock'"),{'pid':pid}):
                    assert time.monotonic()<deadline
                    observer.commit();time.sleep(.02)
            product_was_unlocked=True
            try:
                with engine.connect() as probe,probe.begin():
                    probe.execute(select(Product).where(Product.id==product_id).with_for_update(nowait=True))
            except DBAPIError:product_was_unlocked=False
        future.result(timeout=15)
    assert product_was_unlocked, 'Approval must lock owner/business before product, matching seller edits'


def test_legacy_placed_order_remains_fulfillable_after_business_suspension(db,records):
    from app.services.orders import OrderService
    owner=records['seller_user'].id;BusinessService(db).save(owner,profile());admin=reviewer(db)
    review(db,admin,owner,'APPROVED');review(db,admin,owner,'SUSPENDED','Synthetic suspension')
    records['order'].business_approval_required=False;db.flush()
    assert OrderService(db).transition(owner,records['order'].id,'ACCEPTED').status=='ACCEPTED'


@pytest.mark.parametrize('path',['profile','dispatch','reach','photo'])
def test_alternate_business_edits_invalidate_approval_and_stale_review(db,records,tmp_path,path):
    from app.services.sellers import SellerService
    from app.services.inputs import SellerUpdate
    from app.schemas.location import Coordinate
    owner=records['seller_user'].id;BusinessService(db).save(owner,profile());admin=reviewer(db)
    review(db,admin,owner,'APPROVED');version=db.get(SellerBusiness,owner).review_version
    if path=='profile':SellerService(db).update(owner,records['seller'].id,SellerUpdate(shop_name='Changed legacy business'))
    elif path=='dispatch':SellerService(db).set_dispatch_location(owner,Coordinate(latitude='20',longitude='73'))
    elif path=='reach':BusinessService(db).reach(owner,17,'LOCAL')
    else:
        from app.services.business_media import BusinessMediaService
        from test_product_images import picture
        settings=Settings(_env_file=None,environment='test',jwt_secret_key=SECRET,image_local_directory=tmp_path/'media')
        BusinessMediaService(db,settings).upload(owner,'hero',picture())
    row=db.get(SellerBusiness,owner)
    assert row.review_status=='PENDING_REVIEW' and row.review_version>version
    with pytest.raises(HTTPException):review(db,admin,owner,'APPROVED',version=version)


def test_historical_property_reply_and_rejection_survive_business_suspension(db,records):
    from test_properties import listing
    from app.schemas.property import VisitAction
    from app.models.property import PropertyEnquiry,PropertyVisit
    from datetime import timedelta
    owner=records['seller_user'];BusinessService(db).save(owner.id,profile());admin=reviewer(db)
    review(db,admin,owner.id,'APPROVED')
    service,_,buyer,prop=listing(db,records);prop.status='APPROVED';db.flush()
    enquiry=PropertyEnquiry(property_id=prop.id,buyer_id=buyer.id,message='Synthetic existing enquiry')
    visit=PropertyVisit(property_id=prop.id,buyer_id=buyer.id,scheduled_at=datetime.now(timezone.utc)+timedelta(days=2))
    db.add_all([enquiry,visit]);db.flush()
    review(db,admin,owner.id,'SUSPENDED','Synthetic suspension')
    assert service.reply(owner,enquiry.id,'Synthetic resolution').response=='Synthetic resolution'
    assert service.visit_action(owner,visit.id,VisitAction(action='REJECT')).status=='REJECTED'


def test_public_property_detail_does_not_lock_rows(auth_client,db,records):
    from sqlalchemy import event
    from test_properties import listing
    owner=records['seller_user'].id
    BusinessService(db).save(owner,profile());admin=reviewer(db)
    review(db,admin,owner,'APPROVED')
    service,seller,buyer,prop=listing(db,records)
    prop.status='APPROVED';db.flush()
    statements=[]
    def capture(conn,cursor,statement,parameters,context,executemany):statements.append(statement.upper())
    event.listen(db.bind,'before_cursor_execute',capture)
    try:
        assert auth_client.get(f'/api/v1/properties/{prop.id}').status_code==200
    finally:event.remove(db.bind,'before_cursor_execute',capture)
    assert not any('FOR UPDATE' in sql or 'FOR SHARE' in sql for sql in statements)
