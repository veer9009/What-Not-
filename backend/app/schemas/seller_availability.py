from datetime import date
from uuid import UUID
from pydantic import Field, AwareDatetime, model_validator
from app.schemas.common import ContractModel, DatabaseId

class WorkingDay(ContractModel):
    day:int=Field(strict=True,ge=0,le=6)
    enabled:bool=Field(default=True,strict=True)
    start:str=Field(default='09:00',pattern=r'^(?:[01][0-9]|2[0-3]):[0-5][0-9]$')
    end:str=Field(default='17:00',pattern=r'^(?:[01][0-9]|2[0-3]):[0-5][0-9]$')
    @model_validator(mode='after')
    def ordered(self):
        if self.start>=self.end:raise ValueError('Working hours must end after they start')
        return self

class AvailabilityInput(ContractModel):
    days:list[WorkingDay]=Field(default_factory=lambda:[WorkingDay(day=i) for i in range(7)],min_length=7,max_length=7)
    blocked_dates:list[date]=Field(default_factory=list,max_length=366)
    @model_validator(mode='after')
    def unique(self):
        if len({d.day for d in self.days})!=7:raise ValueError('Provide every weekday once')
        return self

class BookingInput(ContractModel):
    engagement_id:DatabaseId
    starts_at:AwareDatetime
    ends_at:AwareDatetime
    request_key:UUID

class BookingRescheduleInput(ContractModel):
    starts_at:AwareDatetime
    ends_at:AwareDatetime
    expected_starts_at:AwareDatetime
    expected_ends_at:AwareDatetime
    request_key:UUID

class BookingCancelInput(ContractModel):
    expected_schedule_key:UUID
