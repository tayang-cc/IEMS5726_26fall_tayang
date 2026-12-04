"""Record one already-authorized CUDA SFT process, including complete stdout.

The training module still enforces pinned official weights/configs, Linux/CUDA,
and a finite SFT stage. This wrapper never rents resources or publishes weights.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from source_code.common import ROOT, compact, file_sha, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--record-dir", type=Path, required=True)
    parser.add_argument("--hourly-rate-yuan", type=float, required=True)
    parser.add_argument("--observed-start-utc", required=True)
    parser.add_argument("--no-cost-cap", action="store_true", required=True, help="User explicitly waived the cap for this run")
    args = parser.parse_args()
    run, records = args.run_dir.resolve(), args.record_dir.resolve()
    records.mkdir(parents=True, exist_ok=True)
    record = records / "process_record.json"
    stdout = records / "stdout.log"
    if record.exists() or stdout.exists():
        raise FileExistsError("Use a new process record directory")
    command = [sys.executable, "-u", "-m", "source_code.training.train_sft", "--config", str(args.config.resolve()),
               "--execute", "--run-dir", str(run), "--hourly-rate-yuan", str(args.hourly_rate_yuan), "--no-cost-cap",
               "--observed-start-utc", args.observed_start_utc]
    session = str(time.time_ns())
    report = {"session_id": session, "command": command, "cwd": str(ROOT), "wrapper_sha256": file_sha(Path(__file__)),
              "started_at_utc": datetime.now(timezone.utc).isoformat(), "wrapper_pid": os.getpid(),
              "user_waived_cost_cap": True, "hourly_rate_yuan": args.hourly_rate_yuan,
              "observed_cost_start_utc": args.observed_start_utc, "actual_rental_start_unknown": True,
              "note": "Cost observation includes setup; not an actual bill. Training success requires the model process status and returned backups."}
    started = time.monotonic()
    with stdout.open("x") as log:
        process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        report.update(child_pid=process.pid, process_state="running")
        write_json(record, report)
        result = process.wait()
    report.update(returncode=result, process_state="exited", finished_at_utc=datetime.now(timezone.utc).isoformat(),
                  wall_seconds=time.monotonic() - started)
    write_json(record, report)
    # Add process-level evidence to the run BEFORE the immutable backup manifest.
    if (run / "context.json").exists():
        target = run / "process_records" / session
        target.mkdir(parents=True, exist_ok=False)
        shutil.copyfile(record, target / "process_record.json")
        shutil.copyfile(stdout, target / "stdout.log")
        shutil.copyfile(Path(__file__), target / "launcher.py")
    print(compact({"returncode": result, "wall_seconds": report["wall_seconds"], "run_dir": str(run)}), flush=True)
    raise SystemExit(result if result >= 0 else 128 - result)


if __name__ == "__main__":
    main()
