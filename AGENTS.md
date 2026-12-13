# BINA SHOR KE production-agent instructions

## Source of truth
- Brand/editorial rules: `docs/CREATOR_OPERATING_SYSTEM_V4.md` and `data/creator_brand.json`.
- Active Google Flow story: `data/flow_story_manifest.json`.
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
- Vertical 9:16; six separate story beats unless the approved manifest says otherwise.
- Preserve character identity, age, face, clothing, props, lighting, room layout and visual bible across scenes. Never claim reference-image binding unless confirmed.
- Premium expressive 3D stylised-realistic animation with body acting, visible movement and cinematic camera motion. No still slides, parallax-only clips or static camera pans.
- No generated text, subtitles, logos or watermarks in source clips. Add wordmark, Devanagari subtitles, overlays and cover in post.
- Every spoken narration line must appear fully in readable subtitles. If a manifest contains `screen_text`, it must represent the complete narration line, not a shortened paraphrase.
- Preserve owner-supplied music. Use licensed/authorised audio; do not rip tracks or copy complete copyrighted lyrics.
- Validate and finalize only through `flow_mcp_pipeline.py`. Missing/corrupt/short/wrong-ratio scenes or failed technical/motion QA block the review kit.
- Visual-AI/ASR outages are pending human review, never passes. Require owner to watch every scene and listen to the complete narration.
- Keep generated media under ignored `output/`; never commit credentials, browser profiles, cookies, TTS weights or local MCP state.
- Private review kit only. Facebook/Instagram publishing remains manual and owner-approved; never publish from a GitHub workflow. No auto-publishing. No paid API fallback.

## Creator growth
- Target cadence: two main Reels/week plus one optional experiment.
- Use the editorial mix and anti-repeat policy in `docs/CREATOR_OPERATING_SYSTEM_V4.md`.
- Every candidate needs caption, hashtags, IST posting recommendation, one engagement prompt and audio provenance.
- Record actual insights in `data/performance_log.csv`; do not infer missing numbers.

## Operating mode
Automate preparation, prompt continuity, integrity checks, editing and review. Pause only for unavoidable owner actions: visible Google sign-in, exact Flow credit approval, complete phone playback and publish approval.

## Local Hindi voice
- Flow finalization uses installed Indus Pocket-TTS CPU model (Inaya) when Gemini TTS is unavailable/disabled. Do not silently substitute a hosted paid API.
- The single voice profile is weaker on ornate Hindi; keep lines conversational and require human listening.
- Model weights require CC-BY-4.0 attribution; see `docs/THIRD_PARTY_NOTICES.md`.
