#!/usr/bin/env python3
"""Read-only Creator Factory preflight and local run status.

This command never calls a provider, opens a browser, submits a job, or changes
owner approvals. It reports blockers from the source manifest as blockers.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from .story_structure import canonical_script_text, resolve_story_structure
except ImportError:  # pragma: no cover - direct CLI execution
    from story_structure import canonical_script_text, resolve_story_structure

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "data" / "flow_story_manifest.json"
BRAND_PATH = ROOT / "data" / "creator_brand.json"
OUTPUT_ROOT = ROOT / "output" / "google_flow"
DIMENSIONS = (
    "hook_clarity", "specificity", "human_specificity", "emotional_resonance",
    "story_progression", "causal_coherence", "payoff", "readability",
    "spoken_hindi_naturalness", "narration_point_of_view_fit", "originality",
    "creative_contribution_beyond_stock", "visual_match", "photoreal_prompt_quality",
    "motion_feasibility", "continuity_coherence", "voiceover_rhythm", "caption_quality",
    "share_value", "platform_safety",
)
REQUIRED_PACKAGE_FIELDS = (
    "title", "pillar", "theme", "hook", "caption", "hashtags", "cover_text",
    "visual_bible", "share_reason", "narrative_engine", "emotional_aftertaste",
    "human_detail", "character_contradiction", "cost_of_choice",
)


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _select_reel(state: dict[str, Any], reel_id: str | None) -> dict[str, Any]:
    reels = state.get("reels")
    if not isinstance(reels, list) or not reels:
        raise ValueError("Manifest has no Reel entries.")
    rows = [r for r in reels if isinstance(r, dict)]
    if reel_id:
        rows = [r for r in rows if r.get("reel_id") == reel_id]
    else:
        rows = [r for r in rows if r.get("delivery_status") != "delivered"]
    if len(rows) != 1:
        raise ValueError(f"Expected one selected undelivered Reel; found {len(rows)}. Pass --reel-id.")
    return rows[0]


def validate_source(reel_id: str | None = None) -> dict[str, Any]:
    """Check story shape and production gates without editing source files."""
    state = _read_json(MANIFEST_PATH)
    reel = _select_reel(state, reel_id)
    concept = reel.get("concept")
    if not isinstance(concept, dict):
        raise ValueError("Selected Reel has no concept object.")
    narration, scenes = resolve_story_structure(concept)
    blockers: list[str] = []
    warnings: list[str] = []

    missing = [field for field in REQUIRED_PACKAGE_FIELDS if not concept.get(field)]
    if missing:
        blockers.append("Missing package fields: " + ", ".join(missing))
    if str(concept.get("hook", "")).strip() != str(narration[0].get("screen_text", "")).strip():
        blockers.append("Opening hook does not exactly match the first complete subtitle.")

    brand = _read_json(BRAND_PATH)
    policy = brand.get("factory_delivery_standard", {}).get("editorial_review", {})
    minimum_average = float(policy.get("minimum_average_score", 4.5))
    minimum_dimension = float(policy.get("minimum_dimension_score", 4.0))
    minimum_safety = float(policy.get("minimum_platform_safety_score", 4.5))
    review = concept.get("editorial_review", {})
    scores = review.get("scores", {}) if isinstance(review, dict) else {}
    missing_scores = [name for name in DIMENSIONS if not isinstance(scores.get(name), (int, float))]
    if missing_scores:
        blockers.append("Editorial scorecard is incomplete: " + ", ".join(missing_scores))
        average = None
        minimum = None
    else:
        values = [float(scores[name]) for name in DIMENSIONS]
        average = round(sum(values) / len(values), 2)
        minimum = round(min(values), 2)
        if any(value < minimum_dimension or value > 5.0 for value in values):
            blockers.append(f"Every editorial dimension must score {minimum_dimension:.1f}–5.0.")
        if average < minimum_average:
            blockers.append(f"Editorial average {average:.2f} is below {minimum_average:.2f}.")
        if float(scores["platform_safety"]) < minimum_safety:
            blockers.append(f"Platform safety {float(scores['platform_safety']):.2f} is below {minimum_safety:.2f}.")
        if review.get("approved") is not True:
            blockers.append("Editorial review is not approved.")

    script_hash = _sha256_text(canonical_script_text(narration))
    owner = concept.get("owner_approval", {})
    if not isinstance(owner, dict):
        owner = {}
    if owner.get("script_approved") is not True:
        blockers.append("Owner script approval is pending.")
    if owner.get("voice_audition_approved") is not True:
        blockers.append("Owner voice-audition approval is pending.")
    if owner.get("script_sha256") != script_hash or owner.get("voice_script_sha256") != script_hash:
        blockers.append("Script/voice approval hashes are missing or stale.")
    if not str(owner.get("approved_at_ist", "")).strip():
        blockers.append("Owner approval timestamp is missing.")

    visual = brand.get("visual_identity", {})
    locked_ratio = str(visual.get("aspect_ratio", "9:16"))
    locked_resolution = str(visual.get("output_resolution", "360p")).lower()
    if locked_ratio != "9:16" or locked_resolution != "360p":
        blockers.append("Brand Flow generation lock must remain vertical 9:16 at 360p.")

    if not concept.get("audio_provenance"):
        warnings.append("Audio provenance is not recorded yet; lock it before release.")
    if not reel.get("planned_publish_at") and not concept.get("planned_publish_at"):
        warnings.append("No posting experiment time is set; do not invent one in the publish handoff.")

    return {
        "status": "BLOCKED" if blockers else "READY_FOR_ZERO_CREDIT_PREPARATION",
        "reel_id": reel.get("reel_id"),
        "title": concept.get("title"),
        "narration_segment_count": len(narration),
        "visual_scene_count": len(scenes),
        "script_sha256": script_hash,
        "editorial_average": average,
        "editorial_minimum_dimension": minimum,
        "platform_safety": scores.get("platform_safety"),
        "blockers": blockers,
        "warnings": warnings,
        "side_effects": "none",
    }


def _version(command: str, args: list[str] | None = None) -> dict[str, Any]:
    path = shutil.which(command)
    if not path:
        return {"available": False}
    try:
        result = subprocess.run([path, *(args or ["--version"])], capture_output=True, text=True, timeout=8)
        text = (result.stdout or result.stderr).strip().splitlines()
        return {"available": result.returncode == 0, "version": text[0][:160] if text else "unknown"}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "error": type(exc).__name__}


def _config_sources(root: Path) -> list[tuple[str, Path]]:
    candidates: list[tuple[str, Path]] = []
    codex_home = os.environ.get("CODEX_HOME", "").strip()
    if codex_home:
        candidates.append(("codex_home", Path(codex_home).expanduser() / "config.toml"))
    user_home = os.environ.get("HOME", "").strip() or str(Path.home())
    candidates.append(("user", Path(user_home).expanduser() / ".codex" / "config.toml"))
    candidates.append(("repository", root / ".codex" / "config.toml"))

    unique: list[tuple[str, Path]] = []
    seen: set[str] = set()
    for label, path in candidates:
        try:
            identity = os.path.normcase(str(path.resolve()))
        except OSError:
            identity = os.path.normcase(str(path.absolute()))
        if identity not in seen:
            unique.append((label, path))
            seen.add(identity)
    return unique


def _command_tokens(value: str) -> list[str]:
    try:
        return [token.strip("\"'") for token in shlex.split(value, posix=False)]
    except ValueError:
        return [token.strip("\"'") for token in re.findall(r'"[^"\r\n]*"|[^\s]+', value)]


def _basename(command: str) -> str:
    return command.strip().replace("/", "\\").rsplit("\\", 1)[-1].casefold()


def _is_flow_package(token: str) -> bool:
    package = token.strip().strip("\"'").casefold()
    return package == "google-flow-browser-mcp" or package.startswith("google-flow-browser-mcp@")


def _supported_flow_launcher(server: dict[str, Any]) -> bool:
    command = server.get("command")
    args = server.get("args", [])
    if not isinstance(command, str) or not isinstance(args, list) or not all(isinstance(item, str) for item in args):
        return False

    command_name = _basename(command)
    normalized_args: list[str] = []
    for item in args:
        normalized_args.extend(_command_tokens(item) if any(char.isspace() for char in item) else [item.strip("\"'")])

    if command_name in {"npx", "npx.cmd"}:
        return any(_is_flow_package(token) for token in normalized_args)
    if command_name in {"cmd.exe", "cmd"}:
        try:
            c_index = next(index for index, token in enumerate(normalized_args) if token.casefold() == "/c")
        except StopIteration:
            return False
        launch = normalized_args[c_index + 1:]
        if not launch or _basename(launch[0]) not in {"npx", "npx.cmd"}:
            return False
        return any(_is_flow_package(token) for token in launch[1:])
    return False


def flow_mcp_config_report(root: Path | None = None) -> dict[str, Any]:
    """Inspect expected TOML sources without returning any configuration values."""
    source_reports: list[dict[str, Any]] = []
    for label, path in _config_sources(root or ROOT):
        row: dict[str, Any] = {
            "source": label,
            "file_present": path.is_file(),
            "toml_valid": None,
            "flow_mcp_entry_present": False,
            "supported_launcher": False,
            "status": "missing",
        }
        if row["file_present"]:
            try:
                with path.open("rb") as stream:
                    config = tomllib.load(stream)
            except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
                row.update({"toml_valid": False, "status": "invalid_toml"})
            else:
                row["toml_valid"] = True
                servers = config.get("mcp_servers")
                server = servers.get("flow_mcp") if isinstance(servers, dict) else None
                if not isinstance(server, dict):
                    row["status"] = "flow_mcp_entry_missing"
                else:
                    row["flow_mcp_entry_present"] = True
                    row["supported_launcher"] = _supported_flow_launcher(server)
                    row["status"] = "configured" if row["supported_launcher"] else "unsupported_launcher"
        source_reports.append(row)

    return {
        "config_file_present": any(row["file_present"] for row in source_reports),
        "flow_mcp_entry_present": any(row["flow_mcp_entry_present"] for row in source_reports),
        "flow_mcp_configured": any(row["status"] == "configured" for row in source_reports),
        "sources": source_reports,
        "live_server_health": "not_checked",
        "authenticated_session": "not_checked",
    }


def doctor_report() -> dict[str, Any]:
    flow_config = flow_mcp_config_report(ROOT)
    try:
        from zoneinfo import ZoneInfo
        ZoneInfo("Asia/Kolkata")
        timezone_available = True
    except Exception:
        timezone_available = False
    python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    node = _version("node", ["--version"])
    node_version = node.get("version", "")
    node_match = re.search(r"(?:v)?(\d+)\.(\d+)\.(\d+)", node_version)
    node_ready = bool(node_match and tuple(map(int, node_match.groups())) >= (22, 13, 0))
    program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    browser_candidates = [
        Path(program_files) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(program_files_x86) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(local_app_data) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(program_files) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        Path(program_files_x86) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
    ]
    browser_ready = any(path.is_file() for path in browser_candidates) or bool(shutil.which("chrome") or shutil.which("msedge"))
    font_dir = os.environ.get("BSK_FONT_DIR", "")
    windows_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    checks = {
        "python_3_11_plus": sys.version_info >= (3, 11),
        "timezone_data": timezone_available,
        "flow_mcp_config_present": flow_config["config_file_present"],
        "flow_mcp_server_entry_present": flow_config["flow_mcp_entry_present"],
        "flow_mcp_configured": flow_config["flow_mcp_configured"],
        "ffmpeg": _version("ffmpeg", ["-version"]),
        "ffprobe": _version("ffprobe", ["-version"]),
        "node": {"available": node_ready, "version": node_version or None, "minimum": "22.13.0"},
        "npx": _version("npx", ["--version"]),
        "yaml_dependency": importlib.util.find_spec("yaml") is not None,
        "pillow_dependency": importlib.util.find_spec("PIL") is not None,
        "requests_dependency": importlib.util.find_spec("requests") is not None,
        "browser_available": browser_ready,
        "font_directory_available": Path(font_dir).is_dir() if font_dir else windows_fonts.is_dir(),
    }
    blockers = []
    for key in ("python_3_11_plus", "timezone_data", "flow_mcp_configured"):
        if not checks[key]:
            blockers.append(key)
    for key in ("ffmpeg", "ffprobe", "node", "npx"):
        if not checks[key]["available"]:
            blockers.append(key)
    for key in ("yaml_dependency", "pillow_dependency", "requests_dependency", "browser_available", "font_directory_available"):
        if not checks[key]:
            blockers.append(key)
    return {
        "status": "READY" if not blockers else "NEEDS_SETUP",
        "checks": checks,
        "integrations": {
            "google_flow": flow_config,
            "descript": "no local connector; use the generated human-recording handoff; no AI edits or voice operations are invoked",
            "metricool": "no local connector/API credential verified; use validated read-only CSV import; no scheduling/publishing",
        },
        "blockers": blockers,
        "secret_values_printed": False,
        "paid_or_remote_operations": False,
    }


def status_report(run_dir: Path | None = None) -> dict[str, Any]:
    if run_dir is None:
        candidates = []
        if OUTPUT_ROOT.is_dir():
            for path in OUTPUT_ROOT.iterdir():
                if path.is_dir() and (path / "flow_manifest.json").is_file():
                    candidates.append(path)
        if not candidates:
            return {"status": "NO_PREPARED_RUN", "flow_queue": "not queried by local CLI", "local_run": None}
        run_dir = max(candidates, key=lambda path: path.stat().st_mtime)
    manifest = _read_json(run_dir / "flow_manifest.json")
    ledger_path = run_dir / "flow_job_ledger.json"
    ledger = _read_json(ledger_path) if ledger_path.is_file() else {"jobs": []}
    jobs = ledger.get("jobs", []) if isinstance(ledger.get("jobs"), list) else []
    submitted = [job for job in jobs if isinstance(job, dict) and job.get("job_id")]
    return {
        "status": ledger.get("status", "job_ledger_missing"),
        "run_dir": str(run_dir.resolve()),
        "reel_id": manifest.get("reel_id"),
        "expected_scenes": manifest.get("expected_scene_count"),
        "submitted_jobs_recorded": len(submitted),
        "jobs": jobs,
        "flow_queue": "not queried by local CLI; inspect via flow_status before any resume/retry",
        "local_run": ledger.get("status", "job_ledger_missing"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    validate = sub.add_parser("validate")
    validate.add_argument("--reel-id")
    status = sub.add_parser("status")
    status.add_argument("--run-dir", type=Path)
    args = parser.parse_args()
    try:
        report = doctor_report() if args.command == "doctor" else (
            validate_source(args.reel_id) if args.command == "validate" else status_report(args.run_dir)
        )
        # Keep the CLI pipe-safe on Windows consoles whose code page cannot encode Hindi.
        print(json.dumps(report, ensure_ascii=True, indent=2))
        if args.command == "doctor" and report["status"] != "READY":
            return 2
        if args.command == "validate" and report["status"] != "READY_FOR_ZERO_CREDIT_PREPARATION":
            return 2
        return 0
    except Exception as exc:
        print(json.dumps({"status": "INVALID", "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=True, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
