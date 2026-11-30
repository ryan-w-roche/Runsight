"""The Apple Health converter writes FIT files that load_runs.py reads, using a synthetic export."""
from pathlib import Path
import tempfile
import unittest

import convert_apple_health
import load_runs

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "apple_health_synthetic"


class ConvertAppleHealthTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_converts_only_running_workouts(self):
        written = convert_apple_health.convert_export(FIXTURE, self.out)
        names = sorted(path.name for path in written)
        self.assertEqual(
            names,
            [
                "2026-05-02-063000-Outdoor Running-Apple Health.fit",
                "2026-05-03-180000-Indoor Running-Apple Health.fit",
            ],
        )

    def test_outdoor_run_loads_with_route_and_heart_rate(self):
        convert_apple_health.convert_export(FIXTURE, self.out)
        run = load_runs.parse_run(self.out / "2026-05-02-063000-Outdoor Running-Apple Health.fit")

        self.assertEqual(run["_id"], "2026-05-02-063000")
        self.assertEqual(run["date"], "2026-05-02")
        self.assertEqual(run["totalTimeSeconds"], 1800)
        self.assertAlmostEqual(run["distanceMiles"], 5000 / 1609.344, places=3)
        self.assertEqual(run["totalCalories"], 380)
        self.assertEqual(run["location"], {"lat": 37.7749, "lon": -122.4194})
        self.assertIsNotNone(run["heartRate"])
        # Heart-rate samples in the fixture run from 120 to 169 bpm, so the average stays in range.
        self.assertTrue(120 <= run["heartRate"] <= 169)
        # Route elevation rises and falls, so the ascent should be positive.
        self.assertGreater(run["elevationFeet"], 0)

    def test_indoor_run_has_no_location(self):
        convert_apple_health.convert_export(FIXTURE, self.out)
        run = load_runs.parse_run(self.out / "2026-05-03-180000-Indoor Running-Apple Health.fit")

        self.assertEqual(run["date"], "2026-05-03")
        self.assertEqual(run["totalTimeSeconds"], 1200)
        self.assertAlmostEqual(run["distanceMiles"], 3200 / 1609.344, places=3)
        self.assertIsNone(run["location"])

    def test_existing_files_are_kept_unless_overwrite(self):
        first = convert_apple_health.convert_export(FIXTURE, self.out)
        self.assertEqual(len(first), 2)
        again = convert_apple_health.convert_export(FIXTURE, self.out)
        self.assertEqual(again, [])
        replaced = convert_apple_health.convert_export(FIXTURE, self.out, overwrite=True)
        self.assertEqual(len(replaced), 2)

    def test_same_start_time_is_written_once(self):
        # Two running workouts from different sources can share a start time (and so a run ID).
        workout = (
            '<Workout workoutActivityType="HKWorkoutActivityTypeRunning" duration="20" durationUnit="min" '
            'startDate="2026-04-06 19:22:30 -0700" endDate="2026-04-06 19:42:30 -0700"/>'
        )
        xml = f'<?xml version="1.0"?><HealthData locale="en_US">{workout}{workout}</HealthData>'
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "export.xml").write_text(xml)
            written = convert_apple_health.convert_export(folder, self.out)
        self.assertEqual(len(written), 1)

    def test_empty_export_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "export.xml").write_text('<HealthData locale="en_US"></HealthData>')
            self.assertEqual(convert_apple_health.convert_export(folder, self.out), [])


if __name__ == "__main__":
    unittest.main()
