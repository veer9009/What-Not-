from pydantic import TypeAdapter
from fastapi import HTTPException
from urllib.parse import urlsplit
from sqlalchemy.orm import Session

from app.models import Product, ProductImage
from app.repositories.products import ProductRepository
from app.schemas.product import ProductCreate, ProductUpdate
from app.services.errors import InvalidProductTransition, ProductNotFound
from app.services.inputs import StrictBool
from app.services.operations import write_operation
from app.services.business_review import require_business_approved
from app.services.sellers import owned_seller
from app.services.users import pagination, require_user
from app.services.validation import revalidate_patch


def require_product(session, product_id, *, lock=False):
    product = ProductRepository(session).get(product_id, lock=lock)
    if product is None:
        raise ProductNotFound('Product does not exist')
    return product


def set_primary_image(product, image_url, settings=None):
    primary = next((image for image in product.images if image.is_primary), None)
    if primary is not None and image_url is not None and settings is not None:
        from app.storage.product_images import image_key
        key = image_key(primary.image_url)
        incoming, origin = urlsplit(str(image_url)), urlsplit(settings.image_delivery_origin)
        # Legacy full-form clients echo the primary URL. Keep the private
        # attachment rather than persist its transient delivery capability.
        incoming_origin = (incoming.scheme, incoming.hostname, incoming.port or (443 if incoming.scheme == 'https' else 80))
        configured_origin = (origin.scheme, origin.hostname, origin.port or (443 if origin.scheme == 'https' else 80))
        if (key is not None and incoming_origin == configured_origin
                and incoming.path == f'/api/v1/product-images/{key}'):
            return
    if image_url is None:
        if primary is not None:
            product.images.remove(primary)
    elif primary is not None:
        primary.image_url = str(image_url)
    else:
        if len(product.images) >= 5:
            raise HTTPException(409, 'A product can have at most five images')
        product.images.append(ProductImage(image_url=str(image_url), is_primary=True, sort_order=0))


class ProductService:
    def __init__(self, session: Session, settings=None):
        self.session = session
        self.settings = settings
        self.repository = ProductRepository(session)

    @write_operation
    def create(self, actor_id: int, seller_id: int, data: ProductCreate):
        data = ProductCreate.model_validate(data)
        require_user(self.session, actor_id, lock=True)
        owned_seller(self.session, actor_id, seller_id)
        values = data.model_dump(exclude={'image_url'})
        values['category'] = data.category.value
        product = Product(seller_id=seller_id, status='PENDING', rejection_reason=None, is_active=True, **values)
        set_primary_image(product, data.image_url, self.settings)
        return self.repository.add(product)

    def get(self, product_id: int):
        """Internal read, not a buyer-visible or geographically eligible detail."""
        return require_product(self.session, product_id)

    def list_for_seller(self, actor_id: int, seller_id: int, *, offset=0, limit=100):
        owned_seller(self.session, actor_id, seller_id)
        return self.repository.for_seller(seller_id, *pagination(offset, limit))

    def list_buyer_candidates_without_geography(self, *, offset=0, limit=100):
        """APPROVED + active + stock only; future callers MUST apply geographic eligibility."""
        return self.repository.buyer_candidates_without_geography(*pagination(offset, limit))

    def _owned_locked(self, actor_id, product_id):
        require_user(self.session, actor_id, lock=True)
        product = require_product(self.session, product_id, lock=True)
        owned_seller(self.session, actor_id, product.seller_id)
        return product

    @write_operation
    def update(self, actor_id: int, product_id: int, data: ProductUpdate):
        data = revalidate_patch(ProductUpdate, data)
        product = self._owned_locked(actor_id, product_id)
        if product.is_archived:raise InvalidProductTransition('Deleted listings cannot be edited')
        category=data.category.value if data.category is not None else product.category
        description=data.category_description if 'category_description' in data.model_fields_set else product.category_description
        if category=='Other Products' and not description:raise HTTPException(422,'Describe the other product category')
        for key, value in data.model_dump(exclude_unset=True).items():
            if key == 'image_url':
                set_primary_image(product, value, self.settings)
            else:
                setattr(product, key, value.value if key == 'category' else value)
        if product.status == 'APPROVED':
            product.status, product.rejection_reason = 'PENDING', None
        return product

    @write_operation
    def set_active(self, actor_id: int, product_id: int, is_active: bool):
        value = TypeAdapter(StrictBool).validate_python(is_active)
        product = self._owned_locked(actor_id, product_id)
        if product.is_archived:raise InvalidProductTransition('Deleted listings cannot be reactivated')
        if value:require_business_approved(self.session,actor_id)
        product.is_active = value
        return product

    @write_operation
    def resubmit(self, actor_id: int, product_id: int):
        product = self._owned_locked(actor_id, product_id)
        if product.is_archived:raise InvalidProductTransition('Deleted listings cannot be resubmitted')
        if product.status != 'REJECTED':
            raise InvalidProductTransition('Only rejected products can be resubmitted')
        product.status, product.rejection_reason = 'PENDING', None
        return product

    @write_operation
    def archive(self,actor_id,product_id):
        product=self._owned_locked(actor_id,product_id)
        product.is_active=False;product.is_archived=True
        return product
