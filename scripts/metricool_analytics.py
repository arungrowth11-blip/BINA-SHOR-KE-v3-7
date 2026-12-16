#!/usr/bin/env python3
"""Import owner-exported, normalized Metricool analytics without network access.

The importer performs no API calls, reads no credentials, and cannot schedule
or publish. Rename/map an exported file to the documented header first.
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DESTINATION = ROOT / "data" / "performance_log.csv"
FIELDS = (
    "observed_at_ist", "title", "pillar", "views_24h", "reach",
    "average_watch_time_seconds", "completion_rate_percent", "shares", "saves",
    "comments", "profile_visits", "new_follows", "new_follows_per_1000_views", "source",
)
INPUT_FIELDS = FIELDS
COUNT_FIELDS = ("views_24h", "reach", "shares", "saves", "comments", "profile_visits", "new_follows")
FLOAT_FIELDS = ("average_watch_time_seconds", "completion_rate_percent", "new_follows_per_1000_views")


def _normalize(row: dict[str, Any], row_number: int) -> dict[str, str]:
    if not str(row.get("observed_at_ist", "")).strip():
        raise ValueError(f"Row {row_number}: observed_at_ist is required; do not fabricate the observation time.")
    try:
        timestamp = datetime.fromisoformat(str(row["observed_at_ist"]).strip())
    except ValueError as exc:
        raise ValueError(f"Row {row_number}: observed_at_ist must be ISO 8601 with timezone.") from exc
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError(f"Row {row_number}: observed_at_ist must include a timezone offset.")
    if timestamp.utcoffset().total_seconds() != 19800:
        raise ValueError(f"Row {row_number}: observed_at_ist must use Asia/Kolkata +05:30.")
    if not str(row.get("title", "")).strip() or not str(row.get("pillar", "")).strip():
        raise ValueError(f"Row {row_number}: title and pillar are required.")

    out = {field: str(row.get(field, "") or "").strip() for field in INPUT_FIELDS}
    out["observed_at_ist"] = timestamp.isoformat(timespec="seconds")
    for field in COUNT_FIELDS:
        value = out[field]
        if value:
            try:
                number = int(value)
            except ValueError as exc:
                raise ValueError(f"Row {row_number}: {field} must be a non-negative integer or blank.") from exc
            if number < 0:
                raise ValueError(f"Row {row_number}: {field} cannot be negative.")
            out[field] = str(number)
    for field in FLOAT_FIELDS:
        value = out[field]
        if value:
            try:
                number = float(value)
            except ValueError as exc:
                raise ValueError(f"Row {row_number}: {field} must be a non-negative number or blank.") from exc
            if not math.isfinite(number) or number < 0:
                raise ValueError(f"Row {row_number}: {field} must be finite and non-negative.")
            out[field] = str(number)
    if out["completion_rate_percent"] and float(out["completion_rate_percent"]) > 100:
        raise ValueError(f"Row {row_number}: completion_rate_percent must be between 0 and 100.")
    if not out["new_follows_per_1000_views"] and out["views_24h"] and out["new_follows"] and int(out["views_24h"]) > 0:
        out["new_follows_per_1000_views"] = f"{1000 * int(out['new_follows']) / int(out['views_24h']):.4f}"
    if not out["source"].lower().startswith("metricool:"):
        raise ValueError(f"Row {row_number}: source must identify the Metricool export/network, e.g. metricool:instagram.")
    return out


def import_csv(source: Path, destination: Path = DEFAULT_DESTINATION) -> dict[str, int]:
    with source.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = [field for field in INPUT_FIELDS if field not in (reader.fieldnames or [])]
        if missing:
            raise ValueError("CSV is not normalized to the BSK analytics schema. Missing columns: " + ", ".join(missing))
        incoming = [_normalize(row, index) for index, row in enumerate(reader, 2)]
    if not incoming:
        raise ValueError("CSV contains no analytics rows; nothing was imported.")

    existing: list[dict[str, str]] = []
    if destination.exists():
        with destination.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if tuple(reader.fieldnames or ()) != FIELDS:
                raise ValueError(f"Destination schema differs from expected BSK performance schema: {destination}")
            existing = list(reader)

    def identity(row: dict[str, str]) -> tuple[str, str, str, str]:
        return row["observed_at_ist"], row["title"], row["pillar"], row.get("source", "")

    known = {identity(row): row for row in existing}
    appended = 0
    duplicates = 0
    for row in incoming:
        key = identity(row)
        if key in known:
            old = known[key]
            if any((old.get(field, "") or "") != (row.get(field, "") or "") for field in INPUT_FIELDS):
                raise ValueError(f"Conflicting duplicate analytics row for {key}; no data was written.")
            duplicates += 1
            continue
        known[key] = row
        existing.append(row)
        appended += 1

    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=destination.parent, delete=False) as stream:
            temp_name = stream.name
            writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(existing)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, destination)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)
    return {"appended": appended, "duplicates_skipped": duplicates, "total_rows": len(existing)}


def write_template(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INPUT_FIELDS, lineterminator="\n")
        writer.writeheader()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--template", type=Path, help="Write an empty normalized CSV header; no sample metrics are invented.")
    group.add_argument("--import-csv", type=Path, help="Import actual Metricool-exported rows after mapping to the normalized schema.")
    parser.add_argument("--destination", type=Path, default=DEFAULT_DESTINATION)
    args = parser.parse_args()
    try:
        if args.template:
            write_template(args.template)
            print(f"METRICOOL_TEMPLATE={args.template.resolve()}")
        else:
            result = import_csv(args.import_csv, args.destination)
            print(f"METRICOOL_IMPORT appended={result['appended']} duplicates_skipped={result['duplicates_skipped']} total_rows={result['total_rows']}")
        return 0
    except Exception as exc:
        print(f"METRICOOL_IMPORT_STOPPED: {type(exc).__name__}: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
