"""Posthoc artifact/trace verification; never calls a model or reads teacher SFT."""
from collections import Counter
from datetime import datetime, timezone
import json
import re
from pathlib import Path

from source_code.common import ROOT, file_sha, read_jsonl, write_json
from source_code.environment.schema import TaskSpec
from source_code.environment.tools import ToolExecutor
from source_code.evaluation.controller import assess_final
from source_code.evaluation.runner import load_frozen


def main():
    base = ROOT / "results/p4_test/test-001"
    frozen, tasks, store = load_frozen(base)
    tasks = {r["task_id"]: r for r in tasks}
    source_count = 0
    for relative, expected in frozen["source_hashes"].items():
        assert file_sha(base / "source_snapshot" / relative) == expected
        source_count += 1
    snapshot = json.loads((ROOT / "results/p1/snapshot_manifest.json").read_text())
    assert file_sha(ROOT / frozen["config"]["database"]) == snapshot["sqlite_sha256"]
    assert store.metadata["content_sha256"] == snapshot["logical_content_sha256"]
    for role in ["official", "sft"]:
        assert file_sha(ROOT / frozen["config"][f"{role}_weight"]) == frozen["config"][f"{role}_weight_sha256"]
    records = {(r["mode"], r["task_id"]): r for r in read_jsonl(base / "per_task.jsonl")}
    assert len(records) == 800
    replayed, first_prompts = 0, 0
    for mode in ["E0", "E1", "E2", "E3"]:
        assert len(list((base / "tasks" / mode).glob("*.json"))) == 200
        for task_id, row in tasks.items():
            record = json.loads((base / "tasks" / mode / f"{task_id}.json").read_text())
            assert records[mode, task_id] == record
            assert record["identity_sha256"] == frozen["identity_sha256"]
            task = TaskSpec.model_validate(row["spec"])
            executor = ToolExecutor(store, task)
            if mode == "E0":
                calls = [{"name": e["name"], "arguments": e["arguments"]} for e in record["events"]]
            else:
                calls = [call for g in record["generations"] for call in g.get("parsed_calls", [])]
            for event, call in zip(record["events"], calls, strict=False):
                actual = executor.execute(call["name"], call["arguments"])
                assert actual == event["result"], (mode, task_id, event["step"])
                replayed += 1
            assert len(executor.events) == len(record["events"])
            assert executor.events == record["events"]
            assert assess_final(store, task, record["final"], record["events"]) == record["assessment"]
            assert len(record["events"]) <= 5 and len(record["generations"]) <= 6
            assert record["generated_tokens"] <= 1536
            if mode in {"E1", "E2"}:
                first = record["generations"][0]["prompt"]
                assert row["utterance"] in first and frozen["system_prompt"] in first
                assert not re.search(r"BJ\d{4}", first)
                assert "reference_ids" not in first and "global_proof" not in first
                first_prompts += 1
            if mode == "E3":
                original = records["E2", task_id]
                assert record["events"] == original["events"]
                assert record["generations"] == original["generations"]
                assert record["repair"]["original_final"] == original["final"]
                assert record["repair"]["original_assessment"] == original["assessment"]
    oracle_file = ROOT / frozen["config"]["dataset_directory"] / "oracles/test.jsonl"
    oracles = {r["task_id"]: r for r in read_jsonl(oracle_file)}
    assert len(oracles) == 200 and sum(r["feasible"] for r in oracles.values()) == 170
    metrics = json.loads((base / "metrics.json").read_text())
    for mode in ["E0", "E1", "E2", "E3"]:
        expected = Counter()
        for task_id, oracle in oracles.items():
            trace = records[mode, task_id]
            success = bool(trace["assessment"]["valid"] and trace["final"]["status"] == ("ok" if oracle["feasible"] else "infeasible"))
            expected["feasible" if oracle["feasible"] else "refusal"] += int(success)
        assert metrics["modes"][mode]["feasible_task_success"]["numerator"] == expected["feasible"]
        assert metrics["modes"][mode]["infeasible_correct_refusal"]["numerator"] == expected["refusal"]
        assert metrics["modes"][mode]["all_task_correct"]["numerator"] == sum(expected.values())
    receipt = {"status": "PASS", "checked_at_utc": datetime.now(timezone.utc).isoformat(),
               "scope": "complete independent 200-task E0/E1/E2/E3 evaluation and artifact integrity, not an accuracy threshold",
               "identity_sha256": frozen["identity_sha256"], "project_git_commit_at_freeze": frozen["project_git_commit"],
               "source_snapshots_verified": source_count, "traces_verified": 800,
               "actual_tool_events_replayed": replayed, "model_first_prompts_without_hidden_ids_or_oracle": first_prompts,
               "sqlite_sha256_unchanged_since_p1": snapshot["sqlite_sha256"],
               "inference_weight_hashes_unchanged": True, "E3_no_extra_inference_or_tools": True,
               "test_used_for_training_or_model_selection": False, "training_started": False,
               "limits": ["Only the frozen synthetic Beijing snapshot tasks were evaluated", "E3 repairs finalization only; no feasible-plan gain observed",
                          "Core planning success remains limited; no new training or test-tuned prompt changes"]}
    write_json(base / "acceptance.json", receipt)
    checksums = {str(p.relative_to(base)): file_sha(p) for p in sorted(base.rglob("*")) if p.is_file() and p.name != "checksums.json"}
    write_json(base / "checksums.json", checksums)
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    main()
