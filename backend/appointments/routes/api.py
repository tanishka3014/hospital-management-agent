
import os
import sqlite3
import logging

from pathlib import Path
from datetime import date

import jwt

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    BackgroundTasks
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from ..models.db import connect

from ..schemas.appointment import (
    Appointment,
    BookingRequest,
    Doctor,
    Slot
)

from ..services import booking as svc

from ..services.email_service import (
    send_appointment_confirmation
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api",
    tags=["appointments"]
)

bearer_scheme = HTTPBearer()


# -----------------------------------------
# DATABASE CONNECTION
# -----------------------------------------

def db():
    with connect() as con:
        yield con


# The function-scoped dependency exits and commits
# before FastAPI sends the response and runs background tasks.
DB = Depends(db, scope="function")


# -----------------------------------------
# PATIENT AUTHENTICATION
# -----------------------------------------

def current_patient(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)
):

    token = credentials.credentials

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

        raise HTTPException(
            status_code=401,
            detail="Session expired. Please login again."
        )

    except jwt.InvalidTokenError:

        raise HTTPException(
            status_code=401,
            detail="Invalid patient login token"
        )

    patient_id = payload.get("sub")

    if not patient_id:

        raise HTTPException(
            status_code=401,
            detail="Invalid patient identity"
        )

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
                SELECT patient_id, name, email
                FROM patients
                WHERE patient_id = ?
                """,
                (patient_id,)
            ).fetchone()

    except sqlite3.Error:

        logger.exception("Patient database lookup failed")

        raise HTTPException(
            status_code=503,
            detail="Patient database unavailable"
        )

    if not patient:

        raise HTTPException(
            status_code=401,
            detail="Patient account not found"
        )

    return {
        "id": patient["patient_id"],
        "name": patient["name"],
        "email": patient["email"]
    }


# -----------------------------------------
# BRANCHES
# -----------------------------------------

@router.get("/branches")
def branches(con=DB):

    return con.execute(
        """
        SELECT *
        FROM branches
        ORDER BY branch_id
        """
    ).fetchall()


# -----------------------------------------
# SPECIALITIES
# -----------------------------------------

@router.get("/specialities")
def specialities(
    branch_id: str | None = None,
    con=DB
):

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


# -----------------------------------------
# DOCTORS
# -----------------------------------------

@router.get(
    "/doctors",
    response_model=list[Doctor]
)
def doctors(
    branch_id: str | None = None,
    speciality: str | None = None,
    con=DB
):

    if branch_id and not con.execute(
        """
        SELECT 1
        FROM branches
        WHERE branch_id=%s
        """,
        [branch_id]
    ).fetchone():

        raise HTTPException(
            status_code=404,
            detail="Branch not found"
        )

    return con.execute(
        svc.DOCTORS + """
        WHERE d.profile_status='Active'
        AND (%s::text IS NULL OR d.branch_id=%s)
        AND (%s::text IS NULL OR d.speciality=%s)
        ORDER BY d.full_name
        """,
        [
            branch_id,
            branch_id,
            speciality,
            speciality
        ]
    ).fetchall()


# -----------------------------------------
# PARTICULAR DOCTOR
# -----------------------------------------

@router.get(
    "/doctors/{doctor_id}",
    response_model=Doctor
)
def doctor(
    doctor_id: str,
    con=DB
):

    return svc.doctor(con, doctor_id)


# -----------------------------------------
# DOCTOR WEEKLY SCHEDULE
# -----------------------------------------

@router.get("/doctors/{doctor_id}/schedule")
def schedule(
    doctor_id: str,
    con=DB
):

    svc.doctor(con, doctor_id)

    return con.execute(
        """
        SELECT
            weekday,
            start_time,
            end_time,
            slot_minutes,
            is_sample
        FROM doctor_schedules
        WHERE doctor_id=%s
        ORDER BY weekday, start_time
        """,
        [doctor_id]
    ).fetchall()


# -----------------------------------------
# AVAILABLE DATES
# -----------------------------------------

@router.get("/doctors/{doctor_id}/available-dates")
def dates(
    doctor_id: str,
    con=DB
):

    svc.doctor(con, doctor_id)

    return svc.available_dates(
        con,
        doctor_id
    )


# -----------------------------------------
# AVAILABLE TIME SLOTS
# -----------------------------------------

@router.get("/doctors/{doctor_id}/slots")
def slots(
    doctor_id: str,
    day: date,
    con=DB
):

    svc.doctor(con, doctor_id)

    return svc.slots(
        con,
        doctor_id,
        day
    )


# -----------------------------------------
# CREATE APPOINTMENT
# -----------------------------------------

@router.post(
    "/appointments",
    response_model=Appointment,
    status_code=201
)
def create(
    req: BookingRequest,
    background_tasks: BackgroundTasks,
    patient=Depends(current_patient),
    con=DB
):

    # Step 1: Check availability and save appointment.
    # If unavailable, svc.book raises HTTPException.
    # No email task is scheduled in that case.

    appointment = svc.book(
        con,
        req,
        patient
    )

    # Step 2: Schedule email delivery.
    # FastAPI runs this after the response and
    # function-scoped database dependency cleanup.

    background_tasks.add_task(
        send_appointment_confirmation,
        appointment,
        patient
    )

    # Step 3: Return booking confirmation.

    return appointment


# -----------------------------------------
# PATIENT'S APPOINTMENTS
# -----------------------------------------

@router.get(
    "/appointments",
    response_model=list[Appointment]
)
def mine(
    patient=Depends(current_patient),
    con=DB
):

    rows = con.execute(
        svc.APPTS + """
        WHERE a.patient_id=%s
        ORDER BY a.appointment_date, a.appointment_time
        """,
        [patient["id"]]
    )

    return [
        svc.view(r)
        for r in rows
    ]


# -----------------------------------------
# PARTICULAR APPOINTMENT
# -----------------------------------------

@router.get(
    "/appointments/{appointment_id}",
    response_model=Appointment
)
def one(
    appointment_id: str,
    patient=Depends(current_patient),
    con=DB
):

    return svc.get(
        con,
        appointment_id,
        patient["id"]
    )


# -----------------------------------------
# CANCEL APPOINTMENT
# -----------------------------------------

@router.patch(
    "/appointments/{appointment_id}/cancel",
    response_model=Appointment
)
def cancel(
    appointment_id: str,
    patient=Depends(current_patient),
    con=DB
):

    return svc.change(
        con,
        appointment_id,
        patient["id"]
    )


# -----------------------------------------
# RESCHEDULE APPOINTMENT
# -----------------------------------------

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
