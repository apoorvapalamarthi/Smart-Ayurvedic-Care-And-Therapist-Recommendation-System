from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from pymongo import MongoClient, ASCENDING
from pymongo.errors import DuplicateKeyError
from bson import ObjectId
import csv, os

app = Flask(__name__)
app.secret_key = "ayurvedic_secret_key"

# ---------- MONGODB CONNECTION ----------
# Client is initialised lazily inside init_db() so that the module-level
# import (done by Werkzeug's reloader in a throw-away process) never opens
# a real socket — this prevents WinError 10038 on Windows + Python 3.13.
client = None
db     = None

users_col            = None
doctors_col          = None
therapists_col       = None
admins_col           = None
appointments_col     = None
doctor_slots_col     = None
therapy_sessions_col = None

def init_db():
    global client, db
    global users_col, doctors_col, therapists_col, admins_col
    global appointments_col, doctor_slots_col, therapy_sessions_col

    client = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=5000)
    db     = client["ayurvedic_care_db"]

    users_col            = db["users"]
    doctors_col          = db["doctors"]
    therapists_col       = db["therapists"]
    admins_col           = db["admins"]
    appointments_col     = db["appointments"]
    doctor_slots_col     = db["doctor_slots"]
    therapy_sessions_col = db["therapy_sessions"]

    # Indexes (create_index is idempotent — safe to call every startup)
    users_col.create_index([("email", ASCENDING)], unique=True)
    doctors_col.create_index([("email", ASCENDING)], unique=True)
    therapists_col.create_index([("email", ASCENDING)], unique=True)
    admins_col.create_index([("username", ASCENDING)], unique=True)
    doctor_slots_col.create_index(
        [("doctor_id", ASCENDING), ("date", ASCENDING), ("time", ASCENDING)],
        unique=True
    )

    # Seed default admin
    if admins_col.count_documents({}) == 0:
        admins_col.insert_one({
            "username": "admin",
            "password": "admin123",
            "role":     "admin"
        })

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
        name     = request.form["name"]
        email    = request.form["email"]
        password = request.form["password"]
        phone    = request.form.get("phone", "")
        role     = request.form["role"]
        try:
            if role == "user":
                users_col.insert_one({
                    "name": name, "email": email,
                    "password": password, "phone": phone, "role": "user"
                })
            elif role == "doctor":
                doctors_col.insert_one({
                    "name": name, "email": email, "password": password,
                    "specialization": request.form.get("specialization", ""),
                    "role": "doctor"
                })
            elif role == "therapist":
                therapists_col.insert_one({
                    "name": name, "email": email, "password": password,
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
        email    = request.form["email"]
        password = request.form["password"]
        role     = request.form["role"]
        user = None
        if role == "user":
            user = users_col.find_one({"email": email, "password": password})
        elif role == "doctor":
            user = doctors_col.find_one({"email": email, "password": password})
        elif role == "therapist":
            user = therapists_col.find_one({"email": email, "password": password})
        elif role == "admin":
            user = admins_col.find_one({"username": email, "password": password})
        if user:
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
    return render_template("user_dashboard.html",
                           result=result,
                           appointments=appointments,
                           doctors=doctors)

# ── Step 1: Patient submits appointment request ──
@app.route("/book_appointment", methods=["POST"])
def book_appointment():
    if session.get("role") != "user":
        return redirect(url_for("login"))
    appointments_col.insert_one({
        "patient_id":       session["user_id"],
        "patient_name":     request.form["patient_name"],
        "symptom":          request.form["symptom"],
        "phone_number":     request.form["phone_number"],
        "address":          request.form["address"],
        "doctor_name":      request.form.get("doctor_name", "").strip(),
        # All fields below are filled by doctor/therapist later
        "appointment_date": None,
        "appointment_time": None,
        "diagnosis":        "",
        "medicine":         "",
        "therapy_type":     "",
        "therapist_name":   "",
        "doctor_notes":     "",
        "therapy_notes":    "",
        "recovery_status":  "",
        "status":           "Pending"
    })
    flash("Appointment request submitted! Waiting for doctor approval.", "success")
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
    pending = to_list(appointments_col.find({
        "status": "Pending",
        "$or": [
            {"doctor_name": doc_name},
            {"doctor_name": ""},
            {"doctor_name": {"$exists": False}}
        ]
    }))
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
    appointments_col.update_one(
        {"_id": ObjectId(appt_id)},
        {"$set": {
            "doctor_id":        session["user_id"],
            "doctor_name":      session["name"],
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
    appointments_col.update_one(
        {"_id": ObjectId(appt_id)},
        {"$set": {"status": "Rejected"}}
    )
    flash("Appointment request rejected.", "success")
    return redirect(url_for("doctor_dashboard"))

# ── Step 3: Doctor submits consultation report + recommends therapist ──
@app.route("/diagnose/<string:appt_id>", methods=["POST"])
def diagnose(appt_id):
    if session.get("role") != "doctor":
        return redirect(url_for("login"))
    therapist_name = request.form.get("therapist_name", "").strip()
    appointments_col.update_one(
        {"_id": ObjectId(appt_id), "doctor_id": session["user_id"]},
        {"$set": {
            "diagnosis":       request.form.get("diagnosis", "").strip(),
            "medicine":        request.form.get("medicine", "").strip(),
            "therapy_type":    request.form.get("therapy_type", "").strip(),
            "therapist_name":  therapist_name,
            "doctor_notes":    request.form.get("doctor_notes", "").strip(),
            "recovery_status": request.form.get("recovery_status", "").strip(),
            # Only move to Therapy Recommended if a therapist was assigned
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
    appointments_col.update_one(
        {"_id": ObjectId(appt_id), "doctor_id": session["user_id"]},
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
        "_id":       ObjectId(slot_id),
        "doctor_id": session["user_id"],
        "status":    "free"
    })
    flash("Slot removed.", "success")
    return redirect(url_for("doctor_dashboard"))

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
    t_name = session["name"]
    t_id   = session["user_id"]

    assigned   = to_list(appointments_col.find(
        {"therapist_name": t_name, "status": "Therapy Recommended"}
    ))
    in_therapy = to_list(appointments_col.find(
        {"therapist_name": t_name, "status": "In Therapy"}
    ))
    completed  = to_list(appointments_col.find(
        {"therapist_name": t_name, "status": "Completed"}
    ))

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
    appointments_col.update_one(
        {"_id": ObjectId(appt_id), "therapist_name": session["name"]},
        {"$set": {"status": "In Therapy"}}
    )
    flash("Therapy session started.", "success")
    return redirect(url_for("therapist_dashboard"))

# ── Step 4b: Therapist completes therapy + adds notes ──
@app.route("/complete_therapy/<string:appt_id>", methods=["POST"])
def complete_therapy(appt_id):
    if session.get("role") != "therapist":
        return redirect(url_for("login"))
    appointments_col.update_one(
        {"_id": ObjectId(appt_id), "therapist_name": session["name"]},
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
    try:
        total = int(request.form.get("total_sessions", recommended_sessions(pain_level)))
        total = max(1, min(total, 20))          # clamp 1–20
    except ValueError:
        total = recommended_sessions(pain_level)

    appt = appointments_col.find_one({"_id": ObjectId(appt_id)})
    if not appt:
        flash("Appointment not found.", "error")
        return redirect(url_for("therapist_dashboard"))

    therapy_type = request.form.get("therapy_type", appt.get("therapy_type", "")).strip()
    remaining    = total  # starts equal to total before any sessions done

    existing = therapy_sessions_col.find_one({"appointment_id": appt_id})
    if existing:
        done      = existing.get("completed_sessions", 0)
        remaining = max(0, total - done)
        therapy_sessions_col.update_one(
            {"appointment_id": appt_id},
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
        # Move appointment to In Therapy once plan is created
        appointments_col.update_one(
            {"_id": ObjectId(appt_id)},
            {"$set": {"status": "In Therapy"}}
        )
        flash(f"Session plan created — {total} sessions ({pain_level} pain). Therapy started!", "success")

    # Also persist pain_level on the appointment itself
    appointments_col.update_one(
        {"_id": ObjectId(appt_id)},
        {"$set": {"pain_level": pain_level}}
    )
    return redirect(url_for("therapist_dashboard"))

# ── Mark one session complete ──
@app.route("/mark_session/<string:appt_id>", methods=["POST"])
def mark_session(appt_id):
    if session.get("role") != "therapist":
        return redirect(url_for("login"))

    from datetime import date
    ts = therapy_sessions_col.find_one({"appointment_id": appt_id})
    if not ts:
        flash("No session plan found. Please assign sessions first.", "error")
        return redirect(url_for("therapist_dashboard"))

    new_completed = ts["completed_sessions"] + 1
    total         = ts["total_sessions"]
    all_done      = new_completed >= total

    remaining = max(0, total - new_completed)
    therapy_sessions_col.update_one(
        {"appointment_id": appt_id},
        {"$set": {
            "completed_sessions":  new_completed,
            "remaining_sessions":  remaining,
            "last_session_date":   str(date.today()),
            "therapy_status":      "Completed" if all_done else "Ongoing"
        }}
    )

    if all_done:
        appointments_col.update_one(
            {"_id": ObjectId(appt_id)},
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
    appointments_col.update_one(
        {"_id": ObjectId(appt_id)},
        {"$set": {"status": request.form["status"]}}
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
        col.delete_one({"_id": ObjectId(uid)})
    return redirect(url_for("admin_dashboard"))

if __name__ == "__main__":
    init_db()
    # use_reloader=False  → eliminates WinError 10038 entirely on Windows.
    # If you want live-reload, keep use_reloader=True but the lazy MongoClient
    # above already prevents the crash in most cases.
    app.run(debug=True, use_reloader=False)
