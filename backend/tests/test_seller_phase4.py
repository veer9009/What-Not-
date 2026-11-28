from datetime import datetime, timezone
from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.dependencies import get_current_user
from app.api.routes.seller_business import router
from app.services.mappers import user_response

def test_private_account_is_own_only_and_not_in_public_response():
    user=SimpleNamespace(id=12,role='SELLER',name='Synthetic',email='synthetic@example.com',phone=None,email_verified_at=datetime.now(timezone.utc),phone_verified_at=None)
    app=FastAPI();app.include_router(router)
    app.dependency_overrides[get_current_user]=lambda:user
    with TestClient(app) as client:
        result=client.get('/sellers/me/business/account')
        assert result.status_code==200
        assert result.headers['cache-control']=='private, no-store'
        assert result.json()==dict(name=user.name,email=user.email,phone=None,email_verified=True,phone_verified=False)
        assert 'phone' not in user_response(user).model_dump()
        assert client.get('/sellers/me/business/account?user_id=13').json()['email']==user.email

def test_buyer_cannot_access_private_seller_account():
    app=FastAPI();app.include_router(router)
    app.dependency_overrides[get_current_user]=lambda:SimpleNamespace(role='BUYER')
    with TestClient(app) as client:assert client.get('/sellers/me/business/account').status_code==403

def test_expired_business_image_capability_is_rejected():
    import time,jwt,pytest
    from fastapi import HTTPException
    from app.core.config import Settings
    from app.services.business_media import media_key,verify_media_token
    settings=Settings(_env_file=None,environment='test',jwt_secret_key='synthetic-phase4-media-'+'x'*40)
    token=jwt.encode(dict(purpose='business-media',owner=1,slot='profile',key='synthetic',exp=int(time.time())-10),media_key(settings),algorithm='HS256')
    with pytest.raises(HTTPException) as error:verify_media_token(1,'profile','synthetic',token,settings)
    assert error.value.status_code==404
