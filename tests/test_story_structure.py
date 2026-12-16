from __future__ import annotations

import unittest

from scripts.story_structure import validate_story_structure


def adaptive_concept(scene_count: int, narration_count: int):
    scene_ids = [f"scene_{index:02d}" for index in range(1, scene_count + 1)]
    segments = []
    scene_segment_ids = {scene_id: [] for scene_id in scene_ids}
    scene_refs_by_segment = []
    for index in range(narration_count):
        scene_refs = [scene_ids[min(index, scene_count - 1)]]
        if index == 0 and scene_count > 1:
            scene_refs = [scene_ids[0], scene_ids[1]]
        scene_refs_by_segment.append(scene_refs)
        segment_id = f"segment_{index + 1:02d}"
        line = f"Line {index + 1}."
        segments.append({
            "segment_id": segment_id,
            "voiceover": line,
            "screen_text": line,
            "voice_direction": "Natural spoken delivery.",
            "visual_scene_ids": scene_refs,
        })
        for scene_id in scene_refs:
            scene_segment_ids[scene_id].append(segment_id)
    prompt = (
        "A vertical cinematic stylised-realistic 3D shot. Preserve the same character, face, age, "
        "clothing, props, room layout, practical light and visual bible. Show a clear physically "
        "plausible action with visible body acting and motivated camera movement. Keep materials tactile "
        "and the framing readable for a phone. No generated text, subtitles, logos or watermarks."
    )
    scenes = [{
        "scene_id": scene_id,
        "visual_query": f"Action in scene {index + 1}",
        "visual_direction": f"Purpose of scene {index + 1}",
        "video_prompt": prompt,
        "narration_segment_ids": scene_segment_ids[scene_id],
    } for index, scene_id in enumerate(scene_ids)]
    return {"narration_segments": segments, "visual_scenes": scenes}


class AdaptiveStoryStructureTests(unittest.TestCase):
    def test_variable_scene_counts_and_independent_segment_counts(self):
        structures = ((3, 4), (4, 5), (6, 7), (8, 9), (10, 11))
        for scene_count, narration_count in structures:
            with self.subTest(scenes=scene_count, segments=narration_count):
                segments, scenes = validate_story_structure(adaptive_concept(scene_count, narration_count))
                self.assertEqual(len(scenes), scene_count)
                self.assertEqual(len(segments), narration_count)

    def test_one_segment_can_span_scenes_and_scene_can_support_multiple_segments(self):
        concept = adaptive_concept(4, 5)
        segments, scenes = validate_story_structure(concept)
        self.assertEqual(segments[0]["visual_scene_ids"], ["scene_01", "scene_02"])
        self.assertEqual(scenes[1]["narration_segment_ids"], ["segment_01", "segment_02"])

    def test_subtitles_must_match_each_complete_narration_segment(self):
        concept = adaptive_concept(3, 4)
        concept["narration_segments"][1]["screen_text"] = "Shortened subtitle"
        with self.assertRaisesRegex(ValueError, "subtitle must match"):
            validate_story_structure(concept)

    def test_segment_scene_mapping_must_follow_visual_timeline(self):
        concept = adaptive_concept(4, 3)
        concept["narration_segments"][1]["visual_scene_ids"] = ["scene_01"]
        concept["visual_scenes"][0]["narration_segment_ids"] = ["segment_01", "segment_02"]
        concept["visual_scenes"][1]["narration_segment_ids"] = ["segment_01"]
        with self.assertRaisesRegex(ValueError, "follow the visual scene timeline"):
            validate_story_structure(concept)


if __name__ == "__main__":
    unittest.main()
