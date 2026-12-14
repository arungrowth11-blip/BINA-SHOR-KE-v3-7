from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
import wave
from unittest.mock import patch
from pathlib import Path

from scripts import producer
from scripts.flow_mcp_pipeline import (
    DEFAULT_STORY_MANIFEST,
    REEL_REVIEW_SCORE_DIMENSIONS,
    build_narration_validation_manifest,
    choose_reel,
    compose_scene_prompt,
    export_prompts,
    narration_approval_template,
    require_owner_narration_approval,
    render_flow_reel,
    script_sha256,
    validate_clips,
    verify_finalize_approval,
)


def sample_reel():
    voice_lines = [
        "अमन रोज़ दादी के लिए चाय बनाता था",
        "एक शाम उसने कप की आवाज़ सुनी",
        "दादी चुपचाप खाली मेज़ को देख रही थीं",
        "अमन ने अपना हिस्सा भी उन्हें दे दिया",
        "उन्होंने मुस्कुराकर आधी चाय उसके साथ बाँटी",
        "उस दिन दोनों ने बातों में रात बिताई",
    ]
    beats = [
        {
            "video_prompt": (
                f"Stylized 3D scene {index}: the same Indian family member performs a specific visible action "
                "continuously in a warm home kitchen. Hands and face move naturally while the camera tracks "
                "slowly toward the steel cup and table. Keep the character's age, face, clothes, props, room "
                "layout and amber lighting consistent with the visual bible. Show the emotion through body "
                "acting and a clear beginning, middle and end. No text, logo, watermark or subtitle appears."
            ),
            "voiceover": voice_lines[index - 1],
            "screen_text": voice_lines[index - 1],
            "voice_direction": "Natural conversational Hindi, warm and restrained.",
            "visual_query": f"family tea scene {index}",
            "visual_direction": f"दृश्य {index}",
        }
        for index in range(1, 7)
    ]
    concept = {
        "title": "बीस लड्डुओं का चोर",
        "pillar": "family_story",
        "theme": "quiet family care",
        "hook": voice_lines[0],
        "caption": "एक छोटी आदत ने दोनों को फिर साथ बैठा दिया।",
        "hashtags": ["#BinaShorKe", "#HindiStory"],
        "cover_text": "दादी की चाय",
        "visual_bible": "चार वयस्क भारतीय परिवारजन, वही गर्म रोशनी वाला घर और स्टील का डिब्बा।",
        "share_reason": "एक छोटी घरेलू आदत की पहचान योग्य गर्माहट।",
        "narrative_engine": "हर शाम की चाय के ज़रिये देखभाल का चुनाव।",
        "emotional_aftertaste": "सुकून",
        "human_detail": "चाय से उठती भाप और एक साझा कप।",
        "character_contradiction": "अमन जल्दी में रहता है, फिर भी दादी की चाय नहीं भूलता।",
        "cost_of_choice": "अपनी चाय देर से पीना।",
        "editorial_review": {
            "approved": True,
            "scores": {dimension: 4.8 for dimension in REEL_REVIEW_SCORE_DIMENSIONS},
        },
        "beats": beats,
    }
    digest = script_sha256(concept)
    concept["owner_approval"] = {
        "script_approved": True,
        "voice_audition_approved": True,
        "approved_at_ist": "2026-12-14T12:00:00+05:30",
        "script_sha256": digest,
        "voice_script_sha256": digest,
    }
    return {
        "reel_id": "reel_01_test123",
        "title": concept["title"],
        "planned_publish_at": "2026-12-04T19:00:00+05:30",
        "delivery_status": "planned",
        "concept": concept,
    }


class FlowMcpPipelineTests(unittest.TestCase):
    def test_default_flow_story_source_is_separate_from_legacy_kaggle_state(self):
        self.assertEqual(DEFAULT_STORY_MANIFEST.name, "flow_story_manifest.json")
        self.assertNotEqual(DEFAULT_STORY_MANIFEST.name, "pending_gpu_job.json")
        self.assertTrue(DEFAULT_STORY_MANIFEST.parent.name == "data")

    def test_choose_reel_requires_exact_unique_selection(self):
        state = {"reels": [sample_reel()]}
        self.assertEqual(choose_reel(state, None)["reel_id"], "reel_01_test123")
        with self.assertRaises(RuntimeError):
            choose_reel({"reels": [sample_reel(), sample_reel()]}, None)

    def test_default_flow_manifest_is_loadable_and_has_complete_narration_subtitles(self):
        state = json.loads(DEFAULT_STORY_MANIFEST.read_text(encoding="utf-8"))
        reel = next(item for item in state["reels"] if item["reel_id"] == "bsk_v4_left_spoon_01")
        self.assertEqual(reel["reel_id"], "bsk_v4_left_spoon_01")
        beats = reel["concept"]["beats"]
        self.assertEqual(len(beats), 6)
        for beat in beats:
            self.assertTrue(beat["voiceover"].strip())
            self.assertEqual(beat["screen_text"].strip(), beat["voiceover"].strip())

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
            self.assertEqual(manifest["run_id"], run_dir.name)
            self.assertNotEqual(run_dir.name, manifest["reel_id"])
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
            self.assertIn("6-scene batch", task)
            self.assertIn("Do not submit until the owner explicitly approves", task)
            self.assertIn("validate-clips --run-dir", task)
            self.assertIn("finalize --run-dir", task)
            self.assertIn("narration_approval.json", task)
            self.assertIn("no TTS fallback", task)
            self.assertIn("Never publish to Facebook or Instagram", task)

    def test_flow_finalizer_does_not_require_local_gemini_key(self):
        source = (Path(__file__).resolve().parents[1] / "scripts" / "flow_mcp_pipeline.py").read_text(encoding="utf-8")
        self.assertNotIn('os.environ.get("GEMINI_API_KEY"', source)
        self.assertIn("Automated visual AI review was unavailable or incomplete", source)
        self.assertIn("Listen to the complete narration", source)

    def test_each_export_gets_a_new_empty_run_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pending = root / "pending.json"
            pending.write_text(json.dumps({"reels": [sample_reel()]}, ensure_ascii=False), encoding="utf-8")
            output = root / "output"
            first = export_prompts(pending, None, output)
            (first / "flow_clips").mkdir()
            (first / "flow_clips" / "scene_01.mp4").write_bytes(b"old-attempt")
            second = export_prompts(pending, None, output)
            self.assertNotEqual(first, second)
            self.assertFalse((second / "flow_clips").exists())
            manifest = json.loads((second / "flow_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["run_id"], second.name)

    def test_flow_finalizer_requires_verified_recordings_and_restores_environment(self):
        class FakeProducer:
            def render_reel(self, concept, reel_dir, asset_ids, history_asset_ids):
                self.seen = (
                    os.environ.get("BSK_TTS_PROVIDER"),
                    os.environ.get("REQUIRE_AI_VIDEO"),
                    os.environ.get("BSK_HUMAN_NARRATION_GATE_VERIFIED"),
                    os.environ.get("BSK_NARRATION_DIR"),
                )
                return {"ok": True}

        fake = FakeProducer()
        with tempfile.TemporaryDirectory() as temp, patch.dict(
            os.environ,
            {"BSK_TTS_PROVIDER": "gemini", "REQUIRE_AI_VIDEO": "0", "BSK_HUMAN_NARRATION_GATE_VERIFIED": "0"},
        ):
            narration_dir = Path(temp) / "narration"
            narration_dir.mkdir()
            result = render_flow_reel(
                fake, {}, Path("unused"), narration_dir=narration_dir, narration_gate_verified=True,
            )
            self.assertEqual(result, {"ok": True})
            self.assertEqual(fake.seen, ("local", "1", "1", str(narration_dir.resolve())))
            self.assertEqual(os.environ.get("BSK_TTS_PROVIDER"), "gemini")
            self.assertEqual(os.environ.get("REQUIRE_AI_VIDEO"), "0")
            self.assertEqual(os.environ.get("BSK_HUMAN_NARRATION_GATE_VERIFIED"), "0")

    def _audio_fixture(self, folder: Path, count: int = 6) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        for index in range(1, count + 1):
            path = folder / f"beat_{index:02d}.wav"
            with wave.open(str(path), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(24000)
                audio.writeframes((index.to_bytes(2, "little", signed=True)) * 24000)

    def _validated_audio_manifest(self, run_dir: Path, narration_dir: Path, decode_error=None):
        concept = sample_reel()["concept"]
        manifest = {"reel_id": "reel_01_test123", "run_id": run_dir.name}
        approval = {
            "script_sha256": script_sha256(concept),
            "source_story_manifest": str(run_dir / "source_story.json"),
            "script_approved": True,
            "voice_audition_approved": True,
            "approved_at_ist": "2026-12-14T12:00:00+05:30",
        }
        ffprobe_result = subprocess.CompletedProcess(
            args=["ffprobe"],
            returncode=0,
            stdout=json.dumps({
                "streams": [{
                    "codec_type": "audio", "codec_name": "pcm_s16le",
                    "sample_rate": "24000", "channels": 1,
                }],
                "format": {"duration": "4.0"},
            }),
            stderr="",
        )
        with patch("scripts.flow_mcp_pipeline.shutil.which", return_value="ffprobe"), patch(
            "scripts.flow_mcp_pipeline.full_decode_check", side_effect=decode_error,
        ) as decode_check, patch("scripts.flow_mcp_pipeline.subprocess.run", return_value=ffprobe_result):
            result = build_narration_validation_manifest(
                run_dir, narration_dir, manifest, concept, approval, expected_count=6,
            )
        self.assertEqual(decode_check.call_count, 6)
        return result

    def _approve_exact_recordings(self, run_dir: Path, validation_manifest: dict) -> None:
        approval = narration_approval_template(validation_manifest)
        approval.update({
            "owner_listened_to_all_recordings": True,
            "all_words_and_delivery_match_approved_script": True,
            "approved": True,
            "approved_at_ist": "2026-12-14T12:00:00+05:30",
        })
        (run_dir / "narration_approval.json").write_text(
            json.dumps(approval, ensure_ascii=False), encoding="utf-8",
        )

    def test_missing_narration_recording_blocks_six_scene_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            narration_dir = run_dir / "narration_recordings"
            self._audio_fixture(narration_dir, count=5)
            with self.assertRaisesRegex(RuntimeError, "beat_06"):
                self._validated_audio_manifest(run_dir, narration_dir)

    def test_corrupt_narration_decode_blocks_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            narration_dir = run_dir / "narration_recordings"
            self._audio_fixture(narration_dir)
            with self.assertRaisesRegex(RuntimeError, "Full decode failed"):
                self._validated_audio_manifest(
                    run_dir, narration_dir, decode_error=RuntimeError("Full decode failed"),
                )

    def test_extra_beat_recording_blocks_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            narration_dir = run_dir / "narration_recordings"
            self._audio_fixture(narration_dir)
            (narration_dir / "beat_07.wav").write_bytes(b"x" * 4096)
            with self.assertRaisesRegex(RuntimeError, "unexpected beat audio files"):
                self._validated_audio_manifest(run_dir, narration_dir)

    def test_missing_owner_approval_creates_pending_template_and_blocks(self):
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            narration_dir = run_dir / "narration_recordings"
            self._audio_fixture(narration_dir)
            validation = self._validated_audio_manifest(run_dir, narration_dir)
            with self.assertRaisesRegex(RuntimeError, "listen to every recording"):
                require_owner_narration_approval(run_dir, validation)
            saved = json.loads((run_dir / "narration_approval.json").read_text(encoding="utf-8"))
            self.assertFalse(saved["approved"])

    def test_changed_audio_hash_invalidates_owner_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            narration_dir = run_dir / "narration_recordings"
            self._audio_fixture(narration_dir)
            approved_manifest = self._validated_audio_manifest(run_dir, narration_dir)
            self._approve_exact_recordings(run_dir, approved_manifest)
            with wave.open(str(narration_dir / "beat_06.wav"), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(24000)
                audio.writeframes((b"\x01\x00") * 24000)
            changed_manifest = self._validated_audio_manifest(run_dir, narration_dir)
            with self.assertRaisesRegex(RuntimeError, "recordings changed after owner approval"):
                require_owner_narration_approval(run_dir, changed_manifest)

    def test_stale_script_hash_invalidates_recording_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            narration_dir = run_dir / "narration_recordings"
            self._audio_fixture(narration_dir)
            validation = self._validated_audio_manifest(run_dir, narration_dir)
            self._approve_exact_recordings(run_dir, validation)
            approval_path = run_dir / "narration_approval.json"
            approval = json.loads(approval_path.read_text(encoding="utf-8"))
            approval["script_sha256"] = "stale"
            approval_path.write_text(json.dumps(approval), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "different script"):
                require_owner_narration_approval(run_dir, validation)

    def test_changed_script_and_voice_hashes_invalidate_finalization_approval(self):
        concept = sample_reel()["concept"]
        digest = script_sha256(concept)
        concept["owner_approval"] = {
            "script_approved": True,
            "voice_audition_approved": True,
            "approved_at_ist": "2026-12-14T12:00:00+05:30",
            "script_sha256": digest,
            "voice_script_sha256": digest,
        }
        with tempfile.TemporaryDirectory() as temp:
            story_path = Path(temp) / "story.json"
            story_path.write_text("{}", encoding="utf-8")
            manifest = {
                "reel_id": "reel_01_test123",
                "source_story_manifest": str(story_path),
                "script_sha256": digest,
            }
            with patch(
                "scripts.flow_mcp_pipeline.choose_reel",
                return_value={"concept": concept},
            ):
                stale_script = dict(manifest, script_sha256="old-script-hash")
                with self.assertRaisesRegex(RuntimeError, "run script hash"):
                    verify_finalize_approval(stale_script, concept)
                concept["owner_approval"]["voice_script_sha256"] = "old-voice-hash"
                with self.assertRaisesRegex(RuntimeError, "script or voice approval hash is stale"):
                    verify_finalize_approval(manifest, concept)

    def test_source_voice_audition_hash_must_match_current_script(self):
        reel = sample_reel()
        state = {"reels": [reel]}
        concept = reel["concept"]
        digest = script_sha256(concept)
        concept["owner_approval"] = {
            "script_approved": True,
            "voice_audition_approved": True,
            "approved_at_ist": "2026-12-14T12:00:00+05:30",
            "script_sha256": digest,
            "voice_script_sha256": digest,
        }
        choose_reel(state, reel["reel_id"])
        concept["owner_approval"]["voice_script_sha256"] = "stale-voice-audition-hash"
        with self.assertRaisesRegex(RuntimeError, "approved voice audition changed"):
            choose_reel(state, reel["reel_id"])

    def test_exact_six_recordings_open_render_gate(self):
        class FakeProducer:
            def render_reel(self, concept, reel_dir, asset_ids, history_asset_ids):
                self.gate = os.environ.get("BSK_HUMAN_NARRATION_GATE_VERIFIED")
                return {"ok": True}

        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            narration_dir = run_dir / "narration_recordings"
            self._audio_fixture(narration_dir)
            validation = self._validated_audio_manifest(run_dir, narration_dir)
            self._approve_exact_recordings(run_dir, validation)
            self.assertEqual(
                require_owner_narration_approval(run_dir, validation)["approval_file"],
                "narration_approval.json",
            )
            producer = FakeProducer()
            result = render_flow_reel(
                producer, sample_reel()["concept"], run_dir, narration_dir=narration_dir,
                narration_gate_verified=True,
            )
            self.assertEqual(result, {"ok": True})
            self.assertEqual(producer.gate, "1")

    def test_flow_render_gate_stays_closed_without_verified_recordings(self):
        with self.assertRaisesRegex(RuntimeError, "requires verified owner approval"):
            render_flow_reel(object(), {}, Path("unused"))

    def test_ai_video_producer_rejects_synthetic_tts_fallback(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {
            "REQUIRE_AI_VIDEO": "1",
            "BSK_HUMAN_NARRATION_GATE_VERIFIED": "1",
            "BSK_NARRATION_DIR": "",
        }, clear=False):
            with self.assertRaisesRegex(RuntimeError, "No synthetic TTS fallback"):
                producer.render_reel(sample_reel()["concept"], Path(temp), set(), set())

    def test_validate_rejects_clip_directory_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            run_dir = Path(temp)
            (run_dir / "flow_manifest.json").write_text(json.dumps({
                "reel_id": "reel_test", "expected_scene_count": 1, "clips_directory": "../outside"
            }), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "inside the current run folder"):
                validate_clips(run_dir)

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

