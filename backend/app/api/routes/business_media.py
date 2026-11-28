from fastapi import APIRouter, Request, Response, Security, HTTPException
from fastapi.security import APIKeyQuery
from app.api.dependencies import TransactionSession
from app.api.contracts import IdentifierPath
from app.services.business_media import verify_media_token,BusinessMediaService
from app.storage.product_images import ImageStorageError
router=APIRouter(tags=['Business images'])
capability_scheme=APIKeyQuery(name='token',auto_error=False)
@router.get('/business-media/{owner}/{slot}/{key}')
def image(owner:IdentifierPath,slot:str,key:str,request:Request,session:TransactionSession,token:str|None=Security(capability_scheme)):
    settings=request.app.state.settings
    verify_media_token(owner,slot,key,token,settings)
    try:raw=BusinessMediaService(session,settings).read(owner,slot,key)
    except ImageStorageError:raise HTTPException(503,'Business image storage unavailable') from None
    return Response(raw,media_type='image/webp',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'})
