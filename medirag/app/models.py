from sqlalchemy import String, Integer, Date, DateTime, Time, Numeric, Text, Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from pgvector.sqlalchemy import Vector
from datetime import datetime
from app.db import Base

class Branch(Base):
    __tablename__="branches"
    branch_id: Mapped[str]=mapped_column(String(20), primary_key=True)
    branch_name: Mapped[str]=mapped_column(String(100), unique=True, nullable=False)
    city: Mapped[str]=mapped_column(String(50), default="Nagpur")

class User(Base):
    __tablename__="users"
    user_id: Mapped[int]=mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str]=mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str|None]=mapped_column(String(255), nullable=True)
    full_name: Mapped[str]=mapped_column(String(150), default="")
    role: Mapped[str]=mapped_column(String(30), default="patient")
    branch_id: Mapped[str|None]=mapped_column(ForeignKey("branches.branch_id"), nullable=True)
    google_sub: Mapped[str|None]=mapped_column(String(255), unique=True, nullable=True)
    is_active: Mapped[bool]=mapped_column(Boolean, default=True)

class Patient(Base):
    __tablename__="patients"
    patient_id: Mapped[str]=mapped_column(String(30), primary_key=True)
    full_name: Mapped[str]=mapped_column(String(150), nullable=False)
    date_of_birth: Mapped[Date|None]=mapped_column(Date)
    gender: Mapped[str|None]=mapped_column(String(30))
    email: Mapped[str|None]=mapped_column(String(255), index=True)
    phone: Mapped[str|None]=mapped_column(String(20), unique=True, index=True)
    address: Mapped[str|None]=mapped_column(Text)
    blood_group: Mapped[str|None]=mapped_column(String(10))
    emergency_contact: Mapped[str|None]=mapped_column(String(20))
    created_at: Mapped[datetime|None]=mapped_column(DateTime)

class Doctor(Base):
    __tablename__="doctors"
    doctor_id: Mapped[str]=mapped_column(String(30), primary_key=True)
    full_name: Mapped[str]=mapped_column(String(150), nullable=False)
    speciality: Mapped[str|None]=mapped_column(String(100))
    qualification: Mapped[str|None]=mapped_column(Text)
    experience_years: Mapped[int|None]=mapped_column(Integer)
    consultation_fee_inr: Mapped[float|None]=mapped_column(Numeric(10,2))
    branch_id: Mapped[str]=mapped_column(ForeignKey("branches.branch_id"), nullable=False)
    profile_status: Mapped[str]=mapped_column(String(30), default="Active")

class Appointment(Base):
    __tablename__="appointments"
    appointment_id: Mapped[str]=mapped_column(String(30), primary_key=True)
    patient_id: Mapped[str|None]=mapped_column(ForeignKey("patients.patient_id"), nullable=True, index=True)
    doctor_id: Mapped[str]=mapped_column(ForeignKey("doctors.doctor_id"), nullable=False, index=True)
    branch_id: Mapped[str]=mapped_column(ForeignKey("branches.branch_id"), nullable=False, index=True)
    booking_date: Mapped[Date|None]=mapped_column(Date)
    appointment_date: Mapped[Date]=mapped_column(Date, nullable=False, index=True)
    appointment_time: Mapped[Time]=mapped_column(Time, nullable=False)
    status: Mapped[str]=mapped_column(String(30), nullable=False)
    source_patient_name: Mapped[str|None]=mapped_column(String(150))
    source_phone: Mapped[str|None]=mapped_column(String(20))
    data_quality_flag: Mapped[str|None]=mapped_column(Text)

class KnowledgeDocument(Base):
    __tablename__="knowledge_documents"
    document_id: Mapped[int]=mapped_column(Integer, primary_key=True, autoincrement=True)
    filename: Mapped[str]=mapped_column(String(255), nullable=False)
    branch_id: Mapped[str|None]=mapped_column(ForeignKey("branches.branch_id"), nullable=True)
    department: Mapped[str|None]=mapped_column(String(100))
    document_type: Mapped[str|None]=mapped_column(String(100))
    version_label: Mapped[str|None]=mapped_column(String(100))
    effective_from: Mapped[Date|None]=mapped_column(Date)
    uploaded_by: Mapped[str|None]=mapped_column(String(255))
    created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)

class KnowledgeChunk(Base):
    __tablename__="knowledge_chunks"
    chunk_id: Mapped[int]=mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int]=mapped_column(ForeignKey("knowledge_documents.document_id", ondelete="CASCADE"), index=True)
    page_number: Mapped[int|None]=mapped_column(Integer)
    chunk_index: Mapped[int]=mapped_column(Integer)
    content: Mapped[str]=mapped_column(Text, nullable=False)
    embedding: Mapped[list|None]=mapped_column(Vector(384), nullable=True)

class AuditLog(Base):
    __tablename__="audit_logs"
    audit_id: Mapped[int]=mapped_column(Integer, primary_key=True, autoincrement=True)
    user_email: Mapped[str|None]=mapped_column(String(255))
    action: Mapped[str]=mapped_column(String(100), nullable=False)
    resource_type: Mapped[str|None]=mapped_column(String(100))
    resource_id: Mapped[str|None]=mapped_column(String(100))
    details: Mapped[str|None]=mapped_column(Text)
    created_at: Mapped[datetime]=mapped_column(DateTime, default=datetime.utcnow)
