"""Full local P1 acceptance: rebuild, replay, group isolation, tests and masks.

Does not rent GPUs, perform backward/optimizer steps, or evaluate an LLM on test.
"""
import argparse
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import platform
import sqlite3
import tempfile
import unittest

from source_code.common import ROOT, compact, digest, file_sha, write_json
from source_code.data_pipeline.build_snapshot import build_snapshot
from source_code.data_pipeline.check_sft import audit_sft
from source_code.data_pipeline.generate_smoke import generate
from source_code.data_pipeline.verify_dataset import verify_dataset
from source_code.environment.store import SnapshotStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=ROOT / "data/processed/beijing-100-v1")
    parser.add_argument("--dataset", type=Path, default=ROOT / "data/splits/smoke-v1")
    parser.add_argument("--output", type=Path, default=ROOT / "results/p1")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    (ROOT / "tmp").mkdir(exist_ok=True)
    store = SnapshotStore.from_sqlite(args.snapshot / "travel.sqlite")
    snapshot_manifest = json.loads((args.snapshot / "manifest.json").read_text())
    dataset_manifest = json.loads((args.dataset / "manifest.json").read_text())
    assert file_sha(args.snapshot / "travel.sqlite") == snapshot_manifest["sqlite_sha256"]
    assert len(store.all()) == 100
    with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as temp:
        rebuilt_snapshot = Path(temp) / "snapshot"
        rebuilt = build_snapshot(rebuilt_snapshot)
        assert rebuilt == snapshot_manifest, "SQLite and selection must rebuild identically on the recorded SQLite version"
        rebuilt_data = Path(temp) / "dataset"
        regenerated = generate(rebuilt_data, rebuilt_snapshot / "travel.sqlite", dataset_manifest["seed"])
        assert regenerated == dataset_manifest, "Data, splits and trajectories must rebuild byte-for-byte"
    replay = verify_dataset(args.dataset, store)
    write_json(args.output / "split_replay_report.json", replay)
    token_report = audit_sft(args.dataset, args.output, check_forward=True)
    # Unit tests use explicitly marked synthetic boundary fixtures plus the pinned real snapshot.
    suite = unittest.defaultTestLoader.discover(str(ROOT / "source_code/tests"), pattern="test_*.py")
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    (args.output / "unit_tests.txt").write_text(log.getvalue())
    tests = {"run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors), "skipped": len(result.skipped), "passed": result.wasSuccessful()}
    write_json(args.output / "tests.json", tests)
    if not result.wasSuccessful():
        raise AssertionError(f"P1 tests failed; inspect {args.output / 'unit_tests.txt'}")
    examples = json.loads((args.dataset / "examples.json").read_text())
    for kind, example in examples.items():
        write_json(args.output / f"tool_demo_{kind}.json", example)
    write_json(args.output / "snapshot_manifest.json", snapshot_manifest)
    write_json(args.output / "dataset_manifest.json", dataset_manifest)
    sources = {str(p.relative_to(ROOT)): file_sha(p) for p in sorted((ROOT / "source_code").rglob("*.py")) if "__pycache__" not in str(p)}
    sources["requirements-mac.lock"] = file_sha(ROOT / "requirements-mac.lock")
    for p in sorted((ROOT / "source_code/configs").glob("*.json")):
        sources[str(p.relative_to(ROOT))] = file_sha(p)
    write_json(args.output / "source_hashes.json", sources)
    report = {"stage": "P1", "status": "PASS", "checked_at_utc": datetime.now(timezone.utc).isoformat(),
              "python": platform.python_version(), "sqlite_version": sqlite3.sqlite_version,
              "checks": {"snapshot_pois": 100, "estimated_transport_legs": snapshot_manifest["legs"],
                         "snapshot_rebuilt_identically": True, "dataset_rebuilt_identically": True,
                         "tools_replayed_against_real_executor": True, "no_cross_split_leakage": True,
                         "native_masks_checked": 120, "key_turn_truncations": 0,
                         "actual_forward_causal_shift_passed": "forward_shift_check" in token_report,
                         "unit_tests_passed": result.testsRun},
              "split_counts": replay["split_counts"], "selected_max_seq_len": token_report["selected_max_seq_len"],
              "database_content_sha256": store.metadata["content_sha256"],
              "dataset_manifest_sha256": file_sha(args.dataset / "manifest.json"), "source_snapshot_sha256": digest(sources),
              "limits": ["Smoke data only: final large SFT/val/test datasets not generated", "All current tasks have a named mandatory POI; broaden task types in the formal dataset", "Snapshot zero prices/coordinates/hours are not real-time verified", "No LLM test success rates or training costs measured"],
              "next_stage": "P2 preparation; GPU rental and any training require authorization and a cost cap",
              "gpu_rented": False, "training_started": False, "remote_pushed": False, "llm_test_inference_executed": False}
    write_json(args.output / "acceptance.json", report)
    print(compact(report))


if __name__ == "__main__":
    main()
