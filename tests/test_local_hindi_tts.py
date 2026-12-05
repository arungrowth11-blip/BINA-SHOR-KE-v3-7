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
                "        out.writeframes(b'\\x00\\x00' * 12000)\n",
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
