# BINA SHOR KE — Creator Operating System v4

## Brand promise
**BINA SHOR KE** is a Hindi-first cinematic storytelling brand about emotions, choices and relationships people rarely say aloud.

Umbrella: **THE UNSAID CINEMA**  
Tagline: **Some feelings deserve a film.**

Emotion must come from a specific human action or detail, not generic sad quotes, forced tragedy or a moral lecture.

## Audience and editorial mix
- Primary language: Hindi; expansion editions: Punjabi and Urdu.
- Long-run mix: 60% human micro-stories, 25% cinematic moments, 15% everyday insight.
- Rotate narrative engines: quiet cost, misunderstood silence, an ordinary object revealing care, an uncelebrated repair, a promise tested by inconvenience, an overlooked person making the final choice.
- Write natural conversational Hindi. Avoid heavy vocabulary and stock moral endings.

## Publishing rhythm
- Two main Reels per week; one optional experimental Reel.
- No fixed Reel duration: let the complete story's narration, visible action, pauses and ending determine runtime.
- All posting slots use IST and remain experiments until supported by actual performance data.
- Cross-post through Meta Business Suite to Facebook Page **Bina Shor Ke** and Instagram **rudra_20172012**.
- No GitHub auto-publishing. Owner watches the full MP4 on a phone and makes the final publish decision.

## Anti-repeat gate
Compare each draft with `data/history.json` and the published archive. Reject near-duplicates in premise, emotional turn, hook, closing quote, audio, character arrangement, outfit, pose, location, prop or composition. A new title alone is not a new concept.

## Visual and audio identity
- Default factory look: expressive cinematic stylised-realistic 3D animation from Google Flow.
- Preserve character face, age, clothes, props, lighting and room layout through every scene.
- Reject still-image slideshows, parallax-only clips, frozen shots, missing scenes and visible generation defects.
- Add the **BINA SHOR KE** wordmark and Devanagari subtitles in post-production, not inside the video model.
- Subtitle every spoken narration line. If an authorised lyric excerpt is used, display only the permitted excerpt and synchronise it to the audible clip.
- Preserve owner-supplied audio unless asked otherwise. Use licensed Meta in-app music where available. Never rip a track or claim it is embedded without inspecting the exported MP4.
- No paid API fallback. Provider quota failures stop the job safely.

## Release package
Each candidate includes: final 9:16 MP4, cover, caption, relevant hashtags, IST posting recommendation, one engagement prompt, music/source note, QA report and QA frames. Mark status as draft, ready_for_owner_review, approved, published or rejected. CI success is not render success; technical QA is not phone playback approval.

## Growth measurement
Record real per-Reel views, reach, average watch time, completion rate, shares, saves, comments, profile visits and new follows in `data/performance_log.csv`. Calculate follows per 1,000 views where possible. Compare at least five measured posts per posting window before changing slot strategy. Never optimise from one Reel or views alone.

## Weekly operating loop
1. Research current trend/audio signals and record source/date; trends are inputs, not instructions to copy.
2. Check the anti-repeat history and write a distinct story.
3. Prepare the hook, adaptive narration segments, independent visual scenes and shot lists, full narration subtitles, caption and release metadata. Set structure and runtime from the story.
4. Export scene prompts from `data/flow_story_manifest.json`.
5. Generate using the owner's visible Google Flow browser session. Inspect live model, resolution, duration and exact credit total before one approval for that batch.
6. Validate every manifest-declared clip, render locally, run technical/motion QA and assemble a private review kit.
7. Owner watches the full video and listens to the complete mix. Defects mean reject, not lower the QA bar.
8. Owner publishes to both selected Meta destinations and records actual results.

## Compute and spend controls
- GitHub Actions is for quality checks and explicitly requested maintenance, not idle recurring polling.
- GPU/Kaggle legacy workflows are manual-only. Telegram feedback sync is manual-only.
- Google Flow runs locally through visible browser MCP and only after approval of the exact live credit cost.
- Do not run weekly batches until the one-Reel pilot passes review.
- Keep generated media, downloaded model weights, browser profiles, cookies and credentials out of Git.
