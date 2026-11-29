from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import select, func
from app.models import User, SellerProfile, Product, Order
from app.models.creative import CreativeProvider, CreativeListing, CreativeReview, CreativeEngagement, CreativeRFQ
from app.models.seller_business import SellerBusiness
from app.schemas.seller_business import BusinessInput, PRODUCT_CATEGORIES, SERVICE_CATEGORIES
from app.services.users import require_user
from app.services.operations import write_operation

from app.services.business_review import review_view, record_change, invalidate_business_review

IST=timezone(timedelta(hours=5,minutes=30))

def period_start(period,now=None):
    local=(now or datetime.now(timezone.utc)).astimezone(IST)
    day=local.replace(hour=0,minute=0,second=0,microsecond=0)
    if period=='week': day-=timedelta(days=day.weekday())
    elif period=='month': day=day.replace(day=1)
    elif period=='year': day=day.replace(month=1,day=1)
    elif period=='lifetime': return None
    else: raise ValueError('Unknown reporting period')
    return day.astimezone(timezone.utc)

def validate_progress(data):
    step=6 if data.submit_for_review else data.onboarding_step
    if step>=2:
        if not all((data.owner_name,data.business_name,data.phone,data.address_line1,data.city,data.district,data.state,data.pincode,data.location_confirmed)) or data.latitude is None or data.longitude is None:
            raise ValueError('Complete business details, address and location confirmation before continuing')
    if step>=3 and not data.business_types: raise ValueError('Choose a business type')
    if step>=4:
        allowed=set(PRODUCT_CATEGORIES if 'PRODUCT' in data.business_types else ())|set(SERVICE_CATEGORIES if 'SERVICE' in data.business_types else ())
        if not data.categories or any(c not in allowed for c in data.categories): raise ValueError('Choose categories for your business type')
        if any(c.startswith('Other ') for c in data.categories) and not data.category_description:
            raise ValueError('Describe your other category')

class BusinessService:
    def __init__(self,session,settings=None):self.session=session;self.settings=settings
    def row(self,actor,lock=False):
        require_user(self.session,actor,role='SELLER',lock=lock)
        q=select(SellerBusiness).where(SellerBusiness.user_id==actor)
        return self.session.scalar(q.with_for_update().execution_options(populate_existing=True) if lock else q)
    def capabilities(self,actor,details):
        types=set(details.get('business_types',[]))
        if self.session.scalar(select(Product.id).join(SellerProfile).where(SellerProfile.user_id==actor).limit(1)):types.add('PRODUCT')
        if self.session.scalar(select(CreativeListing.id).join(CreativeProvider).where(CreativeProvider.user_id==actor).limit(1)):types.add('SERVICE')
        return sorted(types) if types else ['PRODUCT','SERVICE']
    def view(self,actor,row):
        user=require_user(self.session,actor,role='SELLER')
        shop=self.session.scalar(select(SellerProfile).where(SellerProfile.user_id==actor))
        defaults=BusinessInput(owner_name=user.name,phone=user.phone,contact_email=user.email,business_name=shop.shop_name if shop else '',description=shop.description or '' if shop else '').model_dump(mode='json')
        details=defaults|(row.details if row else {})
        paused=bool(details.pop('business_paused',False))
        eligible=self.nationwide_eligible(row)
        if details.get('visibility')=='NATIONWIDE' and not eligible:details=details|{'visibility':'LOCAL'}
        return dict(details=details,nationwide_eligible=eligible,capabilities=self.capabilities(actor,details),is_verified=bool(shop and shop.is_verified),
                    onboarding_complete=bool(details.get('submit_for_review')),gst=row.gst if row else {},media=self.media_view(row),updated_at=row.updated_at if row else None,
                    review=review_view(row),paused=paused,commercial_actions_allowed=bool(row and row.review_status=='APPROVED' and not paused),
                    seller_only_beta=bool(self.settings and self.settings.seller_only_beta_enabled))
    def media_view(self,row):
        if not row or not self.settings or not row.media:return {}
        from app.services.business_media import business_media_url
        return {slot:business_media_url(row.user_id,slot,key,self.settings) for slot,key in (row.media or {}).items()}
    def get(self,actor):return self.view(actor,self.row(actor))
    @write_operation
    def set_paused(self,actor,paused,expected_version,sid=None):
        if type(paused) is not bool or type(expected_version) is not int:raise HTTPException(422,'A pause state and current version are required')
        row=self.row(actor,True)
        if sid is not None:
            from app.services.refresh_sessions import RefreshSessionService
            if not RefreshSessionService(self.session).valid(sid,self.session.get(User,actor)):
                raise HTTPException(401,'Invalid authentication credentials')
        if row is None:raise HTTPException(409,'Save your business profile first')
        if row.review_version!=expected_version:raise HTTPException(409,'Business changed; reload before changing its pause state')
        if not paused and row.review_status!='APPROVED':raise HTTPException(409,'Current business approval is required to reactivate selling')
        if bool((row.details or {}).get('business_paused',False))!=paused:
            row.details=dict(row.details or {},business_paused=paused)
            record_change(self.session,row,actor,row.review_status,'BUSINESS_PAUSED' if paused else 'BUSINESS_REACTIVATED')
            self.session.flush()
        return self.view(actor,row)
    @write_operation
    def save(self,actor,data):
        data=BusinessInput.model_validate(data)
        try:validate_progress(data)
        except ValueError as e:raise HTTPException(422,str(e)) from None
        row=self.row(actor,True)
        if data.visibility=='NATIONWIDE' and not self.nationwide_eligible(row):raise HTTPException(409,'Active GST, ownership and eligibility approval are required')
        if row is None:row=SellerBusiness(user_id=actor,details={},gst={},media={});self.session.add(row)
        self.session.flush()
        old=row.details or {}
        previous=row.review_status
        ignored={'onboarding_step','submit_for_review','public_discovery_opt_in','visibility'}
        incoming=data.model_dump(mode='json')
        changed=any(old.get(k)!=v for k,v in incoming.items() if k not in ignored)
        submitting=data.submit_for_review and previous in {'DRAFT','REJECTED'}
        if previous!='SUSPENDED' and (submitting or previous=='APPROVED' and changed):
            row.review_status='PENDING_REVIEW'
            row.submitted_at=datetime.now(timezone.utc)
            row.review_reason=None;row.reviewer_id=None;row.reviewed_at=None
        if changed or submitting:
            record_change(self.session,row,actor,previous,'SUBMITTED' if submitting else 'PROFILE_EDITED')
        # An existing capability is never silently removed by onboarding edits.
        values=data.model_dump(mode='json');values['business_types']=sorted(set(values['business_types'])|set(old.get('business_types',[])))
        values['business_paused']=bool(old.get('business_paused',False))
        if row.review_status!='APPROVED':values['visibility']='LOCAL'
        row.details=values
        if data.submit_for_review:
            from app.services.sellers import SellerService
            from app.services.inputs import SellerCreate, SellerUpdate
            from app.schemas.location import Coordinate
            from app.schemas.public_discovery import PublicDiscoveryConfirmation
            service=SellerService(self.session)
            shop=service.get_by_user(actor)
            body=dict(shop_name=data.business_name,phone=data.phone,description=data.description or None,latitude=data.latitude,longitude=data.longitude)
            if shop is None:shop=service.create(actor,SellerCreate(**body))
            else:service.update(actor,shop.id,SellerUpdate(**body))
            service.set_dispatch_location(actor,Coordinate(latitude=data.latitude,longitude=data.longitude))
            if data.public_discovery_opt_in:
                service.set_public_discovery(actor,PublicDiscoveryConfirmation(latitude=data.latitude,longitude=data.longitude,consent=True,consent_version='public-discovery-v1'))
            # Never persist an opt-in that could silently be replayed on a future move.
            row.details=values|{'public_discovery_opt_in':False}
            self.reach(actor,data.delivery_radius_km,values['visibility'])
        self.session.flush()
        return self.view(actor,row)
    @staticmethod
    def nationwide_eligible(row):
        gst=row.gst if row and row.review_status=='APPROVED' else {}
        try:
            verified=datetime.fromisoformat(gst.get('verified_at',''))
            age=datetime.now(timezone.utc)-verified
            fresh=timedelta(0)<=age<=timedelta(days=7)
        except (ValueError,TypeError):fresh=False
        return bool(fresh and gst.get('status')=='ACTIVE' and gst.get('source')=='LIVE' and gst.get('ownership_status')=='APPROVED' and gst.get('eligibility_status')=='APPROVED')

    @write_operation
    def reach(self,actor,radius,visibility):
        row=self.row(actor,True)
        if row is None:raise HTTPException(409,'Save your business profile first')
        if visibility=='NATIONWIDE' and not self.nationwide_eligible(row):raise HTTPException(409,'Genuine active GST and approved ownership/eligibility are required')
        invalidate_business_review(self.session,actor,'REACH_EDITED',dict(delivery_radius_km=radius))
        if visibility=='NATIONWIDE' and not self.nationwide_eligible(row):raise HTTPException(409,'Changed delivery reach requires business approval')
        row.details=dict(row.details,delivery_radius_km=radius,visibility=visibility)
        from app.services.products import ProductService
        products=self.session.scalars(select(Product).join(SellerProfile).where(SellerProfile.user_id==actor,Product.is_archived.is_(False),Product.delivery_radius_km!=radius).order_by(Product.id)).all()
        from app.schemas.product import ProductUpdate
        for product in products:ProductService(self.session,self.settings).update(actor,product.id,ProductUpdate(delivery_radius_km=radius))
        return self.view(actor,row)
    def reviews(self,actor):
        require_user(self.session,actor,role='SELLER')
        rows=self.session.execute(select(CreativeReview,CreativeEngagement.title).join(CreativeEngagement,CreativeReview.engagement_id==CreativeEngagement.id).join(CreativeProvider,CreativeProvider.id==CreativeEngagement.provider_id).where(CreativeProvider.user_id==actor,CreativeEngagement.status=='COMPLETED').order_by(CreativeReview.id.desc())).all()
        items=[dict(id=str(r.id),kind='SERVICE',title=title,rating=r.rating,text=r.text,created_at=r.created_at) for r,title in rows]
        from app.models.product_review import ProductReview
        products=self.session.execute(select(ProductReview,Product.name).join(Product,Product.id==ProductReview.product_id).join(SellerProfile,SellerProfile.id==Product.seller_id).join(Order,Order.id==ProductReview.order_id).where(SellerProfile.user_id==actor,Order.status=='COMPLETED')).all()
        items += [dict(id=str(r.id),kind='PRODUCT',title=title,rating=r.rating,text=r.text,created_at=r.created_at) for r,title in products]
        items.sort(key=lambda i:i['created_at'],reverse=True)
        return dict(items=items[:100],count=len(items),average=format(sum(Decimal(i['rating']) for i in items)/len(items),'.2f') if items else None)
    def summary(self,actor,period='lifetime'):
        require_user(self.session,actor,role='SELLER')
        start=period_start(period)
        q=select(Order).join(SellerProfile).where(SellerProfile.user_id==actor)
        if start:q=q.where(Order.created_at>=start)
        rows=list(self.session.scalars(q))
        terminal={'CANCELLED','REJECTED'}
        return dict(period=period,timezone='Asia/Kolkata',total=len(rows),active=sum(o.status not in terminal|{'DELIVERED','COMPLETED'} for o in rows),delivered=sum(o.status in {'DELIVERED','COMPLETED'} for o in rows),cancelled=sum(o.status in terminal for o in rows),reviews=self.reviews(actor),product_count=self.session.scalar(select(func.count(Product.id)).join(SellerProfile).where(SellerProfile.user_id==actor,Product.is_archived.is_(False))))
