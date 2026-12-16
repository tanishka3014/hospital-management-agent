import argparse, os, re
import pandas as pd
from datetime import datetime
from sqlalchemy import create_engine, text
from app.config import settings

# Preserve the branch IDs already used by the appointment workbook.
BRANCHES={"Ramdaspeth":"BR001","Lakadganj":"BR002","Wardha Road":"BR003","Wardhaman Nagar":"BR004"}
def norm_phone(v):
    if pd.isna(v): return None
    s=re.sub(r"\D","",str(v))
    return s[-10:] if len(s)>=10 else s
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--doctors",required=True); ap.add_argument("--patients",required=True); ap.add_argument("--appointments",required=True)
    ap.add_argument("--review-dir",default="import_review")
    a=ap.parse_args(); os.makedirs(a.review_dir,exist_ok=True)
    d=pd.read_excel(a.doctors,sheet_name="Doctors")
    p=pd.read_excel(a.patients,sheet_name="Patient_Details")
    appts=pd.read_excel(a.appointments,sheet_name="Appointments")
    # Validate and normalise without mutating the original workbooks.
    d["branch_id"]=d["branch"].map(BRANCHES)
    bad_doctors=d[d.branch_id.isna()]
    if len(bad_doctors): bad_doctors.to_csv(f"{a.review_dir}/doctors_unknown_branch.csv",index=False)
    p["phone_norm"]=p.phone.map(norm_phone)
    p["date_of_birth"]=pd.to_datetime(p.date_of_birth,errors="coerce").dt.date
    p["created_at"]=pd.to_datetime(p.created_at,errors="coerce")
    duplicate_patients=p[p.phone_norm.duplicated(keep=False)]
    if len(duplicate_patients): duplicate_patients.to_csv(f"{a.review_dir}/duplicate_patient_phones.csv",index=False)
    patient_by_phone={r.phone_norm:r.patient_id for r in p.itertuples() if r.phone_norm and r.phone_norm not in set(duplicate_patients.phone_norm)}
    appts["branch_id_norm"]=appts.branch_name.map(BRANCHES)
    appts["phone_norm"]=appts.contact_number_synthetic.map(norm_phone)
    appts["patient_id"]=appts.phone_norm.map(patient_by_phone)
    appts["appointment_date"]=pd.to_datetime(appts.appointment_date,errors="coerce").dt.date
    appts["booking_date"]=pd.to_datetime(appts.booking_date,errors="coerce").dt.date
    appts["appointment_time_norm"]=pd.to_datetime(appts.appointment_time,format="%I:%M %p",errors="coerce").dt.time
    if appts.appointment_time_norm.isna().any():
        appts.loc[appts.appointment_time_norm.isna(),"appointment_time_norm"]=pd.to_datetime(appts.loc[appts.appointment_time_norm.isna(),"appointment_time"],errors="coerce").dt.time
    active=~appts.appointment_status.astype(str).str.lower().isin(["cancelled","canceled"])
    appts["slot_key"]=appts.doctor_id.astype(str)+"|"+appts.appointment_date.astype(str)+"|"+appts.appointment_time_norm.astype(str)
    conflict_keys=set(appts.loc[active & appts.duplicated("slot_key",keep=False),"slot_key"])
    appts["data_quality_flag"]=appts.slot_key.map(lambda x:"POTENTIAL_DUPLICATE_ACTIVE_SLOT" if x in conflict_keys else None)
    appts.loc[appts.patient_id.isna()].to_csv(f"{a.review_dir}/appointments_unmatched_patients.csv",index=False)
    appts.loc[appts.data_quality_flag.notna()].to_csv(f"{a.review_dir}/appointment_slot_conflicts.csv",index=False)
    engine=create_engine(settings.database_url)
    with engine.begin() as c:
        c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        c.execute(text("""CREATE TABLE IF NOT EXISTS branches(branch_id varchar(20) primary key,branch_name varchar(100) unique not null,city varchar(50) default 'Nagpur')"""))
        for name,bid in BRANCHES.items():
            c.execute(text("""INSERT INTO branches(branch_id,branch_name) VALUES(:id,:name) ON CONFLICT(branch_id) DO UPDATE SET branch_name=excluded.branch_name"""),{"id":bid,"name":name})
        c.execute(text("""CREATE TABLE IF NOT EXISTS doctors(doctor_id varchar(30) primary key,full_name varchar(150) not null,speciality varchar(100),qualification text,experience_years integer,consultation_fee_inr numeric(10,2),branch_id varchar(20) references branches(branch_id),profile_status varchar(30))"""))
        c.execute(text("""CREATE TABLE IF NOT EXISTS patients(patient_id varchar(30) primary key,full_name varchar(150) not null,date_of_birth date,gender varchar(30),email varchar(255),phone varchar(20) unique,address text,blood_group varchar(10),emergency_contact varchar(20),created_at timestamp)"""))
        c.execute(text("""CREATE TABLE IF NOT EXISTS appointments(appointment_id varchar(30) primary key,patient_id varchar(30) references patients(patient_id),doctor_id varchar(30) references doctors(doctor_id),branch_id varchar(20) references branches(branch_id),booking_date date,appointment_date date not null,appointment_time time not null,status varchar(30) not null,source_patient_name varchar(150),source_phone varchar(20),data_quality_flag text)"""))
    # pandas to_sql staging then upsert is deliberately avoided for initial import; fail on conflicts instead of overwriting existing data.
    d2=d.dropna(subset=["branch_id"]).rename(columns={"doctor_id":"doctor_id","doctor_full_name":"full_name","consultation_fee_inr":"consultation_fee_inr","branch_id":"branch_id","profile_status":"profile_status"})
    p2=p.copy()
    with engine.begin() as c:
        for r in d2.itertuples(index=False):
            c.execute(text("""INSERT INTO doctors(doctor_id,full_name,speciality,qualification,experience_years,consultation_fee_inr,branch_id,profile_status) VALUES(:doctor_id,:full_name,:speciality,:qualification,:experience_years,:fee,:branch_id,:status) ON CONFLICT(doctor_id) DO NOTHING"""),dict(doctor_id=r.doctor_id,full_name=r.doctor_full_name,speciality=r.speciality,qualification=r.qualification,experience_years=int(r.experience_years),fee=float(r.consultation_fee_inr),branch_id=r.branch_id,status=r.profile_status))
        for r in p2.itertuples(index=False):
            phone=norm_phone(r.phone)
            if not phone or phone in set(duplicate_patients.phone_norm): continue
            c.execute(text("""INSERT INTO patients(patient_id,full_name,date_of_birth,gender,email,phone,address,blood_group,emergency_contact,created_at) VALUES(:id,:name,:dob,:gender,:email,:phone,:address,:blood,:emergency,:created) ON CONFLICT(patient_id) DO NOTHING"""),dict(id=r.patient_id,name=r.full_name,dob=pd.to_datetime(r.date_of_birth,errors="coerce").date() if pd.notna(r.date_of_birth) else None,gender=r.gender,email=r.email,phone=phone,address=r.address,blood=r.blood_group,emergency=norm_phone(r.emergency_contact),created=pd.to_datetime(r.created_at,errors="coerce").to_pydatetime() if pd.notna(r.created_at) else None))
        for r in appts.itertuples(index=False):
            if pd.isna(r.branch_id_norm) or pd.isna(r.appointment_time_norm) or pd.isna(r.appointment_date): continue
            c.execute(text("""INSERT INTO appointments(appointment_id,patient_id,doctor_id,branch_id,booking_date,appointment_date,appointment_time,status,source_patient_name,source_phone,data_quality_flag) VALUES(:id,:pid,:did,:bid,:booking,:date,:time,:status,:pname,:phone,:flag) ON CONFLICT(appointment_id) DO NOTHING"""),dict(id=r.appointment_id,pid=None if pd.isna(r.patient_id) else r.patient_id,did=r.doctor_id,bid=r.branch_id_norm,booking=None if pd.isna(r.booking_date) else r.booking_date,date=r.appointment_date,time=r.appointment_time_norm,status=r.appointment_status,pname=r.patient_full_name,phone=r.phone_norm,flag=r.data_quality_flag))
    print("Import complete. Doctors:",len(d2),"Patients:",len(p),"Appointments:",len(appts))
    print("Review files written to",a.review_dir)
if __name__=="__main__": main()
