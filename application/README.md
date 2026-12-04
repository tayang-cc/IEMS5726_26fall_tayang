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

P1 now provides a working offline tool environment and expert-produced examples:

```bash
make demo-tools KIND=regular RUN_ID=my-demo
make demo-tools KIND=repair RUN_ID=my-demo
```

These freshly execute the shared tools and clearly label their producer as the
deterministic expert. They are not official-model or Travel-SFT predictions.
