# BINA SHOR KE — v4 साप्ताहिक और मासिक संचालन Playbook

यह वर्तमान Google Flow-first operating plan है। पुराने Wan2.2/Kaggle steps केवल manual legacy recovery के लिए हैं; सामान्य Reel production में उनका उपयोग न करें.

## हर सप्ताह

1. ChatGPT के साथ current trend/audio signals research करें; trend को copy करने के बजाय अपने story concept में ढालें.
2. `data/history.json` और published archive देखकर title, premise, hook, quote, song, pose, outfit, prop और visual composition repeat न होने दें.
3. दो मुख्य Reels का plan बनाएँ; तीसरी केवल optional experiment हो.
4. `data/flow_story_manifest.json` में story, six beats, full narration subtitle, visual bible, caption, hashtags और proposed IST slot तैयार करें.
5. Windows पर `scripts/BSK-Flow.ps1 start` चलाकर prompt package बनाएँ.
6. Visible Google Flow UI में model/settings/scene costs inspect करें. Exact whole-batch cost पर एक owner approval के बाद ही generation submit करें.
7. सारे clips उसी run directory में download करें; validate और finalize चलाएँ.
8. पूरी Reel फोन पर देखें: face/character continuity, believable motion, Hindi pronunciation, subtitle completeness, BINA SHOR KE branding, cover और audio mix.
9. Defect हो तो reject करें. Review kit को published Reel न मानें.
10. Owner Meta Business Suite से **Bina Shor Ke** Facebook Page और **rudra_20172012** Instagram दोनों पर publish करे. फिर `data/performance_log.csv` में actual post data दर्ज करें.

## हर Reel के metrics

लगभग 24 घंटे पर और फिर उपलब्ध होने पर 7 दिन पर दर्ज करें:
- views और reach;
- average watch time और completion rate;
- shares, saves और comments;
- profile visits और new follows;
- follows per 1,000 views;
- platform और posting time.

एक Reel से निष्कर्ष न निकालें. Posting-time strategy बदलने से पहले प्रत्येक time window के कम-से-कम पाँच measured posts compare करें.

## हर महीने

- `data/history.json` और `data/performance_log.csv` में duplicate/missing entries जाँचें.
- GitHub Actions → quality-gates में latest CI result देखें.
- Open PRs केवल current Flow route, security या tested maintenance से जुड़े हों; पुराने abandoned prototypes को current pipeline न समझें.
- Google Flow model availability और live credit price हर batch के समय देखें; पुराना price estimate उपयोग न करें.
- Free provider quota खत्म हो तो वहीं रुकें. Paid fallback enable न करें.
- Public repository में API keys, passwords, OTPs, browser cookies/profiles, downloaded model weights या generated MP4 commit न करें.

## Compute discipline

- GPU/Kaggle poller का schedule disabled है; इसे केवल manual legacy recovery में चलाएँ.
- Telegram feedback sync manual-only है.
- Quality-gates केवल code changes पर compile/tests/YAML validation करता है.
- GitHub Actions से Google Flow scene generation या weekly GPU batch dispatch न करें.
- एक Reel के production/QA pass से पहले weekly batch unlock न करें.

## Failure handling

- Flow UI/model/cost अस्पष्ट हो तो submit न करें; live UI दोबारा inspect करें.
- Download corrupt/missing हो तो पुरानी run के clips copy न करें.
- Technical QA या motion QA fail हो तो review kit publish-ready नहीं है.
- Visual AI या ASR unavailable हो तो result pending human review है, pass नहीं.
- Credit submission timeout हो तो job state inspect किए बिना retry न करें; duplicate credit charge से बचें.

## Quality standard

**Quality > cadence. Specific human detail > generic twist. Natural Hindi > heavy vocabulary. Character continuity > random visual variety. Verified audio > assumptions. Owner review > automated green status.**
