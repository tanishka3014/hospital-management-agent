import os
from datetime import date, datetime, time, timedelta, timezone
from fastapi import HTTPException
from psycopg.errors import UniqueViolation

IST = timezone(timedelta(hours=5, minutes=30))
WINDOW = int(os.getenv("BOOKING_WINDOW_DAYS", "60"))
DOCTORS = """
SELECT
    d.*,
    d.full_name AS doctor_full_name,
    ROUND(d.consultation_fee)::integer AS consultation_fee_inr,
    b.branch_name
FROM doctors d
JOIN branches b USING(branch_id)
"""

APPTS = """
SELECT
    a.*,
    d.full_name AS doctor_full_name,
    d.speciality,
    d.qualification,
    ROUND(d.consultation_fee)::integer AS consultation_fee_inr,
    d.branch_id,
    b.branch_name
FROM appointments a
JOIN doctors d USING(doctor_id)
JOIN branches b USING(branch_id)
"""

def now():
    return datetime.now(IST).replace(tzinfo=None)

def doctor(con, doctor_id):
    row = con.execute(DOCTORS + " WHERE d.doctor_id=%s", [doctor_id]).fetchone()
    if not row:
        raise HTTPException(404, "Doctor not found")
    return row

def slots(con, doctor_id, day: date):
    """All scheduled slots for a day, each marked available or not."""
    if doctor(con, doctor_id)["profile_status"] != "Active" or not 0 <= (day - now().date()).days <= WINDOW:
        return []
    if con.execute("SELECT 1 FROM doctor_leaves WHERE doctor_id=%s AND leave_date=%s", [doctor_id, day]).fetchone():
        return []
    shifts = con.execute("SELECT * FROM doctor_schedules WHERE doctor_id=%s AND weekday=%s ORDER BY start_time",
                         [doctor_id, day.weekday()]).fetchall()
    taken = {r["appointment_time"] for r in con.execute("""SELECT appointment_time FROM appointments
        WHERE doctor_id=%s AND appointment_date=%s AND appointment_status<>'Cancelled'""", [doctor_id, day])}
    out = []
    for s in shifts:
        t, end = datetime.combine(day, s["start_time"]), datetime.combine(day, s["end_time"])
        step = timedelta(minutes=s["slot_minutes"])
        while t + step <= end:
            out.append({"time": t.time(), "available": t > now() and t.time() not in taken})
            t += step
    return out

def available_dates(con, doctor_id):
    days = (now().date() + timedelta(days=i) for i in range(WINDOW + 1))
    return [d for d in days if any(s["available"] for s in slots(con, doctor_id, d))]

def lock_and_check(con, doctor_id, day, at: time):
    # Requests for the same doctor and day wait here until the earlier one commits
    con.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"{doctor_id}{day}"])
    match = next((s for s in slots(con, doctor_id, day) if s["time"] == at), None)
    if not match:
        raise HTTPException(422, "That time is not in the doctor's schedule")
    if not match["available"]:
        raise HTTPException(409, "That slot is no longer available. Please choose another.")

def view(row):
    when = datetime.combine(row["appointment_date"], row["appointment_time"])
    row["can_modify"] = row["appointment_status"] in ("Pending", "Confirmed") and when > now()
    return row

def get(con, appointment_id, patient_id, lock=False):
    sql = APPTS + " WHERE a.appointment_id=%s AND a.patient_id=%s" + (" FOR UPDATE OF a" if lock else "")
    row = con.execute(sql, [appointment_id, patient_id]).fetchone()
    if not row:
        raise HTTPException(404, "Appointment not found")
    row = view(row)
    row["history"] = con.execute("""SELECT old_status,new_status,old_date,old_time,new_date,new_time,changed_at
        FROM appointment_status_history WHERE appointment_id=%s ORDER BY id""", [appointment_id]).fetchall()
    return row

def log(con, appointment_id, old, new_status, day, at):
    con.execute("""INSERT INTO appointment_status_history(appointment_id,old_status,new_status,
        old_date,old_time,new_date,new_time) VALUES(%s,%s,%s,%s,%s,%s,%s)""",
        [appointment_id, old.get("appointment_status"), new_status,
         old.get("appointment_date"), old.get("appointment_time"), day, at])

def book(con, req, patient):
    doc = doctor(con, req.doctor_id)
    if doc["branch_id"] != req.branch_id:
        raise HTTPException(422, "Invalid branch for this doctor")
    lock_and_check(con, req.doctor_id, req.appointment_date, req.appointment_time)
    new_id = f"APT{con.execute('SELECT nextval(%s) n', ['appointment_id_seq']).fetchone()['n']:05d}"
    try:
        con.execute("""INSERT INTO appointments(appointment_id,patient_id,patient_full_name,doctor_id,
            booking_date,appointment_date,appointment_time,appointment_status)
            VALUES(%s,%s,%s,%s,%s,%s,%s,'Confirmed')""",
            [new_id, patient["id"], patient["name"], req.doctor_id, now().date(),
             req.appointment_date, req.appointment_time])
    except UniqueViolation:
        raise HTTPException(409, "That slot was just booked")
    log(con, new_id, {}, "Confirmed", req.appointment_date, req.appointment_time)
    return get(con, new_id, patient["id"])

def change(con, appointment_id, patient_id, slot=None):
    """Cancel (slot=None) or reschedule. The old slot is freed only if the whole transaction succeeds."""
    old = get(con, appointment_id, patient_id, lock=True)
    if not old["can_modify"]:
        raise HTTPException(409, "This appointment can no longer be changed")
    status = old["appointment_status"] if slot else "Cancelled"
    day = slot.appointment_date if slot else old["appointment_date"]
    at = slot.appointment_time if slot else old["appointment_time"]
    if slot:
        lock_and_check(con, old["doctor_id"], day, at)
    try:
        con.execute("""UPDATE appointments SET appointment_status=%s,appointment_date=%s,appointment_time=%s,
            legacy_conflict=false WHERE appointment_id=%s""" if slot else
            """UPDATE appointments SET appointment_status=%s,appointment_date=%s,appointment_time=%s
            WHERE appointment_id=%s""", [status, day, at, appointment_id])
    except UniqueViolation:
        raise HTTPException(409, "That slot was just booked")
    log(con, appointment_id, old, status, day, at)
    return get(con, appointment_id, patient_id)
