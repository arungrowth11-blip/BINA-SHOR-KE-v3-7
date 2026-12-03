from __future__ import annotations

import os
import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import requests

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import producer  # noqa: E402


def _response(status_code: int = 200, body: dict | None = None, text: str = "") -> Mock:
    response = Mock()
    response.status_code = status_code
    response.text = text or ("OK" if status_code < 400 else "simulated provider error")
    response.headers = {}
    response.json.return_value = body or {}
    return response


def _chat_response(content: str, cost: str = "0", model_id: str | None = None) -> Mock:
    return _response(
        200,
        {
            "id": "gen-test-001",
            "model": model_id or producer.OPENROUTER_FREE_MODEL_ALLOWLIST[0],
            "usage": {"cost": cost, "prompt_tokens": 12, "completion_tokens": 8},
            "choices": [{"message": {"content": content}}],
        },
    )


def _openrouter_catalog_response(price: str = "0") -> Mock:
    models = []
    for model_id in producer.OPENROUTER_FREE_MODEL_ALLOWLIST:
        models.append({
            "id": model_id,
            "pricing": {"prompt": price, "completion": price, "request": "0", "image": "0"},
            "architecture": {"input_modalities": ["text", "image"]},
        })
    return _response(200, {"data": models})


def _gemini_503() -> requests.HTTPError:
    response = _response(503, text="simulated Gemini high demand")
    return requests.HTTPError("Gemini HTTP 503: simulated high demand", response=response)


class ProviderFallbackIntegrationTests(unittest.TestCase):
    """Exercise the production router with deterministic, mocked provider responses.

    No real API keys, network requests, story generation, TTS, Kaggle, or Telegram
    are used. The direct provider connectivity workflow is a separate live test.
    """

    def setUp(self) -> None:
        producer._PROVIDER_COOLDOWN_UNTIL.clear()
        producer._PROVIDER_DISABLED_THIS_RUN.clear()
        producer._OPENROUTER_MODEL_COOLDOWN_UNTIL.clear()
        producer._OPENROUTER_MODEL_CATALOG_CACHE = None
        producer._OPENROUTER_MODEL_CATALOG_AT = 0.0
        producer._OPENROUTER_CALLS_THIS_PROCESS = 0
        producer._OPENROUTER_USAGE_EVENTS.clear()
        producer._LAST_VISUAL_PROVIDER_USED = None
        producer._LAST_TEXT_PROVIDER_USED = None
        self.env = patch.dict(os.environ, {"BSK_TEXT_PROVIDER": "gemini"}, clear=False)
        self.env.start()
        self.keys = patch.multiple(
            producer,
            GEMINI_API_KEY="test-gemini-key",
            GROQ_API_KEY="test-groq-key",
            MISTRAL_API_KEY="test-mistral-key",
            MISTRAL_FREE_ONLY=False,
            OPENROUTER_API_KEY="",
            OPENROUTER_FREE_ONLY=False,
            CF_WORKERS_AI_ENABLED=False,
            CF_ACCOUNT_ID="",
            CF_API_TOKEN="",
        )
        self.keys.start()
        self.sleep = patch.object(producer.time, "sleep")
        self.sleep.start()

    def tearDown(self) -> None:
        self.sleep.stop()
        self.keys.stop()
        self.env.stop()
        producer._PROVIDER_COOLDOWN_UNTIL.clear()
        producer._PROVIDER_DISABLED_THIS_RUN.clear()
        producer._OPENROUTER_MODEL_COOLDOWN_UNTIL.clear()
        producer._OPENROUTER_MODEL_CATALOG_CACHE = None
        producer._OPENROUTER_MODEL_CATALOG_AT = 0.0
        producer._OPENROUTER_CALLS_THIS_PROCESS = 0
        producer._OPENROUTER_USAGE_EVENTS.clear()
        producer._LAST_VISUAL_PROVIDER_USED = None
        producer._LAST_TEXT_PROVIDER_USED = None

    def _gemini_repeated_failure(self, error: Exception) -> list[Exception]:
        # gemini_json performs three bounded attempts before returning to text_json.
        return [error, error, error]

    def test_gemini_503_routes_to_groq_and_does_not_call_mistral(self) -> None:
        groq_response = _chat_response('{"status":"ok","provider":"groq"}')
        with patch.object(
            producer, "_gemini_json_request", side_effect=self._gemini_repeated_failure(_gemini_503())
        ), patch.object(producer.requests, "post", return_value=groq_response) as http_post:
            result = producer.text_json("system", "integration test", temperature=0.0, timeout=3)

        self.assertEqual(result, {"status": "ok", "provider": "groq"})
        self.assertEqual(http_post.call_count, 1)
        self.assertEqual(http_post.call_args.args[0], "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(producer._LAST_TEXT_PROVIDER_USED, "groq")
        self.assertIn("gemini", producer._PROVIDER_COOLDOWN_UNTIL)

    def test_openrouter_free_provider_uses_allowlisted_zero_cost_model_and_json_mode(self) -> None:
        model_id = producer.OPENROUTER_FREE_MODEL_ALLOWLIST[0]
        response = _chat_response('{"status":"ok","provider":"openrouter-free"}', model_id=model_id)
        with patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), patch.object(
            producer, "OPENROUTER_FREE_ONLY", True
        ), patch.object(producer.requests, "get", return_value=_openrouter_catalog_response()) as http_get, patch.object(
            producer.requests, "post", return_value=response
        ) as http_post:
            result = producer.openrouter_free_json("system", "return json", temperature=0.0, timeout=3)

        self.assertEqual(result, {"status": "ok", "provider": "openrouter-free"})
        self.assertEqual(http_get.call_args.args[0], "https://openrouter.ai/api/v1/models")
        self.assertEqual(http_post.call_args.args[0], "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(http_post.call_args.kwargs["json"]["model"], model_id)
        self.assertTrue(http_post.call_args.kwargs["json"]["model"].endswith(":free"))
        self.assertEqual(http_post.call_args.kwargs["json"]["response_format"], {"type": "json_object"})
        self.assertEqual(http_post.call_args.kwargs["headers"]["Authorization"], "Bearer test-openrouter-key")
        self.assertTrue(producer._OPENROUTER_USAGE_EVENTS[-1]["cost_verified_zero"])

    def test_openrouter_rejects_nonzero_live_catalog_pricing_before_request(self) -> None:
        with patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), patch.object(
            producer, "OPENROUTER_FREE_ONLY", True
        ), patch.object(producer.requests, "get", return_value=_openrouter_catalog_response("0.000001")), patch.object(
            producer.requests, "post"
        ) as http_post:
            with self.assertRaisesRegex(RuntimeError, "verified zero pricing"):
                producer.openrouter_free_json("system", "return json", timeout=3)
        http_post.assert_not_called()

    def test_openrouter_disables_provider_if_actual_generation_cost_is_nonzero(self) -> None:
        model_id = producer.OPENROUTER_FREE_MODEL_ALLOWLIST[0]
        response = _chat_response('{"status":"should-not-be-accepted"}', cost="0.000001", model_id=model_id)
        with patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), patch.object(
            producer, "OPENROUTER_FREE_ONLY", True
        ), patch.object(producer.requests, "get", return_value=_openrouter_catalog_response()), patch.object(
            producer.requests, "post", return_value=response
        ):
            with self.assertRaisesRegex(RuntimeError, "non-zero or invalid billed cost"):
                producer.openrouter_free_json("system", "return json", timeout=3)
        self.assertIn("openrouter", producer._PROVIDER_DISABLED_THIS_RUN)

    def test_openrouter_model_429_opens_model_circuit_and_falls_back_to_next_free_model(self) -> None:
        first, second = producer.OPENROUTER_FREE_MODEL_ALLOWLIST[:2]
        rate_limited = _response(429, {"error": {"message": "rate limit"}})
        success = _chat_response('{"status":"ok"}', model_id=second)
        with patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), patch.object(
            producer, "OPENROUTER_FREE_ONLY", True
        ), patch.object(producer.requests, "get", return_value=_openrouter_catalog_response()), patch.object(
            producer.requests, "post", side_effect=[rate_limited, success]
        ) as http_post:
            result = producer.openrouter_free_json("system", "return json", timeout=3)
        self.assertEqual(result, {"status": "ok"})
        self.assertEqual(http_post.call_count, 2)
        self.assertEqual(http_post.call_args_list[0].kwargs["json"]["model"], first)
        self.assertEqual(http_post.call_args_list[1].kwargs["json"]["model"], second)
        self.assertIn(first, producer._OPENROUTER_MODEL_COOLDOWN_UNTIL)

    def test_openrouter_generation_endpoint_must_confirm_zero_cost_when_usage_omits_cost(self) -> None:
        model_id = producer.OPENROUTER_FREE_MODEL_ALLOWLIST[0]
        response = _response(200, {
            "id": "gen-cost-lookup",
            "model": model_id,
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            "choices": [{"message": {"content": '{"status":"ok"}'}}],
        })
        generation = _response(200, {"data": {"total_cost": "0"}})
        with patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), patch.object(
            producer, "OPENROUTER_FREE_ONLY", True
        ), patch.object(producer.requests, "get", side_effect=[_openrouter_catalog_response(), generation]) as http_get, patch.object(
            producer.requests, "post", return_value=response
        ):
            result = producer.openrouter_free_json("system", "return json", timeout=3)
        self.assertEqual(result, {"status": "ok"})
        self.assertEqual(http_get.call_count, 2)
        self.assertTrue(producer._OPENROUTER_USAGE_EVENTS[-1]["cost_verified_zero"])

    def test_openrouter_disables_provider_when_generation_cost_lookup_fails(self) -> None:
        model_id = producer.OPENROUTER_FREE_MODEL_ALLOWLIST[0]
        response = _response(200, {
            "id": "gen-cost-lookup-fail",
            "model": model_id,
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            "choices": [{"message": {"content": '{"status":"must-not-be-accepted"}'}}],
        })
        generation_error = _response(503, {"error": "usage service unavailable"})
        with patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), patch.object(
            producer, "OPENROUTER_FREE_ONLY", True
        ), patch.object(producer.requests, "get", side_effect=[_openrouter_catalog_response(), generation_error]), patch.object(
            producer.requests, "post", return_value=response
        ):
            with self.assertRaisesRegex(RuntimeError, "cost verification failed"):
                producer.openrouter_free_json("system", "return json", timeout=3)
        self.assertIn("openrouter", producer._PROVIDER_DISABLED_THIS_RUN)

    def test_openrouter_per_process_cap_blocks_before_network_request(self) -> None:
        with patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), patch.object(
            producer, "OPENROUTER_FREE_ONLY", True
        ), patch.object(producer, "_OPENROUTER_CALLS_THIS_PROCESS", producer.OPENROUTER_MAX_CALLS_PER_PROCESS), patch.object(
            producer.requests, "get"
        ) as http_get, patch.object(producer.requests, "post") as http_post:
            with self.assertRaisesRegex(RuntimeError, "per-process request cap"):
                producer.openrouter_free_json("system", "return json", timeout=3)
        http_get.assert_not_called()
        http_post.assert_not_called()

    def test_require_env_blocks_production_when_required_openrouter_secret_is_missing(self) -> None:
        with patch.dict("os.environ", {"BSK_REQUIRE_OPENROUTER_KEY": "true"}), patch.object(
            producer, "GEMINI_API_KEY", "gemini-test"
        ), patch.object(producer, "TELEGRAM_BOT_TOKEN", "telegram-test"), patch.object(
            producer, "OPENROUTER_API_KEY", ""
        ), patch.object(producer, "OPENROUTER_FREE_ONLY", True):
            with self.assertRaisesRegex(RuntimeError, "OPENROUTER_API_KEY"):
                producer.require_env()

    def test_openrouter_vision_fallback_encodes_frames_and_uses_image_capable_free_model(self) -> None:
        model_id = producer.OPENROUTER_FREE_MODEL_ALLOWLIST[0]
        response = _chat_response('{"scores":{"style_compliance":5}}', model_id=model_id)
        with tempfile.TemporaryDirectory() as folder:
            frame = Path(folder) / "frame.jpg"
            frame.write_bytes(b"fake-jpeg-bytes")
            with patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), patch.object(
                producer, "OPENROUTER_FREE_ONLY", True
            ), patch.object(producer.requests, "get", return_value=_openrouter_catalog_response()), patch.object(
                producer.requests, "post", return_value=response
            ) as http_post:
                result = producer.openrouter_free_json_with_images("system", "inspect", [frame], timeout=3)
        self.assertEqual(result, {"scores": {"style_compliance": 5}})
        user_content = http_post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertEqual(user_content[0], {"type": "text", "text": "inspect"})
        self.assertTrue(user_content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))

    def test_visual_qa_uses_openrouter_free_vision_after_gemini_503(self) -> None:
        review = {
            "scores": {
                "text_legibility": 4, "devanagari_rendering": 4, "anatomy_integrity": 4,
                "story_visual_match": 4, "safe_composition": 4, "visual_quality": 4,
                "style_compliance": 4, "adult_cast_compliance": 4, "identity_continuity": 4,
            },
            "critical_issue": False,
            "notes": ["Frames reviewed"],
            "confidence": "medium",
        }
        def fake_frame_extract(command, timeout=60):
            Path(command[-1]).write_bytes(b"frame-bytes" * 300)
            return None

        with tempfile.TemporaryDirectory() as folder:
            reel_dir = Path(folder)
            with patch.object(producer, "GEMINI_API_KEY", "test-gemini-key"), patch.object(
                producer, "OPENROUTER_API_KEY", "test-openrouter-key"
            ), patch.object(producer, "OPENROUTER_FREE_ONLY", True), patch.object(
                producer, "run_cmd", side_effect=fake_frame_extract
            ), patch.object(
                producer, "gemini_json_with_images", side_effect=RuntimeError("Gemini HTTP 503")
            ), patch.object(
                producer, "openrouter_free_json_with_images", return_value=review
            ) as openrouter_vision:
                result = producer.visual_qa(reel_dir / "reel.mp4", reel_dir, 18.0, [3.0] * 6)

        self.assertEqual(result["status"], "reviewed")
        self.assertEqual(result["provider"], "openrouter")
        openrouter_vision.assert_called_once()

    def test_visual_qa_uses_cloudflare_vision_after_gemini_and_openrouter_fail(self) -> None:
        review = {
            "scores": {
                "text_legibility": 4, "devanagari_rendering": 4, "anatomy_integrity": 4,
                "story_visual_match": 4, "safe_composition": 4, "visual_quality": 4,
                "style_compliance": 4, "adult_cast_compliance": 4, "identity_continuity": 4,
            },
            "critical_issue": False,
            "notes": ["Frames reviewed"],
            "confidence": "medium",
        }
        def fake_frame_extract(command, timeout=60):
            Path(command[-1]).write_bytes(b"frame-bytes" * 300)
            return None

        with tempfile.TemporaryDirectory() as folder:
            reel_dir = Path(folder)
            with patch.object(producer, "GEMINI_API_KEY", "test-gemini-key"), \
                 patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), \
                 patch.object(producer, "OPENROUTER_FREE_ONLY", True), \
                 patch.object(producer, "CF_WORKERS_AI_ENABLED", True), \
                 patch.object(producer, "CF_ACCOUNT_ID", "account-id"), \
                 patch.object(producer, "CF_API_TOKEN", "cf-token"), \
                 patch.object(producer, "CF_VISION_META_LICENSE_ACCEPTED", True), \
                 patch.object(producer, "run_cmd", side_effect=fake_frame_extract), \
                 patch.object(producer, "gemini_json_with_images", side_effect=RuntimeError("Gemini HTTP 503")), \
                 patch.object(producer, "openrouter_free_json_with_images", side_effect=RuntimeError("OpenRouter HTTP 429")), \
                 patch.object(producer, "cloudflare_vision_json", return_value=review) as cloudflare_vision:
                result = producer.visual_qa(reel_dir / "reel.mp4", reel_dir, 18.0, [3.0] * 6)

        self.assertEqual(result["status"], "reviewed")
        self.assertEqual(result["provider"], "cloudflare")
        cloudflare_vision.assert_called_once()


    def test_secret_redaction_removes_google_query_key_and_bearer_values(self) -> None:
        with patch.object(producer, "GEMINI_API_KEY", "sensitive-google-key-123"):
            safe = producer.redact_sensitive_text(
                "https://example.invalid/generate?key=sensitive-google-key-123 Authorization: Bearer token-secret"
            )
        self.assertNotIn("sensitive-google-key-123", safe)
        self.assertNotIn("token-secret", safe)
        self.assertIn("[REDACTED]", safe)

    def test_openrouter_free_provider_fails_closed_without_explicit_free_only_flag(self) -> None:
        with patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), patch.object(
            producer, "OPENROUTER_FREE_ONLY", False
        ), patch.object(producer.requests, "post") as http_post:
            with self.assertRaisesRegex(RuntimeError, "BSK_OPENROUTER_FREE_ONLY"):
                producer.openrouter_free_json("system", "return json", timeout=3)
        http_post.assert_not_called()

    def test_gemini_and_groq_failures_recover_through_openrouter_free_only(self) -> None:
        with patch.object(
            producer, "_gemini_json_request", side_effect=self._gemini_repeated_failure(_gemini_503())
        ), patch.object(producer, "groq_json", side_effect=RuntimeError("Groq HTTP 429: try again in 120s")), patch.object(
            producer, "OPENROUTER_API_KEY", "test-openrouter-key"
        ), patch.object(producer, "OPENROUTER_FREE_ONLY", True), patch.object(
            producer, "openrouter_free_json", return_value={"status": "ok", "provider": "openrouter-free"}
        ) as openrouter:
            result = producer.text_json("system", "integration test", temperature=0.0, timeout=3)

        self.assertEqual(result, {"status": "ok", "provider": "openrouter-free"})
        openrouter.assert_called_once()
        self.assertEqual(producer._LAST_TEXT_PROVIDER_USED, "openrouter")
        self.assertIn("gemini", producer._PROVIDER_COOLDOWN_UNTIL)
        self.assertIn("groq", producer._PROVIDER_COOLDOWN_UNTIL)

    def test_groq_malformed_json_fails_closed_without_unattested_mistral(self) -> None:
        groq_bad_json = _chat_response("This is not JSON")
        with patch.object(
            producer, "_gemini_json_request", side_effect=self._gemini_repeated_failure(_gemini_503())
        ), patch.object(producer.requests, "post", return_value=groq_bad_json) as http_post:
            with self.assertRaisesRegex(RuntimeError, "All configured free text providers failed"):
                producer.text_json("system", "integration test", temperature=0.0, timeout=3)

        urls = [call.args[0] for call in http_post.call_args_list]
        self.assertEqual(urls, ["https://api.groq.com/openai/v1/chat/completions"])
        self.assertIsNone(producer._LAST_TEXT_PROVIDER_USED)

    def test_gemini_and_groq_timeouts_fail_closed_without_unattested_mistral(self) -> None:
        timeout = requests.Timeout("simulated upstream timeout")
        with patch.object(
            producer, "_gemini_json_request", side_effect=self._gemini_repeated_failure(timeout)
        ), patch.object(producer.requests, "post", side_effect=requests.Timeout("Groq timeout")) as http_post:
            with self.assertRaisesRegex(RuntimeError, "All configured free text providers failed"):
                producer.text_json("system", "integration test", temperature=0.0, timeout=3)

        urls = [call.args[0] for call in http_post.call_args_list]
        self.assertEqual(urls, ["https://api.groq.com/openai/v1/chat/completions"])
        self.assertIn("gemini", producer._PROVIDER_COOLDOWN_UNTIL)
        self.assertIn("groq", producer._PROVIDER_COOLDOWN_UNTIL)
        self.assertNotIn("mistral", producer._PROVIDER_COOLDOWN_UNTIL)

    def test_independent_editorial_review_uses_an_alternate_provider_then_mistral(self) -> None:
        # The draft writer was Gemini, so the reviewer must try Groq before Mistral.
        producer._LAST_TEXT_PROVIDER_USED = "gemini"
        with patch.object(producer, "MISTRAL_FREE_ONLY", True), \
             patch.object(producer, "groq_json", side_effect=RuntimeError("Groq HTTP 503: simulated outage")) as groq, \
             patch.object(producer, "mistral_json", return_value={"review": "mistral"}) as mistral, \
             patch.object(producer, "gemini_json") as gemini:
            result = producer.independent_review_json("reviewer system", "review this draft", timeout=3)

        self.assertEqual(result, {"review": "mistral"})
        groq.assert_called_once()
        mistral.assert_called_once()
        gemini.assert_not_called()

    def test_all_free_providers_fail_closed_without_cloudflare_or_paid_fallback(self) -> None:
        groq_503 = _response(503, text="simulated Groq 503")
        with patch.object(
            producer, "_gemini_json_request", side_effect=self._gemini_repeated_failure(_gemini_503())
        ), patch.object(producer.requests, "post", return_value=groq_503) as http_post, patch.object(
            producer, "cloudflare_json", side_effect=AssertionError("Cloudflare must remain disabled")
        ) as cloudflare:
            with self.assertRaisesRegex(RuntimeError, "All configured free text providers failed; no paid fallback was attempted"):
                producer.text_json("system", "integration test", temperature=0.0, timeout=3)

        urls = [call.args[0] for call in http_post.call_args_list]
        self.assertEqual(urls, ["https://api.groq.com/openai/v1/chat/completions"])
        cloudflare.assert_not_called()
        self.assertTrue({"gemini", "groq"}.issubset(producer._PROVIDER_COOLDOWN_UNTIL))
        self.assertNotIn("mistral", producer._PROVIDER_COOLDOWN_UNTIL)


if __name__ == "__main__":
    unittest.main(verbosity=2)
