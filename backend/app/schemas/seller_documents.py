from typing import Literal
from pydantic import Field
from app.schemas.common import ContractModel

class ClassificationInput(ContractModel):
 entity_type:Literal['INDIVIDUAL','REGISTERED_BUSINESS']
 expected_version:int=Field(strict=True,ge=0)
class RevisionInput(ContractModel):
 expected_revision:int=Field(strict=True,ge=1)
class ReviewInput(RevisionInput):
 outcome:Literal['APPROVED','REJECTED']
 reason:str|None=Field(default=None,max_length=1200)
class ReferenceInput(RevisionInput):
 reference:str=Field(min_length=10,max_length=200)
class HoldInput(ReferenceInput):
 enabled:bool=Field(strict=True)
class ManualGstInput(ContractModel):
 gstin:str=Field(min_length=15,max_length=15)
 checked_at:str=Field(min_length=1,max_length=64)
 expected_version:int=Field(strict=True,ge=0)
 outcome:Literal['APPROVED','REJECTED']
 reference:str=Field(min_length=10,max_length=200)
 reason:str|None=Field(default=None,max_length=1200)
