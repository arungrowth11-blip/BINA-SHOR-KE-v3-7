# BINA SHOR KE — AI Cinematic Story Factory v3.8 Flow-MCP

Google Flow Browser MCP is the **primary scene-video generation route**. The MCP server runs locally beside the owner's visible Chrome/Edge browser and Google Flow session. GitHub Actions does not host or impersonate that account. Wan2.2/ComfyUI on Kaggle remains a manual legacy fallback only; the automatic Kaggle schedule and push-triggered one-shot launch are disabled. Facebook/Instagram publishing remains manual.

## Architecture

### One-command local operator flow (Windows)
Run from the repository root:
- First-time workstation setup: `powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 setup`
- Prepare current story prompts: `powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 prepare`
- After the local Google Flow MCP agent downloads all six scenes: `powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 status`
- Build the private review kit: `powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 finalize`

The prepare command writes a per-Reel FLOW_MCP_TASK.md which tells the local agent the exact safe MCP sequence. The six-scene batch must be itemized in the live Flow UI and the owner must approve its exact total credit cost before any submission. The setup installs a local CPU Hindi voice model; Gemini API credentials are not required for narration. Visual AI review is best-effort; if it is unavailable, the system still blocks technical/motion defects and labels the review kit for explicit human visual/audio verification.

## Architecture

- **Primary video generation:** Google Flow through the upstream local MCP server (visible browser, durable SQLite state, prompt preparation, owner-approved generation, resumable polling, download and FFprobe validation).
- **Local project integration:** project-scoped MCP configuration at .codex/config.toml; agent instructions in AGENTS.md; migration runbook in docs/FLOW_MCP_MIGRATION_HINDI.md.
- **Story and scene prompts:** existing BSK editorial director and pending Reel manifest. The Flow exporter creates a prompt file for every scene and carries the visual bible into each prompt.
- **Post-production:** existing BSK FFmpeg pipeline remains responsible for Hindi narration, Devanagari subtitles, BINA SHOR KE branding, editorial overlays, cover, audio mix, captions, hashtags and review kit.
- **Quality controls:** exact scene count, SHA-256, FFprobe duration/resolution/aspect ratio, Hindi audio checks, sampled-frame visual QA and human review. Missing clips, technical errors, critical visual defects or failed motion diagnostics block the review kit. Visual AI/ASR outages are explicitly labelled for owner review, never passed silently.
- **Delivery:** local owner review kit; optional explicit Telegram delivery. No Facebook/Instagram auto-publishing.

## Run Flow MCP

On a trusted local desktop with Node.js 22.13+, Chrome/Edge, FFmpeg/FFprobe, Python and the required BSK local runtime configuration:

1. Open the repository in Codex/ChatGPT desktop with the project trusted and the local MCP server enabled.
2. Run python scripts/flow_mcp_pipeline.py export-prompts.
3. Use the google_flow MCP tools documented in docs/FLOW_MCP_MIGRATION_HINDI.md. Google sign-in remains owner-only; each credit-consuming submit requires explicit owner approval after checking the actual UI price.
4. Download each result into output/google_flow/<reel_id>/flow_clips/scene_XX.mp4.
5. Run python scripts/flow_mcp_pipeline.py validate-clips --run-dir output/google_flow/<reel_id>, then python scripts/flow_mcp_pipeline.py finalize --run-dir output/google_flow/<reel_id>.

A successful prompt export is not a successful video generation. A downloaded scene set is not a finished Reel. Finalization requires local Gemini TTS/visual-QA configuration and Devanagari-capable fonts; GitHub Actions secrets are not automatically exposed to the local desktop process. The final report is the source of truth.

## Local requirements and privacy

- Node.js 22.13+, Google Chrome or Microsoft Edge, FFmpeg and FFprobe.
- Python dependencies from requirements.txt.
- Local Indus Pocket-TTS CPU model for Hindi narration; GEMINI_API_KEY is optional for Gemini TTS and automated visual-frame review. TELEGRAM_BOT_TOKEN is only needed when explicitly using the optional --telegram delivery flag.
- Configure local secrets through a secure OS environment/secret manager. Never paste them into chat or commit them.
- MCP browser profile, cookies, SQLite state, downloaded media and prompt output remain local/ignored. Do not commit any of them.
- Google Flow credits are finite and vary by plan/model/duration/resolution. Check each actual UI cost before submitting; no extra paid API fallback is enabled.

## Legacy fallback

The old Wan2.2/Kaggle path remains in the repository for a deliberate, manual fallback only. It is not scheduled and is not triggered by pushing a launch JSON. Use only when explicitly requested; it does not automatically take over if Flow is unavailable.

## Important limitations

Flow MCP is unofficial browser automation, not a stable Google Flow API. UI changes can require adapter updates. Local MCP is available only on a supported desktop host; Android chat cannot operate the local Chrome session. The system does not guarantee artifact-free generation, audience reach, 10,000 views, monetization or Meta recommendation eligibility. Each final Reel still requires human playback and owner approval before manual upload.

## References

- [Google Flow credit help](https://support.google.com/flow/answer/16353333)
- [Google Flow getting started](https://support.google.com/flow/answer/16353332)
- [Google Flow Browser MCP upstream](https://github.com/hitjcl/google-flow-mcp)
- [ChatGPT/Codex local MCP configuration](https://learn.chatgpt.com/docs/extend/mcp)
- [FFmpeg Windows builds](https://www.gyan.dev/ffmpeg/builds)

## v3.5 recovery and candidate lab

- Each completed Kaggle scene is atomically written and inventoried with SHA-256, byte size and duration. After a GPU failure, the poller attempts a private Kaggle Dataset checkpoint and hash-verified restore. Auto resume is <=4h estimate, owner-triggered <=8h, maximum two attempts; ambiguous pushes require owner confirmation. This is best-effort, not guaranteed recovery.
- Local faster-whisper large-v3-turbo CPU int8 compares Hindi narration to intended script. FFmpeg scans full video for black and frozen intervals; visual AI QA samples up to 18 frames across beats. None proves natural voice acting or catches every temporal artifact.
- `docs/MODEL_LAB_BENCHMARK_HINDI.md` documents isolated tests for HunyuanVideo-1.5 (video), FLUX.1 schnell (stills) and Indic-Speak (local TTS). Candidates need 10 paired samples, rights review, quality uplift, runtime guard and three shadow runs before promotion. They are not installed into weekly production.
- Run `python scripts/model_lab.py template --candidate hunyuanvideo-1.5 --output output/model_lab/hunyuan.json` (or `flux.1-schnell` / `indic-speak`) to make a scorecard.


## v3.7 P0 reliability corrections

- Fixed Kaggle worker manifest injection so the generated `MANIFEST` is a dictionary; the worker also validates the injected type at startup.
- Weekly three-Reel planning now requires a successfully finalized Reel, passed technical QA, all four Telegram delivery steps, and an owner `/approve` record. The GPU runtime benchmark remains an additional independent gate.
- Telegram feedback drain and persistence steps are skipped unless `TELEGRAM_BOT_TOKEN` is configured.
- Empty/unset `KAGGLE_KERNEL_SLUG` values resolve to the safe default `bina-shor-ke-studio-video`.
- New plans are blocked while a resumable `gpu_checkpoint_saved` state exists.
- Added adversarial integration tests for generated worker manifest type, Telegram approval qualification, same-run feedback reload, missing-token workflow conditions, empty kernel slug, and checkpoint protection.

This release is offline-tested only. No live Kaggle GPU, external API, or Telegram production run was performed.


## v3.8 adaptive narration timing and rejected-scene recovery

- AI scenes are never accelerated beyond 1.38x. Short narration keeps the source scene at natural speed and pads the audio to the scene boundary; longer narration may use a <=1.20s cloned end-frame hold, below the full-video freeze detector threshold. Longer mismatches still fail closed.
- A one-time `rebuild-rejected-timing` action can re-finalize a single Reel rejected only for narration/video timing, but only after confirming the existing Kaggle kernel is COMPLETE. It reuses the existing scene outputs, does not dispatch another GPU run, and still runs full technical/visual QA and Telegram delivery gates.
- Visual defects, black frames, freeze defects and too-short scenes cannot use this recovery. A repeat timing rebuild is blocked.
- This change does not resolve GitHub-hosted runner provisioning/account-level failures; those must be confirmed by a successful Actions job start.

## Selective upgrades from the separate AI Comedy Factory blueprint

- The six Wan scene prompts now receive a consistent, story-aware coverage role: establishing, action, detail insert, consequence, turning point and visual payoff. The same visual bible is repeated across all six prompts. Camera guidance cannot invent characters, props or events and never overrides the beat's actual action.
- The complete narration + ambience master bus now receives final integrated loudness normalization at -16 LUFS, a -1.5 dBTP target and a final sample limiter. This adapts the source blueprint's broadcast-mastering idea while preserving BINA SHOR KE's quieter mix target.
- Existing provider failover, TTS retry/cache, subtitles/overlays, per-scene continuity bible, checkpoint recovery and technical/visual QA were retained rather than duplicated. FLUX/Wan alternate model stacks, meme outros and extra TTS providers were not imported because they are unqualified for this free-GPU production path and would add resource or quality risk.
