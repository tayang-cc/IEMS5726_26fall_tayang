"""AutoDL-only pinned-stage SFT. Default mode is read-only preflight, never training.

Execution requires --execute and actual GPU rate, plus a cap or explicit waiver.
There is no CPU/MPS, pretrain, RL, new-tokenizer, or random-start training path.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import shutil
import time
import traceback

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import torch

from source_code.common import ROOT, compact
from source_code.training.checkpoints import append_event, atomic_json, latest_checkpoint, load_resume, recover_run_pointers, save_checkpoint
from source_code.training.config import load_config, planned_groups
from source_code.training.control import CostGuard, UncappedCostTracker, capture_rng, epoch_batches, learning_rate, require_training_device, restore_rng, run_lock, setup_seed
from source_code.training.preflight import prepare
from source_code.training.metrics import masked_validation_loss


def stack_batch(rows, indexes, device):
    ids = torch.stack([rows[i][0] for i in indexes]).to(device)
    labels = torch.stack([rows[i][1] for i in indexes]).to(device)
    return ids, labels


def validation_loss(model, rows, batch_size, precision):
    return masked_validation_loss(model, rows, batch_size, "cuda", precision)


def execute(config, run_dir, guard, resume=False):
    # This guard precedes model/optimizer construction and all gradient operations.
    require_training_device()
    if not guard.permits():
        raise RuntimeError("No authorized rental budget remains after the backup reserve")
    setup_seed(config.seed)
    report, model, tokenizer, data = prepare(config, require_cuda=True)
    identity = report["identity"]
    precision = identity["precision"]
    model.train()
    optimizer = torch.optim.AdamW(model.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay, foreach=False)
    scaler = torch.amp.GradScaler("cuda", enabled=precision == "float16")
    run_dir = Path(run_dir).resolve()
    run_dir.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(run_dir.parent).free < 16 * 1024**3:
        raise RuntimeError("Keep at least 16 GiB free for immutable checkpoints and a complete second backup")
    with run_lock(run_dir):
        context = run_dir / "context.json"
        progress = {"epoch": 0, "next_batch": 0, "group_step": 0, "optimizer_updates": 0,
                    "samples_seen": 0, "compute_tokens": 0, "supervised_tokens": 0, "text_tokens": 0, "overflow_skips": 0}
        if resume:
            if not context.exists() or json.loads(context.read_text())["identity"] != identity:
                raise ValueError("Resume requires unchanged code/config/data/runtime")
            repaired = recover_run_pointers(run_dir, identity)
            if repaired:
                append_event(run_dir / "events.jsonl", {"event": "recovered_published_checkpoint_pointers", "pointers": repaired})
            state = load_resume(latest_checkpoint(run_dir), identity)
            model.load_state_dict(state["model"], strict=True)
            optimizer.load_state_dict(state["optimizer"])
            scaler.load_state_dict(state["scaler"])
            progress = state["progress"]
            restore_rng(state["rng"])
            del state
        else:
            if context.exists() or (run_dir / "checkpoints").exists():
                raise FileExistsError("Use a fresh run directory or explicit --resume")
            atomic_json(context, {"identity": identity, "provider_declared": "AutoDL", "purpose": f"{config.train_rows}-row {config.stage} SFT", "test_accessed": False})
            atomic_json(run_dir / "train_config.json", config.serialized())
            atomic_json(run_dir / "model_config.json", json.loads((ROOT / config.model_config_path).read_text()))
            tokenizer.save_pretrained(run_dir / "tokenizer")
            # Preserve original tokenizer assets in addition to any HF-generated files.
            for name in ["tokenizer.json", "tokenizer_config.json"]:
                shutil.copyfile(ROOT / "source_code/vendor/minimind/model" / name, run_dir / "tokenizer" / name)
            atomic_json(run_dir / "preflight.json", report)
            # Preserve the exact runtime code/lock snapshot once per run.
            for relative in identity["code_hashes"]:
                target = run_dir / "provenance" / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
        session_id = str(time.time_ns())
        session = {"at_utc": datetime.now(timezone.utc).isoformat(), "session_id": session_id, "event": "resume" if resume else "start",
                   "billing_start_timestamp": guard.billing_start_timestamp, "observed_cost_start_timestamp": guard.start,
                   "hourly_rate_yuan": guard.rate, "cost_cap_yuan": guard.cap, "user_explicitly_waived_cost_cap": guard.cap is None,
                   "reserve_seconds": guard.reserve, "cost_basis": guard.cost_basis,
                   "cost_note": "GPU rental estimate only; stopping this process does not stop cloud billing"}
        append_event(run_dir / "events.jsonl", session)
        total_groups = planned_groups(config, len(data["train"]))
        duration_estimate = 30.0
        try:
            def save_current(loss):
                torch.cuda.synchronize()
                state = {"model": model.state_dict(), "optimizer": optimizer.state_dict(), "scaler": scaler.state_dict(),
                         "progress": dict(progress), "rng": capture_rng()}
                checkpoint = save_checkpoint(run_dir, state, identity, loss)
                append_event(run_dir / "events.jsonl", {"event": "checkpoint", "checkpoint": checkpoint.name,
                             "session_id": session_id, "group_step": progress["group_step"], "validation_loss": loss, "optimizer_updates": progress["optimizer_updates"]})
                return checkpoint

            if not resume:
                baseline_val = validation_loss(model, data["val"], config.validation_batch_size, precision)
                save_current(baseline_val)
            else:
                baseline_val = None
            torch.cuda.reset_peak_memory_stats()
            for epoch in range(progress["epoch"], config.epochs):
                batches = epoch_batches(len(data["train"]), config.batch_size, config.seed, epoch)
                cursor = progress["next_batch"] if epoch == progress["epoch"] else 0
                while cursor < len(batches):
                    if not guard.permits(duration_estimate):
                        raise BudgetStop("Estimated GPU cost reached the stop threshold; backup and stop billing manually")
                    group = batches[cursor:cursor + config.accumulation_steps]
                    target_count = sum(int((data["train"][i][1][1:] != -100).sum()) for batch in group for i in batch)
                    if not target_count:
                        raise RuntimeError("Empty supervision")
                    next_step = progress["group_step"] + 1
                    rate = learning_rate(next_step, total_groups, config.learning_rate, config.warmup_ratio)
                    for params in optimizer.param_groups:
                        params["lr"] = rate
                    optimizer.zero_grad(set_to_none=True)
                    torch.cuda.synchronize()
                    started = time.perf_counter()
                    loss_sum, sample_count, text_tokens = 0.0, 0, 0
                    for batch in group:
                        ids, labels = stack_batch(data["train"], batch, "cuda")
                        count = int((labels[:, 1:] != -100).sum().item())
                        with torch.autocast("cuda", dtype=getattr(torch, precision)):
                            output = model(ids, labels=labels)
                            loss = output.loss * (count / target_count)
                        if not torch.isfinite(loss):
                            raise RuntimeError("Non-finite training loss")
                        loss_sum += float(output.loss.detach()) * count
                        sample_count += len(batch)
                        text_tokens += int((ids != tokenizer.pad_token_id).sum().item())
                        scaler.scale(loss).backward()
                        del ids, labels, output, loss
                    scaler.unscale_(optimizer)
                    norm = torch.nn.utils.clip_grad_norm_(model.parameters(), config.grad_clip, error_if_nonfinite=precision != "float16")
                    old_scale = scaler.get_scale()
                    scaler.step(optimizer)
                    scaler.update()
                    skipped = scaler.is_enabled() and scaler.get_scale() < old_scale
                    optimizer.zero_grad(set_to_none=True)
                    torch.cuda.synchronize()
                    seconds = time.perf_counter() - started
                    duration_estimate = max(1.0, seconds * 1.5)
                    cursor += len(group)
                    progress.update(epoch=epoch + 1 if cursor == len(batches) else epoch, next_batch=0 if cursor == len(batches) else cursor,
                                    group_step=next_step, optimizer_updates=progress["optimizer_updates"] + (0 if skipped else 1),
                                    samples_seen=progress["samples_seen"] + sample_count, compute_tokens=progress["compute_tokens"] + sample_count * config.max_seq_len,
                                    supervised_tokens=progress["supervised_tokens"] + target_count, text_tokens=progress["text_tokens"] + text_tokens,
                                    overflow_skips=progress["overflow_skips"] + int(skipped))
                    event = {"event": "train_step", "session_id": session_id, **progress, "loss": loss_sum / target_count, "learning_rate": rate,
                             "seconds": seconds, "grad_norm": float(norm) if torch.isfinite(norm) else None, "optimizer_step_skipped": bool(skipped),
                             "peak_cuda_allocated_bytes": torch.cuda.max_memory_allocated(), "peak_cuda_reserved_bytes": torch.cuda.max_memory_reserved(),
                             "estimated_gpu_cost_yuan": guard.estimate()}
                    append_event(run_dir / "events.jsonl", event)
                    print(compact(event), flush=True)
                    if next_step % config.save_every_updates == 0 or cursor == len(batches) or config.stage == "formal" and next_step == 1:
                        val_loss = validation_loss(model, data["val"], config.validation_batch_size, precision)
                        save_current(val_loss)
            if progress["optimizer_updates"] == 0:
                raise RuntimeError("No successful optimizer update; training has not succeeded")
            status = {"status": "training_finished_pending_Mac_backup_and_validation", "progress": progress,
                      "estimated_gpu_cost_yuan": guard.estimate(), "cost_basis": guard.cost_basis, "test_accessed": False,
                      "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}
            atomic_json(run_dir / "status.json", status)
            print(compact(status), flush=True)
        except (Exception, KeyboardInterrupt) as exc:
            # Never label a partially accumulated group as resumable: use last committed checkpoint.
            atomic_json(run_dir / "status.json", {"status": "stopped_cost_guard" if isinstance(exc, BudgetStop) else "interrupted" if isinstance(exc, KeyboardInterrupt) else "failed",
                        "error_type": type(exc).__name__, "error": str(exc), "last_committed_checkpoint": "latest.json",
                        "pending_in_memory_updates_not_claimed_saved": True, "estimated_gpu_cost_yuan": guard.estimate()})
            (run_dir / "failure.txt").write_text(traceback.format_exc())
            raise


class BudgetStop(RuntimeError):
    pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "source_code/configs/sft_smoke.json")
    parser.add_argument("--output", type=Path, default=ROOT / "results/p2_preparation/preflight.json")
    parser.add_argument("--require-cuda", action="store_true", help="Check actual CUDA forward; still no training")
    parser.add_argument("--execute", action="store_true", help="Explicitly run the authorized AutoDL CUDA smoke")
    parser.add_argument("--run-dir", type=Path)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--hourly-rate-yuan", type=float)
    parser.add_argument("--cost-cap-yuan", type=float)
    parser.add_argument("--no-cost-cap", action="store_true", help="Only when the user explicitly waives a cost cap")
    parser.add_argument("--observed-start-utc", help="First actual connection time if rental start is unknown; estimate is partial")
    parser.add_argument("--billing-start-utc", help="Actual rental start with UTC offset from the console")
    args = parser.parse_args()
    torch.set_num_threads(4)
    config = load_config(args.config)
    if not args.execute:
        if args.resume:
            parser.error("--resume requires --execute on the authorized CUDA host")
        report, _, _, _ = prepare(config, require_cuda=args.require_cuda)
        atomic_json(args.output, report)
        print(compact({k: v for k, v in report.items() if k != "identity"}))
        return
    if args.run_dir is None or args.hourly_rate_yuan is None:
        parser.error("Execution needs --run-dir and the actual hourly rate")
    if args.no_cost_cap:
        if args.cost_cap_yuan is not None:
            parser.error("Choose either an explicit cap or the user-authorized --no-cost-cap")
        guard = UncappedCostTracker(args.hourly_rate_yuan, args.billing_start_utc, args.observed_start_utc)
    else:
        if args.cost_cap_yuan is None or args.billing_start_utc is None:
            parser.error("Bounded execution needs the authorized cap and actual billing start")
        guard = CostGuard(args.hourly_rate_yuan, args.cost_cap_yuan, args.billing_start_utc)
    execute(config, args.run_dir, guard, args.resume)


if __name__ == "__main__":
    main()
