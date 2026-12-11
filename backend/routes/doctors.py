
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.doctor import Doctor

router = APIRouter(
    prefix="/doctors",
    tags=["Doctors"]
)


@router.get("/")
def get_doctors(
    speciality: str = None,
    branch: str = None,
    search: str = None,
    db: Session = Depends(get_db)
):
    query = db.query(Doctor)

    if speciality:
        query = query.filter(Doctor.speciality.ilike(f"%{speciality}%"))

    if branch:
        query = query.filter(Doctor.branch.ilike(f"%{branch}%"))

    if search:
        query = query.filter(Doctor.full_name.ilike(f"%{search}%"))

    return query.order_by(Doctor.full_name).all()


@router.get("/{doctor_id}")
def get_doctor(doctor_id: str, db: Session = Depends(get_db)):
    doctor = db.query(Doctor).filter(
        Doctor.doctor_id == doctor_id
    ).first()

    if not doctor:
        raise HTTPException(
            status_code=404,
            detail="Doctor not found"
        )

    return doctor
