"""API tests. Run from the backend folder:  python -m unittest -v test_api

Each test uses a temporary database; your real data is never touched.
"""
import tempfile
import unittest
from pathlib import Path

from app import create_app

VALID = {
    "full_name": "Test Student", "roll_number": "TS2026001", "email": "test.student@example.com",
    "phone": "+91 90000-12345", "course": "B.Tech", "branch": "Computer Science",
    "year": 2, "semester": 3, "gender": "Other", "address": "1 Test Street, Indore",
}


class StudentApiTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.db = Path(self.folder.name) / "test.db"
        self.client = create_app(self.db, seed=False).test_client()

    def tearDown(self):
        self.folder.cleanup()

    def add(self, **changes):
        return self.client.post("/api/students", json={**VALID, **changes})

    def test_crud_cycle(self):
        created = self.add()
        self.assertEqual(created.status_code, 201)
        student = created.get_json()["data"]
        self.assertEqual(student["phone"], "+919000012345")
        self.assertEqual(student["status"], "Active")
        url = f"/api/students/{student['id']}"
        self.assertEqual(created.headers["Location"], url)

        self.assertEqual(self.client.get(url).get_json()["data"]["full_name"], "Test Student")
        self.assertEqual(len(self.client.get("/api/students").get_json()["data"]), 1)

        updated = self.client.put(url, json={**VALID, "full_name": "Renamed Student", "status": "Inactive"})
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(self.client.get(url).get_json()["data"]["full_name"], "Renamed Student")

        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_required_fields(self):
        response = self.client.post("/api/students", json={})
        self.assertEqual(response.status_code, 400)
        errors = response.get_json()["errors"]
        for field in VALID:
            self.assertIn(field, errors)

    def test_invalid_values(self):
        cases = {
            "full_name": ["A", "1234", "<script>"],
            "roll_number": ["x", "AB 12", "-AB1"],
            "email": ["abc", "a@b", "a..b@example.com", "a@-x.com"],
            "phone": ["12345", "abcdefghij", "1" * 16, "९८७६५४३२१०"],
            "course": ["Unknown"], "gender": ["x"], "status": ["Deleted", ""],
            "year": [0, 6, "two", True, 2.5, []],
            "semester": [11, 7],  # 7 does not belong to year 2
            "address": ["abc", "x" * 301], "branch": ["x", 123],
        }
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    response = self.add(**{field: value})
                    self.assertEqual(response.status_code, 400)
                    self.assertIn(field, response.get_json()["errors"])

    def test_non_english_name_is_accepted(self):
        self.assertEqual(self.add(full_name="प्रिया शर्मा").status_code, 201)

    def test_duplicates_rejected_case_insensitively(self):
        self.add()
        response = self.add(roll_number="ts2026001", email="TEST.STUDENT@example.com")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(set(response.get_json()["errors"]), {"roll_number", "email"})

    def test_update_duplicate_and_missing(self):
        first = self.add().get_json()["data"]
        second = self.add(roll_number="TS2026002", email="two@example.com").get_json()["data"]
        clash = self.client.put(f"/api/students/{second['id']}", json={**VALID, "email": "two@example.com"})
        self.assertEqual(clash.status_code, 409)
        # Saving a record with its own roll number and email is not a duplicate.
        self.assertEqual(self.client.put(f"/api/students/{first['id']}", json=VALID).status_code, 200)
        self.assertEqual(self.client.put("/api/students/999", json=VALID).status_code, 404)

    def test_bad_requests_return_json(self):
        post = self.client.post
        checks = [
            (post("/api/students", data="x=1"), 415),
            (post("/api/students", data="{bad", content_type="application/json"), 400),
            (post("/api/students", json=[1]), 400),
            (post("/api/students", json={"address": "x" * 70000}), 413),
            (self.client.patch("/api/students"), 405),
            (self.client.get("/api/nothing"), 404),
            (self.client.get("/api/students/abc"), 404),
            (self.client.get("/api/students/" + "9" * 30), 404),
            (self.client.delete("/api/students/" + "9" * 30), 404),
            (self.client.get("/api/students?sort=id;DROP"), 400),
            (self.client.get("/api/students?year=9"), 400),
        ]
        for response, code in checks:
            with self.subTest(url=response.request.path, code=code):
                self.assertEqual(response.status_code, code)
                self.assertFalse(response.get_json()["success"])

    def test_search_filter_sort(self):
        self.add(full_name="Zoya Ali")
        self.add(full_name="aman Roy", roll_number="BC100", email="a@example.com",
                 course="BCA", year=1, semester=1)

        def names(query):
            return [s["full_name"] for s in self.client.get(f"/api/students?{query}").get_json()["data"]]

        self.assertEqual(names(""), ["aman Roy", "Zoya Ali"])
        self.assertEqual(names("sort=name_desc"), ["Zoya Ali", "aman Roy"])
        self.assertEqual(names("search=zoy"), ["Zoya Ali"])
        self.assertEqual(names("search=bc1"), ["aman Roy"])
        self.assertEqual(names("course=BCA&year=1"), ["aman Roy"])
        self.assertEqual(names("course=BCA&year=2"), [])
        self.assertEqual(names("search=%25"), [])          # literal %
        self.assertEqual(names("search=_"), [])            # literal _
        self.assertEqual(names("search=' OR 1=1 --"), [])  # injection attempt

    def test_stats(self):
        empty = self.client.get("/api/stats").get_json()["data"]
        self.assertEqual((empty["total"], empty["active"], empty["recent_students"]), (0, 0, []))
        for n in range(7):
            self.add(roll_number=f"R{n:03}", email=f"s{n}@example.com",
                     status="Inactive" if n < 2 else "Active")
        stats = self.client.get("/api/stats").get_json()["data"]
        self.assertEqual((stats["total"], stats["active"], stats["inactive"]), (7, 5, 2))
        self.assertEqual(len(stats["recent_students"]), 5)
        self.assertEqual(stats["recent_students"][0]["roll_number"], "R006")

    def test_persistence_and_no_reseed(self):
        path = Path(self.folder.name) / "seeded.db"
        client = create_app(path).test_client()
        students = client.get("/api/students").get_json()["data"]
        self.assertEqual(len(students), 8)
        for s in students:
            client.delete(f"/api/students/{s['id']}")
        restarted = create_app(path).test_client()
        self.assertEqual(restarted.get("/api/students").get_json()["data"], [])

    def test_sample_data_passes_validation(self):
        client = create_app(Path(self.folder.name) / "s.db").test_client()
        for s in client.get("/api/students").get_json()["data"]:
            response = client.put(f"/api/students/{s['id']}", json=s)
            self.assertEqual(response.status_code, 200, response.get_json())

    def test_frontend_is_served(self):
        for path in ("/", "/students.html", "/css/style.css", "/js/app.js"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            response.close()


if __name__ == "__main__":
    unittest.main()
