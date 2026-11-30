#!/usr/bin/env python3
"""Cheap, fail-closed Hugging Face metadata and file-resolution preflight.

This checks immutable repository revisions and exact model files without downloading
any model weights. It must run before Kaggle kernels are pushed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

DEFAULT_LOCK = Path(__file__).resolve().parents[1] / "data" / "toolchain_lock.json"
REQUIRED_COMPONENTS = ("unet", "clip", "vae")
USER_AGENT = "BINA-SHOR-KE-model-preflight/1.0"


def _request(url: str, method: str = "GET", timeout: int = 25):
    request = Request(url, headers={"User-Agent": USER_AGENT}, method=method)
    with urlopen(request, timeout=timeout) as response:
        status = int(getattr(response, "status", 200))
        final_url = response.geturl()
        body = response.read() if method != "HEAD" else b""
    return status, final_url, body


def verify_component(name: str, source: dict, revision: str) -> dict:
    if name not in REQUIRED_COMPONENTS:
        raise RuntimeError(f"Unexpected model component: {name}")
    if not re.fullmatch(r"[0-9a-f]{40}", str(revision or "")):
        raise RuntimeError(f"{name}: revision is not an immutable 40-character commit SHA.")
    repo_id = str(source.get("repo_id", "")).strip()
    filename = str(source.get("filename", "")).strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo_id):
        raise RuntimeError(f"{name}: invalid Hugging Face repository id.")
    if not filename or filename.startswith("/") or ".." in Path(filename).parts:
        raise RuntimeError(f"{name}: invalid repository-relative model filename.")

    metadata_url = f"https://huggingface.co/api/models/{repo_id}/revision/{revision}"
    metadata_status, metadata_final_url, metadata_body = _request(metadata_url)
    if metadata_status != 200:
        raise RuntimeError(f"{name}: Hugging Face metadata returned HTTP {metadata_status}.")
    metadata = json.loads(metadata_body.decode("utf-8"))
    resolved_sha = str(metadata.get("sha", "")).lower()
    if resolved_sha != revision:
        raise RuntimeError(
            f"{name}: Hugging Face resolved {repo_id}@{revision} to {resolved_sha or 'no SHA'}."
        )
    siblings = metadata.get("siblings")
    if not isinstance(siblings, list):
        raise RuntimeError(f"{name}: Hugging Face metadata omitted the repository file list.")
    available = {
        str(item.get("rfilename", ""))
        for item in siblings
        if isinstance(item, dict)
    }
    if filename not in available:
        raise RuntimeError(f"{name}: locked file is absent at the pinned revision: {repo_id}/{filename}.")

    resolve_url = (
        f"https://huggingface.co/{repo_id}/resolve/{revision}/"
        f"{quote(filename, safe='/')}"
    )
    file_status, file_final_url, _ = _request(resolve_url, method="HEAD")
    if file_status not in (200, 206):
        raise RuntimeError(
            f"{name}: exact resolve URL returned HTTP {file_status}: "
            f"{repo_id}/{revision}/{filename}."
        )
    return {
        "component": name,
        "repo_id": repo_id,
        "resolved_repo": str(metadata.get("id", repo_id)),
        "filename": filename,
        "revision": revision,
        "metadata_http_status": metadata_status,
        "metadata_host": urlsplit(metadata_final_url).netloc,
        "resolve_http_status": file_status,
        "resolve_host": urlsplit(file_final_url).netloc,
    }


def verify_toolchain(lock: dict) -> list[dict]:
    if not isinstance(lock, dict) or lock.get("status") != "locked":
        raise RuntimeError("Toolchain lock is missing or not marked locked.")
    revisions = lock.get("model_revisions")
    sources = lock.get("model_sources")
    if not isinstance(revisions, dict) or not isinstance(sources, dict):
        raise RuntimeError("Toolchain lock must include model_revisions and model_sources.")
    missing = [
        component for component in REQUIRED_COMPONENTS
        if component not in revisions or component not in sources
    ]
    if missing:
        raise RuntimeError("Toolchain lock is incomplete for: " + ", ".join(missing))
    evidence = []
    for component in REQUIRED_COMPONENTS:
        evidence.append(verify_component(component, sources[component], revisions[component]))
        print(
            f"HF PREFLIGHT PASS: {component} "
            f"{sources[component]['repo_id']}@{revisions[component]} "
            f"file={sources[component]['filename']}"
        )
    print("HF PREFLIGHT PASS: all three immutable revisions and exact model-file URLs resolved; no weights downloaded.")
    return evidence


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lock", default=str(DEFAULT_LOCK), help="Path to data/toolchain_lock.json")
    parser.add_argument("--json-output", default="", help="Optional path for machine-readable preflight evidence")
    args = parser.parse_args()
    try:
        lock = json.loads(Path(args.lock).read_text(encoding="utf-8"))
        evidence = verify_toolchain(lock)
        if args.json_output:
            target = Path(args.json_output)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps({"status": "passed", "components": evidence}, indent=2), encoding="utf-8")
        return 0
    except Exception as exc:
        print(f"HF PREFLIGHT BLOCKED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
