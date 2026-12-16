# MediRAG – Multi-Branch Hospital Intelligence & RAG System

## Confirmed scope
Nagpur branches: Lakadganj, Wardhaman Nagar, Ramdaspeth, Wardha Road.
Shared patient identity across branches; branch-specific doctors, schedules and appointments.
Four isolated workspaces: Management, Doctor, Hospital Staff, Patient.
Authentication: Google OAuth + email/password.
Core stack: React frontend (to connect), FastAPI, PostgreSQL + pgvector, LangGraph-compatible agent orchestration.

## Quick start
1. Install Docker Desktop.
2. Copy `.env.example` to `.env` and set `SECRET_KEY` and `DATABASE_URL` if needed.
3. Run `docker compose up --build`.
4. Open API docs at http://localhost:8000/docs.
5. Import the supplied synthetic Excel workbooks:
   `python scripts/import_workbooks.py --doctors /path/doctors.xlsx --patients "/path/Patient_Details (1).xlsx" --appointments /path/appointments.xlsx`
   Set `DATABASE_URL` in `.env` first.

## Important
- These workbooks contain synthetic demo data. Keep them labelled synthetic.
- The importer validates foreign keys and flags duplicate active doctor/date/time slots; it does not delete rows.
- Patient matching uses the synthetic phone number as a bridge because the appointment workbook has no patient_id. Ambiguous/unmatched rows are written to a review CSV and are not silently linked.
- No real clinical records should be uploaded to an unapproved external LLM.
- Google sign-in requires OAuth credentials and an authorised callback URL; never commit secrets.
- This is a runnable backend foundation. The full frontend, real email delivery, provider credentials, and clinical knowledge sources must be configured before production use.
