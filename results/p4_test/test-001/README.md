# test-001: completed independent task evaluation

2026-12-05 (Asia/Shanghai). Technical acceptance **PASS** means all locked tasks,
raw outputs, replay and integrity checks completed. It is not an accuracy target.
No further SFT, cloud GPU, test-tuned prompt or controller change was used.

| Mode | Feasible success | Correct infeasible refusal | All correct | Mean / P95 seconds |
|---|---:|---:|---:|---:|
| E0 offline expert | 170/170 | 30/30 | 200/200 | 0.0028 / 0.0126 |
| E1 official MiniMind | 0/170 | 0/30 | 0/200 | 3.2296 / 7.1905 |
| E2 formal-001 | 49/170 | 23/30 | 72/200 | 7.8411 / 9.3680 |
| E3 E2 + system finalization | 49/170 | 26/30 | 75/200 | 7.8415 / 9.3683 |

E0 is an expert over request-derived candidates, not an LLM result. E3 reuses E2
traces and only finalizes already observed valid tool evidence; its three gains
are refusals, with no additional feasible itinerary. Failures stay in denominators.
Latency excludes loading and warmup. Results apply to this synthetic fixed Beijing
snapshot and strict native tool/final-JSON protocol, not general travel ability.

- `frozen.json`, `source_snapshot/`: exact protocol, 75 source/config/lock hashes
  and copies, task IDs, data/weight identity, Git commit
  `a7a4311f777fc8ac6cd3f0b286ff4d6160c30e7c` (clean when frozen).
- `runtime/`: actual CPU FP32 load and 8-token warmup records.
- `tasks/E0`–`E3`, `per_task.jsonl`: all 800 genuine traces, prompts, generated
  IDs/text, tool events, final answers and independent assessments.
- `run_stdout.jsonl`, `run_stderr.txt`: actual process output; exit code0 observed.
- `metrics.json`, `summary.csv`: explicit denominators, validity, constraints,
  latency, call/token counts, terminations and strata. Oracle used only posthoc.
- `failure_analysis.json`: observed examples and non-exclusive task incidence;
  E2 has112 tasks with visit-count violations. Feasible success by stop count is
  22/68 (two),15/56 (three),12/46 (four).
- `figures/`: real training history, independent success and latency PNG/SVG/PDF.
- `verify_artifacts.py`, `acceptance.json`: 2780 tool events replayed using
  original model arguments, 800 finals reassessed, 400 initial model prompts
  checked for hidden IDs/oracle, source copies and actual SQLite/weights verified.
- `checksums.json`: artifact hashes; itself excluded to avoid recursive hashing.

Frozen identity:
`ab22b954dcd424375eac994bd4a0543a3e8d842a35784a928df92f42786894fd`.
Data and model details: [evaluation protocol](../../../docs/EVALUATION.md),
[model card](../../../docs/MODEL_CARD_FORMAL_001.md).
