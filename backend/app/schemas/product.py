from enum import Enum
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, HttpUrl, model_validator, AwareDatetime

from .common import ContractModel, DatabaseId, MAX_INTEGER, Name, Price

Description = Annotated[str, Field(min_length=1, max_length=5000)]
Stock = Annotated[int, Field(strict=True, ge=0, le=MAX_INTEGER)]
DeliveryRadius = Annotated[int, Field(strict=True, ge=1, le=50)]
RejectionReason = Annotated[str, Field(min_length=1, max_length=2000)]


def image_without_credentials(url):
    if url.username or url.password:
        raise ValueError('Image URLs cannot contain credentials')
    return url


ImageURL = Annotated[HttpUrl, AfterValidator(image_without_credentials)]


class ProductStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ProductCategory(str, Enum):
    HANDMADE_CRAFTS = 'Handmade Crafts'
    FASHION_ACCESSORIES = 'Fashion and Accessories'
    STATIONERY_GIFTS = 'Stationery and Gifts'
    OTHER_PRODUCTS = 'Other Products'
    HANDMADE = "Handmade"
    HOME_DECOR = "Home Decor"
    GIFTS = "Gifts"
    FASHION = "Fashion"
    JEWELLERY = "Jewellery"
    CRAFTS = "Crafts"


class ProductCreate(ContractModel):
    """Seller identity and PENDING status will be assigned by the future service."""

    name: Name
    description: Description
    price: Price
    stock_quantity: Stock
    category: ProductCategory
    category_description: Annotated[str, Field(min_length=1,max_length=1000)] | None = None
    delivery_radius_km: DeliveryRadius
    image_url: ImageURL | None = None

    @model_validator(mode='after')
    def custom_category(self):
        if self.category == ProductCategory.OTHER_PRODUCTS and not self.category_description:
            raise ValueError('Describe the other product category')
        return self

    @model_validator(mode="before")
    @classmethod
    def require_integer_radius(cls, data):
        # Literal values must not accept bool or float values equal to an integer.
        if isinstance(data, dict) and "delivery_radius_km" in data and type(data["delivery_radius_km"]) is not int:
            raise ValueError("delivery_radius_km must be the integer 1, 2 or 3")
        return data


class ProductUpdate(ContractModel):
    """PATCH: omitted fields remain unchanged; only image_url can be cleared."""

    name: Name | None = None
    description: Description | None = None
    price: Price | None = None
    stock_quantity: Stock | None = None
    category: ProductCategory | None = None
    category_description: Annotated[str, Field(min_length=1,max_length=1000)] | None = None
    delivery_radius_km: DeliveryRadius | None = None
    image_url: ImageURL | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_patch(cls, data):
        if isinstance(data, dict):
            if not data:
                raise ValueError("Provide at least one product field to update")
            if any(value is None for name, value in data.items() if name != "image_url"):
                raise ValueError("Product fields cannot be null except image_url")
            if "delivery_radius_km" in data and type(data["delivery_radius_km"]) is not int:
                raise ValueError("delivery_radius_km must be the integer 1, 2 or 3")
        return data


class ProductImageResponse(ContractModel):
    id: DatabaseId
    image_url: ImageURL
    is_primary: bool
    sort_order: int


class ProductResponse(ProductCreate):
    id: DatabaseId
    seller_id: DatabaseId
    status: ProductStatus = ProductStatus.PENDING
    rejection_reason: RejectionReason | None = None
    is_active: Annotated[bool, Field(strict=True)] = True
    updated_at: AwareDatetime | None = None
    images: list[ProductImageResponse] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_rejection_reason(self):
        if self.status == ProductStatus.REJECTED and not self.rejection_reason:
            raise ValueError("Rejected products require a rejection reason")
        if self.status != ProductStatus.REJECTED and self.rejection_reason is not None:
            raise ValueError("Only rejected products may have a rejection reason")
        return self


class ProductRejection(ContractModel):
    rejection_reason: RejectionReason


class ProductApproval(ContractModel):
    expected_updated_at: AwareDatetime


class ProductActivation(ContractModel):
    is_active: Annotated[bool, Field(strict=True)]
