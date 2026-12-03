from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_gpu_runner_namespace():
    source = (ROOT / "scripts" / "kaggle_gpu_runner.py").read_text(encoding="utf-8")
    source = source.replace("MANIFEST = __MANIFEST_JSON__", 'MANIFEST = {"job_id": "offline-test"}', 1)
    namespace = {"__name__": "bsk_gpu_runner_offline_test"}
    exec(compile(source, "scripts/kaggle_gpu_runner.py", "exec"), namespace)
    return namespace


class CameraCoverageTests(unittest.TestCase):
    def test_six_scene_coverage_has_distinct_editorial_functions(self):
        runner = load_gpu_runner_namespace()
        roles = [runner["shot_coverage_instruction"](index, 6) for index in range(1, 7)]
        self.assertEqual(len(set(roles)), 6)
        self.assertIn("ESTABLISHING", roles[0])
        self.assertIn("DETAIL INSERT", roles[2])
        self.assertIn("TURNING-POINT", roles[4])
        self.assertIn("PAYOFF", roles[5])

    def test_coverage_rejects_invalid_scene_indexes(self):
        runner = load_gpu_runner_namespace()
        with self.assertRaisesRegex(ValueError, "outside"):
            runner["shot_coverage_instruction"](0, 6)
        with self.assertRaisesRegex(ValueError, "positive integer"):
            runner["shot_coverage_instruction"](1, 0)

    def test_workflow_prompt_repeats_visual_bible_and_adds_scene_specific_coverage(self):
        runner = load_gpu_runner_namespace()
        runner["node_prompt"] = lambda _objects, node_type, inputs: {
            "class_type": node_type, "inputs": inputs
        }
        bible = "Same charcoal wardrobe, same small apartment, same warm window light."
        story = {"reel_id": "offline_reel", "visual_bible": bible, "beats": [{} for _ in range(6)]}
        prompts = []
        for scene_index in range(1, 7):
            graph = runner["build_api_workflow"](
                {}, {"video_prompt": f"Photoreal shot {scene_index}, one simple action."},
                story, scene_index, f"offline/scene_{scene_index:02d}"
            )
            prompt = graph["6"]["inputs"]["text"]
            self.assertIn("CONTINUITY / LOOK BIBLE: " + bible, prompt)
            self.assertIn("SHOT FUNCTION / CAMERA COVERAGE:", prompt)
            self.assertIn(runner["shot_coverage_instruction"](scene_index, 6), prompt)
            self.assertIn(f"SHOT {scene_index}:", prompt)
            self.assertIn("Do not add people, props, dialogue or events", prompt)
            self.assertIn("High-end stylized-realistic volumetric 3D", prompt)
            self.assertIn("CG 3D adult human character", prompt)
            self.assertIn("Never switch to live-action", prompt)
            self.assertNotIn("Photoreal live-action cinema", prompt)
            prompts.append(prompt)
        self.assertEqual(len(prompts), 6)

    def test_negative_prompt_excludes_2_5d_parallax_slideshow_and_live_action(self):
        runner = load_gpu_runner_namespace()
        negative = runner["NEGATIVE"].lower()
        for token in ("2.5d", "parallax", "slideshow", "live-action footage", "photographed actors"):
            self.assertIn(token, negative)
        self.assertNotIn("cgi,", negative)



class HuggingFaceRevisionTests(unittest.TestCase):
    def test_extracts_snapshot_sha_from_nested_model_subfolder(self):
        runner = load_gpu_runner_namespace()
        sha = "a" * 40
        with tempfile.TemporaryDirectory() as folder:
            cached = Path(folder) / "models--Comfy-Org--Wan-2.2" / "snapshots" / sha / "split_files" / "text_encoders" / "weights.safetensors"
            cached.parent.mkdir(parents=True)
            cached.touch()
            self.assertEqual(runner["hf_cache_revision"](cached), sha)

    def test_extracts_snapshot_sha_through_model_symlink(self):
        runner = load_gpu_runner_namespace()
        sha = "b" * 40
        with tempfile.TemporaryDirectory() as folder:
            cached = Path(folder) / "models--Comfy-Org--Wan-2.2" / "snapshots" / sha / "split_files" / "vae" / "wan2.2_vae.safetensors"
            cached.parent.mkdir(parents=True)
            cached.touch()
            link = Path(folder) / "ComfyUI" / "models" / "vae" / "wan2.2_vae.safetensors"
            link.parent.mkdir(parents=True)
            link.symlink_to(cached)
            self.assertEqual(runner["hf_cache_revision"](link), sha)

    def test_rejects_directory_name_as_locked_revision(self):
        runner = load_gpu_runner_namespace()
        with self.assertRaisesRegex(RuntimeError, "Invalid locked Hugging Face revision for clip"):
            runner["validate_model_revision"]("clip", "text_encoders")

    def test_saved_wan22_clip_and_vae_locks_are_immutable_shas(self):
        lock = json.loads((ROOT / "data" / "toolchain_lock.json").read_text(encoding="utf-8"))
        for key in ("unet", "clip", "vae"):
            self.assertRegex(lock["model_revisions"][key], r"^[0-9a-f]{40}$")
        self.assertEqual(lock["model_revisions"]["clip"], lock["model_revisions"]["vae"])
        self.assertEqual(lock["model_sources"]["unet"]["repo_id"], "timfromhcs/Wan2.2-TI2V-5B-GGUF")
        self.assertEqual(lock["model_sources"]["clip"]["filename"], "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors")
        self.assertEqual(lock["model_sources"]["vae"]["filename"], "split_files/vae/wan2.2_vae.safetensors")


if __name__ == "__main__":
    unittest.main(verbosity=2)
