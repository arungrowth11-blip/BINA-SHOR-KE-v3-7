from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts import descript_transcript_review as review


class DescriptTranscriptReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.run_dir = Path(self.temp.name)
        self.manifest = {
            "run_id": "run-1",
            "reel_id": "story-1",
            "script_sha256": "a" * 64,
            "narration_segments": [
                {"segment_id": "s1", "voiceover": "पापा ने चाय रखी।"},
                {"segment_id": "s2", "voiceover": "बेटा घर लौट आया।"},
            ],
        }
        (self.run_dir / "flow_manifest.json").write_text(
            json.dumps(self.manifest, ensure_ascii=False), encoding="utf-8"
        )
        review.initialize_template(self.run_dir, self.manifest)

    def tearDown(self):
        self.temp.cleanup()

    def _write_review(self, segments, **changes):
        value = json.loads((self.run_dir / "descript_transcript_review.json").read_text(encoding="utf-8"))
        value["segments"] = segments
        value.update(changes)
        (self.run_dir / "descript_transcript_review.json").write_text(
            json.dumps(value, ensure_ascii=False), encoding="utf-8"
        )

    def test_initialized_template_is_pending_until_manual_transcript_is_entered(self):
        report = review.validate_transcript(self.run_dir)
        self.assertEqual(report["status"], "pending_transcript_text")
        self.assertEqual(report["missing_segment_ids"], ["s1", "s2"])
        self.assertEqual(report["human_listen_through"], "still_required")
        self.assertEqual(report["pronunciation_and_audio_quality"], "not_verified_by_transcript_comparison")

    def test_exact_words_match_ignoring_only_punctuation_case_and_spacing(self):
        self._write_review([
            {"segment_id": "s1", "transcribed_text": "पापा ने चाय रखी"},
            {"segment_id": "s2", "transcribed_text": "बेटा, घर लौट आया!"},
        ])
        report = review.validate_transcript(self.run_dir)
        self.assertEqual(report["status"], "script_text_matched_needs_human_audio_listen")
        self.assertEqual(report["mismatches"], [])

    def test_word_mismatch_does_not_pass(self):
        self._write_review([
            {"segment_id": "s1", "transcribed_text": "पापा ने चाय रखी"},
            {"segment_id": "s2", "transcribed_text": "बेटा घर नहीं लौटा"},
        ])
        report = review.validate_transcript(self.run_dir)
        self.assertEqual(report["status"], "transcript_text_mismatch")
        self.assertEqual([row["segment_id"] for row in report["mismatches"]], ["s2"])

    def test_stale_script_hash_is_rejected(self):
        self._write_review([
            {"segment_id": "s1", "transcribed_text": "पापा ने चाय रखी"},
            {"segment_id": "s2", "transcribed_text": "बेटा घर लौट आया"},
        ], script_sha256="b" * 64)
        with self.assertRaisesRegex(ValueError, "script hash changed"):
            review.validate_transcript(self.run_dir)

    def test_extra_or_missing_segment_ids_are_rejected(self):
        self._write_review([
            {"segment_id": "s1", "transcribed_text": "पापा ने चाय रखी"},
            {"segment_id": "s2", "transcribed_text": "बेटा घर लौट आया"},
            {"segment_id": "s3", "transcribed_text": "अतिरिक्त segment"},
        ])
        with self.assertRaisesRegex(ValueError, "segment IDs do not exactly match"):
            review.validate_transcript(self.run_dir)

    def test_report_does_not_claim_pronunciation_or_audio_pass(self):
        self._write_review([
            {"segment_id": "s1", "transcribed_text": "पापा ने चाय रखी"},
            {"segment_id": "s2", "transcribed_text": "बेटा घर लौट आया"},
        ])
        report = review.validate_transcript(self.run_dir)
        encoded = json.dumps(report, ensure_ascii=False).lower()
        self.assertIn("not_verified_by_transcript_comparison", encoded)
        self.assertIn("still_required", encoded)
        self.assertNotIn("pronunciation_pass", encoded)
        self.assertNotIn("audio_quality_pass", encoded)


if __name__ == "__main__":
    unittest.main()
