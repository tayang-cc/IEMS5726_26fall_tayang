"""Independent split audit and tool-event replay; never invoke an LLM or solver."""
from collections import Counter
import json
from pathlib import Path

from source_code.common import canonical, digest, file_sha, read_jsonl
from source_code.environment.schema import TaskSpec, tool_schemas
from source_code.environment.planning import schedule_selected
from source_code.environment.tools import ToolExecutor
from source_code.environment.validator import ItineraryValidator
from source_code.training.dataset import validate_conversations


def normalized_request(spec):
    data = TaskSpec.model_validate(spec).model_dump(mode="json")
    for field in ["preferences", "required_ids", "excluded_ids"]:
        data[field] = sorted(data[field])
    return digest(data)


def verify_dataset(directory, store, expected_counts=None):
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text())
    assert manifest["database_content_sha256"] == store.metadata["content_sha256"]
    for relative, sha in manifest["files"].items():
        assert file_sha(directory / relative) == sha, relative
    assert not (directory / "native_sft/test.jsonl").exists(), "Never write test ground truth as SFT"
    tasks = {s: read_jsonl(directory / "tasks" / f"{s}.jsonl") for s in ["train", "val", "test"]}
    by_id = {s: {r["task_id"]: r for r in rows} for s, rows in tasks.items()}
    expected_counts = expected_counts or {"train": 100, "val": 20, "test": 20}
    assert {s: len(tasks[s]) for s in tasks} == expected_counts
    features = {s: {"group": set(), "task": set(), "request": set(), "utterance": set(), "anchor": set(), "template": set(), "target_set": set()} for s in tasks}
    counts = Counter()
    for split, rows in tasks.items():
        for row in rows:
            assert row["split"] == split
            assert row["task_key"] == normalized_request(row["spec"])
            assert row["task_id"] == "task-" + row["task_key"][:16]
            assert row["task_id"] in by_id[split]
            for key, value in [("group", row["group_id"]), ("task", row["task_id"]), ("request", row["task_key"]),
                               ("utterance", row["utterance"]), ("template", row["template_id"])]:
                features[split][key].add(value)
            features[split]["anchor"].update(row["spec"]["required_ids"])
        assert len(features[split]["task"]) == len(rows)
        if split == "test":
            oracles = read_jsonl(directory / "oracles/test.jsonl")
            assert len(oracles) == len(rows)
            for oracle in oracles:
                row = by_id[split][oracle["task_id"]]
                spec = TaskSpec.model_validate(row["spec"])
                if oracle["feasible"]:
                    check = ItineraryValidator(store).validate(spec, schedule_selected(store, spec, oracle["reference_ids"]))
                    assert check["valid"], (oracle["task_id"], check)
                    features[split]["target_set"].add(tuple(sorted(oracle["reference_ids"])))
                    counts["validated_test_oracle_plans"] += 1
                else:
                    assert oracle["global_proof"] == ItineraryValidator(store).prove_impossible(spec)
                    counts["proven_test_infeasible_tasks"] += 1
            continue
        native = read_jsonl(directory / "native_sft" / f"{split}.jsonl")
        metadata = read_jsonl(directory / "metadata" / f"{split}.jsonl")
        assert len(native) == len(metadata) == len(rows)
        for index, (sample, meta) in enumerate(zip(native, metadata)):
            assert set(sample) == {"conversations"}
            assert meta["row"] == index and meta["split"] == split
            row = rows[index]
            assert row["task_id"] == meta["task_id"]
            assert row["task_key"] == meta["task_key"] and row["group_id"] == meta["group_id"]
            messages = sample["conversations"]
            validate_conversations(messages)
            assert messages[1] == {"role": "user", "content": row["utterance"]}
            assert json.loads(messages[0]["tools"]) == tool_schemas()
            executor = ToolExecutor(store, TaskSpec.model_validate(row["spec"]))
            successful_lookups = set()
            for position in range(2, len(messages) - 1, 2):
                assistant, tool = messages[position:position + 2]
                assert assistant["role"] == "assistant" and tool["role"] == "tool"
                calls = json.loads(assistant["tool_calls"])
                assert len(calls) == 1 and calls[0]["type"] == "function"
                function = calls[0]["function"]
                result = executor.execute(function["name"], function["arguments"])
                assert canonical(result) == canonical(json.loads(tool["content"])), (row["task_id"], position)
                if function["name"] == "search_attractions" and result["ok"]:
                    successful_lookups.update(p["id"] for p in result["attractions"])
                if function["name"] == "get_attraction":
                    assert set(function["arguments"]["ids"]) <= successful_lookups, "No unobserved oracle IDs in lookup requests"
            assert len(executor.events) <= 5
            assert digest(executor.events) == meta["events_sha256"]
            assert len(executor.events) == meta["tool_calls"]
            final = json.loads(messages[-1]["content"])
            result = executor.events[-1]["result"]
            if row["kind"] == "infeasible":
                assert final["status"] == "infeasible" and not result["ok"]
                proof = result["error"]["global_infeasibility"]
                assert proof == executor.validator.prove_impossible(executor.task)
                assert final["reason"] == proof["reason"]
                counts["proven_infeasible_trajectories"] += 1
            else:
                assert result["ok"] and final["status"] == "ok"
                plan = result["itinerary"]
                check = ItineraryValidator(store).validate(executor.task, plan)
                assert check["valid"], check
                assert final["attraction_ids"] == plan["ids"]
                assert final["total_cost"] == check["computed_cost"]["total"]
                assert final["finish"] == plan["finish"]
                assert meta["target_set"] == sorted(final["attraction_ids"])
                features[split]["target_set"].add(tuple(meta["target_set"]))
                counts["validated_feasible_trajectories"] += 1
                if row["kind"] == "repair":
                    assert any(not e["result"]["ok"] for e in executor.events[:-1])
                    counts["repaired_trajectories"] += 1
            counts["replayed_tool_calls"] += len(executor.events)
    intersections = {}
    for left, right in [("train", "val"), ("train", "test"), ("val", "test")]:
        intersections[f"{left}/{right}"] = {}
        for name in features[left]:
            overlap = features[left][name] & features[right][name]
            assert not overlap, (left, right, name, overlap)
            intersections[f"{left}/{right}"][name] = 0
    return {"split_counts": {s: len(v) for s, v in tasks.items()}, "overlap_counts": intersections,
            "replay": dict(counts), "real_tools_replayed": True, "test_sft_present": False,
            "test_model_inference_executed": False, "training_started": False}
