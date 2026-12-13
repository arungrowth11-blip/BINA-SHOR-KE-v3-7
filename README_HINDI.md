# BINA SHOR KE — Creator OS v4 और Google Flow Production

यह वर्तमान Hindi operating guide है। नए Reel के लिए पुरानी Wan2.2/Kaggle instructions का पालन न करें। मौजूदा primary route Google Flow Browser MCP है।

## System की जिम्मेदारियाँ
- Creative direction, trend research, story, shayari, caption और content calendar: ChatGPT conversation.
- Video generation: owner का local Windows desktop, visible Chrome/Edge और Google Flow Browser MCP.
- Post-production: repository Python scripts, local Hindi TTS, FFmpeg, branding, subtitles और technical/motion QA.
- Review: private owner review kit; पूरा MP4 फोन पर देखना और audio सुनना जरूरी है.
- Publishing: Meta Business Suite से Facebook Page **Bina Shor Ke** और Instagram **rudra_20172012** पर owner-approved share.
- Growth: वास्तविक platform insights `data/performance_log.csv` में दर्ज करें.

## Windows पर शुरुआत

Repository root में PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 start
```

यह local dependencies जाँचता है, जरूरत पर setup करता है, local Hindi voice का WAV smoke test करता है, Python scripts compile करता है और story prompts export करता है। यह Google में login नहीं करता और Flow credits खर्च नहीं करता।

Google Flow story source: `data/flow_story_manifest.json`.

पुराना `data/pending_gpu_job.json` केवल legacy Wan2.2/Kaggle state है। दोनों को एक-दूसरे की जगह इस्तेमाल न करें।

## Google Flow प्रक्रिया

1. Repository को trusted project की तरह ChatGPT desktop/Codex में खोलें; local `google_flow` MCP server उपलब्ध होना चाहिए.
2. नई run folder में बना `FLOW_MCP_TASK.md` पढ़ें.
3. Google sign-in visible browser में खुद करें; password, OTP, recovery code या cookies share न करें.
4. सभी scene prompts तैयार करें; live model, resolution, duration और exact credit total जाँचें.
5. सिर्फ उसी पूरी itemised batch की एक स्पष्ट approval के बाद submit करें. Cost/settings बदलें तो approval दोबारा चाहिए.
6. सारे clips उसी run folder में डाउनलोड करें; पुरानी attempt के clips reuse न करें.
7. `status` और `finalize` चलाएँ; QA report और private review kit देखें.
8. पूरी Reel फोन पर चलाएँ और पूरी narration/music सुनें. QA defect हो तो publish न करें.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 status -RunDir "output/google_flow/EXACT_RUN_FOLDER"
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 finalize -RunDir "output/google_flow/EXACT_RUN_FOLDER"
```

## Brand और content rules

विस्तृत rules `docs/CREATOR_OPERATING_SYSTEM_V4.md` में हैं; machine-readable brand settings `data/creator_brand.json` में हैं।

- Umbrella series: **THE UNSAID CINEMA** — “Some feelings deserve a film.”
- Target cadence: हफ्ते में 2 मुख्य Reels + 1 optional experiment.
- Editorial mix: 60% human micro-stories, 25% cinematic moments, 15% everyday insight.
- हर Reel पर BINA SHOR KE wordmark, पूरा readable narration subtitle, caption, hashtags, IST slot और engagement prompt.
- पुराने concept, hook, quote, audio, outfit, pose, prop और composition दोहराने से बचें.
- Licensed Meta music या owner-supplied authorised audio इस्तेमाल करें. किसी song को rip न करें और MP4 verify किए बिना embedded audio का दावा न करें.

## Compute और cost protection

- Scheduled GPU/Kaggle polling बंद है.
- Telegram feedback sync manual-only है.
- GitHub Actions quality-gates code changes पर offline tests चलाता है; यह video generate नहीं करता.
- पुराने Wan2.2/Kaggle workflows केवल manual legacy recovery हैं.
- Google Flow credits खर्च होने से पहले exact live cost पर owner approval जरूरी है.
- कोई paid API fallback या automatic weekly GPU launch नहीं.

## Reel complete कब मानी जाएगी?

सभी scenes मौजूद और valid हों; MP4 render हो; technical और full-video motion QA pass हो; subtitles/branding verify हों; owner पूरा video और audio देख-सुन ले; और release status record हो। Prompt export या green CI अपने-आप में finished Reel नहीं है.
