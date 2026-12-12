"""Runs inside a throwaway schema (appt_test); your real tables are not touched."""
import os, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "database")]
os.environ["DB_SCHEMA"] = "appt_test"
os.environ["DEMO_AUTH"] = "true"
from fastapi.testclient import TestClient
from appointment_app import app
from appointments.models.db import connect
from seed import seed

api = TestClient(app)
ME = {"X-Demo-Patient-Id": "T1", "X-Demo-Patient-Name": "Test%20Patient"}

@pytest.fixture(scope="module", autouse=True)
def database():
    with connect() as c:
        c.execute("DROP SCHEMA IF EXISTS appt_test CASCADE; CREATE SCHEMA appt_test")
    seed()
    seed()  # importing twice must not duplicate
    yield
    with connect() as c:
        c.execute("DROP SCHEMA appt_test CASCADE")

def free(skip=0):
    doc = api.get("/api/doctors").json()[0]
    base = f"/api/doctors/{doc['doctor_id']}"
    found = []
    for day in api.get(base + "/available-dates").json():
        found += [(day, s["time"]) for s in api.get(base + "/slots", params={"day": day}).json() if s["available"]]
        if len(found) > skip:
            break
    return {"doctor_id": doc["doctor_id"], "branch_id": doc["branch_id"],
            "appointment_date": found[skip][0], "appointment_time": found[skip][1]}

def test_listing_and_filters():
    assert len(api.get("/api/doctors").json()) == 176
    assert len(api.get("/api/branches").json()) == 4
    rows = api.get("/api/doctors", params={"branch_id": "BR001", "speciality": "Cardiology"}).json()
    assert rows and all(r["branch_id"] == "BR001" and r["speciality"] == "Cardiology" for r in rows)
    with connect() as c:
        assert c.execute("SELECT count(*) n FROM appointments").fetchone()["n"] == 5000

def test_invalid_requests():
    good = free()
    post = lambda **kw: api.post("/api/appointments", json={**good, **kw}, headers=ME).status_code
    assert post(doctor_id="NOPE") == 404
    assert post(branch_id="BR999") == 422
    assert post(appointment_date="2020-01-01") == 422
    assert post(appointment_time="03:07") == 422
    assert api.post("/api/appointments", json={}, headers=ME).status_code == 422
    assert api.post("/api/appointments", json=good).status_code == 401

def test_book_race_reschedule_cancel_history():
    first = free()
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: api.post("/api/appointments", json=first, headers=ME), range(2)))
    assert sorted(r.status_code for r in results) == [201, 409]
    made = next(r.json() for r in results if r.status_code == 201)
    assert int(made["appointment_id"][3:]) > 5000
    url = f"/api/appointments/{made['appointment_id']}"
    assert api.get(url, headers={**ME, "X-Demo-Patient-Id": "OTHER"}).status_code == 404
    new = free()
    moved = api.patch(url + "/reschedule", json=new, headers=ME)
    assert moved.status_code == 200 and len(moved.json()["history"]) == 2
    assert free() == first  # old slot released
    assert api.patch(url + "/cancel", headers=ME).json()["appointment_status"] == "Cancelled"
    assert api.patch(url + "/cancel", headers=ME).status_code == 409
    assert len(api.get("/api/appointments", headers=ME).json()) == 1
