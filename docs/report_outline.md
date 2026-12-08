# Report outline — draft, not a submission

Working title: **MiniMind-Travel: Local Constraint-Aware Day Trip Planning through Domain SFT**.
Course: IERG4320 / IEMS5726A, 2026–27. Group number, member names, exact
This is the historical outline. The completed 12-page report and its verification records are described in REPORT_BUILD.md. The user confirmed no additional tool-use disclosure requirements; the signed VeriGuide receipt will be supplied later. The precise Blackboard deadline time remains unconfirmed.
No signature, VeriGuide receipt, model publication or course submission is implied.

## 1. Problem definition

Can a roughly 64M-parameter model, fine-tuned from the official MiniMind-3 SFT
checkpoint, execute a small travel-tool workflow on an M1 Mac without an online
LLM or a remote GPU at inference time? Define the scope as one visitor, one day
in Beijing, 2–4 attractions; immutable budget and time, optional required/excluded
attractions, and soft interests. Count only attraction tickets and estimated
inter-attraction transport. Exclude hotels, meals, bookings and real navigation.

State the hypothesis before outcomes: domain SFT may improve protocol use and
constraint handling over the same official model/controller, while low
teacher-forced validation loss alone is insufficient evidence of task success.

## 2. Data science pipeline

- Sources and licenses: pinned MiniMind code/weights, ChinaTravel-Sandbox
  2026.08.2 POIs, Agent-STAR synthesis methodology only. Cite SOURCE_AUDIT and
  THIRD_PARTY_NOTICES, including changes and missing provenance/freshness/CRS.
- Cleaning: 335 Beijing source rows, a fixed central candidate pool, then 100
  POIs (55 culture, 32 nature, 13 art). Convert yuan to integer cents and hours
  to minutes; preserve 68 unverified zero ticket prices. Explain 9900 explicitly
  estimated transport legs and the first/last-mile exclusion.
- Task synthesis: request constraints → grouped split/initial-heldout protection
  → deterministic expert feasibility → language/repair augmentation → actual
  tools → independent validator → native conversations. State what the expert
  candidate search can and cannot prove; global infeasibility uses a lower bound.
- Frozen formal-v1: 2000 train/200 val/200 test tasks, test without SFT answers.
  Training kinds 1400 regular/300 repair/300 proven infeasible. Report ordinary
  and exclusion coverage, zero overlap checks, byte-identical regeneration,
  8690 tool events replayed and 2200 role-mask checks.
- Native data representation: system tools/tool_calls serialized as the pinned
  loader expects, fixed empty thinking, assistant-only labels including EOS,
  actual shifted-CE verification. Maximum formal trajectory 2781 tokens means
  3072, rather than an untested 768/1024 assumption.

Planned figures: pipeline diagram, actual category/split/token distributions,
one genuine raw/rendered trajectory, source/cleaning tables. Existing evidence:
results/p0, results/p1, results/p3_formal and DATA_CARD.md.

## 3. Modeling and evaluation

Explain why the pinned official Dense full_sft is the only starting point;
63,912,192 unique parameters, unchanged architecture/tokenizer/template,
full-parameter SFT only. No pretraining, RL or teacher API.

Actual formal-001: batch4, 3072, 2 epochs, LR1e-5, seed42, native BF16 on an
RTX4090 24GB. 1000 actual updates, 12,288,000 compute tokens, 1,419,690 supervised
tokens, no overflow; process219.4805s, peak allocated7,044,913,664bytes.
GPU val NLL0.694742→0.019217; selected epoch2; returned Mac CPU val NLL0.019188.
Four inference/FP32 recovery versions and all80 backup files verified locally.
Report the source/data/model hashes and exact environment from the model card.

Use actual training_loss figures. Process-interval estimated cost≈¥0.1146 is
not the complete rental cost; actual opening time and invoice are unavailable.

Independent results are populated **only from final test-001 metrics**:
E0 offline expert, E1 official, E2 SFT, E3 E2 plus labelled system finalization.
170 feasible/30 proven-infeasible requests; fixed greedy CPU/FP32 controller,
5-tool/1536-generated-token limits. Preserve failures in denominators and report
feasible success, correct refusal, protocol/argument validity, constraints,
latency mean/median/P95, strata and observed failure cases. E3 is a system effect,
not additional SFT performance. Actual E1 feasible/refusal is0/170 and0/30;
E2 is49/170 and23/30; E3 is49/170 and26/30. E2 mean/P95 is7.8411/9.3680s.
Development-val6 outcomes are not final test scores. Preserve112/200 tasks with
visit-count violations and the other actual failures; do not hide them behind NLL.

## 4. System architecture and UI/UX

Vue/Vite → localhost FastAPI → shared MiniMind adapter → native parser → typed
tools/SQLite → independent validator; real logs feed replay and analytics.
The live runtime must not call the expert solver or consume test references.
Explain serial inference/model caching and the separation of inference,
application and plotting dependencies.

Use actual P5 screenshots at`results/p5_app/browser-002/`, not mockups: Planner request/route/map/tool trace;
Arena explicitly labelled live and replay; Dataset/Training Analytics from
saved records. A schematic map must not be described as road navigation.
Describe explicit-field parsing and review before a canonical request is sent;
it extracts input constraints, not a route or hidden answer.

## 5. Challenges — at most four

1. Training/inference protocol consistency: serialized native fields, role masks,
   shift, empty thinking and adequate sequence length.
2. Honest task/environment construction: units, static prices/estimated transport,
   independent solver/validator and grouped leakage protection.
3. Reproducible low-cost execution and artifact retention: actual image mismatch,
   dependency timeouts/download integrity, precise runtime records and four
   immutable inference/recovery versions returned to Mac.
4. Small-model generalization: contrast token loss with actual multi-turn failures
   (counts, time formatting, repeated calls, unsupported tools/refusals). Final
   discussion must use the observed independent results, including no improvement
   where applicable; do not assert that SFT always succeeds.

## 6. References and submission artifacts

Primary pinned repositories/cards and licenses are listed in SOURCE_AUDIT and
THIRD_PARTY_NOTICES. Include PyTorch, Transformers, Datasets, Pydantic, FastAPI,
Vue/Vite, Matplotlib and actual versions/uses. Distinguish original wrappers,
environment, synthesis, controller and app work from vendored MiniMind.

The eventual code ZIP must contain source_code/ and application/, reproduction
instructions and actual evidence; exclude weights/resume states/video/.venv/cache.
The authorized model download URL and loading verification are still required;
do not invent a link. The report PDF must attach the genuinely signed VeriGuide
receipt. One member submits once as assignment1; no automated submission/signature.
Video must be GroupX.mp4/m4a, ≤10min with more than half actual demo.
