from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.schemas.location import Coordinate
from app.schemas.public_discovery import PublicDiscoveryConfirmation, PUBLIC_DISCOVERY_CONSENT_VERSION

from app.models import SellerProfile
from app.repositories.sellers import SellerRepository
from app.repositories.products import ProductRepository
from app.services.business_review import invalidate_business_review
from app.services.errors import DuplicateSeller, OwnershipError, SellerNotFound
from app.services.inputs import SellerCreate, SellerUpdate
from app.services.operations import write_operation
from app.services.users import pagination, require_user
from app.services.validation import revalidate_patch


def require_seller(session, seller_id, *, lock=False):
    seller = SellerRepository(session).get(seller_id, lock=lock)
    if seller is None:
        raise SellerNotFound('Seller profile does not exist')
    return seller


def owned_seller(session, actor_id, seller_id):
    seller = require_seller(session, seller_id)
    if seller.user_id != actor_id:
        raise OwnershipError('Seller profile belongs to another user')
    require_user(session, actor_id, role='SELLER')
    return seller


def _revoke_public_discovery(seller):
    seller.public_discovery_latitude = None
    seller.public_discovery_longitude = None
    seller.public_discovery_confirmed_at = None
    seller.public_discovery_consent_version = None


class SellerService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = SellerRepository(session)

    @write_operation
    def create(self, user_id: int, data: SellerCreate):
        data = SellerCreate.model_validate(data)
        require_user(self.session, user_id, role='SELLER', lock=True)
        if self.repository.by_user(user_id) is not None:
            raise DuplicateSeller('User already has a seller profile')
        return self.repository.add(SellerProfile(user_id=user_id, **data.model_dump()))

    def get(self, seller_id: int):
        return require_seller(self.session, seller_id)

    def get_by_user(self, user_id: int):
        require_user(self.session, user_id, active=False)
        return self.repository.by_user(user_id)

    @write_operation
    def update(self, actor_id: int, seller_id: int, data: SellerUpdate):
        data = revalidate_patch(SellerUpdate, data)
        require_user(self.session, actor_id, lock=True)
        owned_seller(self.session, actor_id, seller_id)
        seller = self.repository.get(seller_id, lock=True)
        moved=any(key in {'latitude', 'longitude'} and getattr(seller, key) != value
               for key, value in data.model_dump(exclude_unset=True).items())
        if moved:
            seller.dispatch_location_confirmed_at = None
            _revoke_public_discovery(seller)
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(seller, key, value)
        mapping={'shop_name':'business_name','phone':'phone','description':'description','latitude':'latitude','longitude':'longitude'}
        changes={mapping[k]: (str(v) if k in {'latitude','longitude'} and v is not None else v or '' if k=='description' else v)
                 for k,v in data.model_dump(exclude_unset=True).items() if k in mapping}
        if moved:changes['location_confirmed']=False
        invalidate_business_review(self.session,actor_id,'PROFILE_EDITED',changes)
        return seller

    @write_operation
    def set_dispatch_location(self, actor_id: int, data: Coordinate):
        data = Coordinate.model_validate(data)
        require_user(self.session, actor_id, role='SELLER', lock=True)
        profile = self.repository.by_user(actor_id)
        if profile is None:
            raise SellerNotFound('Seller profile does not exist')
        seller = self.repository.get(profile.id, lock=True)
        if seller.latitude != data.latitude or seller.longitude != data.longitude:
            _revoke_public_discovery(seller)
        seller.latitude = data.latitude
        seller.longitude = data.longitude
        seller.dispatch_location_confirmed_at = datetime.now(timezone.utc)
        invalidate_business_review(self.session,actor_id,'DISPATCH_EDITED',
            dict(latitude=str(data.latitude),longitude=str(data.longitude),location_confirmed=True))
        return seller

    def list_products(self, actor_id: int, seller_id: int, *, offset=0, limit=100):
        owned_seller(self.session, actor_id, seller_id)
        return ProductRepository(self.session).for_seller(seller_id, *pagination(offset, limit))

    @write_operation
    def set_public_discovery(self, actor_id: int, data: PublicDiscoveryConfirmation | None):
        if data is not None:
            data = PublicDiscoveryConfirmation.model_validate(data)
        require_user(self.session, actor_id, role='SELLER', lock=True)
        profile = self.repository.by_user(actor_id)
        if profile is None:
            raise SellerNotFound('Seller profile does not exist')
        seller = self.repository.get(profile.id, lock=True)
        seller.public_discovery_latitude = data.latitude if data is not None else None
        seller.public_discovery_longitude = data.longitude if data is not None else None
        seller.public_discovery_confirmed_at = datetime.now(timezone.utc) if data is not None else None
        seller.public_discovery_consent_version = PUBLIC_DISCOVERY_CONSENT_VERSION if data is not None else None
        return seller
