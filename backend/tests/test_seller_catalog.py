import pytest
from pydantic import ValidationError
from app.schemas.product import ProductCreate, ProductUpdate
from app.schemas.creative import ListingInput
from app.services.geography import within_radius

def product(**changes):return ProductCreate(**(dict(name='Synthetic',description='Test',price='10.00',stock_quantity=1,category='Handmade',delivery_radius_km=3)|changes))
def service(**changes):return ListingInput(**(dict(title='Synthetic',description='Test',category='Video Editing',pricing='FIXED',amount='10.00',remote=True)|changes))

@pytest.mark.parametrize('radius',[1,50])
def test_extended_product_radius(radius):
    assert product(delivery_radius_km=radius).delivery_radius_km==radius
    assert within_radius(radius,radius)
    assert not within_radius(radius+.001,radius)

@pytest.mark.parametrize('radius',[0,51,True,1.5])
def test_reject_invalid_extended_radius(radius):
    with pytest.raises((ValueError,ValidationError)):product(delivery_radius_km=radius)
    with pytest.raises(ValueError):within_radius(1,radius)

def test_new_and_legacy_product_categories_and_required_other_description():
    assert product(category='Handmade Crafts').category.value=='Handmade Crafts'
    assert product(category='Crafts').category.value=='Crafts'
    with pytest.raises(ValidationError):product(category='Other Products')
    assert product(category='Other Products',category_description='Custom objects').category_description=='Custom objects'

def test_service_category_additions_preserve_domains_and_require_other_description():
    assert service(category='Photo Editing').category=='Photo Editing'
    assert service(domain='PROFESSIONAL',category='Custom Application Development').domain=='PROFESSIONAL'
    with pytest.raises(ValidationError):service(category='Custom Application Development')
    with pytest.raises(ValidationError):service(category='Other Services')
    assert service(category='Other Services',category_description='Custom work').category_description=='Custom work'
