"""Reproducible ordering, run lock, process-cost guard and safe RNG state."""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import math
from pathlib import Path
import random

import numpy as np
import torch


def require_training_device(system=None, cuda_available=None):
    import platform
    system = platform.system() if system is None else system
    cuda_available = torch.cuda.is_available() if cuda_available is None else cuda_available
    if system != "Linux" or not cuda_available:
        raise RuntimeError("Training is restricted to the authorized AutoDL Linux/CUDA host; Mac/CPU/MPS training is disabled")


def setup_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.use_deterministic_algorithms(True)


def capture_rng():
    state = np.random.get_state()
    return {"python": random.getstate(), "numpy": {"algorithm": state[0], "keys": state[1].tolist(),
            "position": state[2], "has_gauss": state[3], "cached_gaussian": state[4]},
            "torch_cpu": torch.get_rng_state(), "torch_cuda": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else []}


def restore_rng(state):
    random.setstate(state["python"])
    n = state["numpy"]
    np.random.set_state((n["algorithm"], np.asarray(n["keys"], dtype=np.uint32), n["position"], n["has_gauss"], n["cached_gaussian"]))
    torch.set_rng_state(state["torch_cpu"].cpu())
    if state["torch_cuda"]:
        if not torch.cuda.is_available() or len(state["torch_cuda"]) != torch.cuda.device_count():
            raise RuntimeError("CUDA RNG device count differs from the checkpoint")
        torch.cuda.set_rng_state_all(state["torch_cuda"])


def epoch_batches(samples, batch_size, seed, epoch):
    generator = torch.Generator(device="cpu").manual_seed(seed + epoch)
    order = torch.randperm(samples, generator=generator).tolist()
    return [order[i:i+batch_size] for i in range(0, samples, batch_size)]


def learning_rate(step, total, maximum, warmup_ratio):
    warmup = max(1, int(warmup_ratio * total)) if warmup_ratio else 0
    if warmup and step <= warmup:
        return maximum * step / warmup
    angle = math.pi * (step - warmup) / max(1, total - warmup)
    return maximum * (0.1 + 0.45 * (1 + math.cos(angle)))


class CostGuard:
    """Estimated GPU rental only; stopping compute does not stop provider billing."""
    def __init__(self, hourly_rate, cap, billing_start_utc, reserve_seconds=180):
        if not all(math.isfinite(v) and v > 0 for v in [hourly_rate, cap]) or reserve_seconds < 0:
            raise ValueError("Provide the actual positive hourly GPU rate and authorized cost cap")
        start = datetime.fromisoformat(billing_start_utc.replace("Z", "+00:00"))
        if start.tzinfo is None:
            raise ValueError("Billing start must include UTC offset")
        self.start = start.timestamp()
        self.rate, self.cap, self.reserve = hourly_rate, cap, reserve_seconds
        self.billing_start_timestamp = self.start
        self.cost_basis = "GPU rental estimate from user-provided billing start; not the actual invoice"

    def estimate(self, now=None):
        now = datetime.now(timezone.utc).timestamp() if now is None else now
        if now < self.start - 5:
            raise ValueError("Billing start is in the future")
        return max(0, now - self.start) * self.rate / 3600

    def permits(self, additional_seconds=0, now=None):
        return self.estimate(now) + (self.reserve + additional_seconds) * self.rate / 3600 < self.cap


class UncappedCostTracker:
    """Explicit user waiver; never invent a cap or an unknown rental start."""
    def __init__(self, hourly_rate, billing_start_utc=None, observed_start_utc=None):
        if not math.isfinite(hourly_rate) or hourly_rate <= 0:
            raise ValueError("Actual positive hourly rate required")
        supplied = billing_start_utc or observed_start_utc
        value = datetime.fromisoformat(supplied.replace("Z", "+00:00")) if supplied else datetime.now(timezone.utc)
        if value.tzinfo is None:
            raise ValueError("Cost observation start needs a timezone")
        self.start, self.rate, self.cap, self.reserve = value.timestamp(), hourly_rate, None, 0
        self.billing_start_timestamp = self.start if billing_start_utc else None
        self.cost_basis = ("GPU rental estimate from user-provided billing start; no user cost cap" if billing_start_utc else
                           "Partial GPU rental estimate from first observed connection/process time; actual rental start unknown; no user cost cap")

    def estimate(self, now=None):
        now = datetime.now(timezone.utc).timestamp() if now is None else now
        if now < self.start - 5:
            raise ValueError("Cost observation start is in the future")
        return max(0, now - self.start) * self.rate / 3600

    def permits(self, additional_seconds=0, now=None):
        self.estimate(now)
        return True


@contextmanager
def run_lock(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".run.lock").open("a+") as f:
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another process is using this run directory") from exc
        try:
            yield
        finally:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
