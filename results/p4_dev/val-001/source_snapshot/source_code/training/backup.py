"""Copy every committed run artifact to a second location and verify Mac loading.

No cloud shutdown or publishing is performed. Verify the Mac copy before deletion.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile

import torch

from source_code.common import ROOT, compact, digest, file_sha
from source_code.training.checkpoints import atomic_json, latest_checkpoint, load_resume, verify_checkpoint
from source_code.training.constants import BASE_SHA256
from source_code.training.control import run_lock


def run_files(run_dir):
    root = Path(run_dir)
    files = []
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("Run backups must not contain symlinks")
        if p.is_file() and p.name != ".run.lock" and not p.name.endswith(".tmp") and not any(part.startswith(".saving-") for part in p.relative_to(root).parts):
            files.append(p)
    return files


def create_backup(run_dir, destination):
    run_dir, destination = Path(run_dir).resolve(), Path(destination).resolve()
    if destination == run_dir or run_dir in destination.parents:
        raise ValueError("Backup must be outside the run directory, preferably a separate persistent location")
    if not (run_dir / "status.json").is_file():
        raise ValueError("Run has not stopped/finished; wait for a committed status")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with run_lock(run_dir):
        context = json.loads((run_dir / "context.json").read_text())
        paths = sorted((run_dir / "checkpoints").glob("*/manifest.json"))
        if not paths:
            raise ValueError("No committed checkpoints to back up")
        for path in paths:
            verify_checkpoint(path.parent, context["identity"])
        source_files = {p.relative_to(run_dir).as_posix(): {"bytes": p.stat().st_size, "sha256": file_sha(p)} for p in run_files(run_dir)}
        if destination.exists():
            prior = json.loads((destination / "backup_manifest.json").read_text())
            if prior["files"] != source_files or prior["identity_sha256"] != digest(context["identity"]):
                raise FileExistsError("Destination is an older/different backup; choose a new backup version")
            return verify_backup(destination, load_weights=False)
        temporary = Path(tempfile.mkdtemp(prefix=".backup-", dir=destination.parent))
        try:
            manifest = {"schema_version": 1, "identity_sha256": digest(context["identity"]), "files": {}}
            for source in run_files(run_dir):
                relative = source.relative_to(run_dir)
                target = temporary / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                manifest["files"][relative.as_posix()] = {"bytes": source.stat().st_size, "sha256": file_sha(source)}
            atomic_json(temporary / "backup_manifest.json", manifest)
            verify_backup(temporary, load_weights=False)
            os.rename(temporary, destination)
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)
    return verify_backup(destination, load_weights=False)


def verify_backup(directory, load_weights=True):
    directory = Path(directory).resolve()
    manifest = json.loads((directory / "backup_manifest.json").read_text())
    for relative, item in manifest["files"].items():
        lexical = directory / relative
        path = lexical.resolve()
        if directory not in path.parents or not path.is_file() or lexical.is_symlink():
            raise ValueError("Invalid backup file path")
        if path.stat().st_size != item["bytes"] or file_sha(path) != item["sha256"]:
            raise ValueError(f"Backup integrity failed: {relative}")
    identity = json.loads((directory / "context.json").read_text())["identity"]
    if digest(identity) != manifest["identity_sha256"] or identity["base_sha256"] != BASE_SHA256:
        raise ValueError("Backup provenance differs from the permitted official SFT origin")
    for relative, expected in identity.get("code_hashes", {}).items():
        if file_sha(directory / "provenance" / relative) != expected:
            raise ValueError(f"Saved source provenance changed: {relative}")
    if "config" in identity and json.loads((directory / "train_config.json").read_text()) != identity["config"]:
        raise ValueError("Saved training configuration changed")
    for name in ["tokenizer.json", "tokenizer_config.json"]:
        expected = identity.get("code_hashes", {}).get(f"source_code/vendor/minimind/model/{name}")
        if expected and file_sha(directory / "tokenizer" / name) != expected:
            raise ValueError(f"Saved tokenizer changed: {name}")
    checkpoints = [p.parent for p in sorted((directory / "checkpoints").glob("*/manifest.json"))]
    for path in checkpoints:
        verify_checkpoint(path, identity)
    latest = latest_checkpoint(directory)
    loaded_count = 0
    if load_weights:
        from source_code.vendor.minimind.model.model_minimind import MiniMindConfig, MiniMindForCausalLM
        torch.set_num_threads(4)
        values = json.loads((directory / "model_config.json").read_text())
        if digest(values) != identity["model_config_sha256"]:
            raise ValueError("Saved model configuration hash mismatch")
        model = MiniMindForCausalLM(MiniMindConfig(**values)).eval()
        for path in checkpoints:
            weights = torch.load(path / "weights.pth", map_location="cpu", weights_only=True)
            model.load_state_dict(weights, strict=True)
            if not all(torch.isfinite(v).all() for v in weights.values()):
                raise ValueError("Non-finite inference weights")
            del weights
            loaded_count += 1
        resume = load_resume(latest, identity)
        model.load_state_dict(resume["model"], strict=True)
        for key in ["optimizer", "scaler", "rng", "progress"]:
            if key not in resume:
                raise ValueError(f"Incomplete recovery payload: {key}")
        del resume, model
    receipt = {"status": "PASS", "all_files_sha256_verified": len(manifest["files"]), "checkpoints_verified": len(checkpoints),
               "inference_checkpoints_strict_loaded": loaded_count, "latest_recovery_payload_loaded": load_weights,
               "inference_loading_checked": load_weights, "training_started_by_verifier": False,
               "note": "Checksum-only verification is not a Mac model-load receipt" if not load_weights else "All inference checkpoints and latest recovery model loaded on CPU; CUDA continuation still requires a CUDA run"}
    if load_weights:
        atomic_json(directory / "mac_verification_receipt.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    copy = sub.add_parser("copy")
    copy.add_argument("--run-dir", type=Path, required=True)
    copy.add_argument("--destination", type=Path, required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    result = create_backup(args.run_dir, args.destination) if args.command == "copy" else verify_backup(args.directory)
    print(compact(result))


if __name__ == "__main__":
    main()
