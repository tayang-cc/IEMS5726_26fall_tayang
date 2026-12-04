"""Deterministic AutoDL transfer package. Not the course source-code archive.

Contains the official baseline + train/val, and excludes all test/oracle data.
Only explicitly listed source/config/data files are copied; no credentials/caches.
"""
import argparse
import gzip
import io
import json
from pathlib import Path
import tarfile

from source_code.common import ROOT, compact, digest, file_sha, write_json
from source_code.training.constants import BASE_SHA256
from source_code.training.provenance import project_git

PREFIX = "minimind-travel-p2"


def bundle_paths(stage="smoke"):
    paths = [ROOT / "source_code/__init__.py", ROOT / "source_code/common.py", ROOT / "source_code/data_pipeline/__init__.py",
             ROOT / "source_code/data_pipeline/check_sft.py", ROOT / "source_code/tests/__init__.py", ROOT / "source_code/tests/test_training.py",
             ROOT / "requirements-linux.in", ROOT / "requirements-linux.lock", ROOT / "THIRD_PARTY_NOTICES.md",
             ROOT / "docs/AUTODL_SMOKE.md", ROOT / "docs/DATA_CARD.md", ROOT / "docs/SOURCE_AUDIT.md",
             ROOT / "results/p0/github_metadata/minimind_selected_files.json", ROOT / "results/p1/acceptance.json",
             ROOT / "models/official/minimind3/full_sft_768.pth"]
    for directory in ["source_code/training", "source_code/environment", "source_code/inference", "source_code/data_pipeline"]:
        paths.extend(sorted((ROOT / directory).glob("*.py")))
    paths.extend(sorted((ROOT / "source_code/configs").glob("*.json")))
    if stage == "formal":
        paths.append(ROOT / "docs/DIRECT_FORMAL_SFT.md")
        paths.append(ROOT / "source_code/scripts/prepare_linux_wheels.py")
    for relative in ["__init__.py", "model/__init__.py", "model/model_minimind.py", "model/tokenizer.json", "model/tokenizer_config.json",
                     "dataset/__init__.py", "dataset/lm_dataset.py", "LICENSE", "UPSTREAM.md"]:
        # The upstream root is a Python namespace package and may have no __init__.py.
        path = ROOT / "source_code/vendor/minimind" / relative
        if relative != "__init__.py" or path.exists():
            paths.append(path)
    data = ROOT / ("data/splits/formal-v1" if stage == "formal" else "data/splits/smoke-v1")
    paths.append(data / "manifest.json")
    for folder in ["native_sft", "metadata", "tasks"]:
        paths.extend(data / folder / f"{split}.jsonl" for split in ["train", "val"])
    return sorted(set(paths))


def create_bundle(output, evidence_path, stage="smoke", include_base=True):
    output = Path(output)
    paths = bundle_paths(stage) if stage != "smoke" else bundle_paths()
    prefix = "minimind-travel-formal-v1" if stage == "formal" else PREFIX
    if file_sha(ROOT / "models/official/minimind3/full_sft_768.pth") != BASE_SHA256:
        raise ValueError("Baseline integrity failed")
    files = {}
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing/unsafe transfer input: {path}")
        relative = path.relative_to(ROOT).as_posix()
        if "/test.jsonl" in relative or "/oracles/" in relative or ".env" in path.name:
            raise ValueError("Test/oracle/credential files are forbidden in the training transfer package")
        files[relative] = {"bytes": path.stat().st_size, "sha256": file_sha(path)}
    manifest = {"schema_version": 1, "purpose": f"AutoDL {stage} SFT transfer, not course submission", "project_git": project_git(),
                "official_base_sha256": BASE_SHA256, "files": files, "input_snapshot_sha256": digest(files),
                "test_data_included": False, "training_started": False,
                "requires_existing_official_base": not include_base}
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError("Use a new bundle path; never silently overwrite an upload artifact")
    temp = output.with_name(output.name + ".partial")
    try:
        with temp.open("wb") as raw, gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0, compresslevel=4) as zipped:
            with tarfile.open(fileobj=zipped, mode="w|") as archive:
                for relative, spec in files.items():
                    if not include_base and relative == "models/official/minimind3/full_sft_768.pth":
                        continue
                    item = tarfile.TarInfo(f"{prefix}/{relative}")
                    item.size, item.mode, item.mtime = spec["bytes"], 0o644, 0
                    with (ROOT / relative).open("rb") as f:
                        archive.addfile(item, f)
                item = tarfile.TarInfo(f"{prefix}/transfer_manifest.json")
                item.size, item.mode, item.mtime = len(manifest_bytes), 0o644, 0
                archive.addfile(item, io.BytesIO(manifest_bytes))
        temp.rename(output)
    finally:
        if temp.exists():
            temp.unlink()
    receipt = {"archive": str(output), "bytes": output.stat().st_size, "sha256": file_sha(output), "manifest": manifest}
    write_json(evidence_path, receipt)
    return receipt


def verify_transfer(directory):
    directory = Path(directory).resolve()
    manifest = json.loads((directory / "transfer_manifest.json").read_text())
    if digest(manifest["files"]) != manifest["input_snapshot_sha256"] or manifest["test_data_included"]:
        raise ValueError("Transfer manifest mismatch")
    for relative, spec in manifest["files"].items():
        path = directory / relative
        if path.is_symlink() or directory not in path.resolve().parents:
            raise ValueError("Invalid transfer path")
        if path.stat().st_size != spec["bytes"] or file_sha(path) != spec["sha256"]:
            raise ValueError(f"Transfer file mismatch: {relative}")
    for path in (directory / "data").rglob("*"):
        if path.is_file() and (path.name == "test.jsonl" or "oracles" in path.parts):
            raise ValueError("Test data must not be present on the training host")
    return {"status": "PASS", "files_verified": len(manifest["files"]), "test_data_present": False, "training_started": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--evidence", type=Path, required=True)
    build.add_argument("--stage", choices=["smoke", "formal"], default="smoke")
    build.add_argument("--without-base", action="store_true", help="Overlay only: existing baseline must match its full manifest SHA")
    verify = sub.add_parser("verify")
    verify.add_argument("--directory", type=Path, default=ROOT)
    args = parser.parse_args()
    if args.command == "build":
        result = create_bundle(args.output, args.evidence, args.stage, not args.without_base)
        print(compact({k: v for k, v in result.items() if k != "manifest"}))
    else:
        print(compact(verify_transfer(args.directory)))


if __name__ == "__main__":
    main()
