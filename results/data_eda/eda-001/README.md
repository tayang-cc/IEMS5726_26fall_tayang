# Frozen-data EDA / eda-001

2026-12-05, Asia/Shanghai. Descriptive post-training analysis of
`beijing-100-v1` and `formal-v1` (seed42). See the Chinese narrative and figure
interpretation in [DATA_EDA.md](../../../docs/DATA_EDA.md).

Attribution: Jie-Jing Shao and coauthors / ChinaTravel contributors,
ChinaTravel-Sandbox, release2026.08.2, revision
`885c7dad143bf040238ddca263f4788d582ee0f4`.
[Pinned source](https://huggingface.co/datasets/LAMDA-NeSy/ChinaTravel-Sandbox/tree/885c7dad143bf040238ddca263f4788d582ee0f4),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Project changes: scoped Beijing selection, category mapping, exact cents/minutes,
estimated transport, synthetic requests and expert tool trajectories; see
[third-party notices](../../../THIRD_PARTY_NOTICES.md). No endorsement implied.
Static values do not prove current tickets/opening times or navigation accuracy.

- `summary.json`: provenance, quality, cleaning counts and split/tool/token summaries.
- Seven CSVs: source335, decisions335, POIs100, public requests2400, token statistics2200,
  expert tool events8690, one-example token mask3072. No test oracle export.
- `native_sft_example.json`: a real train example after loader normalization of
  optional fields. `native_rendered_example.txt` is its unchanged official template
  rendering; `representation.json` explains its actual roles and supervision.
- `figures/`: seven figure sets in PNG and SVG, with counts/units/captions.
- `manifest.json`: input, code and collected-artifact hashes.
- `figure_manifest.json`: plotting-input and all14 figure hashes.
- `historical_integrity.json`: original75 frozen files preserved; no model training.
- `checks/`: actual tests, HTTP checks and independent byte-for-byte reconstruction.
- `acceptance.json`: consolidated evidence and technical acceptance.

Use `make data-eda-verify` to check this run. To reconstruct, choose a new
`EDA_RUN` directory and execute `data-eda`, `data-eda-plots`, `data-eda-verify`.
Earlier outputs are preserved; these commands do not train or load model weights.
