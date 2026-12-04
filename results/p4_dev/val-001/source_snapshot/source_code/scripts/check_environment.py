"""Save a credential-free local environment inventory (no training)."""
from datetime import datetime, timezone
import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys

import psutil
import torch

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/local/environment.json"))
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a fresh output path to preserve prior environment records")
    packages = ["torch", "transformers", "datasets", "numpy", "pandas", "pyarrow", "jinja2", "huggingface-hub", "psutil"]
    report = {
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "python_executable": sys.executable,
        "platform": platform.platform(), "architecture": platform.machine(),
        "physical_memory_bytes": psutil.virtual_memory().total,
        "logical_cpus": psutil.cpu_count(),
        "disk_free_bytes": shutil.disk_usage(ROOT).free,
        "packages": {p: importlib.metadata.version(p) for p in packages},
        "mps_built": torch.backends.mps.is_built(), "mps_available": torch.backends.mps.is_available(),
        "cuda_available": torch.cuda.is_available(),
        "project_git_root": subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, text=True).strip(),
        "project_git_branch": subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip(),
        "training_started": False,
    }
    # Keep only chip/core/memory fields. Never persist serial number, UUID or UDID.
    try:
        raw = subprocess.check_output(["system_profiler", "-json", "SPHardwareDataType"], text=True, timeout=20)
        item = json.loads(raw)["SPHardwareDataType"][0]
        report["hardware"] = {k: item[k] for k in ["chip_type", "physical_memory", "number_processors", "machine_model"] if k in item}
    except (OSError, subprocess.SubprocessError, KeyError, json.JSONDecodeError) as exc:
        report["hardware_query_error"] = type(exc).__name__
    dest = args.output
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
