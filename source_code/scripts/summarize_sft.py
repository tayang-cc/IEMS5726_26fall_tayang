"""Summarize real SFT events and checkpoints; never trains or invents metrics."""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics

from source_code.common import compact, file_sha, read_jsonl, write_json


def percentile(values, fraction):
    values = sorted(values)
    position = (len(values) - 1) * fraction
    low = math.floor(position)
    high = math.ceil(position)
    return values[low] + (values[high] - values[low]) * (position - low)


def summarize(summary_file, events_file, output):
    cloud = json.loads(Path(summary_file).read_text())
    events = read_jsonl(events_file)
    steps = [row for row in events if row["event"] == "train_step"]
    checkpoints = cloud["checkpoints"]
    progress = cloud["status"]["progress"]
    if cloud["process"]["returncode"] != 0 or not steps:
        raise ValueError("Only summarize an actually completed SFT process")
    if [r["group_step"] for r in steps] != list(range(1, progress["group_step"] + 1)):
        raise ValueError("Missing or repeated update groups; inspect session records before summarizing")
    if any(not math.isfinite(r[key]) for r in steps for key in ["loss", "seconds", "learning_rate"]):
        raise ValueError("Non-finite step metric")
    rows = []
    prior_targets = prior_samples = 0
    for event in steps:
        row = {k: event[k] for k in ["group_step", "optimizer_updates", "epoch", "next_batch", "samples_seen", "supervised_tokens", "text_tokens",
                                     "compute_tokens", "loss", "learning_rate", "seconds", "grad_norm", "optimizer_step_skipped",
                                     "peak_cuda_allocated_bytes", "peak_cuda_reserved_bytes"]}
        row["batch_supervised_tokens"] = event["supervised_tokens"] - prior_targets
        row["batch_samples"] = event["samples_seen"] - prior_samples
        if row["batch_supervised_tokens"] <= 0 or row["batch_samples"] <= 0:
            raise ValueError("Invalid cumulative token/sample counters")
        prior_targets, prior_samples = event["supervised_tokens"], event["samples_seen"]
        rows.append(row)
    if prior_targets != progress["supervised_tokens"] or prior_samples != progress["samples_seen"]:
        raise ValueError("Final counters differ from the immutable run status")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    with (output / "training_steps.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    def weighted_loss(selected):
        return sum(r["loss"] * r["batch_supervised_tokens"] for r in selected) / sum(r["batch_supervised_tokens"] for r in selected)
    seconds = [r["seconds"] for r in rows]
    start = next(row for row in events if row["event"] == "start")
    rate = start["hourly_rate_yuan"]
    command = cloud["process"]["command"]
    run_id = Path(command[command.index("--run-dir") + 1]).name
    result = {"run_id": run_id, "stage": "full_parameter_sft", "source_events_sha256": file_sha(events_file),
              "process_wall_seconds": cloud["process"]["wall_seconds"], "progress": progress,
              "training_loss": {"first_minibatch": rows[0]["loss"], "last_minibatch": rows[-1]["loss"],
                                "first_50_token_weighted": weighted_loss(rows[:50]), "last_50_token_weighted": weighted_loss(rows[-50:]),
                                "whole_run_token_weighted": weighted_loss(rows)},
              "step_compute_seconds": {"mean": statistics.mean(seconds), "median": statistics.median(seconds), "p95": percentile(seconds, .95),
                                       "sum": sum(seconds), "note": "Step timer excludes initialization, validation, checkpoints and backups"},
              "peak_cuda_allocated_bytes": max(r["peak_cuda_allocated_bytes"] for r in rows),
              "peak_cuda_reserved_bytes": max(r["peak_cuda_reserved_bytes"] for r in rows),
              "validation": [{"group_step": c["group_step"], "masked_token_loss": c["validation_loss"], "weight_role": c["weight_role"]} for c in checkpoints],
              "selected_checkpoint": cloud["best_trained"]["checkpoint"],
              "cost": {"hourly_rate_yuan_user_provided": rate, "user_waived_cap": start["user_explicitly_waived_cost_cap"],
                       "training_process_interval_estimate_yuan": cloud["process"]["wall_seconds"] * rate / 3600,
                       "observed_rental_through_training_end_estimate_yuan": cloud["status"]["estimated_gpu_cost_yuan"],
                       "basis": cloud["status"]["cost_basis"], "actual_invoice_available": False},
              "limits": ["Validation teacher-forced NLL is not complete planning success rate", "Test model inference has not run",
                         "Cost is an estimate; actual rental start and complete invoice are unknown", "CUDA continuous/resumed equivalence has not been tested"]}
    write_json(output / "training_metrics.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cloud-summary", type=Path, required=True)
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = summarize(args.cloud_summary, args.events, args.output)
    print(compact({k: result[k] for k in ["run_id", "process_wall_seconds", "training_loss", "validation", "cost"]}))


if __name__ == "__main__":
    main()
