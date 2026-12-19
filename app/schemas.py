from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class BookingIn(BaseModel):
    doctor_id: int = Field(gt=0)
    patient_id: int = Field(gt=0)
    starts_at: datetime

class CancelIn(BaseModel):
    reason: str = Field(min_length=1, max_length=500)

class RescheduleIn(BaseModel):
    starts_at: datetime

class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    doctor_id: int
    patient_id: int
    starts_at: datetime
    status: str
    cancellation_reason: str | None
