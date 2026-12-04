"""Immutable, atomic inference/resume checkpoints and integrity verification."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import tempfile

import torch

from source_code.common import digest, file_sha


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w") as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)


def append_event(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def cpu_tree(value):
    if isinstance(value, torch.Tensor):
        return value.detach().cpu().clone()
    if isinstance(value, dict):
        return {k: cpu_tree(v) for k, v in value.items()}
    if isinstance(value, list):
        return [cpu_tree(v) for v in value]
    if isinstance(value, tuple):
        return tuple(cpu_tree(v) for v in value)
    return value


def save_checkpoint(run_dir, state, identity, validation_loss):
    """Caller must be at a completed optimizer-group boundary, with no live grads."""
    progress = state["progress"]
    name = f"group{progress['group_step']:06d}_epoch{progress['epoch']:02d}_batch{progress['next_batch']:04d}"
    parent = Path(run_dir) / "checkpoints"
    parent.mkdir(parents=True, exist_ok=True)
    target = parent / name
    if target.exists():
        raise FileExistsError(f"Never overwrite a checkpoint: {target}")
    temp = Path(tempfile.mkdtemp(prefix=".saving-", dir=parent))
    try:
        inference = {k: tensor.detach().cpu().half() for k, tensor in state["model"].items()}
        torch.save(inference, temp / "weights.pth")
        saved = cpu_tree(state)
        saved["identity_sha256"] = digest(identity)
        torch.save(saved, temp / "resume.pth")
        manifest = {"schema_version": 1, "progress": progress, "identity_sha256": digest(identity),
                    "validation_loss": validation_loss, "weight_role": "trained_sft" if progress["optimizer_updates"] else "official_start_copy",
                    "created_at_utc": datetime.now(timezone.utc).isoformat(),
                    "files": {p.name: {"sha256": file_sha(p), "bytes": p.stat().st_size} for p in sorted(temp.iterdir())}}
        atomic_json(temp / "manifest.json", manifest)
        # Flush file data before making the directory visible as a checkpoint.
        for p in temp.iterdir():
            with p.open("rb") as f:
                os.fsync(f.fileno())
        os.rename(temp, target)
    finally:
        if temp.exists():
            shutil.rmtree(temp)
    pointer = {"checkpoint": str(target.relative_to(run_dir)), "manifest_sha256": file_sha(target / "manifest.json"),
               "validation_loss": validation_loss, "optimizer_updates": progress["optimizer_updates"]}
    atomic_json(Path(run_dir) / "latest.json", pointer)
    best = Path(run_dir) / "best_trained.json"
    if progress["optimizer_updates"] and (not best.exists() or validation_loss < json.loads(best.read_text())["validation_loss"]):
        atomic_json(best, pointer)
    return target


def verify_checkpoint(path, identity=None):
    path = Path(path).resolve()
    manifest = json.loads((path / "manifest.json").read_text())
    if set(manifest["files"]) != {"resume.pth", "weights.pth"}:
        raise ValueError("Checkpoint must contain both inference and recovery weights")
    for name, spec in manifest["files"].items():
        file = path / name
        if file.stat().st_size != spec["bytes"] or file_sha(file) != spec["sha256"]:
            raise ValueError(f"Checkpoint integrity failure: {name}")
    if identity is not None and manifest["identity_sha256"] != digest(identity):
        raise ValueError("Code/data/config/runtime identity changed; start a new run")
    return manifest


def latest_checkpoint(run_dir):
    root = Path(run_dir).resolve()
    pointer = json.loads((root / "latest.json").read_text())
    path = (root / pointer["checkpoint"]).resolve()
    if path.parent != root / "checkpoints" or not path.is_dir():
        raise ValueError("Invalid checkpoint pointer")
    if file_sha(path / "manifest.json") != pointer["manifest_sha256"]:
        raise ValueError("Latest checkpoint manifest hash mismatch")
    verify_checkpoint(path)
    return path


def recover_run_pointers(run_dir, identity):
    """Under the run lock, finish a publish interrupted after directory rename.

    Fully published directories are immutable and hash-verified. Hidden saving
    directories are never considered. A corrupt existing pointer is not hidden
    by silently falling back to another version.
    """
    root = Path(run_dir).resolve()
    if (root / "latest.json").exists():
        verify_checkpoint(latest_checkpoint(root), identity)
    versions = []
    for path in sorted((root / "checkpoints").glob("group*")):
        if path.is_dir():
            versions.append((path, verify_checkpoint(path, identity)))
    if not versions:
        raise ValueError("No complete checkpoint is available for recovery")
    newest = max(versions, key=lambda item: item[1]["progress"]["group_step"])
    trained = [item for item in versions if item[1]["progress"]["optimizer_updates"] > 0]
    best = min(trained, key=lambda item: item[1]["validation_loss"]) if trained else None
    repaired = []
    for name, selected in [("latest.json", newest), ("best_trained.json", best)]:
        if selected is None:
            continue
        path, manifest = selected
        pointer = {"checkpoint": str(path.relative_to(root)), "manifest_sha256": file_sha(path / "manifest.json"),
                   "validation_loss": manifest["validation_loss"], "optimizer_updates": manifest["progress"]["optimizer_updates"]}
        target = root / name
        if not target.exists() or json.loads(target.read_text()) != pointer:
            atomic_json(target, pointer)
            repaired.append(name)
    return repaired


def load_resume(path, identity):
    verify_checkpoint(path, identity)
    state = torch.load(Path(path) / "resume.pth", map_location="cpu", weights_only=True)
    if state["identity_sha256"] != digest(identity):
        raise ValueError("Recovery payload identity mismatch")
    return state
