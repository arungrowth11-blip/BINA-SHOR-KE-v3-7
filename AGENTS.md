# BINA SHOR KE production-agent instructions

## Production route (current primary)
- Use the local Google Flow Browser MCP server as the primary source of scene video.
- Do not dispatch Wan2.2/Kaggle automatically. The old Wan2.2/Kaggle workflows are legacy/manual fallback only.
- The MCP server is local and requires a visible Chrome/Edge window. It cannot be run in a GitHub-hosted runner.
- Use python scripts/flow_mcp_pipeline.py export-prompts to prepare the scene prompt pack from data/pending_gpu_job.json.
- Follow docs/FLOW_MCP_MIGRATION_HINDI.md for the exact Flow tool sequence. Inspect the Flow UI before filling controls. Never invent button or textbox indexes.
- Never sign in for the owner. Never request, read, type, store, or transmit Google passwords, OTPs, recovery codes, cookies, or browser profiles.
- Credit safety: preparing a generation does not spend credits. Prepare and itemize all six scene costs from the live UI, then obtain one explicit owner approval for the exact model/settings and total six-scene batch. That batch approval authorizes those six submissions only; no hidden retakes or replacements. Never submit if the displayed cost changes. A general architecture approval is not credit-spend approval. After explicit approval, call flow_submit_generation with userApprovedCreditSpend=true for the approved prepared jobs only. Before resubmitting, inspect the saved job state to avoid duplicate charges.
- Prefer currently available supported Flow models. Do not select models announced for retirement. Verify the visible model name and cost in the Flow UI before submission.

## Reel requirements
- Vertical 9:16, six separately generated story beats unless the approved story manifest says otherwise.
- Preserve character identity, age, face, clothing, props, lighting, room layout and visual bible across all scenes. Use real reference assets when available; never imply references were bound when they were not.
- Premium expressive 3D stylized-realistic animation, clear body acting, visible movement and cinematic camera motion. Do not replace video with still-image slides, parallax or static camera pans.
- No model-generated text, captions, logos or watermarks in source clips. BINA SHOR KE wordmark, Devanagari subtitles, editorial overlays and cover are added in post.
- Generate clean visual clips; narration, soundtrack and final sound mix are handled in the BSK post-production stage. Preserve any owner-supplied music unchanged unless asked otherwise.
- Import clips only through flow_mcp_pipeline.py validate-clips and finalize. Never silently substitute missing scenes.
- Finalization must pass ffprobe technical checks and the full-video motion scan. A critical visual warning, corrupted file or missing scene blocks the review kit. A visual-AI provider outage or ASR outage is not a pass: it must be labelled as pending human review, and the review kit must require the owner to watch every scene and listen to the complete Hindi narration before publishing.
- Keep the output and source clips under ignored output/. Do not commit generated videos, credentials, browser profiles, Flow cookies or local MCP state.
- Deliver only a private owner review kit. Facebook/Instagram publishing remains manual and requires owner approval. Never auto-publish.
- No paid API fallback, no unverified quota assumptions, and no claims that a render succeeded until files and QA reports prove it.

## Operating mode
The owner prefers one consolidated production path and minimal manual steps. Automate preparation, prompt continuity, integrity checks, editing and review-kit generation. Only pause for unavoidable owner actions: Google sign-in, checking their own available Flow credits/access, and explicit approval for credit-consuming submission.


## Local Hindi voice fallback
- If GEMINI_API_KEY is absent or Gemini TTS exhausts its bounded retries, use the installed Indus Pocket-TTS CPU model. Do not silently substitute another hosted API.
- The current Indus model uses one female voice (Inaya), does not support emotion/style tags or voice cloning, and is weaker on ornate/literary wording. Preserve conversational Hindi and require human listening.
- Model weights require CC-BY-4.0 attribution. See docs/THIRD_PARTY_NOTICES.md.
