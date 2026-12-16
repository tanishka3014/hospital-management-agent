from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Branch, Doctor, Patient, Appointment
from app.security import current_user, require_roles
router=APIRouter(tags=["Hospital data"])
@router.get("/branches")
def branches(db:Session=Depends(get_db)):
    return [{"branch_id":b.branch_id,"branch_name":b.branch_name,"city":b.city} for b in db.query(Branch).order_by(Branch.branch_name).all()]
@router.get("/doctors")
def doctors(branch_id:str|None=None,speciality:str|None=None,db:Session=Depends(get_db),user=Depends(current_user)):
    q=db.query(Doctor).filter(Doctor.profile_status=="Active")
    if branch_id: q=q.filter(Doctor.branch_id==branch_id)
    if speciality: q=q.filter(Doctor.speciality.ilike(f"%{speciality}%"))
    return [{"doctor_id":d.doctor_id,"name":d.full_name,"speciality":d.speciality,"qualification":d.qualification,"experience_years":d.experience_years,"fee":float(d.consultation_fee_inr or 0),"branch_id":d.branch_id} for d in q.all()]
@router.get("/patients/{patient_id}")
def patient(patient_id:str,db:Session=Depends(get_db),user=Depends(require_roles("doctor","hospital_staff","management","patient"))):
    # Patient self-access is restricted to the patient account linked by verified provisioning in production.
    p=db.get(Patient,patient_id)
    if not p: raise HTTPException(404,"Patient not found")
    if user.role=="patient" and user.email.lower() != (p.email or "").lower(): raise HTTPException(403,"You can only access your own record")
    return {"patient_id":p.patient_id,"full_name":p.full_name,"date_of_birth":p.date_of_birth,"gender":p.gender,"email":p.email,"phone":p.phone,"blood_group":p.blood_group}
@router.get("/appointments")
def appointments(branch_id:str|None=None,db:Session=Depends(get_db),user=Depends(require_roles("doctor","hospital_staff","management"))):
    q=db.query(Appointment)
    if branch_id: q=q.filter(Appointment.branch_id==branch_id)
    return [{"appointment_id":a.appointment_id,"patient_id":a.patient_id,"doctor_id":a.doctor_id,"branch_id":a.branch_id,"date":a.appointment_date,"time":a.appointment_time,"status":a.status,"data_quality_flag":a.data_quality_flag} for a in q.limit(500).all()]
