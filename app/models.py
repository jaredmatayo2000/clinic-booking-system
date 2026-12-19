from datetime import datetime, timezone
from sqlalchemy import String, Integer, ForeignKey, DateTime, Time, UniqueConstraint, Index, text
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base

def now_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Doctor(Base):
    __tablename__ = 'doctors'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    specialty: Mapped[str] = mapped_column(String(120), default='General Practice')
    active: Mapped[bool] = mapped_column(default=True)

class Patient(Base):
    __tablename__ = 'patients'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True)

class WorkingHours(Base):
    __tablename__ = 'working_hours'
    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey('doctors.id'))
    weekday: Mapped[int] = mapped_column(Integer)  # Monday=0
    start_time: Mapped[object] = mapped_column(Time)
    end_time: Mapped[object] = mapped_column(Time)
    __table_args__ = (UniqueConstraint('doctor_id', 'weekday', 'start_time', 'end_time'),)

class Appointment(Base):
    __tablename__ = 'appointments'
    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey('doctors.id'))
    patient_id: Mapped[int] = mapped_column(ForeignKey('patients.id'))
    starts_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # UTC naive internally
    status: Mapped[str] = mapped_column(String(16), default='BOOKED', nullable=False)
    cancellation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    __table_args__ = (Index('uq_active_doctor_slot', 'doctor_id', 'starts_at', unique=True, sqlite_where=text("status = 'BOOKED'"), postgresql_where=text("status = 'BOOKED'")),)
