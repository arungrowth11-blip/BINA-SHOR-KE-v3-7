from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import producer  # noqa: E402
import studio_pipeline  # noqa: E402


class StrictReelQATests(unittest.TestCase):
    def valid_build(self):
        return {
            "technical": {
                "technical_checks_passed": True,
                "rendered_frame_visual_qa": {"status": "reviewed", "critical_issue": False},
                "full_video_motion_diagnostics": {"status": "passed"},
                "ocr_qa": {"status": "passed"},
                "local_hindi_asr_transcript_qa": {"status": "likely_match"},
                "sha256": "a" * 64,
            }
        }

    def sample_beats(self):
        return [
            {"screen_text": f"दृश्य {i} की बात", "overlay_text": f"मुख्य संकेत {i}"}
            for i in range(1, 7)
        ]

    def test_visual_qa_timeout_is_not_a_pass(self):
        with self.assertRaisesRegex(RuntimeError, "did not complete"):
            producer.enforce_visual_qa({"status": "not_completed", "reason": "timeout"})

    def test_visual_qa_critical_warning_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "critical visual defect"):
            producer.enforce_visual_qa({"status": "warning", "critical_issue": True})

    def test_visual_qa_requires_explicit_reviewed_status(self):
        producer.enforce_visual_qa({"status": "reviewed", "critical_issue": False})

    def test_full_qa_gate_accepts_only_complete_evidence(self):
        self.assertTrue(studio_pipeline.ensure_reel_qa_passed(self.valid_build()))

    def test_full_qa_gate_rejects_visual_timeout(self):
        build = self.valid_build()
        build["technical"]["rendered_frame_visual_qa"]["status"] = "not_completed"
        with self.assertRaisesRegex(RuntimeError, "visual QA did not complete"):
            studio_pipeline.ensure_reel_qa_passed(build)

    def test_full_qa_gate_rejects_motion_review_required(self):
        build = self.valid_build()
        build["technical"]["full_video_motion_diagnostics"]["status"] = "review_required"
        with self.assertRaisesRegex(RuntimeError, "Motion diagnostics failed"):
            studio_pipeline.ensure_reel_qa_passed(build)

    def test_full_qa_gate_rejects_ocr_failure(self):
        build = self.valid_build()
        build["technical"]["ocr_qa"]["status"] = "failed"
        with self.assertRaisesRegex(RuntimeError, "OCR QA failed"):
            studio_pipeline.ensure_reel_qa_passed(build)

    def test_full_qa_gate_rejects_audio_transcript_mismatch(self):
        build = self.valid_build()
        build["technical"]["local_hindi_asr_transcript_qa"]["status"] = "review_required"
        with self.assertRaisesRegex(RuntimeError, "Audio transcript QA failed"):
            studio_pipeline.ensure_reel_qa_passed(build)

    def test_full_qa_gate_requires_final_mp4_sha256(self):
        build = self.valid_build()
        build["technical"]["sha256"] = "not-a-checksum"
        with self.assertRaisesRegex(RuntimeError, "SHA-256"):
            studio_pipeline.ensure_reel_qa_passed(build)

    def test_ocr_qa_rejects_a_missing_final_beat_caption(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            frames = []
            outputs = []
            beats = self.sample_beats()
            for i in range(12):
                frame = root / f"frame_{i + 1}.jpg"
                frame.write_bytes(b"frame")
                frames.append(frame)
                beat_index = i // 2
                text = beats[beat_index]["screen_text"] if beat_index < 5 else ""
                outputs.append(SimpleNamespace(returncode=0, stdout=text, stderr=""))
            with (
                patch.object(producer.shutil, "which", return_value="/usr/bin/tesseract"),
                patch.object(producer.subprocess, "run", side_effect=outputs),
            ):
                report = producer.ocr_qa(frames, beats, root)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["failed_beats"], [6])

    def test_ocr_qa_passes_when_all_six_beats_are_recognized(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            frames = []
            outputs = []
            beats = self.sample_beats()
            for i in range(12):
                frame = root / f"frame_{i + 1}.jpg"
                frame.write_bytes(b"frame")
                frames.append(frame)
                outputs.append(SimpleNamespace(returncode=0, stdout=beats[i // 2]["screen_text"], stderr=""))
            with (
                patch.object(producer.shutil, "which", return_value="/usr/bin/tesseract"),
                patch.object(producer.subprocess, "run", side_effect=outputs),
            ):
                report = producer.ocr_qa(frames, beats, root)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["failed_beats"], [])

    def test_launch_workflow_retries_only_one_transient_visual_qa_timeout(self):
        body = (ROOT / ".github" / "workflows" / "launch-laddu-reel.yml").read_text(encoding="utf-8")
        self.assertIn("retry-finalize", body)
        self.assertIn("retry_finalization_count", body)
        self.assertIn("rendered-frame visual qa did not complete", body.lower())
        self.assertIn("no GPU dispatch", body)


if __name__ == "__main__":
    unittest.main()
