from datetime import date, datetime, time, timezone
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session
from .database import Base, engine, get_db
from .models import Doctor, Patient, WorkingHours, Appointment, now_utc
from .schemas import BookingIn, CancelIn, RescheduleIn, AppointmentOut
from .service import availability, utc_naive, validate_slot

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        if not db.scalar(select(Doctor.id).limit(1)):
            for i in range(1, 6):
                db.add(Doctor(id=i, name=f'Doctor {i}', specialty='General Practice'))
                for weekday in range(5):
                    db.add(WorkingHours(doctor_id=i, weekday=weekday, start_time=time(9), end_time=time(17)))
        if not db.scalar(select(Patient.id).limit(1)):
            db.add_all([Patient(id=1, name='Demo Patient One', email='patient1@example.test'), Patient(id=2, name='Demo Patient Two', email='patient2@example.test')])
        db.commit()
    yield

app = FastAPI(title='Clinic Booking API', version='1.0.0', lifespan=lifespan)

@app.get("/")
def home():
    return {
        "message": "Welcome to the Clinic Booking System API",
        "status": "running",
        "documentation": "/docs",
        "health": "/health"
    }

@app.get('/health')
def health():
    return {'status': 'ok'}

@app.get('/doctors')
def doctors(db: Session = Depends(get_db)):
    return [{'id': d.id, 'name': d.name, 'specialty': d.specialty} for d in db.scalars(select(Doctor).where(Doctor.active.is_(True))).all()]

@app.get('/doctors/{doctor_id}/availability')
def available(doctor_id: int, date: date, db: Session = Depends(get_db)):
    return {'doctor_id': doctor_id, 'date': date.isoformat(), 'timezone': 'Africa/Nairobi', 'available_slots': availability(db, doctor_id, date)}

@app.post('/appointments', response_model=AppointmentOut, status_code=201)
def book(payload: BookingIn, db: Session = Depends(get_db)):
    start = utc_naive(payload.starts_at)
    if not db.get(Patient, payload.patient_id):
        raise HTTPException(404, 'Patient not found')
    validate_slot(db, payload.doctor_id, start)
    appointment = Appointment(doctor_id=payload.doctor_id, patient_id=payload.patient_id, starts_at=start)
    db.add(appointment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Slot is already booked')
    except OperationalError:
        db.rollback()
        raise HTTPException(503, 'Booking temporarily busy; please retry')
    db.refresh(appointment)
    return appointment

@app.patch('/appointments/{appointment_id}/cancel', response_model=AppointmentOut)
def cancel(appointment_id: int, payload: CancelIn, db: Session = Depends(get_db)):
    appointment = db.get(Appointment, appointment_id)
    if not appointment:
        raise HTTPException(404, 'Appointment not found')
    if appointment.status == 'CANCELLED':
        raise HTTPException(409, 'Appointment is already cancelled')
    appointment.status = 'CANCELLED'
    appointment.cancellation_reason = payload.reason
    appointment.cancelled_at = now_utc()
    db.commit()
    db.refresh(appointment)
    return appointment

@app.patch('/appointments/{appointment_id}/reschedule', response_model=AppointmentOut)
def reschedule(appointment_id: int, payload: RescheduleIn, db: Session = Depends(get_db)):
    appointment = db.get(Appointment, appointment_id)
    if not appointment:
        raise HTTPException(404, 'Appointment not found')
    if appointment.status == 'CANCELLED':
        raise HTTPException(409, 'Cannot reschedule a cancelled appointment')
    start = utc_naive(payload.starts_at)
    validate_slot(db, appointment.doctor_id, start)
    if appointment.starts_at == start:
        raise HTTPException(409, 'Appointment already occupies this slot')
    appointment.starts_at = start
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'New slot is already booked')
    except OperationalError:
        db.rollback()
        raise HTTPException(503, 'Booking temporarily busy; please retry')
    db.refresh(appointment)
    return appointment

@app.get('/patients/{patient_id}/appointments', response_model=list[AppointmentOut])
def patient_appointments(patient_id: int, db: Session = Depends(get_db)):
    if not db.get(Patient, patient_id):
        raise HTTPException(404, 'Patient not found')
    return db.scalars(select(Appointment).where(Appointment.patient_id == patient_id, Appointment.status == 'BOOKED', Appointment.starts_at >= now_utc()).order_by(Appointment.starts_at)).all()
