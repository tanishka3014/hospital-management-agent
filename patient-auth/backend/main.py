import os
import sqlite3
import hashlib
import secrets
from datetime import datetime, timedelta, timezone, date, time
from pathlib import Path
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
import jwt
from openpyxl import load_workbook
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "patients.db"
DATASET_PATH = BASE_DIR / "data" / "appointments.xlsx"
PATIENT_DATASET_PATH = BASE_DIR / "data" / "patient_details.xlsx"

JWT_SECRET = os.getenv("JWT_SECRET", "local-demo-secret-change-before-sharing")
JWT_ALGORITHM = "HS256"
GOOGLE_CLIENT_ID = "538804956464-tpgajr2mhv05jjfb0hrntsvklt95b8lv.apps.googleusercontent.com"
security = HTTPBearer(auto_error=False)

app = FastAPI(title="CareConnect Patient API", version="1.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class LoginRequest(BaseModel):
    identifier: str
    password: str
class GoogleLoginRequest(BaseModel):
    credential: str
class RegisterRequest(BaseModel):
    email: str
    phone: str
    date_of_birth: str
    password: str

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def hash_password(password: str, salt: bytes | None = None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000)
    return salt.hex() + ":" + digest.hex()

def verify_password(password: str, stored: str):
    try:
        salt_hex, digest_hex = stored.split(":", 1)
        actual = hash_password(password, bytes.fromhex(salt_hex)).split(":", 1)[1]
        return secrets.compare_digest(actual, digest_hex)
    except Exception:
        return False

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
                "INSERT INTO patients VALUES (?, ?, ?, ?, ?)",
                (
                    "PAT1001",
                    "Aarav Sharma",
                    "demo@hospital.com",
                    "9876543210",
                    hash_password("Demo@123"),
                ),
            )

def normalise_phone(value):
    if value is None:
        return ""
    return "".join(ch for ch in str(value) if ch.isdigit())

def excel_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, time):
        return value.strftime("%I:%M %p")
    return value

def load_appointments_for_phone(phone: str):
    """Read-only lookup. Never edits the team's shared Excel workbook."""
    if not DATASET_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail="Appointment dataset not found. Expected backend/data/appointments.xlsx",
        )

    try:
        workbook = load_workbook(DATASET_PATH, read_only=True, data_only=True)
        sheet = workbook["Appointments"] if "Appointments" in workbook.sheetnames else workbook.active

        rows = sheet.iter_rows(values_only=True)
        headers = next(rows, None)
        if not headers:
            raise HTTPException(status_code=500, detail="Appointment dataset is empty.")

        headers = [str(h).strip() if h is not None else "" for h in headers]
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
                detail=f"Appointment dataset is missing required columns: {', '.join(missing)}",
            )

        phone_index = headers.index("contact_number_synthetic")
        matches = []
        for row in rows:
            row_phone = row[phone_index] if phone_index < len(row) else None
            if normalise_phone(row_phone) == normalise_phone(phone):
                item = {
                    headers[i]: excel_value(row[i]) if i < len(row) else None
                    for i in range(len(headers))
                    if headers[i]
                }
                matches.append(item)

        workbook.close()
        return matches
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read appointment dataset: {type(exc).__name__}",
        )


def find_patient_in_master_dataset(email: str, phone: str, dob_text: str):
    """Match a registering user to the imported patient master dataset."""
    if not PATIENT_DATASET_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail="Patient master dataset not found. Expected backend/data/patient_details.xlsx",
        )
    try:
        requested_dob = datetime.strptime(dob_text, "%Y-%m-%d").date()
        workbook = load_workbook(PATIENT_DATASET_PATH, read_only=True, data_only=True)
        sheet = workbook["Patient_Details"] if "Patient_Details" in workbook.sheetnames else workbook.active
        rows = sheet.iter_rows(values_only=True)
        headers = next(rows, None)
        if not headers:
            workbook.close()
            raise HTTPException(status_code=500, detail="Patient master dataset is empty.")
        headers = [str(h).strip() if h is not None else "" for h in headers]
        required = {"patient_id", "full_name", "date_of_birth", "email", "phone"}
        missing = sorted(required - set(headers))
        if missing:
            workbook.close()
            raise HTTPException(
                status_code=500,
                detail=f"Patient master dataset is missing required columns: {', '.join(missing)}",
            )
        indexes = {name: headers.index(name) for name in required}
        normalized_email = email.strip().lower()
        normalized_phone = normalise_phone(phone)
        match = None
        for row in rows:
            row_email = str(row[indexes["email"]] or "").strip().lower()
            row_phone = normalise_phone(row[indexes["phone"]])
            raw_dob = row[indexes["date_of_birth"]]
            if isinstance(raw_dob, datetime):
                row_dob = raw_dob.date()
            elif isinstance(raw_dob, date):
                row_dob = raw_dob
            else:
                try:
                    row_dob = datetime.strptime(str(raw_dob).strip()[:10], "%Y-%m-%d").date()
                except ValueError:
                    continue
            if row_email == normalized_email and row_phone == normalized_phone and row_dob == requested_dob:
                match = {
                    "patient_id": str(row[indexes["patient_id"]]).strip(),
                    "name": str(row[indexes["full_name"]]).strip(),
                    "email": normalized_email,
                    "phone": normalized_phone,
                }
                break
        workbook.close()
        return match
    except HTTPException:
        raise
    except ValueError:
        raise HTTPException(status_code=400, detail="Date of birth must be in YYYY-MM-DD format.")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not read patient master dataset: {type(exc).__name__}")

@app.post("/api/register")
def register(payload: RegisterRequest):
    email = payload.email.strip().lower()
    phone = normalise_phone(payload.phone)
    password = payload.password

    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    if len(phone) < 10:
        raise HTTPException(status_code=400, detail="Enter the phone number registered in the patient record.")
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must contain at least 8 characters.")

    master_patient = find_patient_in_master_dataset(email, phone, payload.date_of_birth)
    if not master_patient:
        raise HTTPException(
            status_code=404,
            detail="We couldn't verify these details against the patient records. Check your email, phone number and date of birth.",
        )

    with db() as con:
        existing = con.execute(
            "SELECT patient_id FROM patients WHERE lower(email)=?",
            (email,),
        ).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="An account already exists for this email. Please log in instead.")
        id_taken = con.execute(
            "SELECT email FROM patients WHERE patient_id=?",
            (master_patient["patient_id"],),
        ).fetchone()
        if id_taken:
            raise HTTPException(status_code=409, detail="This patient record is already linked to an account. Please contact support.")
        con.execute(
            "INSERT INTO patients (patient_id, name, email, phone, password_hash) VALUES (?, ?, ?, ?, ?)",
            (
                master_patient["patient_id"],
                master_patient["name"],
                master_patient["email"],
                master_patient["phone"],
                hash_password(password),
            ),
        )

    return {
        "message": "Registration successful. You can now log in.",
        "patient_id": master_patient["patient_id"],
        "name": master_patient["name"],
        "email": master_patient["email"],
    }

@app.on_event("startup")
def startup():
    init_db()

@app.get("/")
def root():
    return {"status": "ok", "message": "CareConnect Patient API is running"}

@app.get("/api/dataset/status")
def dataset_status():
    if not DATASET_PATH.exists():
        return {"connected": False, "message": "appointments.xlsx not found"}
    try:
        workbook = load_workbook(DATASET_PATH, read_only=True, data_only=True)
        sheet = workbook["Appointments"] if "Appointments" in workbook.sheetnames else workbook.active
        count = max(sheet.max_row - 1, 0)
        workbook.close()
        return {"connected": True, "appointment_records": count}
    except Exception:
        return {"connected": False, "message": "Dataset exists but could not be read"}

@app.post("/api/login")
def login(payload: LoginRequest):
    identifier = payload.identifier.strip()
    with db() as con:
        patient = con.execute(
            "SELECT * FROM patients WHERE lower(email)=lower(?) OR upper(patient_id)=upper(?)",
            (identifier, identifier),
        ).fetchone()

    if not patient or not verify_password(payload.password, patient["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect Patient ID/email or password")

    token = jwt.encode(
        {
            "sub": patient["patient_id"],
            "exp": datetime.now(timezone.utc) + timedelta(hours=8),
        },
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "patient": {
            "patient_id": patient["patient_id"],
            "name": patient["name"],
            "email": patient["email"],
            "phone": patient["phone"],
        },
    }
@app.post("/api/google-login")
def google_login(payload: GoogleLoginRequest):

    # Verify Google ID token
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

    email = google_user.get("email", "").strip().lower()
    name = google_user.get("name", "Google Patient")
    email_verified = google_user.get("email_verified", False)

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

        # First-time Google login: create a basic patient profile
        if not patient:
            patient_id = "PAT" + secrets.token_hex(4).upper()

            # Random password hash: Google users do not use password login
            random_password_hash = hash_password(secrets.token_urlsafe(32))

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

    # Issue the same JWT used by normal login
    token = jwt.encode(
        {
            "sub": patient["patient_id"],
            "exp": datetime.now(timezone.utc) + timedelta(hours=8),
        },
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "patient": {
            "patient_id": patient["patient_id"],
            "name": patient["name"],
            "email": patient["email"],
            "phone": patient["phone"],
        },
    }
def get_current_patient(credentials: HTTPAuthorizationCredentials | None = Depends(security)):
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        data = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")

    with db() as con:
        patient = con.execute(
            "SELECT patient_id, name, email, phone FROM patients WHERE patient_id=?",
            (data.get("sub"),),
        ).fetchone()

    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return dict(patient)

@app.get("/api/me")
def me(patient=Depends(get_current_patient)):
    return patient

@app.get("/api/appointments/me")
def my_appointments(patient=Depends(get_current_patient)):
    if not patient.get("phone"):
        return {
            "patient_id": patient["patient_id"],
            "count": 0,
            "appointments": [],
            "message": "No phone number is linked to this patient profile.",
        }

    appointments = load_appointments_for_phone(patient["phone"])
    appointments.sort(
        key=lambda x: str(x.get("appointment_date") or ""),
        reverse=True,
    )
    return {
        "patient_id": patient["patient_id"],
        "count": len(appointments),
        "appointments": appointments,
        "message": (
            "Appointments matched by exact synthetic contact number."
            if appointments
            else "No matching appointments found for this demo profile. The shared dataset has no patient ID or email, so records are not linked by name alone."
        ),
    }
