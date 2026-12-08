"""Read-only assets/localhost preflight for a user-recorded course demonstration.

No model inference, training, external network or screen/microphone recording.
The user must still test their microphone, choose a group name and record video.
"""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import platform
import re
import shutil
import sys
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler

from source_code.common import ROOT, file_sha, write_json
from source_code.data_pipeline.verify_eda import verify as verify_eda

REPLAY_ID = "task-097cdac286e54f06"


def checked_file(root, relative, expected=None):
    path = (Path(root) / relative).resolve()
    if not path.is_relative_to(Path(root).resolve()) or not path.is_file():
        raise ValueError(f"Missing or invalid project file: {relative}")
    sha = file_sha(path)
    if expected is not None and sha != expected:
        raise ValueError(f"File hash mismatch: {relative}")
    return sha


def local_url(base):
    url = urlsplit(base)
    if (url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost"}
            or url.username or url.password or url.path not in {"", "/"}
            or url.query or url.fragment):
        raise ValueError("Recording checks only contact an HTTP localhost server")
    return base.rstrip("/")


def check(base):
    base = local_url(base)
    config = json.loads((ROOT / "source_code/configs/eval_v1.json").read_text())
    snapshot = json.loads((ROOT / "data/processed/beijing-100-v1/manifest.json").read_text())
    assets = {config[key]: checked_file(ROOT, config[key], config[key + "_sha256"])
              for key in ["official_weight", "sft_weight"]}
    assets[config["database"]] = checked_file(ROOT, config["database"], snapshot["sqlite_sha256"])
    dataset = ROOT / config["dataset_directory"]
    assets[str((dataset / "manifest.json").relative_to(ROOT))] = checked_file(
        ROOT, dataset / "manifest.json", config["dataset_manifest_sha256"])
    manifest = json.loads((dataset / "manifest.json").read_text())
    checked_file(dataset, "tasks/test.jsonl", manifest["files"]["tasks/test.jsonl"])
    evaluation = ROOT / "results/p4_test/test-001"
    checksums = json.loads((evaluation / "checksums.json").read_text())
    selected = ["metrics.json", "frozen.json", "figures/training_loss.svg", "figures/task_success.svg", "figures/task_latency.svg"]
    selected += [f"tasks/{mode}/{REPLAY_ID}.json" for mode in ["E1", "E2", "E3"]]
    for relative in selected:
        checked_file(evaluation, relative, checksums[relative])
    frozen = json.loads((evaluation / "frozen.json").read_text())
    for relative, sha in frozen["source_hashes"].items():
        checked_file(ROOT, relative, sha)
    eda = verify_eda(ROOT / "results/data_eda/eda-001")
    for relative in ["source_code/vendor/minimind/model/tokenizer.json", "results/p3_formal/training_metrics.json",
                     "docs/RECORDING_GUIDE.md", "docs/DEMO_SCRIPT.md", "application/frontend/dist/index.html"]:
        assets[relative] = checked_file(ROOT, relative)
    dist = ROOT / "application/frontend/dist"
    html = (dist / "index.html").read_text()
    bundles = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
    if not bundles:
        raise ValueError("Build the Vue application with make app-build")
    for bundle in bundles:
        assets[str((dist / bundle.lstrip("/")).relative_to(ROOT))] = checked_file(dist, bundle.lstrip("/"))

    opener = build_opener(ProxyHandler({}))
    responses = []
    def get(path, json_body=True):
        with opener.open(base + path, timeout=15) as response:
            body = response.read()
            if response.status != 200:
                raise ValueError(f"HTTP check failed: {path}")
            responses.append({"path": path, "status": response.status, "bytes": len(body)})
            return json.loads(body) if json_body else body.decode()
    health = get("/api/health")
    if (health["status"] != "ok" or health["training_started"] or health["inference_busy"]
            or health["device"] != "cpu" or health["dtype"] != "float32"):
        raise ValueError("Demo is not idle on the expected CPU/FP32 runtime")
    if not all(row["available"] for row in get("/api/models")):
        raise ValueError("Required local model weights are missing")
    stats = get("/api/dataset/stats")
    if stats["pois"] != 100 or stats["splits"] != {"train": 2000, "val": 200, "test": 200}:
        raise ValueError("Unexpected recording dataset")
    data = get("/api/dataset/eda")
    if data["summary"]["tools"]["events"] != 8690 or data["representation"]["supervised_tokens"] != 346:
        raise ValueError("EDA/representation evidence is inconsistent")
    metrics = get("/api/metrics")["evaluation"]
    if metrics["identity_sha256"] != frozen["identity_sha256"]:
        raise ValueError("Independent evaluation identity changed")
    replay = get("/api/replays/" + REPLAY_ID)
    if replay["source"] != "replay" or not replay["models"]["E2"]["assessment"].get("plan"):
        raise ValueError("Documented replay is unavailable")
    for name in ["training_loss", "task_success", "task_latency"]:
        if "<svg" not in get("/api/figures/" + name, False):
            raise ValueError("Invalid experiment SVG")
    figure_manifest = json.loads((ROOT / "results/data_eda/eda-001/figure_manifest.json").read_text())
    for name in figure_manifest["titles"]:
        if "<svg" not in get("/api/dataset/figures/" + name, False):
            raise ValueError("Invalid EDA SVG")
    page = get("/", False)
    if '<div id="app"></div>' not in page:
        raise ValueError("Local UI is not being served")
    for bundle in bundles:
        get(bundle, False)
    return {"status": "TECHNICAL_READY", "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Assets, saved evidence and localhost availability; no inference or actual recording",
        "url": base, "asset_hashes": assets, "http": responses, "eda_status": eda["status"],
        "frozen_source_files_unchanged": len(frozen["source_hashes"]), "replay_id": REPLAY_ID,
        "environment": {"python": sys.version.split()[0], "macos": platform.mac_ver()[0],
            "packages": {name: importlib.metadata.version(name) for name in ["torch", "transformers", "fastapi", "uvicorn"]},
            "avconvert_available": shutil.which("avconvert") is not None},
        "manual_checks_pending": ["Confirm group number and member names", "Test screen capture permission and chosen microphone with a short recording",
            "Record and preview the actual video; confirm <=600 seconds, >50% real app demonstration and MP4 output"],
        "model_inference_started": False, "training_started": False, "remote_gpu_contacted": False,
        "final_video_created": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Keep earlier checks; choose a fresh output/RUN_ID")
    result = check(args.base_url)
    write_json(args.output, result)
    print(json.dumps({"status": result["status"], "http_checks": len(result["http"]),
                      "output": str(args.output), "manual_checks_pending": result["manual_checks_pending"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
