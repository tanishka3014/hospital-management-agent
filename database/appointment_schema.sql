-- branches and doctors are SHARED tables (the Doctor module should reuse them)
CREATE TABLE IF NOT EXISTS branches(branch_id text PRIMARY KEY, branch_name text NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS doctors(
  doctor_id text PRIMARY KEY, doctor_full_name text NOT NULL, speciality text NOT NULL,
  qualification text NOT NULL, experience_years int NOT NULL, consultation_fee_inr int NOT NULL,
  branch_id text NOT NULL REFERENCES branches, profile_status text NOT NULL, data_type text);
CREATE TABLE IF NOT EXISTS doctor_schedules(
  id serial PRIMARY KEY, doctor_id text NOT NULL REFERENCES doctors,
  weekday int NOT NULL CHECK (weekday BETWEEN 0 AND 6),  -- 0 = Monday
  start_time time NOT NULL, end_time time NOT NULL CHECK (end_time > start_time),
  slot_minutes int NOT NULL CHECK (slot_minutes BETWEEN 5 AND 240),
  is_sample boolean NOT NULL DEFAULT true, UNIQUE(doctor_id,weekday,start_time));
CREATE TABLE IF NOT EXISTS doctor_leaves(doctor_id text REFERENCES doctors, leave_date date, PRIMARY KEY(doctor_id,leave_date));
CREATE SEQUENCE IF NOT EXISTS appointment_id_seq;
CREATE TABLE IF NOT EXISTS appointments(
  appointment_id text PRIMARY KEY,
  patient_id text,                      -- NULL for imported history
  patient_full_name text NOT NULL, patient_age int, gender text, contact_number_synthetic text,
  doctor_id text NOT NULL REFERENCES doctors,
  booking_date date NOT NULL, appointment_date date NOT NULL, appointment_time time NOT NULL,
  appointment_status text NOT NULL CHECK (appointment_status IN ('Pending','Confirmed','Completed','Cancelled')),
  legacy_conflict boolean NOT NULL DEFAULT false,  -- double booking already in the Excel file
  data_note text);
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_slot ON appointments(doctor_id,appointment_date,appointment_time)
  WHERE appointment_status <> 'Cancelled' AND NOT legacy_conflict;
CREATE INDEX IF NOT EXISTS ix_appt_slot ON appointments(doctor_id,appointment_date);
CREATE INDEX IF NOT EXISTS ix_appt_patient ON appointments(patient_id);
CREATE TABLE IF NOT EXISTS appointment_status_history(
  id serial PRIMARY KEY, appointment_id text NOT NULL REFERENCES appointments,
  old_status text, new_status text NOT NULL, old_date date, old_time time,
  new_date date, new_time time, changed_at timestamptz NOT NULL DEFAULT now());
