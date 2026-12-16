# BINA SHOR KE v4 — स्थानीय Creator Factory

यह दस्तावेज़ स्थानीय Google Flow Reel workflow के ऑपरेटर steps बताता है। `data/flow_story_manifest.json` हर Reel का source of truth है। Narration segments और visual scenes स्वतंत्र, stable IDs से mapped रहते हैं; scenes, segments, शब्दों और runtime की कोई स्थायी संख्या नहीं है। इस दस्तावेज़ या CI को किसी Reel की owner approval मानना गलत होगा।

## एक entry point

Repository root से PowerShell में:

```powershell
.\scripts\BSK-Flow.ps1 setup
.\scripts\BSK-Flow.ps1 doctor
.\scripts\BSK-Flow.ps1 validate -ReelId <reel_id>
.\scripts\BSK-Flow.ps1 start -ReelId <reel_id>
.\scripts\BSK-Flow.ps1 status -RunDir output\google_flow\<run_id>
.\scripts\BSK-Flow.ps1 validate -RunDir output\google_flow\<run_id>
.\scripts\BSK-Flow.ps1 finalize -RunDir output\google_flow\<run_id>
```

- `setup` केवल स्थानीय Python requirements, Node/npm, FFmpeg/FFprobe, browser और fonts तैयार करता है। यह Inaya TTS या ASR model install/download नहीं करता।
- `doctor` dependency और MCP config अलग-अलग जाँचता है। वह `CODEX_HOME/config.toml` (यदि `CODEX_HOME` सेट है), `$HOME/.codex/config.toml` और trusted repository `.codex/config.toml` को Python `tomllib` से पढ़कर `[mcp_servers.flow_mcp]` तथा `google-flow-browser-mcp` का supported `cmd.exe` या `npx` launcher पहचानता है। Output केवल source labels और safe status देता है; environment values, credentials और config values नहीं छापता। TOML entry से live server health या Google sign-in प्रमाणित नहीं होता; वह connected client के `flow_status` से अलग जाँचें।
- `validate` source manifest, adaptive mappings, scorecard, approvals और brand lock पढ़ता है। Fail होने पर `start` यहीं रुकता है।
- `start`/`prepare` का एकमात्र बाहरी प्रभाव local `output/` में prompts और handoffs बनाना है। यह generation job submit नहीं करता।
- `status` local receipt ledger और downloaded files पढ़ता है। Remote queue को स्थानीय CLI कभी खाली नहीं मानता; उसे MCP `flow_status` से जाँचें।
- `finalize` live batch receipt, सभी recorded Flow jobs का `complete` status, exact human recordings और hash-bound owner approvals के बिना बंद रहेगा।

## Flow cost और job safety

Prompt export प्रत्येक visual scene के exact prompt hash के साथ `flow_cost_approval.json` बनाता है। Visible Flow UI से model ID/name, duration और exact cost भरें; ratio `9:16`, resolution `360p`, output count `1` brand lock है। कुल लागत सभी अलग scene estimates का जोड़ होनी चाहिए। Owner review के बाद:

```powershell
.\scripts\BSK-Flow.ps1 batch-fingerprint -RunDir output\google_flow\<run_id>
# ऊपर मिला SHA-256 flow_cost_approval.json के batch_fingerprint_sha256 में दर्ज करें।
# केवल UI की सभी settings और कुल लागत जाँचकर owner_approved=true तथा IST समय दर्ज करें।
.\scripts\BSK-Flow.ps1 validate-batch -RunDir output\google_flow\<run_id>
```

हर नया run `flow_job_ledger.json` में सभी scenes को `not_submitted` से शुरू करता है। Live MCP generation अलग से, केवल verified batch और explicit owner approval के बाद होती है। MCP से मिला exact job ID और remote status लौटने के बाद receipt दर्ज करें:

```powershell
.\scripts\BSK-Flow.ps1 record-job -RunDir output\google_flow\<run_id> -SceneId <scene_id> -JobId <flow_job_id> -JobStatus queued
```

एक scene के लिए दूसरा ID या failed job का retry ledger से अनुमति नहीं पाता। Timeout/uncertain submission में `mark-uncertain` चलाएँ, live queue में उसी scene का पहले से बना job खोजें, और केवल उस existing ID के साथ `resolve-uncertain` चलाएँ। नया generation job कभी न मानें। `flow_wait`/`flow_status` remote state पढ़ते हैं; स्थानीय ledger में उसी ID का observed status manually record करें।

## Human narration / Descript handoff

हर run में `narration_recordings/README.txt`, `descript_handoff.md`, `descript_handoff.json` और खाली `descript_transcript_review.json` exact segment text, subtitle text और stable IDs देते हैं। Factory में Descript MCP/API connected नहीं है; ये honest file handoffs हैं। Human recording को WAV/अनुमत audio format में डालें, source manifest वाले exact approved script से मिलाएँ, फिर pipeline की hash/decode और अलग owner listen-through approval पूरा करें। यदि Descript transcript export चुनें, तो उसे segment-wise JSON template में manually भरकर `BSK-Flow.ps1 descript-validate -RunDir <run_id>` चलाएँ। यह शब्दों की तुलना करता है; pronunciation, human voice quality या साफ audio प्रमाणित नहीं करता। Descript में import या AI edit स्वतः न करें: service usage आपके plan के minutes/credits पर निर्भर है। [Official Descript API docs](https://www.descript.com/api) के अनुसार transcript export उपलब्ध है, पर rendered media का सीधा API export अभी समर्थित नहीं है।

## Metricool और actual analytics

`metricool_draft_handoff.csv` केवल local draft है (`auto_schedule=false`, `auto_publish=false`); इसे Metricool में owner manually import/edit कर सकता है। इस local factory में Metricool API/MCP connected नहीं है और account plan/network connection verify नहीं हुआ। [Official Metricool guide](https://help.metricool.com/basic-guide-for-api-integration-r97af) के अनुसार API access Advanced/Custom plans तक सीमित है और token के साथ `userId`/`blogId` माँगती है। Metricool का hosted MCP अलग है और किसी भी plan पर उपलब्ध है, पर यह local tool set में जुड़ा नहीं है ([official MCP/API comparison](https://help.metricool.com/mcp-vs-api-access-what-is-the-difference-5y3ib)). इस code में API token नहीं रखा जाता और कोई Metricool request या schedule/publish call नहीं होती.

Metricool से actual metrics export करें, columns को `data/performance_log.csv` schema के normalized header में map करें। `source` में वास्तविक network label जैसे `metricool:instagram` या `metricool:facebook` दें; इससे एक ही Reel के अलग network आँकड़े गड्डमड्ड नहीं होंगे। फिर import करें:

```powershell
.\scripts\BSK-Flow.ps1 metricool-template
.\scripts\BSK-Flow.ps1 metricool-import -CsvPath output\metricool_export_normalized.csv
```

Importer केवल timezone-सहित observed timestamp और दिए गए numeric values स्वीकारता है, duplicates skip करता है, conflicting duplicate पर file नहीं बदलता और actual CSV के बिना कोई metric नहीं बनाता। वह normalized import को `producer.py` की existing performance feedback table में जोड़ता है। पांच measured posts से कम पर posting-slot policy बदलना अभी भी उचित नहीं है।

## Optional creator tools

Flow Reel entry point किसी Creative Claw, Runway, Higgsfield या vidIQ connector को invoke नहीं करता। ये required dependencies नहीं हैं और किसी failed Flow job, story prompt या local QA का automatic replacement नहीं बनेंगे। किसी अलग owner-led use में paid generation/editing से पहले उसका exact cost और output review करें; locally approved source, licence/provenance और manifest review के बिना उस output को production asset न मानें। Trend/research tools केवल ideas के लिए हैं: actual audience metrics फिर भी observed platform/Metricool exports से ही दर्ज हों।

## PR और वास्तविक limits

GitHub Actions compile, unit tests, offline schema और workflow YAML जाँचता है। CI browser sign-in, Google Flow output, external service linkage, Descript operation, Metricool account/network connection, human audio quality, visual motion, phone playback या social publishing प्रमाणित नहीं कर सकता। Facebook/Instagram publishing और scheduling इस pipeline से बंद हैं; अंतिम post manual owner action है।

यह entry point अभी Google Flow Reels के लिए है। Repository में पुराना weekly `producer.py`/Kaggle recovery path भी मौजूद है; वह Reel manifest/Flow approval workflow का हिस्सा नहीं है और सामान्य Flow preparation से invoke नहीं होता। Carousel creation का पुराना अलग path भी अभी इसी Reel manifest में migrate नहीं हुआ है। इस सीमा को `v4 all-content unified` कहकर छिपाया नहीं गया है।
