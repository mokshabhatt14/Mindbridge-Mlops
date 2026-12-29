import datetime
import os
import sys
import tempfile
import unittest

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


class StaffDashboardApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        os.environ["MINDBRIDGE_DB_PATH"] = os.path.join(cls.temp_dir.name, "test.sqlite3")
        os.environ["MINDBRIDGE_ADMIN_EMAIL"] = "institution@test.local"
        os.environ["MINDBRIDGE_ADMIN_PASSWORD"] = "institution-test-password"
        os.environ["MINDBRIDGE_COUNSELLOR_EMAIL"] = "counsellor@test.local"
        os.environ["MINDBRIDGE_COUNSELLOR_PASSWORD"] = "counsellor-test-password"
        os.environ["MINDBRIDGE_CLUBS_EMAIL"] = "clubs@test.local"
        os.environ["MINDBRIDGE_CLUBS_PASSWORD"] = "clubs-test-password"

        from app.main import app
        from app.database import connection

        cls.connection = staticmethod(connection)
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.temp_dir.cleanup()

    def setUp(self):
        with self.connection() as conn:
            conn.execute("DELETE FROM event_registrations")
            conn.execute("DELETE FROM club_events")
            conn.execute("DELETE FROM appointments")
            conn.execute("DELETE FROM students")

    def login(self, path, payload):
        response = self.client.post(path, json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['token']}"}

    def test_portal_roles_appointments_and_event_registrations(self):
        institution_headers = self.login(
            "/api/auth/admin/login",
            {"email": "institution@test.local", "password": "institution-test-password"},
        )
        counselor_headers = self.login(
            "/api/auth/staff/login",
            {"role": "counselor", "email": "counsellor@test.local", "password": "counsellor-test-password"},
        )
        clubs_headers = self.login(
            "/api/auth/staff/login",
            {"role": "clubs", "email": "clubs@test.local", "password": "clubs-test-password"},
        )
        for headers in (institution_headers, counselor_headers, clubs_headers):
            self.assertEqual(self.client.get("/api/trends", headers=headers).status_code, 200)
        self.assertEqual(self.client.get("/api/events", headers=institution_headers).status_code, 403)
        self.assertEqual(self.client.post("/api/events", headers=counselor_headers, json={}).status_code, 403)

        event_response = self.client.post(
            "/api/events",
            headers=clubs_headers,
            json={
                "title": "Campus wellbeing circle",
                "organizer": "Mindful Students",
                "category": "Wellness",
                "event_date": (datetime.date.today() + datetime.timedelta(days=7)).isoformat(),
                "event_time": "16:00",
                "venue": "Student Centre",
                "description": "A relaxed peer connection event.",
            },
        )
        self.assertEqual(event_response.status_code, 201, event_response.text)
        event_id = event_response.json()["id"]
        self.assertTrue(event_response.json()["registration_open"])

        signup = self.client.post(
            "/api/auth/student/signup",
            json={"name": "Test Student", "email": "student@test.local", "password": "student-test-password"},
        )
        self.assertEqual(signup.status_code, 201, signup.text)
        student_headers = {"Authorization": f"Bearer {signup.json()['token']}"}
        listed_event = self.client.get("/api/events", headers=student_headers).json()["events"][0]
        self.assertFalse(listed_event["is_registered"])
        self.assertEqual(
            self.client.post(f"/api/events/{event_id}/registrations", headers=student_headers).status_code,
            201,
        )
        self.assertEqual(
            self.client.get("/api/events", headers=clubs_headers).json()["events"][0]["registration_count"],
            1,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/events/{event_id}/registration",
                headers=clubs_headers,
                json={"registration_open": False},
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(f"/api/events/{event_id}/registrations", headers=student_headers).status_code,
            409,
        )

        appointment_response = self.client.post(
            "/api/appointments",
            headers=student_headers,
            json={
                "counselor": "Student Counselling Services",
                "preferred_date": (datetime.date.today() + datetime.timedelta(days=2)).isoformat(),
                "preferred_time": "Afternoon",
                "message": "Please contact me.",
            },
        )
        self.assertEqual(appointment_response.status_code, 201, appointment_response.text)
        appointment_id = appointment_response.json()["id"]
        self.assertEqual(self.client.get("/api/appointments", headers=institution_headers).status_code, 403)
        self.assertEqual(
            self.client.patch(
                f"/api/appointments/{appointment_id}",
                headers=clubs_headers,
                json={"status": "accepted"},
            ).status_code,
            403,
        )
        decision = self.client.patch(
            f"/api/appointments/{appointment_id}",
            headers=counselor_headers,
            json={"status": "accepted"},
        )
        self.assertEqual(decision.status_code, 200, decision.text)
        self.assertEqual(
            self.client.get("/api/appointments", headers=student_headers).json()["appointments"][0]["status"],
            "accepted",
        )
        self.assertEqual(
            self.client.patch(
                f"/api/appointments/{appointment_id}",
                headers=counselor_headers,
                json={"status": "rejected"},
            ).status_code,
            409,
        )


if __name__ == "__main__":
    unittest.main()
