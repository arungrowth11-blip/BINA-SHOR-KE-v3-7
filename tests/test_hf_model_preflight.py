from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import hf_model_preflight as preflight  # noqa: E402


class HuggingFacePreflightTests(unittest.TestCase):
    def setUp(self) -> None:
        self.revision = "a" * 40
        self.source = {
            "repo_id": "owner/model",
            "filename": "split_files/text_encoders/model.safetensors",
        }

    def test_component_requires_immutable_commit_sha(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "immutable 40-character commit SHA"):
            preflight.verify_component("clip", self.source, "text_encoders")

    def test_component_checks_metadata_sha_file_and_resolve_url(self) -> None:
        def fake_request(url: str, method: str = "GET", timeout: int = 25):
            if method == "HEAD":
                self.assertIn(f"/resolve/{self.revision}/", url)
                return 200, "https://cdn-lfs.huggingface.co/model-file", b""
            self.assertIn(f"/api/models/owner/model/revision/{self.revision}", url)
            metadata = {
                "id": "owner/model",
                "sha": self.revision,
                "siblings": [{"rfilename": self.source["filename"]}],
            }
            return 200, "https://huggingface.co/api/models/owner/model/revision/" + self.revision, json.dumps(metadata).encode()

        with patch.object(preflight, "_request", side_effect=fake_request) as mocked:
            evidence = preflight.verify_component("clip", self.source, self.revision)

        self.assertEqual(evidence["revision"], self.revision)
        self.assertEqual(evidence["resolve_http_status"], 200)
        self.assertEqual(mocked.call_count, 2)
        self.assertNotIn("resolve_final_url", evidence)

    def test_component_rejects_metadata_sha_mismatch(self) -> None:
        def fake_request(url: str, method: str = "GET", timeout: int = 25):
            metadata = {
                "id": "owner/model",
                "sha": "b" * 40,
                "siblings": [{"rfilename": self.source["filename"]}],
            }
            return 200, url, json.dumps(metadata).encode()

        with patch.object(preflight, "_request", side_effect=fake_request):
            with self.assertRaisesRegex(RuntimeError, "resolved owner/model"):
                preflight.verify_component("clip", self.source, self.revision)

    def test_component_rejects_missing_file_at_pinned_revision(self) -> None:
        def fake_request(url: str, method: str = "GET", timeout: int = 25):
            if method == "HEAD":
                return 200, url, b""
            metadata = {"id": "owner/model", "sha": self.revision, "siblings": [{"rfilename": "other.safetensors"}]}
            return 200, url, json.dumps(metadata).encode()

        with patch.object(preflight, "_request", side_effect=fake_request):
            with self.assertRaisesRegex(RuntimeError, "locked file is absent"):
                preflight.verify_component("clip", self.source, self.revision)

    def test_toolchain_requires_all_three_components(self) -> None:
        lock = {
            "status": "locked",
            "model_revisions": {"unet": self.revision, "clip": self.revision},
            "model_sources": {"unet": self.source, "clip": self.source},
        }
        with self.assertRaisesRegex(RuntimeError, "vae"):
            preflight.verify_toolchain(lock)

    def test_toolchain_preflights_all_three_locked_components(self) -> None:
        lock = {
            "status": "locked",
            "model_revisions": {key: self.revision for key in ("unet", "clip", "vae")},
            "model_sources": {key: self.source for key in ("unet", "clip", "vae")},
        }
        evidence = {
            "id": "owner/model",
            "sha": self.revision,
            "siblings": [{"rfilename": self.source["filename"]}],
        }

        def fake_request(url: str, method: str = "GET", timeout: int = 25):
            if method == "HEAD":
                return 200, "https://cdn-lfs.huggingface.co/model-file", b""
            return 200, "https://huggingface.co/api/models/owner/model/revision/" + self.revision, json.dumps(evidence).encode()

        with patch.object(preflight, "_request", side_effect=fake_request) as mocked:
            results = preflight.verify_toolchain(lock)

        self.assertEqual([item["component"] for item in results], ["unet", "clip", "vae"])
        self.assertEqual(mocked.call_count, 6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
