# formal-001 evidence index

Recorded on 2026-12-05 (Asia/Shanghai). **Technical acceptance: PASS** for formal
SFT, complete backup return, and Mac validation. This is not an end-to-end task
success claim or completion of the course project. The final cloud invoice is
unavailable. The user reported shutting down the instance after the full return.

| Evidence | Meaning |
|---|---|
| `dataset_manifest.json`, `data_verification.json`, `initial_heldout_protection.json`, `reproducibility.json` | Frozen formal-v1: 2000 train / 200 val / 200 test requests, grouped isolation, 8690 real tool events replayed, byte-identical regeneration |
| `token_mask_report.json`, `sft_raw_example.json`, `sft_rendered_example.txt`, `local_preflight.json` | 2200 supervised rows, unchanged native protocol, correct masks/shift, no truncation at 3072 |
| `transfer_receipt.json`, `upload_plan.json` | Actual formal code/data/baseline upload and hashes; train/val only |
| `current_remote_dependencies.json`, `install_error_diagnosis.json` | Historical incomplete installation and timeout diagnosis; superseded by the verified environment below |
| `ready.json`, `light-travel-remaining-download-v4.log`, `light-travel-final-install-report.json`, `light-travel-installed-packages.json` | Server dependency downloads, original wheel hashes and installation records |
| `environment_verified.json`, `preflight_cuda.json`, `cloud_preparation_tests.txt` | Complete 61-package Linux environment, RTX4090/BF16 and real CUDA forward; 22 preparation tests |
| `tests_after_download_fix.json`, `unit_tests_after_download_fix.txt` | 65 actual local tests, including four concurrent-download regressions using synthetic bytes |
| `train_config.json`, `process_record.json`, `events.jsonl`, `status.json`, `cloud_summary.json` | Exact configuration, process argv/start/end/exit, all 1000 updates and four validations/checkpoints |
| `training_metrics.json`, `training_steps.csv` | Derived actual losses, compute tokens, step timing, peak memory and partial-interval cost estimates |
| `persistent_backup_receipt.json`, `mac_backup_verification.json`, `local_artifacts.json` | Independent persistent backup, all 80 returned source files hashed, final local paths |
| `mac_validation.json` | Actual Mac CPU FP32 NLL on all 200 val rows and three qualitative first-call probes, with raw input/output |
| `acceptance.json` | All four inference and four recovery models strictly loaded; optimizer states checked; official base unchanged |
| `source_hashes.json` | Post-training analysis/verification source, configuration and dependency-lock hashes; training code itself remains pinned separately |

Complete model files are local at `models/travel/formal-001/`, ignored by Git.
Four checkpoint versions (group 0, 1, 500, 1000) each retain `weights.pth` and
`resume.pth`. The best trained inference file is
`checkpoints/group001000_epoch02_batch0000/weights.pth`, SHA256
`ceea0f994738811260ec229a19d8e199e190464a89801ee9c12ae1da7d71896e`.
The original backup manifest covers the 80 files returned from the server;
local verification receipts are additional files, without altering that manifest.

Training used source package commit
`25e08bcaf224fa7f012de6e10e15c2034e1e0850`; the exact runtime code, tokenizer,
locks, stdout and environment evidence are also retained inside the model run.
The post-training verifier and summary helper are recorded in a later local Git
commit. No model or data has been published or pushed remotely.

GPU val NLL was 0.694742 at the official start and 0.019217 at the selected
epoch 2. Mac val NLL is 0.019188189340436947. The three valid first calls are
qualitative probes, not three successful travel plans. Full E0–E3 test results,
CUDA continuous/resumed training equivalence and the complete cloud invoice
are not available in this P3 record. Invoice estimates cover explicitly bounded
observed intervals only; 0.1146 yuan is not the total rental bill.

See [model card](../../docs/MODEL_CARD_FORMAL_001.md),
[experiment ledger](../../docs/EXPERIMENTS.md), and
[progress](../../docs/PROGRESS.md).

Subsequent stages have now run: [test-001](../p4_test/test-001/README.md) records
the actual independent evaluation (SFT49/170 feasible,23/30 correct refusal), and
[P5](../p5_app/README.md) records the real local Web demo. The original P3 JSON
receipts retain their historical scope and have not been rewritten as test results.
