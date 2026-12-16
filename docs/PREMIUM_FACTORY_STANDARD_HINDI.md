# BINA SHOR KE — Premium Content Factory Standard

यह standard हर Reel, short video, carousel, cover, caption और review package पर लागू है। इसका अर्थ “AI हर बार बिना गलती premium बना देगा” नहीं है। इसका अर्थ है: खर्च से पहले कमजोर काम रोकना, हर deliverable पर एक ही कड़ा quality bar लगाना, और कोई gate fail हो तो उसे final बताकर न देना।

## 1. Content brief — लिखना शुरू करने से पहले

हर item के brief में ये बातें दर्ज हों:

- किस खास दर्शक और किस परिस्थिति के लिए है।
- दर्शक को पहले क्षण में क्या मिलेगा; hook का वादा कहानी/पोस्ट सच में पूरा करे।
- एक मुख्य भावना, सवाल या काम की बात। कई संदेश एक item में न भरें।
- यह विषय पिछले प्रकाशित और तैयार items से कैसे अलग है।
- कौन-सी बातें काल्पनिक हैं और कौन-सी सत्यापित factual claims हैं।
- किस परिणाम को मापेंगे: वीडियो के लिए शुरुआती hold, average watch time, completion, shares/sends और follows; carousel के लिए saves, shares, profile visits और meaningful comments।

Performance numbers खाली हों तो उन्हें unknown मानें। वायरल होने, reach या views की guarantee न दें।

## 2. Reel और short-video script gate

- कहानी की जरूरत के अनुसार narration segments, visual scenes और shots की संख्या तय करें। कोई सार्वभौमिक scene-count, word-count या runtime सीमा न लगाएँ; lines को स्वाभाविक बोलचाल और अर्थ के अनुसार लिखें। वास्तविक runtime narration, दृश्य की कार्रवाई, विराम और ending से निकले।
- पहले beat में कहानी शुरू हो; logo intro या अस्पष्ट teaser नहीं। हर अगली line नई जानकारी, दबाव, चुनाव या payoff जोड़े।
- कहानी में साफ़ कारण-परिणाम हो: व्यक्ति क्या चाहता है, क्या उसे रोकता है, बदलाव का असली trigger क्या है, और अंत पहले के detail को कैसे पूरा करता है। बिना trigger का फैसला reject करें।
- Hindi रोज़मर्रा की बातचीत जैसी हो। हर line को चुने हुए narrator से बोलवाकर सुनें। गलत उच्चारण का जोखिम, कठिन जोड़ाक्षर, अस्पष्ट सर्वनाम, अनावश्यक अंग्रेज़ी और भावुक cliché बदलें।
- Narrator, point of view और character dialogue पहले तय हों। जिस दृश्य में lip-sync नहीं है, उसमें character का प्रत्यक्ष संवाद न डालें; एक उपयुक्त off-screen narrator रखें।
- `screen_text` पूरी spoken line से शब्द-दर-शब्द मिले। Line को छोटा करके subtitle न बनाएं।
- जितने shots कहानी को स्पष्ट करने के लिए जरूरी हों, उनका storyboard पहले तय करें। हर shot का अलग काम, स्पष्ट visible action और narration से मेल हो। Visual bible चेहरा, उम्र, कपड़े, props, रोशनी और स्थान को स्थिर रखे। Narration segments और visual scenes अलग सूचियों में हों और stable IDs से जुड़े हों; एक segment कई लगातार scenes में चल सकता है और एक scene कई segments को support कर सकता है।

## 3. Carousel और static-content gate

- पांच-slide carousel में slide 1 पर सच्चा hook; slides 2–4 में क्रमशः नई बात; slide 5 में साफ़ takeaway या उपयोगी अगला कदम। दो slides एक ही बात न दोहराएँ।
- Mobile screen पर हर heading और body पढ़ी जा सके। Contrast, safe margins, spelling, line breaks और slide order का पूरा preview देखें।
- Stats, science, health, law, money या public-policy claim बिना विश्वसनीय और सीधे source के न लिखें। इस brand के सामान्य posts में असत्यापित numbers हटाना बेहतर है।
- Cover, caption और slides एक ही promise निभाएँ। Caption पूरी carousel को दोबारा न सुनाए। Engagement bait, fake urgency और झूठे “comment/share” prompts नहीं।

## 4. Voice और sound gate

- Emotional Hindi stories में default owner-approved human narration है। Voice sample exact script से हो, ताकि नाम, कठिन शब्द, लय और character-fit credits खर्चने से पहले सुने जा सकें।
- इस account के लिए local female Inaya TTS default नहीं है। किसी synthetic voice को सिर्फ तभी लें जब owner ने उसी script और final voice sample को साफ़ मंजूरी दी हो; pitch बदलना नया voice audition नहीं है। कोई paid API fallback नहीं।
- Final mix से पहले dry narration की हर line जाँचें: पूरा शब्द, सही pronunciation, कोई beep/dropout/silence या clipped ending नहीं। ASR केवल सहायक check है; ASR pass आवाज़ की स्वाभाविकता या मानवीय भाव का प्रमाण नहीं। ASR fail/outage = pending human transcript check।
- Script और voice-audition approval के बाद भी final render से पहले owner को सभी exact recording files सुनकर अलग से approve करना है। Approval file में हर narration segment की exact recording का SHA-256 हो; recording बदलते ही पुरानी approval अमान्य हो। Decode/hash validation यह साबित नहीं करता कि file इंसानी आवाज़ है या उसमें सही शब्द हैं।
- Narration subtitle से पूरा मिले। Speech foreground में साफ़ हो; music/ambience उसे ढके नहीं। Music का licence/provenance दर्ज करें।

## 5. Flow credits से पहले का production lock

Google Flow के किसी भी credit खर्च से पहले owner को एक साथ review के लिए दें:

1. अंतिम script के सभी narration segments और हर visual scene/shot का storyboard।
2. उसी script की voice audition या approved human recording।
3. पूरा visual bible और scene prompts।
4. Live UI से model, aspect ratio, duration, resolution, outputs और हर scene की exact displayed cost; फिर कुल batch cost।

Script और उसी script की voice audition को अलग-अलग owner approval मिले। दोनों approval records ordered narration segments के exact canonical text से बने SHA-256 fingerprint से बंधे हैं; एक शब्द बदलने पर पुरानी मंजूरी अमान्य है।

एक approval सिर्फ इसी exact prepared batch को मंजूरी देता है। Price या setting बदले तो नई मंजूरी चाहिए। Timeout/uncertain state पर पहले job status देखें; blind retry, duplicate, hidden retake या replacement submission नहीं। किसी credit gate के fail होने पर खर्च से पहले रुकें।

Current owner output setting 360p और vertical 9:16 है। इसे हर manifest और final export में स्पष्ट रखें। 360p कम detail देता है; इसे platform reach का लाभ न बताएं। Resolution बदलना हो तो पहले owner preference और exact cost दोबारा review हों।

## 6. Edit और release QA

हर Reel पर:

- सभी अपेक्षित clips, क्रम, actual resolution, duration, file size और codecs जाँचें। पूरा video decode/playback integrity scan सफल हो। गलत ratio, corrupt/missing/short scene पर रोकें।
- पूरे वीडियो पर black/freeze/motion scan चलाएँ और हर scene के frames देखें। AI visual QA unavailable हो तो result pending रहे; उसे pass न लिखें। हाथ/चेहरा/prop टूटना, story mismatch, repeated frozen action, embedded text/logo/watermark या obvious generation defect release रोकते हैं।
- Subtitles phone preview में पढ़ें: Devanagari glyphs सही, दो lines से अधिक नहीं जहाँ संभव हो, safe area में, पर्याप्त contrast, सही scene timing, और कोई शब्द cut नहीं। Logo, scene counter या detail label तभी रखें जब readable और कहानी के लिए उपयोगी हो।
- Final MP4 को शुरुआत से अंत तक देखें और पूरी आवाज़ सुनें। Machine report owner playback की जगह नहीं लेती।
- Google Flow के 360p source clips को untouched रखें। केवल स्थानीय post-production में 720×1280 delivery copy बनाएँ: Video2X का general Real-ESRGAN model पहले विकल्प के रूप में चले, फिर 4× result को Lanczos से 720×1280 पर घटाएँ। Upscale captions, labels और wordmark जोड़ने से पहले हो; इससे post text delivery resolution पर साफ़ render होता है।
- Video2X उपलब्ध न हो, 120-second per-scene timeout पार हो या run fail हो तो FFmpeg Lanczos resize से 720p copy बन सकती है, पर report में `resize_only` लिखें। यह pixel dimensions बदलता है, खोई हुई native detail वापस नहीं बनाता। Flow source और हर intermediate अलग रखें; source को overwrite न करें। Local processing से service credits नहीं लगते, लेकिन machine time/power लगता है।
- हर scene का original और delivery frame आमने-सामने जाँचें: चेहरे, हाथ, आँखें, बाल, कपड़े, पतले props, subtitle edges, flicker, halos, ringing और false texture देखें। AI upscale में invented detail दिखे तो उस scene के लिए मूल 360p source चुनें; 720p label अपने-आप quality pass नहीं है। `upscale_report.json` में engine, model, source/output dimensions, hashes, fallback कारण और 0 service credits दर्ज हों।
- Caption, cover, relevant hashtags, IST posting experiment, एक natural engagement prompt, audio provenance, AI disclosure note जहाँ platform माँगे, और per-item QA report साथ दें।

कोई hard failure हो तो status `REJECTED / DO NOT PUBLISH`; review kit को final asset न कहें। Automated checks pass लेकिन human playback बाकी हो तो status `PENDING OWNER REVIEW / NOT PUBLISHABLE`. Publish approval हमेशा अलग manual owner action है।

## 7. One-pass operating promise

Factory का लक्ष्य first paid generation से पहले सारी editable चीज़ें lock करना है: story, script, voice, story structure, storyboard, prompts, settings और itemised cost। उसके बाद एक approved batch ही चलाएँ। Output में defect मिले तो रोकें, कारण और प्रभावित scene साफ़ बताएं; नया credit सिर्फ नई exact approval के बाद।

एक pass में premium quality की guarantee ईमानदारी से नहीं दी जा सकती—video models stochastic हैं और platform response audience पर निर्भर है। Factory की guarantee fail-closed process है: known-bad work को premium या publish-ready कहकर नहीं सौंपना।

## 8. सीखना और सुधारना

- हर प्रकाशित post के actual insights `data/performance_log.csv` में दर्ज करें; missing numbers न भरें।
- कम-से-कम पांच comparable measured posts के बिना format/slot को winner न घोषित करें। एक experiment में एक मुख्य variable बदलें: hook, story angle, edit pace, voice या slot।
- Platform guidance को hypothesis मानें। कोई prompt या score viral result की भविष्यवाणी नहीं है।

## 9. Resolution और local upscale की सीमा

Instagram की recommendation guidance में blurry/low-resolution creative एक avoidable quality issue है; 720p output इस कमी को घटाने का सस्ता packaging step है। यह Flow के 360p source को native 720p नहीं बनाता और recommendation, reach या retention की guarantee नहीं देता। YouTube भी discovery को viewer interest और watch performance से जोड़ता है; सिर्फ export resolution को growth strategy न मानें। Current factory इसलिए Flow generation को 360p पर lock करती है, local 720p derivative बनाती है, और detail quality को human review के बाद ही स्वीकारती है.

Local Video2X instructions and supported Windows builds: https://docs.video2x.org/installing/windows.html and https://github.com/k4yt3x/video2x. Video2X needs AVX2 CPU and Vulkan GPU for its precompiled build. FFmpeg's Lanczos scaler is the transparent no-credit fallback, not AI restoration: https://ffmpeg.org/ffmpeg-scaler.html.

