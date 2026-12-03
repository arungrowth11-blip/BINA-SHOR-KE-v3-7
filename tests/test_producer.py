from __future__ import annotations

import base64
import json
import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import producer  # noqa: E402


class FactoryLogicTests(unittest.TestCase):
    def setUp(self):
        producer._PROVIDER_COOLDOWN_UNTIL.clear()
        producer._PROVIDER_DISABLED_THIS_RUN.clear()
        producer._LAST_TEXT_PROVIDER_USED = None
        # Never let unit tests use the real repository OpenRouter secret.
        # Tests that exercise OpenRouter must provide an explicit mock key.
        self._original_openrouter_api_key = producer.OPENROUTER_API_KEY
        producer.OPENROUTER_API_KEY = ""
        # Production workflows may require the repository secret; this unit test
        # intentionally exercises local optional-key behavior instead.
        self._original_require_openrouter_key_env = os.environ.pop("BSK_REQUIRE_OPENROUTER_KEY", None)

    def tearDown(self):
        producer.OPENROUTER_API_KEY = self._original_openrouter_api_key
        if self._original_require_openrouter_key_env is None:
            os.environ.pop("BSK_REQUIRE_OPENROUTER_KEY", None)
        else:
            os.environ["BSK_REQUIRE_OPENROUTER_KEY"] = self._original_require_openrouter_key_env

    def sample_concept(self):
        voice = [
            "पहले वह बिना सोचे सबकी मदद कर देता था।",
            "धीरे धीरे लोग इसे उसकी अपनी जिम्मेदारी समझने लगे।",
            "एक दिन उसके अपने जरूरी काम भी रुक गए।",
            "उसने पहली बार अपनी सीमा साफ शब्दों में बताई।",
            "कुछ लोग नाराज हुए, लेकिन कुछ ने उसकी बात समझी।",
            "अपनी सीमा तय करना हमेशा स्वार्थ नहीं होता।",
        ]
        overlays = ["अनुरोधों की शुरुआत", "बढ़ती अपेक्षाएँ", "छूटा हुआ काम", "नई सीमा", "दो अलग प्रतिक्रियाएँ", "सीख का निष्कर्ष"]
        queries = ["hands writing notebook desk", "phone notification desk", "unfinished notebook coffee", "hand turning phone down", "quiet empty office chair", "closed notebook warm lamp"]
        beats = []
        for i in range(6):
            beats.append({
                "voiceover": voice[i],
                "screen_text": f"दृश्य {i+1} की बात",
                "visual_query": queries[i],
                "visual_direction": f"This shot adds narrative context number {i+1}.",
                "video_prompt": f"Photoreal vertical live-action film shot {i+1}, close-up of a real notebook on a scratched oak desk under a warm practical tungsten lamp, 50mm macro lens with shallow depth of field, slow controlled handheld camera drift, soft natural shadows and realistic wood grain, faint dust in the light beam, muted charcoal and amber colour grade, believable exposure and slight sensor grain, one simple physically plausible movement, no visible face, no readable text, subtitles, logos or watermark.",
                "overlay_type": "note" if i != 3 else "contrast",
                "overlay_text": overlays[i],
            })
        return {
            "title": "सीमा तय करना",
            "theme": "एक मददगार व्यक्ति को देर से पता चलता है कि दूसरों की अपेक्षाएँ उसकी जिम्मेदारी नहीं हैं।",
            "visual_bible": "Restrained naturalistic cinematic visuals, charcoal and warm amber practical light, anonymous everyday environments.",
            "share_reason": "The story gives a friend a simple way to think about boundaries without telling them what to do.",
            "narrative_engine": "A small choice has a quiet but visible cost",
            "emotional_aftertaste": "A little relief mixed with the sadness of a changed friendship",
            "human_detail": "A half-filled notebook left open beside a cooling cup of tea",
            "character_contradiction": "He wants to be dependable but resents being assumed available",
            "cost_of_choice": "One friend reacts coldly after he finally declines a request",
            "hook": "जब उसने पहली बार ना कहा",
            "beats": beats,
            "caption": "हर अनुरोध आपका कर्तव्य नहीं होता।",
            "hashtags": ["#BinaShorKe", "#HindiStories", "#SelfRespect"],
            "cover_text": "एक साफ सीमा",
        }

    def test_groq_openai_compatible_json_request(self):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"choices": [{"message": {"content": '{"ok": true}'}}]}
        with patch.object(producer, "GROQ_API_KEY", "test-key"), patch.object(producer.requests, "post", return_value=response) as mocked:
            result = producer.groq_json("system", "make json")
        self.assertTrue(result["ok"])
        self.assertEqual(mocked.call_args.args[0], "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(mocked.call_args.kwargs["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(mocked.call_args.kwargs["json"]["model"], producer.GROQ_TEXT_MODEL)
        self.assertEqual(mocked.call_args.kwargs["json"]["max_completion_tokens"], 4096)
        self.assertEqual(mocked.call_args.kwargs["json"]["response_format"], {"type": "json_object"})

    def test_mistral_free_mode_uses_chat_completions_endpoint(self):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"choices": [{"message": {"content": '{"ok": true}'}}]}
        with patch.object(producer, "MISTRAL_API_KEY", "test-mistral-key"), patch.object(producer, "MISTRAL_FREE_ONLY", True), patch.object(producer.requests, "post", return_value=response) as mocked:
            result = producer.mistral_json("system", "make json")
        self.assertTrue(result["ok"])
        self.assertEqual(mocked.call_args.args[0], "https://api.mistral.ai/v1/chat/completions")
        self.assertEqual(mocked.call_args.kwargs["headers"]["Authorization"], "Bearer test-mistral-key")
        self.assertEqual(mocked.call_args.kwargs["json"]["model"], "ministral-8b-latest")

    def test_mistral_requires_explicit_free_only_attestation(self):
        with patch.object(producer, "MISTRAL_API_KEY", "test-mistral-key"), patch.object(producer, "MISTRAL_FREE_ONLY", False), patch.object(producer.requests, "post") as mocked:
            with self.assertRaisesRegex(RuntimeError, "disabled unless BSK_MISTRAL_FREE_ONLY"):
                producer.mistral_json("system", "make json")
        mocked.assert_not_called()
        with patch.object(producer, "MISTRAL_API_KEY", "test-mistral-key"), patch.object(producer, "MISTRAL_FREE_ONLY", False):
            self.assertNotIn("mistral", [name for name, _ in producer._text_provider_order()])

    def test_cloudflare_is_disabled_without_explicit_free_only_flag(self):
        with patch.object(producer, "CF_WORKERS_AI_ENABLED", False), patch.object(producer, "CF_ACCOUNT_ID", "account"), patch.object(producer, "CF_API_TOKEN", "token"), patch.object(producer.requests, "post") as mocked:
            with self.assertRaisesRegex(RuntimeError, "disabled"):
                producer.cloudflare_json("system", "prompt")
        mocked.assert_not_called()

    def test_cloudflare_opt_in_route_uses_gpt_oss_responses_api_and_output_text(self):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"status": "completed", "output_text": '{"ok": true}', "output": []}
        with patch.object(producer, "CF_WORKERS_AI_ENABLED", True), patch.object(producer, "CF_ACCOUNT_ID", "account-id"), patch.object(producer, "CF_API_TOKEN", "cf-token"), patch.object(producer.requests, "post", return_value=response) as mocked:
            result = producer.cloudflare_json("system", "make json")
        self.assertTrue(result["ok"])
        self.assertEqual(mocked.call_args.args[0], "https://api.cloudflare.com/client/v4/accounts/account-id/ai/v1/responses")
        payload = mocked.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "@cf/openai/gpt-oss-20b")
        self.assertEqual(payload["reasoning"], {"effort": "low"})
        self.assertEqual(payload["max_output_tokens"], 3072)
        self.assertEqual(payload["input"][0]["role"], "system")
        self.assertFalse(payload["stream"])


    def test_cloudflare_responses_api_extracts_nested_assistant_output_text(self):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "status": "completed",
            "output": [
                {"type": "reasoning", "summary": []},
                {"type": "message", "role": "assistant", "content": [
                    {"type": "output_text", "text": '{"ok": true}'}
                ]},
            ],
        }
        with patch.object(producer, "CF_WORKERS_AI_ENABLED", True), \
             patch.object(producer, "CF_ACCOUNT_ID", "account-id"), \
             patch.object(producer, "CF_API_TOKEN", "cf-token"), \
             patch.object(producer.requests, "post", return_value=response):
            result = producer.cloudflare_json("system", "make json")
        self.assertTrue(result["ok"])


    def test_cloudflare_responses_api_rejects_incomplete_output_with_diagnostic(self):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "status": "incomplete",
            "incomplete_details": {"reason": "max_output_tokens"},
            "output": [{"type": "reasoning"}],
        }
        with patch.object(producer, "CF_WORKERS_AI_ENABLED", True), \
             patch.object(producer, "CF_ACCOUNT_ID", "account-id"), \
             patch.object(producer, "CF_API_TOKEN", "cf-token"), \
             patch.object(producer.requests, "post", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "did not complete.*max_output_tokens"):
                producer.cloudflare_json("system", "make json")


    def test_cloudflare_vision_requires_explicit_meta_licence_acceptance(self):
        with patch.object(producer, "CF_WORKERS_AI_ENABLED", True), \
             patch.object(producer, "CF_ACCOUNT_ID", "account-id"), \
             patch.object(producer, "CF_API_TOKEN", "cf-token"), \
             patch.object(producer, "CF_VISION_META_LICENSE_ACCEPTED", False), \
             patch.object(producer.requests, "post") as mocked:
            with self.assertRaisesRegex(RuntimeError, "accepts Meta"):
                producer.cloudflare_vision_json("system", "review", [Path("unused.jpg")])
        mocked.assert_not_called()

    def test_cloudflare_vision_uses_run_endpoint_and_encoded_contact_sheet(self):
        from PIL import Image
        review = {"scores": {
            "text_legibility": 4, "devanagari_rendering": 4, "anatomy_integrity": 4,
            "story_visual_match": 4, "safe_composition": 4, "visual_quality": 4,
            "style_compliance": 4, "adult_cast_compliance": 4, "identity_continuity": 4,
        }, "critical_issue": False, "notes": [], "confidence": "medium"}
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"success": True, "result": {"response": json.dumps(review)}}
        with tempfile.TemporaryDirectory() as folder:
            frame = Path(folder) / "frame_1.jpg"
            Image.new("RGB", (90, 160), (80, 120, 160)).save(frame)
            with patch.object(producer, "CF_WORKERS_AI_ENABLED", True), \
                 patch.object(producer, "CF_ACCOUNT_ID", "account-id"), \
                 patch.object(producer, "CF_API_TOKEN", "cf-token"), \
                 patch.object(producer, "CF_VISION_META_LICENSE_ACCEPTED", True), \
                 patch.object(producer.requests, "post", return_value=response) as mocked:
                result = producer.cloudflare_vision_json("system", "review all frames", [frame])
        self.assertEqual(result["scores"]["style_compliance"], 4)
        self.assertEqual(
            mocked.call_args.args[0],
            "https://api.cloudflare.com/client/v4/accounts/account-id/ai/run/@cf/meta/llama-3.2-11b-vision-instruct",
        )
        self.assertTrue(mocked.call_args.kwargs["json"]["image"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(len(mocked.call_args.kwargs["json"]["messages"]), 2)


    def test_gemini_retry_honours_retry_after_header(self):
        response = Mock()
        response.headers = {"Retry-After": "12"}
        error = producer.requests.HTTPError("Gemini HTTP 503: high demand", response=response)
        with patch.object(producer, "_gemini_json_request", side_effect=[error, {"ok": True}]), \
             patch.object(producer.time, "sleep") as sleep:
            result = producer.gemini_json("system", "prompt")
        self.assertTrue(result["ok"])
        sleep.assert_called_once_with(12)

    def test_provider_cooldown_honours_groq_retry_after_text(self):
        error = RuntimeError("Groq HTTP 429: Please try again in 1.4775s.")
        with patch.object(producer.time, "monotonic", return_value=100.0):
            self.assertAlmostEqual(producer._provider_retry_after_seconds(error), 1.4775)
            producer._provider_failure_cooldown("groq", error)
        self.assertAlmostEqual(producer._PROVIDER_COOLDOWN_UNTIL["groq"], 101.9775)

    def test_independent_review_retries_after_short_groq_rate_limit_hint(self):
        error = RuntimeError("Groq HTTP 429: Please try again in 1.4775s.")
        with (
            patch.object(producer, "GEMINI_API_KEY", ""),
            patch.object(producer, "GROQ_API_KEY", "groq-key"),
            patch.object(producer, "MISTRAL_API_KEY", ""),
            patch.object(producer, "OPENROUTER_API_KEY", ""),
            patch.object(producer, "CF_WORKERS_AI_ENABLED", False),
            patch.object(producer, "groq_json", side_effect=[error, {"critic": "groq"}]) as groq,
            patch.object(producer.time, "monotonic", side_effect=[100.0, 100.0, 102.0]),
            patch.object(producer.time, "sleep") as sleep,
        ):
            result = producer.independent_review_json("system", "prompt")
        self.assertEqual(result["critic"], "groq")
        self.assertEqual(groq.call_count, 2)
        sleep.assert_called_once()
        self.assertAlmostEqual(sleep.call_args.args[0], 1.9775)

    def test_independent_review_does_not_wait_for_long_quota_reset(self):
        error = RuntimeError("Groq HTTP 429: Please try again in 120s.")
        with (
            patch.object(producer, "GEMINI_API_KEY", ""),
            patch.object(producer, "GROQ_API_KEY", "groq-key"),
            patch.object(producer, "MISTRAL_API_KEY", ""),
            patch.object(producer, "OPENROUTER_API_KEY", ""),
            patch.object(producer, "CF_WORKERS_AI_ENABLED", False),
            patch.object(producer, "groq_json", side_effect=error) as groq,
            patch.object(producer.time, "monotonic", side_effect=[100.0, 100.0]),
            patch.object(producer.time, "sleep") as sleep,
        ):
            with self.assertRaisesRegex(RuntimeError, "No configured free provider"):
                producer.independent_review_json("system", "prompt")
        groq.assert_called_once()
        sleep.assert_not_called()

    def test_text_router_retries_after_short_groq_rate_limit_hint(self):
        error = RuntimeError("Groq HTTP 429: Please try again in 5.2725s.")
        with (
            patch.object(producer, "GEMINI_API_KEY", ""),
            patch.object(producer, "GROQ_API_KEY", "groq-key"),
            patch.object(producer, "MISTRAL_API_KEY", ""),
            patch.object(producer, "OPENROUTER_API_KEY", ""),
            patch.object(producer, "CF_WORKERS_AI_ENABLED", False),
            patch.object(producer, "groq_json", side_effect=[error, {"writer": "groq"}]) as groq,
            patch.object(producer, "_provider_failure_cooldown") as cooldown,
            patch.object(producer.time, "sleep") as sleep,
        ):
            result = producer.text_json("system", "prompt")
        self.assertEqual(result, {"writer": "groq"})
        self.assertEqual(groq.call_count, 2)
        cooldown.assert_called_once()
        self.assertAlmostEqual(sleep.call_args.args[0], 5.7725)

    def test_independent_review_retries_after_31_second_groq_rate_limit_hint(self):
        error = RuntimeError("Groq HTTP 429: Please try again in 31.229999999s.")
        with (
            patch.object(producer, "GEMINI_API_KEY", ""),
            patch.object(producer, "GROQ_API_KEY", "groq-key"),
            patch.object(producer, "MISTRAL_API_KEY", ""),
            patch.object(producer, "CF_WORKERS_AI_ENABLED", False),
            patch.object(producer, "OPENROUTER_API_KEY", ""),
            patch.object(producer, "groq_json", side_effect=[error, {"critic": "groq"}]) as groq,
            patch.object(producer, "_provider_failure_cooldown"),
            patch.object(producer.time, "sleep") as sleep,
        ):
            result = producer.independent_review_json("system", "prompt")
        self.assertEqual(result["critic"], "groq")
        self.assertEqual(groq.call_count, 2)
        self.assertAlmostEqual(sleep.call_args.args[0], 31.729999999)

    def test_text_router_retries_after_31_second_groq_rate_limit_hint(self):
        error = RuntimeError("Groq HTTP 429: Please try again in 31.229999999s.")
        with (
            patch.object(producer, "GEMINI_API_KEY", ""),
            patch.object(producer, "GROQ_API_KEY", "groq-key"),
            patch.object(producer, "MISTRAL_API_KEY", ""),
            patch.object(producer, "CF_WORKERS_AI_ENABLED", False),
            patch.object(producer, "OPENROUTER_API_KEY", ""),
            patch.object(producer, "groq_json", side_effect=[error, {"writer": "groq"}]) as groq,
            patch.object(producer, "_provider_failure_cooldown"),
            patch.object(producer.time, "sleep") as sleep,
        ):
            result = producer.text_json("system", "prompt")
        self.assertEqual(result["writer"], "groq")
        self.assertEqual(groq.call_count, 2)
        self.assertAlmostEqual(sleep.call_args.args[0], 31.729999999)

    def test_text_router_recovers_after_three_bounded_tpm_resets(self):
        errors = [
            RuntimeError("Groq HTTP 429: Please try again in 4.3s."),
            RuntimeError("Groq HTTP 429: Please try again in 25.7s."),
            RuntimeError("Groq HTTP 429: Please try again in 31.229999999s."),
        ]
        with (
            patch.object(producer, "GEMINI_API_KEY", ""),
            patch.object(producer, "GROQ_API_KEY", "groq-key"),
            patch.object(producer, "MISTRAL_API_KEY", ""),
            patch.object(producer, "CF_WORKERS_AI_ENABLED", False),
            patch.object(producer, "OPENROUTER_API_KEY", ""),
            patch.object(producer, "groq_json", side_effect=errors + [{"writer": "groq"}]) as groq,
            patch.object(producer, "_provider_failure_cooldown"),
            patch.object(producer.time, "sleep") as sleep,
        ):
            result = producer.text_json("system", "prompt")
        self.assertEqual(result["writer"], "groq")
        self.assertEqual(groq.call_count, 4)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [4.8, 26.2, 31.729999999])

    def test_text_router_does_not_wait_for_long_quota_reset(self):
        error = RuntimeError("Groq HTTP 429: Please try again in 120s.")
        with (
            patch.object(producer, "GEMINI_API_KEY", ""),
            patch.object(producer, "GROQ_API_KEY", "groq-key"),
            patch.object(producer, "MISTRAL_API_KEY", ""),
            patch.object(producer, "CF_WORKERS_AI_ENABLED", False),
            patch.object(producer, "groq_json", side_effect=error) as groq,
            patch.object(producer, "_provider_failure_cooldown"),
            patch.object(producer.time, "sleep") as sleep,
        ):
            with self.assertRaisesRegex(RuntimeError, "All configured free text providers failed"):
                producer.text_json("system", "prompt")
        groq.assert_called_once()
        sleep.assert_not_called()

    def test_second_draft_prompt_includes_previous_structural_feedback(self):
        concept = self.sample_concept()
        feedback = "Beat 1 narration has 18 words; use 7-12 words."
        with patch.object(producer, "text_json", return_value=concept) as mocked:
            result = producer.generate_concept(
                {"topics": [], "generated_count": 0, "performance": []},
                "micro_story", producer.datetime.now(producer.TZ), 0,
                correction_feedback=feedback,
            )
        self.assertEqual(len(result["beats"]), 6)
        self.assertIn("exactly 6 beats", mocked.call_args.args[1])
        self.assertIn(feedback, mocked.call_args.args[1])

    def test_transient_provider_outage_stops_redundant_second_candidate(self):
        failure = RuntimeError(
            "All configured free text providers failed; no paid fallback was attempted. "
            "gemini: Gemini HTTP 503: This model is currently experiencing high demand"
        )
        with patch.object(producer, "generate_concept", side_effect=failure) as generate:
            with self.assertRaisesRegex(RuntimeError, "temporarily unavailable"):
                producer.acquire_approved_concept(
                    {"topics": [], "generated_count": 0, "performance": []},
                    "micro_story", producer.datetime.now(producer.TZ), 0,
                )
        generate.assert_called_once()

    def test_text_router_falls_back_from_gemini_to_groq(self):
        with patch.object(producer, "GEMINI_API_KEY", "gemini-key"), patch.object(producer, "GROQ_API_KEY", "groq-key"), patch.object(producer, "CF_WORKERS_AI_ENABLED", False), patch.object(producer, "gemini_json", side_effect=RuntimeError("429 quota")), patch.object(producer, "groq_json", return_value={"writer": "groq"}) as groq:
            result = producer.text_json("system", "prompt")
        self.assertEqual(result["writer"], "groq")
        groq.assert_called_once()

    def test_text_router_falls_back_to_mistral_after_groq_failure(self):
        with patch.object(producer, "GEMINI_API_KEY", "gemini-key"), patch.object(producer, "GROQ_API_KEY", "groq-key"), patch.object(producer, "MISTRAL_API_KEY", "mistral-key"), patch.object(producer, "MISTRAL_FREE_ONLY", True), patch.object(producer, "CF_WORKERS_AI_ENABLED", False), patch.object(producer, "gemini_json", side_effect=RuntimeError("429 quota")), patch.object(producer, "groq_json", side_effect=RuntimeError("429 rate limit")), patch.object(producer, "mistral_json", return_value={"writer": "mistral"}) as mistral:
            result = producer.text_json("system", "prompt")
        self.assertEqual(result["writer"], "mistral")
        mistral.assert_called_once()

    def test_text_router_never_calls_unattested_mistral_key(self):
        with patch.object(producer, "GEMINI_API_KEY", "gemini-key"), patch.object(producer, "GROQ_API_KEY", "groq-key"), patch.object(producer, "MISTRAL_API_KEY", "mistral-key"), patch.object(producer, "MISTRAL_FREE_ONLY", False), patch.object(producer, "CF_WORKERS_AI_ENABLED", False), patch.object(producer, "gemini_json", side_effect=RuntimeError("timeout")), patch.object(producer, "groq_json", side_effect=RuntimeError("429 rate limit")), patch.object(producer, "mistral_json") as mistral:
            with self.assertRaisesRegex(RuntimeError, "All configured free text providers failed"):
                producer.text_json("system", "prompt")
        mistral.assert_not_called()

    def test_independent_review_prefers_groq_before_gemini(self):
        with patch.object(producer, "GEMINI_API_KEY", "gemini-key"), patch.object(producer, "GROQ_API_KEY", "groq-key"), patch.object(producer, "CF_WORKERS_AI_ENABLED", False), patch.object(producer, "groq_json", return_value={"critic": "groq"}) as groq, patch.object(producer, "gemini_json") as gemini:
            result = producer.independent_review_json("system", "prompt")
        self.assertEqual(result["critic"], "groq")
        groq.assert_called_once()
        gemini.assert_not_called()

    def test_independent_review_avoids_the_provider_that_wrote_the_draft(self):
        with patch.object(producer, "_LAST_TEXT_PROVIDER_USED", "groq"), patch.object(producer, "GROQ_API_KEY", "groq-key"), patch.object(producer, "MISTRAL_API_KEY", "mistral-key"), patch.object(producer, "MISTRAL_FREE_ONLY", True), patch.object(producer, "GEMINI_API_KEY", "gemini-key"), patch.object(producer, "CF_WORKERS_AI_ENABLED", False), patch.object(producer, "mistral_json", return_value={"critic": "mistral"}) as mistral, patch.object(producer, "groq_json") as groq:
            result = producer.independent_review_json("system", "prompt")
        self.assertEqual(result["critic"], "mistral")
        mistral.assert_called_once()
        groq.assert_not_called()

    def test_concept_validation_passes_sample_with_distinct_overlays(self):
        concept = self.sample_concept()
        producer.validate_concept_shape(concept)

    def test_locked_laddu_story_repairs_repeated_overlay_without_skipping_editorial(self):
        concept = self.sample_concept()
        concept["title"] = "बीस लड्डुओं का चोर"
        concept["beats"][5]["overlay_text"] = concept["beats"][5]["voiceover"]
        with patch.object(producer, "text_json") as mocked:
            repaired = producer.repair_concept_structure(concept)
        self.assertEqual(repaired["beats"][5]["overlay_text"], "मिठाई की ऑडिट")
        producer.validate_concept_shape(repaired)
        mocked.assert_not_called()

    def test_structural_repair_normalizes_unknown_overlay_without_extra_ai_call(self):
        concept = self.sample_concept()
        concept["beats"][0]["overlay_type"] = "headline_overlay"
        with patch.object(producer, "text_json") as mocked:
            repaired = producer.repair_concept_structure(concept)
        self.assertEqual(repaired["beats"][0]["overlay_type"], "keyword")
        mocked.assert_not_called()

    def test_structural_repair_shortens_only_invalid_narration_lines(self):
        concept = self.sample_concept()
        concept["beats"][1]["voiceover"] = "आज सुबह उसने अपने पुराने दोस्त को बिना बताए बहुत देर तक स्टेशन के बाहर अकेले इंतजार करते देखा था।"
        replacement = "आज उसने दोस्त को स्टेशन पर चुपचाप इंतजार करते देखा।"
        with patch.object(producer, "text_json", return_value={"replacements": [{"beat": 2, "voiceover": replacement}]}) as mocked:
            repaired = producer.repair_concept_structure(concept)
        self.assertEqual(repaired["beats"][1]["voiceover"], replacement)
        self.assertEqual(repaired["beats"][0]["voiceover"], self.sample_concept()["beats"][0]["voiceover"])
        self.assertTrue(7 <= len(replacement.split()) <= 12)
        mocked.assert_called_once()

    def test_structural_repair_rejects_a_still_overlong_ai_rewrite(self):
        concept = self.sample_concept()
        concept["beats"][1]["voiceover"] = "आज सुबह उसने अपने पुराने दोस्त को बिना बताए बहुत देर तक स्टेशन के बाहर अकेले इंतजार करते देखा था।"
        too_long = "आज सुबह उसने अपने पुराने दोस्त को स्टेशन के बाहर बहुत देर तक अकेले इंतजार करते हुए देखा था।"
        with patch.object(producer, "text_json", return_value={"replacements": [{"beat": 2, "voiceover": too_long}]}):
            with self.assertRaisesRegex(ValueError, "left Beat 2 at"):
                producer.repair_concept_structure(concept)

    def test_concept_validation_requires_exactly_six_beats(self):
        concept = self.sample_concept()
        concept["beats"] = concept["beats"][:5]
        with self.assertRaisesRegex(ValueError, "exactly 6 beats"):
            producer.validate_concept_shape(concept)

    def test_repeated_lived_in_detail_is_rejected(self):
        history = [{"human_detail": "A half-filled notebook left open beside a cooling cup of tea"}]
        self.assertTrue(producer.human_detail_is_too_similar("A half filled notebook left open beside a cooling cup of tea", history))
        self.assertFalse(producer.human_detail_is_too_similar("A bus conductor folds the same torn ticket twice", history))

    def test_repair_concept_structure_derives_missing_screen_text_from_exact_narration(self):
        concept = self.sample_concept()
        expected = concept["beats"][0]["voiceover"]
        concept["beats"][0].pop("screen_text")
        repaired = producer.repair_concept_structure(concept)
        self.assertEqual(repaired["beats"][0]["screen_text"], expected)
        producer.validate_concept_shape(repaired)

    def test_structural_repair_expands_short_3d_video_prompt_without_ai_call(self):
        concept = self.sample_concept()
        short_prompt = "Stylized 3D shot of Kamla placing twenty laddus into a steel tin in a warm Indian kitchen."
        concept["beats"][0]["video_prompt"] = short_prompt
        with patch.dict(os.environ, {
            "BSK_VISUAL_STYLE": "fully volumetric stylized-realistic 3D animated family-comedy film",
        }), patch.object(producer, "text_json") as mocked:
            repaired = producer.repair_concept_structure(concept)
        prompt = repaired["beats"][0]["video_prompt"]
        self.assertTrue(prompt.startswith(short_prompt))
        self.assertGreaterEqual(len(prompt.split()), 55)
        self.assertLessEqual(len(prompt.split()), 180)
        self.assertLessEqual(len(prompt), 1600)
        self.assertIn("fully volumetric stylized-realistic 3D CG characters", prompt)
        producer.validate_concept_shape(repaired)
        mocked.assert_not_called()

    def test_revise_concept_prompt_requires_screen_text_and_preserves_owner_3d_style(self):
        concept = self.sample_concept()
        concept["pillar"] = "micro_story"
        concept["series_name"] = producer.SERIES_BY_PILLAR["micro_story"]
        style = "visibly computer-animated volumetric 3D family-comedy feature film"
        captured = {}
        def fake_text_json(system, prompt, temperature=0.7):
            captured["system"] = system
            captured["prompt"] = prompt
            return concept.copy()
        with patch.dict(os.environ, {
            "BSK_STORY_TITLE": "बीस लड्डुओं का चोर",
            "BSK_STORY_BRIEF": "Keep the same six-beat Laddu mystery.",
            "BSK_VISUAL_STYLE": style,
        }), patch.object(producer, "text_json", side_effect=fake_text_json):
            revised = producer.revise_concept(
                concept,
                {"revision_notes": ["Increase originality without changing the six-beat story."]},
                {"topics": []},
                producer.datetime.now(producer.TZ),
            )
        self.assertIn("screen_text", captured["prompt"])
        self.assertIn("must never be omitted", captured["prompt"])
        self.assertIn("100–160 English words", captured["prompt"])
        self.assertIn("hard validator bounds: 55–180 words", captured["prompt"])
        self.assertIn(style, captured["prompt"])
        self.assertIn("do not turn it into live-action photography", captured["prompt"])
        self.assertEqual(revised["title"], "बीस लड्डुओं का चोर")

    def test_concept_validation_rejects_repeated_overlay(self):
        concept = self.sample_concept()
        for beat in concept["beats"]:
            beat["overlay_text"] = "एक ही बात"
        with self.assertRaises(ValueError):
            producer.validate_concept_shape(concept)

    def test_duplicate_topic_detection(self):
        history = [{"title": "एक सीमा की कीमत", "theme": "एक व्यक्ति हमेशा मदद करता है और लोग इसे अपना हक समझ लेते हैं"}]
        self.assertTrue(producer.topic_is_too_similar("एक सीमा की कीमत", "एक अलग शुरुआत", history))
        self.assertFalse(producer.topic_is_too_similar("बारिश में एक पुरानी आदत", "चाय और खिड़की के पास अकेलापन", history))

    def test_owner_locked_replan_excludes_only_matching_terminal_rejected_attempt(self):
        history = {
            "topics": [
                {
                    "title": "बीस लड्डुओं का चोर",
                    "theme": "घर के मीठे रहस्यों में पकड़े जाने पर भी अपनी गरिमा और हँसी बनाए रखना।",
                    "status": "qa_rejected_not_published",
                    "qa_passed": False,
                    "owner_approved": False,
                    "job_id": "20261130_052924",
                    "reel_id": "reel_01_052924",
                },
                {
                    "title": "सूखी छतरी",
                    "theme": "दो दोस्तों के बीच अनकही दूरी।",
                    "status": "qa_rejected_not_published",
                    "qa_passed": False,
                    "job_id": "20261031_115742",
                    "reel_id": "reel_01_old",
                },
                {
                    "title": "बीस लड्डुओं का चोर",
                    "theme": "छिपे हुए मज़ाक में परिवारिक भरोसा",
                    "status": "qa_rejected_not_published",
                    "qa_passed": False,
                    "owner_approved": False,
                    "job_id": "20261130_113340",
                    "reel_id": "reel_01_113340",
                },
                {
                    "title": "बीस लड्डुओं का चोर",
                    "theme": "एक पूर्व स्वीकृत और प्रकाशित कहानी।",
                    "status": "published",
                    "qa_passed": True,
                    "owner_approved": True,
                    "job_id": "old-approved-job",
                    "reel_id": "old-approved-reel",
                },
            ]
        }
        with patch.dict(os.environ, {
            "BSK_STORY_TITLE": "बीस लड्डुओं का चोर",
            "BSK_STORY_BRIEF": "Owner-locked six-beat family mystery with Kamla, Riya, Sonu and Bauji.",
        }):
            filtered = producer.novelty_history_for_owner_locked_replan(history)
        self.assertEqual(len(filtered["topics"]), 2)
        self.assertEqual(filtered["topics"][0]["title"], "सूखी छतरी")
        self.assertEqual(filtered["topics"][1]["status"], "published")
        self.assertFalse(any(
            item["title"] == "बीस लड्डुओं का चोर" and item["status"] == "qa_rejected_not_published"
            for item in filtered["topics"]
        ))

    def test_owner_locked_replan_allows_only_same_rejected_story_and_keeps_other_duplicate_guard(self):
        old_locked = {
            "title": "बीस लड्डुओं का चोर",
            "theme": "घर के मीठे रहस्यों में पकड़े जाने पर भी अपनी गरिमा और हँसी बनाए रखना।",
            "status": "qa_rejected_not_published",
            "qa_passed": False,
            "owner_approved": False,
            "job_id": "20261130_052924",
            "reel_id": "reel_01_052924",
        }
        unrelated = {
            "title": "एक सीमा की कीमत",
            "theme": "एक व्यक्ति हमेशा मदद करता है और लोग इसे अपना हक समझ लेते हैं।",
            "status": "published",
            "qa_passed": True,
            "owner_approved": True,
        }
        with patch.dict(os.environ, {
            "BSK_STORY_TITLE": "बीस लड्डुओं का चोर",
            "BSK_STORY_BRIEF": "Owner-locked six-beat family mystery.",
        }):
            filtered = producer.novelty_history_for_owner_locked_replan({"topics": [old_locked, unrelated]})
        self.assertFalse(producer.topic_is_too_similar(
            "बीस लड्डुओं का चोर",
            old_locked["theme"],
            filtered["topics"],
        ))
        self.assertTrue(producer.topic_is_too_similar(
            "एक सीमा की कीमत",
            "कोई अलग थीम",
            filtered["topics"],
        ))

    def test_acquire_approved_concept_accepts_explicit_replan_after_its_own_qa_rejection(self):
        prior = {
            "title": "बीस लड्डुओं का चोर",
            "theme": "घर के मीठे रहस्यों में पकड़े जाने पर भी अपनी गरिमा और हँसी बनाए रखना।",
            "status": "qa_rejected_not_published",
            "qa_passed": False,
            "owner_approved": False,
            "job_id": "20261130_052924",
            "reel_id": "reel_01_052924",
        }
        candidate = self.sample_concept()
        candidate["title"] = "बीस लड्डुओं का चोर"
        candidate["theme"] = prior["theme"]
        candidate["human_detail"] = "बाऊजी हर मिठाई की गिनती चश्मा उतारकर करते हैं"
        scores = {
            key: 5 for key in (
                "hook_clarity", "specificity", "human_specificity", "emotional_resonance",
                "story_progression", "payoff", "readability", "originality",
                "creative_contribution_beyond_stock", "visual_match", "photoreal_prompt_quality",
                "motion_feasibility", "continuity_coherence", "voiceover_rhythm",
                "caption_quality", "share_value", "platform_safety",
            )
        }
        with patch.dict(os.environ, {
            "BSK_STORY_TITLE": "बीस लड्डुओं का चोर",
            "BSK_STORY_BRIEF": "Owner-locked six-beat family mystery.",
        }), patch.object(producer, "generate_concept", return_value=candidate), patch.object(
            producer, "judge_concept", return_value={"approved": True, "scores": scores, "revision_notes": []}
        ):
            concept, review = producer.acquire_approved_concept(
                {"topics": [prior], "generated_count": 1}, "micro_story",
                producer.datetime.now(producer.TZ), 0
            )
        self.assertEqual(concept["title"], "बीस लड्डुओं का चोर")
        self.assertTrue(concept["editorial_review"]["approved"])
        self.assertTrue(review["approved"])

    def test_rejected_story_remains_a_duplicate_without_explicit_owner_lock(self):
        prior = {
            "title": "बीस लड्डुओं का चोर",
            "theme": "घर के मीठे रहस्यों में पकड़े जाने पर भी अपनी गरिमा और हँसी बनाए रखना।",
            "status": "qa_rejected_not_published",
            "qa_passed": False,
            "owner_approved": False,
            "job_id": "20261130_052924",
            "reel_id": "reel_01_052924",
        }
        with patch.dict(os.environ, {}, clear=True):
            filtered = producer.novelty_history_for_owner_locked_replan({"topics": [prior]})
        self.assertEqual(filtered["topics"], [prior])
        self.assertTrue(producer.topic_is_too_similar("बीस लड्डुओं का चोर", prior["theme"], filtered["topics"]))

    def test_caption_discloses_fiction_only_for_story_pillars(self):
        story = {"pillar": "micro_story", "caption": "एक छोटी कहानी।", "hashtags": ["#BinaShorKe"]}
        lifestyle = {"pillar": "useful_lifestyle", "caption": "कपड़ों का सही fit चुनें।", "hashtags": ["#BinaShorKe"]}
        self.assertIn("कहानी काल्पनिक है।", producer.safe_caption(story))
        self.assertNotIn("कहानी काल्पनिक है।", producer.safe_caption(lifestyle))

    def test_telegram_state_save_is_atomic_and_round_trips(self):
        old_path = producer.TELEGRAM_STATE_PATH
        with tempfile.TemporaryDirectory() as folder:
            producer.TELEGRAM_STATE_PATH = Path(folder) / 'telegram_state.json'
            try:
                producer.save_telegram_state({'owner_chat_id': '123', 'last_update_id': 55})
                self.assertEqual(producer.load_telegram_state()['last_update_id'], 55)
                self.assertFalse(producer.TELEGRAM_STATE_PATH.with_suffix('.json.tmp').exists())
            finally:
                producer.TELEGRAM_STATE_PATH = old_path

    def test_manual_insights_parser(self):
        history = {"topics": [], "performance": []}
        result = producer._parse_insights_message(
            "/insights title=पहली कहानी; pillar=micro_story; views=1200; reach=900; watch=8.2; completion=24%; shares=11; saves=6; comments=3; visits=18; follows=5",
            history,
        )
        self.assertEqual(result["views_24h"], 1200)
        self.assertEqual(result["pillar"], "micro_story")
        self.assertAlmostEqual(result["new_follows_per_1000_views"], 4.167, places=2)

    def test_manual_insights_records_planned_post_window(self):
        history = {
            "topics": [{"title": "पहली कहानी", "pillar": "micro_story", "planned_publish_at": "2026-10-27T20:37:00+05:30"}],
            "performance": [],
        }
        record = producer._parse_insights_message(
            "/insights title=पहली कहानी; pillar=micro_story; views=500; watch=7.1; completion=20",
            history,
        )
        self.assertEqual(record["post_window"], "evening")
        self.assertEqual(record["planned_post_hour"], 20)
        self.assertIsNone(record["shares"])
        self.assertIsNone(record["new_follows"])
        self.assertIsNone(record["new_follows_per_1000_views"])

    def test_time_adaptation_needs_five_posts_per_window_and_keeps_exploration(self):
        history = {"performance": []}
        for i in range(5):
            history["performance"].append({"post_window": "evening", "views_24h": 1000, "new_follows": 5, "shares": 15, "completion_rate_percent": 45, "average_watch_time_seconds": 10})
            history["performance"].append({"post_window": "midday", "views_24h": 1000, "new_follows": 1, "shares": 1, "completion_rate_percent": 10, "average_watch_time_seconds": 3})
        # rotation=1 activates adaptation; one of the three slots remains an exploration slot.
        slots = producer.next_post_slots(3, rotation=1, history=history)
        self.assertEqual(len(slots), 3)
        self.assertEqual([slot.strftime("%H:%M") for slot in slots], ["20:37", "13:07", "20:37"])

    def test_sparse_insights_do_not_train_factory_as_zero_performance(self):
        row = {"views_24h": 500, "new_follows": None, "shares": None, "saves": None,
               "completion_rate_percent": 22, "average_watch_time_seconds": None}
        self.assertIsNone(producer._metric_score(row))
        full_row = {"views_24h": 500, "new_follows": None, "shares": 5, "saves": 3,
                    "completion_rate_percent": 22, "average_watch_time_seconds": 6}
        self.assertIsNotNone(producer._metric_score(full_row))

    def test_performance_context_uses_median_and_minimum_sample(self):
        rows = []
        for score in (10, 20, 30, 40, 100):
            rows.append({"pillar": "micro_story", "views_24h": 1000, "shares": score,
                         "saves": 5, "completion_rate_percent": 30, "average_watch_time_seconds": 8})
        context = producer.performance_context({"performance": rows})
        self.assertEqual(context["minimum_sample_for_pillar_adaptation"], 5)
        self.assertEqual(context["by_pillar"]["micro_story"]["posts_with_metrics"], 5)
        self.assertEqual(context["by_pillar"]["micro_story"]["median_internal_score"],
                         context["by_pillar"]["micro_story"]["mean_internal_score"])

    def test_manual_insights_reject_zero_views(self):
        with self.assertRaises(ValueError):
            producer._parse_insights_message("/insights title=Test; pillar=micro_story; views=0", {"topics": []})

    def test_performance_context_returns_scores_and_counts(self):
        history = {"performance": [
            {"pillar": "micro_story", "views_24h": 1000, "new_follows": 5, "shares": 10, "saves": 4, "completion_rate_percent": 30, "average_watch_time_seconds": 8},
            {"pillar": "micro_story", "views_24h": 800, "new_follows": 4, "shares": 9, "saves": 3, "completion_rate_percent": 35, "average_watch_time_seconds": 7},
        ]}
        context = producer.performance_context(history)
        self.assertEqual(context["posts_with_metrics"], 2)
        self.assertEqual(context["by_pillar"]["micro_story"]["posts_with_metrics"], 2)
        self.assertGreater(context["by_pillar"]["micro_story"]["mean_internal_score"], 0)

    def test_ass_includes_story_overlay_and_scene_counter(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.ass"
            producer.write_ass(path, "यह एक कहानी है", 3.2, overlay_text="नया संदर्भ", overlay_type="note", scene_index=2, scene_count=6)
            content = path.read_text(encoding="utf-8")
            self.assertIn("BINA SHOR KE", content)
            self.assertIn("नया संदर्भ", content)
            self.assertIn("02 / 06", content)

    def test_tts_payload_keeps_spoken_text_separate_and_wraps_pcm(self):
        raw_pcm = (b"\x01\x00" * 24000)  # 1 sec, 24 kHz, mono, signed 16-bit samples
        encoded = base64.b64encode(raw_pcm).decode("ascii")
        response = Mock()
        response.status_code = 200
        response.raise_for_status.return_value = None
        response.json.return_value = {"steps": [{"type": "model_output", "content": [{"type": "audio", "data": encoded}]}]}
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "voice.wav"
            with patch.object(producer.requests, "post", return_value=response) as mocked:
                producer.tts_wav("यह केवल बोली जाने वाली पंक्ति है।", out, voice_direction="धीमे बोलें; आखिरी शब्द में हल्की नरमी रखें।")
            payload = mocked.call_args.kwargs["json"]
            self.assertEqual(payload["input"][0]["content"][0]["text"], "यह केवल बोली जाने वाली पंक्ति है।")
            self.assertEqual(payload["response_format"]["mime_type"], "audio/l16")
            style = payload["input"][0]["content"][0]["annotations"][0]["style"]
            self.assertIn("धीमे बोलें", style)
            self.assertTrue(style.startswith("Natural Hindi; warm, grounded, restrained, clear diction."))
            self.assertLessEqual(len(style), 190)
            with wave.open(str(out), "rb") as wav_file:
                self.assertEqual(wav_file.getnchannels(), 1)
                self.assertEqual(wav_file.getsampwidth(), 2)
                self.assertEqual(wav_file.getframerate(), 24000)
                self.assertEqual(wav_file.getnframes(), 24000)

    def test_tts_cache_reuses_exact_text_and_valid_wav_across_reruns(self):
        text = "एक छोटी कहानी की परीक्षण पंक्ति।"
        cache_material = text + "\n[voice_direction=]"
        digest = producer.hashlib.sha256(cache_material.encode("utf-8")).hexdigest()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            old_cache = producer.TTS_CACHE_DIR
            cache_dir = root / "cache"
            producer.TTS_CACHE_DIR = cache_dir
            try:
                cache_dir.mkdir()
                cached = cache_dir / f"{digest}.wav"
                with wave.open(str(cached), "wb") as wav_file:
                    wav_file.setnchannels(1)
                    wav_file.setsampwidth(2)
                    wav_file.setframerate(24000)
                    wav_file.writeframes(b"\x00\x00" * 24000)
                (cache_dir / f"{digest}.wav.sha256").write_text(digest, encoding="ascii")
                out = root / "new-run-output" / "voice.wav"
                with patch.object(producer, "tts_wav") as mocked_tts:
                    self.assertEqual(producer.ensure_tts_wav(text, out), "cached")
                    mocked_tts.assert_not_called()
                self.assertTrue(out.exists())
                self.assertTrue(out.with_suffix(out.suffix + ".sha256").exists())
            finally:
                producer.TTS_CACHE_DIR = old_cache

    def test_tts_cache_marks_new_audio_for_cross_run_persistence(self):
        text = "नया ऑडियो कैश परीक्षण।"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            old_cache = producer.TTS_CACHE_DIR
            old_interval = producer.TTS_MIN_INTERVAL_SECONDS
            old_last = producer._LAST_TTS_REQUEST_AT
            producer.TTS_CACHE_DIR = root / "cache"
            producer.TTS_MIN_INTERVAL_SECONDS = 0
            producer._LAST_TTS_REQUEST_AT = 0
            try:
                out = root / "render" / "voice.wav"
                def fake_tts(line, destination, voice_direction=None):
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with wave.open(str(destination), "wb") as wav_file:
                        wav_file.setnchannels(1)
                        wav_file.setsampwidth(2)
                        wav_file.setframerate(24000)
                        wav_file.writeframes(b"\x00\x00" * 24000)
                with patch.object(producer, "tts_wav", side_effect=fake_tts):
                    self.assertEqual(producer.ensure_tts_wav(text, out), "generated")
                cache_material = text + "\n[voice_direction=]"
                digest = producer.hashlib.sha256(cache_material.encode("utf-8")).hexdigest()
                self.assertTrue((producer.TTS_CACHE_DIR / f"{digest}.wav").exists())
                self.assertTrue((producer.TTS_CACHE_DIR / f"{digest}.wav.sha256").exists())
                self.assertTrue((producer.TTS_CACHE_DIR / ".dirty").exists())
            finally:
                producer.TTS_CACHE_DIR = old_cache
                producer.TTS_MIN_INTERVAL_SECONDS = old_interval
                producer._LAST_TTS_REQUEST_AT = old_last

    def test_original_graphic_scene_renders_full_vertical_canvas(self):
        from PIL import Image
        beat = {
            "visual_query": "phone message notebook desk",
            "voiceover": "कभी-कभी सीमा बताना जरूरी होता है।",
            "screen_text": "एक स्पष्ट सीमा",
            "overlay_text": "अपनी प्राथमिकता",
            "overlay_type": "note",
        }
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "scene.png"
            producer.create_original_scene_image(beat, 1, 6, target)
            self.assertTrue(target.exists())
            self.assertGreater(target.stat().st_size, 10_000)
            with Image.open(target) as image:
                self.assertEqual(image.size, (1080, 1920))
                self.assertEqual(image.format, "PNG")

    def test_cover_background_is_full_vertical_brand_canvas(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "cover_bg.png"
            producer.create_cover_background(target, "एक अलग शीर्षक")
            self.assertTrue(target.exists())
            with Image.open(target) as image:
                self.assertEqual(image.size, (1080, 1920))
                self.assertEqual(image.format, "PNG")

    def test_visual_qa_fails_closed_for_critical_rendered_defects(self):
        with self.assertRaisesRegex(RuntimeError, "critical visual defect"):
            producer.enforce_visual_qa({"status": "warning", "critical_issue": True})

    def test_visual_qa_outage_fails_closed_before_delivery(self):
        with self.assertRaisesRegex(RuntimeError, "did not complete"):
            producer.enforce_visual_qa({"status": "not_completed", "human_review_required": True})

    def test_pexels_is_optional_when_free_local_graphics_are_available(self):
        with patch.object(producer, "GEMINI_API_KEY", "test-key"), \
             patch.object(producer, "TELEGRAM_BOT_TOKEN", "test-token"), \
             patch.object(producer, "OPENROUTER_API_KEY", "test-openrouter-key"), \
             patch.object(producer, "OPENROUTER_FREE_ONLY", True), \
             patch.object(producer, "PEXELS_API_KEY", ""):
            producer.require_env()  # Provider config is satisfied; Pexels remains optional.

    def test_published_command_marks_exact_title_as_confirmed(self):
        history = {"topics": [{"title": "एक अलग कहानी", "pillar": "micro_story", "status": "ready_for_manual_publish_not_confirmed_published"}]}
        record = producer._parse_published_message("/published title=एक अलग कहानी; url=https://facebook.com/reel/123", history)
        self.assertFalse(record["already_published"])
        self.assertEqual(history["topics"][0]["status"], "published_manual_confirmed")
        self.assertEqual(history["topics"][0]["facebook_post_url"], "https://facebook.com/reel/123")
        record_again = producer._parse_published_message("/published title=एक अलग कहानी", history)
        self.assertTrue(record_again["already_published"])

    def test_final_audio_mix_applies_integrated_loudness_and_true_peak_mastering(self):
        filter_graph = producer.final_audio_mix_filter()
        self.assertIn("amix=inputs=2:duration=first", filter_graph)
        self.assertIn("volume=0.22[bed]", filter_graph)
        self.assertIn("loudnorm=I=-16:TP=-1.5:LRA=11", filter_graph)
        self.assertIn("alimiter=limit=0.84[a]", filter_graph)

    def test_sound_bed_has_valid_stereo_wave(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "bed.wav"
            producer.create_original_sound_bed(target, 2.0, "micro_story")
            with wave.open(str(target), "rb") as f:
                self.assertEqual(f.getnchannels(), 2)
                self.assertEqual(f.getsampwidth(), 2)
                self.assertEqual(f.getframerate(), 24000)
                self.assertEqual(f.getnframes(), 48000)

    def test_strict_ai_video_fails_before_spending_tts_if_clip_missing(self):
        concept = self.sample_concept()
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"REQUIRE_AI_VIDEO": "1"}), patch.object(producer, "tts_wav") as mocked_tts:
            with self.assertRaisesRegex(RuntimeError, "missing required clips before TTS starts"):
                producer.render_reel(concept, Path(folder), set(), set())
            mocked_tts.assert_not_called()

    def test_borderline_ai_scene_uses_tiny_pitch_preserving_audio_fit_only_when_enabled(self):
        clip_duration = 3.375
        audio_duration = clip_duration * 1.39 - 0.08

        unassisted = producer.fit_ai_scene_timing(audio_duration, clip_duration)
        self.assertEqual(unassisted["audio_tempo"], 1.0)
        self.assertLessEqual(unassisted["video_speed_ratio"], 1.38)
        self.assertGreater(unassisted["video_hold_duration"], 0.0)
        self.assertLessEqual(unassisted["video_hold_duration"], 1.20)

        assisted = producer.fit_ai_scene_timing(
            audio_duration, clip_duration, allow_tiny_audio_tempo_fit=True
        )
        self.assertGreater(assisted["audio_tempo"], 1.0)
        self.assertLessEqual(assisted["audio_tempo"], 1.03)
        self.assertLessEqual(assisted["video_speed_ratio"], 1.38)
        self.assertAlmostEqual(assisted["video_hold_duration"], 0.0, places=3)

    def test_longer_voiceover_uses_bounded_end_hold_instead_of_rejecting_the_reel(self):
        clip_duration = 3.375
        audio_duration = clip_duration * 1.50 - 0.08
        timing = producer.fit_ai_scene_timing(
            audio_duration, clip_duration, allow_tiny_audio_tempo_fit=True
        )
        self.assertEqual(timing["audio_tempo"], 1.0)
        self.assertLessEqual(timing["video_speed_ratio"], 1.38)
        self.assertGreater(timing["video_hold_duration"], 0.0)
        self.assertLessEqual(timing["video_hold_duration"], 1.20)
        self.assertAlmostEqual(
            timing["target_duration"],
            timing["rendered_audio_duration"] + timing["audio_pad_duration"],
            places=3,
        )

    def test_short_voiceover_keeps_ai_scene_at_natural_speed_and_pads_audio(self):
        clip_duration = 3.375
        audio_duration = 2.0
        timing = producer.fit_ai_scene_timing(audio_duration, clip_duration)
        self.assertEqual(timing["video_speed_ratio"], 1.0)
        self.assertEqual(timing["target_duration"], clip_duration)
        self.assertEqual(timing["video_hold_duration"], 0.0)
        self.assertGreater(timing["audio_pad_duration"], 1.0)

    def test_extreme_voiceover_mismatch_still_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "above the 1.20s quality limit"):
            producer.fit_ai_scene_timing(8.0, 3.375, allow_tiny_audio_tempo_fit=True)

    def test_probe_media_accepts_native_24_fps_for_ai_and_30_fps_for_smoke(self):
        body = {"streams": [
            {"codec_type": "video", "width": 1080, "height": 1920, "avg_frame_rate": "24/1", "r_frame_rate": "24/1", "codec_name": "h264"},
            {"codec_type": "audio", "codec_name": "aac"}], "format": {"format_name": "mov,mp4"}}
        response = Mock(returncode=0, stdout=json.dumps(body), stderr="")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "video.mp4"
            path.touch()
            with patch.object(producer.subprocess, "run", return_value=response):
                self.assertEqual(producer.probe_media(path, expected_fps=24)["frame_rate"], "24/1")
            with patch.object(producer.subprocess, "run", return_value=response):
                with self.assertRaisesRegex(RuntimeError, "expected about 30 fps"):
                    producer.probe_media(path, expected_fps=30)

    def test_telegram_state_does_not_select_chat_without_private_start(self):
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "telegram_state.json"
            original = producer.TELEGRAM_STATE_PATH
            producer.TELEGRAM_STATE_PATH = state_path
            original_token = producer.TELEGRAM_BOT_TOKEN
            producer.TELEGRAM_BOT_TOKEN = "dummy-token"
            try:
                response = Mock()
                response.raise_for_status.return_value = None
                response.json.return_value = {"ok": True, "result": [{"update_id": 10, "message": {"text": "hi", "chat": {"id": 999, "type": "private"}}}]}
                with patch.object(producer.requests, "get", return_value=response):
                    with self.assertRaises(RuntimeError):
                        producer.telegram_chat_id()
            finally:
                producer.TELEGRAM_STATE_PATH = original
                producer.TELEGRAM_BOT_TOKEN = original_token

    def test_10k_readiness_is_not_a_view_probability(self):
        concept = self.sample_concept()
        concept["editorial_review"] = {"scores": {
            "hook_clarity": 5, "human_specificity": 5, "emotional_resonance": 5,
            "story_progression": 5, "payoff": 5,
            "originality": 5, "creative_contribution_beyond_stock": 5,
            "share_value": 5, "photoreal_prompt_quality": 5,
            "continuity_coherence": 5, "voiceover_rhythm": 5,
            "readability": 5, "platform_safety": 5,
        }}
        result = producer.director_10k_readiness(concept, {
            "technical": {"technical_checks_passed": True, "rendered_frame_visual_qa": {"status": "reviewed"}}
        })
        self.assertEqual(result["score"], 100.0)
        self.assertEqual(result["band"], "STRONG_EDITORIAL_CANDIDATE")
        self.assertIsNone(result["10k_view_probability"])

    def test_readiness_rubric_weights_total_100_and_requires_emotional_dimensions(self):
        concept = self.sample_concept()
        concept["editorial_review"] = {"scores": {"hook_clarity": 5}}
        result = producer.director_10k_readiness(concept, {"technical": {"technical_checks_passed": True}})
        self.assertIn("human_specificity", result["missing_dimensions"])
        self.assertIn("emotional_resonance", result["missing_dimensions"])
        weights = {
            "hook_clarity": 12, "story_progression": 10, "payoff": 10,
            "originality": 10, "creative_contribution_beyond_stock": 8,
            "share_value": 8, "human_specificity": 9, "emotional_resonance": 9,
            "photoreal_prompt_quality": 7, "continuity_coherence": 5,
            "voiceover_rhythm": 4, "readability": 3, "platform_safety": 5,
        }
        self.assertEqual(sum(weights.values()), 100)

    def test_10k_readiness_fails_closed_when_scores_missing(self):
        result = producer.director_10k_readiness(self.sample_concept(), {"technical": {"technical_checks_passed": True}})
        self.assertIsNone(result["score"])
        self.assertEqual(result["band"], "NOT_RATED")




    def test_transcript_normalization_ignores_whitespace_and_punctuation(self):
        self.assertEqual(producer.normalize_transcript_for_comparison("नमस्ते, दुनिया!"), producer.normalize_transcript_for_comparison("नमस्ते दुनिया"))

    def test_character_error_rate_detects_changed_words(self):
        self.assertEqual(producer.character_error_rate("नमस्ते दुनिया", "नमस्ते दुनिया"), 0.0)
        self.assertGreater(producer.character_error_rate("नमस्ते दुनिया", "नमस्ते दोस्त"), 0.0)

    def test_review_command_marks_ready_for_manual_publish_only(self):
        history = {"topics": [{"title": "सीमा तय करना", "status": "ready_for_manual_publish_not_confirmed_published"}]}
        result = producer._parse_review_message("/approve title=सीमा तय करना", history, approved=True)
        self.assertTrue(result["approved"])
        self.assertEqual(history["topics"][0]["status"], "owner_approved_for_manual_publish")

    def test_review_rejection_does_not_mark_as_published(self):
        history = {"topics": [{"title": "सीमा तय करना", "status": "ready_for_manual_publish_not_confirmed_published"}]}
        producer._parse_review_message("/reject title=सीमा तय करना; reason=broken hand", history, approved=False)
        self.assertEqual(history["topics"][0]["status"], "owner_rejected_not_published")
        self.assertNotIn("published_at_ist", history["topics"][0])


class LocalMediaQATests(unittest.TestCase):
    def test_local_asr_matches_six_known_hindi_lines_without_remote_api(self):
        import sys
        import types
        import os
        import producer
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        with TemporaryDirectory() as folder:
            reel_dir = Path(folder)
            wavs = []
            expected_line = "कभी-कभी मदद करना अच्छा होता है।"
            for index in range(6):
                wav = reel_dir / f"voice_{index + 1:02d}.wav"
                wav.write_bytes(b"fake source")
                wavs.append(wav)
            fake_model = Mock()
            fake_model.transcribe.return_value = ([types.SimpleNamespace(text=f" {expected_line} ")], types.SimpleNamespace(language="hi", language_probability=0.96))
            fake_module = types.SimpleNamespace(WhisperModel=Mock(return_value=fake_model))
            def fake_ffmpeg(command, timeout=180):
                Path(command[-1]).write_bytes(b"v" * 8000)
            old_model = producer._ASR_MODEL
            producer._ASR_MODEL = None
            try:
                with patch.dict(sys.modules, {"faster_whisper": fake_module}), patch.object(producer, "run_cmd", side_effect=fake_ffmpeg), patch.dict(os.environ, {"BSK_ASR_QA": "1", "BSK_ASR_MODEL": "large-v3-turbo"}):
                    report = producer.audio_transcript_qa(wavs, [expected_line] * 6, reel_dir)
                self.assertEqual(report["status"], "likely_match")
                self.assertEqual(report["character_error_rate"], 0.0)
                self.assertEqual(len(report["per_beat"]), 6)
                self.assertTrue(report["human_review_required"])
                fake_model.transcribe.assert_called_once() if False else self.assertEqual(fake_model.transcribe.call_count, 6)
            finally:
                producer._ASR_MODEL = old_model

    def test_full_video_motion_diagnostics_flags_black_interval(self):
        import producer
        from pathlib import Path
        from unittest.mock import Mock, patch
        mocked = Mock(returncode=0, stdout="", stderr="black_start:1.0 black_end:1.5 black_duration:0.500")
        with patch.object(producer.subprocess, "run", return_value=mocked) as run:
            report = producer.motion_diagnostics(Path("fake.mp4"))
        self.assertEqual(report["status"], "warning")
        self.assertTrue(report["full_video_scanned"])
        self.assertIn("freezedetect", run.call_args.args[0][run.call_args.args[0].index("-vf") + 1])

if __name__ == "__main__":
    unittest.main(verbosity=2)
