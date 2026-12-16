from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import factory_control


class FactoryControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "repo"
        self.home = Path(self.temp.name) / "user-home"
        self.codex_home = Path(self.temp.name) / "codex-home"
        self.root.mkdir()
        self.home.mkdir()
        self.codex_home.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def _doctor(self, *, codex_home: Path | None = None):
        env = {"HOME": str(self.home)}
        if codex_home is not None:
            env["CODEX_HOME"] = str(codex_home)
        with patch.object(factory_control, "ROOT", self.root), patch.dict(os.environ, env, clear=True), patch.object(
            factory_control, "_version", return_value={"available": True, "version": "v26.10.0"}
        ):
            return factory_control.doctor_report()

    def _write_config(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    @staticmethod
    def _npx_config(package: str = "google-flow-browser-mcp") -> str:
        return f'''[mcp_servers.flow_mcp]
command = "npx"
args = ["-y", "{package}", "serve"]
'''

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
        self._write_config(
            self.home / ".codex" / "config.toml",
            self._npx_config() + '\n[mcp_servers.flow_mcp.env]\nAPI_TOKEN = "do-not-print-this-secret"\n',
        )
        report = self._doctor()
        encoded = json.dumps(report)
        self.assertTrue(report["secret_values_printed"] is False)
        self.assertIn("no local connector", encoded)
        self.assertNotIn("cookies.json", encoded)
        self.assertNotIn("do-not-print-this-secret", encoded)
        self.assertEqual(report["integrations"]["google_flow"]["live_server_health"], "not_checked")
        self.assertEqual(report["integrations"]["google_flow"]["authenticated_session"], "not_checked")

    def test_user_level_codex_config_is_discovered(self):
        self._write_config(self.home / ".codex" / "config.toml", self._npx_config())
        report = self._doctor()
        self.assertTrue(report["checks"]["flow_mcp_config_present"])
        self.assertTrue(report["checks"]["flow_mcp_server_entry_present"])
        self.assertTrue(report["checks"]["flow_mcp_configured"])
        self.assertIn({"source": "user", "file_present": True, "toml_valid": True, "flow_mcp_entry_present": True, "supported_launcher": True, "status": "configured"}, report["integrations"]["google_flow"]["sources"])

    def test_trusted_repository_codex_config_is_discovered(self):
        self._write_config(self.root / ".codex" / "config.toml", self._npx_config())
        report = self._doctor()
        self.assertTrue(report["checks"]["flow_mcp_configured"])
        self.assertIn("repository", [row["source"] for row in report["integrations"]["google_flow"]["sources"] if row["status"] == "configured"])

    def test_codex_home_config_is_discovered(self):
        self._write_config(self.codex_home / "config.toml", self._npx_config())
        report = self._doctor(codex_home=self.codex_home)
        self.assertTrue(report["checks"]["flow_mcp_configured"])
        self.assertIn("codex_home", [row["source"] for row in report["integrations"]["google_flow"]["sources"] if row["status"] == "configured"])

    def test_missing_configs_fail_closed_without_claiming_live_health(self):
        report = self._doctor()
        self.assertFalse(report["checks"]["flow_mcp_config_present"])
        self.assertFalse(report["checks"]["flow_mcp_server_entry_present"])
        self.assertFalse(report["checks"]["flow_mcp_configured"])
        self.assertIn("flow_mcp_configured", report["blockers"])
        self.assertEqual(report["integrations"]["google_flow"]["live_server_health"], "not_checked")

    def test_obsolete_or_incorrect_package_name_does_not_configure_flow(self):
        self._write_config(
            self.home / ".codex" / "config.toml",
            self._npx_config("@flow-mcp/cli@2.14.0"),
        )
        report = self._doctor()
        self.assertTrue(report["checks"]["flow_mcp_server_entry_present"])
        self.assertFalse(report["checks"]["flow_mcp_configured"])
        source = next(row for row in report["integrations"]["google_flow"]["sources"] if row["source"] == "user")
        self.assertEqual(source["status"], "unsupported_launcher")

    def test_correct_cmd_exe_windows_launcher_is_recognized(self):
        self._write_config(
            self.root / ".codex" / "config.toml",
            '''[mcp_servers.flow_mcp]
command = "C:\\\\Windows\\\\System32\\\\cmd.exe"
args = ["/c", "npx", "-y", "google-flow-browser-mcp", "serve"]
''',
        )
        report = self._doctor()
        self.assertTrue(report["checks"]["flow_mcp_configured"])
        self.assertEqual(report["integrations"]["google_flow"]["live_server_health"], "not_checked")

    def test_direct_npx_launcher_is_recognized(self):
        self._write_config(self.root / ".codex" / "config.toml", self._npx_config())
        report = self._doctor()
        self.assertTrue(report["checks"]["flow_mcp_configured"])

    def test_invalid_toml_is_reported_without_echoing_config_contents(self):
        self._write_config(
            self.home / ".codex" / "config.toml",
            'private_token = "never echo this value"\ninvalid = [\n',
        )
        report = self._doctor()
        encoded = json.dumps(report)
        self.assertFalse(report["checks"]["flow_mcp_configured"])
        self.assertNotIn("never echo this value", encoded)
        source = next(row for row in report["integrations"]["google_flow"]["sources"] if row["source"] == "user")
        self.assertEqual(source["status"], "invalid_toml")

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
