# BINA SHOR KE — Google Flow MCP संचालन मार्गदर्शिका

## मुख्य मार्ग
Google Flow Browser MCP दृश्य-जनरेशन का primary route है। यह visible local Chrome/Edge और owner के Google Flow session का उपयोग करता है। यह public/stable Google API नहीं है; Flow UI बदलने पर adapter update की जरूरत हो सकती है। GitHub Actions local browser/login host नहीं कर सकता।

Wan2.2/Kaggle केवल manual legacy recovery है। Scheduled GPU polling disabled है।

## Windows पर एक-command start
Repository root में PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 start
```

यह Python/Node/FFmpeg/FFprobe और MCP config जाँचता है, जरूरत पर setup चलाता है, local Indus Pocket-TTS WAV smoke test करता है, scripts compile करता है और `data/flow_story_manifest.json` से हर scene के लिए prompt, visual bible और local agent task sheet बनाता है। हर attempt के लिए नया timestamped run folder बनता है; पुराने clips reuse नहीं होते।

First-time setup Python 3.11+, Node.js 22.13+, Chrome/Edge, FFmpeg/FFprobe और CPU voice runtime/model install कर सकता है। यह Google sign-in नहीं करता और Flow credits नहीं खर्च करता।

## Local agent sequence
Repository को trusted project की तरह ChatGPT desktop/Codex में खोलें और `.codex/config.toml` में configured google_flow MCP server उपलब्ध रखें। Generated run folder में `FLOW_MCP_TASK.md` पूरा sequence देता है:

1. MCP health check और tools list करें।
2. Sign-in केवल owner visible browser में करे; password, OTP, cookies या recovery codes कभी share न करे।
3. एक Flow project खोलकर live UI inspect करें और आज उपलब्ध model चुनें।
4. हर scene prompt prepare करें। Reference-image binding तभी claim करें जब MCP tool उसे support करे और binding verify हो।
5. Model, duration, resolution, per-scene cost और total cost itemise करें।
6. Owner की एक explicit approval exact batch को authorize करती है। Settings या cost बदले तो approval फिर चाहिए।
7. Approval के बाद ही jobs submit करें; IDs record करें और timeout पर duplicate submit से पहले state inspect करें।
8. सारे clips उसी run के `flow_clips/scene_XX.mp4` में download करें।
9. `validate-clips` और `finalize` उसी project Python environment से चलाएँ।
10. Report, QA frames और private review kit inspect करें। Social publishing न करें।

## Post-production और QA
- Flow finalizer local CPU Hindi TTS, BINA SHOR KE branding, Devanagari subtitles और technical/motion QA करता है।
- Indus Pocket-TTS का एक synthetic female voice (Inaya) है; ornate Hindi पर human listening जरूरी है।
- FFprobe file integrity, portrait 9:16 ratio, duration और scene completeness जाँचता है।
- Visual-AI/ASR unavailable हों तो pending/manual review लिखें; pass न मानें।
- Missing scene, corrupt media, critical visual defect या failed motion diagnostics पर review kit न बनाएँ।
- हर spoken line पूरी subtitle में होनी चाहिए।
- Music को licensed Meta library या owner-supplied authorised audio से अलग स्पष्ट रूप से record करें। Embedded audio का दावा तभी करें जब final MP4 verify हो।
- Output `output/` में रहता है; browser state, cookies, credentials, TTS weights और render assets Git में commit न करें।

## Credits और publishing
Google Flow की price plan/model/duration/resolution पर बदलती है। हर batch की live cost देखें; कोई पुराना estimate current cost नहीं है। CI Flow jobs submit नहीं करता। No Facebook/Instagram auto-publishing; phone playback और owner decision के बाद manual upload करें।

## GitHub Actions compute
- `poll-gpu.yml`: manual legacy recovery only; no schedule.
- `telegram-feedback-sync.yml`: manual only; no schedule.
- `quality-gates.yml`: offline compile/test on code changes; no GPU/Flow generation.
- Provider smoke tests and legacy Wan/Kaggle launches are manual-only.

## Verification boundary
Offline CI local Google session, current credits, rendered video quality, Hindi pronunciation और phone playback verify नहीं कर सकता। Reel complete तभी है जब final MP4/report exist करे और owner full playback approve करे.
