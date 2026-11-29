from typing import Literal
from pydantic import Field,SecretStr,field_validator
from app.schemas.common import ContractModel

class MfaChallengeResponse(ContractModel):
    mfa_required:Literal[True]=True
    challenge:str
    enrollment_required:bool

class ChallengeInput(ContractModel):
    challenge:SecretStr=Field(min_length=43,max_length=43)
class ConfirmInput(ChallengeInput):
    code:SecretStr=Field(min_length=1,max_length=128)
class VerifyInput(ConfirmInput):
    method:Literal['totp','recovery']='totp'
class PasswordInput(ContractModel):
    password:SecretStr=Field(min_length=1,max_length=128)
    @field_validator('password',mode='before')
    @classmethod
    def preserve(cls,v):return SecretStr(v) if isinstance(v,str) else v
class PasswordChangeInput(ContractModel):
    current_password:SecretStr=Field(min_length=1,max_length=128)
    new_password:SecretStr=Field(min_length=8,max_length=128)
    @field_validator('current_password','new_password',mode='before')
    @classmethod
    def preserve(cls,v):return SecretStr(v) if isinstance(v,str) else v
