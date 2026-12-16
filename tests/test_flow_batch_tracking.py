from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts import flow_batch_tracking as tracking


class FlowBatchTrackingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.run_dir = Path(self.temp.name)
        self.manifest = {
            "reel_id": "adaptive_test",
            "run_id": "adaptive_test_20261216",
            "script_sha256": "a" * 64,
            "visual_scenes": [
                {"scene_id": "visual_a", "prompt": "first exact prompt"},
                {"scene_id": "visual_b", "prompt": "second exact prompt"},
            ],
        }
        (self.run_dir / "flow_manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        tracking.initialize_tracking(self.run_dir, self.manifest)

    def tearDown(self):
        self.temp.cleanup()

    def _approve(self):
        path = self.run_dir / "flow_cost_approval.json"
        approval = json.loads(path.read_text(encoding="utf-8"))
        for index, row in enumerate(approval["jobs"], 1):
            row.update({
                "model": "live-visible-model-id",
                "aspect_ratio": "9:16",
                "duration_seconds": 8,
                "resolution": "360p",
                "output_count": 1,
                "displayed_credit_cost": 4 + index,
            })
        approval["total_displayed_credit_cost"] = 11
        approval["verified_from_visible_ui"] = True
        approval["owner_approved"] = True
        approval["approved_at_ist"] = "2026-12-16T18:00:00+05:30"
        path.write_text(json.dumps(approval), encoding="utf-8")
        approval["batch_fingerprint_sha256"] = tracking.print_fingerprint(self.run_dir)
        path.write_text(json.dumps(approval), encoding="utf-8")

    def test_new_run_has_no_submitted_jobs_or_cost_approval(self):
        ledger = json.loads((self.run_dir / "flow_job_ledger.json").read_text(encoding="utf-8"))
        approval = json.loads((self.run_dir / "flow_cost_approval.json").read_text(encoding="utf-8"))
        self.assertEqual(ledger["status"], "not_submitted")
        self.assertTrue(all(row["job_id"] is None and row["status"] == "not_submitted" for row in ledger["jobs"]))
        self.assertFalse(approval["owner_approved"])
        self.assertTrue(all(row["displayed_credit_cost"] is None for row in approval["jobs"]))

    def test_cost_gate_blocks_missing_live_ui_cost(self):
        with self.assertRaisesRegex(ValueError, "duration confirmed in the visible UI"):
            tracking.validate_approval(self.run_dir)

    def test_cost_gate_blocks_missing_exact_credit_estimate(self):
        path = self.run_dir / "flow_cost_approval.json"
        approval = json.loads(path.read_text(encoding="utf-8"))
        for row in approval["jobs"]:
            row.update({"model": "live-visible-model-id", "duration_seconds": 8})
        path.write_text(json.dumps(approval), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "exact integer credit estimate"):
            tracking.validate_approval(self.run_dir)

    def test_visible_settings_cost_sum_and_owner_hash_validate(self):
        self._approve()
        result = tracking.validate_approval(self.run_dir)
        self.assertEqual(result["total_displayed_credit_cost"], 11)
        self.assertTrue(result["owner_approved"])

    def test_changed_prompt_invalidates_approval(self):
        self._approve()
        self.manifest["visual_scenes"][0]["prompt"] += " changed"
        (self.run_dir / "flow_manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "prompt hashes do not match"):
            tracking.validate_approval(self.run_dir)

    def test_one_scene_cannot_be_bound_to_two_job_ids(self):
        self._approve()
        tracking.record_job(self.run_dir, "visual_a", "ab12cd34", "queued")
        with self.assertRaisesRegex(ValueError, "already bound"):
            tracking.record_job(self.run_dir, "visual_a", "ef56gh78", "queued")
        with self.assertRaisesRegex(ValueError, "already bound to another scene"):
            tracking.record_job(self.run_dir, "visual_b", "ab12cd34", "queued")

    def test_uncertain_submission_blocks_a_new_job_until_existing_id_is_reconciled(self):
        self._approve()
        tracking.mark_uncertain(self.run_dir, "visual_a")
        with self.assertRaisesRegex(ValueError, "uncertain"):
            tracking.record_job(self.run_dir, "visual_a", "ab12cd34", "queued")
        tracking.resolve_uncertain(self.run_dir, "visual_a", "ab12cd34", "running")
        ledger = json.loads((self.run_dir / "flow_job_ledger.json").read_text(encoding="utf-8"))
        row = next(item for item in ledger["jobs"] if item["scene_id"] == "visual_a")
        self.assertEqual(row["job_id"], "ab12cd34")
        self.assertEqual(row["status"], "running")

    def test_terminal_failure_cannot_be_overwritten_to_hide_failure_or_retry(self):
        self._approve()
        tracking.record_job(self.run_dir, "visual_a", "ab12cd34", "failed")
        with self.assertRaisesRegex(ValueError, "terminal"):
            tracking.record_job(self.run_dir, "visual_a", "ab12cd34", "queued")

    def test_finalization_requires_every_scene_job_to_be_complete(self):
        self._approve()
        tracking.record_job(self.run_dir, "visual_a", "ab12cd34", "complete")
        with self.assertRaisesRegex(ValueError, "every approved scene"):
            tracking.verify_complete_jobs(self.run_dir)
        tracking.record_job(self.run_dir, "visual_b", "ef56gh78", "complete")
        self.assertEqual(tracking.verify_complete_jobs(self.run_dir)["status"], "all_jobs_complete")

    def test_finalization_rejects_a_tampered_ledger_with_missing_scene(self):
        self._approve()
        for scene_id, job_id in (("visual_a", "ab12cd34"), ("visual_b", "ef56gh78")):
            tracking.record_job(self.run_dir, scene_id, job_id, "complete")
        path = self.run_dir / "flow_job_ledger.json"
        ledger = json.loads(path.read_text(encoding="utf-8"))
        ledger["jobs"].pop()
        path.write_text(json.dumps(ledger), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "scene IDs do not exactly match"):
            tracking.verify_complete_jobs(self.run_dir)

    def test_finalization_requires_status_observed_from_flow_mcp(self):
        self._approve()
        tracking.record_job(self.run_dir, "visual_a", "ab12cd34", "complete")
        tracking.record_job(self.run_dir, "visual_b", "ef56gh78", "complete")
        path = self.run_dir / "flow_job_ledger.json"
        ledger = json.loads(path.read_text(encoding="utf-8"))
        ledger["jobs"][0]["status_source"] = "manual_guess"
        path.write_text(json.dumps(ledger), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "every approved scene"):
            tracking.verify_complete_jobs(self.run_dir)


if __name__ == "__main__":
    unittest.main()
