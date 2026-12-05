#!/usr/bin/env python3
"""One-time local Hindi TTS smoke test used by the Windows bootstrap."""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import wave
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    model_dir = Path(os.environ["BSK_INDUS_TTS_DIR"]).expanduser()
    speak_path = model_dir / "speak.py"
    if not speak_path.is_file():
        raise SystemExit(f"Missing local Hindi TTS runtime: {speak_path}")
    sys.path.insert(0, str(model_dir))
    spec = importlib.util.spec_from_file_location("bsk_indus_tts_smoke", speak_path)
    if spec is None or spec.loader is None:
        raise SystemExit("Could not load Indus speak.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    model, voice = module.load(int8=True)
    module.synthesize(model, voice, "नमस्ते, यह बीना शोर के की आवाज़ जाँच है।", str(args.output))
    with wave.open(str(args.output), "rb") as wav:
        valid = (
            wav.getnchannels() == 1 and wav.getsampwidth() == 2
            and wav.getframerate() == 24000 and wav.getnframes() >= 4000
        )
    if not valid:
        raise SystemExit("Local voice smoke test produced invalid audio format.")
    print(f"LOCAL_HINDI_TTS=passed duration={wav.getnframes()/24000:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
