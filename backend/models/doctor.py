
from sqlalchemy import Column, Integer, String, Numeric
from backend.database import Base


class Doctor(Base):
    __tablename__ = "doctors"

    doctor_id = Column(String(20), primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    speciality = Column(String(100), nullable=False)
    qualification = Column(String(200), nullable=False)
    experience_years = Column(Integer, nullable=False)
    consultation_fee = Column(Numeric(10, 2), nullable=False)
    branch = Column(String(100), nullable=False)
    profile_status = Column(String(30), nullable=False)
    data_type = Column(String(30), nullable=False)
