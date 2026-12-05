# BINA SHOR KE — Google Flow MCP मुख्य उत्पादन मार्ग

**स्थिति:** Flow-MCP को मुख्य दृश्य-जनरेशन पथ बनाया जा रहा है। यह स्थानीय desktop/browser workflow है; GitHub-hosted Actions runner इसे आपके Google login के साथ नहीं चला सकता। पुराने Wan2.2/Kaggle workflows को केवल स्पष्ट रूप से चुने गए manual fallback के रूप में रखें।

## यह बदलाव क्यों

पुराने hosted free-model route में Gemini 503 और अन्य free providers की 429/rate-limit समस्याओं ने दृश्य QA और production को रोक दिया। Google Flow आपके अपने Google account और subscription/daily credits का उपयोग करता है। इससे अलग-अलग free API quotas पर निर्भरता घटती है, लेकिन Flow credits unlimited नहीं हैं और browser automation आधिकारिक public API नहीं है।

Upstream: https://github.com/hitjcl/google-flow-mcp (MIT). यह local MCP server visible Chrome/Edge, durable SQLite job state, prompt preparation, explicit submission, resumable polling, download और FFprobe validation देता है. Google Flow की web UI बदलने पर adapter maintenance की जरूरत पड़ सकती है.

## Desktop MCP setup

Windows PC पर repository root में PowerShell खोलकर एक बार यह चलाएँ:
powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 setup

यह project-local .venv बनाता है, Node.js/FFmpeg/Git जाँचता है, CPU-only Hindi Pocket-TTS runtime और voice model install करता है, ASR dependency जोड़ता है तथा WAV smoke test चलाता है. यह Google account में login नहीं करता और Flow credits खर्च नहीं करता.

इस repository में .codex/config.toml project-scoped MCP entry है. Trusted local project को Codex CLI, IDE extension या ChatGPT desktop app में खोलने पर यह npx -y google-flow-browser-mcp के माध्यम से server शुरू करने के लिए configured है. Current OpenAI documentation के अनुसार ChatGPT desktop app, Codex CLI और IDE extension local MCP configuration साझा करते हैं; desktop app में Settings → MCP servers से local STDIO server भी जोड़ा जा सकता है. Android app इस local Chrome/MCP process को host नहीं करता.

आवश्यकताएँ:
- Windows 10/11 या macOS/Linux desktop
- Node.js 22.13+
- Google Chrome या Microsoft Edge
- FFmpeg और FFprobe
- Google account में Google Flow access और पर्याप्त credits
- BSK local post-production के लिए project .venv, Devanagari-capable fonts और स्थानीय Indus Pocket-TTS model (CPU, लगभग 1.2 GiB RAM reference measurement); Gemini API key narration के लिए optional है

Google account login visible browser में स्वयं करें. Password, OTP, 2FA, recovery code, browser profile या cookie किसी chat/repository में न भेजें. MCP की local state और browser profile user machine पर रहते हैं; उन्हें Git में कभी commit न करें.

## पहला BINA SHOR KE run

1. Project को local desktop पर trusted folder से खोलें; MCP server tools उपलब्ध होने चाहिए. mcp_health_check चलाकर browser, SQLite और FFprobe status जाँचें.
2. Run powershell -ExecutionPolicy Bypass -File scripts/BSK-Flow.ps1 prepare. यह मौजूदा pending Reel का concept, scene prompts और local agent task sheet output/google_flow/<reel_id>/ में export करेगा. किसी scene को manually rewrite करने की जरूरत नहीं.
3. MCP sequence:
   - project_create
   - flow_start_login → owner visible Chrome में login करे
   - flow_confirm_login (केवल login/access/credits स्वयं verify करने के बाद)
   - flow_open_project और flow_inspect_page
   - हर scene के लिए flow_prepare_generation
   - Flow UI में model और उस generation का credit cost देखें
   - owner की स्पष्ट स्वीकृति के बाद ही flow_submit_generation को userApprovedCreditSpend=true के साथ चलाएँ
   - flow_wait_for_generation, फिर flow_download_media
   - downloaded clips को scene_01.mp4 … scene_06.mp4 नाम से run folder के flow_clips/ में रखें
4. सभी छह clips आने के बाद:
   - python scripts/flow_mcp_pipeline.py validate-clips --run-dir output/google_flow/<reel_id>
   - python scripts/flow_mcp_pipeline.py finalize --run-dir output/google_flow/<reel_id>
5. Finalizer Flow clips को मौजूदा BSK renderer के ai_clips/ input में डालता है. BSK renderer branded wordmark, Hindi voiceover, subtitles, editorial overlays, cover, audio mix, caption/hashtags और publish kit बनाता है. It does not publish to Meta.
6. Technical checks और full-video motion scan को पास होना अनिवार्य है। Visual AI QA या local Hindi ASR उपलब्ध न होने पर उन्हें pass नहीं कहा जाएगा; review kit में human visual/audio verification की स्पष्ट अनिवार्यता दर्ज होगी। Critical visual warning, failed technical check या failed motion scan पर review kit नहीं बनेगी. Final file reel.mp4, cover.png, publish.txt, quality_report.json और QA reports run folder में रहेंगे. Telegram delivery अलग explicit --telegram action है; Facebook publishing हमेशा manual है.

## Prompt/continuity rules

- हर scene prompt में उसी story का visual bible जोड़ें.
- Scene 1 को character/setting anchor की तरह इस्तेमाल करें. Flow में generated anchor frame उपलब्ध हो तो वास्तविक reference upload/bind करके अगले scenes की identity consistency बढ़ाएँ; binding की पुष्टि flow_inspect_page से करें.
- कमला: 52, mustard-green sari, neat bun. रिया: 28, maroon sari/blouse. सोनू: 31, teal kurta. बाऊजी: 62, cream kurta, glasses. चारों adult family characters हैं.
- समान घर, dining table, steel tin, curtain, warm domestic lighting और costume details बनाए रखें. नए characters/props या कहानी का नया ending न जोड़ें.
- Source clips में text/logo/watermark न हो. BINA SHOR KE wordmark और Hindi text finalizer लगाएगा.
- प्रत्येक output को 9:16 vertical और 2.5–12 sec source range में validate किया जाता है. 1080×1920 final export BSK editor करेगा.

## Credits और model selection

Flow credit counts account tier, model, resolution, duration और current UI policy पर निर्भर करते हैं. किसी पुराने अनुमान को current balance न मानें. 6×8-second generation के लिए UI में छह अलग-अलग costs जोड़कर ही आगे बढ़ें; retakes अलग credits ले सकते हैं. flow_prepare_generation सिर्फ prompt/job तैयार करता है; credit spend flow_submit_generation से शुरू होता है.

Google की सहायता जानकारी 50 daily credits का उल्लेख करती है; subscription tiers में अतिरिक्त monthly credits और model-specific deductions बदल सकते हैं. Omni Flash 1.2 के listed 360p/720p rates अलग हैं. Veo 3.1 Fast, Quality और Omni Flash 1.1 की 5 December 2026 retirement notice के बाद नए runs में retired model names नहीं चुनें. Flow UI में जो model वास्तव में उपलब्ध हो, उसी का current displayed cost verify करें. Google Flow credit help: https://support.google.com/flow/answer/16353333 ; Flow getting started: https://support.google.com/flow/answer/16353332

## Fail-closed rules

- Browser unavailable, login unconfirmed, no credits, UI mismatch, uncertain generation status, missing clip, wrong aspect ratio, incomplete download, ffprobe failure, local TTS failure, critical visual warning or failed motion scan → stop. ASR/visual-AI outages do not become passes: mark them as pending manual owner review and keep Facebook/Instagram publishing disabled. No mock media, no static slideshow downgrade, no auto-publish.
- Do not repeat a generation after timeout until flow_inspect_page and saved MCP job state establish whether the original completed. MCP supports resumable polling and durable media IDs.
- Never add secrets or local files to Git. GitHub Actions secrets are not automatically available to a local Windows process. Local Pocket-TTS narration needs no API key; optional Gemini visual review and Telegram delivery require the corresponding environment variables configured securely on that machine. Do not paste them into chat.
- Keep Wan2.2/Kaggle as manual fallback only. Do not launch it automatically when Flow is unavailable.


## Local Hindi voice fallback (free, CPU)
The Windows setup installs the pinned Kyutai Pocket-TTS runtime and downloads Indus-Labs/indus-pocket-tts into the user's LocalAppData model directory. It uses the supplied Inaya female voice, 24 kHz, int8 CPU inference; it does not clone a person or apply emotion tags. The model card notes short conversational Hindi/Hinglish is its strong case and literary/ornate language is weaker, so the final audio must be listened to before publishing. Model weights are CC-BY-4.0 and the BSK distribution must preserve the required attribution (see docs/THIRD_PARTY_NOTICES.md). The setup script runs a WAV-format smoke test before any Flow credits are requested.

The finalizer no longer equates a provider outage with a QA pass: missing AI visual review or incomplete ASR is labelled for manual owner review. Obvious visual defects, technical failures and failed motion diagnostics still block the review kit. No automatic publishing is enabled.
