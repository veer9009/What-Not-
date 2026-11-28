"""GST provider boundary. Syntactic validity never grants registry verification."""
import json
import re
from typing import Literal, Protocol
from urllib.request import Request, build_opener, HTTPRedirectHandler
from app.schemas.common import ContractModel
from pydantic import Field

ALPHABET='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
def gst_checksum(prefix):
    factor=2;total=0
    for char in reversed(prefix):
        value=ALPHABET.index(char)*factor
        total+=value//36+value%36;factor=1 if factor==2 else 2
    return ALPHABET[(36-total%36)%36]

def normalize_gstin(value):
    value=value.strip().upper()
    # Historical codes are format-valid; the registry determines active status.
    if not value[:2].isdigit() or int(value[:2]) not in {*range(1,39),97,99}:
        raise ValueError('Invalid GSTIN state code')
    if not re.fullmatch(r'[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]',value) or gst_checksum(value[:14])!=value[14]:
        raise ValueError('Invalid GSTIN structure or checksum')
    return value

class GstResult(ContractModel):
    status: Literal['ACTIVE','INACTIVE','INVALID','UNAVAILABLE','TEST_ACTIVE']
    source: Literal['LIVE','TEST','NONE']='NONE'
    registered_name: str | None = Field(default=None,max_length=255)
    registered_state: str | None = Field(default=None,max_length=120)
    message: str = Field(default='',max_length=255)

class GstAdapter(Protocol):
    def verify(self,gstin:str)->GstResult:...

class HttpGstAdapter:
    """Configured provider must implement this normalized HTTPS response contract."""
    def __init__(self,settings):self.settings=settings
    def verify(self,gstin):
        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):return None
        request=Request(self.settings.gst_api_url,data=json.dumps({'gstin':gstin}).encode(),headers={'Content-Type':'application/json','Accept':'application/json','Authorization':'Bearer '+self.settings.gst_api_key.get_secret_value()},method='POST')
        with build_opener(NoRedirect()).open(request,timeout=5) as response:
            raw=response.read(65537)
            if len(raw)>65536:raise ValueError('Oversized provider response')
        result=json.loads(raw)
        if result.get('gstin')!=gstin or result.get('status') not in {'ACTIVE','INACTIVE','INVALID'}:raise ValueError('Unbound provider response')
        return GstResult(status=result['status'],source='LIVE',registered_name=result.get('registered_name'),registered_state=result.get('registered_state'))

def verify_gst(gstin,settings,adapter=None):
    try:gstin=normalize_gstin(gstin)
    except ValueError:return GstResult(status='INVALID',message='Invalid GSTIN structure or checksum')
    if adapter is None:
        if settings.gst_provider=='test' and settings.environment=='test':
            return GstResult(status='TEST_ACTIVE',source='TEST',registered_name='TEST ONLY — synthetic registry',message='Simulated test response; grants no verification or national visibility')
        if settings.gst_provider!='http' or not settings.gst_api_url or not settings.gst_api_key:
            return GstResult(status='UNAVAILABLE',message='Live GST provider credentials are not configured')
        adapter=HttpGstAdapter(settings)
    try:return GstResult.model_validate(adapter.verify(gstin))
    except Exception:return GstResult(status='UNAVAILABLE',message='GST provider unavailable. Retry later.')
