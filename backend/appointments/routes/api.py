
import os
import sqlite3
from pathlib import Path
from datetime import date
import jwt

from fastapi import APIRouter, Depends, Header, HTTPException

from ..models.db import connect
from ..schemas.appointment import Appointment, BookingRequest, Doctor, Slot
from ..services import booking as svc


router = APIRouter(prefix="/api", tags=["appointments"])


def db():
    with connect() as con:
        yield con


# Commit database changes before sending the response
DB = Depends(db, scope="function")


# Verify the logged-in patient using the JWT token
def current_patient(authorization: str | None = Header(None)):

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Patient login required")

    token = authorization.split(" ", 1)[1]

    jwt_secret = os.getenv(
        "JWT_SECRET",
        "local-demo-secret-change-before-sharing"
    )

    try:
        payload = jwt.decode(
            token,
            jwt_secret,
            algorithms=["HS256"]
        )

    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Session expired. Please login again.")

    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid patient login token")

    patient_id = payload.get("sub")

    if not patient_id:
        raise HTTPException(401, "Invalid patient identity")

    # Locate the Patient module's SQLite database
    patient_db = (
        Path(__file__).resolve().parents[3]
        / "patient-auth"
        / "backend"
        / "patients.db"
    )

    try:
        with sqlite3.connect(patient_db) as con:
            con.row_factory = sqlite3.Row

            patient = con.execute(
                """
                SELECT patient_id, name
                FROM patients
                WHERE patient_id = ?
                """,
                (patient_id,)
            ).fetchone()

    except sqlite3.Error:
        raise HTTPException(503, "Patient database unavailable")

    if not patient:
        raise HTTPException(401, "Patient account not found")

    return {
        "id": patient["patient_id"],
        "name": patient["name"]
    }


# Get all hospital branches
@router.get("/branches")
def branches(con=DB):
    return con.execute(
        "SELECT * FROM branches ORDER BY branch_id"
    ).fetchall()


# Get available specialities
@router.get("/specialities")
def specialities(branch_id: str | None = None, con=DB):

    rows = con.execute(
        """
        SELECT DISTINCT speciality
        FROM doctors
        WHERE %s::text IS NULL OR branch_id=%s
        ORDER BY 1
        """,
        [branch_id, branch_id]
    )

    return [r["speciality"] for r in rows]


# Get doctors with optional branch and speciality filters
@router.get("/doctors", response_model=list[Doctor])
def doctors(
    branch_id: str | None = None,
    speciality: str | None = None,
    con=DB
):

    if branch_id and not con.execute(
        "SELECT 1 FROM branches WHERE branch_id=%s",
        [branch_id]
    ).fetchone():
        raise HTTPException(404, "Branch not found")

    return con.execute(
        svc.DOCTORS + """
        WHERE d.profile_status='Active'
        AND (%s::text IS NULL OR d.branch_id=%s)
        AND (%s::text IS NULL OR d.speciality=%s)
        ORDER BY d.doctor_full_name
        """,
        [branch_id, branch_id, speciality, speciality]
    ).fetchall()


# Get a particular doctor
@router.get("/doctors/{doctor_id}", response_model=Doctor)
def doctor(doctor_id: str, con=DB):
    return svc.doctor(con, doctor_id)


# Get doctor's weekly schedule
@router.get("/doctors/{doctor_id}/schedule")
def schedule(doctor_id: str, con=DB):

    svc.doctor(con, doctor_id)

    return con.execute(
        """
        SELECT weekday, start_time, end_time, slot_minutes, is_sample
        FROM doctor_schedules
        WHERE doctor_id=%s
        ORDER BY weekday, start_time
        """,
        [doctor_id]
    ).fetchall()


# Get available appointment dates
@router.get("/doctors/{doctor_id}/available-dates")
def dates(doctor_id: str, con=DB):

    svc.doctor(con, doctor_id)

    return svc.available_dates(con, doctor_id)


# Get available time slots
@router.get("/doctors/{doctor_id}/slots")
def slots(doctor_id: str, day: date, con=DB):
    return svc.slots(con, doctor_id, day)


# Book an appointment - requires patient login
@router.post(
    "/appointments",
    response_model=Appointment,
    status_code=201
)
def create(
    req: BookingRequest,
    patient=Depends(current_patient),
    con=DB
):
    return svc.book(con, req, patient)


# Get appointments belonging to logged-in patient
@router.get("/appointments", response_model=list[Appointment])
def mine(patient=Depends(current_patient), con=DB):

    rows = con.execute(
        svc.APPTS + """
        WHERE a.patient_id=%s
        ORDER BY a.appointment_date, a.appointment_time
        """,
        [patient["id"]]
    )

    return [svc.view(r) for r in rows]


# Get a particular appointment
@router.get("/appointments/{appointment_id}", response_model=Appointment)
def one(
    appointment_id: str,
    patient=Depends(current_patient),
    con=DB
):
    return svc.get(con, appointment_id, patient["id"])


# Cancel an appointment
@router.patch(
    "/appointments/{appointment_id}/cancel",
    response_model=Appointment
)
def cancel(
    appointment_id: str,
    patient=Depends(current_patient),
    con=DB
):
    return svc.change(con, appointment_id, patient["id"])


# Reschedule an appointment
@router.patch(
    "/appointments/{appointment_id}/reschedule",
    response_model=Appointment
)
def reschedule(
    appointment_id: str,
    slot: Slot,
    patient=Depends(current_patient),
    con=DB
):
    return svc.change(
        con,
        appointment_id,
        patient["id"],
        slot
    )
