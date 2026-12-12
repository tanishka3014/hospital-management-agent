
import pandas as pd

from sqlalchemy import select
from backend.database import SessionLocal
from backend.models.doctor import Doctor

# Excel file location
EXCEL_FILE = "datasets/synthetic_doctors_unique_names_4_branches.xlsx"

# Read the Doctors sheet
df = pd.read_excel(EXCEL_FILE, sheet_name="Doctors")

db = SessionLocal()

try:
    imported = 0
    skipped = 0

    for _, row in df.iterrows():
        doctor_id = str(row["doctor_id"]).strip()

        # Avoid duplicate doctor records
        existing = db.execute(
            select(Doctor).where(Doctor.doctor_id == doctor_id)
        ).scalar_one_or_none()

        if existing:
            skipped += 1
            continue

        doctor = Doctor(
            doctor_id=doctor_id,
            full_name=row["doctor_full_name"],
            speciality=row["speciality"],
            qualification=row["qualification"],
            experience_years=int(row["experience_years"]),
            consultation_fee=float(row["consultation_fee_inr"]),
            branch=row["branch"],
            profile_status=row["profile_status"],
            data_type=row["data_type"],
        )

        db.add(doctor)
        imported += 1

    db.commit()

    print("Doctor import completed!")
    print("New records imported:", imported)
    print("Duplicate records skipped:", skipped)
    print("Total Excel records:", len(df))

except Exception:
    db.rollback()
    raise

finally:
    db.close()
