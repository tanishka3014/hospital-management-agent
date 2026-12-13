"""Create tables and import both workbooks. Safe to run again: existing rows are not changed."""
import sys
from datetime import date, datetime
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from appointments.models.db import connect

def rows(pattern, sheet):
    ws = load_workbook(next((ROOT / "database/data").glob(pattern)), read_only=True)[sheet]
    it = ws.iter_rows(values_only=True)
    head = next(it)
    return [dict(zip(head, r)) for r in it if any(r)]

def seed():
    docs = rows("*doctors*.xlsx", "Doctors")
    appts = rows("*appointments*.xlsx", "Appointments")
    branches = {a["branch_name"]: a["branch_id"] for a in appts}
    by_id = {d["doctor_id"]: d for d in docs}
    for a in appts:  # stop loudly rather than drop bad records
        d = by_id.get(a["doctor_id"])
        if not d or d["branch"] != a["branch_name"] or d["doctor_full_name"] != a["doctor_name"]:
            raise SystemExit(f"Inconsistent record: {a['appointment_id']}")
    with connect() as con, con.cursor() as cur:
        cur.execute((ROOT / "database/appointment_schema.sql").read_text(encoding="utf-8"))
        cur.executemany("INSERT INTO branches VALUES(%s,%s) ON CONFLICT DO NOTHING",
                        [(i, n) for n, i in branches.items()])
        cur.executemany("INSERT INTO doctors VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            [(d["doctor_id"], d["doctor_full_name"], d["speciality"], d["qualification"], d["experience_years"],
              d["consultation_fee_inr"], branches[d["branch"]], d["profile_status"], d["data_type"]) for d in docs])
        # SAMPLE schedules (not in the Excel data): Mon-Sat, 30-minute slots
        cur.execute("""INSERT INTO doctor_schedules(doctor_id,weekday,start_time,end_time,slot_minutes)
            SELECT d.doctor_id,w,s::time,e::time,30 FROM doctors d, generate_series(0,5) w,
            (VALUES('09:00','12:30'),('14:00','17:00')) t(s,e)
            WHERE NOT EXISTS(SELECT 1 FROM doctor_schedules x WHERE x.doctor_id=d.doctor_id)""")
        taken, data = set(), []
        for a in appts:
            day = date.fromisoformat(str(a["appointment_date"])[:10])
            time = datetime.strptime(a["appointment_time"], "%I:%M %p").time()
            status, key = a["appointment_status"], (a["doctor_id"], day, time)
            conflict = status != "Cancelled" and key in taken
            if status != "Cancelled":
                taken.add(key)
            notes = (["slot double-booked in source"] if conflict else []) + (
                ["Completed but dated after booking date"]
                if status == "Completed" and str(day) > str(a["booking_date"])[:10] else [])
            data.append((a["appointment_id"], a["patient_full_name"], a["patient_age"], a["gender"],
                str(a["contact_number_synthetic"]), a["doctor_id"], str(a["booking_date"])[:10], day, time,
                status, conflict, "; ".join(notes) or None))
        cur.executemany("""INSERT INTO appointments(appointment_id,patient_full_name,patient_age,gender,
            contact_number_synthetic,doctor_id,booking_date,appointment_date,appointment_time,
            appointment_status,legacy_conflict,data_note) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (appointment_id) DO NOTHING""", data)
        cur.execute("""SELECT setval('appointment_id_seq', GREATEST(
            (SELECT max(substring(appointment_id from 4)::bigint) FROM appointments),
            (SELECT last_value FROM appointment_id_seq)))""")
    print(f"Doctors {len(docs)}, appointments {len(appts)}, flagged conflicts {sum(r[10] for r in data)}")

if __name__ == "__main__":
    seed()
