import os
import sqlite3
from functools import wraps

from flask import Flask, flash, g, redirect, render_template, request, url_for
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "database.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key"
app.config["DATABASE"] = DATABASE

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)


class AuthUser(UserMixin):
    def __init__(self, user_id, user_type, name, email, role=None):
        self.id = f"{user_type}-{user_id}"
        self.entity_id = user_id
        self.user_type = user_type
        self.name = name
        self.email = email
        self.role = role


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(app.config["DATABASE"])
    cursor = db.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('patient','admin'))
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialization TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            doctor_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            FOREIGN KEY(patient_id) REFERENCES users(id),
            FOREIGN KEY(doctor_id) REFERENCES doctors(id)
        )
        """
    )

    cursor.execute(
        "SELECT id FROM users WHERE email = ?", ("admin@hospital.com",)
    )
    admin = cursor.fetchone()
    if not admin:
        cursor.execute(
            "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
            (
                "System Admin",
                "admin@hospital.com",
                generate_password_hash("admin123"),
                "admin",
            ),
        )

    db.commit()
    db.close()


@login_manager.user_loader
def load_user(combined_id):
    if not combined_id or "-" not in combined_id:
        return None

    user_type, raw_id = combined_id.split("-", 1)
    if not raw_id.isdigit():
        return None

    db = get_db()
    if user_type == "user":
        row = db.execute(
            "SELECT id, name, email, role FROM users WHERE id = ?", (int(raw_id),)
        ).fetchone()
        if row:
            return AuthUser(row["id"], "user", row["name"], row["email"], row["role"])

    if user_type == "doctor":
        row = db.execute(
            "SELECT id, name, email FROM doctors WHERE id = ?", (int(raw_id),)
        ).fetchone()
        if row:
            return AuthUser(row["id"], "doctor", row["name"], row["email"], "doctor")

    return None


def role_required(required_role):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return login_manager.unauthorized()

            if required_role == "doctor":
                if current_user.user_type != "doctor":
                    flash("Unauthorized access.", "danger")
                    return redirect(url_for("index"))
            else:
                if current_user.user_type != "user" or current_user.role != required_role:
                    flash("Unauthorized access.", "danger")
                    return redirect(url_for("index"))

            return func(*args, **kwargs)

        return wrapper

    return decorator


@app.route("/")
def index():
    db = get_db()
    doctors = db.execute(
        "SELECT id, name, specialization, email FROM doctors ORDER BY name"
    ).fetchall()
    return render_template("index.html", doctors=doctors)


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for("signup"))
        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return redirect(url_for("signup"))

        db = get_db()
        existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            flash("Email already registered.", "warning")
            return redirect(url_for("signup"))

        db.execute(
            "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
            (name, email, generate_password_hash(password), "patient"),
        )
        db.commit()
        flash("Account created. Please login.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        row = db.execute(
            "SELECT id, name, email, password, role FROM users WHERE email = ?", (email,)
        ).fetchone()

        if not row or not check_password_hash(row["password"], password):
            flash("Invalid credentials.", "danger")
            return redirect(url_for("login"))

        user = AuthUser(row["id"], "user", row["name"], row["email"], row["role"])
        login_user(user)
        flash("Login successful.", "success")

        if row["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("patient_dashboard"))

    return render_template("login.html", login_type="Patient/Admin")


@app.route("/doctor/login", methods=["GET", "POST"])
def doctor_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        row = db.execute(
            "SELECT id, name, email, password FROM doctors WHERE email = ?", (email,)
        ).fetchone()

        if not row or not check_password_hash(row["password"], password):
            flash("Invalid doctor credentials.", "danger")
            return redirect(url_for("doctor_login"))

        doctor = AuthUser(row["id"], "doctor", row["name"], row["email"], "doctor")
        login_user(doctor)
        flash("Doctor login successful.", "success")
        return redirect(url_for("doctor_dashboard"))

    return render_template("login.html", login_type="Doctor")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out successfully.", "info")
    return redirect(url_for("index"))


@app.route("/patient/dashboard")
@login_required
@role_required("patient")
def patient_dashboard():
    db = get_db()
    appointments = db.execute(
        """
        SELECT a.id, a.date, a.time, a.status, d.name AS doctor_name, d.specialization
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.patient_id = ?
        ORDER BY a.date, a.time
        """,
        (current_user.entity_id,),
    ).fetchall()
    doctors = db.execute(
        "SELECT id, name, specialization FROM doctors ORDER BY name"
    ).fetchall()

    return render_template(
        "patient_dashboard.html", appointments=appointments, doctors=doctors
    )


@app.route("/patient/book", methods=["POST"])
@login_required
@role_required("patient")
def book_appointment():
    doctor_id = request.form.get("doctor_id", "").strip()
    date = request.form.get("date", "").strip()
    time = request.form.get("time", "").strip()

    if not doctor_id.isdigit() or not date or not time:
        flash("Please provide valid doctor, date, and time.", "danger")
        return redirect(url_for("patient_dashboard"))

    db = get_db()
    doctor = db.execute("SELECT id FROM doctors WHERE id = ?", (int(doctor_id),)).fetchone()
    if not doctor:
        flash("Selected doctor does not exist.", "danger")
        return redirect(url_for("patient_dashboard"))

    duplicate = db.execute(
        """
        SELECT id FROM appointments
        WHERE doctor_id = ? AND date = ? AND time = ?
          AND status IN ('Pending', 'Approved', 'Completed')
        """,
        (int(doctor_id), date, time),
    ).fetchone()

    if duplicate:
        flash("This doctor is already booked for the selected slot.", "warning")
        return redirect(url_for("patient_dashboard"))

    db.execute(
        "INSERT INTO appointments (patient_id, doctor_id, date, time, status) VALUES (?, ?, ?, ?, ?)",
        (current_user.entity_id, int(doctor_id), date, time, "Pending"),
    )
    db.commit()
    flash("Appointment booked successfully.", "success")
    return redirect(url_for("patient_dashboard"))


@app.route("/patient/cancel/<int:appointment_id>", methods=["POST"])
@login_required
@role_required("patient")
def cancel_appointment(appointment_id):
    db = get_db()
    appointment = db.execute(
        "SELECT id, status FROM appointments WHERE id = ? AND patient_id = ?",
        (appointment_id, current_user.entity_id),
    ).fetchone()

    if not appointment:
        flash("Appointment not found.", "danger")
        return redirect(url_for("patient_dashboard"))

    if appointment["status"] == "Completed":
        flash("Completed appointments cannot be cancelled.", "warning")
        return redirect(url_for("patient_dashboard"))

    db.execute("UPDATE appointments SET status = 'Cancelled' WHERE id = ?", (appointment_id,))
    db.commit()
    flash("Appointment cancelled.", "info")
    return redirect(url_for("patient_dashboard"))


@app.route("/patient/profile", methods=["GET", "POST"])
@login_required
@role_required("patient")
def edit_profile():
    db = get_db()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        password = request.form.get("password", "")

        if not name:
            flash("Name cannot be empty.", "danger")
            return redirect(url_for("edit_profile"))

        if password and len(password) < 6:
            flash("New password must be at least 6 characters.", "danger")
            return redirect(url_for("edit_profile"))

        if password:
            db.execute(
                "UPDATE users SET name = ?, password = ? WHERE id = ?",
                (name, generate_password_hash(password), current_user.entity_id),
            )
        else:
            db.execute(
                "UPDATE users SET name = ? WHERE id = ?",
                (name, current_user.entity_id),
            )

        db.commit()
        flash("Profile updated successfully. Please login again.", "success")
        logout_user()
        return redirect(url_for("login"))

    user = db.execute(
        "SELECT id, name, email FROM users WHERE id = ?", (current_user.entity_id,)
    ).fetchone()
    return render_template("edit_profile.html", user=user)


@app.route("/doctor/dashboard")
@login_required
@role_required("doctor")
def doctor_dashboard():
    db = get_db()
    appointments = db.execute(
        """
        SELECT a.id, a.date, a.time, a.status,
               u.name AS patient_name, u.email AS patient_email
        FROM appointments a
        JOIN users u ON a.patient_id = u.id
        WHERE a.doctor_id = ?
        ORDER BY a.date, a.time
        """,
        (current_user.entity_id,),
    ).fetchall()
    return render_template("doctor_dashboard.html", appointments=appointments)


@app.route("/doctor/appointment/<int:appointment_id>/status", methods=["POST"])
@login_required
@role_required("doctor")
def update_appointment_status(appointment_id):
    new_status = request.form.get("status", "")
    allowed = {"Approved", "Rejected", "Completed"}

    if new_status not in allowed:
        flash("Invalid status selected.", "danger")
        return redirect(url_for("doctor_dashboard"))

    db = get_db()
    appointment = db.execute(
        "SELECT id FROM appointments WHERE id = ? AND doctor_id = ?",
        (appointment_id, current_user.entity_id),
    ).fetchone()

    if not appointment:
        flash("Appointment not found.", "danger")
        return redirect(url_for("doctor_dashboard"))

    db.execute("UPDATE appointments SET status = ? WHERE id = ?", (new_status, appointment_id))
    db.commit()
    flash("Appointment status updated.", "success")
    return redirect(url_for("doctor_dashboard"))


@app.route("/admin/dashboard")
@login_required
@role_required("admin")
def admin_dashboard():
    db = get_db()

    doctors = db.execute(
        "SELECT id, name, specialization, email FROM doctors ORDER BY id DESC"
    ).fetchall()
    patients = db.execute(
        "SELECT id, name, email FROM users WHERE role = 'patient' ORDER BY id DESC"
    ).fetchall()
    appointments = db.execute(
        """
        SELECT a.id, a.date, a.time, a.status,
               u.name AS patient_name,
               d.name AS doctor_name
        FROM appointments a
        JOIN users u ON a.patient_id = u.id
        JOIN doctors d ON a.doctor_id = d.id
        ORDER BY a.id DESC
        """
    ).fetchall()

    return render_template(
        "admin_dashboard.html",
        doctors=doctors,
        patients=patients,
        appointments=appointments,
    )


@app.route("/admin/doctors/add", methods=["POST"])
@login_required
@role_required("admin")
def add_doctor():
    name = request.form.get("name", "").strip()
    specialization = request.form.get("specialization", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not all([name, specialization, email, password]):
        flash("All doctor fields are required.", "danger")
        return redirect(url_for("admin_dashboard"))

    if len(password) < 6:
        flash("Doctor password must be at least 6 characters.", "danger")
        return redirect(url_for("admin_dashboard"))

    db = get_db()
    existing = db.execute("SELECT id FROM doctors WHERE email = ?", (email,)).fetchone()
    if existing:
        flash("Doctor email already exists.", "warning")
        return redirect(url_for("admin_dashboard"))

    db.execute(
        "INSERT INTO doctors (name, specialization, email, password) VALUES (?, ?, ?, ?)",
        (name, specialization, email, generate_password_hash(password)),
    )
    db.commit()
    flash("Doctor added successfully.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/doctors/<int:doctor_id>/edit", methods=["POST"])
@login_required
@role_required("admin")
def edit_doctor(doctor_id):
    name = request.form.get("name", "").strip()
    specialization = request.form.get("specialization", "").strip()
    email = request.form.get("email", "").strip().lower()

    if not name or not specialization or not email:
        flash("Name, specialization, and email are required.", "danger")
        return redirect(url_for("admin_dashboard"))

    db = get_db()
    duplicate = db.execute(
        "SELECT id FROM doctors WHERE email = ? AND id != ?", (email, doctor_id)
    ).fetchone()
    if duplicate:
        flash("Another doctor already uses this email.", "warning")
        return redirect(url_for("admin_dashboard"))

    db.execute(
        "UPDATE doctors SET name = ?, specialization = ?, email = ? WHERE id = ?",
        (name, specialization, email, doctor_id),
    )
    db.commit()
    flash("Doctor updated.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/doctors/<int:doctor_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_doctor(doctor_id):
    db = get_db()
    db.execute("DELETE FROM appointments WHERE doctor_id = ?", (doctor_id,))
    db.execute("DELETE FROM doctors WHERE id = ?", (doctor_id,))
    db.commit()
    flash("Doctor deleted.", "info")
    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)
