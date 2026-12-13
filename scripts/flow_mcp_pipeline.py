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
        raise RuntimeError("pending_gpu_job.json contains no Reel entries.")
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
    for index, beat in enumerate(concept["beats"], 1):
        if not isinstance(beat, dict):
            raise RuntimeError(f"Scene {index} must be a JSON object.")
        prompt = str(beat.get("video_prompt", "")).strip()
        voiceover = str(beat.get("voiceover", "")).strip()
        if len(prompt) < 45:
            raise RuntimeError(f"Scene {index} is missing a sufficiently detailed video_prompt.")
        if not voiceover:
            raise RuntimeError(f"Scene {index} is missing Hindi voiceover text.")
    return reel


def compose_scene_prompt(concept: dict[str, Any], beat: dict[str, Any], index: int) -> str:
    visual_bible = str(concept.get("visual_bible", "")).strip()
    base_prompt = str(beat.get("video_prompt", "")).strip()
    return "\n\n".join(part for part in (
        "BINA SHOR KE — GOOGLE FLOW SCENE GENERATION",
        f"STORY: {concept.get('title', 'Untitled')}",
        f"SCENE: {index} of {len(concept['beats'])}",
        "GLOBAL VISUAL BIBLE (keep identical across all scenes): " + visual_bible if visual_bible else "",
        "SCENE ACTION (preserve this beat exactly; do not invent new plot events): " + base_prompt,
        (
            "OUTPUT: one continuous, genuinely animated vertical 9:16 video shot; expressive 3D character acting; "
            "natural body and hand motion; deliberate camera movement; consistent character faces, age, clothing, "
            "props and home layout; warm cinematic domestic lighting; clean composition. "
            "No titles, subtitles, text, logos, watermarks, UI, montage, slideshow, parallax-only motion or static still. "
            "No spoken dialogue or added music; BSK post-production will add the approved Hindi narration and sound mix."
        ),
    ) if part)


def export_prompts(story_manifest_path: Path, reel_id: str | None, output_root: Path) -> Path:
    state = read_json(story_manifest_path)
    reel = choose_reel(state, reel_id)
    concept = reel["concept"]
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
        "source_job_id": state.get("job_id"),
        "source_state": state.get("status"),
        "reel_id": resolved_id,
        "run_id": run_dir.name,
        "title": concept.get("title", reel.get("title", "")),
        "planned_publish_at": reel.get("planned_publish_at") or concept.get("planned_publish_at"),
        "aspect_ratio": "9:16",
        "expected_scene_count": len(scenes),
        "recommended_scene_seconds": 8,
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
        "Generate each scene using its matching prompt file. Inspect controls first; prepare, check displayed cost, "
        "then obtain one explicit owner approval for the itemized six-scene batch before submitting. "
        "Download each completed video to flow_clips/scene_XX.mp4. Do not commit this output folder. "
        "After every scene is downloaded, the local agent automatically validates the clips and runs finalization.\n",
        encoding="utf-8",
    )
    (run_dir / "FLOW_MCP_TASK.md").write_text(
        "# BINA SHOR KE — execute this local Google Flow MCP job" + "\n" +
        "" + "\n" +
        "Work only in the local, trusted desktop session with the configured google_flow MCP server. Never use GitHub Actions or a hosted runner to impersonate the owner's browser." + "\n" +
        "" + "\n" +
        f"1. Read flow_manifest.json and every prompt under prompts/. Confirm {len(scenes)} scenes and the required 9:16 vertical output." + "\n" +
        "2. Call the MCP health check and inspect the available tools. If login is required, start the visible-browser login flow and stop while the owner signs in. Never ask for or handle passwords, OTPs or cookies." + "\n" +
        "3. Create or open one Flow project for this Reel. Inspect the current Flow UI and choose a model that is actually available today; do not hard-code retired model names. Keep the visual style expressive, genuinely animated 3D with consistent adult characters, faces, clothing, props and home layout." + "\n" +
        f"4. Prepare all {len(scenes)} scene jobs from their exact prompt files. Use the same project and visual bible. If the discovered MCP tools support verified reference-image binding, use a clean frame from Scene 1 as a reference for later scenes and confirm the binding; otherwise rely on the written visual bible and report that references were not bound." + "\n" +
        f"5. Before any submission, inspect the displayed credit cost for every prepared scene and show the owner the model, duration, resolution, per-scene cost and total batch cost. Do not submit until the owner explicitly approves that exact {len(scenes)}-scene batch and total. A previous general request to build the pipeline is not credit-spend approval." + "\n" +
        f"6. After approval only, submit the {len(scenes)} prepared jobs. Record each job ID. Poll or resume existing jobs; if a state is ambiguous, inspect it before considering a retry. Never duplicate a submission just because polling timed out." + "\n" +
        f"7. Download all {len(scenes)} finished videos into flow_clips/scene_01.mp4 through scene_{len(scenes):02d}.mp4. Verify every download is complete and belongs to the expected scene. Do not substitute still images or missing scenes." + "\n" +
        f"8. After all scenes are downloaded, run \"{sys.executable}\" \"{ROOT / 'scripts' / 'flow_mcp_pipeline.py'}\" validate-clips --run-dir \"{run_dir.resolve()}\". Stop if validation fails; do not rename, replace or reuse another run's clips." + "\n" +
        f"9. If clip validation passes, run \"{sys.executable}\" \"{ROOT / 'scripts' / 'flow_mcp_pipeline.py'}\" finalize --run-dir \"{run_dir.resolve()}\". This uses local CPU Hindi TTS and performs post-production, technical QA, motion QA and the private review-kit build. Do not invoke paid APIs." + "\n" +
        "10. Inspect flow_finalize_report.json, quality_report.json, publish.txt and qa_frames/. Report every passed, pending and failed check honestly. Stop with the private review kit path; Never publish to Facebook or Instagram." + "\n" +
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
        [ffprobe, "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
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


def render_flow_reel(producer_module: Any, concept: dict[str, Any], reel_dir: Path) -> dict[str, Any]:
    """Render Flow clips with local CPU TTS and strict AI-video mode, restoring env afterwards."""
    previous_tts = os.environ.get("BSK_TTS_PROVIDER")
    previous_ai = os.environ.get("REQUIRE_AI_VIDEO")
    os.environ["BSK_TTS_PROVIDER"] = "local"
    os.environ["REQUIRE_AI_VIDEO"] = "1"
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


def finalize(run_dir: Path, send_telegram: bool = False, font_dir: str | None = None) -> Path:
    manifest = read_json(run_dir / "flow_manifest.json")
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

    concept = manifest.get("concept")
    if not isinstance(concept, dict) or not isinstance(concept.get("beats"), list):
        raise RuntimeError("Manifest has no valid story concept.")
    if len(concept["beats"]) != int(manifest["expected_scene_count"]):
        raise RuntimeError("Story beat count does not match the validated Flow scene count.")
    if manifest.get("run_id") and manifest["run_id"] != run_dir.name:
        raise RuntimeError("Refusing to finalize clips from a different run folder.")
    concept["video_generation_provider"] = "Google Flow (owner account / subscription credits)"
    reel_dir = run_dir.resolve()
    ai_dir = reel_dir / "ai_clips"
    ai_dir.mkdir(parents=True, exist_ok=True)
    clips_dir = run_dir / str(manifest.get("clips_directory", "flow_clips"))
    for index in range(1, len(concept["beats"]) + 1):
        source = clips_dir / f"scene_{index:02d}.mp4"
        target = ai_dir / f"scene_{index:02d}.mp4"
        shutil.copy2(source, target)

    build = render_flow_reel(producer, concept, reel_dir)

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
    quality["manual_review_required"] = manual_review + [
        "Watch the complete Reel once on a phone before publishing.",
        "Confirm every recurring character’s identity, scene continuity, subtitles, branding and final music/audio mix.",
    ]
    quality["status"] = "READY_FOR_OWNER_REVIEW_NOT_PUBLISHED"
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
        "status": "ready_for_owner_review_not_published",
        "provider": "google_flow_browser_mcp",
        "reel_id": manifest["reel_id"],
        "title": concept.get("title", ""),
        "video_file": str(build["video_path"]),
        "cover_file": str(build["cover_path"]),
        "publish_kit": str(reel_dir / "publish.txt"),
        "quality_report": str(reel_dir / "quality_report.json"),
        "visual_qa": visual,
        "technical": build["technical"],
        "manual_review_required": manual_review + [
            "Watch the complete Reel once on a phone before publishing.",
            "Confirm all four recurring characters, scene continuity, subtitles, branding and final music/audio mix.",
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
    finish.add_argument("--telegram", action="store_true", help="Explicitly send the reviewed kit to the pinned private Telegram chat.")
    finish.add_argument("--font-dir")
    args = parser.parse_args()
    try:
        if args.command == "export-prompts":
            export_prompts(args.pending, args.reel_id, args.output_root)
        elif args.command == "validate-clips":
            validate_clips(args.run_dir)
        else:
            finalize(args.run_dir, send_telegram=args.telegram, font_dir=args.font_dir)
        return 0
    except Exception as exc:
        print(f"FLOW_PIPELINE_STOPPED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
