"""Library TOTP + authenticated encryption; account-first locks serialize security changes.

No HTTP or environment bypass grants bootstrap authority. The operator must approve
one exact fresh password challenge after an independent identity check.
"""
import base64,hashlib,hmac,re,secrets
from datetime import datetime,timedelta,timezone
from fastapi import HTTPException
from sqlalchemy import select,update
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from cryptography.hazmat.primitives.twofactor import InvalidToken
from cryptography.hazmat.primitives.hashes import SHA1
from app.models import User
from app.models.admin_mfa import AdminMfaCredential,AdminMfaChallenge,AdminMfaRecoveryCode
from app.models.auth_session import AuthSession
from app.models.events import AuditEvent
from app.repositories.users import UserRepository
from app.services.operations import write_operation
from app.services.beta_policy import require_identity
from app.services.refresh_sessions import RefreshSessionService
from app.services.abuse import consume_quota,RateLimitExceeded


def utcnow():return datetime.now(timezone.utc)
def digest(raw):return hashlib.sha256(raw.encode()).hexdigest()
def password_binding(user):return digest('mfa-password:v1:'+user.password_hash)
def recovery_digest(user_id,generation,raw):return digest(f'mfa-recovery:v1:{user_id}:{generation}:{raw}')
def context(user_id,generation):return f'whatnot-admin-totp:v1:{user_id}:{generation}'.encode()
def ready(settings):
    if not settings.mfa_active_key or settings.mfa_active_key not in settings.mfa_encryption_keys:
        raise HTTPException(503,'Administrator MFA is unavailable')
def key(settings,key_id):
    try:return base64.b64decode(settings.mfa_encryption_keys[key_id].get_secret_value(),validate=True)
    except (KeyError,ValueError):raise HTTPException(503,'Administrator MFA is unavailable') from None
def seal(settings,user_id,generation,secret):
    ready(settings);nonce=secrets.token_bytes(12);kid=settings.mfa_active_key
    return kid,nonce+AESGCM(key(settings,kid)).encrypt(nonce,secret,context(user_id,generation))
def unseal(settings,user_id,generation,kid,ciphertext):
    try:return AESGCM(key(settings,kid)).decrypt(ciphertext[:12],ciphertext[12:],context(user_id,generation))
    except HTTPException:raise
    except Exception:raise HTTPException(503,'Administrator MFA is unavailable') from None

def audit(session,user_id,action,reference=None,*,operator=False):
    session.add(AuditEvent(actor_id=None if operator else user_id,actor_type='OPERATOR' if operator else 'USER',entity_type='user',entity_id=user_id,action=action,reason=reference))

def revoke_all(session,user_id,now=None):
    now=now or utcnow()
    for family in session.scalars(select(AuthSession).where(AuthSession.user_id==user_id).order_by(AuthSession.id)
            .with_for_update().execution_options(populate_existing=True)):
        family.revoked_at=family.revoked_at or now
    session.execute(update(AdminMfaChallenge).where(AdminMfaChallenge.user_id==user_id,AdminMfaChallenge.used_at.is_(None)).values(used_at=now))

def assurance(session,user,session_id,*,recent=False,settings=None):
    if settings is not None:ready(settings)
    family=session.scalar(select(AuthSession).where(AuthSession.id==session_id).execution_options(populate_existing=True))
    credential=session.scalar(select(AdminMfaCredential).where(AdminMfaCredential.user_id==user.id).execution_options(populate_existing=True))
    now=utcnow()
    if (user.role!='ADMIN' or not user.is_active or not family or family.user_id!=user.id or family.role!='ADMIN'
            or family.revoked_at or family.expires_at<=now or not credential or credential.revoked_at
            or family.authentication_method!='TOTP' or not family.primary_authenticated_at or not family.mfa_verified_at
            or family.mfa_generation!=credential.generation or family.mfa_verified_at>now
            or family.primary_authenticated_at>family.mfa_verified_at):
        raise HTTPException(401,'Authenticator-backed administrator session required')
    if settings is not None and credential.key_id not in settings.mfa_encryption_keys:
        raise HTTPException(503,'Administrator MFA is unavailable')
    if settings is not None:
        unseal(settings,user.id,credential.generation,credential.key_id,credential.ciphertext)
    if recent and (now-family.mfa_verified_at>timedelta(minutes=5) or now-family.primary_authenticated_at>timedelta(minutes=5)):
        raise HTTPException(403,'Recent password and authenticator verification required')
    return family


def attempt_limit(session,action,source,owner=None):
    # Always durable, including tests; request rollback must not refund attempts.
    engine=session.get_bind().engine
    consume_quota(engine,f'mfa:{action}:source:{source}',100,900)
    if owner is not None:consume_quota(engine,f'mfa:{action}:account:{owner}',20 if action=='issue' else 10,900)


def accepted_step(secret,code,last_step=-1):
    if not isinstance(code,str) or not re.fullmatch('[0-9]{6}',code):return None
    current=int(utcnow().timestamp())//30
    totp=TOTP(secret,6,SHA1(),30)
    matches=[]
    for step in (current-1,current,current+1):
        if step<=last_step:continue
        try:totp.verify(code.encode(),step*30)
        except InvalidToken:continue
        matches.append(step)
    return max(matches) if matches else None

class AdminMfaService:
    def __init__(self,session,settings):self.session=session;self.settings=settings
    def credential(self,owner):
        return self.session.scalar(select(AdminMfaCredential).where(AdminMfaCredential.user_id==owner)
            .with_for_update().execution_options(populate_existing=True))
    def _issue(self,user,purpose,*,session_id=None):
        now=utcnow();raw=secrets.token_urlsafe(32);cred=self.credential(user.id)
        # Each new primary request retires the previous primary/enrollment request.
        # Session-bound reauthentication cannot retire another session's request.
        query=update(AdminMfaChallenge).where(AdminMfaChallenge.user_id==user.id,AdminMfaChallenge.used_at.is_(None))
        if session_id:query=query.where(AdminMfaChallenge.session_id==session_id)
        else:
            query=query.where(AdminMfaChallenge.session_id.is_(None))
            if purpose in {'LOGIN','ENROLL'}:query=query.where(AdminMfaChallenge.purpose.in_(['LOGIN','ENROLL']))
        self.session.execute(query.values(used_at=now))
        row=AdminMfaChallenge(digest=digest(raw),user_id=user.id,purpose=purpose,password_binding=password_binding(user),
            credential_generation=cred.generation if cred and not cred.revoked_at else None,
            session_id=session_id,created_at=now,expires_at=now+timedelta(minutes=5),attempts=0)
        self.session.add(row);self.session.flush();return raw,row
    @write_operation
    def primary(self,user,source):
        ready(self.settings);require_identity(self.settings,user.email,user.role)
        attempt_limit(self.session,'issue',source,user.id)
        user=UserRepository(self.session).get(user.id,lock=True)
        if not user or not user.is_active or user.role!='ADMIN':raise HTTPException(403,'Operation unavailable')
        cred=self.credential(user.id);enroll=cred is None or cred.revoked_at is not None
        raw,row=self._issue(user,'ENROLL' if enroll else 'LOGIN')
        return dict(mfa_required=True,challenge=raw,enrollment_required=enroll)
    def owner(self,raw):
        if not isinstance(raw,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',raw):return None
        return self.session.scalar(select(AdminMfaChallenge.user_id).where(AdminMfaChallenge.digest==digest(raw)))
    def _locked(self,raw,purposes):
        owner=self.owner(raw)
        if owner is None:return None,None,None
        user=UserRepository(self.session).get(owner,lock=True)
        row=self.session.scalar(select(AdminMfaChallenge).where(AdminMfaChallenge.digest==digest(raw))
            .with_for_update().execution_options(populate_existing=True))
        cred=self.credential(owner);now=utcnow()
        if (not user or not user.is_active or user.role!='ADMIN' or not row or row.purpose not in purposes
                or row.used_at or row.expires_at<=now or row.created_at>now or row.attempts>=5
                or not hmac.compare_digest(row.password_binding,password_binding(user))):return None,None,None
        try:require_identity(self.settings,user.email,user.role)
        except HTTPException:return None,None,None
        active=cred if cred and not cred.revoked_at else None
        if row.credential_generation!=(active.generation if active else None):return None,None,None
        return user,row,cred
    @write_operation
    def authorize_bootstrap(self,owner,raw,reference):
        ready(self.settings)
        user,row,cred=self._locked(raw,{'ENROLL'})
        if not user or user.id!=owner or row.authorized_at or row.pending_generation or cred and not cred.revoked_at:return False
        if not isinstance(reference,str) or not 10<=len(reference.strip())<=200:return False
        row.authorized_at=utcnow();row.authorization_reference=reference.strip()
        audit(self.session,owner,'MFA_BOOTSTRAP_AUTHORIZED',reference.strip(),operator=True);return True
    @write_operation
    def enroll(self,raw):
        ready(self.settings);user,row,cred=self._locked(raw,{'ENROLL','RECOVERY'})
        if not user or row.pending_generation or row.purpose=='ENROLL' and not row.authorized_at:
            raise HTTPException(403,'This enrollment request is not authorized or has expired')
        row.pending_generation=secrets.token_hex(16);secret=secrets.token_bytes(32)
        row.key_id,row.ciphertext=seal(self.settings,user.id,row.pending_generation,secret)
        audit(self.session,user.id,'MFA_ENROLLMENT_STARTED')
        return dict(setup_uri=TOTP(secret,6,SHA1(),30).get_provisioning_uri(user.email,'WHAT NOT?'),
            expires_in=max(0,int((row.expires_at-utcnow()).total_seconds())))
    def _family(self,user,row,cred,now):
        family,raw=RefreshSessionService(self.session).create(user)
        family.primary_authenticated_at=row.created_at;family.mfa_verified_at=now
        family.mfa_generation=cred.generation;family.authentication_method='TOTP'
        return user,family,raw
    @write_operation
    def confirm(self,raw,code):
        ready(self.settings);user,row,cred=self._locked(raw,{'ENROLL','RECOVERY'})
        if not user or not row.pending_generation or row.purpose=='ENROLL' and not row.authorized_at:return None
        row.attempts+=1
        secret=unseal(self.settings,user.id,row.pending_generation,row.key_id,row.ciphertext)
        step=accepted_step(secret,code)
        if step is None:return None
        now=utcnow();revoke_all(self.session,user.id,now)
        # Retire pending material after copying the authenticated ciphertext.
        generation,kid,ciphertext=row.pending_generation,row.key_id,row.ciphertext
        row.pending_generation=row.key_id=row.ciphertext=None
        if cred is None:cred=AdminMfaCredential(user_id=user.id);self.session.add(cred)
        cred.generation=generation;cred.key_id=kid;cred.ciphertext=ciphertext
        cred.last_step=step;cred.enabled_at=now;cred.revoked_at=None
        self.session.execute(update(AdminMfaRecoveryCode).where(AdminMfaRecoveryCode.user_id==user.id,AdminMfaRecoveryCode.used_at.is_(None)).values(used_at=now))
        codes=[secrets.token_hex(16) for _ in range(10)]
        self.session.add_all([AdminMfaRecoveryCode(digest=recovery_digest(user.id,generation,c),user_id=user.id,generation=generation,created_at=now) for c in codes])
        audit(self.session,user.id,'MFA_RECOVERY_COMPLETED' if row.purpose=='RECOVERY' else 'MFA_ENROLLED')
        self.session.flush();return self._family(user,row,cred,now),codes
    @write_operation
    def verify(self,raw,code,method):
        ready(self.settings);user,row,cred=self._locked(raw,{'LOGIN','REAUTH'})
        if not user or not cred or cred.revoked_at:return None
        row.attempts+=1;now=utcnow()
        if method=='recovery':
            if row.purpose!='LOGIN' or not isinstance(code,str) or not re.fullmatch('[0-9a-f]{32}',code):return None
            recovery=self.session.scalar(select(AdminMfaRecoveryCode).where(AdminMfaRecoveryCode.digest==recovery_digest(user.id,cred.generation,code))
                .with_for_update().execution_options(populate_existing=True))
            if not recovery or recovery.user_id!=user.id or recovery.generation!=cred.generation or recovery.used_at:return None
            recovery.used_at=now;revoke_all(self.session,user.id,now)
            replacement,pending=self._issue(user,'RECOVERY')
            pending.created_at=row.created_at;pending.expires_at=row.expires_at
            audit(self.session,user.id,'MFA_RECOVERY_CODE_USED')
            return dict(recovery_required=True,challenge=replacement,enrollment_required=True)
        if method!='totp':return None
        secret=unseal(self.settings,user.id,cred.generation,cred.key_id,cred.ciphertext)
        step=accepted_step(secret,code,cred.last_step)
        if step is None:return None
        if row.purpose=='REAUTH':
            try:family=assurance(self.session,user,row.session_id,settings=self.settings)
            except HTTPException:return None
            family.revoked_at=now
        cred.last_step=step;row.used_at=now;audit(self.session,user.id,'MFA_AUTHENTICATED')
        return self._family(user,row,cred,now)
    @write_operation
    def reauthenticate(self,user,session_id,password):
        from app.core.security import verify_password
        user=UserRepository(self.session).get(user.id,lock=True)
        assurance(self.session,user,session_id,settings=self.settings)
        if not verify_password(password,user.password_hash):return None
        raw,row=self._issue(user,'REAUTH',session_id=session_id)
        return dict(mfa_required=True,challenge=raw,enrollment_required=False)
    @write_operation
    def reset(self,user,password=None,reference=None,session_id=None):
        from app.core.security import verify_password
        user=UserRepository(self.session).get(user.id,lock=True)
        if not user or user.role!='ADMIN' or not user.is_active:return False
        if password is not None:
            assurance(self.session,user,session_id,recent=True,settings=self.settings)
            if not verify_password(password,user.password_hash):return False
        if password is None and (not isinstance(reference,str) or not 10<=len(reference.strip())<=200):return False
        now=utcnow();cred=self.credential(user.id)
        revoke_all(self.session,user.id,now)
        if cred:cred.revoked_at=now
        self.session.execute(update(AdminMfaRecoveryCode).where(AdminMfaRecoveryCode.user_id==user.id,AdminMfaRecoveryCode.used_at.is_(None)).values(used_at=now))
        audit(self.session,user.id,'MFA_RESET',reference,operator=password is None);return True
