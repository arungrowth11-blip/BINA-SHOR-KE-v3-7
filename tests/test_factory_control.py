from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import factory_control


class FactoryControlTests(unittest.TestCase):
    def test_active_story_is_reported_as_blocked_without_approving_or_editing_it(self):
        path = factory_control.MANIFEST_PATH
        before = path.read_bytes()
        report = factory_control.validate_source("bsk_v4_left_spoon_01")
        after = path.read_bytes()
        self.assertEqual(before, after)
        self.assertEqual(report["status"], "BLOCKED")
        self.assertIn("Owner script approval is pending.", report["blockers"])
        self.assertIn("Owner voice-audition approval is pending.", report["blockers"])
        self.assertTrue(any("Editorial average" in item for item in report["blockers"]))
        self.assertEqual(report["narration_segment_count"], 6)
        self.assertEqual(report["visual_scene_count"], 6)

    def test_doctor_never_prints_local_flow_config_values(self):
        with patch.object(factory_control, "ROOT", Path(".")):
            # This only verifies the shape of the report; no MCP or account call is made.
            report = factory_control.doctor_report()
        encoded = json.dumps(report)
        self.assertTrue(report["secret_values_printed"] is False)
        self.assertIn("no local connector", encoded)
        self.assertNotIn("cookies.json", encoded)

    def test_doctor_uses_ffmpeg_version_flags_supported_by_those_binaries(self):
        with patch.object(factory_control, "_version", wraps=factory_control._version) as version:
            factory_control.doctor_report()
        self.assertIn(("ffmpeg", ["-version"]), [call.args for call in version.call_args_list])
        self.assertIn(("ffprobe", ["-version"]), [call.args for call in version.call_args_list])

    def test_status_without_output_run_does_not_claim_queue_is_empty(self):
        with patch.object(factory_control, "OUTPUT_ROOT", Path("missing-output")):
            report = factory_control.status_report()
        self.assertEqual(report["status"], "NO_PREPARED_RUN")
        self.assertIn("not queried", report["flow_queue"])

    def test_operator_entrypoint_keeps_tts_and_generation_out_of_zero_credit_start(self):
        ps = (factory_control.ROOT / "scripts" / "BSK-Flow.ps1").read_text(encoding="utf-8")
        setup = (factory_control.ROOT / "scripts" / "setup_flow_mcp_windows.ps1").read_text(encoding="utf-8")
        self.assertIn('"doctor"', ps)
        self.assertIn('"validate"', ps)
        self.assertIn('"validate-batch"', ps)
        self.assertIn('"record-job"', ps)
        self.assertNotIn("local_tts_smoke.py", ps)
        self.assertNotIn("flow_generate", ps)
        self.assertNotIn("pocket-tts", setup.lower())
        self.assertNotIn("requirements-asr.txt", setup)


if __name__ == "__main__":
    unittest.main()
