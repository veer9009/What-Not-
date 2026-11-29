"""Authenticated password replacement; no support access to existing passwords."""
from sqlalchemy import select,update
from app.core.security import verify_password,hash_password
from app.models.auth_session import AuthSession
from app.models.auth_recovery import PasswordRecovery
from app.repositories.users import UserRepository
from app.services.admin_mfa import assurance,revoke_all,audit,utcnow
from app.services.operations import write_operation
from app.services.refresh_sessions import RefreshSessionService

class PasswordChangeService:
    def __init__(self,session,settings):self.session=session;self.settings=settings
    @write_operation
    def change(self,owner,session_id,current,new):
        user=UserRepository(self.session).get(owner,lock=True)
        if not user or not user.is_active or not 8<=len(new)<=128:return None
        family=self.session.scalar(select(AuthSession).where(AuthSession.id==session_id)
            .with_for_update().execution_options(populate_existing=True))
        if not family or family.user_id!=owner or family.revoked_at or family.expires_at<=utcnow() or family.role!=user.role:return None
        if user.role=='ADMIN':assurance(self.session,user,session_id,recent=True,settings=self.settings)
        if not verify_password(current,user.password_hash):return None
        primary,mfa,generation,method=family.primary_authenticated_at,family.mfa_verified_at,family.mfa_generation,family.authentication_method
        user.password_hash=hash_password(new);now=utcnow();revoke_all(self.session,owner,now)
        self.session.execute(update(PasswordRecovery).where(PasswordRecovery.user_id==owner,PasswordRecovery.used_at.is_(None)).values(used_at=now))
        from app.services.recovery_delivery import cancel_recovery_jobs
        cancel_recovery_jobs(self.session,owner)
        replacement,raw=RefreshSessionService(self.session).create(user)
        if user.role=='ADMIN':
            replacement.primary_authenticated_at=primary;replacement.mfa_verified_at=mfa
            replacement.mfa_generation=generation;replacement.authentication_method=method
        audit(self.session,owner,'PASSWORD_CHANGED')
        return user,replacement,raw
