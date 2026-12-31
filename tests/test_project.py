
import unittest

from builder import app


class ProjectSmokeTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        cls.client = app.test_client()

    def test_home_page(self):
        response = self.client.get("/")

        try:
            self.assertEqual(response.status_code, 200)
        finally:
            response.close()

    def test_manifest_api(self):
        response = self.client.get("/api/manifest")

        try:
            self.assertEqual(response.status_code, 200)

            result = response.get_json()

            self.assertIsInstance(result, dict)
            self.assertIn("result", result)
            self.assertIn("manifest", result["result"])

            manifest = result["result"]["manifest"]

            self.assertEqual(manifest.get("version"), 3)
            self.assertIn("lessons_item", manifest)
            self.assertIn("buckets", manifest)
        finally:
            response.close()

    def test_manifest_lessons(self):
        response = self.client.get("/api/manifest")

        try:
            self.assertEqual(response.status_code, 200)

            manifest = response.get_json()["result"]["manifest"]
            lessons = manifest.get("lessons_item", [])

            self.assertEqual(len(lessons), 20)

            lesson_ids = [
                lesson.get("id")
                for lesson in lessons
            ]

            self.assertEqual(
                len(lesson_ids),
                len(set(lesson_ids))
            )
        finally:
            response.close()

    def test_staging_api(self):
        response = self.client.get(
            "/api/staging?bucket=level_1&level_id=1"
        )

        try:
            self.assertEqual(response.status_code, 200)
        finally:
            response.close()

    def test_static_css(self):
        response = self.client.get("/static/style.css")

        try:
            self.assertEqual(response.status_code, 200)
        finally:
            response.close()

    def test_static_javascript(self):
        response = self.client.get("/static/app.js")

        try:
            self.assertEqual(response.status_code, 200)
        finally:
            response.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)

