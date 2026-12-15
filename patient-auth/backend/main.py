
import os
import sqlite3
import hashlib
import secrets
import smtplib
import logging

from email.message import EmailMessage
from datetime import datetime, timedelta, timezone, date, time
from pathlib import Path

from dotenv import load_dotenv
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
import jwt
from openpyxl import load_workbook

from fastapi import (
    FastAPI,
    HTTPException,
    Depends,
    BackgroundTasks
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel


# ---------------- CONFIGURATION ----------------

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

DB_PATH = BASE_DIR / "patients.db"
PROJECT_ROOT = BASE_DIR.parent.parent

DATASET_PATH = (
    PROJECT_ROOT
    / "database"
    / "data"
    / "synthetic_hospital_appointments_5000_updated_v5.xlsx"
)
PATIENT_DATASET_PATH = BASE_DIR / "data" / "patient_details.xlsx"

JWT_SECRET = os.getenv(
    "JWT_SECRET",
    "local-demo-secret-change-before-sharing"
)
JWT_ALGORITHM = "HS256"

GOOGLE_CLIENT_ID = (
    "725974232257-45cabmiva19tfb0t51nfuuu83q3ht5gs.apps.googleusercontent.com"
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

security = HTTPBearer(auto_error=False)

app = FastAPI(
    title="CareConnect Patient API",
    version="1.3.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- REQUEST MODELS ----------------

class LoginRequest(BaseModel):
    identifier: str
    password: str


class GoogleLoginRequest(BaseModel):
    credential: str


class RegisterRequest(BaseModel):
    name: str
    email: str
    phone: str
    date_of_birth: str
    password: str


# ---------------- EMAIL SERVICE ----------------

def send_welcome_email(
    name: str,
    email: str,
    patient_id: str
):
    """
    Send welcome email after successful registration.
    Email failure does not affect patient registration.
    """

    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "465"))
    smtp_username = os.getenv("SMTP_USERNAME", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    email_from = (os.getenv("EMAIL_FROM") or smtp_username).strip()

    if not all([
        smtp_host,
        smtp_username,
        smtp_password,
        email_from
    ]):
        logger.warning(
            "Welcome email not sent: SMTP settings are incomplete."
        )
        return

    message = EmailMessage()

    message["Subject"] = "Welcome to CareConnect!"
    message["From"] = email_from
    message["To"] = email

    message.set_content(
        f"""
Hello {name},

Welcome to CareConnect!

Your patient account has been successfully created.

Your Patient ID: {patient_id}

You can now log in to your CareConnect account.

Thank you for choosing CareConnect.

Regards,
CareConnect Hospital Team
"""
    )

    try:
        # Gmail SSL submission: use SMTP_PORT=465 in the .env file.
        with smtplib.SMTP_SSL(
            smtp_host,
            smtp_port,
            timeout=30
        ) as server:

            server.login(
                smtp_username,
                smtp_password
            )

            server.send_message(message)

        logger.info(
            "Welcome email sent successfully to %s",
            email
        )

    except Exception:
        # Email failure must not undo a successful patient registration.
        logger.exception(
            "Welcome email could not be sent to %s",
            email
        )


# ---------------- DATABASE ----------------

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                patient_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                phone TEXT,
                password_hash TEXT NOT NULL
            )
        """)

        exists = con.execute(
            "SELECT 1 FROM patients WHERE email=?",
            ("demo@hospital.com",)
        ).fetchone()

        if not exists:
            con.execute(
                """
                INSERT INTO patients
                (patient_id, name, email, phone, password_hash)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    "PAT1001",
                    "Aarav Sharma",
                    "demo@hospital.com",
                    "9876543210",
                    hash_password("Demo@123"),
                )
            )


# ---------------- PASSWORD SECURITY ----------------

def hash_password(password: str, salt: bytes | None = None):
    salt = salt or secrets.token_bytes(16)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt,
        310000
    )

    return salt.hex() + ":" + digest.hex()


def verify_password(password: str, stored: str):
    try:
        salt_hex, digest_hex = stored.split(":", 1)

        actual = hash_password(
            password,
            bytes.fromhex(salt_hex)
        ).split(":", 1)[1]

        return secrets.compare_digest(actual, digest_hex)

    except Exception:
        return False


# ---------------- DATA NORMALIZATION ----------------

def normalise_phone(value):
    if value is None:
        return ""

    return "".join(
        ch for ch in str(value)
        if ch.isdigit()
    )


def excel_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, time):
        return value.strftime("%I:%M %p")

    return value


# ---------------- PATIENT MASTER DATASET ----------------

def find_patient_in_master_dataset(
    email: str,
    phone: str,
    dob_text: str
):
    """
    Verify an existing patient using email, phone and DOB.
    The Excel master dataset is read-only.
    """

    if not PATIENT_DATASET_PATH.exists():
        return None

    try:
        requested_dob = datetime.strptime(
            dob_text,
            "%Y-%m-%d"
        ).date()

        workbook = load_workbook(
            PATIENT_DATASET_PATH,
            read_only=True,
            data_only=True
        )

        try:
            sheet = (
                workbook["Patient_Details"]
                if "Patient_Details" in workbook.sheetnames
                else workbook.active
            )

            rows = sheet.iter_rows(values_only=True)
            headers = next(rows, None)

            if not headers:
                raise HTTPException(
                    status_code=500,
                    detail="Patient master dataset is empty."
                )

            headers = [
                str(h).strip() if h is not None else ""
                for h in headers
            ]

            required = {
                "patient_id",
                "full_name",
                "date_of_birth",
                "email",
                "phone"
            }

            missing = sorted(required - set(headers))

            if missing:
                raise HTTPException(
                    status_code=500,
                    detail=(
                        "Patient master dataset is missing required "
                        f"columns: {', '.join(missing)}"
                    )
                )

            indexes = {
                name: headers.index(name)
                for name in required
            }

            normalized_email = email.strip().lower()
            normalized_phone = normalise_phone(phone)

            for row in rows:
                row_email = str(
                    row[indexes["email"]] or ""
                ).strip().lower()

                row_phone = normalise_phone(
                    row[indexes["phone"]]
                )

                raw_dob = row[indexes["date_of_birth"]]

                if isinstance(raw_dob, datetime):
                    row_dob = raw_dob.date()

                elif isinstance(raw_dob, date):
                    row_dob = raw_dob

                else:
                    try:
                        row_dob = datetime.strptime(
                            str(raw_dob).strip()[:10],
                            "%Y-%m-%d"
                        ).date()

                    except ValueError:
                        continue

                if (
                    row_email == normalized_email
                    and row_phone == normalized_phone
                    and row_dob == requested_dob
                ):
                    return {
                        "patient_id": str(
                            row[indexes["patient_id"]]
                        ).strip(),

                        "name": str(
                            row[indexes["full_name"]]
                        ).strip(),

                        "email": normalized_email,
                        "phone": normalized_phone
                    }

        finally:
            workbook.close()

        return None

    except HTTPException:
        raise

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Date of birth must be in YYYY-MM-DD format."
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Could not read patient master dataset: "
                f"{type(exc).__name__}"
            )
        )


# ---------------- NEW PATIENT ID GENERATION ----------------

def generate_patient_id(con):
    """
    Generate the next numeric Patient ID.
    Checks both the master Excel file and SQLite database.
    """

    used_ids = set()

    if PATIENT_DATASET_PATH.exists():
        workbook = load_workbook(
            PATIENT_DATASET_PATH,
            read_only=True,
            data_only=True
        )

        try:
            sheet = (
                workbook["Patient_Details"]
                if "Patient_Details" in workbook.sheetnames
                else workbook.active
            )

            rows = sheet.iter_rows(values_only=True)
            headers = next(rows, None)

            if headers:
                headers = [
                    str(h).strip() if h is not None else ""
                    for h in headers
                ]

                if "patient_id" in headers:
                    index = headers.index("patient_id")

                    for row in rows:
                        if index < len(row) and row[index]:
                            used_ids.add(
                                str(row[index]).strip()
                            )

        finally:
            workbook.close()

    database_ids = con.execute(
        "SELECT patient_id FROM patients"
    ).fetchall()

    for row in database_ids:
        used_ids.add(row["patient_id"])

    highest_number = 1000

    for used_id in used_ids:
        if used_id.startswith("PAT"):
            suffix = used_id[3:]

            if suffix.isdigit():
                highest_number = max(
                    highest_number,
                    int(suffix)
                )

    new_id = f"PAT{highest_number + 1}"

    while new_id in used_ids:
        highest_number += 1
        new_id = f"PAT{highest_number + 1}"

    return new_id


# ---------------- APPOINTMENT DATASET ----------------

def load_appointments_for_phone(phone: str):
    """
    Read-only appointment lookup.
    Never edits the shared Excel workbook.
    """

    if not DATASET_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail=(
                "Appointment dataset not found. "
                "Expected database/data/synthetic_hospital_appointments_5000_updated_v5.xlsx"
            )
        )

    try:
        workbook = load_workbook(
            DATASET_PATH,
            read_only=True,
            data_only=True
        )

        try:
            sheet = (
                workbook["Appointments"]
                if "Appointments" in workbook.sheetnames
                else workbook.active
            )

            rows = sheet.iter_rows(values_only=True)
            headers = next(rows, None)

            if not headers:
                raise HTTPException(
                    status_code=500,
                    detail="Appointment dataset is empty."
                )

            headers = [
                str(h).strip() if h is not None else ""
                for h in headers
            ]

            required = {
                "appointment_id",
                "patient_full_name",
                "contact_number_synthetic",
                "speciality",
                "branch_name",
                "doctor_id",
                "doctor_name",
                "booking_date",
                "appointment_date",
                "appointment_time",
                "appointment_status",
            }

            missing = sorted(required - set(headers))

            if missing:
                raise HTTPException(
                    status_code=500,
                    detail=(
                        "Appointment dataset is missing required "
                        f"columns: {', '.join(missing)}"
                    )
                )

            phone_index = headers.index(
                "contact_number_synthetic"
            )

            matches = []

            for row in rows:
                row_phone = (
                    row[phone_index]
                    if phone_index < len(row)
                    else None
                )

                if normalise_phone(row_phone) == normalise_phone(phone):
                    item = {
                        headers[i]: (
                            excel_value(row[i])
                            if i < len(row)
                            else None
                        )
                        for i in range(len(headers))
                        if headers[i]
                    }

                    matches.append(item)

            return matches

        finally:
            workbook.close()

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Could not read appointment dataset: "
                f"{type(exc).__name__}"
            )
        )


# ---------------- PATIENT REGISTRATION ----------------

@app.post("/api/register")
def register(
    payload: RegisterRequest,
    background_tasks: BackgroundTasks
):

    name = payload.name.strip()
    email = payload.email.strip().lower()
    phone = normalise_phone(payload.phone)
    password = payload.password

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Enter your full name."
        )

    if not email or "@" not in email:
        raise HTTPException(
            status_code=400,
            detail="Enter a valid email address."
        )

    if len(phone) < 10:
        raise HTTPException(
            status_code=400,
            detail="Enter a valid phone number."
        )

    if len(password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 8 characters."
        )

    try:
        datetime.strptime(
            payload.date_of_birth,
            "%Y-%m-%d"
        )

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Date of birth must be in YYYY-MM-DD format."
        )

    master_patient = find_patient_in_master_dataset(
        email,
        phone,
        payload.date_of_birth
    )

    with db() as con:

        existing = con.execute(
            "SELECT patient_id FROM patients WHERE lower(email)=?",
            (email,)
        ).fetchone()

        if existing:
            raise HTTPException(
                status_code=409,
                detail=(
                    "An account already exists for this email. "
                    "Please log in instead."
                )
            )

        if master_patient:

            patient_id = master_patient["patient_id"]
            final_name = master_patient["name"]
            final_email = master_patient["email"]
            final_phone = master_patient["phone"]

            id_taken = con.execute(
                "SELECT email FROM patients WHERE patient_id=?",
                (patient_id,)
            ).fetchone()

            if id_taken:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "This patient record is already linked "
                        "to an account. Please log in instead."
                    )
                )

        else:

            patient_id = generate_patient_id(con)
            final_name = name
            final_email = email
            final_phone = phone

        try:
            con.execute(
                """
                INSERT INTO patients
                (patient_id, name, email, phone, password_hash)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    patient_id,
                    final_name,
                    final_email,
                    final_phone,
                    hash_password(password)
                )
            )

        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=409,
                detail=(
                    "An account with these details already exists. "
                    "Please log in or contact support."
                )
            )

    # Database transaction has committed successfully.
    # Send email in the background.
    background_tasks.add_task(
        send_welcome_email,
        final_name,
        final_email,
        patient_id
    )

    return {
        "message": "Registration successful. You can now log in.",
        "patient_id": patient_id,
        "name": final_name,
        "email": final_email
    }


# ---------------- STARTUP ----------------

@app.on_event("startup")
def startup():
    init_db()


# ---------------- ROOT ----------------

@app.get("/")
def root():
    return {
        "status": "ok",
        "message": "CareConnect Patient API is running"
    }


# ---------------- DATASET STATUS ----------------

@app.get("/api/dataset/status")
def dataset_status():

    if not DATASET_PATH.exists():
        return {
            "connected": False,
            "message": "appointments.xlsx not found"
        }

    try:
        workbook = load_workbook(
            DATASET_PATH,
            read_only=True,
            data_only=True
        )

        try:
            sheet = (
                workbook["Appointments"]
                if "Appointments" in workbook.sheetnames
                else workbook.active
            )

            count = max(sheet.max_row - 1, 0)

            return {
                "connected": True,
                "appointment_records": count
            }

        finally:
            workbook.close()

    except Exception:
        return {
            "connected": False,
            "message": "Dataset exists but could not be read"
        }


# ---------------- NORMAL LOGIN ----------------

@app.post("/api/login")
def login(payload: LoginRequest):

    identifier = payload.identifier.strip()

    with db() as con:
        patient = con.execute(
            """
            SELECT * FROM patients
            WHERE lower(email)=lower(?)
            OR upper(patient_id)=upper(?)
            """,
            (identifier, identifier)
        ).fetchone()

    if not patient or not verify_password(
        payload.password,
        patient["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect Patient ID/email or password"
        )

    token = jwt.encode(
        {
            "sub": patient["patient_id"],
            "exp": datetime.now(timezone.utc) + timedelta(hours=8)
        },
        JWT_SECRET,
        algorithm=JWT_ALGORITHM
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "patient": {
            "patient_id": patient["patient_id"],
            "name": patient["name"],
            "email": patient["email"],
            "phone": patient["phone"]
        }
    }


# ---------------- GOOGLE LOGIN ----------------

@app.post("/api/google-login")
def google_login(payload: GoogleLoginRequest):

    try:
        google_user = id_token.verify_oauth2_token(
            payload.credential,
            google_requests.Request(),
            GOOGLE_CLIENT_ID
        )

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid Google authentication token."
        )

    email = google_user.get(
        "email", ""
    ).strip().lower()

    name = google_user.get(
        "name", "Google Patient"
    )

    email_verified = google_user.get(
        "email_verified", False
    )

    if not email or not email_verified:
        raise HTTPException(
            status_code=401,
            detail="Google email is not verified."
        )

    with db() as con:

        patient = con.execute(
            "SELECT * FROM patients WHERE lower(email)=?",
            (email,)
        ).fetchone()

        if not patient:

            patient_id = generate_patient_id(con)

            random_password_hash = hash_password(
                secrets.token_urlsafe(32)
            )

            con.execute(
                """
                INSERT INTO patients
                (patient_id, name, email, phone, password_hash)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    patient_id,
                    name,
                    email,
                    None,
                    random_password_hash
                )
            )

            patient = con.execute(
                "SELECT * FROM patients WHERE patient_id=?",
                (patient_id,)
            ).fetchone()

    token = jwt.encode(
        {
            "sub": patient["patient_id"],
            "exp": datetime.now(timezone.utc) + timedelta(hours=8)
        },
        JWT_SECRET,
        algorithm=JWT_ALGORITHM
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "patient": {
            "patient_id": patient["patient_id"],
            "name": patient["name"],
            "email": patient["email"],
            "phone": patient["phone"]
        }
    }


# ---------------- AUTHENTICATION ----------------

def get_current_patient(
    credentials: HTTPAuthorizationCredentials | None = Depends(security)
):

    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated"
        )

    try:
        data = jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM]
        )

    except jwt.PyJWTError:
        raise HTTPException(
            status_code=401,
            detail="Session expired. Please log in again."
        )

    with db() as con:
        patient = con.execute(
            """
            SELECT patient_id, name, email, phone
            FROM patients
            WHERE patient_id=?
            """,
            (data.get("sub"),)
        ).fetchone()

    if not patient:
        raise HTTPException(
            status_code=404,
            detail="Patient not found"
        )

    return dict(patient)


# ---------------- CURRENT PATIENT PROFILE ----------------

@app.get("/api/me")
def me(patient=Depends(get_current_patient)):
    return patient


# ---------------- PATIENT APPOINTMENTS ----------------

@app.get("/api/appointments/me")
def my_appointments(patient=Depends(get_current_patient)):

    if not patient.get("phone"):
        return {
            "patient_id": patient["patient_id"],
            "count": 0,
            "appointments": [],
            "message": "No phone number is linked to this patient profile."
        }

    appointments = load_appointments_for_phone(
        patient["phone"]
    )

    appointments.sort(
        key=lambda x: str(
            x.get("appointment_date") or ""
        ),
        reverse=True
    )

    return {
        "patient_id": patient["patient_id"],
        "count": len(appointments),
        "appointments": appointments,
        "message": (
            "Appointments matched by exact synthetic contact number."
            if appointments
            else (
                "No matching appointments found for this demo profile. "
                "The shared dataset has no patient ID or email, "
                "so records are not linked by name alone."
            )
        )
    }

