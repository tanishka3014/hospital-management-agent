import os
from datetime import date
from urllib.parse import unquote
from fastapi import APIRouter, Depends, Header, HTTPException
from ..models.db import connect
from ..schemas.appointment import Appointment, BookingRequest, Doctor, Slot
from ..services import booking as svc

router = APIRouter(prefix="/api", tags=["appointments"])

def db():
    with connect() as con:
        yield con

# scope="function": commit BEFORE the response is sent
DB = Depends(db, scope="function")

def current_patient(x_demo_patient_id: str | None = Header(None), x_demo_patient_name: str | None = Header(None)):
    """TEMPORARY demo identity. Replace with Firebase token verification from the Patient module."""
    if os.getenv("DEMO_AUTH", "false").lower() != "true":
        raise HTTPException(503, "Authentication is not connected yet")
    if not x_demo_patient_id or not x_demo_patient_name:
        raise HTTPException(401, "Patient identity is required")
    return {"id": x_demo_patient_id, "name": unquote(x_demo_patient_name)}

@router.get("/branches")
def branches(con=DB):
    return con.execute("SELECT * FROM branches ORDER BY branch_id").fetchall()

@router.get("/specialities")
def specialities(branch_id: str | None = None, con=DB):
    rows = con.execute("""SELECT DISTINCT speciality FROM doctors WHERE %s::text IS NULL OR branch_id=%s
        ORDER BY 1""", [branch_id, branch_id])
    return [r["speciality"] for r in rows]

@router.get("/doctors", response_model=list[Doctor])
def doctors(branch_id: str | None = None, speciality: str | None = None, con=DB):
    if branch_id and not con.execute("SELECT 1 FROM branches WHERE branch_id=%s", [branch_id]).fetchone():
        raise HTTPException(404, "Branch not found")
    return con.execute(svc.DOCTORS + """ WHERE d.profile_status='Active'
        AND (%s::text IS NULL OR d.branch_id=%s) AND (%s::text IS NULL OR d.speciality=%s)
        ORDER BY d.doctor_full_name""", [branch_id, branch_id, speciality, speciality]).fetchall()

@router.get("/doctors/{doctor_id}", response_model=Doctor)
def doctor(doctor_id: str, con=DB):
    return svc.doctor(con, doctor_id)

@router.get("/doctors/{doctor_id}/schedule")
def schedule(doctor_id: str, con=DB):
    svc.doctor(con, doctor_id)
    return con.execute("""SELECT weekday,start_time,end_time,slot_minutes,is_sample FROM doctor_schedules
        WHERE doctor_id=%s ORDER BY weekday,start_time""", [doctor_id]).fetchall()

@router.get("/doctors/{doctor_id}/available-dates")
def dates(doctor_id: str, con=DB):
    svc.doctor(con, doctor_id)
    return svc.available_dates(con, doctor_id)

@router.get("/doctors/{doctor_id}/slots")
def slots(doctor_id: str, day: date, con=DB):
    return svc.slots(con, doctor_id, day)

@router.post("/appointments", response_model=Appointment, status_code=201)
def create(req: BookingRequest, patient=Depends(current_patient), con=DB):
    return svc.book(con, req, patient)

@router.get("/appointments", response_model=list[Appointment])
def mine(patient=Depends(current_patient), con=DB):
    rows = con.execute(svc.APPTS + " WHERE a.patient_id=%s ORDER BY a.appointment_date,a.appointment_time",
                       [patient["id"]])
    return [svc.view(r) for r in rows]

@router.get("/appointments/{appointment_id}", response_model=Appointment)
def one(appointment_id: str, patient=Depends(current_patient), con=DB):
    return svc.get(con, appointment_id, patient["id"])

@router.patch("/appointments/{appointment_id}/cancel", response_model=Appointment)
def cancel(appointment_id: str, patient=Depends(current_patient), con=DB):
    return svc.change(con, appointment_id, patient["id"])

@router.patch("/appointments/{appointment_id}/reschedule", response_model=Appointment)
def reschedule(appointment_id: str, slot: Slot, patient=Depends(current_patient), con=DB):
    return svc.change(con, appointment_id, patient["id"], slot)
