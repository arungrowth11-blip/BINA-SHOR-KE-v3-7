#!/usr/bin/env python3
"""Validate a manually imported Descript transcript against exact run segments.

No Descript connection or API is used. A text match never establishes correct
pronunciation, human authorship, clean audio, or owner listening approval.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any


def _read(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return value


def _words(text: str) -> list[str]:
    canonical = unicodedata.normalize("NFC", text or "").casefold()
    return re.findall(r"[\w]+", canonical, flags=re.UNICODE)


def initialize_template(run_dir: Path, manifest: dict[str, Any]) -> None:
    segments = manifest.get("narration_segments")
    if not isinstance(segments, list) or not segments:
        raise ValueError("Run has no narration segments for the transcript handoff.")
    template = {
        "schema_version": 1,
        "run_id": manifest.get("run_id"),
        "reel_id": manifest.get("reel_id"),
        "script_sha256": manifest.get("script_sha256"),
        "status": "pending_manual_transcript_import",
        "source": "owner_manual_descript_transcript_entry",
        "segments": [
            {"segment_id": segment["segment_id"], "expected_text": segment["voiceover"], "transcribed_text": None}
            for segment in segments
        ],
        "notice": "Transcription text comparison only. It is not proof of pronunciation, human voice quality, clean audio, or owner listening approval.",
    }
    (run_dir / "descript_transcript_review.json").write_text(
        json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def validate_transcript(run_dir: Path) -> dict[str, Any]:
    manifest = _read(run_dir / "flow_manifest.json")
    review = _read(run_dir / "descript_transcript_review.json")
    if review.get("run_id") != manifest.get("run_id") or review.get("reel_id") != manifest.get("reel_id"):
        raise ValueError("Transcript review belongs to a different run or Reel.")
    if review.get("script_sha256") != manifest.get("script_sha256"):
        raise ValueError("Transcript review is stale because the script hash changed.")
    expected = manifest.get("narration_segments")
    supplied = review.get("segments")
    if not isinstance(expected, list) or not isinstance(supplied, list):
        raise ValueError("Transcript review is missing the expected or imported segment list.")
    expected_by_id = {row.get("segment_id"): row.get("voiceover") for row in expected if isinstance(row, dict)}
    supplied_by_id = {row.get("segment_id"): row for row in supplied if isinstance(row, dict)}
    if len(expected_by_id) != len(expected) or len(supplied_by_id) != len(supplied) or set(expected_by_id) != set(supplied_by_id):
        raise ValueError("Transcript review segment IDs do not exactly match the approved narration list.")
    missing: list[str] = []
    mismatches: list[dict[str, str]] = []
    for segment_id, expected_text in expected_by_id.items():
        observed = str(supplied_by_id[segment_id].get("transcribed_text") or "").strip()
        if not observed:
            missing.append(str(segment_id))
        elif _words(observed) != _words(str(expected_text)):
            mismatches.append({"segment_id": str(segment_id), "expected_text": str(expected_text), "transcribed_text": observed})
    status = "pending_transcript_text" if missing else ("transcript_text_mismatch" if mismatches else "script_text_matched_needs_human_audio_listen")
    report = {
        "status": status,
        "reel_id": manifest.get("reel_id"),
        "run_id": manifest.get("run_id"),
        "script_sha256": manifest.get("script_sha256"),
        "segment_count": len(expected),
        "missing_segment_ids": missing,
        "mismatches": mismatches,
        "pronunciation_and_audio_quality": "not_verified_by_transcript_comparison",
        "human_listen_through": "still_required",
        "checked_at_local": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    (run_dir / "descript_transcript_validation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = validate_transcript(args.run_dir)
        # Mismatch reports can contain Devanagari; emit escaped JSON for Windows console safety.
        print(json.dumps(report, ensure_ascii=True, indent=2))
        return 0 if report["status"] == "script_text_matched_needs_human_audio_listen" else 2
    except Exception as exc:
        print(json.dumps({"status": "INVALID", "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
