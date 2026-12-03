from __future__ import annotations
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class WorkflowConfigTests(unittest.TestCase):
    def test_weekly_dispatch_runs_saturday_in_ist(self):
        body = (ROOT / '.github' / 'workflows' / 'weekly-factory.yml').read_text(encoding='utf-8')
        self.assertIn('cron: "37 7 * * 6"', body)
        self.assertIn('timezone: "Asia/Kolkata"', body)
        self.assertNotIn('cron: "37 7 * * 0"', body)

    def test_optional_provider_secrets_and_cloudflare_model_are_yaml_safe(self):
        for name in ("weekly-factory.yml", "poll-gpu.yml"):
            body = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("GROQ_API_KEY: ${{ secrets.GROQ_API_KEY }}", body)
            self.assertIn("MISTRAL_API_KEY: ${{ secrets.MISTRAL_API_KEY }}", body)
            self.assertIn('CF_TEXT_MODEL: "@cf/meta/llama-3.1-8b-instruct"', body)
        for name in ("weekly-factory.yml", "launch-laddu-reel.yml"):
            body = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}", body)
            self.assertIn('BSK_OPENROUTER_FREE_ONLY: "true"', body)


    def test_hf_and_free_provider_preflight_run_before_production_dispatch(self):
        launch = (ROOT / ".github" / "workflows" / "launch-laddu-reel.yml").read_text(encoding="utf-8")
        self.assertIn("python scripts/studio_pipeline.py preflight-hf-models", launch)
        self.assertIn('BSK_REQUIRE_OPENROUTER_KEY: "true"', launch)
        self.assertIn('OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}', launch)
        self.assertIn('print(f"{name}:', launch)
        self.assertLess(launch.index("preflight-hf-models"), launch.index("Verify current failed Kaggle job is terminal"))
        self.assertLess(launch.index("OPENROUTER_API_KEY is required"), launch.index("python scripts/studio_pipeline.py plan-one"))

        poll = (ROOT / ".github" / "workflows" / "poll-gpu.yml").read_text(encoding="utf-8")
        self.assertIn('OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}', poll)
        self.assertIn('BSK_OPENROUTER_FREE_ONLY: "true"', poll)
        self.assertIn('BSK_REQUIRE_OPENROUTER_KEY: "true"', poll)
        self.assertIn("Verify free-provider secrets without printing values", poll)

        pipeline = (ROOT / "scripts" / "studio_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("hf_preflight = verify_hf_toolchain(saved_lock)", pipeline)
        self.assertLess(pipeline.index("hf_preflight = verify_hf_toolchain(saved_lock)"), pipeline.index("build_kaggle_kernel(manifest)"))

    def test_model_preflight_checks_openrouter_secret_without_exposing_value(self):
        body = (ROOT / ".github" / "workflows" / "model-preflight.yml").read_text(encoding="utf-8")
        self.assertIn("OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}", body)
        self.assertIn("OPENROUTER_API_KEY: present", body)
        self.assertIn("OPENROUTER_API_KEY: missing", body)
        self.assertIn("no API request or GPU dispatch was attempted", body)
        self.assertNotIn("echo $OPENROUTER_API_KEY", body)

    def test_poll_only_push_trigger_is_bound_to_existing_kaggle_job(self):
        body = (ROOT / ".github" / "workflows" / "poll-gpu.yml").read_text(encoding="utf-8")
        self.assertIn("repair/laddu-3d-openrouter-hf-preflight-20261130", body)
        self.assertIn('"data/poll_existing_gpu_job.json"', body)
        self.assertIn("Verify explicit poll-only request matches the saved GPU job", body)
        self.assertIn("poll-finalize", body)
        self.assertNotIn("plan-one", body)
        launch = (ROOT / ".github" / "workflows" / "launch-laddu-reel.yml").read_text(encoding="utf-8")
        self.assertIn("repair/laddu-3d-openrouter-hf-preflight-20261130", launch)

    def test_artifact_retention_is_reduced_after_secret_redaction_hardening(self):
        for name in ("launch-laddu-reel.yml", "poll-gpu.yml", "weekly-factory.yml"):
            body = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("retention-days: 1", body)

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

    def test_telegram_feedback_sync_runs_independently_of_gpu_batches(self):
        body = (ROOT / '.github' / 'workflows' / 'telegram-feedback-sync.yml').read_text(encoding='utf-8')
        self.assertIn('cron: "17 */6 * * *"', body)
        self.assertIn('timezone: "Asia/Kolkata"', body)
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


    def test_laddu_launch_archives_only_a_verified_terminal_failed_job(self):
        body = (ROOT / ".github" / "workflows" / "launch-laddu-reel.yml").read_text(encoding="utf-8")
        self.assertIn("branches: [main, repair/wan22-hf-revision-lock-20261130, repair/groq-short-retry-and-laddu-overlay-20261130, repair/strict-qa-ocr-audio-laddu-20261130, repair/laddu-3d-openrouter-hf-preflight-20261130]", body)
        self.assertIn("types: [opened]", body)
        self.assertIn("ref: ${{ github.event.pull_request.head.sha || github.sha }}", body)
        self.assertIn('git fetch origin "$target_branch"', body)
        self.assertIn('git rebase FETCH_HEAD', body)
        self.assertIn('git push origin "HEAD:$target_branch"', body)
        self.assertIn('tesseract-ocr-hin', body)
        self.assertIn('retry-finalize', body)
        self.assertIn('allowed_pending_statuses = {"gpu_failed", "finalize_failed", "qa_rejected", "gpu_running", "archived_abandoned"}', body)
        self.assertIn('state.get("archived_job_status") not in {"gpu_failed", "finalize_failed", "qa_rejected", "gpu_running"}', body)
        self.assertIn('if status not in {"COMPLETE", "ERROR", "CANCELLED"}:', body)
        self.assertIn('if prior_status == "archived_abandoned":', body)
        self.assertIn('Previously archived Kaggle status no longer matches its terminal record', body)
        self.assertNotIn('MISTRAL_API_KEY: ${{ secrets.MISTRAL_API_KEY }}', body)
        self.assertIn('status in {"RUNNING", "QUEUED", "COMPILING", "CREATED", "UNKNOWN"}', body)
        self.assertIn('status not in {"COMPLETE", "ERROR", "CANCELLED"}', body)
        self.assertIn("refusing to overwrite", body)
        self.assertNotIn('expected_id = "20261031_115742"', body)
        self.assertIn("python -m compileall -q scripts tests", body)
        self.assertEqual(body.count("retention-days:"), 1)
        poll_body = (ROOT / ".github" / "workflows" / "poll-gpu.yml").read_text(encoding="utf-8")
        self.assertEqual(poll_body.count("retention-days:"), 1)

if __name__ == '__main__':
    unittest.main(verbosity=2)
