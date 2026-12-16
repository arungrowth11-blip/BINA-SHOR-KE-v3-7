# BINA SHOR KE — Creator OS v4 + Google Flow Production

BINA SHOR KE is a Hindi-first cinematic storytelling brand. ChatGPT provides creative direction and current-trend research; this repository provides a repeatable, quality-gated production pipeline; Meta Business Suite remains the owner-controlled publishing surface.

**Current source files:** `docs/CREATOR_OPERATING_SYSTEM_V4.md`, `docs/PREMIUM_FACTORY_STANDARD_HINDI.md`, `data/creator_brand.json`, and `data/flow_story_manifest.json`. See [`docs/CREATOR_FACTORY_V4_HINDI.md`](docs/CREATOR_FACTORY_V4_HINDI.md) for the current operator workflow and honest integration boundaries.

Google Flow Browser MCP is the **primary scene-generation route**. The local BSK pipeline prepares each story, exports scene prompts, validates generated clips, renders the Hindi Reel, runs technical/motion QA and builds a private owner review kit. It never publishes to Facebook or Instagram.

## Start (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 doctor
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 validate -ReelId <reel_id>
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 start -ReelId <reel_id>
```

`start` runs local readiness and source-story gates, then exports prompts and handoffs to a fresh run folder only when the manifest is approved. It does not install software, run TTS, submit a Flow job, schedule a post, or spend credits. Run `setup` explicitly once to install local prerequisites; setup does not download a TTS model.

Other operator actions:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 setup
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 status -RunDir output/google_flow/<run_id>
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 validate -RunDir output/google_flow/<run_id>
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 finalize -RunDir output/google_flow/<run_id>
```

Use `-RunDir` with status/finalize to select an exact attempt. Every preparation creates a new timestamped run folder; clips from an older attempt cannot satisfy a new attempt's manifest.

## End-to-end operating flow

1. The Google Flow story source is `data/flow_story_manifest.json`. It is deliberately separate from the legacy Kaggle/Wan state in `data/pending_gpu_job.json`.
2. Preparation validates adaptive narration/scene mappings and the editorial/owner gates, exports a prompt per visual scene and creates human narration, cost approval, job tracking, Descript file and Metricool draft handoffs.
3. Open this repository as a trusted project in ChatGPT desktop/Codex with the project-scoped Google Flow MCP server enabled.
4. Check live MCP/browser health with the connected `flow_status`; sign in only in the visible Google browser; inspect the current Flow UI.
5. Record the visible model/settings and each exact cost in `flow_cost_approval.json`; approve only that exact batch and verify its fingerprint.
6. After approval, submit through the local Flow MCP route and record each exact returned ID in `flow_job_ledger.json`. Check uncertain submissions before any further action; no automatic retries.
7. Supply owner-recorded narration. Hash/decode validation and owner listen-through approval are required before finalization. The render adds BINA SHOR KE branding, complete subtitles and technical/motion QA.
8. Stop with a private review kit and honest passed/pending/failed checks. Owner watches the full Reel on a phone and publishes manually only after approval.

## Creator growth operating system

- Editorial strategy, brand rules, content rhythm and anti-repeat policy: `docs/CREATOR_OPERATING_SYSTEM_V4.md`.
- Machine-readable brand defaults: `data/creator_brand.json`.
- Measured performance: `data/performance_log.csv`.
- Target cadence: two main Reels/week plus one optional experiment. This is not an auto-publishing schedule.
- Cross-post using Meta Business Suite to Facebook Page **Bina Shor Ke** and Instagram **rudra_20172012**.
- Record actual reach, watch time, completion, shares, saves, comments, profile visits and follows. Never invent missing data.

## Production and safety rules

- Primary video route: local Google Flow Browser MCP with visible Chrome/Edge. It is browser automation, not a stable public API; UI changes can require adapter updates.
- Flow credits are finite. Check the live UI price before one batch approval. No scheduled GitHub workflow submits Flow jobs or launches GPU jobs.
- Emotional Flow Reels require owner-recorded human narration. `start` does not run TTS. No synthetic or paid API voice fallback is used.
- Local visual-AI review is optional. Without a configured visual-review key, QA frames are retained and visual review is labelled pending, never passed.
- Missing scenes, incorrect ratio/duration, corrupt downloads, critical visual warnings, failed technical checks or failed motion diagnostics block the review kit.
- Source clips must be genuinely animated 9:16 video. No slideshow, parallax-only substitute, fake clips or missing-scene downgrade.
- Preserve owner-supplied music. Use licensed Meta in-app music for platform tracks; never claim audio is embedded unless the exported MP4 has been inspected.
- Every Reel requires BINA SHOR KE branding, full subtitles for spoken narration, caption, hashtags, IST posting recommendation and engagement prompt.
- No Facebook/Instagram auto-publishing. Telegram delivery is a separate explicit optional action.
- Legacy Wan2.2/Kaggle workflows are manual-only recovery tools.
- Never commit generated media, TTS weights, local .venv, browser cookies/profiles, MCP SQLite state or secrets.

## Local requirements

- Windows 10/11 desktop, Python 3.11+, Node.js 22.13+, Chrome or Edge.
- FFmpeg and FFprobe.
- Google Flow access and enough subscription/daily credits for the approved batch.
- Setup installs only local production prerequisites; no voice model weights are downloaded. Owner-provided recordings stay in ignored `output/`.

## GitHub Actions compute policy

- `.github/workflows/quality-gates.yml` runs on code pushes and pull requests; it performs offline compile/tests only.
- Legacy GPU polling and Telegram feedback sync are manual-only; schedules are disabled to prevent idle runner minutes.
- Provider smoke tests and legacy Wan/Kaggle launches are manual-only.
- No scheduled workflow should install ASR models, call AI providers or dispatch GPU jobs without an active owner-approved task.

## Validation boundary

Offline GitHub Actions validate Python, tests and repository configuration. They cannot validate live Google login, current credits, generated Flow media, Hindi pronunciation or final phone playback. A successful CI run is not evidence that a real Reel has rendered.
