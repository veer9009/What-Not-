"""No privileged token exists before successful authenticator confirmation."""
from fastapi import APIRouter,Depends,Request,Response,HTTPException
from fastapi.responses import JSONResponse
from app.api.dependencies import CurrentUser,Admin,TransactionSession,get_access_subject
from app.api.routes.auth import require_auth_csrf,token_response,set_refresh_cookie,clear_refresh_cookie
from app.schemas.admin_mfa import ChallengeInput,ConfirmInput,VerifyInput,PasswordInput,PasswordChangeInput
from app.services.admin_mfa import AdminMfaService,attempt_limit,assurance
from app.services.password_change import PasswordChangeService
router=APIRouter(prefix='/auth',tags=['Account security'],dependencies=[Depends(require_auth_csrf)])

def failed():return JSONResponse({'detail':'Invalid, expired or already used authentication proof'},status_code=400)
def budget(request,session,action,owner=None):
    source=request.client.host if request.client else 'unknown'
    attempt_limit(session,action,source,owner)
def completed(result,response,settings,codes=None):
    user,family,raw=result
    set_refresh_cookie(response,raw,family.expires_at)
    data=token_response(user,family,settings).model_dump(mode='json')
    if codes is not None:data['recovery_codes']=codes
    return data

@router.post('/mfa/enroll')
def enroll(data:ChallengeInput,request:Request,session:TransactionSession):
    service=AdminMfaService(session,request.app.state.settings);raw=data.challenge.get_secret_value()
    budget(request,session,'enroll',service.owner(raw))
    return service.enroll(raw)

@router.post('/mfa/confirm')
def confirm(data:ConfirmInput,request:Request,response:Response,session:TransactionSession):
    service=AdminMfaService(session,request.app.state.settings);raw=data.challenge.get_secret_value()
    budget(request,session,'verify',service.owner(raw))
    result=service.confirm(raw,data.code.get_secret_value())
    return completed(result[0],response,request.app.state.settings,result[1]) if result else failed()

@router.post('/mfa/verify')
def verify(data:VerifyInput,request:Request,response:Response,session:TransactionSession):
    service=AdminMfaService(session,request.app.state.settings);raw=data.challenge.get_secret_value()
    budget(request,session,'verify',service.owner(raw))
    result=service.verify(raw,data.code.get_secret_value(),data.method)
    if isinstance(result,dict):
        clear_refresh_cookie(response);return result
    return completed(result,response,request.app.state.settings) if result else failed()

@router.post('/mfa/reauth')
def reauthenticate(data:PasswordInput,request:Request,user:Admin,session:TransactionSession,subject:dict=Depends(get_access_subject)):
    budget(request,session,'issue',user.id)
    result=AdminMfaService(session,request.app.state.settings).reauthenticate(user,subject['sid'],data.password.get_secret_value())
    return result if result else failed()

@router.post('/password-change')
def change_password(data:PasswordChangeInput,request:Request,response:Response,user:CurrentUser,session:TransactionSession,subject:dict=Depends(get_access_subject)):
    budget(request,session,'password',user.id)
    result=PasswordChangeService(session,request.app.state.settings).change(user.id,subject['sid'],data.current_password.get_secret_value(),data.new_password.get_secret_value())
    return completed(result,response,request.app.state.settings) if result else failed()

@router.post('/mfa/reset')
def reset(data:PasswordInput,request:Request,user:Admin,session:TransactionSession,subject:dict=Depends(get_access_subject)):
    budget(request,session,'reset',user.id)
    result=AdminMfaService(session,request.app.state.settings).reset(user,data.password.get_secret_value(),session_id=subject['sid'])
    if not result:return failed()
    response=JSONResponse({'message':'Authenticator reset. All sessions were revoked. Operator-authorized enrollment is required.'})
    clear_refresh_cookie(response);return response
