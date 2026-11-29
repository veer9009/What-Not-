from datetime import datetime, timedelta, timezone, time
from hashlib import sha256
import json
from fastapi import HTTPException
from sqlalchemy import select
from app.models import User
from app.models.seller_booking import SellerBooking
from app.models.creative import CreativeEngagement, CreativeProvider
from app.models.events import AuditEvent
from app.schemas.seller_availability import AvailabilityInput,BookingInput,BookingRescheduleInput
from app.services.seller_business import BusinessService,IST
from app.services.operations import write_operation

def intervals_overlap(a,b,c,d):return a<d and b>c
def aware(value):return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
def validate_window(start,end,availability,now=None):
    start,end=aware(start),aware(end)
    local_start,local_end=start.astimezone(IST),end.astimezone(IST)
    if end<=start or start<=(now or datetime.now(timezone.utc)):raise ValueError('Choose a future start and later end')
    if local_start.date()!=local_end.date() or start.second or end.second or start.microsecond or end.microsecond:raise ValueError('Bookings must fit one IST day with minute precision')
    day=next(d for d in availability.days if d.day==local_start.weekday())
    if not day.enabled or local_start.date() in availability.blocked_dates:raise ValueError('This day is blocked')
    if local_start.strftime('%H:%M')<day.start or local_end.strftime('%H:%M')>day.end:raise ValueError('Booking falls outside working hours')

class AvailabilityService:
    def __init__(self,session):self.session=session
    def business(self,actor,lock=False,sid=None):
        row=BusinessService(self.session).row(actor,lock)
        if sid is not None:
            from app.services.refresh_sessions import RefreshSessionService
            if not RefreshSessionService(self.session).valid(sid,self.session.get(User,actor)):
                raise HTTPException(401,'Invalid authentication credentials')
        if row is None:raise HTTPException(409,'Save your business profile first')
        return row
    def bookings(self,actor,offset=0,limit=100):
        if type(offset) is not int or not 0<=offset<=100000 or type(limit) is not int or not 1<=limit<=100:
            raise HTTPException(422,'Invalid booking page')
        self.business(actor)
        rows=self.session.execute(select(SellerBooking,CreativeEngagement).join(CreativeEngagement).where(SellerBooking.user_id==actor).order_by(SellerBooking.starts_at.desc(),SellerBooking.id.desc()).offset(offset).limit(limit)).all()
        return [dict(id=str(b.id),engagement_id=str(b.engagement_id),schedule_key=b.request_key,title=e.title,starts_at=b.starts_at,ends_at=b.ends_at,status='COMPLETED' if e.status=='COMPLETED' and b.status=='SCHEDULED' else b.status) for b,e in rows]
    def get(self,actor,date=None):
        row=self.business(actor);data=AvailabilityInput.model_validate(row.availability or {})
        selected=date or datetime.now(IST).date();day=next(d for d in data.days if d.day==selected.weekday())
        start=datetime.combine(selected,time.fromisoformat(day.start),IST)
        end=datetime.combine(selected,time.fromisoformat(day.end),IST)
        rows=list(self.session.scalars(select(SellerBooking).where(SellerBooking.user_id==actor,SellerBooking.status=='SCHEDULED',SellerBooking.starts_at<end,SellerBooking.ends_at>start)))
        available=[];cursor=start
        while cursor+timedelta(minutes=30)<=end:
            finish=cursor+timedelta(minutes=30)
            if day.enabled and selected not in data.blocked_dates and cursor>datetime.now(IST) and not any(intervals_overlap(cursor,finish,aware(b.starts_at),aware(b.ends_at)) for b in rows):available.append(dict(starts_at=cursor.isoformat(),ends_at=finish.isoformat()))
            cursor=finish
        return dict(settings=data.model_dump(mode='json'),date=selected.isoformat(),timezone='Asia/Kolkata',available_slots=available,bookings=self.bookings(actor))
    @write_operation
    def save(self,actor,data,sid=None):
        data=AvailabilityInput.model_validate(data);row=self.business(actor,True,sid)
        upcoming=self.session.scalars(select(SellerBooking).where(SellerBooking.user_id==actor,SellerBooking.status=='SCHEDULED',SellerBooking.starts_at>datetime.now(timezone.utc))).all()
        try:
            for booking in upcoming:validate_window(booking.starts_at,booking.ends_at,data)
        except ValueError:raise HTTPException(409,'New availability conflicts with a scheduled booking. Cancel or reschedule it first.') from None
        row.availability=data.model_dump(mode='json');return self.get(actor)
    @write_operation
    def schedule(self,actor,data,sid=None):
        data=BookingInput.model_validate(data);row=self.business(actor,True,sid)
        # The seller business/user locks serialize all schedule and availability writes.
        fingerprint=sha256(json.dumps(dict(engagement_id=data.engagement_id,starts_at=data.starts_at.astimezone(timezone.utc).isoformat(),ends_at=data.ends_at.astimezone(timezone.utc).isoformat()),sort_keys=True).encode()).hexdigest()
        existing=self.session.scalar(select(SellerBooking).where(SellerBooking.user_id==actor,SellerBooking.request_key==str(data.request_key)))
        if existing:
            if existing.fingerprint!=fingerprint:raise HTTPException(409,'Request key belongs to different booking details')
            return self.bookings(actor)
        engagement=self.session.scalar(select(CreativeEngagement).join(CreativeProvider).where(CreativeEngagement.id==data.engagement_id,CreativeProvider.user_id==actor).with_for_update(of=CreativeEngagement))
        if not engagement:raise HTTPException(404,'Owned service engagement not found')
        if engagement.status!='ACCEPTED':raise HTTPException(409,'Only accepted service engagements can be scheduled')
        try:validate_window(data.starts_at,data.ends_at,AvailabilityInput.model_validate(row.availability or {}))
        except ValueError as e:raise HTTPException(422,str(e)) from None
        conflict=self.session.scalar(select(SellerBooking.id).where(SellerBooking.user_id==actor,SellerBooking.status=='SCHEDULED',SellerBooking.starts_at<data.ends_at,SellerBooking.ends_at>data.starts_at).limit(1))
        if conflict:raise HTTPException(409,'This time overlaps an existing booking')
        old=self.session.scalar(select(SellerBooking).where(SellerBooking.engagement_id==data.engagement_id))
        if old:raise HTTPException(409,'This engagement already has a booking; its history is retained')
        booking=SellerBooking(user_id=actor,engagement_id=data.engagement_id,starts_at=data.starts_at,ends_at=data.ends_at,request_key=str(data.request_key),fingerprint=fingerprint)
        self.session.add(booking);self.session.flush()
        self.session.add(AuditEvent(actor_id=actor,entity_type='seller_booking',entity_id=booking.id,action='BOOKING_SCHEDULED',reason=json.dumps({'request_key':str(data.request_key)})))
        return self.bookings(actor)
    @write_operation
    def reschedule(self,actor,id,data,sid=None):
        data=BookingRescheduleInput.model_validate(data);business=self.business(actor,True,sid)
        initial=self.session.scalar(select(SellerBooking).where(SellerBooking.id==id,SellerBooking.user_id==actor))
        if initial is None:raise HTTPException(404,'Booking not found')
        engagement=self.session.scalar(select(CreativeEngagement).join(CreativeProvider).where(CreativeEngagement.id==initial.engagement_id,CreativeProvider.user_id==actor).with_for_update(of=CreativeEngagement).execution_options(populate_existing=True))
        booking=self.session.scalar(select(SellerBooking).where(SellerBooking.id==id).with_for_update().execution_options(populate_existing=True))
        if not engagement or engagement.status!='ACCEPTED':raise HTTPException(409,'Only existing accepted work can be rescheduled')
        payload=dict(booking_id=id,starts_at=data.starts_at.isoformat(),ends_at=data.ends_at.isoformat(),expected_starts_at=data.expected_starts_at.isoformat(),expected_ends_at=data.expected_ends_at.isoformat())
        # Normalize offsets before fingerprinting so equivalent aware timestamps replay.
        for key in ('starts_at','ends_at','expected_starts_at','expected_ends_at'):payload[key]=getattr(data,key).astimezone(timezone.utc).isoformat()
        fingerprint=sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
        previous=self.session.scalar(select(SellerBooking).where(SellerBooking.user_id==actor,SellerBooking.request_key==str(data.request_key)))
        if previous:
            if previous.id!=id or previous.fingerprint!=fingerprint:raise HTTPException(409,'Request key belongs to other booking details')
            return self.bookings(actor)
        # UUIDs consumed by prior schedule generations remain discoverable in
        # the durable audit, even after the current row adopts another key.
        consumed=self.session.scalar(select(AuditEvent.id).where(AuditEvent.actor_id==actor,AuditEvent.entity_type=='seller_booking',AuditEvent.action.in_(['BOOKING_SCHEDULED','BOOKING_RESCHEDULED']),AuditEvent.reason.contains(str(data.request_key))).limit(1))
        if consumed:raise HTTPException(409,'This scheduling request was already superseded')
        if aware(booking.starts_at)!=data.expected_starts_at or aware(booking.ends_at)!=data.expected_ends_at:
            raise HTTPException(409,'Booking changed; reload before rescheduling')
        try:validate_window(data.starts_at,data.ends_at,AvailabilityInput.model_validate(business.availability or {}))
        except ValueError as e:raise HTTPException(422,str(e)) from None
        conflict=self.session.scalar(select(SellerBooking.id).where(SellerBooking.user_id==actor,SellerBooking.id!=id,SellerBooking.status=='SCHEDULED',SellerBooking.starts_at<data.ends_at,SellerBooking.ends_at>data.starts_at).limit(1))
        if conflict:raise HTTPException(409,'This time overlaps an existing booking')
        prior=dict(starts_at=aware(booking.starts_at).isoformat(),ends_at=aware(booking.ends_at).isoformat(),status=booking.status,previous_schedule_key=booking.request_key)
        payload['request_key']=str(data.request_key)
        booking.starts_at=data.starts_at;booking.ends_at=data.ends_at;booking.status='SCHEDULED';booking.request_key=str(data.request_key);booking.fingerprint=fingerprint
        self.session.add(AuditEvent(actor_id=actor,entity_type='seller_booking',entity_id=id,action='BOOKING_RESCHEDULED',reason=json.dumps(dict(previous=prior,next=payload),sort_keys=True)))
        self.session.flush();return self.bookings(actor)
    @write_operation
    def cancel(self,actor,id,expected_schedule_key=None,sid=None):
        self.business(actor,True,sid)
        initial=self.session.scalar(select(SellerBooking).where(SellerBooking.id==id,SellerBooking.user_id==actor))
        if initial is None:raise HTTPException(404,'Booking not found')
        engagement=self.session.scalar(select(CreativeEngagement).where(CreativeEngagement.id==initial.engagement_id).with_for_update().execution_options(populate_existing=True))
        row=self.session.scalar(select(SellerBooking).where(SellerBooking.id==id).with_for_update().execution_options(populate_existing=True))
        if expected_schedule_key is not None and row.request_key!=str(expected_schedule_key):
            raise HTTPException(409,'Booking changed; reload before cancelling this reservation')
        if engagement.status=='COMPLETED':raise HTTPException(409,'Completed booking history cannot be cancelled')
        if row.status=='CANCELLED':return self.bookings(actor)
        row.status='CANCELLED'
        self.session.add(AuditEvent(actor_id=actor,entity_type='seller_booking',entity_id=id,action='BOOKING_CANCELLED'))
        return self.bookings(actor)
