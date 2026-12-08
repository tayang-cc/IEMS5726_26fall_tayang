# Local application

Implementation: FastAPI + shared MiniMind/tools/SQLite and Vue/Vite/TypeScript.
Planner, Arena and Data & Experiments have passed production build, HTTP,
real live-model and desktop/mobile browser acceptance. Actual stage status is in
[PROGRESS](../docs/PROGRESS.md). No remote GPU or online LLM is used.

After preparing dependencies and the frontend build, run `make app` from the
project root and open [the local app](http://127.0.0.1:8000). Installation,
model prerequisites and offline checks are in [DEPLOYMENT](../docs/DEPLOYMENT.md).

Planner extracts explicit fields from Chinese requests for review, then sends
the confirmed budget/time/count/preferences/required/excluded constraints to
the model as a Chinese request. The model chooses its own calls and route.
Actual events, raw model output and failures are saved in `results/local/app/`.
The live endpoint never invokes the expert solver or uses test oracle answers.

Arena distinguishes frozen test Replay from real sequential Live Compare.
E3 system finalization is displayed separately from SFT. Analytics reads saved
actual audits, training, metrics and figures. The offline SVG map is schematic;
prices/opening times are snapshots, zero prices unverified, transport estimated.
No meals, hotels, bookings or first/last-mile travel are included.

The working P0 offline model probes run from the project root:

```bash
make smoke-cpu RUN_ID=local-check-01
```

These compatibility probes run separately from the Web application.
Model provenance, local paths and unpublished download-link status are tracked in MODEL_LINKS.md.

The real Travel-SFT run `formal-001` is now stored at
`models/travel/formal-001/` and has passed full backup hashes, strict inference
and recovery loading, and 200-row Mac CPU validation. Local validation commands
are `make p3-val RUN_ID=app-local-check-01` and
`make p3-verify RUN_ID=app-local-check-01`. These are model-validation tools;
the implemented interactive application uses the same verified local model adapter. See
[the model card](../docs/MODEL_CARD_FORMAL_001.md) and
[technical acceptance](../results/p3_formal/acceptance.json).

P1 now provides a working offline tool environment and expert-produced examples:

```bash
make demo-tools KIND=regular RUN_ID=my-demo
make demo-tools KIND=repair RUN_ID=my-demo
```

These freshly execute the shared tools and clearly label their producer as the
deterministic expert. They are not official-model or Travel-SFT predictions.
