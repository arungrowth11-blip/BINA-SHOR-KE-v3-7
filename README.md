# BINA SHOR KE — Creator OS v4 + Google Flow Production

BINA SHOR KE is a Hindi-first cinematic storytelling brand. ChatGPT provides creative direction and current-trend research; this repository provides a repeatable, quality-gated production pipeline; Meta Business Suite remains the owner-controlled publishing surface.

**Current source files:** `docs/CREATOR_OPERATING_SYSTEM_V4.md`, `data/creator_brand.json`, and `data/flow_story_manifest.json`.

Google Flow Browser MCP is the **primary scene-generation route**. The local BSK pipeline prepares each story, exports scene prompts, validates generated clips, renders the Hindi Reel, runs technical/motion QA and builds a private owner review kit. It never publishes to Facebook or Instagram.

## Start with one command (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 start
```

The command checks the project environment, installs missing desktop prerequisites when required, verifies the local Hindi voice with a real WAV smoke test, compiles the scripts and prepares a fresh isolated Flow run folder. First-time setup downloads the pinned local CPU Hindi voice model; it does not sign in to Google or spend Flow credits.

Other operator actions:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 setup
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 status
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 finalize
```

Use `-RunDir` with status/finalize to select an exact attempt. Every preparation creates a new timestamped run folder; clips from an older attempt cannot satisfy a new attempt's manifest.

## End-to-end operating flow

1. The Google Flow story source is `data/flow_story_manifest.json`. It is deliberately separate from the legacy Kaggle/Wan state in `data/pending_gpu_job.json`.
2. Preparation validates story beats and Hindi narration, exports a scene prompt per beat, repeats the visual bible and creates a local agent task sheet.
3. Open this repository as a trusted project in ChatGPT desktop/Codex with the project-scoped Google Flow MCP server enabled.
4. The local agent checks MCP/browser health, the owner signs in only in the visible Google browser, and the current Flow UI is inspected.
5. Prepare all scenes, itemise the live model/settings and exact total credit cost. One explicit approval authorises only that batch.
6. After approval, submit and track the prepared jobs, download clips to that run folder, and avoid duplicate submissions after timeouts.
7. Validate clips and finalize with local CPU Hindi TTS, BINA SHOR KE branding, subtitles and technical/motion QA.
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
- Flow finalization uses installed local Indus Pocket-TTS CPU voice. No per-line Gemini TTS requests or paid TTS fallback are used in this route. The voice has one synthetic female profile (Inaya); listen to the complete narration before publishing.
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
- Setup installs a pinned CPU Pocket-TTS runtime and downloads the Indus Hindi voice model outside the repository. Attribution/licensing is recorded in `docs/THIRD_PARTY_NOTICES.md`.

## GitHub Actions compute policy

- `.github/workflows/quality-gates.yml` runs on code pushes and pull requests; it performs offline compile/tests only.
- Legacy GPU polling and Telegram feedback sync are manual-only; schedules are disabled to prevent idle runner minutes.
- Provider smoke tests and legacy Wan/Kaggle launches are manual-only.
- No scheduled workflow should install ASR models, call AI providers or dispatch GPU jobs without an active owner-approved task.

## Validation boundary

Offline GitHub Actions validate Python, tests and repository configuration. They cannot validate live Google login, current credits, generated Flow media, Hindi pronunciation or final phone playback. A successful CI run is not evidence that a real Reel has rendered.
