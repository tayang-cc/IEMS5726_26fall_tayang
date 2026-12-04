# P1 evidence index

This directory records local data/environment acceptance, not model task success.
No GPU rental, backward pass, optimizer step, SFT weight or LLM test inference ran.

- acceptance.json: phase decision, source/data hashes and explicit limitations.
- snapshot_manifest.json: all 335 source-row selection decisions, transformations,
  100 POIs / 9,900 estimated legs, raw/SQLite/logical hashes.
- dataset_manifest.json: 100 train / 20 val / 20 initial test, group assignments,
  per-file hashes; test is not written as SFT.
- split_replay_report.json: zero split overlaps, 498 actual tool-event replays,
  independent feasibility/proof checks. These are expert data, not LLM outputs.
- token_mask_report.json: all 120 train/val lengths, labels, shift and truncation
  checks; one longest-sample no-grad forward is not validation/training loss.
- sft_raw_example.json / sft_rendered_example.txt: actual native serialization.
- tool_demo_*.json: real expert-produced tool events, including failure/repair
  and proven infeasibility, explicitly labeled with their producer.
- unit_tests.txt / tests.json: all 39 boundary/integration/reproducibility tests.
- source_hashes.json: code/config/dependency fingerprint for this acceptance.

Full raw/processed/split files remain under ignored local data/. Recreate them
with `make download` and `make p1-data`. Never put model weights or recovery
checkpoints in the course source archive. See docs/DATA_CARD.md for attribution,
units, estimates and limits.
