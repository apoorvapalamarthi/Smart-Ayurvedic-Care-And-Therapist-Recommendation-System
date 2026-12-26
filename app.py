from flask import Flask, abort, render_template, request, redirect, url_for, session, flash
from pymongo import MongoClient, ASCENDING
from pymongo.errors import DuplicateKeyError, PyMongoError
from bson import ObjectId
from werkzeug.security import check_password_hash, generate_password_hash
from dotenv import load_dotenv
import csv
import os
from threading import Lock
from datetime import date, datetime

load_dotenv()

app = Flask(__name__)
app.config["DEBUG"] = False
secret_key = os.environ.get("FLASK_SECRET_KEY")
if not secret_key or len(secret_key) < 32:
    raise RuntimeError("Set FLASK_SECRET_KEY to a randomly generated value of at least 32 characters.")
app.secret_key = secret_key

# ---------- MONGODB CONNECTION ----------
client = None
db     = None
_db_init_lock = Lock()

users_col            = None
doctors_col          = None
therapists_col       = None
admins_col           = None
appointments_col     = None
doctor_slots_col     = None
therapy_sessions_col = None
therapist_slots_col  = None

def init_db():
    global client, db
    global users_col, doctors_col, therapists_col, admins_col
    global appointments_col, doctor_slots_col, therapy_sessions_col
    global therapist_slots_col

    with _db_init_lock:
        if users_col is not None:
            return

        new_client = MongoClient(
            os.environ.get("MONGODB_URI", "mongodb://localhost:27017/"),
            serverSelectionTimeoutMS=5000
        )
        new_db = new_client[os.environ.get("MONGODB_DATABASE", "ayurvedic_care_db")]
        new_users = new_db["users"]
        new_doctors = new_db["doctors"]
        new_therapists = new_db["therapists"]
        new_admins = new_db["admins"]
        new_appointments = new_db["appointments"]
        new_doctor_slots = new_db["doctor_slots"]
        new_therapy_sessions = new_db["therapy_sessions"]
        new_therapist_slots = new_db["therapist_slots"]
        initialized = False
        try:
            new_users.create_index([("email", ASCENDING)], unique=True)
            new_doctors.create_index([("email", ASCENDING)], unique=True)
            new_therapists.create_index([("email", ASCENDING)], unique=True)
            new_admins.create_index([("username", ASCENDING)], unique=True)
            new_doctor_slots.create_index(
                [("doctor_id", ASCENDING), ("date", ASCENDING), ("time", ASCENDING)],
                unique=True
            )
            new_therapist_slots.create_index(
                [
                    ("therapist_id", ASCENDING),
                    ("date", ASCENDING),
                    ("start_time", ASCENDING),
                    ("end_time", ASCENDING)
                ],
                unique=True
            )
            if new_admins.count_documents({}) == 0:
                username = os.environ.get("AYUR_ADMIN_USERNAME", "").strip()
                password = os.environ.get("AYUR_ADMIN_PASSWORD", "")
                if not username or len(password) < 12:
                    raise RuntimeError(
                        "An empty admins collection requires AYUR_ADMIN_USERNAME and "
                        "AYUR_ADMIN_PASSWORD (at least 12 characters)."
                    )
                new_admins.insert_one({
                    "username": username,
                    "password": generate_password_hash(password, method="scrypt"),
                    "role": "admin"
                })

            client = new_client
            db = new_db
            users_col = new_users
            doctors_col = new_doctors
            therapists_col = new_therapists
            admins_col = new_admins
            appointments_col = new_appointments
            doctor_slots_col = new_doctor_slots
            therapy_sessions_col = new_therapy_sessions
            therapist_slots_col = new_therapist_slots
            initialized = True
        finally:
            if not initialized:
                new_client.close()


_DATABASE_ENDPOINTS = {
    "register", "login", "user_dashboard", "book_appointment",
    "doctor_dashboard", "accept_appointment", "reject_appointment",
    "diagnose", "complete_appointment", "add_slot", "delete_slot",
    "therapist_dashboard", "start_therapy", "complete_therapy",
    "assign_sessions", "mark_session", "update_appointment",
    "admin_dashboard", "delete_user", "add_therapist_slot",
    "delete_therapist_slot", "book_therapist_slot"
}


@app.before_request
def ensure_database_initialized():
    if request.endpoint in _DATABASE_ENDPOINTS and users_col is None:
        init_db()


def _object_id(value):
    if not ObjectId.is_valid(value):
        abort(404)
    return ObjectId(value)


def _authorized_appointment_update(query, update):
    result = appointments_col.update_one(query, update)
    if result.matched_count != 1:
        abort(404)
    return result


def _pending_for_doctor_query(doctor_id, doctor_name):
    eligible = [{"requested_doctor_id": doctor_id}]
    if doctors_col.count_documents({"name": doctor_name}) == 1:
        eligible.append({
            "requested_doctor_id": {"$exists": False},
            "doctor_name": doctor_name
        })
    eligible.extend([
        {
            "requested_doctor_id": {"$exists": False},
            "doctor_name": ""
        },
        {
            "requested_doctor_id": {"$exists": False},
            "doctor_name": {"$exists": False}
        }
    ])
    return {"status": "Pending", "$or": eligible}


# ---------- HELPER ----------
def to_list(cursor):
    result = []
    for doc in cursor:
        doc["id"] = str(doc["_id"])
        result.append(doc)
    return result

# ---------- RECOMMENDATION LOGIC ----------
def load_symptoms():
    data = {}
    path = os.path.join("datasets", "symptoms_dataset.csv")
    with open(path, newline='') as f:
        for row in csv.DictReader(f):
            data[row["symptom"].lower()] = row
    return data

def recommend(symptom, body_part, pain_level):
    symptoms_db = load_symptoms()
    key = symptom.lower().strip()
    if key in symptoms_db:
        return symptoms_db[key]
    for k, v in symptoms_db.items():
        if v["body_part"].lower() == body_part.lower():
            return v
    return {
        "recommended_doctor":    "General Ayurvedic Physician",
        "recommended_therapist": "General Therapist",
        "recommended_therapy":   "Abhyanga Oil Massage"
    }

# ═══════════════════════════════════════════════
#  GENERAL ROUTES
# ═══════════════════════════════════════════════
@app.route("/")
def index():
    return render_template("splash.html")

@app.route("/home")
def home():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name     = request.form.get("name", "").strip()
        email    = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        phone    = request.form.get("phone", "")
        role     = request.form["role"]
        if not name or not email or not password:
            flash("Name, email, and password are required.", "error")
            return render_template("register.html")
        if role not in {"user", "doctor", "therapist"}:
            flash("Invalid account type.", "error")
            return render_template("register.html")
        password_hash = generate_password_hash(password, method="scrypt")
        try:
            if role == "user":
                users_col.insert_one({
                    "name": name, "email": email,
                    "password": password_hash, "phone": phone, "role": "user"
                })
            elif role == "doctor":
                doctors_col.insert_one({
                    "name": name, "email": email, "password": password_hash,
                    "specialization": request.form.get("specialization", ""),
                    "role": "doctor"
                })
            elif role == "therapist":
                therapists_col.insert_one({
                    "name": name, "email": email, "password": password_hash,
                    "therapy_type": request.form.get("therapy_type", ""),
                    "role": "therapist"
                })
            flash("Registration successful! Please login.", "success")
            return redirect(url_for("login"))
        except DuplicateKeyError:
            flash("Email already registered.", "error")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identity = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "")
        collections = {
            "user": (users_col, "email"),
            "doctor": (doctors_col, "email"),
            "therapist": (therapists_col, "email"),
            "admin": (admins_col, "username")
        }
        account = collections.get(role)
        user = account[0].find_one({account[1]: identity}) if account and identity else None
        if user and check_password_hash(user.get("password", ""), password):
            session.clear()
            session["user_id"] = str(user["_id"])
            session["role"]    = role
            session["name"]    = user.get("name") or user.get("username")
            return redirect(url_for(f"{role}_dashboard"))
        flash("Invalid credentials.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ═══════════════════════════════════════════════
#  USER DASHBOARD
# ═══════════════════════════════════════════════
@app.route("/user_dashboard", methods=["GET", "POST"])
def user_dashboard():
    if session.get("role") != "user":
        return redirect(url_for("login"))
    result = None
    if request.method == "POST" and "symptom" in request.form:
        symptom    = request.form["symptom"]
        body_part  = request.form["body_part"]
        pain_level = request.form["pain_level"]
        result = recommend(symptom, body_part, pain_level)
        result["symptom"] = symptom
    appointments = to_list(
        appointments_col.find({"patient_id": session["user_id"]})
    )
    doctors = to_list(doctors_col.find({}, {"name": 1, "specialization": 1, "_id": 1}))
    doctor_slots = to_list(
        doctor_slots_col.find({"status": "free"}).sort([
            ("date", ASCENDING),
            ("time", ASCENDING)
        ])
    )
    therapists = to_list(therapists_col.find({}, {"name": 1, "therapy_type": 1, "_id": 1}))
    therapist_slots = to_list(therapist_slots_col.find({"status": "Available"}).sort([
        ("date", ASCENDING),
        ("start_time", ASCENDING)
    ]))
    therapy_progress = to_list(
        therapy_sessions_col.find({"patient_id": session["user_id"]})
    )
    return render_template("user_dashboard.html",
                           result=result,
                           appointments=appointments,
                           doctors=doctors,
                           doctor_slots=doctor_slots,
                           therapists=therapists,
                           therapist_slots=therapist_slots,
                           therapy_progress=therapy_progress)

# ── Step 1: Patient submits appointment request ──
@app.route("/book_appointment", methods=["POST"])
def book_appointment():
    if session.get("role") != "user":
        return redirect(url_for("login"))
    patient_id = session.get("user_id", "")
    doctor_id = request.form.get("doctor_id", "").strip()
    slot_id = request.form.get("slot_id", "").strip()
    if not ObjectId.is_valid(patient_id) or not ObjectId.is_valid(doctor_id):
        flash("Please select a valid doctor.", "error")
        return redirect(url_for("user_dashboard"))
    doctor = doctors_col.find_one({"_id": ObjectId(doctor_id)})
    patient = users_col.find_one({"_id": ObjectId(patient_id)})
    patient_name = request.form.get("patient_name", "").strip()
    symptom = request.form.get("symptom", "").strip()
    phone_number = request.form.get("phone_number", "").strip()
    address = request.form.get("address", "").strip()
    if not doctor or not patient or not all((patient_name, symptom, phone_number, address)):
        flash("Please complete all appointment details.", "error")
        return redirect(url_for("user_dashboard"))

    if slot_id:
        if not ObjectId.is_valid(slot_id):
            flash("Please select a valid doctor slot.", "error")
            return redirect(url_for("user_dashboard"))
        slot = doctor_slots_col.find_one_and_update(
            {
                "_id": ObjectId(slot_id),
                "doctor_id": doctor_id,
                "status": "free"
            },
            {"$set": {"status": "booked"}},
            return_document=False
        )
        if not slot:
            flash("That doctor slot is no longer available.", "error")
            return redirect(url_for("user_dashboard"))
        appointment_status = "Approved"
        appointment_date = slot["date"]
        appointment_time = slot["time"]
    else:
        appointment_status = "Pending"
        appointment_date = None
        appointment_time = None

    appointment = {
        "patient_id":       session["user_id"],
        "patient_name":     patient_name or patient.get("name", ""),
        "symptom":          symptom,
        "phone_number":     phone_number,
        "address":          address,
        "requested_doctor_id": doctor_id,
        "doctor_name":      doctor.get("name", ""),
        "doctor_id":        doctor_id if slot_id else "",
        "appointment_date": appointment_date,
        "appointment_time": appointment_time,
        "doctor_slot_id":   str(slot["_id"]) if slot_id else "",
        "diagnosis":        "",
        "medicine":         "",
        "therapy_type":     "",
        "therapist_name":   "",
        "doctor_notes":     "",
        "therapy_notes":    "",
        "recovery_status":  "",
        "status":           appointment_status
    }

    try:
        appointments_col.insert_one(appointment)
    except PyMongoError:
        if slot_id:
            doctor_slots_col.update_one(
                {"_id": ObjectId(slot_id), "status": "booked"},
                {"$set": {"status": "free"}}
            )
        flash("The appointment could not be booked. Please try again.", "error")
        return redirect(url_for("user_dashboard"))

    if slot_id:
        flash("Doctor appointment booked successfully.", "success")
    else:
        flash("Appointment request submitted! Waiting for doctor approval.", "success")
    return redirect(url_for("user_dashboard"))

@app.route("/book_therapist_slot", methods=["POST"])
def book_therapist_slot():
    if session.get("role") != "user":
        return redirect(url_for("login"))

    patient_id = session.get("user_id", "")
    slot_id = request.form.get("slot_id", "").strip()
    symptom = request.form.get("symptom", "").strip()
    phone_number = request.form.get("phone_number", "").strip()
    address = request.form.get("address", "").strip()
    if not ObjectId.is_valid(patient_id) or not ObjectId.is_valid(slot_id):
        flash("Please select a valid therapist slot.", "error")
        return redirect(url_for("user_dashboard"))
    if not all((symptom, phone_number, address)):
        flash("Symptom, phone number, and address are required.", "error")
        return redirect(url_for("user_dashboard"))

    patient = users_col.find_one({"_id": ObjectId(patient_id)})
    if not patient:
        abort(404)

    slot = therapist_slots_col.find_one_and_update(
        {
            "_id": ObjectId(slot_id),
            "status": "Available"
        },
        {"$set": {"status": "Booked"}},
        return_document=False
    )
    if not slot:
        flash("That therapist slot is no longer available.", "error")
        return redirect(url_for("user_dashboard"))

    therapist = therapists_col.find_one({"_id": ObjectId(slot["therapist_id"])})
    if not therapist:
        therapist_slots_col.update_one(
            {"_id": ObjectId(slot_id), "status": "Booked"},
            {"$set": {"status": "Available"}}
        )
        abort(404)

    try:
        appointment = {
            "patient_id": patient_id,
            "patient_name": patient.get("name", ""),
            "symptom": symptom,
            "phone_number": phone_number,
            "address": address,
            "therapist_slot_id": str(slot["_id"]),
            "therapist_id": slot["therapist_id"],
            "therapist_name": therapist.get("name", slot.get("therapist_name", "")),
            "therapy_type": therapist.get("therapy_type", ""),
            "appointment_date": slot["date"],
            "appointment_time": f'{slot["start_time"]}-{slot["end_time"]}',
            "diagnosis": "",
            "medicine": "",
            "doctor_name": "",
            "doctor_notes": "",
            "therapy_notes": "",
            "recovery_status": "",
            "status": "Therapy Recommended"
        }
        appointments_col.insert_one(appointment)
    except PyMongoError:
        therapist_slots_col.update_one(
            {"_id": ObjectId(slot_id), "status": "Booked"},
            {"$set": {"status": "Available"}}
        )
        flash("The therapist slot could not be booked. Please try again.", "error")
        return redirect(url_for("user_dashboard"))

    flash("Therapy slot booked successfully.", "success")
    return redirect(url_for("user_dashboard"))

# ═══════════════════════════════════════════════
#  DOCTOR DASHBOARD
# ═══════════════════════════════════════════════
@app.route("/doctor_dashboard")
def doctor_dashboard():
    if session.get("role") != "doctor":
        return redirect(url_for("login"))
    doc_id   = session["user_id"]
    doc_name = session["name"]
    pending = to_list(appointments_col.find(_pending_for_doctor_query(doc_id, doc_name)))
    approved           = to_list(appointments_col.find({"doctor_id": doc_id, "status": "Approved"}))
    therapy_recommended = to_list(appointments_col.find({"doctor_id": doc_id, "status": "Therapy Recommended"}))
    completed          = to_list(appointments_col.find({"doctor_id": doc_id, "status": "Completed"}))
    all_slots          = to_list(doctor_slots_col.find({"doctor_id": doc_id}))
    free_slots         = [s for s in all_slots if s["status"] == "free"]
    # All registered therapists for the consultation form dropdown
    # NOTE: do NOT exclude _id here — to_list() needs it to set doc["id"]
    therapists         = to_list(therapists_col.find({}, {"name": 1, "therapy_type": 1}))
    return render_template("doctor_dashboard.html",
        pending=pending,
        approved=approved,
        therapy_recommended=therapy_recommended,
        completed=completed,
        all_slots=all_slots,
        free_slots=free_slots,
        therapists=therapists
    )

# ── Step 2a: Doctor approves → sets date + time ──
@app.route("/accept_appointment/<string:appt_id>", methods=["POST"])
def accept_appointment(appt_id):
    if session.get("role") != "doctor":
        return redirect(url_for("login"))
    appt_date = request.form.get("appointment_date", "").strip()
    appt_time = request.form.get("appointment_time", "").strip()
    if not appt_date or not appt_time:
        flash("Please provide both date and time.", "error")
        return redirect(url_for("doctor_dashboard"))
    doctor_id = session["user_id"]
    doctor_name = session["name"]
    _authorized_appointment_update(
        {"_id": _object_id(appt_id), **_pending_for_doctor_query(doctor_id, doctor_name)},
        {"$set": {
            "doctor_id":        doctor_id,
            "doctor_name":      doctor_name,
            "appointment_date": appt_date,
            "appointment_time": appt_time,
            "status":           "Approved"
        }}
    )
    flash(f"Appointment approved for {appt_date} at {appt_time}.", "success")
    return redirect(url_for("doctor_dashboard"))

# ── Step 2b: Doctor rejects a pending request ──
@app.route("/reject_appointment/<string:appt_id>", methods=["POST"])
def reject_appointment(appt_id):
    if session.get("role") != "doctor":
        return redirect(url_for("login"))
    doctor_id = session["user_id"]
    doctor_name = session["name"]
    _authorized_appointment_update(
        {"_id": _object_id(appt_id), **_pending_for_doctor_query(doctor_id, doctor_name)},
        {"$set": {"status": "Rejected"}}
    )
    flash("Appointment request rejected.", "success")
    return redirect(url_for("doctor_dashboard"))

# ── Step 3: Doctor submits consultation report + recommends therapist ──
@app.route("/diagnose/<string:appt_id>", methods=["POST"])
def diagnose(appt_id):
    if session.get("role") != "doctor":
        return redirect(url_for("login"))
    therapist_id = request.form.get("therapist_id", "").strip()
    therapist = None
    if therapist_id:
        if not ObjectId.is_valid(therapist_id):
            abort(400)
        therapist = therapists_col.find_one({"_id": ObjectId(therapist_id)})
        if not therapist:
            abort(400)
    else:
        legacy_name = request.form.get("therapist_name", "").strip()
        if legacy_name:
            matches = list(therapists_col.find({"name": legacy_name}).limit(2))
            if len(matches) != 1:
                abort(400)
            therapist = matches[0]
            therapist_id = str(therapist["_id"])

    therapist_name = therapist.get("name", "") if therapist else ""
    _authorized_appointment_update(
        {
            "_id": _object_id(appt_id),
            "doctor_id": session["user_id"],
            "status": {"$in": ["Approved", "Therapy Recommended"]}
        },
        {"$set": {
            "diagnosis":       request.form.get("diagnosis", "").strip(),
            "medicine":        request.form.get("medicine", "").strip(),
            "therapy_type":    request.form.get("therapy_type", "").strip(),
            "therapist_name":  therapist_name,
            "therapist_id":    therapist_id,
            "doctor_notes":    request.form.get("doctor_notes", "").strip(),
            "recovery_status": request.form.get("recovery_status", "").strip(),
            "status": "Therapy Recommended" if therapist_name else "Approved"
        }}
    )
    flash("Consultation report saved." + (
        f" Therapist {therapist_name} has been assigned." if therapist_name else ""
    ), "success")
    return redirect(url_for("doctor_dashboard"))

# ── Doctor marks appointment as Completed ──
@app.route("/complete_appointment/<string:appt_id>", methods=["POST"])
def complete_appointment(appt_id):
    if session.get("role") != "doctor":
        return redirect(url_for("login"))
    _authorized_appointment_update(
        {
            "_id": _object_id(appt_id),
            "doctor_id": session["user_id"],
            "status": {"$in": ["Approved", "Therapy Recommended", "In Therapy"]}
        },
        {"$set": {"status": "Completed"}}
    )
    flash("Appointment marked as completed.", "success")
    return redirect(url_for("doctor_dashboard"))

# ── Slot management ──
@app.route("/add_slot", methods=["POST"])
def add_slot():
    if session.get("role") != "doctor":
        return redirect(url_for("login"))
    date = request.form["slot_date"].strip()
    time = request.form["slot_time"].strip()
    if not date or not time:
        flash("Date and time are required.", "error")
        return redirect(url_for("doctor_dashboard"))
    try:
        doctor_slots_col.insert_one({
            "doctor_id":   session["user_id"],
            "doctor_name": session["name"],
            "date":        date,
            "time":        time,
            "status":      "free"
        })
        flash("Slot added successfully.", "success")
    except DuplicateKeyError:
        flash("That slot already exists.", "error")
    return redirect(url_for("doctor_dashboard"))

@app.route("/delete_slot/<string:slot_id>")
def delete_slot(slot_id):
    if session.get("role") != "doctor":
        return redirect(url_for("login"))
    doctor_slots_col.delete_one({
        "_id":       _object_id(slot_id),
        "doctor_id": session["user_id"],
        "status":    "free"
    })
    flash("Slot removed.", "success")
    return redirect(url_for("doctor_dashboard"))

# ── Therapist availability management (separate from doctor slots) ──
@app.route("/add_therapist_slot", methods=["POST"])
def add_therapist_slot():
    if session.get("role") != "therapist":
        return redirect(url_for("login"))

    slot_date = request.form.get("slot_date", "").strip()
    start_time = request.form.get("start_time", "").strip()
    end_time = request.form.get("end_time", "").strip()
    if not slot_date or not start_time or not end_time:
        flash("Date, start time, and end time are required.", "error")
        return redirect(url_for("therapist_dashboard"))

    try:
        selected_date = datetime.strptime(slot_date, "%Y-%m-%d").date()
        start = datetime.strptime(start_time, "%H:%M").time()
        end = datetime.strptime(end_time, "%H:%M").time()
    except ValueError:
        flash("Please enter a valid date and time.", "error")
        return redirect(url_for("therapist_dashboard"))

    if selected_date < date.today():
        flash("You cannot add availability in the past.", "error")
        return redirect(url_for("therapist_dashboard"))
    if start >= end:
        flash("End time must be after start time.", "error")
        return redirect(url_for("therapist_dashboard"))

    therapist_id = session["user_id"]
    overlapping = therapist_slots_col.find_one({
        "therapist_id": therapist_id,
        "date": slot_date,
        "start_time": {"$lt": end_time},
        "end_time": {"$gt": start_time}
    })
    if overlapping:
        flash("This time overlaps an existing availability slot.", "error")
        return redirect(url_for("therapist_dashboard"))

    try:
        therapist_slots_col.insert_one({
            "therapist_id": therapist_id,
            "therapist_name": session["name"],
            "date": slot_date,
            "start_time": start_time,
            "end_time": end_time,
            "status": "Available"
        })
        flash("Availability slot added successfully.", "success")
    except DuplicateKeyError:
        flash("That availability slot already exists.", "error")
    return redirect(url_for("therapist_dashboard"))

@app.route("/delete_therapist_slot/<string:slot_id>", methods=["POST"])
def delete_therapist_slot(slot_id):
    if session.get("role") != "therapist":
        return redirect(url_for("login"))
    result = therapist_slots_col.delete_one({
        "_id": _object_id(slot_id),
        "therapist_id": session["user_id"],
        "status": "Available"
    })
    if result.deleted_count == 1:
        flash("Availability slot removed.", "success")
    else:
        flash("Only your available, unbooked slots can be removed.", "error")
    return redirect(url_for("therapist_dashboard"))

# ── Pain level → recommended sessions helper ──
# Ranges: mild 1-3, moderate 4-6, severe 7-10
SESSION_MAP    = {"mild": 2, "moderate": 5, "severe": 8}
SESSION_RANGES = {"mild": (1, 3), "moderate": (4, 6), "severe": (7, 10)}

THERAPY_TYPES = [
    "Abhyanga", "Panchakarma", "Shirodhara", "Kati Basti",
    "Janu Basti", "Greeva Basti", "Lepam", "Virechana"
]

def recommended_sessions(pain_level):
    """Return the midpoint recommended sessions for a pain level."""
    return SESSION_MAP.get((pain_level or "").lower(), 5)

# ═══════════════════════════════════════════════
#  THERAPIST DASHBOARD
# ═══════════════════════════════════════════════
@app.route("/therapist_dashboard")
def therapist_dashboard():
    if session.get("role") != "therapist":
        return redirect(url_for("login"))
    t_id   = session["user_id"]

    assigned   = to_list(appointments_col.find(
        {"therapist_id": t_id, "status": "Therapy Recommended"}
    ))
    in_therapy = to_list(appointments_col.find(
        {"therapist_id": t_id, "status": "In Therapy"}
    ))
    completed  = to_list(appointments_col.find(
        {"therapist_id": t_id, "status": "Completed"}
    ))
    therapist_slots = to_list(
        therapist_slots_col.find({"therapist_id": t_id}).sort([
            ("date", ASCENDING),
            ("start_time", ASCENDING)
        ])
    )

    # Build a lookup: appt_id → therapy_session doc
    all_appt_ids = [a["id"] for a in assigned + in_therapy + completed]
    sessions_map = {}
    for ts in therapy_sessions_col.find({"appointment_id": {"$in": all_appt_ids}}):
        ts["id"] = str(ts["_id"])
        sessions_map[ts["appointment_id"]] = ts

    # Build session_map_json for JS progress bars
    sm_json = {}
    for k, v in sessions_map.items():
        total     = v.get("total_sessions", 0)
        done      = v.get("completed_sessions", 0)
        remaining = max(0, total - done)
        pct       = round((done / total * 100) if total > 0 else 0)
        sm_json[k] = {
            "total": total, "completed": done,
            "remaining": remaining, "pct": pct
        }

    return render_template("therapist_dashboard.html",
        assigned=assigned,
        in_therapy=in_therapy,
        completed=completed,
        therapist_slots=therapist_slots,
        sessions_map=sessions_map,
        session_map_json=sm_json,
        therapy_types=THERAPY_TYPES,
        session_ranges=SESSION_RANGES
    )

# ── Step 4a: Therapist starts therapy ──
@app.route("/start_therapy/<string:appt_id>", methods=["POST"])
def start_therapy(appt_id):
    if session.get("role") != "therapist":
        return redirect(url_for("login"))
    _authorized_appointment_update(
        {
            "_id": _object_id(appt_id),
            "therapist_id": session["user_id"],
            "status": "Therapy Recommended"
        },
        {"$set": {"status": "In Therapy"}}
    )
    flash("Therapy session started.", "success")
    return redirect(url_for("therapist_dashboard"))

# ── Step 4b: Therapist completes therapy + adds notes ──
@app.route("/complete_therapy/<string:appt_id>", methods=["POST"])
def complete_therapy(appt_id):
    if session.get("role") != "therapist":
        return redirect(url_for("login"))
    _authorized_appointment_update(
        {
            "_id": _object_id(appt_id),
            "therapist_id": session["user_id"],
            "status": "In Therapy"
        },
        {"$set": {
            "therapy_notes":   request.form.get("therapy_notes", "").strip(),
            "recovery_status": request.form.get("recovery_status", "").strip(),
            "status":          "Completed"
        }}
    )
    flash("Therapy marked as completed.", "success")
    return redirect(url_for("therapist_dashboard"))

# ── Assign / update pain level + sessions ──
@app.route("/assign_sessions/<string:appt_id>", methods=["POST"])
def assign_sessions(appt_id):
    if session.get("role") != "therapist":
        return redirect(url_for("login"))

    pain_level     = request.form.get("pain_level", "moderate").strip().lower()
    if pain_level not in SESSION_RANGES:
        flash("Invalid pain level.", "error")
        return redirect(url_for("therapist_dashboard"))
    try:
        total = int(request.form.get("total_sessions", recommended_sessions(pain_level)))
        total = max(1, min(total, 20))          # clamp 1–20
    except ValueError:
        total = recommended_sessions(pain_level)

    appt_object_id = _object_id(appt_id)
    appt = appointments_col.find_one({
        "_id": appt_object_id,
        "therapist_id": session["user_id"],
        "status": {"$in": ["Therapy Recommended", "In Therapy"]}
    })
    if not appt:
        flash("Appointment not found.", "error")
        return redirect(url_for("therapist_dashboard"))

    therapy_type = request.form.get("therapy_type", appt.get("therapy_type", "")).strip()
    remaining    = total  # starts equal to total before any sessions done

    existing = therapy_sessions_col.find_one({
        "appointment_id": appt_id,
        "therapist_id": session["user_id"]
    })
    if existing:
        done      = existing.get("completed_sessions", 0)
        remaining = max(0, total - done)
        therapy_sessions_col.update_one(
            {
                "appointment_id": appt_id,
                "therapist_id": session["user_id"]
            },
            {"$set": {
                "pain_level":        pain_level,
                "therapy_type":      therapy_type,
                "total_sessions":    total,
                "remaining_sessions": remaining,
                "therapist_id":      session["user_id"],
                "therapist_name":    session["name"]
            }}
        )
        flash(f"Session plan updated — {total} sessions ({pain_level} pain).", "success")
    else:
        therapy_sessions_col.insert_one({
            "appointment_id":     appt_id,
            "patient_id":         appt.get("patient_id", ""),
            "patient_name":       appt.get("patient_name", ""),
            "therapist_id":       session["user_id"],
            "therapist_name":     session["name"],
            "therapy_type":       therapy_type,
            "pain_level":         pain_level,
            "total_sessions":     total,
            "completed_sessions": 0,
            "remaining_sessions": total,
            "therapy_status":     "Ongoing",
            "last_session_date":  None
        })
        if appt["status"] == "Therapy Recommended":
            _authorized_appointment_update(
                {
                    "_id": appt_object_id,
                    "therapist_id": session["user_id"],
                    "status": "Therapy Recommended"
                },
                {"$set": {"status": "In Therapy"}}
            )
        flash(f"Session plan created — {total} sessions ({pain_level} pain). Therapy started!", "success")

    # Also persist pain_level on the appointment itself
    _authorized_appointment_update(
        {
            "_id": appt_object_id,
            "therapist_id": session["user_id"],
            "status": "In Therapy"
        },
        {"$set": {"pain_level": pain_level}}
    )
    return redirect(url_for("therapist_dashboard"))

# ── Mark one session complete ──
@app.route("/mark_session/<string:appt_id>", methods=["POST"])
def mark_session(appt_id):
    if session.get("role") != "therapist":
        return redirect(url_for("login"))

    from datetime import date
    appt_object_id = _object_id(appt_id)
    appt = appointments_col.find_one({
        "_id": appt_object_id,
        "therapist_id": session["user_id"],
        "status": "In Therapy"
    })
    if not appt:
        abort(404)
    ts = therapy_sessions_col.find_one({
        "appointment_id": appt_id,
        "therapist_id": session["user_id"]
    })
    if not ts:
        flash("No session plan found. Please assign sessions first.", "error")
        return redirect(url_for("therapist_dashboard"))

    old_completed = ts["completed_sessions"]
    total         = ts["total_sessions"]
    if old_completed >= total:
        flash("All planned sessions are already complete.", "error")
        return redirect(url_for("therapist_dashboard"))
    new_completed = old_completed + 1
    all_done      = new_completed >= total

    remaining = max(0, total - new_completed)
    updated = therapy_sessions_col.update_one(
        {
            "_id": ts["_id"],
            "therapist_id": session["user_id"],
            "completed_sessions": old_completed
        },
        {"$set": {
            "completed_sessions":  new_completed,
            "remaining_sessions":  remaining,
            "last_session_date":   str(date.today()),
            "therapy_status":      "Completed" if all_done else "Ongoing"
        }}
    )
    if updated.modified_count != 1:
        flash("Session plan changed; reload and try again.", "error")
        return redirect(url_for("therapist_dashboard"))

    if all_done:
        _authorized_appointment_update(
            {
                "_id": appt_object_id,
                "therapist_id": session["user_id"],
                "status": "In Therapy"
            },
            {"$set": {"status": "Completed"}}
        )
        flash(f"All {total} sessions completed! Therapy marked as Completed.", "success")
    else:
        flash(f"Session {new_completed}/{total} marked complete.", "success")

    return redirect(url_for("therapist_dashboard"))

# ── Admin / therapist generic status update ──
@app.route("/update_appointment/<string:appt_id>", methods=["POST"])
def update_appointment(appt_id):
    role = session.get("role")
    if role not in ("admin",):
        return redirect(url_for("login"))
    status = request.form.get("status", "")
    if status not in {
        "Pending", "Approved", "Rejected", "Therapy Recommended",
        "In Therapy", "Completed"
    }:
        abort(400)
    _authorized_appointment_update(
        {"_id": _object_id(appt_id)},
        {"$set": {"status": status}}
    )
    return redirect(url_for(f"{role}_dashboard"))

# ═══════════════════════════════════════════════
#  ADMIN DASHBOARD
# ═══════════════════════════════════════════════
@app.route("/admin_dashboard")
def admin_dashboard():
    if session.get("role") != "admin":
        return redirect(url_for("login"))
    return render_template("admin_dashboard.html",
        users        = to_list(users_col.find()),
        doctors      = to_list(doctors_col.find()),
        therapists   = to_list(therapists_col.find()),
        appointments = to_list(appointments_col.find()),
        all_slots    = to_list(doctor_slots_col.find())
    )

@app.route("/delete_user/<string:role>/<string:uid>")
def delete_user(role, uid):
    if session.get("role") != "admin":
        return redirect(url_for("login"))
    col_map = {"user": users_col, "doctor": doctors_col, "therapist": therapists_col}
    col = col_map.get(role)
    if col:
        col.delete_one({"_id": _object_id(uid)})
    return redirect(url_for("admin_dashboard"))

if __name__ == "__main__":
    init_db()
    app.run(
        debug=False,
        use_reloader=False
    )
