"""Execute one saved training task with the offline expert (explicitly not an LLM).

All displayed tool events are freshly executed against the same read-only DB.
"""
import argparse
from pathlib import Path

from source_code.common import ROOT, compact, read_jsonl, write_json
from source_code.data_pipeline.generate_smoke import trajectory
from source_code.environment.schema import TaskSpec
from source_code.environment.solver import solve_candidates
from source_code.environment.store import SnapshotStore
from source_code.data_pipeline.generate_smoke import candidate_pool


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=["regular", "repair", "infeasible"], default="regular")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a new output path to preserve demo records")
    store = SnapshotStore.from_sqlite(ROOT / "data/processed/beijing-100-v1/travel.sqlite")
    rows = read_jsonl(ROOT / "data/splits/smoke-v1/tasks/train.jsonl")
    row = next(r for r in rows if r["kind"] == args.kind)
    task = TaskSpec.model_validate(row["spec"])
    _, pool = candidate_pool(store, task)
    reference = solve_candidates(store, task, pool)
    base = {**row, "anchor_id": task.required_ids[0], "expert_ids": reference["ids"]}
    _, events, final = trajectory(store, base, row["utterance"])
    result = {"producer": "offline_deterministic_expert_not_language_model", "task": row,
              "actual_tool_events": events, "final": final}
    write_json(args.output, result)
    print(compact({"producer": result["producer"], "input": row["utterance"], "tool_steps": [(e["name"], e["result"]["ok"]) for e in events], "final": final}))


if __name__ == "__main__":
    main()
