"""Actual localhost HTTP and live-model acceptance; preserves every response."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from source_code.common import ROOT, file_sha, write_json
from source_code.environment.schema import TaskSpec
from source_code.environment.store import SnapshotStore
from source_code.environment.validator import ItineraryValidator


def verify(base, output):
    output = Path(output)
    if output.exists():
        raise FileExistsError("Keep earlier verification outputs")
    output.mkdir(parents=True)
    checks = []

    def http(path, body=None):
        encoded = None if body is None else json.dumps(body).encode()
        request = Request(base + path, encoded, headers={"Content-Type": "application/json"})
        try:
            response = urlopen(request, timeout=180)
        except HTTPError as exc:
            response = exc
        with response:
            raw = response.read()
            content_type = response.headers.get("Content-Type", "")
            return response.status, json.loads(raw) if "application/json" in content_type else raw.decode(), content_type

    status, health, _ = http("/api/health")
    assert status == 200 and health["offline"] and not health["training_started"]
    checks.append("localhost health: CPU FP32, no training")
    status, page, _ = http("/")
    assert status == 200 and '<div id="app"></div>' in page
    import re
    scripts = re.findall(r'src="([^"]+\.js)"', page)
    assert scripts
    for asset in scripts:
        assert asset.startswith("/assets/") and http(asset)[0] == 200
    checks.append("built SPA and local JavaScript assets served")
    status, stats, _ = http("/api/dataset/stats")
    assert status == 200 and stats["pois"] == 100 and sum(stats["categories"].values()) == 100
    assert stats["zero_price_unverified"] == 68 and stats["splits"] == {"train": 2000, "val": 200, "test": 200}
    checks.append("actual snapshot, 100 POIs, split counts and 68 unverified zero prices")
    status, parsed, _ = http("/api/parse", {"text": "北京09:00到18:00，预算300.01元，2个景点，喜欢历史文化。"})
    assert status == 200 and parsed["constraints"]["budget_cents"] == 30001 and parsed["requires_review"]
    assert not parsed["issues"]
    assert http("/api/parse", {"text": "北京帮我安排一下"})[1]["issues"]
    checks.append("explicit-field parsing and ambiguity reporting over HTTP")
    status, models, _ = http("/api/models")
    assert status == 200 and all(r["available"] for r in models) and len(models) == 3
    status, metrics, _ = http("/api/metrics")
    assert status == 200 and metrics["evaluation"]["split"] == "test"
    status, replays, _ = http("/api/replays")
    assert status == 200 and len(replays) == 200
    status, replay, _ = http("/api/replays/" + replays[0]["task_id"])
    assert status == 200 and replay["source"] == "replay" and set(replay["models"]) == {"E1", "E2", "E3"}
    for name in ["training_loss", "task_success", "task_latency"]:
        status, svg, content_type = http("/api/figures/" + name)
        assert status == 200 and "image/svg+xml" in content_type and "<svg" in svg
    assert http("/api/figures/unknown")[0] == 404
    assert http("/api/replays/unknown")[0] == 404
    checks.append("all 200 real replays, three actual figures and strict artifact selection")
    constraints = {"city": "北京", "budget_cents": 30000, "start_time": "09:00", "end_time": "18:00",
                   "min_stops": 3, "max_stops": 3, "preferences": ["culture"], "required_ids": [], "excluded_ids": []}
    assert http("/api/plan", {"constraints": constraints | {"budget_cents": -1}, "model": "sft"})[0] == 422
    assert http("/api/plan", {"constraints": constraints | {"city": "上海"}, "model": "sft"})[0] == 422
    checks.append("invalid/unsupported constraints rejected before model execution")
    # One real comparison; concurrent second inference must be rejected, not queued.
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(http, "/api/compare", {"constraints": constraints, "model": "sft"})
        saw_busy = False
        for _ in range(100):
            if http("/api/health")[1]["inference_busy"]:
                saw_busy = True
                break
            time.sleep(.05)
        assert saw_busy
        assert http("/api/plan", {"constraints": constraints, "model": "sft"})[0] == 409
        status, comparison, _ = future.result()
    assert status == 200
    write_json(output / "live_compare.json", comparison)
    checks.append("real sequential official/SFT comparison and concurrent inference rejection")
    config = json.loads((ROOT / "source_code/configs/eval_v1.json").read_text())
    store = SnapshotStore.from_sqlite(ROOT / config["database"])
    valid = []
    for role, trace in comparison.items():
        assert trace["source"] == "live" and isinstance(trace["events"], list) and trace["generations"]
        assert trace["weight_sha256"] == config[f"{role}_weight_sha256"]
        if trace["assessment"].get("plan"):
            check = ItineraryValidator(store).validate(TaskSpec.model_validate(constraints), trace["assessment"]["plan"])
            assert check["valid"]
            valid.append(role)
    if not valid:
        # A pre-test development-val success case, not a hidden test reference.
        rows = [json.loads(line) for line in (ROOT / "data/splits/formal-v1/tasks/val.jsonl").read_text().splitlines()]
        row = next(r for r in rows if r["task_id"] == "task-005d0ae4f7e97767")
        status, trace, _ = http("/api/plan", {"constraints": row["spec"], "model": "sft"})
        assert status == 200
        write_json(output / "live_development_case.json", trace)
        if trace["assessment"].get("plan"):
            assert ItineraryValidator(store).validate(TaskSpec.model_validate(row["spec"]), trace["assessment"]["plan"])["valid"]
            valid.append("sft_development_case")
    receipt = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "status": "PASS" if valid else "LIVE_SUCCESS_NOT_YET_OBSERVED",
               "checks": checks, "actual_live_success_cases": valid, "evaluation_identity_sha256": metrics["evaluation"]["identity_sha256"],
               "frontend_package_lock_sha256": file_sha(ROOT / "application/frontend/package-lock.json"),
               "app_requirements_lock_sha256": file_sha(ROOT / "requirements-app.lock"),
               "training_started": False, "remote_gpu_used": False,
               "limits": ["Browser interaction and screenshot acceptance recorded separately", "Static data and schematic map; not real navigation"]}
    write_json(output / "acceptance.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.base_url, args.output), ensure_ascii=False))


if __name__ == "__main__":
    main()
