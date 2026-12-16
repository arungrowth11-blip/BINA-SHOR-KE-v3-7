#!/usr/bin/env python3
"""Validate owner-recorded Flow cost approval and persist non-retriable job receipts.

This is a local ledger only. It never submits, polls, retries, downloads or edits
Google Flow jobs. Use the connected Flow MCP status tools for remote state.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any


def _read(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def _write_atomic(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as stream:
            temp_name = stream.name
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)


def _refresh_ledger_status(ledger: dict[str, Any]) -> None:
    jobs = ledger.get("jobs", [])
    statuses = [str(row.get("status", "")) for row in jobs if isinstance(row, dict)]
    if any(status in {"submission_uncertain", "unknown"} for status in statuses):
        ledger["status"] = "submission_uncertain"
    elif jobs and all(status == "complete" for status in statuses):
        ledger["status"] = "all_complete"
    elif any(status in {"failed", "cancelled"} for status in statuses):
        ledger["status"] = "terminal_failure_no_retry"
    else:
        ledger["status"] = "in_progress"


def _canonical_fingerprint(manifest: dict[str, Any], approval: dict[str, Any]) -> str:
    jobs = approval.get("jobs")
    if not isinstance(jobs, list):
        raise ValueError("Cost approval template has no jobs list.")
    canonical_jobs = []
    for job in sorted(jobs, key=lambda item: str(item.get("scene_id", ""))):
        canonical_jobs.append({key: job.get(key) for key in (
            "scene_id", "prompt_sha256", "model", "aspect_ratio", "duration_seconds",
            "resolution", "output_count", "displayed_credit_cost",
        )})
    payload = {
        "reel_id": manifest.get("reel_id"),
        "run_id": manifest.get("run_id"),
        "script_sha256": manifest.get("script_sha256"),
        "jobs": canonical_jobs,
        "total_displayed_credit_cost": approval.get("total_displayed_credit_cost"),
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def initialize_tracking(run_dir: Path, manifest: dict[str, Any]) -> None:
    scenes = manifest.get("visual_scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Cannot initialize Flow tracking without visual scenes.")
    jobs = []
    cost_jobs = []
    for scene in scenes:
        scene_id = str(scene.get("scene_id", "")).strip()
        if not scene_id:
            raise ValueError("A visual scene has no stable scene_id.")
        prompt_hash = hashlib.sha256(str(scene.get("prompt", "")).encode("utf-8")).hexdigest()
        jobs.append({"scene_id": scene_id, "status": "not_submitted", "job_id": None, "last_remote_status": None, "status_source": None})
        cost_jobs.append({
            "scene_id": scene_id,
            "prompt_sha256": prompt_hash,
            "model": None,
            "aspect_ratio": "9:16",
            "duration_seconds": None,
            "resolution": "360p",
            "output_count": 1,
            "displayed_credit_cost": None,
        })
    ledger = {
        "schema_version": 1,
        "reel_id": manifest.get("reel_id"),
        "run_id": manifest.get("run_id"),
        "status": "not_submitted",
        "jobs": jobs,
        "duplicate_submission_policy": "one job ID per scene; no automatic retry; inspect uncertain jobs before any new owner decision",
    }
    approval = {
        "schema_version": 1,
        "reel_id": manifest.get("reel_id"),
        "run_id": manifest.get("run_id"),
        "script_sha256": manifest.get("script_sha256"),
        "verified_from_visible_ui": False,
        "owner_approved": False,
        "approved_at_ist": None,
        "jobs": cost_jobs,
        "total_displayed_credit_cost": None,
        "batch_fingerprint_sha256": None,
        "instructions": "After a visible UI inspection, enter exact selected model, duration and displayed cost per scene. Keep 9:16, 360p and x1. Review the complete itemized total; only then set verified_from_visible_ui and owner_approved true, approved_at_ist, and the fingerprint printed by the fingerprint command. Any content or setting change requires a new run and new approval.",
    }
    _write_atomic(run_dir / "flow_job_ledger.json", ledger)
    _write_atomic(run_dir / "flow_cost_approval.json", approval)


def _load_pair(run_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = _read(run_dir / "flow_manifest.json")
    approval = _read(run_dir / "flow_cost_approval.json")
    scene_rows = manifest.get("visual_scenes")
    approval_jobs = approval.get("jobs")
    if not isinstance(scene_rows, list) or not isinstance(approval_jobs, list):
        raise ValueError("Run is missing scene rows or itemized cost approval jobs.")
    expected = {str(row.get("scene_id")): hashlib.sha256(str(row.get("prompt", "")).encode("utf-8")).hexdigest() for row in scene_rows}
    actual = {str(row.get("scene_id")): row.get("prompt_sha256") for row in approval_jobs if isinstance(row, dict)}
    if len(actual) != len(approval_jobs) or actual != expected:
        raise ValueError("Itemized cost approval scene IDs or prompt hashes do not match this exact run.")
    if approval.get("reel_id") != manifest.get("reel_id") or approval.get("run_id") != manifest.get("run_id"):
        raise ValueError("Cost approval belongs to a different Reel or run.")
    if approval.get("script_sha256") != manifest.get("script_sha256"):
        raise ValueError("Cost approval script hash is stale.")
    return manifest, approval


def validate_approval(run_dir: Path, *, require_owner: bool = True) -> dict[str, Any]:
    manifest, approval = _load_pair(run_dir)
    jobs = approval["jobs"]
    total = 0
    for row in jobs:
        if not isinstance(row, dict) or not str(row.get("model", "")).strip():
            raise ValueError("Every scene needs the exact model name/ID shown in the live UI.")
        if row.get("aspect_ratio") != "9:16" or row.get("resolution") != "360p" or row.get("output_count") != 1:
            raise ValueError("Batch settings must be vertical 9:16, brand-locked 360p, exactly x1 per scene.")
        duration = row.get("duration_seconds")
        cost = row.get("displayed_credit_cost")
        if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration <= 0:
            raise ValueError("Every scene needs a duration confirmed in the visible UI.")
        if not isinstance(cost, int) or isinstance(cost, bool) or cost < 0:
            raise ValueError("Every scene needs its exact integer credit estimate from the visible UI.")
        total += cost
    if approval.get("total_displayed_credit_cost") != total:
        raise ValueError(f"Batch total is missing or incorrect; itemized Flow UI costs sum to {total} credits.")
    if approval.get("verified_from_visible_ui") is not True:
        raise ValueError("Exact model, duration, resolution and costs are not marked verified from the visible Flow UI.")
    fingerprint = _canonical_fingerprint(manifest, approval)
    if approval.get("batch_fingerprint_sha256") != fingerprint:
        raise ValueError("Batch approval fingerprint is missing or stale. Print the current fingerprint after entering all settings/costs.")
    if require_owner:
        if approval.get("owner_approved") is not True:
            raise ValueError("Owner approval for this exact itemized batch is pending.")
        stamp = str(approval.get("approved_at_ist", "")).strip()
        try:
            parsed = datetime.fromisoformat(stamp)
        except ValueError as exc:
            raise ValueError("Owner batch approval needs an ISO timestamp with the Asia/Kolkata offset.") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 19800:
            raise ValueError("Owner batch approval timestamp must include the Asia/Kolkata +05:30 offset.")
    return {"reel_id": manifest.get("reel_id"), "run_id": manifest.get("run_id"), "scene_count": len(jobs), "total_displayed_credit_cost": total, "batch_fingerprint_sha256": fingerprint, "owner_approved": approval.get("owner_approved") is True}


def print_fingerprint(run_dir: Path) -> str:
    manifest, approval = _load_pair(run_dir)
    return _canonical_fingerprint(manifest, approval)


def _ledger(run_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest, approval = _load_pair(run_dir)
    validate_approval(run_dir, require_owner=True)
    ledger = _read(run_dir / "flow_job_ledger.json")
    if ledger.get("run_id") != manifest.get("run_id") or ledger.get("reel_id") != manifest.get("reel_id"):
        raise ValueError("Job ledger belongs to a different Flow run.")
    scenes = manifest.get("visual_scenes", [])
    expected_ids = [str(scene.get("scene_id", "")) for scene in scenes if isinstance(scene, dict)]
    rows = ledger.get("jobs")
    if not isinstance(rows, list):
        raise ValueError("Job ledger is missing its per-scene jobs list.")
    actual_ids = [str(row.get("scene_id", "")) for row in rows if isinstance(row, dict)]
    if len(actual_ids) != len(rows) or len(actual_ids) != len(set(actual_ids)) or set(actual_ids) != set(expected_ids):
        raise ValueError("Job ledger scene IDs do not exactly match the approved Flow run.")
    seen_job_ids: set[str] = set()
    allowed_status = {"not_submitted", "submission_uncertain", "queued", "running", "complete", "failed", "cancelled", "unknown"}
    for row in rows:
        status = row.get("status")
        job_id = row.get("job_id")
        if status not in allowed_status:
            raise ValueError(f"Invalid recorded remote job status for {row.get('scene_id')}: {status}")
        if status in {"not_submitted", "submission_uncertain"} and job_id:
            raise ValueError("Unsubmitted/uncertain job entries must not claim a confirmed remote ID.")
        if status not in {"not_submitted", "submission_uncertain"} and not job_id:
            raise ValueError("A recorded remote job status requires its exact remote job ID.")
        if job_id and job_id in seen_job_ids:
            raise ValueError("A remote job ID is duplicated across scenes in the ledger.")
        if job_id:
            seen_job_ids.add(str(job_id))
    return ledger, approval


def mark_uncertain(run_dir: Path, scene_id: str) -> dict[str, Any]:
    ledger, _ = _ledger(run_dir)
    rows = [row for row in ledger.get("jobs", []) if row.get("scene_id") == scene_id]
    if len(rows) != 1:
        raise ValueError(f"Unknown or ambiguous scene_id: {scene_id}")
    row = rows[0]
    if row.get("status") != "not_submitted" or row.get("job_id"):
        raise ValueError("This scene already has a submission record. Never mark or resubmit it as a new job.")
    row["status"] = "submission_uncertain"
    row["status_source"] = "operator_marked_uncertain_after_flow_error"
    ledger["status"] = "submission_uncertain"
    _write_atomic(run_dir / "flow_job_ledger.json", ledger)
    return ledger


def record_job(run_dir: Path, scene_id: str, job_id: str, remote_status: str) -> dict[str, Any]:
    ledger, _ = _ledger(run_dir)
    job_id = job_id.strip()
    remote_status = remote_status.strip().lower()
    allowed = {"queued", "running", "complete", "failed", "cancelled", "unknown"}
    if not job_id or not all(ch.isalnum() or ch in "-_" for ch in job_id):
        raise ValueError("Provide the exact non-empty job ID returned by Flow.")
    if remote_status not in allowed:
        raise ValueError("Status must be queued, running, complete, failed, cancelled, or unknown.")
    rows = [row for row in ledger.get("jobs", []) if row.get("scene_id") == scene_id]
    if len(rows) != 1:
        raise ValueError(f"Unknown or ambiguous scene_id: {scene_id}")
    row = rows[0]
    if row.get("status") == "submission_uncertain":
        raise ValueError("Submission is uncertain. Inspect flow_status and resolve that exact existing job ID; do not record a new submission.")
    duplicate = [other for other in ledger.get("jobs", []) if other.get("job_id") == job_id and other is not row]
    if duplicate:
        raise ValueError("This remote job ID is already bound to another scene.")
    current_id = row.get("job_id")
    current_status = row.get("status")
    if current_id and current_id != job_id:
        raise ValueError("A job ID is already bound to this scene. Replacement/retry is prohibited by this ledger.")
    terminal = {"complete", "failed", "cancelled"}
    if current_status in terminal and remote_status != current_status:
        raise ValueError(f"Remote status {current_status} is terminal; do not overwrite it.")
    row["job_id"] = job_id
    row["status"] = remote_status
    row["last_remote_status"] = remote_status
    row["status_source"] = "owner_checked_flow_mcp"
    _refresh_ledger_status(ledger)
    _write_atomic(run_dir / "flow_job_ledger.json", ledger)
    return ledger


def resolve_uncertain(run_dir: Path, scene_id: str, existing_job_id: str, remote_status: str) -> dict[str, Any]:
    ledger, _ = _ledger(run_dir)
    rows = [row for row in ledger.get("jobs", []) if row.get("scene_id") == scene_id]
    if len(rows) != 1 or rows[0].get("status") != "submission_uncertain":
        raise ValueError("No unresolved uncertain submission is recorded for this scene.")
    existing_job_id = existing_job_id.strip()
    remote_status = remote_status.strip().lower()
    allowed = {"queued", "running", "complete", "failed", "cancelled", "unknown"}
    if not existing_job_id or not all(ch.isalnum() or ch in "-_" for ch in existing_job_id):
        raise ValueError("Provide the exact existing job ID observed in the Flow queue.")
    if remote_status not in allowed:
        raise ValueError("Status must be queued, running, complete, failed, cancelled, or unknown.")
    if any(row.get("job_id") == existing_job_id for row in ledger.get("jobs", [])):
        raise ValueError("This job ID is already bound in the ledger; do not assign it twice.")
    rows[0]["job_id"] = existing_job_id
    rows[0]["status"] = remote_status
    rows[0]["last_remote_status"] = remote_status
    rows[0]["status_source"] = "owner_checked_flow_mcp"
    _refresh_ledger_status(ledger)
    _write_atomic(run_dir / "flow_job_ledger.json", ledger)
    return ledger


def verify_complete_jobs(run_dir: Path) -> dict[str, Any]:
    ledger, approval = _ledger(run_dir)
    jobs = ledger.get("jobs", [])
    if not jobs or any(
        not row.get("job_id") or row.get("status") != "complete" or row.get("status_source") != "owner_checked_flow_mcp"
        for row in jobs
    ):
        pending = [
            row.get("scene_id") for row in jobs
            if not row.get("job_id") or row.get("status") != "complete" or row.get("status_source") != "owner_checked_flow_mcp"
        ]
        raise ValueError("Finalization blocked: every approved scene needs its recorded completed Flow job. Pending: " + ", ".join(map(str, pending)))
    return {
        "status": "all_jobs_complete",
        "scene_count": len(jobs),
        "total_displayed_credit_cost": approval.get("total_displayed_credit_cost"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("fingerprint", "validate", "verify-complete"):
        item = sub.add_parser(name)
        item.add_argument("--run-dir", type=Path, required=True)
    record = sub.add_parser("record-job")
    record.add_argument("--run-dir", type=Path, required=True)
    record.add_argument("--scene-id", required=True)
    record.add_argument("--job-id", required=True)
    record.add_argument("--status", choices=("queued", "running", "complete", "failed", "cancelled", "unknown"), required=True)
    uncertain = sub.add_parser("mark-uncertain")
    uncertain.add_argument("--run-dir", type=Path, required=True)
    uncertain.add_argument("--scene-id", required=True)
    resolve = sub.add_parser("resolve-uncertain")
    resolve.add_argument("--run-dir", type=Path, required=True)
    resolve.add_argument("--scene-id", required=True)
    resolve.add_argument("--job-id", required=True)
    resolve.add_argument("--status", choices=("queued", "running", "complete", "failed", "cancelled", "unknown"), required=True)
    args = parser.parse_args()
    try:
        if args.command == "fingerprint":
            print(print_fingerprint(args.run_dir))
        elif args.command == "validate":
            print(json.dumps(validate_approval(args.run_dir), ensure_ascii=False, indent=2))
        elif args.command == "verify-complete":
            print(json.dumps(verify_complete_jobs(args.run_dir), ensure_ascii=False, indent=2))
        elif args.command == "record-job":
            record_job(args.run_dir, args.scene_id, args.job_id, args.status)
            print("FLOW_JOB_RECEIPT_RECORDED (no remote operation was performed)")
        elif args.command == "mark-uncertain":
            mark_uncertain(args.run_dir, args.scene_id)
            print("FLOW_SUBMISSION_MARKED_UNCERTAIN; inspect the existing Flow queue before any further action")
        else:
            resolve_uncertain(args.run_dir, args.scene_id, args.job_id, args.status)
            print("FLOW_EXISTING_JOB_RECONCILED (no new submission was performed)")
        return 0
    except Exception as exc:
        print(f"FLOW_BATCH_TRACKING_STOPPED: {type(exc).__name__}: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
