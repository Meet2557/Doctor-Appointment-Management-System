import os
import tempfile
import unittest

from werkzeug.security import generate_password_hash

import app as dams


class DoctorAppointmentAppTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_db_path = os.path.join(self.temp_dir.name, "test_database.db")

        self.original_db = dams.app.config["DATABASE"]
        dams.app.config["DATABASE"] = self.test_db_path
        dams.app.config["TESTING"] = True

        dams.init_db()
        self.client = dams.app.test_client()

    def tearDown(self):
        dams.app.config["DATABASE"] = self.original_db
        self.temp_dir.cleanup()

    def _signup_and_login_patient(self, name="Test User", email="test@example.com"):
        self.client.post(
            "/signup",
            data={"name": name, "email": email, "password": "secret12"},
            follow_redirects=True,
        )
        response = self.client.post(
            "/login",
            data={"email": email, "password": "secret12"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Patient Dashboard", response.data)
        return email

    def _create_doctor(self):
        with dams.app.app_context():
            db = dams.get_db()
            db.execute(
                "INSERT INTO doctors (name, specialization, email, password) VALUES (?, ?, ?, ?)",
                (
                    "Dr. Strange",
                    "Cardiology",
                    "doctor@example.com",
                    generate_password_hash("docpass12"),
                ),
            )
            db.commit()

    def test_home_page_loads(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Doctor Appointment Management System", response.data)

    def test_patient_can_book_and_view_appointment(self):
        self._create_doctor()
        self._signup_and_login_patient()

        response = self.client.post(
            "/patient/book",
            data={"doctor_id": "1", "date": "2030-01-10", "time": "10:00"},
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Appointment booked successfully", response.data)
        self.assertIn(b"Dr. Strange", response.data)

    def test_prevent_double_booking_same_doctor_slot(self):
        self._create_doctor()

        self._signup_and_login_patient(name="User One", email="one@example.com")
        self.client.post(
            "/patient/book",
            data={"doctor_id": "1", "date": "2030-05-12", "time": "15:00"},
            follow_redirects=True,
        )
        self.client.get("/logout", follow_redirects=True)

        self._signup_and_login_patient(name="User Two", email="two@example.com")
        response = self.client.post(
            "/patient/book",
            data={"doctor_id": "1", "date": "2030-05-12", "time": "15:00"},
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"already booked", response.data)

    def test_doctor_can_login_and_update_status(self):
        self._create_doctor()
        self._signup_and_login_patient()

        self.client.post(
            "/patient/book",
            data={"doctor_id": "1", "date": "2031-02-20", "time": "11:30"},
            follow_redirects=True,
        )
        self.client.get("/logout", follow_redirects=True)

        response = self.client.post(
            "/doctor/login",
            data={"email": "doctor@example.com", "password": "docpass12"},
            follow_redirects=True,
        )
        self.assertIn(b"Doctor Dashboard", response.data)

        response = self.client.post(
            "/doctor/appointment/1/status",
            data={"status": "Approved"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Appointment status updated", response.data)


if __name__ == "__main__":
    unittest.main()
