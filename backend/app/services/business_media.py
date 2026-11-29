import hmac
import time
import jwt
from fastapi import HTTPException
from sqlalchemy import select
from app.core.security import signing_key
from app.models import User
from app.models.seller_business import SellerBusiness
from app.services.seller_business import BusinessService
from app.services.business_review import invalidate_business_review
from app.services.operations import write_operation
from app.storage.product_images import normalize_image,new_image_key,get_image_storage

SLOTS={'profile','logo','hero'}
def media_key(settings):return hmac.digest(signing_key(settings).encode(),b'whatnot-business-media-v1','sha256')
def business_media_url(owner,slot,key,settings):
    token=jwt.encode(dict(purpose='business-media',owner=owner,slot=slot,key=key,exp=int(time.time())+settings.image_url_ttl_seconds),media_key(settings),algorithm='HS256')
    return f'{settings.image_delivery_origin}/api/v1/business-media/{owner}/{slot}/{key}?token={token}'

def verify_media_token(owner,slot,key,token,settings):
    try:
        if not token or len(token)>2048:raise ValueError()
        claims=jwt.decode(token,media_key(settings),algorithms=['HS256'],options={'require':['exp','purpose','owner','slot','key']})
        if claims['purpose']!='business-media' or claims['owner']!=owner or claims['slot']!=slot or claims['key']!=key:raise ValueError()
    except (jwt.InvalidTokenError,ValueError,TypeError):raise HTTPException(404,'Business image unavailable') from None

class BusinessMediaService:
    def __init__(self,session,settings):self.session=session;self.settings=settings
    def owned(self,actor):
        row=BusinessService(self.session,self.settings).row(actor,True)
        if row is None:raise HTTPException(409,'Save your business profile before adding photographs')
        return row
    @write_operation
    def upload(self,actor,slot,raw):
        if slot not in SLOTS:raise HTTPException(422,'Unknown business image type')
        row=self.owned(actor);key=new_image_key()
        get_image_storage(self.settings).put(key,normalize_image(raw))
        row.media=(row.media or {})|{slot:key}
        invalidate_business_review(self.session,actor,'PHOTO_EDITED',force=True)
        return BusinessService(self.session,self.settings).view(actor,row)
    @write_operation
    def remove(self,actor,slot):
        row=self.owned(actor)
        changed=slot in (row.media or {})
        row.media={k:v for k,v in (row.media or {}).items() if k!=slot}
        if changed:invalidate_business_review(self.session,actor,'PHOTO_REMOVED',force=True)
        return BusinessService(self.session,self.settings).view(actor,row)
    def read(self,owner,slot,key):
        row=self.session.scalar(select(SellerBusiness).join(User,User.id==SellerBusiness.user_id).where(SellerBusiness.user_id==owner,User.is_active.is_(True),User.role=='SELLER'))
        if row is None or (row.media or {}).get(slot)!=key:raise HTTPException(404,'Business image unavailable')
        try:return get_image_storage(self.settings).get(key)
        except FileNotFoundError:raise HTTPException(404,'Business image unavailable') from None
