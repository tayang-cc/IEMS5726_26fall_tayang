"""Freeze and run E0/E1/E2/E3 on Mac; no training, network or test-label prompts."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import time

from source_code.common import ROOT, compact, digest, file_sha, read_jsonl, write_json, write_jsonl
from source_code.data_pipeline.generate_smoke import SYSTEM, candidate_pool
from source_code.environment.schema import TaskSpec, tool_schemas
from source_code.environment.solver import solve_candidates
from source_code.environment.store import SnapshotStore
from source_code.environment.tools import ToolExecutor
from source_code.evaluation.controller import assess_final, final_from_tool, repair_final, run_model
from source_code.evaluation.metrics import summarize
from source_code.inference.adapter import MiniMindAdapter


def source_hashes():
    paths = sorted(set((ROOT / "source_code").rglob("*.py")) |
                   set((ROOT / "source_code/configs").glob("*.json")) | {ROOT / "requirements-mac.lock"})
    return {str(p.relative_to(ROOT)): file_sha(p) for p in paths}


def freeze(config_file, output, split, limit=0):
    output = Path(output)
    if output.exists():
        raise FileExistsError("Keep frozen runs; choose a new directory")
    config = json.loads(Path(config_file).read_text())
    if config["device"] != "cpu" or config["dtype"] != "float32" or config["do_sample"] or config["open_thinking"]:
        raise ValueError("v1 comparison is CPU FP32, greedy and no-thinking")
    if split == "test" and limit:
        raise ValueError("The locked final test uses all 200 tasks")
    data = ROOT / config["dataset_directory"]
    if file_sha(data / "manifest.json") != config["dataset_manifest_sha256"]:
        raise ValueError("Dataset manifest changed")
    manifest = json.loads((data / "manifest.json").read_text())
    tasks_file = data / f"tasks/{split}.jsonl"
    if file_sha(tasks_file) != manifest["files"][f"tasks/{split}.jsonl"]:
        raise ValueError("Task file changed")
    store = SnapshotStore.from_sqlite(ROOT / config["database"])
    if store.metadata["content_sha256"] != manifest["database_content_sha256"]:
        raise ValueError("Database identity changed")
    tasks = read_jsonl(tasks_file)
    if limit:
        tasks = tasks[:limit]
    if split == "test" and len(tasks) != 200:
        raise ValueError("Expected the frozen 200-task test")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    clean = not subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()
    result = {"frozen_at_utc": datetime.now(timezone.utc).isoformat(), "split": split,
              "purpose": "development validation" if split == "val" else "locked independent full-task comparison",
              "config": config, "project_git_commit": revision, "project_worktree_clean_at_freeze": clean, "source_hashes": source_hashes(),
              "system_prompt": SYSTEM, "tool_schema": tool_schemas(), "task_ids": [r["task_id"] for r in tasks],
              "task_file_sha256": file_sha(tasks_file), "database_content_sha256": store.metadata["content_sha256"],
              "protocol": {"E0": "offline expert over request-derived candidates, never model output",
                "E1": "official MiniMind, frozen shared controller", "E2": "formal-001, same controller",
                "E3": "E2 trace plus explicitly labelled finalization from observed tool evidence; no additional inference/route solver",
                "timeouts": "120s checked at turn boundaries; a single generation is bounded by 256 new tokens",
                "latency": "task wall time excludes model loading and 8-token warmup; E3 includes reused E2 plus repair time",
                "labels": "oracle labels are loaded only in summary after all four modes complete; never passed to model controller"}}
    result["identity_sha256"] = digest(result)
    output.mkdir(parents=True)
    for relative, expected in result["source_hashes"].items():
        target = output / "source_snapshot" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
        if file_sha(target) != expected:
            raise ValueError("Source snapshot copy failed")
    write_json(output / "frozen.json", result)
    return result


def load_frozen(output):
    frozen = json.loads((Path(output) / "frozen.json").read_text())
    if digest({k: v for k, v in frozen.items() if k != "identity_sha256"}) != frozen["identity_sha256"]:
        raise ValueError("Frozen identity was edited")
    if source_hashes() != frozen["source_hashes"]:
        raise ValueError("Source/config changed after freeze; keep this run and create a new one")
    config = frozen["config"]
    data = ROOT / config["dataset_directory"]
    if file_sha(data / "manifest.json") != config["dataset_manifest_sha256"]:
        raise ValueError("Dataset changed")
    task_file = data / f"tasks/{frozen['split']}.jsonl"
    if file_sha(task_file) != frozen["task_file_sha256"]:
        raise ValueError("Tasks changed")
    all_tasks = {r["task_id"]: r for r in read_jsonl(task_file)}
    tasks = [all_tasks[i] for i in frozen["task_ids"]]
    store = SnapshotStore.from_sqlite(ROOT / config["database"])
    if store.metadata["content_sha256"] != frozen["database_content_sha256"]:
        raise ValueError("Database changed")
    return frozen, tasks, store


def run_expert(store, task):
    started = time.perf_counter()
    executor = ToolExecutor(store, task)
    for identifier in task.required_ids:
        executor.execute("search_attractions", {"city": task.city, "query": store.poi(identifier)["name"], "limit": 1})
    args, pool = candidate_pool(store, task)
    executor.execute("search_attractions", args)
    executor.execute("get_attraction", {"ids": pool})
    solution = solve_candidates(store, task, pool)
    ids = solution["ids"] or pool[:task.min_stops]
    result = executor.execute("create_itinerary", {"attraction_ids": ids, "start_time": task.start_time,
                              "end_time": task.end_time, "budget": task.budget_cents})
    final = final_from_tool(result)
    return {"producer": "offline_expert", "final": final, "events": executor.events, "generations": [],
            "termination": "EXPERT_FINAL", "assessment": assess_final(store, task, final, executor.events),
            "seconds": time.perf_counter() - started, "generated_tokens": 0, "expert_search": solution}


def trace_path(output, mode, task_id):
    return Path(output) / "tasks" / mode / f"{task_id}.json"


def run(output, modes):
    output = Path(output)
    frozen, tasks, store = load_frozen(output)
    config = frozen["config"]
    for mode in modes:
        pending = [r for r in tasks if not trace_path(output, mode, r["task_id"]).exists()]
        adapter = None
        if mode in {"E1", "E2"} and pending:
            role = "official" if mode == "E1" else "sft"
            adapter = MiniMindAdapter(ROOT / config[f"{role}_weight"], config[f"{role}_weight_sha256"], threads=config["threads"], seed=config["seed"])
            warmup = adapter.warmup()
            stamp = str(time.time_ns())
            write_json(output / "runtime" / f"{mode}_{stamp}.json", {"device": "cpu", "dtype": "float32", "weight_sha256": adapter.weight_sha256,
                "load_seconds": adapter.load_seconds, "warmup": warmup, "threads": config["threads"]})
        for row in pending:
            task = TaskSpec.model_validate(row["spec"])
            if mode == "E0":
                result = run_expert(store, task)
            elif mode == "E3":
                previous = trace_path(output, "E2", row["task_id"])
                original = json.loads(previous.read_text())
                if original["identity_sha256"] != frozen["identity_sha256"]:
                    raise ValueError("E3 source is not this frozen E2 run")
                result = repair_final(store, task, original)
                result["source_E2"] = str(previous.relative_to(output))
            else:
                result = run_model(adapter, store, task, row["utterance"], config)
            result.update(task_id=row["task_id"], mode=mode, identity_sha256=frozen["identity_sha256"])
            target = trace_path(output, mode, row["task_id"])
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix(".partial")
            write_json(temporary, result)
            temporary.replace(target)
            print(compact({"mode": mode, "task_id": row["task_id"], "seconds": round(result["seconds"], 3),
                           "tool_calls": len(result["events"]), "final_valid": result["assessment"]["valid"],
                           "termination": result["termination"]}), flush=True)
        del adapter
    return frozen


def summarize_run(output):
    output = Path(output)
    frozen, tasks, _ = load_frozen(output)
    records = []
    for mode in ["E0", "E1", "E2", "E3"]:
        for row in tasks:
            record = json.loads(trace_path(output, mode, row["task_id"]).read_text())
            if record["identity_sha256"] != frozen["identity_sha256"] or record["mode"] != mode or record["task_id"] != row["task_id"]:
                raise ValueError("Trace identity mismatch")
            records.append(record)
    # No test oracle file is accessed until all model task traces exist.
    labels = {r["task_id"]: {"feasible": r["kind"] != "infeasible", "spec": r["spec"], "kind": r["kind"]} for r in tasks}
    oracle_sha = None
    if frozen["split"] == "test":
        data = ROOT / frozen["config"]["dataset_directory"]
        oracle_file = data / "oracles/test.jsonl"
        manifest = json.loads((data / "manifest.json").read_text())
        oracle_sha = file_sha(oracle_file)
        if oracle_sha != manifest["files"]["oracles/test.jsonl"]:
            raise ValueError("Oracle hash changed")
        for oracle in read_jsonl(oracle_file):
            labels[oracle["task_id"]]["feasible"] = oracle["feasible"]
    metrics = {"identity_sha256": frozen["identity_sha256"], "split": frozen["split"],
               "oracle_used_only_for_posthoc_scoring": oracle_sha, "modes": summarize(records, labels),
               "limits": ["E0 uses a request-derived restricted candidate pool; it is not a model score",
                          "E3 reuses E2 inference and only finalizes observed tool-supported results",
                          "Static snapshot and estimated inter-POI transport; no real travel-time accuracy claim"]}
    write_json(output / "metrics.json", metrics)
    write_jsonl(output / "per_task.jsonl", records)
    with (output / "summary.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["mode", "tasks", "feasible_success_n", "feasible_n", "refusal_correct_n", "infeasible_n", "all_correct_n", "latency_mean_s", "latency_p95_s"])
        for mode, item in metrics["modes"].items():
            writer.writerow([mode, item["tasks"], item["feasible_task_success"]["numerator"], item["feasible_task_success"]["denominator"],
                item["infeasible_correct_refusal"]["numerator"], item["infeasible_correct_refusal"]["denominator"], item["all_task_correct"]["numerator"],
                item["latency_seconds_excludes_load_warmup"]["mean"], item["latency_seconds_excludes_load_warmup"]["p95"]])
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("freeze")
    prepare.add_argument("--config", type=Path, default=ROOT / "source_code/configs/eval_v1.json")
    prepare.add_argument("--split", choices=["val", "test"], required=True)
    prepare.add_argument("--limit", type=int, default=0)
    prepare.add_argument("--output", type=Path, required=True)
    execute = commands.add_parser("run")
    execute.add_argument("--output", type=Path, required=True)
    execute.add_argument("--modes", nargs="+", choices=["E0", "E1", "E2", "E3"], default=["E0", "E1", "E2", "E3"])
    summary = commands.add_parser("summarize")
    summary.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        result = freeze(args.config, args.output, args.split, args.limit)
        print(compact({"split": result["split"], "tasks": len(result["task_ids"]), "identity_sha256": result["identity_sha256"]}))
    elif args.command == "run":
        run(args.output, args.modes)
    else:
        result = summarize_run(args.output)
        print(compact({mode: {key: value for key, value in item.items() if key in {"feasible_task_success", "infeasible_correct_refusal", "all_task_correct"}} for mode, item in result["modes"].items()}))


if __name__ == "__main__":
    main()
