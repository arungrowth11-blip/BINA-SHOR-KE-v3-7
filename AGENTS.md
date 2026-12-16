# BINA SHOR KE production-agent instructions

## Source of truth
- Brand/editorial rules: `docs/CREATOR_OPERATING_SYSTEM_V4.md`, `docs/PREMIUM_FACTORY_STANDARD_HINDI.md` and `data/creator_brand.json`.
- Active Google Flow story: `data/flow_story_manifest.json`.
- Local Flow-Reel operator and readiness checks: `scripts/BSK-Flow.ps1`, `scripts/factory_control.py`, and `docs/CREATOR_FACTORY_V4_HINDI.md`.
- Flow visible-cost approval and non-retryable receipts: per-run `flow_cost_approval.json` and `flow_job_ledger.json`, managed by `scripts/flow_batch_tracking.py`.
- Actual analytics: `data/performance_log.csv`; normalized owner-exported Metricool CSV import: `scripts/metricool_analytics.py`.
- Legacy Wan2.2/Kaggle job state: `data/pending_gpu_job.json`; do not use it for normal Flow prompt export.
- Performance metrics: `data/performance_log.csv`.

## Production route (current primary)
- Use the local Google Flow Browser MCP server as the primary scene-generation route.
- Do not dispatch Wan2.2/Kaggle automatically. Old workflows are manual-only legacy recovery.
- The MCP server requires a visible local Chrome/Edge window; it cannot run in a GitHub-hosted runner.
- Use `python scripts/flow_mcp_pipeline.py export-prompts` to prepare prompts from `data/flow_story_manifest.json`.
- Follow `docs/FLOW_MCP_MIGRATION_HINDI.md`. Inspect the live Flow UI; never invent button or textbox indexes.
- Never handle owner passwords, OTPs, recovery codes, cookies or browser profiles.
- Prepare and itemise all scene costs. One explicit approval authorises only the exact prepared batch; changed settings or price invalidate approval. After approval, call the MCP tool `flow_submit_generation` only for those approved jobs. No hidden retakes, replacements or duplicate submissions.
- Verify the current model, resolution, duration and credit cost in the visible UI; do not hard-code retired model names.

## Reel requirements
- Vertical 9:16; choose narration-segment and visual-scene counts for each story. Keep the two collections separate and map them by stable IDs; do not impose a universal count, word limit or Reel duration.
- Preserve character identity, age, face, clothing, props, lighting, room layout and visual bible across scenes. Never claim reference-image binding unless confirmed.
- Premium expressive 3D stylised-realistic animation with body acting, visible movement and cinematic camera motion. No still slides, parallax-only clips or static camera pans.
- No generated text, subtitles, logos or watermarks in source clips. Add wordmark, Devanagari subtitles, overlays and cover in post.
- Every spoken narration line must appear fully in readable subtitles. If a manifest contains `screen_text`, it must represent the complete narration line, not a shortened paraphrase.
- Preserve owner-supplied music. Use licensed/authorised audio; do not rip tracks or copy complete copyrighted lyrics.
- Validate and finalize only through `flow_mcp_pipeline.py`. Missing/corrupt/short/wrong-ratio scenes or failed technical/motion QA block the review kit.
- Visual-AI/ASR outages are pending human review, never passes. Require owner to watch every scene and listen to the complete narration.
- Keep generated media under ignored `output/`; never commit credentials, browser profiles, cookies, TTS weights or local MCP state.
- Before rendering, finalization must re-check source script/voice audition approval hashes and validate one owner recording for every narration segment in the run manifest. It writes a hash-bound narration_approval.json gate; the owner must listen to every exact recording and explicitly approve those files before re-running finalization.
- Before Flow submission, verify the per-run `flow_cost_approval.json` is owner-approved and its fingerprint still matches the exact prompt hashes, visible model/settings, itemized costs and total. Persist every returned Flow job ID in `flow_job_ledger.json`; uncertain submissions must be reconciled through `flow_status` before any new owner decision. No automated retry or duplicate job is allowed.
- REQUIRE_AI_VIDEO=1 must reject rendering without the verified narration gate and must never fall back to TTS.
- Private review kit only. Facebook/Instagram publishing remains manual and owner-approved; never publish from a GitHub workflow. No auto-publishing. No paid API fallback.

## Premium factory rule — every content item
- Apply `docs/PREMIUM_FACTORY_STANDARD_HINDI.md` to every Reel, short video, carousel, cover, caption and review package; do not limit it to the active story.
- Lock the audience, promise, script, storyboard, voice, visual bible, live generation settings and itemised cost before Flow credits are spent.
- Delivery is fail-closed: a rejected or pending item is not called premium, final or publish-ready. No automatic retakes, silent substitutions, or release-status upgrades to conceal missing human review.
- “One-pass premium” means one fully prepared, explicitly approved batch and no known-defect delivery. It does not promise a viral result or that stochastic generation can never fail.
- Keep Google Flow generation at the brand-locked 9:16 / 360p to control credits. Local final delivery may be 720×1280 only through the no-credit upscale stage in `data/creator_brand.json`; retain originals and label Lanczos fallback as resize-only.

## Creator growth
- Target cadence: two main Reels/week plus one optional experiment.
- Use the editorial mix and anti-repeat policy in `docs/CREATOR_OPERATING_SYSTEM_V4.md`.
- Every candidate needs caption, hashtags, IST posting recommendation, one engagement prompt and audio provenance.
- Record actual insights in `data/performance_log.csv`; do not infer missing numbers.

## Operating mode
Automate preparation, prompt continuity, integrity checks, editing and review. Pause for owner actions that cannot be delegated: exact script/voice approval, listen-through approval of all hash-bound human narration recordings, visible Google sign-in, exact Flow credit approval, complete phone playback and separate publish approval.

## Local Hindi voice
- Emotional Hindi stories use owner-approved human narration by default. The installed Indus Pocket-TTS voice (Inaya) is a rejected fallback for this account unless the owner auditions and approves the exact script sample.
- Do not silently substitute another voice or a hosted paid API. Keep lines conversational and require a full human listening check.
- Every exact human narration recording also needs an owner listen-through approval bound to its SHA-256 hash before any final render. A valid codec/decode check does not establish that an audio file is human-recorded or error-free.
- Model weights require CC-BY-4.0 attribution; see `docs/THIRD_PARTY_NOTICES.md`.

## Operator commands and integrations
- Use `scripts/BSK-Flow.ps1 doctor`, `validate`, `start`, `status`, `validate -RunDir`, and `finalize` as the local operator entry point. `start` does zero-credit local preparation only; it never submits Flow jobs.
- Setup does not install or download a TTS model. Owner-recorded human audio is the Flow Reel narration route.
- Descript/Metricool must be described as disconnected unless the local tool inventory actually provides them. Descript handoff is file-based. Metricool analytics enter only from normalized owner-exported rows; Metricool scheduling and publishing stay disabled.

