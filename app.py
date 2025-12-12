from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "change_this_to_a_random_secret"  
BASE_DIR = os.path.dirname(__file__)
DB_PATH = os.path.join(BASE_DIR, "hospital.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    # users table (admin)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password_hash TEXT
    )""")
    # doctors
    cur.execute("""
    CREATE TABLE IF NOT EXISTS doctors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        speciality TEXT,
        phone TEXT,
        email TEXT
    )""")
    # patients
    cur.execute("""
    CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        age INTEGER,
        gender TEXT,
        phone TEXT,
        address TEXT
    )""")
    # appointments
    cur.execute("""
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER,
        doctor_id INTEGER,
        appointment_datetime TEXT,
        notes TEXT,
        status TEXT DEFAULT 'scheduled',
        FOREIGN KEY(patient_id) REFERENCES patients(id),
        FOREIGN KEY(doctor_id) REFERENCES doctors(id)
    )""")
    # bills
    cur.execute("""
    CREATE TABLE IF NOT EXISTS bills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER,
        appointment_id INTEGER,
        amount REAL,
        details TEXT,
        created_at TEXT,
        FOREIGN KEY(patient_id) REFERENCES patients(id),
        FOREIGN KEY(appointment_id) REFERENCES appointments(id)
    )""")
    conn.commit()
    # create default admin if not exists
    cur.execute("SELECT * FROM users WHERE username = ?", ("admin",))
    if not cur.fetchone():
        cur.execute("INSERT INTO users (username, password_hash) VALUES (?,?)",
                    ("admin", generate_password_hash("admin123")))
        conn.commit()
    conn.close()

init_db()

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = cur.fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user"] = username
            return redirect(url_for("dashboard"))
        flash("Invalid username or password", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

@app.route("/")
@login_required
def dashboard():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM doctors")
    doctors_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM patients")
    patients_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM appointments WHERE status='scheduled'")
    appointments_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM bills")
    bills_count = cur.fetchone()[0]
    # appointments per day (last 14 days)
    cur.execute("""
        SELECT DATE(appointment_datetime) as day, COUNT(*) as cnt
        FROM appointments
        WHERE appointment_datetime IS NOT NULL
        GROUP BY DATE(appointment_datetime)
        ORDER BY DATE(appointment_datetime) DESC
        LIMIT 14
    """)
    rows = cur.fetchall()
    conn.close()
    # convert to lists and ensure chronological order
    rows = list(reversed(rows))
    days = [r["day"] for r in rows]
    counts = [r["cnt"] for r in rows]
    return render_template("dashboard.html",
                           doctors_count=doctors_count,
                           patients_count=patients_count,
                           appointments_count=appointments_count,
                           bills_count=bills_count,
                           chart_days=days,
                           chart_counts=counts)

@app.route("/doctors")
@login_required
def doctors():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM doctors ORDER BY name")
    docs = cur.fetchall()
    conn.close()
    return render_template("doctors.html", doctors=docs)

@app.route("/doctors/add", methods=["GET","POST"])
@login_required
def add_doctor():
    if request.method == "POST":
        name = request.form["name"].strip()
        speciality = request.form["speciality"].strip()
        phone = request.form["phone"].strip()
        email = request.form["email"].strip()
        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO doctors (name, speciality, phone, email) VALUES (?,?,?,?)",
                    (name, speciality, phone, email))
        conn.commit()
        conn.close()
        return redirect(url_for("doctors"))
    return render_template("add_doctor.html")

@app.route("/doctors/edit/<int:doc_id>", methods=["GET","POST"])
@login_required
def edit_doctor(doc_id):
    conn = get_db()
    cur = conn.cursor()
    if request.method == "POST":
        name = request.form["name"].strip()
        speciality = request.form["speciality"].strip()
        phone = request.form["phone"].strip()
        email = request.form["email"].strip()
        cur.execute("UPDATE doctors SET name=?, speciality=?, phone=?, email=? WHERE id=?",
                    (name, speciality, phone, email, doc_id))
        conn.commit()
        conn.close()
        return redirect(url_for("doctors"))
    cur.execute("SELECT * FROM doctors WHERE id=?", (doc_id,))
    doc = cur.fetchone()
    conn.close()
    if not doc:
        flash("Doctor not found", "warning")
        return redirect(url_for("doctors"))
    return render_template("edit_doctor.html", doc=doc)

@app.route("/doctors/delete/<int:doc_id>")
@login_required
def delete_doctor(doc_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM doctors WHERE id=?", (doc_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("doctors"))

# ----------------------------
# Patients CRUD
# ----------------------------
@app.route("/patients")
@login_required
def patients():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM patients ORDER BY name")
    patients = cur.fetchall()
    conn.close()
    return render_template("patients.html", patients=patients)

@app.route("/patients/add", methods=["GET","POST"])
@login_required
def add_patient():
    if request.method == "POST":
        name = request.form["name"].strip()
        age = int(request.form["age"])
        gender = request.form["gender"]
        phone = request.form["phone"].strip()
        address = request.form["address"].strip()
        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO patients (name, age, gender, phone, address) VALUES (?,?,?,?,?)",
                    (name, age, gender, phone, address))
        conn.commit()
        conn.close()
        return redirect(url_for("patients"))
    return render_template("add_patient.html")

@app.route("/patients/edit/<int:pid>", methods=["GET","POST"])
@login_required
def edit_patient(pid):
    conn = get_db()
    cur = conn.cursor()
    if request.method == "POST":
        name = request.form["name"].strip()
        age = int(request.form["age"])
        gender = request.form["gender"]
        phone = request.form["phone"].strip()
        address = request.form["address"].strip()
        cur.execute("UPDATE patients SET name=?, age=?, gender=?, phone=?, address=? WHERE id=?",
                    (name, age, gender, phone, address, pid))
        conn.commit()
        conn.close()
        return redirect(url_for("patients"))
    cur.execute("SELECT * FROM patients WHERE id=?", (pid,))
    p = cur.fetchone()
    conn.close()
    if not p:
        flash("Patient not found", "warning")
        return redirect(url_for("patients"))
    return render_template("edit_patient.html", p=p)

@app.route("/patients/delete/<int:pid>")
@login_required
def delete_patient(pid):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM patients WHERE id=?", (pid,))
    conn.commit()
    conn.close()
    return redirect(url_for("patients"))


# --- Robust Appointments handlers (paste into app.py, replacing old ones) ---
from datetime import datetime

@app.route("/appointments")
@login_required
def appointments():
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT a.id, a.appointment_datetime, a.status, a.notes,
                   p.name AS patient_name, d.name AS doctor_name, p.id as patient_id, d.id as doctor_id
            FROM appointments a
            LEFT JOIN patients p ON a.patient_id = p.id
            LEFT JOIN doctors d ON a.doctor_id = d.id
            ORDER BY a.appointment_datetime DESC
        """)
        appts = cur.fetchall()
    except Exception as e:
        conn.close()
        flash("Error loading appointments: " + str(e), "danger")
        return render_template("appointments.html", appointments=[], patients=[], doctors=[])

    # load patients & doctors for the add form (may be empty)
    try:
        cur.execute("SELECT id, name FROM patients ORDER BY name")
        patients_list = cur.fetchall()
    except:
        patients_list = []
    try:
        cur.execute("SELECT id, name, speciality FROM doctors ORDER BY name")
        doctors_list = cur.fetchall()
    except:
        doctors_list = []
    conn.close()

    # If no doctors or no patients, show a notice in the template
    return render_template("appointments.html", appointments=appts,
                           patients=patients_list, doctors=doctors_list)


@app.route("/appointments/add", methods=["GET","POST"])
@login_required
def add_appointment():
    conn = get_db()
    cur = conn.cursor()
    if request.method == "POST":
        # Validate inputs
        patient_id = request.form.get("patient_id", "").strip()
        doctor_id = request.form.get("doctor_id", "").strip()
        dt_raw = request.form.get("appointment_datetime", "").strip()
        notes = request.form.get("notes", "").strip()

        if not patient_id or not doctor_id:
            flash("Please select both a patient and a doctor.", "warning")
            conn.close()
            return redirect(url_for("appointments"))

        if not dt_raw:
            flash("Please provide date & time for the appointment.", "warning")
            conn.close()
            return redirect(url_for("appointments"))

        # Try multiple parse strategies to be tolerant
        appointment_str = None
        parse_errors = []
        formats_to_try = [
            "%Y-%m-%dT%H:%M",       # datetime-local from browsers (e.g. 2025-12-12T13:30)
            "%Y-%m-%d %H:%M:%S",    # ISO with seconds
            "%Y-%m-%d %H:%M",       # Common variant
            "%Y-%m-%dT%H:%M:%S"     # Another variant
        ]
        for fmt in formats_to_try:
            try:
                dt = datetime.strptime(dt_raw, fmt)
                appointment_str = dt.isoformat(sep=' ')
                break
            except Exception as ex:
                parse_errors.append(str(ex))
        # Last attempt: Python 3.7+ fromisoformat (works with many ISO strings)
        if not appointment_str:
            try:
                dt = datetime.fromisoformat(dt_raw)
                appointment_str = dt.isoformat(sep=' ')
            except Exception as ex:
                parse_errors.append(str(ex))

        if not appointment_str:
            flash("Invalid date/time format. Try selecting from the date picker. (Details: {})".format(parse_errors[0] if parse_errors else "unknown"), "danger")
            conn.close()
            return redirect(url_for("appointments"))

        # Insert
          


@app.route("/appointments/cancel/<int:aid>")
@login_required
def cancel_appointment(aid):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE appointments SET status='cancelled' WHERE id=?", (aid,))
        conn.commit()
        flash("Appointment cancelled.", "info")
    except Exception as e:
        conn.rollback()
        flash("Failed to cancel appointment: " + str(e), "danger")
    finally:
        conn.close()
    return redirect(url_for("appointments"))
# --- End of replacements ---

@app.route("/billing")
@login_required
def billing():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT b.*, p.name as patient_name
        FROM bills b
        LEFT JOIN patients p ON b.patient_id = p.id
        ORDER BY b.created_at DESC
    """)
    bills = cur.fetchall()
    # for generate bill form
    cur.execute("SELECT id, name FROM patients ORDER BY name")
    patients_list = cur.fetchall()
    conn.close()
    return render_template("billing.html", bills=bills, patients=patients_list)

@app.route("/billing/generate", methods=["POST"])
@login_required
def generate_bill():
    patient_id = int(request.form["patient_id"])
    appointment_id = request.form.get("appointment_id") or None
    try:
        amount = float(request.form["amount"])
    except:
        flash("Invalid amount", "danger")
        return redirect(url_for("billing"))
    details = request.form.get("details", "")
    created_at = datetime.now().isoformat(sep=' ')
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO bills (patient_id, appointment_id, amount, details, created_at) VALUES (?,?,?,?,?)",
                (patient_id, appointment_id, amount, details, created_at))
    conn.commit()
    conn.close()
    flash("Bill generated", "success")
    return redirect(url_for("billing"))


@app.route("/api/doctors")
def api_doctors():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, name, speciality, phone, email FROM doctors")
    rows = cur.fetchall()
    conn.close()
    doctors = [dict(r) for r in map(dict, rows)]
    return jsonify(doctors)

@app.route("/api/patients")
def api_patients():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, name, age, gender, phone, address FROM patients")
    rows = cur.fetchall()
    conn.close()
    patients = [dict(r) for r in map(dict, rows)]
    return jsonify(patients)

@app.route("/api/appointments")
def api_appointments():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT a.id, a.appointment_datetime, a.status, p.name as patient, d.name as doctor
        FROM appointments a
        LEFT JOIN patients p ON a.patient_id = p.id
        LEFT JOIN doctors d ON a.doctor_id = d.id
        ORDER BY a.appointment_datetime DESC
        LIMIT 100
    """)
    rows = cur.fetchall()
    conn.close()
    appts = [dict(r) for r in map(dict, rows)]
    return jsonify(appts)


if __name__ == "__main__":
    app.run(debug=True)