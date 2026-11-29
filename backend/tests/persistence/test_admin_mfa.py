"""Synthetic MFA integration tests; credentials never appear in assertions/logs."""
import base64,secrets
from datetime import datetime,timedelta,timezone
import pytest
from sqlalchemy import select,text
from app.models import User
from app.core.config import Settings
from pydantic import SecretStr
from app.core.security import hash_password
from test_authentication import auth_client,SECRET,PASSWORD,login,register
from test_authorization import bearer
from test_service_concurrency import concurrency_engine


def config(client):
    client._transport.client=('synthetic-'+secrets.token_hex(8),50000)
    client.app.state.settings=Settings(_env_file=None,environment='test',jwt_secret_key=SECRET,
        mfa_active_key='synthetic',mfa_encryption_keys={'synthetic':base64.b64encode(secrets.token_bytes(32)).decode()})
    return client.app.state.settings


def admin(db):
    u=User(name='Synthetic MFA admin',email='mfa-admin@example.com',phone='mfa-admin',role='ADMIN',password_hash=hash_password(PASSWORD))
    db.add(u);db.flush();return u


def primary(client,user):
    response=login(client,user.email)
    assert response.status_code==200
    data=response.json();assert data.get('mfa_required') is True
    assert 'access_token' not in data and 'set-cookie' not in response.headers
    return data['challenge']


def begin(client,db,user):
    from app.services.admin_mfa import AdminMfaService
    challenge=primary(client,user)
    assert AdminMfaService(db,client.app.state.settings).authorize_bootstrap(user.id,challenge,'Synthetic identity check reference')
    response=client.post('/api/v1/auth/mfa/enroll',json={'challenge':challenge})
    assert response.status_code==200
    from urllib.parse import urlparse,parse_qs
    secret=base64.b32decode(parse_qs(urlparse(response.json()['setup_uri']).query)['secret'][0]+'='*((-len(parse_qs(urlparse(response.json()['setup_uri']).query)['secret'][0]))%8))
    return challenge,secret


def otp(secret,offset=0):
    from cryptography.hazmat.primitives.twofactor.totp import TOTP
    from cryptography.hazmat.primitives.hashes import SHA1
    return TOTP(secret,6,SHA1(),30).generate(int(datetime.now(timezone.utc).timestamp())+offset*30).decode()


def enrolled(client,db,user):
    challenge,secret=begin(client,db,user)
    response=client.post('/api/v1/auth/mfa/confirm',json={'challenge':challenge,'code':otp(secret)})
    assert response.status_code==200
    data=response.json();assert len(data['recovery_codes'])==10
    return data,secret


def verify(client,challenge,code,method='totp'):
    return client.post('/api/v1/auth/mfa/verify',json=dict(challenge=challenge,code=code,method=method))


def test_password_only_admin_gets_only_short_lived_challenge(auth_client,db):
    config(auth_client);user=admin(db);primary(auth_client,user)


def test_missing_encryption_configuration_denies_admin_but_seller_login_works(auth_client,db):
    user=admin(db)
    assert login(auth_client,user.email).status_code==503
    assert register(auth_client).status_code==201
    assert login(auth_client).status_code==200


def test_enrollment_requires_exact_operator_authorized_challenge(auth_client,db):
    config(auth_client);user=admin(db);challenge=primary(auth_client,user)
    assert auth_client.post('/api/v1/auth/mfa/enroll',json={'challenge':challenge}).status_code==403
    from app.services.admin_mfa import AdminMfaService
    assert not AdminMfaService(db,auth_client.app.state.settings).authorize_bootstrap(user.id+1,challenge,'Synthetic identity check reference')


def test_enrollment_requires_code_and_returns_codes_only_once(auth_client,db):
    config(auth_client);user=admin(db);challenge,secret=begin(auth_client,db,user)
    assert auth_client.post('/api/v1/auth/mfa/confirm',json={'challenge':challenge,'code':'invalid'}).status_code in (400,422)
    response=auth_client.post('/api/v1/auth/mfa/confirm',json={'challenge':challenge,'code':otp(secret)})
    assert response.status_code==200
    data=response.json();assert len(set(data['recovery_codes']))==10
    assert auth_client.post('/api/v1/auth/mfa/confirm',json={'challenge':challenge,'code':otp(secret)}).status_code==400
    me=auth_client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+data['access_token']})
    assert me.status_code==200
    assert set(me.json())=={'id','name','email','role'}
    assert auth_client.get('/api/v1/admin/users',headers={'Authorization':'Bearer '+data['access_token']}).status_code==200


def test_invalid_expired_and_replayed_otp_are_denied(auth_client,db):
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    challenge=primary(auth_client,user)
    assert verify(auth_client,challenge,'invalid').status_code in (400,422)
    assert verify(auth_client,challenge,otp(secret)).status_code==400
    assert verify(auth_client,challenge,otp(secret,1)).status_code==200
    assert verify(auth_client,challenge,otp(secret,1)).status_code==400
    from app.models.admin_mfa import AdminMfaChallenge
    challenge=primary(auth_client,user)
    from app.services.admin_mfa import digest
    expired=db.get(AdminMfaChallenge,digest(challenge))
    expired.created_at=datetime.now(timezone.utc)-timedelta(minutes=10)
    expired.expires_at=datetime.now(timezone.utc)-timedelta(minutes=5);db.flush()
    assert verify(auth_client,challenge,otp(secret,2)).status_code==400


def test_recovery_code_is_single_use_and_has_no_review_authority(auth_client,db,records):
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    challenge=primary(auth_client,user);raw=data['recovery_codes'][0]
    recovery=verify(auth_client,challenge,raw,'recovery')
    assert recovery.status_code==200
    assert recovery.json().get('recovery_required') is True and 'access_token' not in recovery.json()
    assert auth_client.get('/api/v1/admin/users',headers={'Authorization':'Bearer '+data['access_token']}).status_code==401
    assert verify(auth_client,primary(auth_client,user),raw,'recovery').status_code==400
    setup=auth_client.post('/api/v1/auth/mfa/enroll',json={'challenge':recovery.json()['challenge']})
    assert setup.status_code==200


def test_old_admin_session_without_assurance_and_forged_mfa_claims_denied(auth_client,db):
    config(auth_client);user=admin(db)
    assert auth_client.get('/api/v1/admin/users',headers=bearer(user.id,mfa=True)).status_code==401


def test_encryption_and_recovery_storage_do_not_contain_plaintext(auth_client,db):
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    from app.models.admin_mfa import AdminMfaCredential,AdminMfaRecoveryCode
    credential=db.get(AdminMfaCredential,user.id)
    assert secret not in credential.ciphertext
    rows=db.scalars(select(AdminMfaRecoveryCode)).all();assert len(rows)==10
    assert not any(row.digest==code for row in rows for code in data['recovery_codes'])


def test_password_change_rejects_wrong_password_and_revokes_old_sessions(auth_client,db):
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    headers={'Authorization':'Bearer '+data['access_token']}
    assert auth_client.post('/api/v1/auth/password-change',headers=headers,json={'current_password':'incorrect','new_password':PASSWORD+'new'}).status_code==400
    response=auth_client.post('/api/v1/auth/password-change',headers=headers,json={'current_password':PASSWORD,'new_password':PASSWORD+'new'})
    assert response.status_code==200
    assert auth_client.get('/api/v1/admin/users',headers=headers).status_code==401
    assert auth_client.get('/api/v1/admin/users',headers={'Authorization':'Bearer '+response.json()['access_token']}).status_code==200


def test_mfa_reset_revokes_sessions_and_requires_new_operator_enrollment(auth_client,db):
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    headers={'Authorization':'Bearer '+data['access_token']}
    response=auth_client.post('/api/v1/auth/mfa/reset',headers=headers,json={'password':PASSWORD})
    assert response.status_code==200
    assert auth_client.get('/api/v1/admin/users',headers=headers).status_code==401
    challenge=primary(auth_client,user)
    assert auth_client.post('/api/v1/auth/mfa/enroll',json={'challenge':challenge}).status_code==403


def test_mfa_review_succeeds_but_stale_refresh_assurance_cannot_review(auth_client,db,records):
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    from app.services.seller_business import BusinessService
    from test_seller_module import profile
    owner=records['seller_user'].id;business=BusinessService(db).save(owner,profile())
    headers={'Authorization':'Bearer '+data['access_token']}
    response=auth_client.post(f'/api/v1/admin/businesses/{owner}/review',headers=headers,json={'status':'APPROVED','expected_version':business['review']['version']})
    assert response.status_code==200
    from app.models.auth_session import AuthSession
    family=db.scalar(select(AuthSession).where(AuthSession.user_id==user.id,AuthSession.revoked_at.is_(None)))
    family.primary_authenticated_at=datetime.now(timezone.utc)-timedelta(minutes=7)
    family.mfa_verified_at=datetime.now(timezone.utc)-timedelta(minutes=6);db.flush()
    refresh=auth_client.post('/api/v1/auth/refresh')
    assert refresh.status_code==200
    assert auth_client.post(f'/api/v1/admin/businesses/{owner}/review',headers={'Authorization':'Bearer '+refresh.json()['access_token']},json={'status':'SUSPENDED','expected_version':response.json()['version'],'reason':'Synthetic suspension'}).status_code==403


def test_failed_http_attempts_persist_and_exhaust_challenge(auth_client,db):
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    challenge=primary(auth_client,user)
    for _ in range(5):assert verify(auth_client,challenge,'invalid').status_code==400
    from app.models.admin_mfa import AdminMfaChallenge
    from app.services.admin_mfa import digest
    assert db.get(AdminMfaChallenge,digest(challenge)).attempts==5
    assert verify(auth_client,challenge,otp(secret,1)).status_code==400


def test_reauthentication_replaces_only_bound_session_and_restores_recent_assurance(auth_client,db):
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    headers={'Authorization':'Bearer '+data['access_token']}
    from app.models.auth_session import AuthSession
    family=db.scalar(select(AuthSession).where(AuthSession.user_id==user.id,AuthSession.revoked_at.is_(None)))
    family.primary_authenticated_at=datetime.now(timezone.utc)-timedelta(minutes=7)
    family.mfa_verified_at=datetime.now(timezone.utc)-timedelta(minutes=6);db.flush()
    response=auth_client.post('/api/v1/auth/mfa/reauth',headers=headers,json={'password':PASSWORD})
    assert response.status_code==200
    verified=verify(auth_client,response.json()['challenge'],otp(secret,1))
    assert verified.status_code==200
    assert auth_client.get('/api/v1/admin/users',headers=headers).status_code==401
    assert auth_client.get('/api/v1/admin/users',headers={'Authorization':'Bearer '+verified.json()['access_token']}).status_code==200


def test_recovery_replacement_rotates_generation_codes_and_old_authenticator(auth_client,db):
    from urllib.parse import urlparse,parse_qs
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    recovery=verify(auth_client,primary(auth_client,user),data['recovery_codes'][0],'recovery').json()
    setup=auth_client.post('/api/v1/auth/mfa/enroll',json={'challenge':recovery['challenge']}).json()
    text_secret=parse_qs(urlparse(setup['setup_uri']).query)['secret'][0]
    new_secret=base64.b32decode(text_secret+'='*((-len(text_secret))%8))
    response=auth_client.post('/api/v1/auth/mfa/confirm',json={'challenge':recovery['challenge'],'code':otp(new_secret)})
    assert response.status_code==200
    assert set(response.json()['recovery_codes']).isdisjoint(data['recovery_codes'])
    challenge=primary(auth_client,user)
    assert verify(auth_client,challenge,otp(secret,1)).status_code==400
    assert verify(auth_client,challenge,otp(new_secret,1)).status_code==200


def test_suspended_admin_and_password_changed_challenge_are_denied(auth_client,db):
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    challenge=primary(auth_client,user);user.password_hash=hash_password(PASSWORD+'changed');db.flush()
    assert verify(auth_client,challenge,otp(secret,1)).status_code==400
    from app.services.users import UserService
    UserService(db).set_active(user.id,False)
    assert auth_client.get('/api/v1/admin/users',headers={'Authorization':'Bearer '+data['access_token']}).status_code==401
    from app.models.auth_session import AuthSession
    assert all(row.revoked_at for row in db.scalars(select(AuthSession).where(AuthSession.user_id==user.id)))


def test_seller_cannot_start_admin_enrollment_or_reauth(auth_client,db,records):
    config(auth_client)
    assert auth_client.post('/api/v1/auth/mfa/enroll',json={'challenge':secrets.token_urlsafe(32)}).status_code==403
    assert auth_client.post('/api/v1/auth/mfa/reauth',headers=bearer(records['seller_user'].id),json={'password':PASSWORD}).status_code==403


def test_client_mfa_fields_cannot_be_mass_assigned(auth_client,db):
    config(auth_client);user=admin(db);challenge=primary(auth_client,user)
    assert auth_client.post('/api/v1/auth/mfa/verify',json=dict(challenge=challenge,code='invalid',method='totp',mfa_verified=True)).status_code==422


def test_malformed_or_reused_encryption_key_configuration_is_rejected():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):Settings(_env_file=None,mfa_active_key='missing')
    with pytest.raises(ValidationError):Settings(_env_file=None,mfa_active_key='k',mfa_encryption_keys={'k':'invalid'})
    with pytest.raises(ValidationError):Settings(_env_file=None,jwt_secret_key=SECRET,mfa_active_key='k',mfa_encryption_keys={'k':SECRET})


def synthetic_settings():
    return Settings(_env_file=None,environment='test',jwt_secret_key=SECRET,mfa_active_key='test',mfa_encryption_keys={'test':base64.b64encode(secrets.token_bytes(32)).decode()})


def seed_mfa(engine,settings):
    from sqlalchemy.orm import Session
    from app.services.admin_mfa import AdminMfaService
    from urllib.parse import urlparse,parse_qs
    with Session(engine) as session,session.begin():
        user=admin(session);service=AdminMfaService(session,settings)
        challenge=service.primary(user,secrets.token_hex(8))['challenge']
        assert service.authorize_bootstrap(user.id,challenge,'Synthetic independent identity verification')
        uri=service.enroll(challenge)['setup_uri'];encoded=parse_qs(urlparse(uri).query)['secret'][0]
        secret=base64.b32decode(encoded+'='*((-len(encoded))%8))
        result,codes=service.confirm(challenge,otp(secret))
        return user.id,secret,codes


@pytest.mark.parametrize('method',['totp','recovery'])
def test_concurrent_one_time_proof_reuse_has_one_winner(concurrency_engine,method):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from sqlalchemy.orm import Session
    from app.services.admin_mfa import AdminMfaService
    settings=synthetic_settings();owner,secret,codes=seed_mfa(concurrency_engine,settings)
    with Session(concurrency_engine) as session,session.begin():
        challenge=AdminMfaService(session,settings).primary(session.get(User,owner),'synthetic-concurrent')['challenge']
    gate=Barrier(2)
    def attempt():
        with Session(concurrency_engine) as session,session.begin():
            gate.wait(timeout=10)
            return AdminMfaService(session,settings).verify(challenge,otp(secret,1) if method=='totp' else codes[0],method) is not None
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:attempt(),range(2)))
    assert sorted(results)==[False,True]


def test_durable_account_limit_survives_failed_request_rollback(concurrency_engine):
    from sqlalchemy.orm import Session
    from app.services.admin_mfa import attempt_limit
    from app.services.abuse import RateLimitExceeded
    source=secrets.token_hex(12)
    for _ in range(10):
        with Session(concurrency_engine) as session:
            session.begin();attempt_limit(session,'verify',source,999999);session.rollback()
    with Session(concurrency_engine) as session:
        with pytest.raises(RateLimitExceeded):attempt_limit(session,'verify',source,999999)


def test_reset_committed_before_verify_invalidates_pending_proof(concurrency_engine):
    from sqlalchemy.orm import Session
    from app.services.admin_mfa import AdminMfaService
    settings=synthetic_settings();owner,secret,codes=seed_mfa(concurrency_engine,settings)
    with Session(concurrency_engine) as session,session.begin():
        challenge=AdminMfaService(session,settings).primary(session.get(User,owner),'synthetic-reset')['challenge']
    with Session(concurrency_engine) as session,session.begin():
        assert AdminMfaService(session,settings).reset(session.get(User,owner),reference='Synthetic offline identity checked')
    with Session(concurrency_engine) as session,session.begin():
        assert AdminMfaService(session,settings).verify(challenge,otp(secret,1),'totp') is None


def test_challenge_and_recovery_codes_are_bound_to_intended_account(concurrency_engine):
    from sqlalchemy.orm import Session
    from app.services.admin_mfa import AdminMfaService
    settings=synthetic_settings();owner,secret,codes=seed_mfa(concurrency_engine,settings)
    with Session(concurrency_engine) as session,session.begin():
        user=User(name='Other synthetic admin',email='other-mfa@example.com',phone='other-mfa',role='ADMIN',password_hash=hash_password(PASSWORD))
        session.add(user);session.flush();service=AdminMfaService(session,settings)
        other=service.primary(user,'synthetic-binding')['challenge']
        assert not service.authorize_bootstrap(owner,other,'Synthetic wrong account verification')
        assert service.verify(other,codes[0],'recovery') is None


def test_key_rotation_preserves_authenticator_and_rejects_removed_key(concurrency_engine):
    import importlib.util
    from pathlib import Path
    from sqlalchemy.orm import Session
    from app.services.admin_mfa import AdminMfaService,unseal
    from app.models.admin_mfa import AdminMfaCredential
    settings=synthetic_settings();owner,secret,codes=seed_mfa(concurrency_engine,settings)
    old=settings.mfa_encryption_keys['test']
    settings.mfa_encryption_keys={'test':old,'next':SecretStr(base64.b64encode(secrets.token_bytes(32)).decode())};settings.mfa_active_key='next'
    spec=importlib.util.spec_from_file_location('operator_test',Path(__file__).resolve().parents[3]/'scripts/admin_mfa_operator.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    with Session(concurrency_engine) as session,session.begin():assert module.rotate_keys(session,settings)==1
    settings.mfa_encryption_keys.pop('test')
    with Session(concurrency_engine) as session,session.begin():
        cred=session.get(AdminMfaCredential,owner)
        assert unseal(settings,owner,cred.generation,cred.key_id,cred.ciphertext)==secret
        challenge=AdminMfaService(session,settings).primary(session.get(User,owner),'synthetic-rotation')['challenge']
        assert AdminMfaService(session,settings).verify(challenge,otp(secret,1),'totp') is not None


def test_replacing_key_material_under_same_identifier_fails_closed(auth_client,db):
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    auth_client.app.state.settings.mfa_encryption_keys['synthetic']=SecretStr(base64.b64encode(secrets.token_bytes(32)).decode())
    response=auth_client.get('/api/v1/admin/users',headers={'Authorization':'Bearer '+data['access_token']})
    assert response.status_code==503


def test_recovery_ticket_preserves_original_primary_authentication_deadline(auth_client,db):
    from app.models.admin_mfa import AdminMfaChallenge
    from app.services.admin_mfa import digest
    config(auth_client);user=admin(db);data,secret=enrolled(auth_client,db,user)
    challenge=primary(auth_client,user);row=db.get(AdminMfaChallenge,digest(challenge))
    row.created_at=datetime.now(timezone.utc)-timedelta(minutes=4)
    row.expires_at=row.created_at+timedelta(minutes=5);db.flush()
    primary_time,deadline=row.created_at,row.expires_at
    response=verify(auth_client,challenge,data['recovery_codes'][0],'recovery')
    assert response.status_code==200
    replacement=db.get(AdminMfaChallenge,digest(response.json()['challenge']))
    assert replacement.created_at==primary_time and replacement.expires_at==deadline


def test_gst_review_waiting_on_locks_rechecks_mfa_reset(concurrency_engine):
    from concurrent.futures import ThreadPoolExecutor
    from sqlalchemy.orm import Session
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.api.dependencies import get_session
    from app.services.admin_mfa import AdminMfaService
    from app.models.seller_business import SellerBusiness
    from app.models.auth_session import AuthSession
    from app.core.security import create_access_token
    import time
    settings=synthetic_settings();owner,secret,codes=seed_mfa(concurrency_engine,settings)
    with Session(concurrency_engine) as session,session.begin():
        seller=User(name='Synthetic GST seller',email='gst-synthetic@example.com',phone='gst-synthetic',role='SELLER',password_hash='unused')
        session.add(seller);session.flush();sid=seller.id
        session.add(SellerBusiness(user_id=sid,details={},gst={'status':'ACTIVE','source':'LIVE','gstin':'27AAPFU0939F1ZV','checked_at':'synthetic-check'},media={},availability={}))
        family=session.scalar(select(AuthSession).where(AuthSession.user_id==owner,AuthSession.revoked_at.is_(None)))
        token=create_access_token(owner,settings,family.id)
    app=create_app(settings)
    def storage():
        with Session(concurrency_engine,expire_on_commit=False) as session:yield session
    app.dependency_overrides[get_session]=storage
    with TestClient(app,base_url='https://testserver') as client,ThreadPoolExecutor(max_workers=1) as pool:
        with Session(concurrency_engine) as blocker,blocker.begin():
            blocker.execute(select(User).where(User.id==owner).with_for_update())
            blocker.execute(select(SellerBusiness).where(SellerBusiness.user_id==sid).with_for_update())
            future=pool.submit(client.post,f'/api/v1/sellers/me/business/admin/{sid}/gst-review',headers={'Authorization':'Bearer '+token},json={'gstin':'27AAPFU0939F1ZV','checked_at':'synthetic-check','ownership_status':'APPROVED','eligibility_status':'APPROVED','evidence_reference':'Synthetic isolated reference only'})
            deadline=time.monotonic()+12;waiting=False
            with concurrency_engine.connect() as observer:
                while time.monotonic()<deadline:
                    waiting=bool(observer.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND wait_event_type='Lock' AND pid<>pg_backend_pid()")))
                    if waiting:break
                    assert not future.done()
                    observer.commit();time.sleep(.02)
            assert waiting
            assert AdminMfaService(blocker,settings).reset(blocker.get(User,owner),reference='Synthetic offline reset authorized')
        assert future.result(timeout=20).status_code==401


def test_actual_loopback_synthetic_enrollment_login_and_password_change(concurrency_engine):
    import json,socket,threading,time,urllib.request,urllib.error
    from urllib.parse import urlparse,parse_qs
    import uvicorn
    from sqlalchemy.orm import Session
    from app.main import create_app
    from app.api.dependencies import get_session
    from app.services.admin_mfa import AdminMfaService
    settings=synthetic_settings()
    with Session(concurrency_engine) as session,session.begin():owner=admin(session).id
    app=create_app(settings)
    def storage():
        with Session(concurrency_engine,expire_on_commit=False) as session:yield session
    app.dependency_overrides[get_session]=storage
    with socket.socket() as probe:probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
    origin=f'http://127.0.0.1:{port}'
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='critical',access_log=False))
    worker=threading.Thread(target=server.run,daemon=True);worker.start()
    def request(path,data=None,token=None):
        headers={'Origin':origin,'X-WhatNot-CSRF':'1','Content-Type':'application/json'}
        if token:headers['Authorization']='Bearer '+token
        req=urllib.request.Request(origin+'/api/v1'+path,data=json.dumps(data).encode() if data is not None else None,headers=headers)
        try:
            with urllib.request.urlopen(req,timeout=12) as response:return response.status,json.loads(response.read())
        except urllib.error.HTTPError as error:return error.code,json.loads(error.read())
    try:
        deadline=time.monotonic()+12
        while not server.started:
            assert worker.is_alive() and time.monotonic()<deadline
            time.sleep(.02)
        status,primary_data=request('/auth/login',{'email':'mfa-admin@example.com','password':PASSWORD})
        assert status==200 and primary_data.get('mfa_required') and 'access_token' not in primary_data
        challenge=primary_data['challenge']
        with Session(concurrency_engine) as session,session.begin():
            assert AdminMfaService(session,settings).authorize_bootstrap(owner,challenge,'Synthetic loopback identity authorization')
        status,setup=request('/auth/mfa/enroll',{'challenge':challenge});assert status==200
        encoded=parse_qs(urlparse(setup['setup_uri']).query)['secret'][0];secret=base64.b32decode(encoded+'='*((-len(encoded))%8))
        status,verified=request('/auth/mfa/confirm',{'challenge':challenge,'code':otp(secret)});assert status==200
        assert request('/auth/me',token=verified['access_token'])[0]==200
        status,changed=request('/auth/password-change',{'current_password':PASSWORD,'new_password':PASSWORD+'new'},verified['access_token'])
        assert status==200
        assert request('/admin/users',token=verified['access_token'])[0]==401
        assert request('/admin/users',token=changed['access_token'])[0]==200
    finally:
        server.should_exit=True;worker.join(timeout=15)
        assert not worker.is_alive()


def test_seller_suspension_revokes_sessions_even_after_reactivation(auth_client,db,records):
    from app.services.admin import AdminService
    from app.models.auth_session import AuthSession
    from synthetic_admin_mfa import synthetic_admin_session
    config(auth_client);operator=admin(db);synthetic_admin_session(auth_client,db,operator)
    seller=records['seller_user'];headers=bearer(seller.id)
    AdminService(db).set_active(operator.id,seller.id,False,'Synthetic suspension')
    families=db.scalars(select(AuthSession).where(AuthSession.user_id==seller.id)).all()
    assert families and all(f.revoked_at for f in families)
    AdminService(db).set_active(operator.id,seller.id,True,'Synthetic reactivation')
    assert auth_client.get('/api/v1/auth/me',headers=headers).status_code==401
