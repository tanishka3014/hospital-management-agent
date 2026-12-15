
BEGIN;

-- 1. Create the four hospital branches
CREATE TABLE IF NOT EXISTS branches (
    branch_id TEXT PRIMARY KEY,
    branch_name TEXT NOT NULL UNIQUE
);

INSERT INTO branches (branch_id, branch_name)
VALUES
    ('BR001', 'Ramdaspeth'),
    ('BR002', 'Lakadganj'),
    ('BR003', 'Wardha Road'),
    ('BR004', 'Wardhaman Nagar')
ON CONFLICT (branch_name) DO NOTHING;

-- 2. Extend the existing doctors table without replacing it
ALTER TABLE doctors
ADD COLUMN IF NOT EXISTS branch_id TEXT;

UPDATE doctors d
SET branch_id = b.branch_id
FROM branches b
WHERE d.branch = b.branch_name
  AND d.branch_id IS NULL;

-- Ensure every existing doctor has a valid branch
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM doctors WHERE branch_id IS NULL
    ) THEN
        RAISE EXCEPTION 'Some doctors could not be mapped to a branch';
    END IF;
END $$;

ALTER TABLE doctors
ALTER COLUMN branch_id SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'doctors_branch_id_fkey'
    ) THEN
        ALTER TABLE doctors
        ADD CONSTRAINT doctors_branch_id_fkey
        FOREIGN KEY (branch_id) REFERENCES branches(branch_id);
    END IF;
END $$;

-- 3. Doctor schedules
CREATE TABLE IF NOT EXISTS doctor_schedules (
    id SERIAL PRIMARY KEY,
    doctor_id TEXT NOT NULL REFERENCES doctors(doctor_id),
    weekday INT NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    start_time TIME NOT NULL,
    end_time TIME NOT NULL CHECK (end_time > start_time),
    slot_minutes INT NOT NULL CHECK (slot_minutes BETWEEN 5 AND 240),
    is_sample BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (doctor_id, weekday, start_time)
);

-- 4. Doctor leaves
CREATE TABLE IF NOT EXISTS doctor_leaves (
    doctor_id TEXT REFERENCES doctors(doctor_id),
    leave_date DATE,
    PRIMARY KEY (doctor_id, leave_date)
);

-- 5. Appointment ID sequence
CREATE SEQUENCE IF NOT EXISTS appointment_id_seq;

-- 6. Appointments
CREATE TABLE IF NOT EXISTS appointments (
    appointment_id TEXT PRIMARY KEY,
    patient_id TEXT,
    patient_full_name TEXT NOT NULL,
    patient_age INT,
    gender TEXT,
    contact_number_synthetic TEXT,
    doctor_id TEXT NOT NULL REFERENCES doctors(doctor_id),
    booking_date DATE NOT NULL,
    appointment_date DATE NOT NULL,
    appointment_time TIME NOT NULL,
    appointment_status TEXT NOT NULL
        CHECK (appointment_status IN
        ('Pending', 'Confirmed', 'Completed', 'Cancelled')),
    legacy_conflict BOOLEAN NOT NULL DEFAULT FALSE,
    data_note TEXT
);

-- 7. Prevent duplicate active bookings
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_slot
ON appointments (doctor_id, appointment_date, appointment_time)
WHERE appointment_status <> 'Cancelled'
AND NOT legacy_conflict;

CREATE INDEX IF NOT EXISTS ix_appt_slot
ON appointments (doctor_id, appointment_date);

CREATE INDEX IF NOT EXISTS ix_appt_patient
ON appointments (patient_id);

-- 8. Appointment status history
CREATE TABLE IF NOT EXISTS appointment_status_history (
    id SERIAL PRIMARY KEY,
    appointment_id TEXT NOT NULL REFERENCES appointments(appointment_id),
    old_status TEXT,
    new_status TEXT NOT NULL,
    old_date DATE,
    old_time TIME,
    new_date DATE,
    new_time TIME,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMIT;
