from datetime import datetime,timezone,timedelta
import pytest
from pydantic import ValidationError
from app.schemas.seller_availability import AvailabilityInput, WorkingDay, BookingInput
from app.services.seller_availability import validate_window, intervals_overlap

def test_working_hours_require_unique_days_and_valid_times():
    with pytest.raises(ValidationError):WorkingDay(day=0,start='18:00',end='09:00')
    with pytest.raises(ValidationError):AvailabilityInput(days=[WorkingDay(day=0)]*7)
    assert len(AvailabilityInput().days)==7

def test_booking_window_uses_ist_and_rejects_closed_or_blocked_days():
    # 30 November 2026, Monday, 10:00 IST.
    start=datetime(2026,11,30,4,30,tzinfo=timezone.utc);end=start+timedelta(hours=1)
    now=start-timedelta(days=1)
    validate_window(start,end,AvailabilityInput(),now)
    with pytest.raises(ValueError):validate_window(start,end,AvailabilityInput(blocked_dates=['2026-11-30']),now)
    with pytest.raises(ValueError):validate_window(start,start,AvailabilityInput(),now)
    with pytest.raises(ValueError):validate_window(start,end,AvailabilityInput(),end)

def test_adjacent_bookings_do_not_overlap():
    assert intervals_overlap(10,12,11,13)
    assert not intervals_overlap(10,12,12,13)
