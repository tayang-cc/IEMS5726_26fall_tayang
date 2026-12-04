# Third-party sources and attribution

Audit date: 2026-12-04. Exact revisions and per-file hashes are recorded in
`source_code/configs/sources.lock.json` and `results/p0/`.

## MiniMind

Source: [jingyaogong/minimind](https://github.com/jingyaogong/minimind),
commit `96de8920ad12d888fb5c1c8ab4a42065f4c2ed98`, by jingyaogong and contributors.
Selected source files and the tokenizer are preserved without edits in
`source_code/vendor/minimind/`. Their Apache License 2.0 is included verbatim at
`source_code/vendor/minimind/LICENSE`. Project wrappers are outside that directory.
The source inventory contains no separate upstream NOTICE file at this commit.

Official baseline weights: `jingyaogong/minimind-3-pytorch`, revision
`edba70ec15e06bc4280fbb96ac3383d73a7eab91`; the model card declares Apache-2.0.
These official weights are the unchanged starting point. Project run `formal-001`
was produced by full-parameter domain SFT on 2026-12-05; its provenance and limits
are recorded in `docs/MODEL_CARD_FORMAL_001.md`. General MiniMind training datasets have mixed license
metadata (Apache-2.0 / CC-BY-NC-2.0) and are not incorporated into training here.

## ChinaTravel

Jie-Jing Shao and coauthors / ChinaTravel contributors,
“ChinaTravel: An Open-Ended Travel Planning Benchmark with Compositional Constraint
Validation for Language Agents”, ICLR 2026.

- [Official code](https://github.com/LAMDA-NeSy/ChinaTravel): MIT license.
- [Query dataset](https://huggingface.co/datasets/LAMDA-NeSy/ChinaTravel): CC BY 4.0.
- [Sandbox dataset](https://huggingface.co/datasets/LAMDA-NeSy/ChinaTravel-Sandbox):
  CC BY 4.0, release 2026.08.2.
- [License](https://creativecommons.org/licenses/by/4.0/).

Raw downloads remain unchanged. P0 profiles and the single serialization fixture
select public rows and summarize their fields. P1 now selects 100 Beijing POIs,
converts yuan/hours to integer cents/minutes, maps categories, estimates transport,
and builds synthetic requests/expert trajectories. These project changes and all
source-row provenance are documented in docs/DATA_CARD.md and the P1 manifests.
This attribution does not imply endorsement. Snapshot values do not establish
current prices, opening times or navigation accuracy.

## Agent-STAR (method reference only)

Xixi Wu and coauthors, “Demystifying Reinforcement Learning for Long-Horizon
Tool-Using Agents: A Comprehensive Recipe”, 2026.
[Official project](https://github.com/WxxShirley/Agent-STAR).

The synthesis order and feasibility-checking ideas are referenced. Root-level
code licensing is not established by the licenses under RL/. Data cards declare
MIT, while SFT model cards declare `other`; these are separate artifacts.
Agent-STAR code is not vendored or used in our application/training, its weights
are not downloaded, and its long-horizon queries are not our training data.
Ignored local audit snapshots are not part of the distributable source package.

## Python dependencies

Exact versions are in `requirements-mac.lock`, `requirements-linux.lock`,
`requirements-app.lock` and `requirements-analysis.lock`; frontend versions and
integrity values are in `application/frontend/package-lock.json`. Packages retain
their own licenses. The application actually uses FastAPI/Starlette/Uvicorn and
Vue; actual figures use Matplotlib. Map rendering is original inline SVG; Leaflet
and ECharts are not used. Frontend runtime license copies are retained at
`application/frontend/THIRD_PARTY_LICENSES.txt`. Installed version/license metadata
is recorded in `results/p5_app/environment.json`. No dependencies are claimed as
project-authored code; all model/data attribution above remains applicable.
