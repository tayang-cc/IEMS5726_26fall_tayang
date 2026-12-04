"""Local-only P2 preparation acceptance; never executes a training command.

Checks real input loading, the local regression suite, and the actual extracted
upload archive. CUDA backward/update/restart and cloud costs remain unverified.
"""
import argparse
import compileall
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

import torch

from source_code.common import ROOT, compact, file_sha, write_json
from source_code.training.bundle import PREFIX, bundle_paths
from source_code.training.config import load_config
from source_code.training.preflight import prepare


def run_check(command, cwd, log_path):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=180,
                            env={**os.environ, "UV_CACHE_DIR": str(ROOT / ".cache/uv")})
    log_path.write_text(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(f"Check failed ({result.returncode}); see {log_path}")
    return result.stdout, result.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT / "output/autodl/minimind-travel-p2-smoke.tar.gz")
    parser.add_argument("--receipt", type=Path, default=ROOT / "results/p2_preparation/transfer_receipt.json")
    parser.add_argument("--output", type=Path, default=ROOT / "results/p2_preparation")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    (ROOT / "tmp").mkdir(exist_ok=True)
    torch.set_num_threads(4)

    report, model, tokenizer, data = prepare(load_config(ROOT / "source_code/configs/sft_smoke.json"))
    write_json(args.output / "preflight.json", report)
    del model, tokenizer, data
    if not compileall.compile_dir(ROOT / "source_code", quiet=1):
        raise RuntimeError("Python compilation failed")

    suite = unittest.defaultTestLoader.discover(str(ROOT / "source_code/tests"), pattern="test_*.py")
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    (args.output / "unit_tests.txt").write_text(log.getvalue())
    tests = {"run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
             "skipped": len(result.skipped), "passed": result.wasSuccessful(),
             "training_executed": False, "checkpoint_tests_use_synthetic_temporary_payloads": True}
    write_json(args.output / "tests.json", tests)
    if not result.wasSuccessful() or result.skipped:
        raise RuntimeError("Local regression tests failed/skipped; see unit_tests.txt")

    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("uv is required for the local dependency consistency check")
    run_check([uv, "pip", "check", "--python", sys.executable], ROOT, args.output / "dependencies.txt")
    lock = (ROOT / "requirements-linux.lock").read_text()
    stanzas = re.findall(r"^([a-zA-Z0-9_.-]+==[^\n]+(?:\n[ \t]+[^\n]+)*)", lock, re.MULTILINE)
    if not stanzas or any("--hash=sha256:" not in stanza for stanza in stanzas):
        raise RuntimeError("Every Linux dependency must have wheel hashes")
    if "torch==2.6.0" not in lock or "nvidia-cuda-runtime-cu12==12.4.127" not in lock:
        raise RuntimeError("Linux Torch/CUDA resolution changed")

    receipt = json.loads(args.receipt.read_text())
    if file_sha(args.archive) != receipt["sha256"] or args.archive.stat().st_size != receipt["bytes"]:
        raise RuntimeError("Actual upload archive differs from its receipt")
    manifest = receipt["manifest"]
    expected_inputs = {p.relative_to(ROOT).as_posix(): {"bytes": p.stat().st_size, "sha256": file_sha(p)} for p in bundle_paths()}
    if manifest["files"] != expected_inputs:
        raise RuntimeError("Bundle inputs changed after packaging; make a new version")
    if manifest["project_git"]["head_commit"] is None:
        raise RuntimeError("Record a local project Git commit before creating the final upload package")

    with tempfile.TemporaryDirectory(dir=ROOT / "tmp", prefix="p2-transfer-check-") as temporary:
        with tarfile.open(args.archive) as archive:
            members = archive.getmembers()
            expected = {f"{PREFIX}/{name}" for name in manifest["files"]} | {f"{PREFIX}/transfer_manifest.json"}
            if len(members) != len(expected) or {m.name for m in members} != expected or not all(m.isfile() for m in members):
                raise RuntimeError("Unexpected, duplicate, or non-file archive members")
            archive.extractall(temporary, filter="data")
        extracted = Path(temporary) / PREFIX
        if json.loads((extracted / "transfer_manifest.json").read_text()) != manifest:
            raise RuntimeError("Inner and outer transfer manifests differ")
        stdout, _ = run_check([sys.executable, "-S", "-m", "source_code.training.bundle", "verify"], extracted, args.output / "extracted_stdlib_verify.txt")
        transfer = json.loads(stdout)
        run_check([sys.executable, "-m", "source_code.training.train_sft", "--output", str((args.output / "extracted_preflight.json").resolve())],
                  extracted, args.output / "extracted_preflight.txt")
        extracted_report = json.loads((args.output / "extracted_preflight.json").read_text())
        if extracted_report["identity"]["code_hashes"] != report["identity"]["code_hashes"]:
            raise RuntimeError("Extracted runtime source differs from the checked source")
        _, stderr = run_check([sys.executable, "-m", "unittest", "source_code.tests.test_training", "-v"], extracted, args.output / "extracted_unit_tests.txt")
        match = re.search(r"Ran (\d+) tests", stderr)
        if not match:
            raise RuntimeError("No packaged preparation tests ran")
        packaged_tests = int(match.group(1))

    sources = {p.relative_to(ROOT).as_posix(): file_sha(p) for p in sorted((ROOT / "source_code").rglob("*.py"))}
    for p in sorted((ROOT / "source_code/configs").glob("*.json")):
        sources[p.relative_to(ROOT).as_posix()] = file_sha(p)
    sources.update({name: file_sha(ROOT / name) for name in ["requirements-mac.lock", "requirements-linux.lock", "Makefile"]})
    write_json(args.output / "source_hashes.json", sources)
    acceptance = {"stage": "P2 local preparation only", "status": "LOCAL_PREPARATION_PASS",
                  "checked_at_utc": datetime.now(timezone.utc).isoformat(), "p2_training_acceptance_complete": False,
                  "checks": {"strict_official_load": True, "unique_parameters": report["unique_parameters"],
                             "train_rows": 100, "validation_rows": 20, "independent_token_masks_checked": 120,
                             "local_regression_tests_passed": result.testsRun, "packaged_preparation_tests_passed": packaged_tests,
                             "python_compilation": True, "mac_dependency_consistency": True, "hashed_linux_packages": len(stanzas),
                             "linux_packages_installed_on_Mac": False, "extracted_stdlib_verification": transfer,
                             "extracted_preflight_passed": True, "test_data_in_transfer": False},
                  "archive": {"path": str(args.archive), "bytes": receipt["bytes"], "sha256": receipt["sha256"],
                              "files": len(manifest["files"]), "project_git": manifest["project_git"]},
                  "not_verified": ["Linux installation and CUDA forward/backward/optimizer updates",
                                   "CUDA continuous/resumed training equivalence", "3072-token GPU peak memory, speed and real billing",
                                   "Actually trained weights, full backup return, Mac load and validation"],
                  "gpu_rented": False, "training_started": False, "remote_pushed": False, "llm_test_inference_executed": False}
    write_json(args.output / "acceptance.json", acceptance)
    print(compact(acceptance))


if __name__ == "__main__":
    main()
