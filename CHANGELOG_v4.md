# BINA SHOR KE v4 — Creator OS and Flow-first consolidation

**Merged to main:** 13 December 2026  
**PR:** #33  
**Merge commit:** `a58fb78dd13df114401365ceb8222b167623cde8`

## Included

- Added the Creator Operating System v4, structured brand profile and a six-scene editorial pilot.
- Separated Google Flow story input (`data/flow_story_manifest.json`) from legacy Wan2.2/Kaggle job state (`data/pending_gpu_job.json`).
- Changed the Flow prompt-export default to the dedicated Flow story manifest while retaining the old `--pending` CLI alias for compatibility.
- Updated Hindi/English operator guides, agent instructions and project status to one Flow-first source of truth.
- Removed scheduled triggers from GPU/Kaggle polling and Telegram owner-feedback sync. Both remain manually runnable.
- Closed 12 stale prototype PRs (#10–13, #17–18, #22–27); historical branches were not deleted.
- Kept the repository Public as requested.

## Verification

- Latest GitHub Actions offline quality gate: PASS.
- 145 tests passed.
- Python compile: PASS.
- Workflow YAML validation: PASS.

Live Google Flow generation, current credit cost, Hindi audio playback, final phone QA and Meta publication have not been performed by this merge.
