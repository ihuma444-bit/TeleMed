"""Run from the project folder:  python -m pytest -v"""
import os, sys, tempfile
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["TELEMED_DB"] = os.path.join(tempfile.mkdtemp(), "import.db")
os.environ.pop("ANTHROPIC_API_KEY", None)
import app as telemed

PATIENT = {"role": "patient", "email": "ali@example.com", "password": "Demo@123"}
DOCTOR = {"role": "doctor", "email": "ahmed@telemed.my", "password": "Demo@123"}
BOOK = {"doctor_id": 1, "date": "2030-01-07", "time": "10:00", "reason": "Regular heart checkup"}

@pytest.fixture(autouse=True)
def fresh_db(tmp_path):
    telemed.DB = str(tmp_path / "test.db")
    telemed.init_db()

def client(login=None):
    c = telemed.app.test_client()
    if login: assert c.post("/api/login", json=login).status_code == 200
    return c

def book(p, **change): return p.post("/api/appointments", json={**BOOK, **change})
def register(**change):
    return client().post("/api/register", json={"role": "patient", "name": "Sara Khan",
                         "email": "sara@example.com", "password": "Abcd@123", **change})

# TC-REG: equivalence partitioning, boundary values, error guessing
@pytest.mark.parametrize("change,code", [
    ({}, 200), ({"name": ""}, 400), ({"name": "Al"}, 400), ({"name": "Ali"}, 200),
    ({"name": "A" * 50}, 200), ({"name": "A" * 51}, 400), ({"email": "ali123"}, 400),
    ({"email": "ali@example.com"}, 409), ({"password": "Abc@123"}, 400), ({"password": "abcd@123"}, 400),
    ({"name": 12345}, 400)],
    ids=["valid", "empty-name", "name-2", "name-3", "name-50", "name-51", "bad-email",
         "duplicate-email", "password-7", "password-no-capital", "name-is-number"])
def test_registration(change, code):
    assert register(**change).status_code == code

# TC-LOG: login and access control (security)
@pytest.mark.parametrize("change,code", [({}, 200), ({"password": "Wrong@123"}, 401),
    ({"email": "no@x.com"}, 401), ({"email": "", "password": ""}, 401), ({"role": "doctor"}, 401)],
    ids=["valid", "wrong-password", "unknown-email", "empty", "wrong-role"])
def test_login(change, code):
    assert client().post("/api/login", json={**PATIENT, **change}).status_code == code

def test_logout_ends_session():
    p = client(PATIENT); p.post("/api/logout", json={})
    assert p.get("/api/me").status_code == 401

def test_dashboard_needs_login():
    assert client().get("/patient-dashboard.html").status_code == 302

def test_patient_cannot_see_other_patients_chat():
    aid = book(client(PATIENT)).json["id"]
    other = client(); other.post("/api/register", json={"role": "patient", "name": "Sara Khan",
                                 "email": "s@x.com", "password": "Abcd@123"})
    assert other.get(f"/api/appointments/{aid}/messages").status_code == 404

# TC-BOOK: boundary values on time (08:00-17:00) and reason length (10-500)
@pytest.mark.parametrize("change,code", [
    ({"time": "07:59"}, 400), ({"time": "08:00"}, 200), ({"time": "17:00"}, 200), ({"time": "17:01"}, 400),
    ({"reason": "x" * 9}, 400), ({"reason": "x" * 10}, 200), ({"reason": "x" * 500}, 200),
    ({"reason": "x" * 501}, 400), ({"date": "2020-01-01"}, 400), ({"doctor_id": 999}, 400),
    ({"doctor_id": [1]}, 400)],
    ids=["07:59", "08:00", "17:00", "17:01", "reason-9", "reason-10", "reason-500", "reason-501",
         "past-date", "unknown-doctor", "doctor-id-is-list"])
def test_booking(change, code):
    assert book(client(PATIENT), **change).status_code == code

@pytest.mark.parametrize("second,code", [("10:29", 409), ("10:30", 200)])
def test_double_booking(second, code):
    p = client(PATIENT); book(p)
    assert book(p, time=second).status_code == code

# TC-STATE: state transition testing
@pytest.mark.parametrize("steps,code", [
    (["Confirmed"], 200), (["Confirmed", "Completed"], 200), (["Cancelled", "Confirmed"], 400),
    (["Confirmed", "Completed", "Cancelled"], 400), (["Completed"], 400)],
    ids=["pending-confirmed", "confirmed-completed", "cancelled-confirmed",
         "completed-cancelled", "pending-completed"])
def test_status_change(steps, code):
    aid = book(client(PATIENT)).json["id"]; d = client(DOCTOR)
    results = [d.patch(f"/api/appointments/{aid}", json={"status": s}).status_code for s in steps]
    assert results[-1] == code

# TC-DEC: decision table (who is acting + requested status)
@pytest.mark.parametrize("who,status,code", [(PATIENT, "Cancelled", 200), (PATIENT, "Confirmed", 403),
    (DOCTOR, "Confirmed", 200), (DOCTOR, "Cancelled", 200)],
    ids=["patient-cancel", "patient-confirm", "doctor-confirm", "doctor-cancel"])
def test_permissions(who, status, code):
    aid = book(client(PATIENT)).json["id"]
    assert client(who).patch(f"/api/appointments/{aid}", json={"status": status}).status_code == code

# TC-FLOW: use case / integration testing, checks the database (grey box)
def test_full_consultation():
    p, d = client(PATIENT), client(DOCTOR)
    aid = book(p).json["id"]
    d.patch(f"/api/appointments/{aid}", json={"status": "Confirmed"})
    p.post(f"/api/appointments/{aid}/messages", json={"text": "Hello doctor"})
    d.post("/api/prescriptions", json={"appointment_id": aid, "text": "Rest for two days"})
    assert p.get("/api/prescriptions").json[0]["text"] == "Rest for two days"
    assert d.get(f"/api/appointments/{aid}/messages").json[0]["text"] == "Hello doctor"

# TC-AI: AI assistant (built-in mode)
@pytest.mark.parametrize("text,expected", [("How do I book?", "book-appointment.html"),
    ("I have chest pain", "emergency"), ("I have a skin rash", "Dermatology")],
    ids=["help", "emergency", "specialty"])
def test_assistant(text, expected):
    r = client().post("/api/assistant", json={"messages": [{"role": "user", "content": text}]})
    assert expected in r.json["reply"]

# TC-PROF
def test_invalid_date_of_birth_rejected():
    r = client(PATIENT).put("/api/me", json={"phone": "+923001234567", "dob": "hello"})
    assert r.status_code == 400
