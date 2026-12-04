# P5 local application evidence

2026-12-05 (Asia/Shanghai). **PASS** for built local Planner/Arena/Analytics,
actual HTTP/model inference, offline connection guard and desktop/mobile UI.
This does not complete the course report, video, model publication or submission.

| Record | What actually happened |
|---|---|
| `environment.json`, root requirements-app/analysis locks, frontend package-lock | Actual55 app packages, unchanged47 core versions,11 plotting packages,52 installed frontend packages; exact versions/licenses |
| `build.log`, `format.log` | Actual vue-tsc and production Vite build, formatted frontend sources |
| `build_issue.txt`, `environment_issue.json` | First Vite API-asset import failure and FastAPI native telemetry mismatch; actual fixes, no model/data changes |
| `http_verification.log`, `http-001/` | Initial health500; preserved failed attempt |
| `http-002/`, corresponding log | HTTP/compare/409 checks passed, but the two-stop live request and canonicalized development case failed; no success invented |
| `live_three_stops.json` | A different explicit three-stop request genuinely succeeded in5.0894s |
| `http-003/`, corresponding log | Full HTTP acceptancePASS, real official/SFT comparison, independent plan check |
| `offline_guard.json`, `offline_guard_002.json` | External Python socket/DNS guard active; deliberate control probe blocked. No actual model outbound request observed |
| `browser-001/`, `browser-002/` | Actual Chrome158 clicks and generated-result screenshots; final002 follows map-label improvement; both functionalPASS |
| `browser_verification*.log` | Browser acceptance outputs, local/data page network requests, no JS/HTTP failures |
| `acceptance.json`, `source_hashes.json`, `checksums.json` | Combined acceptance, actual implementation/build identities and artifact hashes |

The initial three-stop demonstration request is chosen from an observed success,
not claimed as representative average performance: Beijing,09:00–18:00,¥300,
culture, three stops. The model selected **故宫博物院 → 中国国家博物馆 → 颐和园**;
snapshot tickets¥30 + estimated transport¥57.64 = ¥87.64, finish13:44. Earlier
communication mistakenly named the third stop 天坛; original IDs/data are unchanged
and the actual name above is authoritative. Failed two-stop traces remain saved.
Independent feasible success is49/170, not100%; see test-001.

Final screenshots are1440px desktop Planner live/Arena replay/Analytics and390px
mobile Planner. Browser replay task`task-097cdac286e54f06` is explicitly labelled
REPLAY; it is a selected successful E2 saved task with an actual failed E1 output.
The live screenshot separately generated a new SFT result through the real API.
No mock tools, hidden expert routing or test oracle was used by Live.

Browser connector timeouts were handled with an isolated temporary Chrome profile
via localhost DevTools, without personal browser sessions. The browser observed
only localhost and inline data requests; the Python guard has process scope,
not an OS-wide network-audit claim. Final screenshots were visually inspected.

Original runtime Vue license copies are in
`application/frontend/THIRD_PARTY_LICENSES.txt`. Startup and implementation limits
are documented in [DEPLOYMENT](../../docs/DEPLOYMENT.md) and
[application README](../../application/README.md). No AutoDL restart, extra SFT,
model/data publication or remote push occurred.

## Data EDA extension / 2026-12-05

`browser-003` checks the first EDA build; `browser-004` verifies the final formatted
build. Both preserve actual Planner/Arena regression and all three data tabs with
seven SVG figures. Desktop1440px/mobile390px, no page exceptions, HTTP errors or
unexpected external requests. New screenshots include source/process, requests,
training representation and mobile data views. The original acceptance remains
historical; consolidated new evidence is in
`results/data_eda/eda-001/acceptance.json`, with85 tests,26 byte-identical rebuilt
artifacts and unchanged frozen source/data. See [DATA_EDA](../../docs/DATA_EDA.md).
