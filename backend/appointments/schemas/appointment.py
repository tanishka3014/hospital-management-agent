from datetime import date, time
from pydantic import BaseModel, Field

class Slot(BaseModel):
    appointment_date: date
    appointment_time: time

class BookingRequest(Slot):
    branch_id: str = Field(min_length=1)
    doctor_id: str = Field(min_length=1)

class Doctor(BaseModel):
    doctor_id: str
    doctor_full_name: str
    speciality: str
    qualification: str
    experience_years: int
    consultation_fee_inr: int
    branch_id: str
    branch_name: str
    profile_status: str

class Appointment(Slot):
    appointment_id: str
    patient_full_name: str
    doctor_id: str
    doctor_full_name: str
    speciality: str
    qualification: str
    consultation_fee_inr: int
    branch_id: str
    branch_name: str
    appointment_status: str
    can_modify: bool
    from pydantic import Field
    history: list[dict] = Field(default_factory=list)