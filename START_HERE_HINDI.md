# BINA SHOR KE — v4: Start Here

## Current architecture
- Creative direction, trend research, story selection and release copy: ChatGPT conversation.
- Video generation: local Windows desktop, visible Chrome/Edge and configured Google Flow Browser MCP.
- Post-production: repository Python pipeline, owner-recorded human narration, FFmpeg branding/subtitles and technical/motion QA.
- Review: private owner review kit.
- Publishing: Meta Business Suite with Facebook Page **Bina Shor Ke** and Instagram **rudra_20172012** selected.
- Analytics: actual results in `data/performance_log.csv`; never infer missing metrics.

## Start on Windows
From the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 doctor
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 validate -ReelId <reel_id>
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 start
```

`start` runs local readiness/source gates, then exports prompts and human-audio, exact-cost, job-receipt and local publishing handoffs only when the selected manifest passes. It never installs software or submits jobs. Run `setup` explicitly if `doctor` reports missing prerequisites. Setup does not download a TTS model. The current active story is still pending editorial and owner approval, so `start` is expected to stop safely until those gates pass.

Default Google Flow story source: `data/flow_story_manifest.json`. It is intentionally separate from `data/pending_gpu_job.json`, which is legacy Kaggle/Wan state.

## Google Flow generation
1. Open the repository as a trusted project in ChatGPT desktop/Codex with its configured `flow_mcp` server.
2. Read `FLOW_MCP_TASK.md` in the fresh run folder.
3. Sign in yourself in the visible browser; never share passwords, OTPs, cookies or recovery codes.
4. Inspect the live Flow UI, enter model, duration, resolution and each exact visible cost in `flow_cost_approval.json`, then verify the fingerprint and exact total.
5. Submit only after explicit approval of that exact batch. Record each returned job ID. If state is uncertain, inspect `flow_status` and reconcile the same ID; do not retry.
6. Download all scene clips into the same run folder; do not reuse clips from previous runs.
7. Supply human recordings and complete the exact-file hash/listen-through approval. Run `status`, `validate`, then `finalize` with exact `-RunDir`.
8. Inspect all QA evidence, watch the complete MP4 on a phone, and listen to the full audio.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 status -RunDir "output/google_flow/EXACT_RUN_FOLDER"
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 finalize -RunDir "output/google_flow/EXACT_RUN_FOLDER"
```

## Release and growth
Read `docs/CREATOR_OPERATING_SYSTEM_V4.md` for brand, content mix, publishing rhythm, anti-repeat rules and analytics. Each release candidate needs MP4, cover, caption, hashtags, IST recommendation, engagement prompt, audio-source note and QA evidence. All spoken narration must have readable subtitles. Use licensed platform music or owner-supplied audio; never rip tracks.

Publishing is manual and owner-approved. Before sharing, verify both Meta Business Suite destinations. After publishing, record real 24-hour and 7-day insights.

## Compute controls
- Scheduled GitHub GPU polling is disabled; legacy Kaggle/Wan recovery is manual-only.
- Telegram feedback sync is manual-only.
- `quality-gates.yml` runs offline compile/tests for code changes; it does not render or use GPU.
- Flow generation is local and requires exact credit approval.
- No paid API fallback and no automatic weekly GPU dispatch.

## Completion definition
A Reel is complete only when all scenes validate, the local render exists, technical/motion checks pass, subtitles and branding are verified, the owner has watched the full video/audio, and release status is recorded. A CI pass or prompt export is not a finished Reel.
