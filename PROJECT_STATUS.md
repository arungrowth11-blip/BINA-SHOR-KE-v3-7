# BINA SHOR KE — Current Project Status

**Operating line:** Creator Operating System v4 + Google Flow-first production.

## Source of truth
- Brand/editorial rules: `docs/CREATOR_OPERATING_SYSTEM_V4.md` and `data/creator_brand.json`.
- Active Google Flow story input: `data/flow_story_manifest.json`.
- Flow prompt export, clip validation and finalization: `scripts/flow_mcp_pipeline.py` and `scripts/BSK-Flow.ps1`.
- Legacy Wan2.2/Kaggle state: `data/pending_gpu_job.json`; do not use it as the Google Flow story source.
- Performance: `data/performance_log.csv` and `data/history.json`.

## Implemented in source
- Google Flow Browser MCP is the primary scene-generation route.
- Each story beat gets its own prompt and shared visual bible.
- Every attempt gets a fresh output folder; old clips cannot satisfy a new attempt.
- Clip validation checks integrity, portrait 9:16 dimensions and scene completeness.
- Finalization uses local CPU Hindi TTS, BINA SHOR KE branding, Devanagari subtitles, technical QA and full-video motion diagnostics.
- Visual-AI/ASR outages are labelled pending human review, not silently marked passed.
- Private owner review kit; no Facebook/Instagram auto-publishing.
- The Creator Operating System defines content mix, anti-repeat rules and growth metrics.

## Compute and cost policy
- Scheduled Kaggle/GPU polling is disabled.
- Scheduled Telegram feedback polling is disabled.
- GitHub Actions quality gates run for code changes only; no GPU or Flow generation.
- Legacy Wan2.2/Kaggle workflows are manual-only recovery tools.
- Each Flow batch requires explicit approval of the live model/settings/total credit cost.
- No paid API fallback, hidden retries or duplicate generation submissions.

## Current editorial pilot
- **Reel:** बाईं तरफ़ का चम्मच
- **ID:** `bsk_v4_left_spoon_01`
- **Scenes:** 6
- **Editorial status:** `draft_needs_owner_review`; no Flow generation is represented as complete.
- **Proposed slot:** Tuesday, 15 December 2026, 8:37 PM IST. Test only, not a proven optimum.
- **Music:** choose licensed audio in Meta after reviewing the rendered cut; no music is claimed as embedded.

## Validation boundary
v4 was merged to main on 13 December 2026 in squash commit `a58fb78dd13df114401365ceb8222b167623cde8` (PR #33). The latest v4 offline quality run passed 145 tests, Python compilation and workflow YAML validation. This confirms offline source/configuration checks only; it does not validate current Google login, live Flow credits, scene generation, Hindi pronunciation or phone playback. The first production qualification remains one complete Flow Reel with all clips, render and QA passing, followed by owner phone playback. Do not enable weekly batches before that.
