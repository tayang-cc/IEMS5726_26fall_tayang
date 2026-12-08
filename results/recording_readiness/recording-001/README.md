# User recording readiness / recording-001

Checked2026-12-08, Asia/Shanghai. **TECHNICAL_READY** means the local assets,
real application paths and recording materials are ready for the user to record.
It does not mean a final video has been created, the user's microphone works or
the whole course submission is complete.

- [User recording guide](../../../docs/RECORDING_GUIDE.md): startup, read-only
  preflight, actual success/failure/compare cases, Mac recording and MP4 export.
- [Click-by-click narration](../../../docs/DEMO_SCRIPT.md): planned8:30 workflow,
  planned6:50 real application operation. Final timing is unmeasured until recorded.
- `recording_preflight.json`: model/database/data hashes, original75 frozen source
  files, saved EDA/evaluation integrity and19 local GET responses; no inference.
- `http/`: actual HTTP, live official/SFT comparison and independent validation.
- `live_two_stop.json`: real two-stop failure, full model/tool output.
- `browser_rehearsal.json`, `planner_live_failure.png`, `arena_live_compare.png`:
  actual UI clicks and visible failures, followed by same-input LIVE comparison.
- `results/p5_app/browser-005/`: full Planner/Replay/EDA/metrics/desktop/mobile
  acceptance; no page exceptions, HTTP errors or external page requests observed.
- `helper_tests.json/log`: seven request/preflight helper tests.
- `video_export_check.json`: native avconvert exported a two-second synthetic
  color-and-tone MOV to an MP4 with one video and one audio track. It is an export
  test only, not a project demonstration. The Swift fixture/probe sources are
  retained under `conversion_fixture/`; actual synthetic media stay ignored in
  `results/local/recording-export-fixture-001/`.
- `acceptance.json`: consolidated scope, passed technical checks and manual gaps.
- `checksums.json`: hashes of this evidence; historicalP3/P4/P5 records unchanged.

User actions still needed: actual group/member information; allow/test screen
capture and selected microphone; record and preview the real MP4; verify duration,
readable text, audible narration and >50% actual application demonstration.
Report/source archive/model-download link/VeriGuide are separate pending deliverables.
No AutoDL restart, training, independent-test rerun or publication was performed.
