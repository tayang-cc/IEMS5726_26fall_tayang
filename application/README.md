# Local application

Status: P5 planned; backend/frontend are reserved directories and do not yet run.
The planned stack is FastAPI + shared MiniMind/tools/SQLite and Vue3/Vite.
See `docs/IMPLEMENTATION_PLAN.md` for scope and acceptance criteria.

The working P0 offline model probes run from the project root:

```bash
make smoke-cpu RUN_ID=local-check-01
```

This is a model compatibility probe, not the finished Travel Planner.
Model provenance and future trained-model links are tracked in MODEL_LINKS.md.

The real Travel-SFT run `formal-001` is now stored at
`models/travel/formal-001/` and has passed full backup hashes, strict inference
and recovery loading, and 200-row Mac CPU validation. Local validation commands
are `make p3-val RUN_ID=app-local-check-01` and
`make p3-verify RUN_ID=app-local-check-01`. These are validation tools, while the
interactive application remains to be implemented. See
[the model card](../docs/MODEL_CARD_FORMAL_001.md) and
[technical acceptance](../results/p3_formal/acceptance.json).

P1 now provides a working offline tool environment and expert-produced examples:

```bash
make demo-tools KIND=regular RUN_ID=my-demo
make demo-tools KIND=repair RUN_ID=my-demo
```

These freshly execute the shared tools and clearly label their producer as the
deterministic expert. They are not official-model or Travel-SFT predictions.
