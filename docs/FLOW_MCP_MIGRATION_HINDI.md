# BINA SHOR KE — Google Flow MCP संचालन मार्गदर्शिका

## मुख्य मार्ग

Google Flow Browser MCP दृश्य-जनरेशन का primary route है। यह आपके desktop पर visible Chrome/Edge और आपके अपने Google Flow session का उपयोग करता है। यह public/stable Google API नहीं है; Flow UI बदलने पर adapter updates की आवश्यकता हो सकती है। GitHub Actions आपके local browser/login को host नहीं कर सकता.

पुराना Wan2.2/Kaggle workflow केवल जानबूझकर चुना गया manual legacy fallback है। Flow unavailable होने पर उसे अपने-आप launch नहीं किया जाता।

## Windows पर एक-command start

Repository root में PowerShell खोलकर चलाएँ:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 start
```

यह command Python/Node/FFmpeg/FFprobe और project MCP configuration जाँचता है, आवश्यक setup missing होने पर चलाता है, local Indus Pocket-TTS model का वास्तविक WAV smoke test करता है, Python scripts compile करता है और pending story manifest से हर scene के लिए prompt, visual bible तथा local agent task sheet बनाता है। हर attempt के लिए नया timestamped run folder बनता है; पुराने attempt के clips नए run को पूरा नहीं कर सकते।

First-time setup में Python 3.11+, Node.js 22.13+, Chrome/Edge, FFmpeg/FFprobe और CPU Pocket-TTS runtime/voice model install/download होते हैं। यह Google में login नहीं करता और Flow credits खर्च नहीं करता।

## Local agent का पूरा sequence

Repository को trusted project की तरह ChatGPT desktop/Codex में खोलें और .codex/config.toml में configured google_flow MCP server उपलब्ध होने दें। हर generated run folder में FLOW_MCP_TASK.md इसका exact sequence देता है:

1. MCP health check और उपलब्ध tools की जाँच।
2. Visible browser login केवल owner स्वयं पूरा करे। Password, OTP, 2FA, cookies या browser profile chat/repository में कभी न दें।
3. उसी Reel के लिए एक Flow project खोलें, live UI inspect करें और आज उपलब्ध model चुनें। Retired/अनुपलब्ध model ID hard-code न करें।
4. सभी scenes के prompts पहले prepare करें। यदि MCP tools वास्तविक reference-image binding support करते हैं, तो Scene 1 का anchor frame बाद के scenes में bind करके inspect करें; binding संभव/confirmed न हो तो ऐसा दावा न करें।
5. प्रत्येक scene का live cost, model, duration और resolution itemize करें। फिर पूरी batch का exact total दिखाएँ।
6. एक स्पष्ट owner approval केवल उसी itemized batch को authorize करता है। Settings या total cost बदलने पर पुरानी approval invalid है। Retakes/replacements अलग credit approval माँगते हैं।
7. Approval के बाद ही prepared jobs submit करें। Job IDs record करें, polling/resume करें और timeout के बाद retry से पहले saved job state inspect करें ताकि duplicate credit spend न हो।
8. प्रत्येक completed clip को उसी run folder के flow_clips/scene_XX.mp4 में download करें। Missing, corrupt या गलत scene को दूसरे run से replace न करें।
9. Agent उसी project Python interpreter से validate-clips और finalize चलाए। Local CPU Hindi TTS, branded post-production, captions और QA पूरा करे।
10. flow_finalize_report.json, quality_report.json, publish.txt और qa_frames/ inspect करके private review kit का path तथा सभी passed/pending/failed checks report करे। Facebook/Instagram पर publish न करे।

सामान्यतः आपको सिर्फ visible Google sign-in, पूरे batch की एक credit approval और final phone playback/owner approval करना है। हर prompt या scene के लिए अलग-अलग approval नहीं चाहिए; लेकिन credit-consuming batch के लिए बिना exact cost की approval कोई submission नहीं होगी।

## Post-production और QA

- Flow finalizer render के दौरान BSK_TTS_PROVIDER=local और REQUIRE_AI_VIDEO=1 force करता है और बाद में process environment restore करता है। इस route में Gemini TTS requests नहीं चलतीं।
- Hindi narration local Indus Pocket-TTS CPU model (Inaya synthetic female voice) से बनती है। Model weights CC-BY-4.0 हैं; attribution docs/THIRD_PARTY_NOTICES.md में है। यह एक voice profile है, multi-character voice acting नहीं; साहित्यिक/अलंकारिक Hindi पर human listening आवश्यक है।
- TTS cache key text, voice direction और effective TTS engine से बनती है; local voice गलती से पुरानी Gemini cache entry reuse नहीं करेगी।
- FFprobe scene count, file integrity, portrait 9:16 ratio और duration जाँचता है। Final render का technical QA तथा full-video FFmpeg black/freeze scan अनिवार्य हैं।
- Visual-AI review के लिए local Gemini key configure न हो तो कोई unauthenticated API call नहीं होती। Timeline से sampled QA frames save होती हैं और report not_configured/manual review बताती है; इसे AI pass नहीं माना जाता।
- Local ASR advisory है। Unavailable/incomplete ASR को pass नहीं कहा जाता; review kit में पूरी Hindi narration सुनने का निर्देश रहता है।
- Missing scenes, bad media, technical failure, critical visual warning या failed full-video motion diagnostics पर review kit नहीं बनती।
- Final video में BINA SHOR KE wordmark और Devanagari subtitles post-production में लगते हैं। Owner-supplied music को बिना निर्देश के replace/edit नहीं करना है।
- Output local output/ के अंदर रहता है और Git ignored है। Browser state, cookies, SQLite, credentials, voice weights और rendered media commit न करें।

## Credit और publishing सीमा

Google Flow credits plan, model, duration, resolution और live UI policy पर निर्भर करते हैं। किसी पुराने estimate को current price न मानें। हर batch की live displayed cost देखें। CI कभी Flow jobs submit नहीं करता।

No Facebook/Instagram auto-publishing. Review kit केवल owner के private review के लिए है। Phone playback और explicit owner decision के बाद ही manual upload करें। Telegram review delivery अलग, explicit --telegram action है।

## Troubleshooting

- start prerequisite/TTS preflight पर रुके: दिखाई गई dependency ठीक करें और start फिर चलाएँ। कोई Flow credit खर्च नहीं हुआ होगा।
- MCP health/login unavailable: visible browser खुला रखें, login स्वयं पूरा करें और local MCP server health check करें।
- Job submit timeout: तुरंत retry न करें। पहले saved MCP job state और Flow UI inspect करें।
- Missing/invalid clip: उसी run को fail रहने दें; corrected scene generation के लिए नया run folder बनाएँ। पुराने clips copy न करें।
- Finalizer/QA fail: report और qa_frames/ सुरक्षित रखें। Critical visual/technical/motion issue bypass न करें।

## Verification boundary

GitHub Actions offline tests Python/config regression जाँचते हैं। वे local Google session, current credits, Flow job completion, generated video quality, Hindi pronunciation या phone playback की पुष्टि नहीं कर सकते। Actual Reel complete तभी मानी जाएगी जब local finalization report और media files मौजूद हों और owner ने पूरी playback review की हो.
