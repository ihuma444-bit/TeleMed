import os, re, secrets, sqlite3
from datetime import datetime, date
from functools import wraps
from flask import Flask, g, jsonify, request, session, send_from_directory, redirect
from werkzeug.security import generate_password_hash, check_password_hash
import assistant

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.getenv("TELEMED_DB", os.path.join(BASE, "database", "telemed.db"))
app = Flask(__name__, static_folder=None)
keyfile = os.path.join(BASE, ".secret_key")
if not os.path.exists(keyfile):
    with open(keyfile, "w") as f: f.write(secrets.token_hex(32))
app.secret_key = open(keyfile).read()
app.config.update(SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=64 * 1024)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, role TEXT, name TEXT, email TEXT UNIQUE, password TEXT,
 phone TEXT DEFAULT '', address TEXT DEFAULT '', dob TEXT DEFAULT '', specialization TEXT DEFAULT '',
 license TEXT DEFAULT '', experience INTEGER DEFAULT 0, fee INTEGER DEFAULT 100);
CREATE TABLE IF NOT EXISTS appointments(id INTEGER PRIMARY KEY, patient_id INTEGER, doctor_id INTEGER,
 date TEXT, time TEXT, reason TEXT, status TEXT DEFAULT 'Pending');
CREATE TABLE IF NOT EXISTS slots(id INTEGER PRIMARY KEY, doctor_id INTEGER, time TEXT, duration INTEGER);
CREATE TABLE IF NOT EXISTS prescriptions(id INTEGER PRIMARY KEY, appointment_id INTEGER, text TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, appointment_id INTEGER, sender_id INTEGER, text TEXT, created TEXT);
"""
SPECS = ["Cardiology", "General Practice", "Neurology", "Pediatrics", "Dermatology", "Orthopedic"]

def init_db():
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    if not con.execute("SELECT 1 FROM users").fetchone():
        pw = generate_password_hash("Demo@123")
        names = ["Ahmed Khan", "Fatima Ali", "Hassan Raza", "Ayesha Malik", "Usman Tariq", "Zainab Shah"]
        for i, (n, s, fee) in enumerate(zip(names, SPECS, [150, 100, 200, 120, 180, 220])):
            con.execute("INSERT INTO users(role,name,email,password,specialization,license,fee) VALUES('doctor',?,?,?,?,?,?)",
                        ("Dr. " + n, n.split()[0].lower() + "@telemed.my", pw, s, f"MCN-{123456+i}", fee))
        con.execute("INSERT INTO users(role,name,email,password) VALUES('patient','Ali Ahmed','ali@example.com',?)", (pw,))
    con.commit(); con.close()

def q(sql, *args):
    if "db" not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row
    return [dict(r) for r in g.db.execute(sql, args).fetchall()]

def run(sql, *args):
    q("SELECT 1")
    cur = g.db.execute(sql, args); g.db.commit()
    return cur.lastrowid

@app.teardown_appcontext
def close(_):
    if "db" in g: g.db.close()

class Bad(Exception):
    def __init__(self, msg, code=400): self.msg, self.code = msg, code

@app.errorhandler(Bad)
def bad(e): return jsonify(error=e.msg), e.code

def data():
    d = request.get_json(silent=True)
    if not isinstance(d, dict): raise Bad("JSON body required")
    return {k: v.strip() if isinstance(v, str) else v for k, v in d.items()}

def need(cond, msg, code=400):
    if not cond: raise Bad(msg, code)

def current():
    rows = q("SELECT * FROM users WHERE id=?", session.get("uid"))
    if rows: rows[0].pop("password")
    return rows[0] if rows else None

def auth(role=None):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **k):
            u = current()
            need(u, "Please log in first", 401)
            need(role is None or u["role"] == role, f"Only a {role} can do this", 403)
            return fn(u, *a, **k)
        return wrapper
    return deco

def match(pattern, value, msg): need(re.fullmatch(pattern, str("" if value is None else value)), msg)

@app.post("/api/register")
def register():
    d = data(); role = d.get("role"); name = d.get("name", ""); email = str(d.get("email", "")).lower()
    pw = str(d.get("password", ""))
    need(role in ("patient", "doctor"), "Invalid role")
    need(isinstance(name, str) and 3 <= len(name) <= 50, "Name must be 3-50 characters")
    match(r"[^\s@]+@[^\s@]+\.[^\s@]+", email, "Enter a valid email")
    need(len(pw) >= 8 and all(re.search(p, pw) for p in [r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z\d]"]),
         "Password needs 8+ characters with upper, lower, number and symbol")
    spec = lic = phone = ""
    if role == "doctor":
        spec, lic, phone = d.get("specialization"), d.get("license"), d.get("phone")
        need(spec in SPECS, "Select a specialization")
        match(r"MCN-\d{6}", lic, "License format: MCN-XXXXXX")
        match(r"\+?\d{10,15}", phone, "Enter a 10-15 digit phone number")
    need(not q("SELECT 1 FROM users WHERE email=?", email), "Email already registered", 409)
    session["uid"] = run("INSERT INTO users(role,name,email,password,specialization,license,phone) VALUES(?,?,?,?,?,?,?)",
                         role, name, email, generate_password_hash(pw), spec, lic, phone)
    return jsonify(current())

@app.post("/api/login")
def login():
    d = data()
    rows = q("SELECT * FROM users WHERE email=? AND role=?", str(d.get("email", "")).lower(), d.get("role"))
    need(rows and check_password_hash(rows[0]["password"], str(d.get("password", ""))), "Wrong email or password", 401)
    session.clear(); session["uid"] = rows[0]["id"]
    return jsonify(current())

@app.post("/api/logout")
def logout():
    session.clear(); return jsonify(ok=True)

@app.get("/api/me")
@auth()
def me(u): return jsonify(u)

@app.put("/api/me")
@auth()
def update_me(u):
    d = data(); n = {**u, **{k: d[k] for k in ("name", "phone", "address", "dob", "experience") if k in d}}
    need(3 <= len(str(n["name"])) <= 50, "Name must be 3-50 characters")
    match(r"\+?\d{10,15}", n["phone"], "Enter a 10-15 digit phone number")
    match(r"\d{1,2}", n["experience"], "Experience must be 0-60")
    if n["dob"]:
        try: born = date.fromisoformat(str(n["dob"]))
        except ValueError: raise Bad("Date of birth must be YYYY-MM-DD")
        need(born <= date.today(), "Date of birth cannot be in the future")
    run("UPDATE users SET name=?,phone=?,address=?,dob=?,experience=? WHERE id=?", n["name"], n["phone"],
        str(n["address"])[:100], str(n["dob"])[:10], min(int(n["experience"]), 60), u["id"])
    return jsonify(current())

@app.get("/api/doctors")
def doctors():
    return jsonify(q("SELECT id,name,specialization,fee FROM users WHERE role='doctor' ORDER BY id"))

def check_time(doctor_id, day, time, skip=0):
    try: when = datetime.strptime(f"{day} {time}", "%Y-%m-%d %H:%M")
    except ValueError: raise Bad("Choose a valid date and time")
    need(when > datetime.now(), "Choose a future date and time")
    need("08:00" <= time <= "17:00", "Time must be between 08:00 and 17:00")
    mins = lambda t: int(t[:2]) * 60 + int(t[3:])
    slots = q("SELECT * FROM slots WHERE doctor_id=?", doctor_id)
    need(not slots or any(mins(s["time"]) <= mins(time) < mins(s["time"]) + s["duration"] for s in slots),
         "Doctor is not available then. Slots: " + ", ".join(f"{s['time']} ({s['duration']} min)" for s in slots))
    taken = q("SELECT time FROM appointments WHERE doctor_id=? AND date=? AND id!=? AND status!='Cancelled'", doctor_id, day, skip)
    need(all(abs(mins(t["time"]) - mins(time)) >= 30 for t in taken), "That time is already booked", 409)

def appointments_for(u):
    mine, other = ("patient_id", "doctor_id") if u["role"] == "patient" else ("doctor_id", "patient_id")
    return q(f"SELECT a.*, u.name AS other, u.specialization FROM appointments a JOIN users u ON u.id=a.{other} "
             f"WHERE a.{mine}=? ORDER BY date,time", u["id"])

@app.get("/api/appointments")
@auth()
def list_appointments(u): return jsonify(appointments_for(u))

@app.post("/api/appointments")
@auth("patient")
def book(u):
    d = data()
    need(isinstance(d.get("doctor_id"), (int, str)), "Select a doctor")
    doc = q("SELECT id FROM users WHERE id=? AND role='doctor'", d.get("doctor_id"))
    need(doc, "Select a doctor")
    reason = str(d.get("reason", ""))
    need(10 <= len(reason) <= 500, "Reason must be 10-500 characters")
    check_time(doc[0]["id"], str(d.get("date")), str(d.get("time")))
    return jsonify(id=run("INSERT INTO appointments(patient_id,doctor_id,date,time,reason) VALUES(?,?,?,?,?)",
                          u["id"], doc[0]["id"], d["date"], d["time"], reason))

def owned(u, aid):
    need(isinstance(aid, (int, str)), "Invalid appointment")
    col = "patient_id" if u["role"] == "patient" else "doctor_id"
    rows = q(f"SELECT * FROM appointments WHERE id=? AND {col}=?", aid, u["id"])
    need(rows, "Appointment not found", 404)
    return rows[0]

@app.patch("/api/appointments/<int:aid>")
@auth()
def change(u, aid):
    a = owned(u, aid); d = data()
    need(a["status"] not in ("Cancelled", "Completed"), "This appointment is closed")
    if "date" in d:
        need(u["role"] == "patient", "Only the patient can reschedule", 403)
        check_time(a["doctor_id"], str(d["date"]), str(d.get("time")), aid)
        run("UPDATE appointments SET date=?,time=?,status='Pending' WHERE id=?", d["date"], d["time"], aid)
    else:
        allowed = ["Cancelled"] if u["role"] == "patient" else ["Confirmed", "Completed", "Cancelled"]
        need(d.get("status") in allowed, "Status not allowed", 403)
        need(d["status"] != "Completed" or a["status"] == "Confirmed", "Confirm the appointment first")
        run("UPDATE appointments SET status=? WHERE id=?", d["status"], aid)
    return jsonify(ok=True)

@app.route("/api/appointments/<int:aid>/messages", methods=["GET", "POST"])
@auth()
def chat(u, aid):
    a = owned(u, aid)
    if request.method == "POST":
        need(a["status"] != "Cancelled", "Appointment was cancelled")
        text = str(data().get("text", ""))
        need(0 < len(text) <= 1000, "Message must be 1-1000 characters")
        run("INSERT INTO messages(appointment_id,sender_id,text,created) VALUES(?,?,?,?)",
            aid, u["id"], text, datetime.now().strftime("%H:%M"))
    return jsonify(q("SELECT m.text,m.created,m.sender_id,u.name FROM messages m JOIN users u ON u.id=m.sender_id "
                     "WHERE appointment_id=? ORDER BY m.id", aid))

@app.get("/api/prescriptions")
@auth()
def prescriptions(u):
    col = "patient_id" if u["role"] == "patient" else "doctor_id"
    return jsonify(q(f"SELECT p.*, d.name AS doctor, t.name AS patient FROM prescriptions p "
        f"JOIN appointments a ON a.id=p.appointment_id JOIN users d ON d.id=a.doctor_id "
        f"JOIN users t ON t.id=a.patient_id WHERE a.{col}=? ORDER BY p.id DESC", u["id"]))

@app.post("/api/prescriptions")
@auth("doctor")
def prescribe(u):
    d = data(); a = owned(u, d.get("appointment_id")); text = str(d.get("text", ""))
    need(a["status"] in ("Confirmed", "Completed"), "Confirm the appointment first")
    need(3 <= len(text) <= 500, "Prescription must be 3-500 characters")
    return jsonify(id=run("INSERT INTO prescriptions(appointment_id,text,created) VALUES(?,?,?)",
                          a["id"], text, date.today().isoformat()))

@app.route("/api/slots", methods=["GET", "POST"])
@auth("doctor")
def slots(u):
    if request.method == "POST":
        d = data(); t = str(d.get("time", ""))
        match(r"\d\d:\d\d", t, "Choose a time")
        need("08:00" <= t <= "17:00", "Time must be between 08:00 and 17:00")
        match(r"\d{2,3}", d.get("duration"), "Duration must be 15-540 minutes")
        need(15 <= int(d["duration"]) <= 540, "Duration must be 15-540 minutes")
        run("INSERT INTO slots(doctor_id,time,duration) VALUES(?,?,?)", u["id"], t, int(d["duration"]))
    return jsonify(q("SELECT * FROM slots WHERE doctor_id=? ORDER BY time", u["id"]))

@app.delete("/api/slots/<int:sid>")
@auth("doctor")
def delete_slot(u, sid):
    run("DELETE FROM slots WHERE id=? AND doctor_id=?", sid, u["id"]); return jsonify(ok=True)

@app.post("/api/assistant")
def ask():
    msgs = data().get("messages")
    need(isinstance(msgs, list) and msgs, "No message")
    msgs = [{"role": m.get("role"), "content": str(m.get("content", ""))[:1000]} for m in msgs[-9:] if isinstance(m, dict)]
    while msgs and msgs[0]["role"] != "user": msgs.pop(0)
    need(msgs and msgs[-1]["role"] == "user" and all(m["role"] in ("user", "assistant") and m["content"] for m in msgs), "Invalid messages")
    u = current()
    docs = q("SELECT name,specialization,fee FROM users WHERE role='doctor' LIMIT 30")
    ctx = f"Today: {date.today()}\nUser role: {u['role'] if u else 'not logged in'}\nDoctors (fee RM): " + \
          "; ".join(f"{d['name']}, {d['specialization']}, {d['fee']}" for d in docs)
    if u:  # only scheduling data is shared with the AI, no names of patients or medical notes
        ctx += "\nTheir appointments: " + "; ".join(f"{a['date']} {a['time']} {a['status']}" for a in appointments_for(u)[-5:])
    return jsonify(reply=assistant.reply(msgs, ctx))

@app.get("/")
def home(): return redirect("/index.html")

@app.get("/<path:name>")
def files(name):
    guard = {"patient-dashboard.html": "patient", "doctor-dashboard.html": "doctor"}.get(name)
    u = current()
    if guard and (not u or u["role"] != guard): return redirect("/index.html")
    return send_from_directory(os.path.join(BASE, "static"), name)

init_db()
if __name__ == "__main__":
    app.run(port=5000, debug=os.getenv("FLASK_DEBUG") == "1")
