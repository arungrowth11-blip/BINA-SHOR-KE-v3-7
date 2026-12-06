from __future__ import annotations

import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from scripts import producer


class LocalHindiTtsFallbackTests(unittest.TestCase):
    def tearDown(self):
        producer._INDUS_TTS_MODULE = None
        producer._INDUS_TTS_MODEL = None
        producer._INDUS_TTS_VOICE = None
        producer._TTS_ENGINE_USED = None

    def test_auto_mode_uses_local_hindi_tts_when_gemini_key_is_absent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            model_dir = root / "indus-pocket-tts"
            model_dir.mkdir()
            speak = model_dir / "speak.py"
            speak.write_text(
                "import wave\n"
                "def load(int8=True):\n"
                "    return object(), object()\n"
                "def synthesize(model, voice, text, output_path):\n"
                "    with wave.open(output_path, 'wb') as out:\n"
                "        out.setnchannels(1)\n"
                "        out.setsampwidth(2)\n"
                "        out.setframerate(24000)\n"
                "        out.writeframes(b'\\x00\\x00' * 24000)\n",
                encoding="utf-8",
            )
            output = root / "voice.wav"
            with patch.dict(os.environ, {"BSK_INDUS_TTS_DIR": str(model_dir), "BSK_TTS_PROVIDER": "auto"}):
                with patch.object(producer, "GEMINI_API_KEY", ""):
                    producer.tts_wav("नमस्ते, यह स्थानीय आवाज़ की जाँच है।", output)
            self.assertTrue(producer._valid_tts_wav(output))
            self.assertEqual(producer._TTS_ENGINE_USED, "Indus Pocket TTS (local CPU, Inaya voice)")

    def test_local_provider_fails_clearly_when_model_is_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"BSK_INDUS_TTS_DIR": str(Path(temp) / "missing"), "BSK_TTS_PROVIDER": "local"}):
                with self.assertRaisesRegex(RuntimeError, "Local Hindi TTS model is not installed"):
                    producer.tts_wav("नमस्ते।", Path(temp) / "out.wav")

    def test_tts_cache_is_separated_by_effective_provider(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cache_dir = root / "cache"

            def write_valid_wav(text, destination, voice_direction=None):
                destination.parent.mkdir(parents=True, exist_ok=True)
                with wave.open(str(destination), "wb") as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(24000)
                    wav.writeframes(b"\\x00\\x00" * 24000)

            with patch.object(producer, "TTS_CACHE_DIR", cache_dir):
                with patch.object(producer, "tts_wav", side_effect=write_valid_wav):
                    with patch.dict(os.environ, {"BSK_TTS_PROVIDER": "local"}):
                        producer.ensure_tts_wav("एक ही पंक्ति", root / "local.wav")
                    with patch.dict(os.environ, {"BSK_TTS_PROVIDER": "gemini"}):
                        producer.ensure_tts_wav("एक ही पंक्ति", root / "gemini.wav")

            cached_audio = list(cache_dir.glob("*.wav"))
            self.assertEqual(len(cached_audio), 2)
            self.assertNotEqual(cached_audio[0].stem, cached_audio[1].stem)

    def test_visual_qa_skips_api_call_without_gemini_key(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            video = root / "draft.mp4"
            video.write_bytes(b"not-probed-by-this-unit-test")

            def fake_ffmpeg(args, timeout=240):
                Path(args[-1]).write_bytes(b"x" * 2048)

            with patch.object(producer, "run_cmd", side_effect=fake_ffmpeg):
                with patch.object(producer, "GEMINI_API_KEY", ""):
                    with patch.object(producer.requests, "post") as post:
                        result = producer.visual_qa(video, root, 8.0, segment_durations=[8.0])

            self.assertEqual(result["status"], "not_configured")
            self.assertTrue(result["human_review_required"])
            self.assertGreaterEqual(result["sampled_frame_count"], 2)
            self.assertTrue((root / "qa_frames").is_dir())
            post.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
