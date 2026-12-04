"""Read-only artifact verification, then save a P0 acceptance record.

Does not download, generate tasks, train, rent a GPU, or evaluate a test set.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return json.loads((ROOT / path).read_text())


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    checks = {}
    lock = read("source_code/configs/sources.lock.json")
    for source in lock["huggingface"]:
        inventory = ROOT / source["inventory"]
        assert sha256(inventory) == source["inventory_sha256"], inventory
        assert json.loads(inventory.read_text())["metadata"]["sha"] == source["revision"]
    checks["locked_hf_revisions"] = len(lock["huggingface"])
    manifest = read("results/p0/download_manifest.json")
    for item in manifest:
        assert any(s["repo"] == item["repo"] and s["revision"] == item["revision"] for s in lock["huggingface"])
        p = ROOT / item["local_path"]
        assert p.stat().st_size == item["bytes"], p
        assert sha256(p) == item["sha256"], p
        if item["upstream_lfs_sha256"]:
            assert item["sha256"] == item["upstream_lfs_sha256"], p
    checks["downloaded_assets_sha256"] = len(manifest)
    selected = read("results/p0/github_metadata/minimind_selected_files.json")
    for item in selected:
        p = ROOT / "source_code/vendor/minimind" / item["path"]
        assert sha256(p) == item["sha256"], p
    checks["vendored_upstream_blobs_unchanged"] = len(selected)
    config = read("source_code/configs/minimind3.json")
    cpu = read("results/p0/inference_cpu_fp32.json")
    assert cpu["device"] == "cpu" and cpu["dtype"] == "float32"
    assert cpu["unique_parameters"] == 63_912_192
    assert cpu["strict_load"] == {"missing_keys": [], "unexpected_keys": []}
    assert all(cpu["config"][k] == value for k, value in config.items())
    assert all(p["ended_with_eos"] for p in cpu["probes"])
    call = next(p for p in cpu["probes"] if p["name"] == "tool_call")
    assert call["tool_parse_error"] is None
    assert call["parsed_tool_calls"] == [{"name": "search_attractions", "arguments": {"city": "北京"}}]
    checks["cpu_fp32_strict_load_and_short_generation"] = True
    checks["actual_model_tool_call_parsed"] = True
    for name in ("inference_mps_fp32.json", "inference_mps_fp16.json"):
        mps = read("results/p0/" + name)
        assert mps["checkpoint_sha256"] == cpu["checkpoint_sha256"]
        assert all(p["ended_with_eos"] for p in mps["probes"])
        checks[name.removesuffix(".json")] = True
    native = read("results/p0/native_protocol_check.json")
    for k in ("supervised_tool_call", "supervised_final_answer", "system_user_tool_padding_masked", "shift_verified_by_actual_forward"):
        assert native[k], k
    assert not native["truncated"] and native["negative_parser_checks_passed"] == 6
    checks["native_template_labels_shift_and_parser_guards"] = True
    data = read("results/p0/data_profile.json")
    assert data["member_checksums_verified"] == 132
    assert sum(c["rows"] for c in data["cities"].values()) == 3413
    checks["sandbox_members_verified"] = 132
    checks["poi_cities_profiled"] = len(data["cities"])
    root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, text=True).strip()
    assert Path(root) == ROOT
    checks["project_git_isolated"] = True
    for path in ("docs/SOURCE_AUDIT.md", "docs/PROGRESS.md", "docs/IMPLEMENTATION_PLAN.md", "THIRD_PARTY_NOTICES.md", "requirements-mac.lock", "source_code/configs/sources.lock.json"):
        assert (ROOT / path).is_file(), path
    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(), "stage": "P0", "status": "PASS",
        "checks": checks, "default_inference": {"device": "cpu", "dtype": "float32", "threads": 4},
        "scope": "Compatibility, source audit, and implementation planning only; not P1 acceptance or model-quality evaluation.",
        "open_items_for_next_stage": ["Deterministic thinking-tag preprocessing", "100-POI city subset and independent environment", "Leakage-safe task splits and full-trajectory token-length audit", "Versioned training/recovery checkpoints before P2"],
        "unverified_external_items": ["Blackboard exact cutoff time/group ID and course AI policy", "Current AutoDL GPU price and availability"],
        "gpu_rented": False, "training_started": False, "remote_pushed": False,
        "input_documents": [{"path": p, "sha256": sha256(ROOT / p)} for p in ["PROJECT_SPEC.md", "IERG4320-IEMS5726A_2026-27_ProjectInstructions.pdf"]],
    }
    dest = ROOT / "results/p0/acceptance.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
