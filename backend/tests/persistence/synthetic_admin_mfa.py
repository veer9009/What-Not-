"""Explicit synthetic assurance for old authorization tests, never production auth."""
import base64,secrets
from datetime import datetime,timezone
from pydantic import SecretStr
from app.models.admin_mfa import AdminMfaCredential
from app.services.admin_mfa import seal
from app.services.refresh_sessions import RefreshSessionService
from app.core.security import create_access_token

def synthetic_admin_session(client,session,user):
    settings=client.app.state.settings
    if not settings.mfa_active_key:
        settings=settings.model_copy(update={'mfa_active_key':'synthetic-compatibility',
            'mfa_encryption_keys':{'synthetic-compatibility':SecretStr(base64.b64encode(secrets.token_bytes(32)).decode())}})
        client.app.state.settings=settings
    now=datetime.now(timezone.utc);credential=session.get(AdminMfaCredential,user.id)
    if credential is None:
        generation=secrets.token_hex(16);kid,ciphertext=seal(settings,user.id,generation,secrets.token_bytes(32))
        credential=AdminMfaCredential(user_id=user.id,generation=generation,key_id=kid,ciphertext=ciphertext,last_step=-1,enabled_at=now)
        session.add(credential)
    family,_=RefreshSessionService(session).create(user)
    family.primary_authenticated_at=now;family.mfa_verified_at=now;family.mfa_generation=credential.generation;family.authentication_method='TOTP'
    session.flush()
    return {'Authorization':'Bearer '+create_access_token(user.id,settings,family.id)}
