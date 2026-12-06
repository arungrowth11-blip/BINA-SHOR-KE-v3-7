# BINA SHOR KE — Google Flow Production Pipeline

Google Flow Browser MCP is the primary scene-generation route. The local BSK pipeline prepares each story, exports scene prompts, validates generated clips, renders the Hindi Reel, runs technical QA and builds a private owner review kit. It never publishes to Facebook or Instagram.

## Start with one command (Windows)

From the repository root, run:

\`\`\`powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 start
\`\`\`

The command checks the project environment, installs missing desktop prerequisites when required, verifies the local Hindi voice with a real WAV smoke test, compiles the scripts and prepares a fresh, isolated Flow run folder. First-time setup downloads the pinned local CPU Hindi voice model; it does not sign in to Google or spend Flow credits.

Other operator actions:

\`\`\`powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 setup
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 status
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 finalize
\`\`\`

Use \`-RunDir "output/google_flow/<run-folder>"\` with status/finalize when you need to select an exact attempt. Every preparation creates a new timestamped run folder; clips from an older attempt cannot satisfy a new attempt's manifest.

## End-to-end operating flow

1. The existing BSK story manifest is the source of truth. Preparation validates its beats and Hindi narration, exports a scene prompt for every beat, repeats the visual bible and creates a local agent task sheet.
2. Open this repository as a trusted project in ChatGPT desktop/Codex with the project-scoped Google Flow MCP server enabled.
3. The local agent checks MCP/browser health, asks you to sign in only in the visible Google browser, inspects the current Flow UI, prepares the complete scene batch and reports the live model, settings and exact total credit cost.
4. **One explicit approval** authorizes only that itemized batch. After approval the agent submits the prepared scenes, records job IDs, polls/resumes existing jobs, downloads each clip to the current run folder and avoids duplicate submissions after timeouts.
5. After download, the agent automatically runs clip validation and finalization with the same project Python environment. It uses local CPU Hindi TTS, adds BINA SHOR KE branding and Devanagari subtitles, assembles the Reel and generates technical/motion/visual/audio QA evidence.
6. It stops with a private review kit and a clear report of passed, pending and failed checks. You watch the complete Reel on a phone and manually upload only after approval.

## Production and safety rules

- Primary video route: local Google Flow Browser MCP with visible Chrome/Edge. It is browser automation, not a stable public Google API; UI changes can require adapter updates.
- Flow credits are finite. The exact live UI price must be checked before the single batch approval. No credit-consuming generation is run by GitHub Actions.
- Flow finalization explicitly uses the installed local Indus Pocket-TTS CPU voice. No per-line Gemini TTS requests or paid TTS fallback are used in this route. The voice has one synthetic female profile (Inaya); listen to the full narration before publishing, especially for literary Hindi.
- Local visual-AI review is optional. Without a configured Gemini visual-review key, the pipeline extracts and retains QA frames and labels visual review as pending instead of sending an unauthenticated request or claiming a pass. Local ASR is advisory. A visual-AI/ASR outage is not silently marked passed.
- Missing scenes, incorrect aspect ratio/duration, corrupt downloads, critical visual warnings, failed technical checks or failed full-video motion diagnostics block the review kit.
- Original source clips must be genuinely animated 9:16 video. No still-image slideshow, parallax-only substitute, mock clips or missing-scene downgrade.
- Preserve owner-supplied music unchanged unless explicitly asked otherwise. Do not add or replace a supplied track.
- Every Reel keeps BINA SHOR KE branding, Hindi subtitles, caption, hashtags, India posting-time recommendation and engagement prompt in the review package.
- No Facebook/Instagram auto-publishing. Telegram delivery is a separate explicit optional action.
- Never commit generated media, TTS weights, local \`.venv\`, browser cookies/profiles, MCP SQLite state or secrets.

## Local requirements

- Windows 10/11 desktop for the supported one-command PowerShell bootstrap.
- Python 3.11+, Node.js 22.13+, Chrome or Edge.
- FFmpeg and FFprobe.
- Google Flow access and enough subscription/daily credits for the approved batch.
- The setup installs a pinned CPU Pocket-TTS runtime and downloads the Indus Hindi voice model outside the repository. Model attribution and licensing are recorded in [docs/THIRD_PARTY_NOTICES.md](docs/THIRD_PARTY_NOTICES.md).

Keep Wan2.2/Kaggle workflows as manual legacy fallback only. They are not automatically launched when Flow is unavailable. Historical scripts are retained until their references and data dependencies are proven unused; do not delete production history or rollback paths solely to make the tree look smaller.

## Validation boundary

The offline GitHub Actions suite can validate Python, tests and repository configuration. It cannot validate a live Google login, local browser MCP, account credits, generated Flow media, Hindi pronunciation or final phone playback. A successful CI run is not evidence that a real Reel has rendered.

## Upstream references

- [Google Flow Browser MCP](https://github.com/hitjcl/google-flow-mcp)
- [Google Flow credit information](https://support.google.com/flow/answer/16353333)
- [Google Flow getting started](https://support.google.com/flow/answer/16353332)
- [FFmpeg Windows builds](https://www.gyan.dev/ffmpeg/builds)
