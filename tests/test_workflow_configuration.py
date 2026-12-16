from __future__ import annotations
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class WorkflowConfigTests(unittest.TestCase):
    def test_kaggle_fallback_is_manual_only_and_has_no_schedule(self):
        weekly = (ROOT / '.github' / 'workflows' / 'weekly-factory.yml').read_text(encoding='utf-8')
        self.assertNotIn('schedule:', weekly)
        self.assertNotIn('cron:', weekly)
        self.assertIn('legacy-plan-one', weekly)
        self.assertIn('legacy-plan-week', weekly)

    def test_broken_one_off_laddu_launch_workflow_is_removed(self):
        launch = ROOT / '.github' / 'workflows' / 'launch-laddu-reel.yml'
        self.assertFalse(launch.exists())
        self.assertFalse((ROOT / 'data' / 'launch_laddu_reel.json').exists())

    def test_google_flow_is_primary_local_mcp_route(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        instructions = (ROOT / 'AGENTS.md').read_text(encoding='utf-8')
        migration = (ROOT / 'docs' / 'FLOW_MCP_MIGRATION_HINDI.md').read_text(encoding='utf-8')
        self.assertIn('Google Flow Browser MCP is the **primary', readme)
        self.assertIn('google_flow MCP server', migration)
        self.assertIn('flow_submit_generation', instructions)
        self.assertIn('No paid API fallback', instructions)
        self.assertIn('Facebook/Instagram publishing', instructions)

    def test_recurring_gpu_and_telegram_workflows_are_manual_only(self):
        poll = (ROOT / '.github' / 'workflows' / 'poll-gpu.yml').read_text(encoding='utf-8')
        telegram = (ROOT / '.github' / 'workflows' / 'telegram-feedback-sync.yml').read_text(encoding='utf-8')
        self.assertIn('workflow_dispatch:', poll)
        self.assertIn('workflow_dispatch:', telegram)
        self.assertNotIn('schedule:', poll)
        self.assertNotIn('cron:', poll)
        self.assertNotIn('schedule:', telegram)
        self.assertNotIn('cron:', telegram)

    def test_optional_provider_secrets_and_cloudflare_model_are_yaml_safe(self):
        for name in ("weekly-factory.yml", "poll-gpu.yml"):
            body = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("GROQ_API_KEY: ${{ secrets.GROQ_API_KEY }}", body)
            self.assertIn("MISTRAL_API_KEY: ${{ secrets.MISTRAL_API_KEY }}", body)
            self.assertIn('CF_TEXT_MODEL: "@cf/meta/llama-3.1-8b-instruct"', body)


    def test_gpu_workflow_has_guarded_same_reel_retry_action(self):
        body = (ROOT / '.github' / 'workflows' / 'poll-gpu.yml').read_text(encoding='utf-8')
        self.assertIn('retry-gpu', body)
        self.assertIn('repair-rhythm', body)
        self.assertIn('Repair borderline narration rhythm using the same AI scenes', body)
        self.assertIn("[ \"$POLL_ACTION\" = 'repair-rhythm' ]", body)
        self.assertIn('repair-rhythm-finalize', body)
        self.assertIn('Retry the same Reel after the KSampler schema fix', body)
        self.assertIn('refusing to silently skip GPU work', body)
        pipeline = (ROOT / 'scripts' / 'studio_pipeline.py').read_text(encoding='utf-8')
        self.assertIn('def retry_failed_gpu()', pipeline)
        self.assertIn('control_after_generate', pipeline)

    def test_scene5_voiceover_repair_is_guarded_and_does_not_dispatch_gpu(self):
        body = (ROOT / '.github' / 'workflows' / 'poll-gpu.yml').read_text(encoding='utf-8')
        self.assertIn('repair-scene-voiceover', body)
        self.assertIn('scene5_voiceover_repair_ok', body)
        self.assertIn('Replace only Scene 5 Hindi narration and re-finalize the same AI scenes', body)
        self.assertIn('repair-scene-voiceover-finalize', body)
        self.assertIn("[ \"$POLL_ACTION\" = 'repair-scene-voiceover' ]", body)
        pipeline = (ROOT / 'scripts' / 'studio_pipeline.py').read_text(encoding='utf-8')
        self.assertIn('def repair_scene_5_voiceover_finalize()', pipeline)
        self.assertIn('new_kaggle_gpu_dispatch', pipeline)
        self.assertIn('सुमित ने चुपचाप अपनी भीगी कमीज़ निचोड़ दी।', pipeline)

    def test_scene5_voiceover_gate_accepts_actual_generic_qa_message_but_is_strictly_bound(self):
        body = (ROOT / '.github' / 'workflows' / 'poll-gpu.yml').read_text(encoding='utf-8')
        self.assertIn(r'AI scene(?:\s+5)?\s+would require excessive speed change', body)
        self.assertIn('1.66 <= float(scene5_match.group(1)) <= 1.68', body)
        self.assertIn('int(state.get("rhythm_repair_attempts", 0) or 0) == 1', body)
        self.assertIn('scene5_source_matches', body)
        pipeline = (ROOT / 'scripts' / 'studio_pipeline.py').read_text(encoding='utf-8')
        self.assertIn(r"AI scene(?:\s+5)?\s+would require excessive speed change", pipeline)
        self.assertIn("int(pending.get('rhythm_repair_attempts', 0) or 0) != 1", pipeline)
        self.assertIn("'सुमित चुपचाप बालकनी में अपनी भीगी कमीज़ निचोड़ रहा था।'", pipeline)

    def test_kaggle_cli_installs_six_explicitly_for_status_and_repair(self):
        body = (ROOT / '.github' / 'workflows' / 'poll-gpu.yml').read_text(encoding='utf-8')
        expected = '"six>=1.16.0,<2" kaggle'
        self.assertEqual(body.count(expected), 2)
        self.assertIn('Quick remote Kaggle status check (minimal CLI only)', body)
        self.assertIn('Install dependencies and configure private Kaggle CLI', body)

    def test_scene6_voiceover_repair_is_strictly_guarded_and_reuses_existing_scenes(self):
        body = (ROOT / '.github' / 'workflows' / 'poll-gpu.yml').read_text(encoding='utf-8')
        self.assertIn('repair-scene-6-voiceover', body)
        self.assertIn('scene6_voiceover_repair_ok', body)
        self.assertIn('Replace only Scene 6 Hindi narration and re-finalize the same AI scenes', body)
        self.assertIn('repair-scene-6-voiceover-finalize', body)
        self.assertIn('[ "$POLL_ACTION" = \'repair-scene-6-voiceover\' ]', body)
        self.assertIn('1.61 <= float(scene6_match.group(1)) <= 1.63', body)
        self.assertIn('scene6_source_matches', body)
        pipeline = (ROOT / 'scripts' / 'studio_pipeline.py').read_text(encoding='utf-8')
        self.assertIn('def repair_scene_6_voiceover_finalize()', pipeline)
        self.assertIn('उसने सूखी छतरी टाँगी, मगर कमरा चुप रहा।', pipeline)
        self.assertIn("'new_kaggle_gpu_dispatch': False", pipeline)

    def test_scene6_followup_voiceover_repair_is_one_time_and_reuses_existing_scenes(self):
        body = (ROOT / '.github' / 'workflows' / 'poll-gpu.yml').read_text(encoding='utf-8')
        self.assertIn('repair-scene-6-voiceover-followup', body)
        self.assertIn('scene6_followup_ok', body)
        self.assertIn('Shorten only Scene 6 narration once more and re-finalize existing AI scenes', body)
        self.assertIn('repair-scene-6-voiceover-followup-finalize', body)
        self.assertIn("[ \"$POLL_ACTION\" = 'repair-scene-6-voiceover-followup' ]", body)
        self.assertIn('1.53 <= float(scene6_followup_match.group(1)) <= 1.55', body)
        self.assertIn('scene6_voiceover_followup_attempts', body)
        self.assertIn('get("status") in {"qa_rejected_again", "in_progress"}', body)
        pipeline = (ROOT / 'scripts' / 'studio_pipeline.py').read_text(encoding='utf-8')
        self.assertIn('def repair_scene_6_voiceover_followup_finalize()', pipeline)
        self.assertIn('उसने छतरी टाँगी, मगर कमरा चुप रहा।', pipeline)
        self.assertIn("'new_kaggle_gpu_dispatch': False", pipeline)

    def test_telegram_feedback_sync_is_manual_only_to_save_runner_minutes(self):
        body = (ROOT / '.github' / 'workflows' / 'telegram-feedback-sync.yml').read_text(encoding='utf-8')
        self.assertIn('workflow_dispatch:', body)
        self.assertNotIn('schedule:', body)
        self.assertNotIn('cron:', body)
        self.assertIn('TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}', body)
        self.assertIn('scripts/telegram_feedback_sync.py', body)
        self.assertIn('data/telegram_state.json data/history.json data/performance_log.csv', body)
        self.assertIn('group: bina-shor-ke-studio', body)

    def test_gpu_poller_is_bounded_and_has_zero_paid_fallback(self):
        body = (ROOT / '.github' / 'workflows' / 'poll-gpu.yml').read_text(encoding='utf-8')
        self.assertIn('timeout-minutes: 180', body)
        self.assertIn('Check whether a GPU batch actually needs polling', body)
        self.assertIn("steps.pending.outputs.active == 'true'", body)
        self.assertIn("dispatch_unknown", (ROOT / 'scripts' / 'studio_pipeline.py').read_text(encoding='utf-8'))
        self.assertIn('resolve-dispatch-running', body)
        self.assertIn('resolve-dispatch-not-started', body)
        self.assertIn('REQUIRE_AI_VIDEO: "1"', body)
        self.assertIn('actions/cache/restore@v4', body)
        self.assertIn('actions/cache/save@v4', body)
        self.assertIn('Quick remote Kaggle status check (minimal CLI only)', body)
        self.assertIn("if: steps.work.outputs.finalize == 'true' && env.POLL_ACTION == 'poll'", body)
        self.assertIn("if: steps.work.outputs.finalize == 'true'", body)
        self.assertIn("if: steps.work.outputs.required == 'true'", body)
        self.assertIn("steps.work.outputs.finalize == 'true'", body)
        self.assertIn('resume-checkpoint', body)
        self.assertIn('requirements-asr.txt', body)
        self.assertIn("steps.tts_cache_changed.outputs.changed == 'true'", body)
        runner = (ROOT / 'scripts' / 'studio_pipeline.py').read_text(encoding='utf-8')
        self.assertIn("'paid_fallback': False", runner)
        self.assertIn("'auto_facebook_publish': False", runner)

if __name__ == '__main__':
    unittest.main(verbosity=2)

