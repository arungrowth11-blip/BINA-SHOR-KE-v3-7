#!/usr/bin/env python3
"""Prepare, validate and finalize Google Flow MCP scene clips for BINA SHOR KE.

No browser login, Flow submission, credit spending or Meta publishing happens here.
Google Flow generation is performed by the local Flow MCP server after owner approval.
"""
from __future__ import annotations

import argparse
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
    if not isinstance(concept, dict) or not isinstance(concept.get("beats"), list) or not concept["beats"]:
        raise RuntimeError("Selected Reel does not contain a complete concept/beats manifest.")
    required_fields = (
        "title", "pillar", "theme", "hook", "caption", "hashtags", "cover_text", "visual_bible",
        "share_reason", "narrative_engine", "emotional_aftertaste", "human_detail",
        "character_contradiction", "cost_of_choice",
    )
    missing_fields = [field for field in required_fields if not concept.get(field)]
    if missing_fields:
        raise RuntimeError("Premium preflight is missing story/package fields: " + ", ".join(missing_fields))
    brand = read_json(DATA / "creator_brand.json")
    standard = brand.get("factory_delivery_standard", {})
    reel_policy = standard.get("reels", {}) if isinstance(standard, dict) else {}
    editorial_policy = standard.get("editorial_review", {}) if isinstance(standard, dict) else {}
    beat_count = int(reel_policy.get("beat_count", 6))
    line_min = int(reel_policy.get("spoken_words_per_beat", {}).get("min", 5))
    line_max = int(reel_policy.get("spoken_words_per_beat", {}).get("max", 9))
    total_min = int(reel_policy.get("spoken_words_total", {}).get("min", 36))
    total_max = int(reel_policy.get("spoken_words_total", {}).get("max", 48))
    if len(concept["beats"]) != beat_count:
        raise RuntimeError(f"Premium Reel gate requires exactly {beat_count} beats; found {len(concept['beats'])}.")
    hook = str(concept.get("hook", "")).strip()
    if not 3 <= len(hook.split()) <= 8:
        raise RuntimeError("Premium Reel gate requires a clear 3–8-word opening hook.")
    if not isinstance(concept["beats"][0], dict):
        raise RuntimeError("The opening story beat must be an object before hook validation.")
    if hook != str(concept["beats"][0].get("screen_text", "")).strip():
        raise RuntimeError("The opening subtitle must deliver the exact approved hook.")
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
    script_text = "\n".join(str(beat.get("voiceover", "")).strip() for beat in concept["beats"])
    script_hash = hashlib.sha256(script_text.encode("utf-8")).hexdigest()
    owner_approval = concept.get("owner_approval", {})
    if not isinstance(owner_approval, dict) or owner_approval.get("script_approved") is not True:
        raise RuntimeError("Owner has not approved this exact script. No Flow prompt was exported.")
    if owner_approval.get("voice_audition_approved") is not True:
        raise RuntimeError("Owner has not approved a voice audition for this exact script. No Flow prompt was exported.")
    if not str(owner_approval.get("approved_at_ist", "")).strip():
        raise RuntimeError("Owner script/voice approval is missing its IST timestamp. No Flow prompt was exported.")
    if owner_approval.get("script_sha256") != script_hash or owner_approval.get("voice_script_sha256") != script_hash:
        raise RuntimeError("Script or approved voice audition changed after approval. Re-approve the exact script and voice before Flow preparation.")
    word_counts: list[int] = []
    for index, beat in enumerate(concept["beats"], 1):
        if not isinstance(beat, dict):
            raise RuntimeError(f"Scene {index} must be a JSON object.")
        prompt = str(beat.get("video_prompt", "")).strip()
        voiceover = str(beat.get("voiceover", "")).strip()
        prompt_words = len(prompt.split())
        if not 55 <= prompt_words <= 180 or len(prompt) > 1600:
            raise RuntimeError(f"Scene {index} video_prompt has {prompt_words} words; premium preflight requires 55–180 concrete words.")
        lowered_prompt = prompt.lower()
        for forbidden in ("subtitle overlay", "watermark text", "show the words", "write a caption"):
            if forbidden in lowered_prompt:
                raise RuntimeError(f"Scene {index} video_prompt contains a text-rendering risk: {forbidden}.")
        if not voiceover:
            raise RuntimeError(f"Scene {index} is missing Hindi voiceover text.")
        for field in ("voice_direction", "visual_query", "visual_direction"):
            if not str(beat.get(field, "")).strip():
                raise RuntimeError(f"Scene {index} is missing required storyboard field: {field}.")
        screen_text = beat.get("screen_text")
        if screen_text != voiceover:
            raise RuntimeError(f"Scene {index} subtitle does not exactly match the full spoken line.")
        count = len(voiceover.split())
        if not line_min <= count <= line_max:
            raise RuntimeError(f"Scene {index} narration has {count} words; premium gate requires {line_min}–{line_max}.")
        word_counts.append(count)
    total_words = sum(word_counts)
    if not total_min <= total_words <= total_max:
        raise RuntimeError(f"Total narration has {total_words} words; premium gate requires {total_min}–{total_max}.")
    return reel


def script_sha256(concept: dict[str, Any]) -> str:
    beats = concept.get("beats")
    if not isinstance(beats, list) or not beats or any(not isinstance(beat, dict) for beat in beats):
        raise RuntimeError("Cannot approve or finalize a Reel with missing or malformed beats.")
    script_text = "\n".join(str(beat.get("voiceover", "")).strip() for beat in beats)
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


def compose_scene_prompt(concept: dict[str, Any], beat: dict[str, Any], index: int) -> str:
    visual_bible = str(concept.get("visual_bible", "")).strip()
    base_prompt = str(beat.get("video_prompt", "")).strip()
    visual_style = str(
        read_json(DATA / "creator_brand.json").get("visual_identity", {}).get(
            "default_style", "expressive cinematic stylised-realistic 3D animation"
        )
    )
    return "\n\n".join(part for part in (
        "BINA SHOR KE — GOOGLE FLOW SCENE GENERATION",
        f"STORY: {concept.get('title', 'Untitled')}",
        f"SCENE: {index} of {len(concept['beats'])}",
        "GLOBAL VISUAL BIBLE (keep identical across all scenes): " + visual_bible if visual_bible else "",
        "SCENE ACTION (preserve this beat exactly; do not invent new plot events): " + base_prompt,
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
    visual_identity = read_json(DATA / "creator_brand.json").get("visual_identity", {})
    final_output_resolution = str(visual_identity.get("output_resolution", "360p")).lower()
    if final_output_resolution not in {"360p", "720p", "1080p"}:
        raise RuntimeError(f"Unsupported brand output resolution: {final_output_resolution}")
    resolved_id = str(reel.get("reel_id", "")).strip()
    if not resolved_id or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for ch in resolved_id):
        raise RuntimeError("Reel ID contains unsafe path characters.")
    # Every attempt gets a fresh folder. Never let a previous attempt's clips satisfy
    # a later run's scene checks after the user retries preparation.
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

    scenes = []
    for index, beat in enumerate(concept["beats"], 1):
        prompt = compose_scene_prompt(concept, beat, index)
        prompt_path = prompt_dir / f"scene_{index:02d}.md"
        prompt_path.write_text(prompt + "\n", encoding="utf-8")
        scenes.append({
            "scene_index": index,
            "file_name": f"scene_{index:02d}.mp4",
            "prompt_file": str(prompt_path.relative_to(run_dir)).replace("\\", "/"),
            "prompt": prompt,
            "voiceover": beat.get("voiceover", ""),
            "visual_direction": beat.get("visual_direction", ""),
        })

    manifest = {
        "schema_version": 1,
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
        "expected_scene_count": len(scenes),
        "recommended_scene_seconds": 8,
        "output_count_per_scene": 1,
        "human_narration_required": True,
        "narration_source_required": "owner_recording_before_credit_submission",
        "script_sha256": hashlib.sha256(
            "\n".join(str(beat.get("voiceover", "")).strip() for beat in concept["beats"]).encode("utf-8")
        ).hexdigest(),
        "owner_approval_required_per_credit_spend": True,
        "meta_auto_publish": False,
        "visual_bible": concept.get("visual_bible", ""),
        "concept": concept,
        "scenes": scenes,
        "created_at_ist": datetime.now(TZ).isoformat(timespec="seconds"),
        "clips_directory": "flow_clips",
    }
    (run_dir / "flow_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (run_dir / "FLOW_MCP_README.txt").write_text(
        "Before any Flow job, owner must approve the exact script and its matching human narration audition. "
        "Place the six approved line recordings in narration_recordings/beat_01.wav through beat_06.wav first. "
        "Then prepare scenes using their matching prompt files. Inspect controls, check displayed cost, "
        "and obtain one explicit owner approval for the itemized six-scene batch before submitting. "
        "Download each completed video to flow_clips/scene_XX.mp4. Do not commit this output folder. "
        "Finalize first validates and hashes every recording, then creates narration_manifest.json and a pending narration_approval.json. "
        "The owner must listen to all six exact files, check every word and delivery, approve those hashes in narration_approval.json, "
        "and rerun finalize. No synthetic TTS fallback is used for this route.\n",
        encoding="utf-8",
    )
    narration_lines = [
        "BINA SHOR KE — APPROVED HUMAN NARRATION REQUIRED",
        "Record each exact line in a quiet room as beat_01.wav through beat_06.wav before any Flow job is submitted.",
        "Use one line per file; no music, effects, reverb, edits, synthetic voice or unapproved wording.",
        "A wrong word, beep, silence inside a word or clipped ending blocks this batch.",
        "After recording, run finalize once to produce narration_manifest.json and narration_approval.json; listen to all six files, then complete the approval JSON and rerun finalize.",
        "\nSCRIPT:",
    ] + [f"{index}. {beat.get('voiceover', '')}" for index, beat in enumerate(concept["beats"], 1)]
    (narration_dir / "README.txt").write_text("\n".join(narration_lines) + "\n", encoding="utf-8")
    (run_dir / "FLOW_MCP_TASK.md").write_text(
        "# BINA SHOR KE — execute this local Google Flow MCP job" + "\n" +
        "" + "\n" +
        "Work only in the local, trusted desktop session with the configured google_flow MCP server. Never use GitHub Actions or a hosted runner to impersonate the owner's browser." + "\n" +
        "" + "\n" +
        f"1. Read flow_manifest.json and every prompt under prompts/. Confirm {len(scenes)} scenes, 9:16, {final_output_resolution}, one output per scene and {manifest['recommended_scene_seconds']} seconds per scene." + "\n" +
        "2. Call the MCP health check and inspect the available tools. If login is required, start the visible-browser login flow and stop while the owner signs in. Never ask for or handle passwords, OTPs or cookies." + "\n" +
        "3. Create or open one Flow project for this item. Inspect the current Flow UI and choose a model that is actually available today; do not hard-code retired model names. Follow the approved visual bible exactly; do not invent characters, props, wardrobe or locations, and do not force faces into object-led shots." + "\n" +
        f"4. Verify the exact script and voice audition are already owner-approved in the source manifest, with matching script_sha256 and voice_script_sha256. If either flag or hash is missing, stop before any Flow preparation." + "\n" +
        f"5. Record all six exact lines into narration_recordings/beat_01.wav through beat_06.wav before any generation submission. Compare every word to the approved script. If pronunciation, delivery, timing or file is wrong, stop with zero Flow credits spent." + "\n" +
        f"6. Prepare all {len(scenes)} scene jobs from their exact prompt files. Use the same project and visual bible. If the discovered MCP tools support verified reference-image binding, use a clean frame from Scene 1 as a reference for later scenes and confirm the binding; otherwise rely on the written visual bible and report that references were not bound." + "\n" +
        f"7. Before any submission, inspect the displayed credit cost for every prepared scene and show the owner the model, duration, resolution, output count, per-scene cost and total batch cost. Do not submit until the owner explicitly approves that exact {len(scenes)}-scene batch and total. A previous general request to build the pipeline is not credit-spend approval." + "\n" +
        f"8. After approval only, submit the {len(scenes)} prepared jobs. Record each job ID. Poll or resume existing jobs; if a state is ambiguous, inspect it before considering a retry. Never duplicate a submission just because polling timed out." + "\n" +
        f"9. Download all {len(scenes)} finished videos into flow_clips/scene_01.mp4 through scene_{len(scenes):02d}.mp4. Verify every download is complete and belongs to the expected scene. Do not substitute still images or missing scenes." + "\n" +
        f"10. Run \"{sys.executable}\" \"{ROOT / 'scripts' / 'flow_mcp_pipeline.py'}\" validate-clips --run-dir \"{run_dir.resolve()}\". Stop if validation fails; do not rename, replace or reuse another run's clips." + "\n" +
        f"11. Run \"{sys.executable}\" \"{ROOT / 'scripts' / 'flow_mcp_pipeline.py'}\" finalize --run-dir \"{run_dir.resolve()}\" --narration-dir \"{(run_dir / 'narration_recordings').resolve()}\". It validates and hashes the six audio files, writes narration_manifest.json and a pending narration_approval.json, then stops. Listen to every exact recording and compare all words, pronunciation and delivery to the approved script. Complete narration_approval.json only after that review, then rerun the same finalize command. The render path rejects missing/stale approvals and has no TTS fallback. Inspect flow_finalize_report.json, narration_manifest.json, quality_report.json, upscale_report.json, publish.txt and qa_frames/. Compare each 720p derivative to its untouched 360p source; a resize_only fallback changes dimensions but does not restore detail. ASR/visual QA outage remains pending for human checks. Report every passed, pending and failed check. Never publish to Facebook or Instagram." + "\n" +
        "" + "\n" +
        "If the UI, model, account, credits or tool schema differs from expectation, stop safely and report the mismatch. Do not guess UI indexes or invent success." + "\n",
        encoding="utf-8",
    )
    print(f"FLOW_PROMPTS_EXPORTED={len(scenes)}")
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
    if not 2.5 <= duration <= 12.0:
        raise RuntimeError(f"{path.name} duration {duration:.2f}s is outside the accepted 2.5–12.0s range.")
    if path.stat().st_size < 100_000:
        raise RuntimeError(f"{path.name} is too small to be a valid generated scene.")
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
    """Require six decodable owner-supplied audio files and bind each hash to its script line."""
    resolved_run_dir = run_dir.resolve()
    allowed_extensions = (".wav", ".m4a", ".mp3", ".aac", ".flac", ".ogg")
    expected_stems = {f"beat_{index:02d}" for index in range(1, expected_count + 1)}
    supplied_audio = [
        path for path in narration_dir.iterdir()
        if path.is_file() and path.stem.startswith("beat_") and path.suffix.lower() in allowed_extensions
    ]
    unexpected = sorted(path.name for path in supplied_audio if path.stem not in expected_stems)
    if unexpected:
        raise RuntimeError("Pre-render narration gate blocked: unexpected beat audio files: " + ", ".join(unexpected))

    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is not on PATH; narration file validation cannot run.")
    records: list[dict[str, Any]] = []
    beats = concept["beats"]
    for index in range(1, expected_count + 1):
        stem = f"beat_{index:02d}"
        matches = [path for path in supplied_audio if path.stem == stem]
        if len(matches) != 1 or matches[0].stat().st_size < 2_000:
            raise RuntimeError(
                f"Pre-render narration gate blocked: expected exactly one non-empty {stem} recording; found {len(matches)}."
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
        if len(audio_streams) != 1 or video_streams or not 0.4 <= duration <= 12.0:
            raise RuntimeError(
                f"Narration gate blocked for {audio_path.name}: require one audio-only stream, "
                f"0.4–12 seconds; found audio={len(audio_streams)}, video={len(video_streams)}, duration={duration:.3f}s."
            )
        beat = beats[index - 1]
        line = str(beat.get("voiceover", "")).strip()
        records.append({
            "scene_index": index,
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
        "schema_version": 1,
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
        "recordings": records,
        "full_decode_required": True,
        "transcript_and_human_listening_status": "pending_after_render",
        "validated_at_ist": datetime.now(TZ).isoformat(timespec="seconds"),
    }


def narration_approval_template(validation_manifest: dict[str, Any]) -> dict[str, Any]:
    recordings = validation_manifest.get("recordings", [])
    return {
        "schema_version": 1,
        "reel_id": validation_manifest.get("reel_id"),
        "run_id": validation_manifest.get("run_id"),
        "script_sha256": validation_manifest.get("script_sha256"),
        "recording_sha256_by_scene": {
            f"beat_{int(row['scene_index']):02d}": row["audio_sha256"] for row in recordings
        },
        "owner_listened_to_all_recordings": False,
        "all_words_and_delivery_match_approved_script": False,
        "approved": False,
        "approved_at_ist": None,
        "instructions": (
            "After listening to all six original recordings, set the three approval fields to true and "
            "approved_at_ist to the current ISO 8601 time with +05:30 offset. Do not approve if any word, "
            "pronunciation, beep, dropout, silence, clipped ending or voice direction is wrong. "
            "The scene hashes bind approval to these exact files."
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
            "Pre-render narration gate blocked: owner has not approved the exact six recordings. "
            f"Listen to all files and complete {approval_path.name}."
        )
    if approval.get("reel_id") != expected["reel_id"] or approval.get("run_id") != expected["run_id"]:
        raise RuntimeError("Pre-render narration gate blocked: recording approval belongs to a different Reel or run.")
    if approval.get("script_sha256") != expected["script_sha256"]:
        raise RuntimeError("Pre-render narration gate blocked: recording approval is bound to a different script.")
    if approval.get("recording_sha256_by_scene") != expected["recording_sha256_by_scene"]:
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
        "scope": "all six exact audio hashes listened to and checked against the approved script",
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
    if isinstance(concept, dict):
        beats = concept.get("beats")
        if not isinstance(beats, list) or len(beats) != count:
            raise RuntimeError(
                f"Manifest scene count ({count}) does not match its story beats "
                f"({len(beats) if isinstance(beats, list) else 'invalid'})."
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
        raise RuntimeError("Flow rendering requires verified owner approval of all six human narration files.")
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
    if not isinstance(concept, dict) or not isinstance(concept.get("beats"), list):
        raise RuntimeError("Pre-render approval gate blocked: run manifest has no valid story concept.")
    expected_count = int(manifest.get("expected_scene_count", 0))
    required_beat_count = int(brand.get("factory_delivery_standard", {}).get("reels", {}).get("beat_count", 6))
    if expected_count != required_beat_count or len(concept["beats"]) != expected_count:
        raise RuntimeError(
            f"Pre-render approval gate blocked: exactly {required_beat_count} approved beats are required; "
            f"manifest expects {expected_count} and contains {len(concept['beats'])}."
        )
    if manifest.get("run_id") and manifest["run_id"] != run_dir.name:
        raise RuntimeError("Pre-render approval gate blocked: run folder does not match its flow manifest.")
    approval_record = verify_finalize_approval(manifest, concept)
    if narration_dir is None:
        raise RuntimeError("Pre-render narration gate blocked: pass the six owner-recorded files with --narration-dir. TTS is disabled for Flow finalization.")
    resolved_run_dir = run_dir.resolve()
    resolved_narration_dir = narration_dir.resolve()
    try:
        resolved_narration_dir.relative_to(resolved_run_dir)
    except ValueError as exc:
        raise RuntimeError("--narration-dir must stay inside this Reel's output folder.") from exc
    if not resolved_narration_dir.is_dir():
        raise RuntimeError(f"Pre-render narration gate blocked: owner narration directory does not exist: {resolved_narration_dir}")
    narration_validation_manifest = build_narration_validation_manifest(
        run_dir, resolved_narration_dir, manifest, concept, approval_record, expected_count,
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
            clips_dir, ai_dir, reel_dir, len(concept["beats"]), upscale_policy,
        )
    else:
        output_resolution = generation_resolution
        for index in range(1, len(concept["beats"]) + 1):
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

