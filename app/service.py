from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Doctor, Patient, WorkingHours, Appointment, now_utc

TZ = ZoneInfo('Africa/Nairobi')
SLOT = timedelta(minutes=30)
NOTICE = timedelta(hours=1)

def utc_naive(dt: datetime) -> datetime:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise HTTPException(422, 'starts_at must include a timezone offset')
    return dt.astimezone(timezone.utc).replace(tzinfo=None)

def require_doctor(db: Session, doctor_id: int):
    doctor = db.get(Doctor, doctor_id)
    if not doctor or not doctor.active:
        raise HTTPException(404, 'Doctor not found or inactive')
    return doctor

def validate_slot(db: Session, doctor_id: int, start: datetime):
    require_doctor(db, doctor_id)
    if start < now_utc() + NOTICE:
        raise HTTPException(422, 'Appointments must be booked at least 1 hour in advance')
    local = start.replace(tzinfo=timezone.utc).astimezone(TZ)
    if local.minute not in (0, 30) or local.second or local.microsecond:
        raise HTTPException(422, 'Appointments must start on a 30-minute boundary')
    day_hours = db.scalars(select(WorkingHours).where(WorkingHours.doctor_id == doctor_id, WorkingHours.weekday == local.weekday())).all()
    local_end = local + SLOT
    if not any(h.start_time <= local.time().replace(tzinfo=None) and local_end.date() == local.date() and local_end.time().replace(tzinfo=None) <= h.end_time for h in day_hours):
        raise HTTPException(422, 'Slot is outside doctor working hours')

def availability(db: Session, doctor_id: int, day: date):
    require_doctor(db, doctor_id)
    hours = db.scalars(select(WorkingHours).where(WorkingHours.doctor_id == doctor_id, WorkingHours.weekday == day.weekday())).all()
    booked = set(db.scalars(select(Appointment.starts_at).where(Appointment.doctor_id == doctor_id, Appointment.status == 'BOOKED')).all())
    slots = []
    for h in hours:
        cursor = datetime.combine(day, h.start_time, TZ)
        end = datetime.combine(day, h.end_time, TZ)
        while cursor + SLOT <= end:
            utc = cursor.astimezone(timezone.utc).replace(tzinfo=None)
            if utc >= now_utc() + NOTICE and utc not in booked:
                slots.append(utc.replace(tzinfo=timezone.utc).isoformat())
            cursor += SLOT
    return sorted(set(slots))
