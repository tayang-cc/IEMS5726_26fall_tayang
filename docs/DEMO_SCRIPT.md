# Demo recording plan — not a recorded video

Target duration 8–9 minutes, with at least 5 minutes of actual application use.
Group number and file name remain unassigned. P5 acceptance has passed; record
using locally available weights/data/assets and the actual saved records.

| Planned segment | Content and evidence |
|---|---|
| 0:00–0:40 | Problem, 64M local model, Beijing one-day constraints, SFT-only scope |
| 0:40–1:25 | Real data pipeline, source/license, units, frozen splits, native mask/3072 check |
| 1:25–3:35 | Planner: review a request, select Travel-SFT, run live, show actual calls, independent checks, map/order/cost. Use a genuinely successful case observed in P5, no expert replacement |
| 3:35–5:15 | Arena: same input official/SFT live comparison; explain an actual failure. If using saved test output, keep REPLAY label visible and say it is replay |
| 5:15–6:55 | Analytics: actual 100 POIs, splits, training curve, independent denominators and CPU latency. Explain E0 and E3 attribution; show a real failed trace |
| 6:55–8:20 | Four key challenges, static/estimated data limits, weights/reproducibility, realistic conclusion from actual results |

Before recording, check text legibility, window size, audio and successful local
startup; keep raw model/tool outputs available. Do not claim live traffic/current
prices, hide failures, replace model routes with an expert, or describe token NLL
as planning accuracy. Do not publish model/data/video or submit the course files
without explicit user authorization. Final video must be ≤10min and the actual
demo must exceed half, as required by the course PDF.

Observed cases available for recording: initial Planner3-stop/culture/¥300,
09:00–18:00 genuinely yields故宫博物院→中国国家博物馆→颐和园,¥87.64,finish13:44.
The otherwise similar2-stop request genuinely fails visit count; keep that visible
when discussing limitations. Arena replay`task-097cdac286e54f06` shows saved official
failure versus SFT success, explicitly REPLAY. Independent results remain49/170
feasible and23/30 refusal for SFT, rather than treating the chosen success as100%.
