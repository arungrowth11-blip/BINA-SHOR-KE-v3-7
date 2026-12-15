"""Canonical adaptive story structure shared by planning, recording and rendering.

Narration segments and visual scenes are independent ordered collections connected
by explicit IDs. A segment can span consecutive scenes; a scene can carry multiple
segments. Legacy beats manifests are normalized to a one-to-one mapping without
imposing a fixed count or duration.
"""
from __future__ import annotations

import math
import re
from typing import Any


_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def resolve_story_structure(concept: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not isinstance(concept, dict):
        raise ValueError("Story concept must be an object.")

    raw_segments = concept.get("narration_segments")
    raw_scenes = concept.get("visual_scenes")
    if raw_segments is None and raw_scenes is None:
        beats = concept.get("beats")
        if not isinstance(beats, list) or not beats:
            raise ValueError("Story needs narration_segments and visual_scenes.")
        segments: list[dict[str, Any]] = []
        scenes: list[dict[str, Any]] = []
        for index, beat in enumerate(beats, 1):
            if not isinstance(beat, dict):
                raise ValueError(f"Legacy beat {index} must be an object.")
            segment_id = f"segment_{index:02d}"
            scene_id = f"scene_{index:02d}"
            text = str(beat.get("voiceover", "")).strip()
            segments.append({
                "segment_id": segment_id,
                "voiceover": text,
                "screen_text": beat.get("screen_text", text),
                "voice_direction": beat.get("voice_direction", "Natural, calm, restrained Hindi narration."),
                "visual_scene_ids": [scene_id],
            })
            scenes.append({
                "scene_id": scene_id,
                "visual_query": beat.get("visual_query", ""),
                "visual_direction": beat.get("visual_direction", ""),
                "video_prompt": beat.get("video_prompt", ""),
                "overlay_type": beat.get("overlay_type", "keyword"),
                "overlay_text": beat.get("overlay_text", ""),
                "narration_segment_ids": [segment_id],
                "duration_hint_seconds": beat.get("duration_hint_seconds", beat.get("duration_seconds")),
            })
        return segments, scenes

    if not isinstance(raw_segments, list) or not raw_segments:
        raise ValueError("narration_segments must be a non-empty list.")
    if not isinstance(raw_scenes, list) or not raw_scenes:
        raise ValueError("visual_scenes must be a non-empty list.")

    segments = []
    scenes = []
    segment_scene_declarations: dict[str, list[str] | None] = {}
    scene_segment_declarations: dict[str, list[str] | None] = {}

    for index, item in enumerate(raw_segments, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Narration segment {index} must be an object.")
        segment_id = str(item.get("segment_id", item.get("id", ""))).strip()
        text = str(item.get("voiceover", item.get("text", ""))).strip()
        screen_text = item.get("screen_text", text)
        if not _ID_RE.fullmatch(segment_id):
            raise ValueError(f"Narration segment {index} has an invalid segment_id.")
        declared = item.get("visual_scene_ids")
        if declared is not None and (
            not isinstance(declared, list) or any(not isinstance(x, str) for x in declared)
        ):
            raise ValueError(f"Narration segment {segment_id} visual_scene_ids must be a string list.")
        segment_scene_declarations[segment_id] = list(declared) if declared is not None else None
        segments.append({
            **item,
            "segment_id": segment_id,
            "voiceover": text,
            "screen_text": screen_text,
            "voice_direction": str(item.get("voice_direction", "")).strip(),
        })

    for index, item in enumerate(raw_scenes, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Visual scene {index} must be an object.")
        scene_id = str(item.get("scene_id", item.get("id", ""))).strip()
        if not _ID_RE.fullmatch(scene_id):
            raise ValueError(f"Visual scene {index} has an invalid scene_id.")
        declared = item.get("narration_segment_ids")
        if declared is not None and (
            not isinstance(declared, list) or any(not isinstance(x, str) for x in declared)
        ):
            raise ValueError(f"Visual scene {scene_id} narration_segment_ids must be a string list.")
        if declared is not None and len(declared) != len(set(declared)):
            raise ValueError(f"Visual scene {scene_id} repeats a narration segment mapping.")
        scene_segment_declarations[scene_id] = list(declared) if declared is not None else None
        scene = dict(item)
        scene["scene_id"] = scene_id
        scene["narration_segment_ids"] = list(declared) if declared is not None else []
        hint = scene.get("duration_hint_seconds", scene.get("duration_seconds"))
        if hint is not None:
            try:
                hint = float(hint)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Visual scene {scene_id} duration hint must be numeric.") from exc
            if not math.isfinite(hint) or hint <= 0:
                raise ValueError(f"Visual scene {scene_id} duration hint must be positive.")
        scene["duration_hint_seconds"] = hint
        scenes.append(scene)

    segment_ids = [item["segment_id"] for item in segments]
    scene_ids = [item["scene_id"] for item in scenes]
    if len(set(segment_ids)) != len(segment_ids):
        raise ValueError("Narration segment IDs must be unique.")
    if len(set(scene_ids)) != len(scene_ids):
        raise ValueError("Visual scene IDs must be unique.")

    segment_set, scene_set = set(segment_ids), set(scene_ids)
    if any(ref not in segment_set for refs in scene_segment_declarations.values() if refs for ref in refs):
        raise ValueError("A visual scene refers to an unknown narration segment.")
    if any(ref not in scene_set for refs in segment_scene_declarations.values() if refs for ref in refs):
        raise ValueError("A narration segment refers to an unknown visual scene.")

    inverse: dict[str, list[str]] = {segment_id: [] for segment_id in segment_ids}
    for scene in scenes:
        for segment_id in scene_segment_declarations[scene["scene_id"]] or []:
            inverse[segment_id].append(scene["scene_id"])

    for segment in segments:
        segment_id = segment["segment_id"]
        declared_scenes = segment_scene_declarations[segment_id]
        listed_scenes = inverse[segment_id]
        if declared_scenes is not None and listed_scenes and set(declared_scenes) != set(listed_scenes):
            raise ValueError(f"Narration segment {segment_id} has inconsistent scene mappings.")
        scene_refs = declared_scenes if declared_scenes is not None else listed_scenes
        if not scene_refs:
            raise ValueError(f"Narration segment {segment_id} must map to at least one visual scene.")
        if len(scene_refs) != len(set(scene_refs)):
            raise ValueError(f"Narration segment {segment_id} repeats a visual scene mapping.")
        positions = [scene_ids.index(scene_id) for scene_id in scene_refs]
        if positions != list(range(min(positions), max(positions) + 1)):
            raise ValueError(f"Narration segment {segment_id} must span consecutive visual scenes.")
        segment["visual_scene_ids"] = scene_refs

    previous_segment_end = -1
    for segment in segments:
        positions = [scene_ids.index(scene_id) for scene_id in segment["visual_scene_ids"]]
        segment_start, segment_end = min(positions), max(positions)
        if segment_start < previous_segment_end:
            raise ValueError(
                "Narration segments must follow the visual scene timeline in order without mapping backwards."
            )
        previous_segment_end = segment_end

    unmapped_scenes = [scene["scene_id"] for scene in scenes if not scene["narration_segment_ids"]]
    if unmapped_scenes:
        raise ValueError("Every visual scene must support at least one narration segment: " + ", ".join(unmapped_scenes))

    for scene in scenes:
        scene_id = scene["scene_id"]
        declared_segments = scene_segment_declarations[scene_id]
        derived_segments = [
            segment["segment_id"] for segment in segments
            if scene_id in segment["visual_scene_ids"]
        ]
        if declared_segments is not None and set(declared_segments) != set(derived_segments):
            raise ValueError(f"Visual scene {scene_id} has inconsistent narration mappings.")
        scene["narration_segment_ids"] = (
            declared_segments if declared_segments is not None else derived_segments
        )

    return segments, scenes


def validate_story_structure(concept: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    segments, scenes = resolve_story_structure(concept)
    for segment in segments:
        segment_id = segment["segment_id"]
        line = segment.get("voiceover")
        if not isinstance(line, str) or not line.strip():
            raise ValueError(f"Narration segment {segment_id} is missing voiceover text.")
        if segment.get("screen_text") != line:
            raise ValueError(f"Narration segment {segment_id} subtitle must match the complete spoken line.")
    for scene in scenes:
        scene_id = scene["scene_id"]
        if not str(scene.get("video_prompt", "")).strip() and not scene.get("shots"):
            raise ValueError(f"Visual scene {scene_id} needs a video_prompt or shot list.")
        for field in ("visual_query", "visual_direction"):
            if not str(scene.get(field, "")).strip():
                raise ValueError(f"Visual scene {scene_id} is missing {field}.")
        shots = scene.get("shots")
        if shots is not None:
            if not isinstance(shots, list) or not shots or any(
                not isinstance(shot, dict) or not str(shot.get("description", shot.get("prompt", ""))).strip()
                for shot in shots
            ):
                raise ValueError(f"Visual scene {scene_id} shots must be a non-empty list of described shots.")
    return segments, scenes


def canonical_script_text(segments: list[dict[str, Any]]) -> str:
    """Bind approvals to ordered segment IDs and their complete spoken lines."""
    return "\n".join(
        f"[{segment['segment_id']}] {str(segment['voiceover']).strip()}"
        for segment in segments
    )


def recording_stem(index: int) -> str:
    return f"segment_{index:02d}"
