from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.flow_mcp_pipeline import (
    choose_reel,
    compose_scene_prompt,
    export_prompts,
    validate_clips,
)


def sample_reel():
    beats = [
        {
            "video_prompt": f"Stylized 3D scene {index}: a character performs a clear action with continuous motion, warm lighting and a moving camera.",
            "voiceover": f"हिंदी पंक्ति {index}",
            "visual_direction": f"दृश्य {index}",
        }
        for index in range(1, 7)
    ]
    concept = {
        "title": "बीस लड्डुओं का चोर",
        "visual_bible": "चार वयस्क भारतीय परिवारजन, वही गर्म रोशनी वाला घर और स्टील का डिब्बा।",
        "beats": beats,
    }
    return {
        "reel_id": "reel_01_test123",
        "title": concept["title"],
        "planned_publish_at": "2026-12-04T19:00:00+05:30",
        "delivery_status": "planned",
        "concept": concept,
    }


class FlowMcpPipelineTests(unittest.TestCase):
    def test_choose_reel_requires_exact_unique_selection(self):
        state = {"reels": [sample_reel()]}
        self.assertEqual(choose_reel(state, None)["reel_id"], "reel_01_test123")
        with self.assertRaises(RuntimeError):
            choose_reel({"reels": [sample_reel(), sample_reel()]}, None)

    def test_reel_id_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            reel = sample_reel()
            reel["reel_id"] = "../escape"
            pending = root / "pending.json"
            pending.write_text(json.dumps({"reels": [reel]}, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "unsafe path characters"):
                export_prompts(pending, None, root / "output")

    def test_scene_prompt_carries_visual_bible_and_no_text_guardrails(self):
        reel = sample_reel()
        prompt = compose_scene_prompt(reel["concept"], reel["concept"]["beats"][0], 1)
        self.assertIn(reel["concept"]["visual_bible"], prompt)
        self.assertIn("No titles, subtitles, text, logos, watermarks", prompt)
        self.assertIn("one continuous, genuinely animated vertical 9:16 video shot", prompt)

    def test_export_writes_one_manifest_and_each_scene_prompt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pending = root / "pending.json"
            pending.write_text(json.dumps({"job_id": "unit-test", "status": "gpu_failed", "reels": [sample_reel()]}, ensure_ascii=False), encoding="utf-8")
            output = root / "output"
            run_dir = export_prompts(pending, None, output)
            manifest = json.loads((run_dir / "flow_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["provider"], "google_flow_browser_mcp")
            self.assertEqual(manifest["expected_scene_count"], 6)
            self.assertTrue(manifest["owner_approval_required_per_credit_spend"])
            self.assertFalse(manifest["meta_auto_publish"])
            for index in range(1, 7):
                self.assertTrue((run_dir / "prompts" / f"scene_{index:02d}.md").is_file())

    def test_export_writes_local_agent_task_sheet(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pending = root / "pending.json"
            pending.write_text(json.dumps({"job_id": "unit-test", "reels": [sample_reel()]}, ensure_ascii=False), encoding="utf-8")
            run_dir = export_prompts(pending, None, root / "output")
            task = (run_dir / "FLOW_MCP_TASK.md").read_text(encoding="utf-8")
            self.assertIn("six-scene batch", task)
            self.assertIn("Do not submit until the owner explicitly approves", task)
            self.assertIn("Never publish to Facebook or Instagram", task)

    def test_flow_finalizer_does_not_require_local_gemini_key(self):
        source = (Path(__file__).resolve().parents[1] / "scripts" / "flow_mcp_pipeline.py").read_text(encoding="utf-8")
        self.assertNotIn('os.environ.get("GEMINI_API_KEY"', source)
        self.assertIn("Automated visual AI review was unavailable or incomplete", source)
        self.assertIn("Listen to the complete narration", source)

    def test_validate_refuses_missing_scene_without_partial_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            (run_dir / "flow_manifest.json").write_text(json.dumps({
                "reel_id": "reel_test", "expected_scene_count": 1, "clips_directory": "flow_clips"
            }), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Missing Flow scene"):
                validate_clips(run_dir)
            self.assertFalse((run_dir / "flow_clip_validation.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
