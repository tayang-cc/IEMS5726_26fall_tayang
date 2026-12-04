"""Accept a real formal run only after full backup return and Mac validation.

Loads every recovery model safely on CPU. No optimizer step, backward, CUDA
continuation, test inference, resource operation or publication is performed.
"""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path

import torch

from source_code.common import ROOT, compact, digest, file_sha, write_json
from source_code.training.checkpoints import load_resume, verify_checkpoint
from source_code.training.constants import BASE_SHA256
from source_code.vendor.minimind.model.model_minimind import MiniMindConfig, MiniMindForCausalLM


def verify(directory, validation_file, metrics_file, output):
    directory, output = Path(directory).resolve(), Path(output)
    if output.exists():
        raise FileExistsError("Keep the previous acceptance report; use a fresh output path")
    backup = json.loads((directory / "backup_manifest.json").read_text())
    for relative, expected in backup["files"].items():
        file = (directory / relative).resolve()
        if directory not in file.parents or file.stat().st_size != expected["bytes"] or file_sha(file) != expected["sha256"]:
            raise ValueError(f"Returned backup changed: {relative}")
    receipt = json.loads((directory / "mac_verification_receipt.json").read_text())
    identity = json.loads((directory / "context.json").read_text())["identity"]
    status = json.loads((directory / "status.json").read_text())
    config = json.loads((directory / "train_config.json").read_text())
    validation = json.loads(Path(validation_file).read_text())
    metrics = json.loads(Path(metrics_file).read_text())
    if identity["base_sha256"] != BASE_SHA256 or config["stage"] != "formal" or config["method"] != "full_parameter_sft" or config["from_weight"] != "full_sft":
        raise ValueError("Different training origin/stage")
    expected_groups = math.ceil(math.ceil(2000 / config["batch_size"]) / config["accumulation_steps"]) * config["epochs"]
    if status["progress"]["group_step"] != expected_groups or status["progress"]["samples_seen"] != 2000 * config["epochs"] or status["progress"]["optimizer_updates"] <= 0:
        raise ValueError("Formal training did not finish the planned data")
    if not receipt["inference_loading_checked"] or not receipt["latest_recovery_payload_loaded"]:
        raise ValueError("Mac strict loading receipt missing")
    if validation["validation_rows"] != 200 or validation["test_accessed"] or not math.isfinite(validation["validation_masked_token_loss"]):
        raise ValueError("Invalid Mac validation result")
    if metrics["progress"] != status["progress"]:
        raise ValueError("Metrics differ from the returned run status")
    dataset = ROOT / config["dataset_directory"]
    if file_sha(dataset / "manifest.json") != identity["data_manifest_sha256"]:
        raise ValueError("Original data manifest changed")
    torch.set_num_threads(4)
    model_values = json.loads((directory / "model_config.json").read_text())
    if digest(model_values) != identity["model_config_sha256"]:
        raise ValueError("Saved architecture changed")
    model = MiniMindForCausalLM(MiniMindConfig(**model_values)).eval()
    parameters = len(list(model.parameters()))
    recoveries = []
    for file in sorted((directory / "checkpoints").glob("*/manifest.json")):
        manifest = verify_checkpoint(file.parent, identity)
        state = load_resume(file.parent, identity)
        model.load_state_dict(state["model"], strict=True)
        if not all(torch.isfinite(t).all() for t in state["model"].values()) or state["progress"] != manifest["progress"]:
            raise ValueError("Recovery weights/counters invalid")
        for required in ["optimizer", "scaler", "rng"]:
            if required not in state:
                raise ValueError("Recovery state incomplete")
        updates = state["progress"]["optimizer_updates"]
        optimizer_states = state["optimizer"]["state"]
        if updates:
            if len(optimizer_states) != parameters:
                raise ValueError("Optimizer state does not cover all model parameters")
            for item in optimizer_states.values():
                if int(item["step"].item()) != updates or not torch.isfinite(item["exp_avg"]).all() or not torch.isfinite(item["exp_avg_sq"]).all():
                    raise ValueError("Optimizer moments/step invalid")
        recoveries.append({"checkpoint": file.parent.name, "optimizer_updates": updates,
                           "optimizer_parameter_states": len(optimizer_states), "strict_cpu_recovery_load": True})
        del state
    if len(recoveries) != receipt["inference_checkpoints_strict_loaded"]:
        raise ValueError("Not all checkpoint versions were verified")
    best = json.loads((directory / "best_trained.json").read_text())
    selected = directory / best["checkpoint"] / "weights.pth"
    if validation["checkpoint"] != selected.parent.name or validation["weight_sha256"] != file_sha(selected):
        raise ValueError("Mac validation selected a different checkpoint")
    baseline = ROOT / "models/official/minimind3/full_sft_768.pth"
    if file_sha(baseline) != BASE_SHA256:
        raise ValueError("Official baseline was modified")
    original = torch.load(baseline, map_location="cpu", weights_only=True)
    trained = torch.load(selected, map_location="cpu", weights_only=True)
    changed_keys = sum(not torch.equal(original[name], trained[name]) for name in original)
    if changed_keys == 0:
        raise ValueError("Selected inference weights are numerically identical to the official baseline")
    result = {"stage": "P3 formal SFT + full backup return + Mac validation", "status": "PASS",
              "checked_at_utc": datetime.now(timezone.utc).isoformat(), "run_id": directory.name,
              "official_base_sha256": BASE_SHA256, "selected_inference_sha256": file_sha(selected),
              "returned_files_sha256_verified": len(backup["files"]), "recovery_payloads_strict_loaded_on_cpu": recoveries,
              "inference_checkpoints_strict_loaded": receipt["inference_checkpoints_strict_loaded"],
              "tensor_keys_numerically_changed_from_official": changed_keys, "progress": status["progress"],
              "mac_validation_rows": 200, "mac_validation_masked_token_loss": validation["validation_masked_token_loss"],
              "qualitative_first_call_parse_valid": sum(p["single_call_parse_valid"] for p in validation["qualitative_first_call_probes"]),
              "qualitative_first_call_probes": len(validation["qualitative_first_call_probes"]),
              "independent_gpu_smoke_skipped_by_user": True, "test_model_inference_executed": False, "published": False,
              "limits": ["Full planning success rate has not been evaluated", "CUDA continuous/resumed equivalence is untested", "Actual complete cloud invoice is unavailable"]}
    write_json(output, result)
    print(compact(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--metrics", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    verify(args.directory, args.validation, args.metrics, args.output)


if __name__ == "__main__":
    main()
