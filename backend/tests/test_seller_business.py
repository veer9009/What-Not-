from datetime import datetime, timezone
from decimal import Decimal
import pytest
from pydantic import ValidationError
from app.schemas.seller_business import BusinessInput
from app.services.seller_business import validate_progress, period_start

def complete(**changes):
    return BusinessInput(**(dict(owner_name='Test Owner',business_name='Test Business',phone='1234567890',
        address_line1='1 Test Road',city='Test City',district='Test District',state='Test State',pincode='123456',
        latitude='19',longitude='72',location_confirmed=True,business_types=['PRODUCT'],
        categories=['Handmade Crafts'],onboarding_step=5,submit_for_review=True)|changes))

def test_draft_can_resume_but_submission_requires_complete_details():
    validate_progress(BusinessInput())
    with pytest.raises(ValueError): validate_progress(BusinessInput(submit_for_review=True))
    validate_progress(complete())

def test_other_category_requires_description_and_category_must_match_type():
    with pytest.raises(ValueError): validate_progress(complete(categories=['Other Products']))
    with pytest.raises(ValueError): validate_progress(complete(categories=['Video Editing']))
    validate_progress(complete(categories=['Other Products'],category_description='Custom objects'))

@pytest.mark.parametrize('radius',[1,50])
def test_business_radius_boundaries(radius):
    assert complete(delivery_radius_km=radius).delivery_radius_km==radius

@pytest.mark.parametrize('radius',[0,51,True,1.5])
def test_business_radius_rejects_invalid(radius):
    with pytest.raises(ValidationError):complete(delivery_radius_km=radius)

def test_client_cannot_assign_verified_state():
    with pytest.raises(ValidationError): complete(is_verified=True)

def test_ist_period_boundary():
    now=datetime(2026,11,28,20,tzinfo=timezone.utc) # 29 November IST
    assert period_start('month',now)==datetime(2026,10,31,18,30,tzinfo=timezone.utc)
    assert period_start('year',now)==datetime(2025,12,31,18,30,tzinfo=timezone.utc)
    assert period_start('lifetime',now) is None

@pytest.fixture
def business_session():
    from sqlalchemy import MetaData, Integer, CheckConstraint, create_engine, event, text
    from sqlalchemy.orm import Session
    from app.models import User, SellerProfile, Product, ProductImage
    from app.models.creative import CreativeProvider, CreativeListing
    from app.models.seller_business import SellerBusiness
    from app.models.business_review import BusinessReviewEvent
    metadata=MetaData()
    for model in (User,SellerProfile,Product,ProductImage,CreativeProvider,CreativeListing,SellerBusiness,BusinessReviewEvent):
        table=model.__table__.to_metadata(metadata)
        if 'id' in table.c:table.c.id.type=Integer()
        for constraint in table.constraints:
            if isinstance(constraint,CheckConstraint) and '::numeric' in str(constraint.sqltext):constraint.sqltext=text(str(constraint.sqltext).replace('::numeric',''))
        for index in table.indexes:
            predicate=index.dialect_options['postgresql'].get('where')
            if predicate is not None:index.dialect_options['sqlite']['where']=predicate
    engine=create_engine('sqlite://')
    @event.listens_for(engine,'connect')
    def functions(connection,_):connection.create_function('clock_timestamp',0,lambda:datetime.now(timezone.utc).replace(tzinfo=None).isoformat(' '))
    metadata.create_all(engine)
    with Session(engine) as session,session.begin():
        for i,role in [(1,'SELLER'),(2,'SELLER'),(3,'BUYER')]:session.add(User(id=i,name=f'Test {i}',phone=f'phone-{i}',email=f'test{i}@example.test',role=role,password_hash='synthetic-unused-hash',is_active=True))
        session.flush();yield session
    engine.dispose()

def test_business_persists_resumes_and_isolates_without_self_verification(business_session):
    from app.services.seller_business import BusinessService
    from app.services.errors import InvalidRole
    from app.models import SellerProfile
    from sqlalchemy import select
    service=BusinessService(business_session)
    saved=service.save(1,complete())
    assert saved['onboarding_complete'] and not saved['is_verified']
    assert service.get(1)['details']['business_name']=='Test Business'
    assert service.get(2)['details']['business_name']==''
    shop=business_session.scalar(select(SellerProfile).where(SellerProfile.user_id==1))
    assert shop.dispatch_location_confirmed_at and shop.public_discovery_confirmed_at is None
    with pytest.raises(InvalidRole):service.get(3)

def test_nationwide_cannot_be_self_granted(business_session):
    from app.services.seller_business import BusinessService
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as e:BusinessService(business_session).save(1,complete(visibility='NATIONWIDE'))
    assert e.value.status_code==409
