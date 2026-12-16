#!/usr/bin/env python3
"""Prepare, validate and finalize Google Flow MCP scene clips for BINA SHOR KE.

No browser login, Flow submission, credit spending or Meta publishing happens here.
Google Flow generation is performed by the local Flow MCP server after owner approval.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

try:
    from .story_structure import canonical_script_text, resolve_story_structure, validate_story_structure
    from .flow_batch_tracking import initialize_tracking, verify_complete_jobs
    from .descript_transcript_review import initialize_template as initialize_descript_transcript_template
except ImportError:  # pragma: no cover - direct CLI execution
    from story_structure import canonical_script_text, resolve_story_structure, validate_story_structure
    from flow_batch_tracking import initialize_tracking, verify_complete_jobs
    from descript_transcript_review import initialize_template as initialize_descript_transcript_template

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TZ = ZoneInfo("Asia/Kolkata")
DEFAULT_STORY_MANIFEST = DATA / "flow_story_manifest.json"
REEL_REVIEW_SCORE_DIMENSIONS = (
    "hook_clarity", "specificity", "human_specificity", "emotional_resonance",
    "story_progression", "causal_coherence", "payoff", "readability",
    "spoken_hindi_naturalness", "narration_point_of_view_fit", "originality",
    "creative_contribution_beyond_stock", "visual_match", "photoreal_prompt_quality",
    "motion_feasibility", "continuity_coherence", "voiceover_rhythm", "caption_quality",
    "share_value", "platform_safety",
)


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError(f"Required JSON file does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise RuntimeError(f"Expected a JSON object in {path}")
    return value


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def choose_reel(state: dict[str, Any], reel_id: str | None) -> dict[str, Any]:
    reels = state.get("reels")
    if not isinstance(reels, list) or not reels:
        raise RuntimeError("The selected story manifest contains no Reel entries.")
    candidates = [item for item in reels if isinstance(item, dict)]
    if reel_id:
        candidates = [item for item in candidates if item.get("reel_id") == reel_id]
    else:
        candidates = [item for item in candidates if item.get("delivery_status") != "delivered"]
    if len(candidates) != 1:
        raise RuntimeError(
            f"Expected exactly one undelivered Reel (or exact --reel-id); found {len(candidates)}. "
            "Specify --reel-id to avoid selecting the wrong story."
        )
    reel = candidates[0]
    concept = reel.get("concept")
    if not isinstance(concept, dict):
        raise RuntimeError("Selected Reel does not contain a complete story concept.")
    try:
        narration_segments, visual_scenes = validate_story_structure(concept)
    except ValueError as exc:
        raise RuntimeError(f"Selected Reel has an invalid adaptive story structure: {exc}") from exc
    required_fields = (
        "title", "pillar", "theme", "hook", "caption", "hashtags", "cover_text", "visual_bible",
        "share_reason", "narrative_engine", "emotional_aftertaste", "human_detail",
        "character_contradiction", "cost_of_choice",
    )
    missing_fields = [field for field in required_fields if not concept.get(field)]
    if missing_fields:
        raise RuntimeError("Premium preflight is missing story/package fields: " + ", ".join(missing_fields))
    if str(concept.get("hook", "")).strip() != str(narration_segments[0]["screen_text"]).strip():
        raise RuntimeError("The opening hook must match the first complete narrated subtitle.")
    brand = read_json(DATA / "creator_brand.json")
    standard = brand.get("factory_delivery_standard", {})
    editorial_policy = standard.get("editorial_review", {}) if isinstance(standard, dict) else {}
    minimum_average = float(editorial_policy.get("minimum_average_score", 4.5))
    minimum_dimension = float(editorial_policy.get("minimum_dimension_score", 4.0))
    minimum_safety = float(editorial_policy.get("minimum_platform_safety_score", 4.5))
    review = concept.get("editorial_review", {})
    scores = review.get("scores", {}) if isinstance(review, dict) else {}
    if not isinstance(scores, dict) or any(
        key not in scores or not isinstance(scores[key], (int, float))
        or not minimum_dimension <= float(scores[key]) <= 5.0
        for key in REEL_REVIEW_SCORE_DIMENSIONS
    ):
        raise RuntimeError("Premium Reel gate needs a complete independent editorial scorecard; no Flow prompt was exported.")
    average = sum(float(scores[key]) for key in REEL_REVIEW_SCORE_DIMENSIONS) / len(REEL_REVIEW_SCORE_DIMENSIONS)
    if (
        review.get("approved") is not True
        or average < minimum_average
        or float(scores["platform_safety"]) < minimum_safety
    ):
        raise RuntimeError(
            f"Premium Reel editorial gate did not pass (average={average:.2f}/{minimum_average:.1f}; "
            f"platform safety={float(scores['platform_safety']):.1f}/{minimum_safety:.1f}). No Flow prompt was exported."
        )
    script_hash = hashlib.sha256(canonical_script_text(narration_segments).encode("utf-8")).hexdigest()
    owner_approval = concept.get("owner_approval", {})
    if not isinstance(owner_approval, dict) or owner_approval.get("script_approved") is not True:
        raise RuntimeError("Owner has not approved this exact script. No Flow prompt was exported.")
    if owner_approval.get("voice_audition_approved") is not True:
        raise RuntimeError("Owner has not approved a voice audition for this exact script. No Flow prompt was exported.")
    if not str(owner_approval.get("approved_at_ist", "")).strip():
        raise RuntimeError("Owner script/voice approval is missing its IST timestamp. No Flow prompt was exported.")
    if owner_approval.get("script_sha256") != script_hash or owner_approval.get("voice_script_sha256") != script_hash:
        raise RuntimeError("Script or approved voice audition changed after approval. Re-approve the exact script and voice before Flow preparation.")
    for index, segment in enumerate(narration_segments, 1):
        if not str(segment.get("voice_direction", "")).strip():
            raise RuntimeError(f"Narration segment {index} is missing voice_direction.")
    for index, scene in enumerate(visual_scenes, 1):
        prompt = str(scene.get("video_prompt", "")).strip()
        prompt_words = len(prompt.split())
        if not 55 <= prompt_words <= 250 or len(prompt) > 2400:
            raise RuntimeError(f"Visual scene {index} prompt has {prompt_words} words; provide a concrete, production-ready shot plan.")
        lowered_prompt = prompt.lower()
        for forbidden in ("subtitle overlay", "watermark text", "show the words", "write a caption"):
            if forbidden in lowered_prompt:
                raise RuntimeError(f"Visual scene {index} video_prompt contains a text-rendering risk: {forbidden}.")
    return reel


def script_sha256(concept: dict[str, Any]) -> str:
    try:
        segments, _ = validate_story_structure(concept)
    except ValueError as exc:
        raise RuntimeError(f"Cannot approve or finalize an invalid story structure: {exc}") from exc
    script_text = canonical_script_text(segments)
    return hashlib.sha256(script_text.encode("utf-8")).hexdigest()


def verify_finalize_approval(manifest: dict[str, Any], concept: dict[str, Any]) -> dict[str, Any]:
    """Re-check source and run approval snapshots immediately before rendering."""
    reel_id = str(manifest.get("reel_id", "")).strip()
    if not reel_id:
        raise RuntimeError("Pre-render approval gate blocked: flow manifest has no reel_id.")
    run_script_hash = script_sha256(concept)
    if manifest.get("script_sha256") != run_script_hash:
        raise RuntimeError("Pre-render approval gate blocked: run script hash does not match its beat lines.")

    story_path_value = str(manifest.get("source_story_manifest", "")).strip()
    story_path = Path(story_path_value) if story_path_value else DEFAULT_STORY_MANIFEST
    if not story_path.is_absolute():
        story_path = (ROOT / story_path).resolve()
    if not story_path.is_file():
        raise RuntimeError(f"Pre-render approval gate blocked: source story manifest is missing: {story_path}")
    source_state = read_json(story_path)
    source_reel = choose_reel(source_state, reel_id)
    source_concept = source_reel["concept"]
    source_script_hash = script_sha256(source_concept)
    if source_script_hash != run_script_hash:
        raise RuntimeError(
            "Pre-render approval gate blocked: the approved source story script differs from this Flow run."
        )

    # choose_reel validates the authoritative source approval; require the copied
    # approval snapshot to agree so a changed run folder cannot bypass that decision.
    run_approval = concept.get("owner_approval")
    if not isinstance(run_approval, dict):
        raise RuntimeError("Pre-render approval gate blocked: run has no owner approval snapshot.")
    if run_approval.get("script_approved") is not True or run_approval.get("voice_audition_approved") is not True:
        raise RuntimeError("Pre-render approval gate blocked: exact script and voice audition are not both owner-approved.")
    if not str(run_approval.get("approved_at_ist", "")).strip():
        raise RuntimeError("Pre-render approval gate blocked: approval timestamp is missing from the run snapshot.")
    if run_approval.get("script_sha256") != run_script_hash or run_approval.get("voice_script_sha256") != run_script_hash:
        raise RuntimeError("Pre-render approval gate blocked: script or voice approval hash is stale.")
    return {
        "source_story_manifest": str(story_path),
        "reel_id": reel_id,
        "script_sha256": run_script_hash,
        "script_approved": True,
        "voice_audition_approved": True,
        "approved_at_ist": str(run_approval["approved_at_ist"]),
    }


def compose_scene_prompt(
    concept: dict[str, Any], scene: dict[str, Any], index: int,
    scene_count: int | None = None,
) -> str:
    if scene_count is None:
        scene_count = len(resolve_story_structure(concept)[1])
    visual_bible = str(concept.get("visual_bible", "")).strip()
    base_prompt = str(scene.get("video_prompt", "")).strip()
    shot_notes = scene.get("shots")
    if isinstance(shot_notes, list):
        shot_text = "\n".join(
            f"SHOT {shot_index}: {str(item.get('description', item.get('prompt', ''))).strip()}"
            for shot_index, item in enumerate(shot_notes, 1) if isinstance(item, dict)
        )
        if shot_text:
            base_prompt = "\n\n".join(part for part in (base_prompt, shot_text) if part)
    visual_style = str(
        read_json(DATA / "creator_brand.json").get("visual_identity", {}).get(
            "default_style", "expressive cinematic stylised-realistic 3D animation"
        )
    )
    return "\n\n".join(part for part in (
        "BINA SHOR KE — GOOGLE FLOW VISUAL SCENE GENERATION",
        f"STORY: {concept.get('title', 'Untitled')}",
        f"VISUAL SCENE: {index} of {scene_count} ({scene.get('scene_id', f'scene_{index:02d}')})",
        "GLOBAL VISUAL BIBLE (keep identical across all scenes): " + visual_bible if visual_bible else "",
        "SCENE ACTION (preserve the planned events exactly; do not invent plot events): " + base_prompt,
        (
            f"OUTPUT: one continuous, genuinely animated vertical 9:16 video shot in {visual_style}; "
            "visible character acting or purposeful object motion; camera movement and motivated light appropriate "
            "to the actual scene; preserve any recurring face, age, clothing, props and location from the visual bible. "
            "Use a clean, readable composition. "
            "No titles, subtitles, text, logos, watermarks, UI, montage, slideshow, parallax-only motion or static still. "
            "No spoken dialogue or added music; BSK post-production will add the approved Hindi narration and sound mix."
        ),
    ) if part)


def export_prompts(story_manifest_path: Path, reel_id: str | None, output_root: Path) -> Path:
    state = read_json(story_manifest_path)
    reel = choose_reel(state, reel_id)
    concept = reel["concept"]
    narration_segments, visual_scenes = resolve_story_structure(concept)
    visual_identity = read_json(DATA / "creator_brand.json").get("visual_identity", {})
    final_output_resolution = str(visual_identity.get("output_resolution", "360p")).lower()
    if final_output_resolution not in {"360p", "720p", "1080p"}:
        raise RuntimeError(f"Unsupported brand output resolution: {final_output_resolution}")
    resolved_id = str(reel.get("reel_id", "")).strip()
    if not resolved_id or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for ch in resolved_id):
        raise RuntimeError("Reel ID contains unsafe path characters.")
    stamp = datetime.now(TZ).strftime("%Y%m%d_%H%M%S")
    run_id = f"{resolved_id}_{stamp}"
    run_dir = output_root / run_id
    suffix = 2
    while run_dir.exists():
        run_dir = output_root / f"{run_id}_{suffix}"
        suffix += 1
    run_dir.mkdir(parents=True, exist_ok=False)
    prompt_dir = run_dir / "prompts"
    prompt_dir.mkdir(parents=True, exist_ok=True)
    narration_dir = run_dir / "narration_recordings"
    narration_dir.mkdir(parents=True, exist_ok=True)

    scene_rows = []
    for index, scene in enumerate(visual_scenes, 1):
        prompt = compose_scene_prompt(concept, scene, index, len(visual_scenes))
        prompt_path = prompt_dir / f"scene_{index:02d}.md"
        prompt_path.write_text(prompt + "\n", encoding="utf-8")
        scene_rows.append({
            "scene_index": index,
            "scene_id": scene["scene_id"],
            "file_name": f"scene_{index:02d}.mp4",
            "prompt_file": str(prompt_path.relative_to(run_dir)).replace("\\", "/"),
            "prompt": prompt,
            "narration_segment_ids": list(scene["narration_segment_ids"]),
            "duration_hint_seconds": scene.get("duration_hint_seconds"),
            "visual_direction": scene.get("visual_direction", ""),
        })

    run_concept = dict(concept)
    run_concept["narration_segments"] = narration_segments
    run_concept["visual_scenes"] = visual_scenes
    manifest = {
        "schema_version": 2,
        "provider": "google_flow_browser_mcp",
        "source_story_manifest": str(story_manifest_path.resolve()),
        "source_job_id": state.get("job_id"),
        "source_state": state.get("status"),
        "reel_id": resolved_id,
        "run_id": run_dir.name,
        "title": concept.get("title", reel.get("title", "")),
        "planned_publish_at": reel.get("planned_publish_at") or concept.get("planned_publish_at"),
        "aspect_ratio": "9:16",
        "final_output_resolution": final_output_resolution,
        "narration_pitch_scale": 1.0,
        "expected_scene_count": len(scene_rows),
        "expected_narration_count": len(narration_segments),
        "duration_policy": "Measured from narration, visual action, pauses and ending; no universal duration target.",
        "output_count_per_scene": 1,
        "human_narration_required": True,
        "narration_source_required": "owner_recording_before_credit_submission",
        "script_sha256": script_sha256(run_concept),
        "owner_approval_required_per_credit_spend": True,
        "meta_auto_publish": False,
        "visual_bible": concept.get("visual_bible", ""),
        "concept": run_concept,
        "visual_scenes": scene_rows,
        "narration_segments": [
            {
                "segment_index": index,
                "segment_id": segment["segment_id"],
                "recording_file": f"segment_{index:02d}.wav",
                "voiceover": segment["voiceover"],
                "screen_text": segment["screen_text"],
                "voice_direction": segment.get("voice_direction", ""),
                "visual_scene_ids": list(segment["visual_scene_ids"]),
            }
            for index, segment in enumerate(narration_segments, 1)
        ],
        "created_at_ist": datetime.now(TZ).isoformat(timespec="seconds"),
        "clips_directory": "flow_clips",
    }
    (run_dir / "flow_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    initialize_tracking(run_dir, manifest)
    (run_dir / "FLOW_MCP_README.txt").write_text(
        "Before any Flow job, owner must approve the exact script and matching human voice audition. "
        "Record one file per narration segment using the filenames in narration_segments/README.txt. "
        "Prepare one video for every visual scene using its prompt file. Inspect live Flow controls, "
        "duration, model, resolution and exact displayed cost for each scene. Fill flow_cost_approval.json, "
        "print its fingerprint, record the owner's approval, and run flow_batch_tracking.py validate before submitting. "
        "Obtain explicit approval "
        "for the complete itemized batch before submitting. No universal Reel duration or scene count is imposed. "
        "Download completed videos as flow_clips/scene_XX.mp4. Do not commit this output folder. "
        "Finalization validates and hashes each narration segment, then requires a separate owner listen-through approval. "
        "No synthetic TTS fallback is used for this route.\n",
        encoding="utf-8",
    )
    descript_handoff = {
        "status": "manual_handoff_only",
        "reel_id": resolved_id,
        "run_id": run_dir.name,
        "script_sha256": manifest["script_sha256"],
        "operation": "human-recording handoff; no Descript API/MCP calls or AI voice/edit actions",
        "segments": [
            {
                "segment_id": segment["segment_id"],
                "recording_file": segment["recording_file"],
                "exact_script": segment["voiceover"],
                "expected_subtitle": segment["screen_text"],
                "visual_scene_ids": segment["visual_scene_ids"],
            }
            for segment in manifest["narration_segments"]
        ],
    }
    (run_dir / "descript_handoff.json").write_text(
        json.dumps(descript_handoff, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    initialize_descript_transcript_template(run_dir, manifest)
    descript_lines = [
        "BINA SHOR KE — OPTIONAL DESCRIPT HUMAN-AUDIO HANDOFF",
        "This file is an export/import guide only. No Descript connector is called by this pipeline.",
        "Use only to transfer owner-recorded human narration or review a transcript. Do not invoke synthetic voice, Underlord edits, or publishing without a separate owner decision; imports/AI edits may consume plan minutes or credits.",
        "Keep every recording separate and preserve the exact approved wording. Do not treat Descript transcription as proof of correct pronunciation; compare it with the exact script and listen to the full audio.",
        f"Script SHA-256: {manifest['script_sha256']}",
        "",
    ]
    descript_lines.extend(
        f"{index}. [{segment['segment_id']}] {segment['voiceover']}\n   Recording: narration_recordings/{segment['recording_file']}\n   Subtitle must match exactly: {segment['screen_text']}"
        for index, segment in enumerate(manifest["narration_segments"], 1)
    )
    (run_dir / "descript_handoff.md").write_text("\n".join(descript_lines) + "\n", encoding="utf-8")
    calendar_path = run_dir / "metricool_draft_handoff.csv"
    with calendar_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=("title", "caption", "hashtags", "planned_publish_at_ist", "status", "auto_schedule", "auto_publish"),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerow({
            "title": concept.get("title", ""),
            "caption": concept.get("caption", ""),
            "hashtags": " ".join(concept.get("hashtags", [])) if isinstance(concept.get("hashtags"), list) else str(concept.get("hashtags", "")),
            "planned_publish_at_ist": reel.get("planned_publish_at") or concept.get("planned_publish_at") or "",
            "status": "local_draft_not_scheduled",
            "auto_schedule": "false",
            "auto_publish": "false",
        })
    narration_lines = [
        "BINA SHOR KE — APPROVED HUMAN NARRATION REQUIRED",
        f"Record one complete, dry human narration file per segment ({len(narration_segments)} files total).",
        "Use the exact segment order and filenames below; no music, effects, reverb, edits, synthetic voice or unapproved wording.",
        "A wrong word, beep, silence inside a word, or clipped ending blocks the batch.",
        "After recording, run finalize to validate hashes and create a pending owner listen-through approval file.",
        "Listen to every exact file, complete narration_approval.json only after that review, then rerun finalize.",
        "\nSCRIPT:",
    ] + [
        f"{index}. [{segment['segment_id']}] {segment['voiceover']}"
        for index, segment in enumerate(narration_segments, 1)
    ]
    (narration_dir / "README.txt").write_text("\n".join(narration_lines) + "\n", encoding="utf-8")
    (run_dir / "FLOW_MCP_TASK.md").write_text(
        "# BINA SHOR KE — execute this local Google Flow MCP job\n\n"
        "Work only in the local trusted desktop session with the configured Google Flow MCP server. Never use a hosted runner to impersonate the owner's browser.\n\n"
        f"1. Read flow_manifest.json and every prompt. Prepare {len(scene_rows)} visual scenes and {len(narration_segments)} narration recordings.\n"
        "2. Check visible sign-in and live tools. If sign-in is required, stop while the owner signs in; never handle passwords, OTPs or cookies.\n"
        "3. Use the same project and visual bible. Choose available live settings for each visual scene; use any duration hints only as guidance.\n"
        "4. Verify the exact script and voice audition are owner-approved in the source manifest with matching SHA-256 values. If not, stop before Flow preparation.\n"
        "5. Record every exact narration segment before generation. No synthetic TTS fallback is permitted. Check word choice, pronunciation, delivery and duration; stop on any defect.\n"
        f"6. Prepare all {len(scene_rows)} scene jobs from their exact prompt files. Scene count and duration follow this story; do not add or remove scenes silently.\n"
        f"7. Inspect live model, aspect ratio, duration, resolution, output count, each cost and total batch cost. Do not submit until the owner approves this exact {len(scene_rows)}-scene batch.\n"
        f"8. Fill flow_cost_approval.json with exact visible UI settings/costs and the owner's explicit approval. Print/enter the batch fingerprint and run \"{sys.executable}\" \"{ROOT / 'scripts' / 'flow_batch_tracking.py'}\" validate --run-dir \"{run_dir.resolve()}\". If any price or setting changes, stop and re-approve.\n"
        f"9. After that approval only, submit {len(scene_rows)} prepared jobs once each. Record each returned ID with flow_batch_tracking.py record-job. If submission is uncertain, mark it uncertain and inspect flow_status before any further action. Never retry or replace a recorded ID.\n"
        f"10. Download every completed scene into flow_clips/scene_01.mp4 through scene_{len(scene_rows):02d}.mp4 and validate each file.\n"
        f"11. Run \"{sys.executable}\" \"{ROOT / 'scripts' / 'flow_mcp_pipeline.py'}\" validate-clips --run-dir \"{run_dir.resolve()}\".\n"
        f"12. Run \"{sys.executable}\" \"{ROOT / 'scripts' / 'flow_mcp_pipeline.py'}\" finalize --run-dir \"{run_dir.resolve()}\" --narration-dir \"{narration_dir.resolve()}\". It validates the {len(narration_segments)} exact files, creates a pending hash-bound `narration_approval.json` listen-through approval and stops. Owner listens to each recording and compares every word to the approved script before completing that file and rerunning finalize. Inspect the generated quality, narration, upscale and frame reports. Human visual review, complete phone playback and manual publishing approval remain required. Never publish to Facebook or Instagram.\n\n"
        "If UI, model, account, credits or tool schema differs from expectation, stop safely and report the mismatch. Do not guess UI indexes or invent success.\n",
        encoding="utf-8",
    )
    print(f"FLOW_PROMPTS_EXPORTED={len(scene_rows)}")
    print(f"NARRATION_SEGMENTS={len(narration_segments)}")
    print(f"REEL_ID={resolved_id}")
    print(f"RUN_DIR={run_dir}")
    return run_dir


def probe_clip(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is not on PATH. Install FFmpeg and restart the terminal.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height:format=duration",
         "-of", "json", str(path)],
        text=True, capture_output=True, timeout=45,
    )
    if result.returncode:
        raise RuntimeError(f"ffprobe rejected {path.name}: {result.stderr[-800:]}")
    body = json.loads(result.stdout)
    streams = body.get("streams") or []
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    if not video:
        raise RuntimeError(f"{path.name} has no video stream.")
    width, height = int(video.get("width", 0)), int(video.get("height", 0))
    if width < 360 or height < 640 or width >= height:
        raise RuntimeError(f"{path.name} is not a usable portrait video ({width}x{height}).")
    ratio = width / height
    if abs(ratio - (9 / 16)) > 0.018:
        raise RuntimeError(f"{path.name} is not 9:16 (actual {width}x{height}).")
    duration = float((body.get("format") or {}).get("duration", 0))
    if duration <= 0:
        raise RuntimeError(f"{path.name} has no measurable video duration.")
    if path.stat().st_size <= 0:
        raise RuntimeError(f"{path.name} is empty.")
    return {
        "file": path.name, "bytes": path.stat().st_size, "sha256": sha256(path),
        "width": width, "height": height, "duration_seconds": round(duration, 3),
        "video_codec": video.get("codec_name", "unknown"),
    }


def full_decode_check(path: Path) -> None:
    """Decode the complete media file so header-only probes cannot pass corrupt clips."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is not on PATH; complete decode validation cannot run.")
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-v", "error", "-i", str(path), "-f", "null", os.devnull],
        text=True, capture_output=True, timeout=180,
    )
    if result.returncode:
        raise RuntimeError(f"Full decode failed for {path.name}: {result.stderr[-1000:]}")


def build_narration_validation_manifest(
    run_dir: Path, narration_dir: Path, manifest: dict[str, Any],
    concept: dict[str, Any], approval: dict[str, Any], expected_count: int,
) -> dict[str, Any]:
    """Validate one owner-supplied recording per narration segment and bind each file hash."""
    resolved_run_dir = run_dir.resolve()
    segments, _ = resolve_story_structure(concept)
    if expected_count != len(segments):
        raise RuntimeError(
            f"Pre-render narration gate blocked: expected {expected_count} segments but story contains {len(segments)}."
        )
    allowed_extensions = (".wav", ".m4a", ".mp3", ".aac", ".flac", ".ogg")
    expected_stems = {f"segment_{index:02d}" for index in range(1, expected_count + 1)}
    if "narration_segments" not in concept:
        expected_stems |= {f"beat_{index:02d}" for index in range(1, expected_count + 1)}
    supplied_audio = [
        path for path in narration_dir.iterdir()
        if path.is_file()
        and path.stem.startswith(("segment_", "beat_"))
        and path.suffix.lower() in allowed_extensions
    ]
    unexpected = sorted(path.name for path in supplied_audio if path.stem not in expected_stems)
    if unexpected:
        raise RuntimeError("Pre-render narration gate blocked: unexpected narration files: " + ", ".join(unexpected))

    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is not on PATH; narration file validation cannot run.")
    records: list[dict[str, Any]] = []
    for index, segment in enumerate(segments, 1):
        stem = f"segment_{index:02d}"
        aliases = {stem}
        if "narration_segments" not in concept:
            aliases.add(f"beat_{index:02d}")
        matches = [path for path in supplied_audio if path.stem in aliases]
        if len(matches) != 1 or matches[0].stat().st_size <= 0:
            raise RuntimeError(
                f"Pre-render narration gate blocked: expected exactly one non-empty recording for "
                f"segment {segment['segment_id']} ({stem}.wav); found {len(matches)}."
            )
        audio_path = matches[0]
        full_decode_check(audio_path)
        probe = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,sample_rate,channels:format=duration",
             "-of", "json", str(audio_path)],
            text=True, capture_output=True, timeout=45,
        )
        if probe.returncode:
            raise RuntimeError(f"Narration probe failed for {audio_path.name}: {probe.stderr[-800:]}")
        body = json.loads(probe.stdout)
        streams = body.get("streams") or []
        audio_streams = [stream for stream in streams if stream.get("codec_type") == "audio"]
        video_streams = [stream for stream in streams if stream.get("codec_type") == "video"]
        duration = float((body.get("format") or {}).get("duration", 0))
        if len(audio_streams) != 1 or video_streams or duration <= 0:
            raise RuntimeError(
                f"Narration gate blocked for {audio_path.name}: require one decodable audio-only stream "
                f"with positive duration; found audio={len(audio_streams)}, video={len(video_streams)}, "
                f"duration={duration:.3f}s."
            )
        line = str(segment.get("voiceover", "")).strip()
        records.append({
            "segment_index": index,
            "segment_id": segment["segment_id"],
            "script_line": line,
            "script_line_sha256": hashlib.sha256(line.encode("utf-8")).hexdigest(),
            "audio_file": str(audio_path.resolve().relative_to(resolved_run_dir)).replace("\\", "/"),
            "audio_sha256": sha256(audio_path),
            "bytes": audio_path.stat().st_size,
            "duration_seconds": round(duration, 3),
            "codec": audio_streams[0].get("codec_name", "unknown"),
            "sample_rate": int(audio_streams[0].get("sample_rate", 0) or 0),
            "channels": int(audio_streams[0].get("channels", 0) or 0),
            "full_decode": "passed",
            "transcript_match": "pending_post_render_asr_and_owner_listening",
        })
    return {
        "schema_version": 2,
        "status": "pending_owner_listening_approval",
        "reel_id": manifest.get("reel_id"),
        "run_id": manifest.get("run_id"),
        "script_sha256": approval["script_sha256"],
        "source_story_manifest": approval["source_story_manifest"],
        "script_approved": approval["script_approved"],
        "voice_audition_approved": approval["voice_audition_approved"],
        "approval_timestamp_ist": approval["approved_at_ist"],
        "narration_source_policy": "owner_recorded_human_required; audio origin itself is not machine-verifiable",
        "recording_count": len(records),
        "visual_scene_count": int(manifest.get("expected_scene_count", 0)),
        "recordings": records,
        "full_decode_required": True,
        "transcript_and_human_listening_status": "pending_after_render",
        "validated_at_ist": datetime.now(TZ).isoformat(timespec="seconds"),
    }


def narration_approval_template(validation_manifest: dict[str, Any]) -> dict[str, Any]:
    recordings = validation_manifest.get("recordings", [])
    return {
        "schema_version": 2,
        "reel_id": validation_manifest.get("reel_id"),
        "run_id": validation_manifest.get("run_id"),
        "script_sha256": validation_manifest.get("script_sha256"),
        "recording_sha256_by_segment": {
            str(row["segment_id"]): row["audio_sha256"] for row in recordings
        },
        "owner_listened_to_all_recordings": False,
        "all_words_and_delivery_match_approved_script": False,
        "approved": False,
        "approved_at_ist": None,
        "instructions": (
            f"After listening to all {len(recordings)} original narration-segment recordings, set the three "
            "approval fields to true and approved_at_ist to the current ISO 8601 time with +05:30 offset. "
            "Do not approve if any word, pronunciation, beep, dropout, silence, clipped ending or voice direction "
            "is wrong. The segment IDs and hashes bind approval to these exact files."
        ),
    }


def require_owner_narration_approval(
    run_dir: Path, validation_manifest: dict[str, Any],
) -> dict[str, str]:
    """Require an explicit, hash-bound owner listen-through before any Reel render."""
    approval_path = run_dir / "narration_approval.json"
    expected = narration_approval_template(validation_manifest)
    if not approval_path.exists():
        approval_path.write_text(json.dumps(expected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        raise RuntimeError(
            "Pre-render narration gate blocked: listen to every recording, then complete "
            f"{approval_path.name}. Its template is bound to the current audio hashes."
        )
    approval = read_json(approval_path)

    if approval.get("approved") is not True:
        # Refresh only a pending template. Never rewrite an approval that could be stale.
        approval_path.write_text(json.dumps(expected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        raise RuntimeError(
            "Pre-render narration gate blocked: owner has not approved all exact narration recordings. "
            f"Listen to all files and complete {approval_path.name}."
        )
    if approval.get("reel_id") != expected["reel_id"] or approval.get("run_id") != expected["run_id"]:
        raise RuntimeError("Pre-render narration gate blocked: recording approval belongs to a different Reel or run.")
    if approval.get("script_sha256") != expected["script_sha256"]:
        raise RuntimeError("Pre-render narration gate blocked: recording approval is bound to a different script.")
    if approval.get("recording_sha256_by_segment") != expected["recording_sha256_by_segment"]:
        raise RuntimeError("Pre-render narration gate blocked: one or more recordings changed after owner approval; listen again.")
    if approval.get("owner_listened_to_all_recordings") is not True:
        raise RuntimeError("Pre-render narration gate blocked: owner listen-through confirmation is missing.")
    if approval.get("all_words_and_delivery_match_approved_script") is not True:
        raise RuntimeError("Pre-render narration gate blocked: word-for-word and delivery confirmation is missing.")
    approved_at = str(approval.get("approved_at_ist", "")).strip()
    try:
        approved_time = datetime.fromisoformat(approved_at)
    except ValueError as exc:
        raise RuntimeError("Pre-render narration gate blocked: approved_at_ist must be an ISO 8601 timestamp.") from exc
    if approved_time.tzinfo is None or approved_time.utcoffset() is None or approved_time.utcoffset().total_seconds() != 19800:
        raise RuntimeError("Pre-render narration gate blocked: approval timestamp must include the IST +05:30 offset.")
    return {
        "approval_file": approval_path.name,
        "approved_at_ist": approved_at,
        "scope": "all exact narration-segment audio hashes listened to and checked against the approved script",
    }


def _run_upscale_command(command: list[str], *, timeout: int = 3600) -> subprocess.CompletedProcess[str]:
    """Run a local-only media command and retain its diagnostic output."""
    return subprocess.run(command, text=True, capture_output=True, timeout=timeout)


def upscale_scene_clips(
    source_dir: Path, output_dir: Path, run_dir: Path, scene_count: int,
    upscale_policy: dict[str, Any],
) -> dict[str, Any]:
    """Create local 720p derivatives; never overwrite Flow's original 360p clips."""
    import shutil as _shutil

    dimensions = {"360p": (360, 640), "720p": (720, 1280), "1080p": (1080, 1920)}
    source_tier = str(upscale_policy.get("source_generation_resolution", "360p")).lower()
    delivery_tier = str(upscale_policy.get("delivery_resolution", "720p")).lower()
    if source_tier not in dimensions or delivery_tier not in dimensions:
        raise RuntimeError("Unsupported local upscale source or delivery resolution in brand policy.")
    target_width, target_height = dimensions[delivery_tier]
    ffmpeg = _shutil.which("ffmpeg")
    ffprobe = _shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("Local upscaling requires ffmpeg and ffprobe on PATH.")
    output_dir.mkdir(parents=True, exist_ok=True)
    video2x = _shutil.which("video2x")
    if not video2x:
        bundled_candidates = sorted(
            (ROOT / "output" / "tools").glob("video2x-*/video2x.exe"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        if bundled_candidates:
            video2x = str(bundled_candidates[0])
    preferred_model = str(upscale_policy.get("model", "realesrgan-plus"))
    scale_factor = int(upscale_policy.get("ai_scale_factor", 4))
    ai_timeout = max(60, int(upscale_policy.get("ai_timeout_seconds_per_scene", 120)))
    video2x_enabled = bool(video2x and scale_factor == 4)
    video2x_failure_reason: str | None = None
    video2x_failure_scene_index: int | None = None
    scene_reports: list[dict[str, Any]] = []

    for index in range(1, scene_count + 1):
        source = source_dir / f"scene_{index:02d}.mp4"
        output = output_dir / f"scene_{index:02d}.mp4"
        work_x4 = output_dir / f".scene_{index:02d}.ai_x{scale_factor}.mp4"
        temp_output = output_dir / f".scene_{index:02d}.720p.tmp.mp4"
        source_info = probe_clip(source)
        engine = "ffmpeg_lanczos_resize_only"
        model = None
        fallback_reason = None

        if source_info["width"] == target_width and source_info["height"] == target_height:
            _shutil.copy2(source, output)
            engine = "copy_already_at_target_resolution"
        else:
            ai_result: subprocess.CompletedProcess[str] | None = None
            if video2x_enabled:
                command = [
                    video2x, "-i", str(source), "-o", str(work_x4),
                    "-p", "realesrgan", "-s", str(scale_factor),
                    "--realesrgan-model", preferred_model,
                ]
                try:
                    ai_result = _run_upscale_command(command, timeout=ai_timeout)
                except (OSError, subprocess.TimeoutExpired) as exc:
                    if isinstance(exc, subprocess.TimeoutExpired):
                        fallback_reason = f"Video2X exceeded the {ai_timeout}s per-scene limit."
                    else:
                        fallback_reason = f"Video2X invocation failed: {type(exc).__name__}: {exc}"
                if ai_result and ai_result.returncode == 0 and work_x4.is_file() and work_x4.stat().st_size > 100_000:
                    engine = "video2x_realesrgan_plus_then_ffmpeg_lanczos_downsample"
                    model = preferred_model
                else:
                    detail = ai_result.stderr[-1200:].strip() if ai_result else ""
                    fallback_reason = fallback_reason or f"Video2X runtime failed: {detail or 'no valid output'}"
                    video2x_enabled = False
                    video2x_failure_reason = fallback_reason
                    video2x_failure_scene_index = index
            else:
                if video2x_failure_reason:
                    fallback_reason = (
                        f"AI attempt skipped after scene {video2x_failure_scene_index:02d} failed: "
                        f"{video2x_failure_reason}"
                    )
                else:
                    fallback_reason = (
                        "Video2X is not installed in PATH or output/tools."
                        if not video2x else "Configured Real-ESRGAN output scale is unsupported; expected 4x."
                    )

            if engine == "video2x_realesrgan_plus_then_ffmpeg_lanczos_downsample":
                resize_input = work_x4
            else:
                resize_input = source

            ffmpeg_result = _run_upscale_command([
                ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(resize_input),
                "-vf", f"scale={target_width}:{target_height}:flags=lanczos,setsar=1",
                "-map", "0:v:0", "-an", "-c:v", "libx264", "-preset", "slow",
                "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temp_output),
            ])
            if ffmpeg_result.returncode or not temp_output.is_file() or temp_output.stat().st_size < 100_000:
                raise RuntimeError(
                    f"Could not create local upscale for scene {index}: "
                    f"{ffmpeg_result.stderr[-1200:]}"
                )
            temp_output.replace(output)

        try:
            work_x4.unlink(missing_ok=True)
            temp_output.unlink(missing_ok=True)
        except OSError:
            pass
        output_info = probe_clip(output)
        if (output_info["width"], output_info["height"]) != (target_width, target_height):
            raise RuntimeError(
                f"Local upscale scene {index} is {output_info['width']}x{output_info['height']}; "
                f"expected {target_width}x{target_height}."
            )
        if abs(output_info["duration_seconds"] - source_info["duration_seconds"]) > 0.15:
            raise RuntimeError(
                f"Local upscale scene {index} changed duration from {source_info['duration_seconds']:.3f}s "
                f"to {output_info['duration_seconds']:.3f}s."
            )
        full_decode_check(output)
        scene_reports.append({
            "scene_index": index,
            "source": source_info,
            "output": output_info,
            "engine": engine,
            "model": model,
            "fallback_reason": fallback_reason,
            "service_credits_spent": 0,
            "remote_processing": False,
        })

    uses_fallback = any(item["engine"] == "ffmpeg_lanczos_resize_only" for item in scene_reports)
    actual_source_resolutions = sorted({
        f"{item['source']['width']}x{item['source']['height']}" for item in scene_reports
    })
    report = {
        "status": "completed_with_resize_fallback" if uses_fallback else "completed_local_ai_or_copy",
        "source_generation_policy": source_tier,
        "actual_source_resolutions": actual_source_resolutions,
        "delivery_resolution": delivery_tier,
        "target_dimensions": {"width": target_width, "height": target_height},
        "method_note": (
            "Lanczos resizing changes output dimensions but does not recover missing native detail."
            if uses_fallback else
            "Local AI enhancement is heuristic; inspect faces, hands, props and fine edges for invented or unstable detail."
        ),
        "service_credits_spent": 0,
        "remote_processing": False,
        "source_media_preserved": True,
        "human_visual_review_required": True,
        "scenes": scene_reports,
        "completed_at_ist": datetime.now(TZ).isoformat(timespec="seconds"),
    }
    (run_dir / "upscale_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def validate_clips(run_dir: Path) -> list[dict[str, Any]]:
    manifest_path = run_dir / "flow_manifest.json"
    manifest = read_json(manifest_path)
    count = int(manifest.get("expected_scene_count", 0))
    if count < 1:
        raise RuntimeError("Manifest has no expected scene count.")
    clips_value = Path(str(manifest.get("clips_directory", "flow_clips")))
    if clips_value.is_absolute() or ".." in clips_value.parts:
        raise RuntimeError("Manifest clips_directory must stay inside the current run folder.")
    clips_dir = (run_dir / clips_value).resolve()
    try:
        clips_dir.relative_to(run_dir.resolve())
    except ValueError as exc:
        raise RuntimeError("Manifest clips_directory escapes the current run folder.") from exc
    concept = manifest.get("concept")
    if not isinstance(concept, dict):
        raise RuntimeError("Run manifest has no story concept.")
    try:
        _, visual_scenes = validate_story_structure(concept)
    except ValueError as exc:
        raise RuntimeError(f"Run manifest has an invalid story structure: {exc}") from exc
    if len(visual_scenes) != count:
        raise RuntimeError(
            f"Manifest scene count ({count}) does not match its visual scenes ({len(visual_scenes)})."
        )
    run_id = manifest.get("run_id")
    if run_id and run_id != run_dir.name:
        raise RuntimeError("Run folder does not match the run_id recorded in its manifest.")
    rows = []
    for index in range(1, count + 1):
        path = clips_dir / f"scene_{index:02d}.mp4"
        if not path.is_file():
            raise RuntimeError(f"Missing Flow scene {index}/{count}: {path}")
        row = probe_clip(path)
        full_decode_check(path)
        row["scene_index"] = index
        rows.append(row)
    validation = {
        "status": "passed", "provider": "google_flow_browser_mcp",
        "reel_id": manifest["reel_id"], "scene_count": len(rows),
        "scenes": rows, "validated_at_ist": datetime.now(TZ).isoformat(timespec="seconds"),
    }
    (run_dir / "flow_clip_validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"FLOW_CLIP_VALIDATION=passed scenes={len(rows)}")
    return rows


def render_flow_reel(
    producer_module: Any, concept: dict[str, Any], reel_dir: Path,
    output_resolution: str = "360p", narration_pitch_scale: float = 1.0,
    scene_max_seconds: float = 0.0, narration_dir: Path | None = None,
    narration_gate_verified: bool = False,
) -> dict[str, Any]:
    """Render Flow clips only after the exact owner-approved narration gate passes."""
    if not narration_gate_verified or narration_dir is None:
        raise RuntimeError("Flow rendering requires verified owner approval of all human narration segment files.")
    previous_tts = os.environ.get("BSK_TTS_PROVIDER")
    previous_ai = os.environ.get("REQUIRE_AI_VIDEO")
    previous_resolution = os.environ.get("BSK_OUTPUT_RESOLUTION")
    previous_pitch = os.environ.get("BSK_NARRATION_PITCH_SCALE")
    previous_scene_max = os.environ.get("BSK_FLOW_SCENE_MAX_SECONDS")
    previous_narration_dir = os.environ.get("BSK_NARRATION_DIR")
    previous_narration_gate = os.environ.get("BSK_HUMAN_NARRATION_GATE_VERIFIED")
    os.environ["BSK_TTS_PROVIDER"] = "local"
    os.environ["REQUIRE_AI_VIDEO"] = "1"
    os.environ["BSK_HUMAN_NARRATION_GATE_VERIFIED"] = "1"
    os.environ["BSK_OUTPUT_RESOLUTION"] = output_resolution
    os.environ["BSK_NARRATION_PITCH_SCALE"] = str(narration_pitch_scale)
    os.environ["BSK_FLOW_SCENE_MAX_SECONDS"] = str(scene_max_seconds)
    if narration_dir is None:
        os.environ.pop("BSK_NARRATION_DIR", None)
    else:
        os.environ["BSK_NARRATION_DIR"] = str(narration_dir.resolve())
    try:
        return producer_module.render_reel(concept, reel_dir, set(), set())
    finally:
        if previous_tts is None:
            os.environ.pop("BSK_TTS_PROVIDER", None)
        else:
            os.environ["BSK_TTS_PROVIDER"] = previous_tts
        if previous_ai is None:
            os.environ.pop("REQUIRE_AI_VIDEO", None)
        else:
            os.environ["REQUIRE_AI_VIDEO"] = previous_ai
        if previous_resolution is None:
            os.environ.pop("BSK_OUTPUT_RESOLUTION", None)
        else:
            os.environ["BSK_OUTPUT_RESOLUTION"] = previous_resolution
        if previous_pitch is None:
            os.environ.pop("BSK_NARRATION_PITCH_SCALE", None)
        else:
            os.environ["BSK_NARRATION_PITCH_SCALE"] = previous_pitch
        if previous_scene_max is None:
            os.environ.pop("BSK_FLOW_SCENE_MAX_SECONDS", None)
        else:
            os.environ["BSK_FLOW_SCENE_MAX_SECONDS"] = previous_scene_max
        if previous_narration_dir is None:
            os.environ.pop("BSK_NARRATION_DIR", None)
        else:
            os.environ["BSK_NARRATION_DIR"] = previous_narration_dir
        if previous_narration_gate is None:
            os.environ.pop("BSK_HUMAN_NARRATION_GATE_VERIFIED", None)
        else:
            os.environ["BSK_HUMAN_NARRATION_GATE_VERIFIED"] = previous_narration_gate


def finalize(
    run_dir: Path, send_telegram: bool = False, font_dir: str | None = None,
    narration_dir: Path | None = None,
) -> Path:
    try:
        verify_complete_jobs(run_dir)
    except (ValueError, OSError) as exc:
        raise RuntimeError(f"Flow batch/job receipt gate blocked finalization: {exc}") from exc
    manifest = read_json(run_dir / "flow_manifest.json")
    brand = read_json(DATA / "creator_brand.json")
    human_narration_required = (
        brand.get("factory_delivery_standard", {}).get("reels", {}).get("human_narration_required") is True
    )
    if not human_narration_required:
        raise RuntimeError("Flow finalization is fail-closed: brand policy must require owner-recorded human narration.")
    recording_approval_required = (
        brand.get("factory_delivery_standard", {}).get("reels", {}).get("human_recording_owner_approval_required") is True
    )
    if not recording_approval_required:
        raise RuntimeError("Flow finalization is fail-closed: brand policy must require owner approval of the exact recordings.")
    if manifest.get("human_narration_required") is not True:
        raise RuntimeError("Pre-render narration gate blocked: this run manifest does not require human narration.")
    concept = manifest.get("concept")
    if not isinstance(concept, dict):
        raise RuntimeError("Pre-render approval gate blocked: run manifest has no valid story concept.")
    try:
        narration_segments, visual_scenes = validate_story_structure(concept)
    except ValueError as exc:
        raise RuntimeError(f"Pre-render approval gate blocked: invalid story structure: {exc}") from exc
    expected_count = int(manifest.get("expected_scene_count", 0))
    expected_narration_count = int(manifest.get("expected_narration_count", len(narration_segments)))
    if expected_count != len(visual_scenes) or expected_narration_count != len(narration_segments):
        raise RuntimeError(
            "Pre-render approval gate blocked: run manifest counts do not match its separate "
            f"visual scene and narration segment lists (scenes {expected_count}/{len(visual_scenes)}, "
            f"segments {expected_narration_count}/{len(narration_segments)})."
        )
    if manifest.get("run_id") and manifest["run_id"] != run_dir.name:
        raise RuntimeError("Pre-render approval gate blocked: run folder does not match its flow manifest.")
    approval_record = verify_finalize_approval(manifest, concept)
    if narration_dir is None:
        raise RuntimeError("Pre-render narration gate blocked: pass all owner-recorded segment files with --narration-dir. TTS is disabled for Flow finalization.")
    resolved_run_dir = run_dir.resolve()
    resolved_narration_dir = narration_dir.resolve()
    try:
        resolved_narration_dir.relative_to(resolved_run_dir)
    except ValueError as exc:
        raise RuntimeError("--narration-dir must stay inside this Reel's output folder.") from exc
    if not resolved_narration_dir.is_dir():
        raise RuntimeError(f"Pre-render narration gate blocked: owner narration directory does not exist: {resolved_narration_dir}")
    narration_validation_manifest = build_narration_validation_manifest(
        run_dir, resolved_narration_dir, manifest, concept, approval_record, expected_narration_count,
    )
    narration_manifest_path = run_dir / "narration_manifest.json"
    narration_manifest_path.write_text(
        json.dumps(narration_validation_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    narration_approval_record = require_owner_narration_approval(run_dir, narration_validation_manifest)
    narration_validation_manifest["status"] = "owner_recording_approval_passed_pre_render"
    narration_validation_manifest["owner_recording_approval"] = narration_approval_record
    narration_validation_manifest["transcript_and_human_listening_status"] = (
        "owner_listen_through_approved_pre_render; post_render_transcript_comparison_pending"
    )
    for recording in narration_validation_manifest["recordings"]:
        recording["transcript_match"] = "owner_listen_through_approved; post_render_transcript_comparison_pending"
    narration_manifest_path.write_text(
        json.dumps(narration_validation_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    rows = validate_clips(run_dir)
    if len(rows) != int(manifest["expected_scene_count"]):
        raise RuntimeError("Scene count mismatch; refusing finalization.")

    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg is not on PATH. Install FFmpeg and restart the terminal.")

    sys.path.insert(0, str(ROOT / "scripts"))
    import producer  # imported only after the local environment has been read

    resolved_font_dir = font_dir or os.environ.get("BSK_FONT_DIR")
    if not resolved_font_dir:
        windows_fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        linux_fonts = Path("/usr/share/fonts/truetype/noto")
        resolved_font_dir = str(windows_fonts if windows_fonts.exists() and sys.platform == "win32" else linux_fonts)
    if not Path(resolved_font_dir).exists():
        raise RuntimeError(f"Subtitle font directory does not exist: {resolved_font_dir}")
    producer.FONT_DIR = str(Path(resolved_font_dir))
    producer.SUBTITLE_FONT_NAME = os.environ.get(
        "BSK_SUBTITLE_FONT_NAME", "Nirmala UI" if sys.platform == "win32" else "Noto Sans Devanagari"
    )
    producer.BRAND_FONT_NAME = os.environ.get(
        "BSK_BRAND_FONT_NAME", "Arial" if sys.platform == "win32" else "Noto Sans"
    )

    concept["video_generation_provider"] = "Google Flow (owner account / subscription credits)"
    reel_dir = run_dir.resolve()
    ai_dir = reel_dir / "ai_clips"
    ai_dir.mkdir(parents=True, exist_ok=True)
    clips_dir = run_dir / str(manifest.get("clips_directory", "flow_clips"))
    default_resolution = str(brand.get("visual_identity", {}).get("output_resolution", "360p")).lower()
    generation_resolution = str(manifest.get("final_output_resolution", default_resolution)).lower()
    if generation_resolution not in {"360p", "720p", "1080p"}:
        raise RuntimeError(f"Unsupported final_output_resolution in flow manifest: {generation_resolution}")
    if generation_resolution != default_resolution:
        raise RuntimeError(
            f"Run resolution {generation_resolution} differs from the locked Flow generation resolution {default_resolution}; "
            "stop and obtain owner approval before changing the output tier."
        )
    upscale_policy = brand.get("local_video_upscale", {})
    upscale_report = None
    if isinstance(upscale_policy, dict) and upscale_policy.get("enabled") is True:
        if str(upscale_policy.get("source_generation_resolution", "")).lower() != generation_resolution:
            raise RuntimeError(
                "Local upscale source tier differs from the locked Flow generation tier; "
                "correct brand policy before finalization."
            )
        output_resolution = str(upscale_policy.get("delivery_resolution", "720p")).lower()
        upscale_report = upscale_scene_clips(
            clips_dir, ai_dir, reel_dir, len(visual_scenes), upscale_policy,
        )
    else:
        output_resolution = generation_resolution
        for index in range(1, len(visual_scenes) + 1):
            source = clips_dir / f"scene_{index:02d}.mp4"
            target = ai_dir / f"scene_{index:02d}.mp4"
            shutil.copy2(source, target)
    narration_pitch_scale = float(manifest.get("narration_pitch_scale", 1.0))
    scene_max_seconds = float(manifest.get("scene_max_seconds", 0.0))
    if resolved_narration_dir is not None:
        narration_pitch_scale = 1.0
    build = render_flow_reel(
        producer, concept, reel_dir, output_resolution=output_resolution,
        narration_pitch_scale=narration_pitch_scale, scene_max_seconds=scene_max_seconds,
        narration_dir=resolved_narration_dir,
        narration_gate_verified=True,
    )

    visual = build.get("technical", {}).get("rendered_frame_visual_qa", {})
    technical = build.get("technical", {})
    if visual.get("status") == "warning" or visual.get("critical_issue") is True:
        raise RuntimeError(
            "Visual QA found a critical defect. The Reel remains local; no publish kit was created. "
            f"QA status={visual.get('status', 'missing')}"
        )
    if technical.get("technical_checks_passed") is not True:
        raise RuntimeError("BSK technical QA did not pass; no publish kit was created.")

    # Gemini/ASR outages must not masquerade as a pass, but neither should they
    # prevent a technically sound draft from reaching the owner for a real playback review.
    audio_qa = technical.get("local_hindi_asr_transcript_qa", {})
    manual_review = []
    if upscale_report:
        manual_review.append(
            "Compare the 720p local-upscale result against its preserved 360p source; inspect face, hand and prop details for AI artifacts."
        )
        if upscale_report.get("status") == "completed_with_resize_fallback":
            manual_review.append(
                "This 720p file used Lanczos resizing only. Its dimensions are larger, but native detail was not recovered."
            )
    if visual.get("status") != "reviewed":
        manual_review.append(
            "Automated visual AI review was unavailable or incomplete. Inspect every scene and QA frame manually."
        )
    if audio_qa.get("status") != "likely_match":
        manual_review.append(
            "Hindi ASR did not confirm the script match. Listen to the complete narration and verify every word."
        )
    motion = visual.get("full_video_motion_diagnostics", {})
    if motion.get("status") != "passed":
        raise RuntimeError(
            "Full-video motion diagnostics did not pass; no publish kit was created. "
            f"Motion status={motion.get('status', 'missing')}"
        )

    slot_text = manifest.get("planned_publish_at") or datetime.now(TZ).isoformat()
    slot = datetime.fromisoformat(slot_text)
    quality = producer.write_pack(concept, build, reel_dir, slot)
    quality["video_generation"] = {
        "provider": "Google Flow Browser MCP",
        "account": "owner-controlled Google account",
        "scene_count": len(rows),
        "source_clip_hashes": [{"scene_index": row["scene_index"], "sha256": row["sha256"]} for row in rows],
        "paid_generation_api_used": False,
        "owner_credit_approval_required": True,
        "human_review_required": True,
    }
    if upscale_report:
        quality["video_upscale"] = upscale_report
    quality["manual_review_required"] = manual_review + [
        "Watch the complete Reel once on a phone before publishing.",
        "Confirm the father and son’s identity, scene continuity, subtitles, branding and final music/audio mix.",
    ]
    voice_status = str(audio_qa.get("status", "not_completed"))
    quality["narration_review_status"] = (
        "TRANSCRIPT_LIKELY_MATCH_HUMAN_LISTENING_REQUIRED"
        if voice_status == "likely_match" else "PENDING_HUMAN_TRANSCRIPT_AND_LISTENING_REVIEW"
    )
    quality["narration_manifest"] = str(narration_manifest_path)
    quality["owner_recording_approval"] = narration_approval_record
    quality["status"] = (
        "READY_FOR_OWNER_REVIEW_NOT_PUBLISHED"
        if voice_status == "likely_match" else "PENDING_AUDIO_REVIEW_NOT_PUBLISHED"
    )
    (reel_dir / "quality_report.json").write_text(
        json.dumps(quality, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    delivery = {"telegram_requested": bool(send_telegram), "telegram_delivered": False}
    if send_telegram:
        if not os.environ.get("TELEGRAM_BOT_TOKEN", "").strip():
            raise RuntimeError("--telegram requested but local TELEGRAM_BOT_TOKEN is not configured.")
        steps = producer.send_to_telegram(concept, build, reel_dir, slot, 1, 1)
        required = ("video", "cover", "message", "publish_kit")
        if not all(steps.get(key) is True for key in required):
            raise RuntimeError("Telegram review-kit delivery did not complete all required steps.")
        delivery["telegram_delivered"] = True
        delivery["steps"] = steps

    report = {
        "status": (
            "ready_for_owner_review_not_published"
            if voice_status == "likely_match" else "pending_audio_review_not_published"
        ),
        "provider": "google_flow_browser_mcp",
        "reel_id": manifest["reel_id"],
        "title": concept.get("title", ""),
        "video_file": str(build["video_path"]),
        "cover_file": str(build["cover_path"]),
        "publish_kit": str(reel_dir / "publish.txt"),
        "quality_report": str(reel_dir / "quality_report.json"),
        "visual_qa": visual,
        "technical": build["technical"],
        "video_upscale": upscale_report,
        "narration_manifest": str(narration_manifest_path),
        "owner_recording_approval": narration_approval_record,
        "narration_review_status": quality["narration_review_status"],
        "manual_review_required": manual_review + [
            "Watch the complete Reel once on a phone before publishing.",
            "Confirm the father and son’s identity, scene continuity, subtitles, branding and final music/audio mix.",
        ],
        "delivery": delivery,
        "facebook_auto_publish": False,
        "completed_at_ist": datetime.now(TZ).isoformat(timespec="seconds"),
    }
    (reel_dir / "flow_finalize_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"BSK_FLOW_FINALIZED={reel_dir}")
    return reel_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export-prompts")
    export.add_argument("--story-manifest", "--pending", dest="pending", type=Path, default=DEFAULT_STORY_MANIFEST, help="Standalone Google Flow story manifest (the --pending alias is retained for compatibility).")
    export.add_argument("--reel-id")
    export.add_argument("--output-root", type=Path, default=ROOT / "output" / "google_flow")
    validate = sub.add_parser("validate-clips")
    validate.add_argument("--run-dir", type=Path, required=True)
    finish = sub.add_parser("finalize")
    finish.add_argument("--run-dir", type=Path, required=True)
    finish.add_argument("--narration-dir", type=Path, help="Owner-recorded beat audio files inside the run folder; finalization requires the hash-bound narration_approval.json listen-through gate.")
    finish.add_argument("--telegram", action="store_true", help="Explicitly send the reviewed kit to the pinned private Telegram chat.")
    finish.add_argument("--font-dir")
    args = parser.parse_args()
    try:
        if args.command == "export-prompts":
            export_prompts(args.pending, args.reel_id, args.output_root)
        elif args.command == "validate-clips":
            validate_clips(args.run_dir)
        else:
            finalize(args.run_dir, send_telegram=args.telegram, font_dir=args.font_dir, narration_dir=args.narration_dir)
        return 0
    except Exception as exc:
        print(f"FLOW_PIPELINE_STOPPED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

