"""Apple Health import: uploads become runs the site reads, and the source switch goes back.

MongoDB is faked with mongomock. The upload uses the synthetic fixture export. Each TestClient is its own browser (cookie jar).

Usage (from app/backend): ../../.venv/bin/python -m unittest tests/test_imports.py
"""

import io
import os
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import mongomock
from fastapi.testclient import TestClient

os.environ.setdefault("MONGODB_URI", "mongodb://localhost")
with patch("pymongo.MongoClient", mongomock.MongoClient):
    from app.main import app

FIXTURE = Path(__file__).resolve().parents[3] / "pipeline" / "fixtures" / "apple_health_synthetic"


def _fixture_zip():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.write(FIXTURE / "export.xml", "apple_health_export/export.xml")
        for route in (FIXTURE / "workout-routes").glob("*.gpx"):
            archive.write(route, f"apple_health_export/workout-routes/{route.name}")
    return buffer.getvalue()


class ImportTests(unittest.TestCase):
    def setUp(self):
        # A new client has no cookie, so it is a new viewer. Clear settings so tests don't leak.
        from app.db import settings_collection

        settings_collection.delete_many({})
        self.client = TestClient(app)

    def upload_zip(self, client=None):
        return (client or self.client).post(
            "/imports/apple-health",
            files={"file": ("export.zip", _fixture_zip(), "application/zip")},
        )

    def test_upload_imports_and_switches_only_this_browser(self):
        response = self.upload_zip()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {"imported": 2, "source": "imported"})
        self.assertEqual(self.client.get("/imports/source").json(), {"source": "imported", "importedCount": 2})

        dates = sorted(run["date"] for run in self.client.get("/runs").json())
        self.assertEqual(dates, ["2026-05-02", "2026-05-03"])

    def test_other_browsers_keep_the_demo_data(self):
        self.upload_zip()
        stranger = TestClient(app)
        self.assertEqual(stranger.get("/imports/source").json(), {"source": "runs", "importedCount": 0})
        dates = {run["date"] for run in stranger.get("/runs").json()}
        self.assertNotIn("2026-05-02", dates)
        self.assertNotIn("2026-05-03", dates)

    def test_xml_upload_works_too(self):
        response = self.client.post(
            "/imports/apple-health",
            files={"file": ("export.xml", (FIXTURE / "export.xml").read_bytes(), "text/xml")},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["imported"], 2)

    def test_reupload_replaces_instead_of_duplicating(self):
        self.upload_zip()
        self.upload_zip()
        self.assertEqual(self.client.get("/imports/source").json()["importedCount"], 2)

    def test_switching_back_to_demo_data(self):
        self.upload_zip()
        response = self.client.post("/imports/source", json={"source": "runs"})
        self.assertEqual(response.json(), {"source": "runs"})
        self.assertEqual(self.client.get("/imports/source").json()["source"], "runs")

    def test_switching_to_import_requires_an_upload(self):
        response = TestClient(app).post("/imports/source", json={"source": "imported"})
        self.assertEqual(response.status_code, 409)

    def test_rejects_other_file_types(self):
        response = self.client.post(
            "/imports/apple-health",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        self.assertEqual(response.status_code, 422)

    def test_export_without_running_workouts_is_rejected(self):
        empty = b'<?xml version="1.0"?><HealthData locale="en_US"></HealthData>'
        response = self.client.post(
            "/imports/apple-health",
            files={"file": ("export.xml", empty, "text/xml")},
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("No running workouts", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
