**Analysis:** The document is a project status README: overview, constraints, acceptance status, evidence directories, reproduction commands, model metrics, and remaining work. The “AI-style” content is mainly repetitive status reassurance, long undifferentiated evidence inventories, generic readiness statements, and promotional phrasing. Below is a cleaned English condensation that keeps verifiable facts, paths, commands, metrics, and risks. It is not a verbatim translation.

---

# MiniMind-Travel — Cleaned English Summary

## Overview

CUHK IERG4320 / IEMS5726A course project: domain SFT of the official MiniMind-3 (~64M dense) model to build a Mac-local offline travel-planning assistant.

Source repository: [tayang-cc/IEMS5726_26fall_tayang](https://github.com/tayang-cc/IEMS5726_26fall_tayang), default branch `main`. The repository contains source code, frontend/backend, dependency locks, documentation, figures, and experiment records, and preserves the original experiment history.

Not included in Git: model weights/recovery states, raw downloaded data, generated databases/task sets, the personal formal report, video, and local environment. Download or rebuild steps are in the documentation. Cloning the code does not provide the self-trained model; the model download link is still missing.

```bash
git clone https://github.com/tayang-cc/IEMS5726_26fall_tayang.git
cd IEMS5726_26fall_tayang
```

## Current Status

Formal SFT, Mac reload, independent evaluation, and local Web demo have been accepted. The formal report body is complete.

- Official MiniMind-3 starting point; 2000 examples / 2 epochs / 1000 effective updates; four inference/recovery versions preserved.
- On the 200-example independent test: 49/170 feasible tasks (28.8%); 23/30 correct infeasible refusals. The official baseline scores 0 under the current strict protocol. E3 improved correct refusals to 26/30 but gave no feasible-planning gain.
- Planner/Arena/Analytics, HTTP, live-model, 1440px desktop, and 390px mobile checks passed; 75 core and 5 request-parsing tests passed. Planning quality still has clear limitations.
- The 12-page English report PDF/DOCX was generated and page-checked locally. The VeriGuide receipt is pending user attachment.
- Model release, final video, course source ZIP reproduction, and submission are not complete. The remote instance is closed; no further cloud GPU is needed.
- Local demo: [http://127.0.0.1:8000](http://127.0.0.1:8000); restart with `make app`. First install/offline start: [DEPLOYMENT](docs/DEPLOYMENT.md).
- Initial three-POI example passed real SFT and independent validation: Palace Museum → National Museum of China → Summer Palace; snapshot tickets plus estimated transport total CNY 87.64, ending at 13:44. This is not an average-accuracy claim.

## Scope and Constraints

- Only full-parameter SFT from official `full_sft_768.pth`; no pretraining, no tokenizer training, no RL.
- Mac is for development and CPU/MPS inference; training only on authorized AutoDL.
- First version: Beijing, single person, one day, 2–4 POIs, about 100 POIs.
- Ticket and offline transport estimates only; no food or hotel; data snapshots and sample routes are not real-time information.

## Key Documentation and Evidence

- `docs/SOURCE_AUDIT.md`: sources, licenses, actual data, compatibility.
- `docs/PROGRESS.md`, `docs/IMPLEMENTATION_PLAN.md`: progress, acceptance, plan, directory structure, stage gates.
- `docs/DATA_CARD.md`, `docs/DATA_EDA.md`: data card, units, splits, token lengths, EDA and figures.
- `docs/AUTODL_SMOKE.md`, `docs/DIRECT_FORMAL_SFT.md`: AutoDL smoke/upload/training/recovery/Mac return; formal SFT record.
- `docs/MODEL_CARD_FORMAL_001.md`: model card, weight hashes, loading.
- `docs/EVALUATION.md`: evaluation protocol and results.
- `docs/DEPLOYMENT.md`, `docs/RECORDING_GUIDE.md`, `docs/DEMO_SCRIPT.md`, `docs/REPORT_BUILD.md`: local app, recording, demo script, report reproduction.
- `results/p0/`: fixed source metadata, file hashes, fields/rows, CPU/MPS outputs, protocol/mask/shift checks.
- `results/p1/`: rebuildable SQLite/data manifest, 498 tool-event replays, 120 mask/length checks, 39 tests.
- `results/p2_preparation/`: 59 regressions, 20 preparation tests, 120 mask/strict-load prechecks, 57-file upload manifest; CUDA and real training were not completed there.
- `results/p3_formal/`: formal 2000/200/200 data, 65 local/22 cloud preparation tests, full logs/CSV, Mac verification, four recovery-state checks, `acceptance.json`; historical pre-test P3 record.
- `results/p4_test/test-001/`: frozen identities, 800 real E0–E3 records, 2780 tool-event replays, metrics/CSV, failure analysis, PNG/SVG/PDF charts.
- `results/p5_app/`: build/HTTP/live-model/offline-block checks, desktop/mobile screenshots; earlier failures retained.
- `results/data_eda/eda-001/`: frozen data tables, native samples, 7 PNG/SVG figure groups, hashes and acceptance.
- `results/recording_readiness/recording-001/`: 2026-12-08 recording-readiness checks, live success/failure/comparison, browser rehearsal, MP4 export test; not the final video.
- `results/report/report-001/`: report figures, input/output hashes, denominator checks, footnotes, 12-page layout check; local PDF/DOCX under `output/report/report-001/`; personal cover information not in Git.
- Root `PROJECT_SPEC.md` and course PDF are requirement originals and remain unchanged.

## Mac Installation and Reproduction

The local `.venv` already exists: Python 3.12.16, torch 2.6.0, transformers 4.57.6, datasets 3.6.0, pydantic 2.11.5 (47 packages); full lock in `requirements-mac.lock`. The original P0 43-package lock is in `results/p0`.

To reinstall, from the project root:

```bash
UV_CACHE_DIR="$PWD/.cache/uv" uv venv --python 3.12 .venv
UV_CACHE_DIR="$PWD/.cache/uv" uv pip sync --python .venv/bin/python requirements-mac.lock
make download
make p0-verify
make p1-data
make p1-verify
```

`make download` only downloads the fixed-HF-revision official SFT weights and audit data. It does not download Agent-STAR weights or the 305MB flight table, does not train, and does not access paid services. Raw data and models go to `data/raw` and `models`, ignored by Git. MiniMind core code and tokenizer are vendored; first inference does not require cloning GitHub again.

Offline runs:

```bash
make smoke-cpu RUN_ID=local-check-01
make protocol-check RUN_ID=local-check-01
```

Use a new `RUN_ID` to preserve old records. CPU/MPS probes output the full prompt, raw generated tokens, real tool requests, latency, and sampling memory. Local inference is forced offline. Tool probes only parse requests; they do not execute travel planning. `protocol-check` checks the native loader, labels, and shift on a real-field fixture with a no-grad forward; it does not backpropagate or save training weights. `make compile` only checks Python syntax.

`collect_hf_metadata.py` is an audit tool and refuses to overwrite existing metadata by default; re-auditing requires a new `--output` directory. `make p0-verify` checks original P0 assets/evidence and updates the acceptance time only; it does not regenerate model effects.

## P1 Tools and Data Acceptance

```bash
make p1-data
make p1-verify
make demo-tools KIND=regular RUN_ID=my-demo
make demo-tools KIND=repair RUN_ID=my-demo
make demo-tools KIND=infeasible RUN_ID=my-demo
```

Expert demos execute shared tools and are labeled offline experts; they are not model-planning results. Amounts are in RMB cents. Transport is a contextual estimate; prices are fixed snapshots; zero prices were not verified in real time. The model/expert decides IDs; tools do not replace routes. Original budgets/time windows cannot be relaxed by the model. `search` adds an optional name query; there are still three tools.

P1 samples store native conversations only in `native_sft/train.jsonl` and `val.jsonl`; `task_id`/`split` are stored separately in metadata; test has no SFT trajectories. Fixed preprocessing does not change the official tokenizer/template. The longest P1 trajectory is 2761 tokens; `max_seq_len=3072`; no silent 768/1024 truncation. The data card keeps smoke limitations such as “all have must-visit names.” Formal `formal-v1` expands to 2000/200/200, longest 2781, and adds ordinary and exclusion requirements; training and test remain isolated.

## P2 Local Preparation

```bash
make p2-preflight   # preflight only, no training
make p2-tests       # 20 preparation tests; checkpoint is temporary synthetic state
make p2-verify      # verify existing upload bundle, incl. 59 local regressions and real unpack
```

Upload bundle: `output/autodl/minimind-travel-p2-smoke.tar.gz`, 126,827,709 bytes; SHA256 and 57-file manifest in `results/p2_preparation/transfer_receipt.json`. It contains official baseline and train/val; no test/oracle. It is not the course source ZIP. `make p2-bundle` is for first packaging and refuses to overwrite; after code changes, use a new `P2_BUNDLE`/`P2_RECEIPT` name.

Restricted training entry, full-state recovery, non-overwrite checkpoints, backup/Mac return, and val probes are implemented. P2 preparation config: `source_code/configs/sft_smoke.json`; candidate history files are retained. Mac/CPU/MPS training is prohibited by default; smoke mode is limited to 100 examples; formal mode has an explicit frozen-2000 configuration. Formal GPU SFT was completed. CUDA continuous/resume equivalence was not tested. The user explicitly skipped the independent 100-example smoke and set no budget cap; formal SFT was completed after checking `DIRECT_FORMAL_SFT.md`. P2 independent GPU smoke remains unexecuted and is not marked passed.

## Trained Model and Mac Re-verification

Model directory: `models/travel/formal-001/`. It preserves step0, step1, epoch1, and epoch2 inference and FP32 recovery weights, config/tokenizer, optimizer/scaler/RNG, exact source, environment, stdout, and event logs. Best inference file: `checkpoints/group001000_epoch02_batch0000/weights.pth`, 137,682,949 bytes, SHA256 `ceea0f994738811260ec229a19d8e199e190464a89801ee9c12ae1da7d71896e`. All weights are ignored by Git.

```bash
make p3-summary
make p3-checkpoints
make p3-val RUN_ID=formal-local-check-02
make p3-verify RUN_ID=formal-local-check-02
```

These commands only perform local analysis, loading, and inference; no training. Use a new `RUN_ID` to preserve old validation results. Real GPU val NLL fell from 0.694742 to 0.019217; returned weights on Mac CPU FP32 had NLL 0.019188; three first-call probes were parseable. These numbers do not replace task success rates; actual P4 result is 49/170, see `EVALUATION`. All 80 file hashes, four inference and four recovery model loads, and optimizer state for all 90 parameters passed; official base is unchanged.

Training process took 219.48 seconds. At the user-provided CNY 1.88/hour, that process period is about CNY 0.1146; from first SSH observation to training end is about CNY 3.4853, including preparation but excluding later return and earlier boot time. Final bill pending. P4 independent comparison and P5 demo are complete. Remaining: P6/P7 model link, full report/video, and course delivery; report/recording outlines are saved. No model/data release or remote push is authorized.

The course code package keeps `source_code/` and `application/`; trained model and video are submitted via external links/separately and not placed in the ZIP. Formal course deadline: 2026-12-17; exact time and submission entry must be checked on Blackboard.
