"""Audit immutable evidence and compute report statistics from saved traces."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from source_code.common import ROOT, file_sha, read_jsonl, write_json
from source_code.data_pipeline.verify_eda import verify as verify_eda


def collect(work):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    base = ROOT / "results/p4_test/test-001"
    sums = json.loads((base / "checksums.json").read_text())
    for name, expected in sums.items():
        if file_sha(base / name) != expected:
            raise ValueError(f"Historical test artifact changed: {name}")
    frozen = json.loads((base / "frozen.json").read_text())
    for name, expected in frozen["source_hashes"].items():
        if file_sha(ROOT / name) != expected:
            raise ValueError(f"Frozen source changed: {name}")
    verify_eda(ROOT / "results/data_eda/eda-001")
    config = frozen["config"]
    for role in ["official", "sft"]:
        assert file_sha(ROOT / config[f"{role}_weight"]) == config[f"{role}_weight_sha256"]
    tasks = {row["task_id"]: row for row in read_jsonl(ROOT / config["dataset_directory"] / "tasks/test.jsonl")}
    records = [json.loads(p.read_text()) for p in sorted((base / "tasks/E2").glob("*.json"))]
    assert len(records) == len(tasks) == 200
    overall, failed, valid_refusal = Counter(), Counter(), Counter()
    failures, terminations = Counter(), Counter()
    strata = {n: {"success": 0, "tasks": 0} for n in [2, 3, 4]}
    for row in records:
        assert row["identity_sha256"] == frozen["identity_sha256"]
        task = tasks[row["task_id"]]
        codes = {v["code"] for event in row["events"] for v in event["result"].get("error", {}).get("violations", [])}
        overall.update(codes)
        expected = "infeasible" if task["kind"] == "infeasible" else "ok"
        success = row["assessment"]["valid"] and (row["final"] or {}).get("status") == expected
        if not success:
            failed.update(codes)
            failures[row["assessment"]["error"]] += 1
        elif expected == "infeasible":
            valid_refusal.update(codes)
        if task["kind"] != "infeasible":
            value = strata[task["spec"]["min_stops"]]
            value["tasks"] += 1
            value["success"] += int(success)
        terminations[row["termination"]] += 1
    metrics = json.loads((base / "metrics.json").read_text())
    e2 = metrics["modes"]["E2"]
    assert dict(failures) == e2["failure_counts"] and dict(terminations) == e2["termination_counts"]
    legacy = json.loads((base / "failure_analysis.json").read_text())
    assert dict(failed) == legacy["E2_constraint_violation_task_incidence"]
    assert overall["VISIT_COUNT"] == 112 and failed["VISIT_COUNT"] == 98 and valid_refusal["VISIT_COUNT"] == 14
    assert sum(v["tasks"] for v in strata.values()) == 170 and sum(v["success"] for v in strata.values()) == 49
    eda_dir = ROOT / "results/data_eda/eda-001"
    def csv_rows(name):
        with (eda_dir / name).open() as stream:
            return list(csv.DictReader(stream))
    inputs = ["results/p4_test/test-001/checksums.json", "results/p4_test/test-001/metrics.json",
        "results/p4_test/test-001/frozen.json", "results/p4_test/test-001/failure_analysis.json",
        "results/data_eda/eda-001/manifest.json", "results/data_eda/eda-001/figure_manifest.json",
        "results/data_eda/eda-001/summary.json", "results/data_eda/eda-001/representation.json",
        "results/p3_formal/training_metrics.json", "results/p3_formal/training_steps.csv",
        "results/recording_readiness/recording-001/http/live_compare.json",
        "results/recording_readiness/recording-001/live_two_stop.json",
        "results/p5_app/browser-005/planner_live.png",
        "results/recording_readiness/recording-001/arena_live_compare.png",
        "source_code/configs/sft_formal_v1.json", "source_code/configs/minimind3.json",
        "requirements-mac.lock", "requirements-app.lock", "requirements-analysis.lock",
        "PROJECT_SPEC.md", "IERG4320-IEMS5726A_2026-27_ProjectInstructions.pdf"]
    inputs += [f"results/data_eda/eda-001/{name}" for name in ["poi_profile.csv", "task_profile.csv", "token_profile.csv", "sample_token_mask.csv"]]
    result = {"purpose": "posthoc report; no model/controller/data changes or new inference",
        "metrics": metrics, "training": json.loads((ROOT / "results/p3_formal/training_metrics.json").read_text()),
        "eda": json.loads((eda_dir / "summary.json").read_text()),
        "representation": json.loads((eda_dir / "representation.json").read_text()),
        "pois": csv_rows("poi_profile.csv"), "tasks": csv_rows("task_profile.csv"),
        "tokens": csv_rows("token_profile.csv"), "mask": csv_rows("sample_token_mask.csv"),
        "constraint_task_incidence_all_200": dict(overall), "constraint_task_incidence_failed_128": dict(failed),
        "constraint_task_incidence_valid_refusals": dict(valid_refusal), "final_failure_counts": dict(failures),
        "feasible_stop_strata": strata, "denominator_audit": {
            "all_tasks": 200, "final_unsuccessful_tasks": 128, "feasible_tasks": 170,
            "legacy_failure_summary_matches_final_unsuccessful_subset": True,
            "visit_count_all": 112, "visit_count_final_unsuccessful": 98,
            "visit_count_prior_to_valid_refusal": 14},
        "input_hashes": {name: file_sha(ROOT / name) for name in inputs},
        "historical_test_artifacts_verified": len(sums), "original_source_files_verified": len(frozen["source_hashes"]),
        "training_started": False, "model_inference_started": False, "test_oracle_read": False}
    write_json(work / "report_data.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    result = collect(parser.parse_args().work)
    print(json.dumps({key: result[key] for key in [
        "historical_test_artifacts_verified", "original_source_files_verified", "denominator_audit"]}))
