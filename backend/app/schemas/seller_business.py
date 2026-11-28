from decimal import Decimal
from typing import Literal
from pydantic import Field
from app.schemas.common import ContractModel, Latitude, Longitude

PRODUCT_CATEGORIES=('Handmade Crafts','Home Decor','Fashion and Accessories','Stationery and Gifts','Other Products')
SERVICE_CATEGORIES=('Photography and Videography','Video Editing','Photo Editing','Animation and VFX','Custom Application Development','Portfolio Website Development','Decor Services','Other Services')

class BusinessInput(ContractModel):
    owner_name: str = Field(default='', max_length=120)
    business_name: str = Field(default='', max_length=120)
    description: str = Field(default='', max_length=5000)
    phone: str = Field(default='', max_length=32)
    contact_email: str = Field(default='', max_length=320)
    address_line1: str = Field(default='', max_length=255)
    street: str = Field(default='', max_length=255)
    landmark: str = Field(default='', max_length=255)
    city: str = Field(default='', max_length=120)
    district: str = Field(default='', max_length=120)
    state: str = Field(default='', max_length=120)
    pincode: str = Field(default='', pattern=r'^(?:[1-9][0-9]{5})?$')
    address_public: bool = Field(default=False, strict=True)
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    location_confirmed: bool = Field(default=False, strict=True)
    public_discovery_opt_in: bool = Field(default=False, strict=True)
    business_types: list[Literal['PRODUCT','SERVICE']] = Field(default_factory=list,max_length=2)
    categories: list[str] = Field(default_factory=list,max_length=20)
    category_description: str = Field(default='',max_length=1000)
    delivery_radius_km: int = Field(default=3,strict=True,ge=1,le=50)
    visibility: Literal['LOCAL','NATIONWIDE'] = 'LOCAL'
    onboarding_step: int = Field(default=1,strict=True,ge=1,le=5)
    submit_for_review: bool = Field(default=False,strict=True)
