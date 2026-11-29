"""No signed URLs: evidence bytes require current authenticated authority."""
from typing import Annotated
from fastapi import APIRouter,Depends,HTTPException,Request,Response,Query
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from app.api.dependencies import Seller,Admin,TransactionSession,require_verified_business_reviewer,get_access_subject
from app.services.business_review import VerifiedReviewAuthority
from app.services.seller_documents import DocumentCoordinator
from app.schemas.seller_documents import ClassificationInput,RevisionInput,ReviewInput,ReferenceInput,HoldInput,ManualGstInput

router=APIRouter(tags=['Private seller documents'])
def document_coordinator(request:Request,session:TransactionSession):
 return DocumentCoordinator(session.get_bind().engine,request.app.state.settings)
Coordinator=Annotated[DocumentCoordinator,Depends(document_coordinator)]
Authority=Annotated[VerifiedReviewAuthority,Depends(require_verified_business_reviewer)]

@router.get('/sellers/me/documents')
def summary(user:Seller,service:Coordinator,subject:dict=Depends(get_access_subject)):return service.summary(user.id,sid=subject['sid'])
@router.put('/sellers/me/documents/classification')
def classify(data:ClassificationInput,user:Seller,service:Coordinator,subject:dict=Depends(get_access_subject)):return service.classify(user.id,data.entity_type,data.expected_version,sid=subject['sid'])
@router.post('/sellers/me/documents/upload')
async def upload(request:Request,user:Seller,service:Coordinator,category:str=Query(min_length=2,max_length=48),expected_version:int=Query(ge=0),subject:dict=Depends(get_access_subject)):
 # Policy/identity checks precede body buffering. The bounded durable attempt
 # budget also counts malformed/oversize bodies that never reach the service.
 service.ready(True)
 source=request.client.host if request.client else 'unknown'
 await run_in_threadpool(service.budget,user.id,source,'body')
 content_type=request.headers.get('content-type','').split(';')[0].strip().lower()
 length=request.headers.get('content-length')
 if length and (not length.isdigit() or int(length)>5*1024*1024):raise HTTPException(413,'Document exceeds the upload limit')
 buffer=bytearray()
 async for chunk in request.stream():
  if len(buffer)+len(chunk)>5*1024*1024:raise HTTPException(413,'Document exceeds the upload limit')
  buffer.extend(chunk)
 return await run_in_threadpool(service.upload,user.id,category,expected_version,bytes(buffer),content_type,request.headers.get('x-document-filename','document.png'),source,sid=subject['sid'])

def content_response(result):
 raw,media_type,status=result
 if status!=200:return JSONResponse({'detail':'Document content is unavailable'},status_code=status)
 suffix='png' if media_type=='image/png' else 'jpg'
 return Response(raw,media_type=media_type,headers={'Content-Disposition':f'attachment; filename="document.{suffix}"','Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; sandbox",'Referrer-Policy':'no-referrer'})

@router.get('/sellers/me/documents/{document_id}/content')
def owner_content(document_id:str,user:Seller,service:Coordinator,subject:dict=Depends(get_access_subject)):return content_response(service.content(user.id,subject['sid'],document_id))
@router.post('/sellers/me/documents/{document_id}/deletion-request')
def request_delete(document_id:str,data:RevisionInput,user:Seller,service:Coordinator,subject:dict=Depends(get_access_subject)):return service.request_deletion(user.id,document_id,data.expected_revision,sid=subject['sid'])
@router.get('/admin/documents')
def queue(authority:Authority,service:Coordinator,offset:int=0):return service.queue(authority.actor_id,authority.session_id,offset)
@router.get('/admin/documents/{document_id}/content')
def reviewer_content(document_id:str,authority:Authority,service:Coordinator):return content_response(service.content(authority.actor_id,authority.session_id,document_id))
@router.post('/admin/documents/{document_id}/review')
def review(document_id:str,data:ReviewInput,authority:Authority,service:Coordinator):return service.review(authority.actor_id,authority.session_id,document_id,data.expected_revision,data.outcome,data.reason)
@router.post('/admin/documents/{document_id}/rescan')
def rescan(document_id:str,data:RevisionInput,authority:Authority,service:Coordinator):return service.rescan(authority.actor_id,authority.session_id,document_id,data.expected_revision)
@router.post('/admin/documents/{document_id}/hold')
def hold(document_id:str,data:HoldInput,authority:Authority,service:Coordinator):return service.hold(authority.actor_id,authority.session_id,document_id,data.expected_revision,data.enabled,data.reference)
@router.post('/admin/documents/{document_id}/delete')
def delete(document_id:str,data:ReferenceInput,authority:Authority,service:Coordinator):return service.delete(authority.actor_id,authority.session_id,document_id,data.expected_revision,data.reference)
@router.post('/admin/documents/sellers/{seller_id}/gst-manual-review')
def manual_gst(seller_id:int,data:ManualGstInput,authority:Authority,service:Coordinator):return service.manual_gst(authority.actor_id,authority.session_id,seller_id,data.gstin,data.checked_at,data.expected_version,data.outcome,data.reference,data.reason)
