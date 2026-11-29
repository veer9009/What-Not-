"""Synthetic policy checks; never connect to application storage."""
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app.core.config import Settings
from app.main import create_app


def beta(**changes):
    return Settings(_env_file=None, environment='test', seller_only_beta_enabled=True,
                    beta_allowed_emails=['invited@example.com'],
                    seller_beta_admin_emails=['operator@example.com'], **changes)


def test_empty_seller_invitation_configuration_fails_closed():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, seller_only_beta_enabled=True)


def test_seller_beta_cannot_enable_prepaid_or_live_gst():
    for changes in ({'prepaid_upi_enabled': True}, {'gst_provider': 'http'}):
        with pytest.raises(ValidationError):
            beta(**changes)


@pytest.mark.parametrize('email,role,allowed', [
    ('invited@example.com', 'SELLER', True),
    ('INVITED@example.com', 'SELLER', True),
    ('outsider@example.com', 'SELLER', False),
    ('invited@example.com', 'BUYER', False),
    ('operator@example.com', 'ADMIN', True),
    ('invited@example.com', 'ADMIN', False),
    ('operator@example.com', 'SELLER', False),
])
def test_beta_admission_is_bound_to_identity_and_database_role(email, role, allowed):
    from app.services.beta_policy import require_identity
    if allowed:
        require_identity(beta(), email, role)
    else:
        with pytest.raises(HTTPException) as error:
            require_identity(beta(), email, role)
        assert error.value.status_code == 403


@pytest.mark.parametrize('method,path', [
    ('GET', '/api/v1/creative/listings'),
    ('GET', '/api/v1/properties'),
    ('GET', '/api/v1/properties/1'),
    ('POST', '/api/v1/discovery/products'),
    ('POST', '/api/v1/checkout'),
    ('POST', '/api/v1/checkout/preview'),
])
def test_beta_blocks_marketplace_routes_before_storage(method, path):
    with TestClient(create_app(beta())) as client:
        result = client.request(method, path)
    assert result.status_code == 403
    assert result.headers['cache-control'] == 'no-store'


def test_normal_mode_preserves_existing_admission_semantics():
    from app.services.beta_policy import require_identity
    settings = Settings(_env_file=None, environment='test', beta_registration_mode='open')
    for role in ('BUYER', 'SELLER', 'ADMIN'):
        require_identity(settings, 'ordinary@example.com', role)


def test_public_policy_contains_no_invitation_identities():
    with TestClient(create_app(beta())) as client:
        result = client.get('/api/v1/auth/policy')
    assert result.status_code == 200
    assert result.json() == {'seller_only_beta': True, 'buyer_access_enabled': False,
                             'live_transactions_enabled': False}
    assert 'example.com' not in result.text


def test_business_photo_proxy_limit_is_scoped_to_raw_upload_slots():
    from pathlib import Path
    template=(Path(__file__).resolve().parents[2]/'deploy/nginx/whatnot.conf.template').read_text()
    assert 'location ~ ^/api/v1/sellers/me/business/media/(profile|logo|hero)$ {' in template
    block=template.split('location ~ ^/api/v1/sellers/me/business/media/(profile|logo|hero)$ {',1)[1].split('}',1)[0]
    assert 'client_max_body_size 5m;' in block
    assert 'limit_req zone=whatnot_pilot' in block
    assert 'client_max_body_size 256k;' in template
