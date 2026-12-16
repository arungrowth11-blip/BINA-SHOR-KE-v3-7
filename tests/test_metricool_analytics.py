from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import metricool_analytics as analytics
from scripts import producer


class MetricoolAnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "metricool_export_normalized.csv"
        self.destination = self.root / "performance_log.csv"

    def tearDown(self):
        self.temp.cleanup()

    def _write(self, rows):
        with self.source.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=analytics.INPUT_FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)

    def _row(self, **changes):
        row = {field: "" for field in analytics.INPUT_FIELDS}
        row.update({
            "observed_at_ist": "2026-12-16T18:00:00+05:30",
            "title": "Actual reel",
            "pillar": "micro_story",
            "views_24h": "1000",
            "reach": "800",
            "average_watch_time_seconds": "12.5",
            "completion_rate_percent": "45",
            "shares": "20",
            "saves": "18",
            "comments": "3",
            "profile_visits": "40",
            "new_follows": "5",
            "new_follows_per_1000_views": "",
            "source": "metricool:instagram",
        })
        row.update(changes)
        return row

    def test_import_preserves_actual_metrics_and_is_idempotent(self):
        self._write([self._row()])
        first = analytics.import_csv(self.source, self.destination)
        second = analytics.import_csv(self.source, self.destination)
        self.assertEqual(first, {"appended": 1, "duplicates_skipped": 0, "total_rows": 1})
        self.assertEqual(second, {"appended": 0, "duplicates_skipped": 1, "total_rows": 1})
        with self.destination.open("r", encoding="utf-8", newline="") as stream:
            row = next(csv.DictReader(stream))
        self.assertEqual(row["source"], "metricool:instagram")
        self.assertEqual(row["new_follows_per_1000_views"], "5.0000")
        self.assertEqual(row["views_24h"], "1000")

    def test_conflicting_duplicate_is_rejected_without_changing_existing_file(self):
        self._write([self._row()])
        analytics.import_csv(self.source, self.destination)
        before = self.destination.read_bytes()
        self._write([self._row(shares="21")])
        with self.assertRaisesRegex(ValueError, "Conflicting duplicate"):
            analytics.import_csv(self.source, self.destination)
        self.assertEqual(self.destination.read_bytes(), before)

    def test_missing_or_timezone_free_observation_timestamp_is_rejected(self):
        for stamp in ("", "2026-12-16T18:00:00", "2026-12-16T12:30:00+00:00"):
            with self.subTest(stamp=stamp):
                self._write([self._row(observed_at_ist=stamp)])
                with self.assertRaisesRegex(ValueError, "observed_at_ist"):
                    analytics.import_csv(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_out_of_range_completion_percentage_is_rejected(self):
        self._write([self._row(completion_rate_percent="101")])
        with self.assertRaisesRegex(ValueError, "between 0 and 100"):
            analytics.import_csv(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_schema_mismatch_is_rejected(self):
        self.source.write_text("title,views\nActual reel,1000\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Missing columns"):
            analytics.import_csv(self.source, self.destination)

    def test_source_network_is_required_for_network_specific_feedback(self):
        self._write([self._row(source="")])
        with self.assertRaisesRegex(ValueError, "identify the Metricool export/network"):
            analytics.import_csv(self.source, self.destination)

    def test_imported_rows_are_consumed_by_creator_performance_feedback(self):
        self._write([self._row()])
        with patch.object(producer, "HISTORY_PATH", self.root / "history.json"), patch.object(
            producer, "PERFORMANCE_PATH", self.destination
        ):
            (self.root / "history.json").write_text('{"performance": []}', encoding="utf-8")
            analytics.import_csv(self.source, self.destination)
            history = producer.load_history()
            context = producer.performance_context(history)
        self.assertEqual(len(history["performance"]), 1)
        self.assertEqual(history["performance"][0]["source"], "metricool:instagram")
        self.assertEqual(context["posts_with_metrics"], 1)

    def test_imported_rows_are_consumed_without_a_history_json_file(self):
        self._write([self._row()])
        missing_history = self.root / "history.json"
        with patch.object(producer, "HISTORY_PATH", missing_history), patch.object(
            producer, "PERFORMANCE_PATH", self.destination
        ):
            analytics.import_csv(self.source, self.destination)
            history = producer.load_history()
        self.assertFalse(missing_history.exists())
        self.assertEqual(len(history["performance"]), 1)
        self.assertEqual(history["performance"][0]["source"], "metricool:instagram")

    def test_imported_rows_survive_an_invalid_history_json_file(self):
        self._write([self._row()])
        invalid_history = self.root / "history.json"
        invalid_history.write_text("{invalid", encoding="utf-8")
        with patch.object(producer, "HISTORY_PATH", invalid_history), patch.object(
            producer, "PERFORMANCE_PATH", self.destination
        ):
            analytics.import_csv(self.source, self.destination)
            history = producer.load_history()
        self.assertEqual(len(history["performance"]), 1)


if __name__ == "__main__":
    unittest.main()
