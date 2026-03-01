# Doctor Appointment Management System

A complete Flask + SQLite project for managing doctor appointments with separate **Patient**, **Doctor**, and **Admin** modules.

## Tech Stack
- Python 3
- Flask
- Flask-Login
- SQLite
- HTML/CSS + Bootstrap

## Features

### Patient Side
- Sign up / login / logout
- Secure password hashing (`werkzeug.security`)
- Book appointments (doctor, date, time)
- View appointment status
- Cancel appointments
- Edit profile (name/password)

### Doctor Side
- Doctor login
- Dashboard with all assigned appointments
- Update appointment status (`Approved`, `Rejected`, `Completed`)
- View patient details

### Admin Side
- Admin login
- Add/edit/delete doctors
- View all patients
- View all appointments
- Manage core system data

## Database Tables
- `users (id, name, email, password, role)`
- `doctors (id, name, specialization, email, password)`
- `appointments (id, patient_id, doctor_id, date, time, status)`

## One Single Entry Point (Run + Tests)
Use `manage.py` for everything:

```bash
pip install flask flask-login
```

### Run checks + tests only
```bash
python manage.py test
```

### Run checks + tests, then start app
```bash
python manage.py all
```

### Start app directly
```bash
python manage.py run
```

Open in browser:
- `http://127.0.0.1:5000`

## Default Admin Credentials
- Email: `admin@hospital.com`
- Password: `admin123`

> The database (`database.db`) is auto-initialized when running the app.
