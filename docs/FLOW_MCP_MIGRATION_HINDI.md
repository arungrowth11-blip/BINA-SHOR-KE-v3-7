# BINA SHOR KE — Google Flow MCP संचालन मार्गदर्शिका

## मुख्य मार्ग
Google Flow Browser MCP दृश्य-जनरेशन का primary route है। यह visible local Chrome/Edge और owner के Google Flow session का उपयोग करता है। यह public/stable Google API नहीं है; Flow UI बदलने पर adapter update की जरूरत हो सकती है। GitHub Actions local browser/login host नहीं कर सकता।

Wan2.2/Kaggle केवल manual legacy recovery है। Scheduled GPU polling disabled है।

## Windows पर operator entry point
Repository root में PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 doctor
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 validate -ReelId <reel_id>
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 start -ReelId <reel_id>
```

`doctor` local Python/Node/FFmpeg/FFprobe और MCP config जाँचता है। `start` तभी fresh prompt/handoff folder बनाता है जब active manifest structure, editorial score और owner approvals pass हों। यह install, compile test, TTS smoke test, Flow submission या credit spend नहीं करता। हर attempt के लिए नया timestamped run folder बनता है; पुराने clips reuse नहीं होते।

यदि `doctor` setup blocker दिखाए तो `powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 setup` अलग से चलाएँ। Setup Python requirements, Node.js, Chrome/Edge, FFmpeg/FFprobe और fonts उपलब्ध कराता है; यह ASR/TTS weights install या Google sign-in नहीं करता।

## Local agent sequence
Repository को trusted project की तरह ChatGPT desktop/Codex में खोलें और `.codex/config.toml` में configured local `flow_mcp` server (Google Flow MCP server; पुराने दस्तावेज़ इसे `google_flow MCP server` कहते हैं) उपलब्ध रखें। Generated run folder में `FLOW_MCP_TASK.md` पूरा sequence देता है:

1. MCP health check और tools list करें।
2. Sign-in केवल owner visible browser में करे; password, OTP, cookies या recovery codes कभी share न करे।
3. एक Flow project खोलकर live UI inspect करें और आज उपलब्ध model चुनें।
4. Story-driven script को owner से approve कराएँ। Narration segments और visual scenes की संख्या कहानी तय करे; दोनों को stable IDs से जोड़ें। उसी exact script की अलग voice audition approval, फिर हर segment की owner-recorded human narration चाहिए। गलत उच्चारण, voice/character mismatch या flat delivery हो तो यहीं रुकें; कोई Flow job न बनाएँ।
5. हर scene prompt prepare करें। Reference-image binding तभी claim करें जब MCP tool उसे support करे और binding verify हो।
6. हर exact model, aspect ratio, duration, resolution, output count और visible per-scene cost `flow_cost_approval.json` में itemise करें; total की गणना मिलाएँ और visible settings/costs पर batch fingerprint निकालें।
7. Owner उसी exact fingerprint और total को review करके approval दर्ज करे; `validate-batch` pass हुए बिना submit न करें। Settings, prompt या cost बदले तो नया run/batch approval चाहिए।
8. Approval के बाद ही jobs submit करें; returned IDs `flow_job_ledger.json` में दर्ज करें। Timeout/uncertain state पर `mark-uncertain`, फिर live `flow_status` से वही existing job reconcile करें; blind retry या duplicate ID नहीं।
9. सारे clips उसी run के `flow_clips/scene_XX.mp4` में download करें।
10. `validate-clips` और `finalize` उसी project Python environment से चलाएँ। Finalize exact batch approval, प्रत्येक recorded job का complete status, narration hash/listen approval और media QA दोबारा जाँचता है। ASR/transcript mismatch या outage को pass न मानें; human transcript check माँगें।
11. Report, QA frames और private review kit inspect करें। Social publishing न करें।

## Post-production और QA
- Flow finalizer owner-recorded human narration, BINA SHOR KE branding, Devanagari subtitles और technical/motion QA जोड़ता है।
- Finalizer script और voice-audition approval को source manifest से hash सहित दोबारा जाँचता है। हर narration segment की exact audio file decode/hash होने के बाद `narration_manifest.json` और `narration_approval.json` बनते हैं। पहले run पर finalizer रुकता है; owner हर exact recording सुनकर, शब्द और delivery जाँचकर, timestamps सहित hash-bound approval भरता है और फिर finalize दोबारा चलाता है।
- Flow render path verified recording approval के बिना start नहीं होता और AI-video route में TTS fallback निषिद्ध है। File decode पास होना human origin या सही pronunciation का प्रमाण नहीं है।
- Flow clips 360p पर generate होते हैं। Finalizer पहले source clips को untouched रखकर local-only upscale करता है: Video2X + general `realesrgan-plus` उपलब्ध हो और प्रति scene 120 सेकंड में पूरा हो तो AI pass, उसके बाद exact 720×1280 delivery size; tool absent/slow/fail हो तो FFmpeg Lanczos resize और report में साफ़ `resize_only` status। कोई cloud upload या service credit नहीं। Subtitle/wordmark post-production में 720p पर जोड़े जाते हैं।
- Owner scene-wise 360p source और 720p derivative को compare करे। Face/hand/prop में fabricated detail, shimmer, ringing या subtitle halo दिखे तो affected scene वापस source से render हो। 720p dimensions detail recovery का प्रमाण नहीं हैं। `upscale_report.json` में source/output hashes, model/engine, fallback reason और service-credit count होता है।
- Setup या Flow production में synthetic voice अपने-आप नहीं चुनी जाती। Flow Reel के लिए owner-recorded human audio अनिवार्य है; approved script audition और exact recording-listen approval अलग gates हैं।
- भावनात्मक कहानी में narrator की उम्र, दृष्टिकोण, gender और delivery पहले तय करें। गलत उच्चारण, beep, dropout, clipped ending या character mismatch release रोकते हैं।
- हर narration segment की एक approved human recording `narration_recordings/segment_01.wav` से आगे क्रम में रखें। Flow job से पहले Written line, recording और subtitle शब्द-दर-शब्द मिलें।
- Final render से पहले सभी exact narration-file hashes की अलग owner listen-through approval भी चाहिए; audio बदलने पर पुरानी approval अमान्य है।
- Flow credit approval से पहले पूरा script, voice audition, storyboard और सभी itemised live costs एक साथ owner को दिखाएँ। Exact settings/price बदलें तो नया approval लें।
- FFprobe file integrity, portrait 9:16 ratio, duration और scene completeness जाँचता है।
- Visual-AI/ASR unavailable हों तो pending/manual review लिखें; pass न मानें। ASR outage का अर्थ narration verified नहीं है।
- Missing scene, corrupt media, critical visual defect या failed motion diagnostics पर review kit न बनाएँ।
- हर spoken line पूरी subtitle में होनी चाहिए।
- Music को licensed Meta library या owner-supplied authorised audio से अलग स्पष्ट रूप से record करें। Embedded audio का दावा तभी करें जब final MP4 verify हो।
- Output `output/` में रहता है; browser state, cookies, credentials, TTS weights और render assets Git में commit न करें।

## Credits और publishing
Google Flow की price plan/model/duration/resolution पर बदलती है। हर batch की live cost देखें; कोई पुराना estimate current cost नहीं है। Current Flow generation 9:16, 360p पर locked है; post-production delivery 720×1280 है, local upscale report के साथ। CI Flow jobs submit नहीं करता। No Facebook/Instagram auto-publishing; phone playback और owner decision के बाद manual upload करें।

## GitHub Actions compute
- `poll-gpu.yml`: manual legacy recovery only; no schedule.
- `telegram-feedback-sync.yml`: manual only; no schedule.
- `quality-gates.yml`: offline compile/test on code changes; no GPU/Flow generation.
- Provider smoke tests and legacy Wan/Kaggle launches are manual-only.

## Verification boundary
Offline CI local Google session, current credits, rendered video quality, Hindi pronunciation और phone playback verify नहीं कर सकता। Reel complete तभी है जब final MP4/report exist करे और owner full playback approve करे.

