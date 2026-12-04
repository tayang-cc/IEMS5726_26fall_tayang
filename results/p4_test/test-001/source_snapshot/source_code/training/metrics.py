"""Token-weighted teacher-forced validation, with no gradient or optimizer access."""
from contextlib import nullcontext
import math

import torch


def masked_validation_loss(model, rows, batch_size, device="cpu", precision=None):
    was_training = model.training
    model.eval()
    total_nll, targets = 0.0, 0
    try:
        with torch.inference_mode():
            for start in range(0, len(rows), batch_size):
                selected = rows[start:start+batch_size]
                ids = torch.stack([row[0] for row in selected]).to(device)
                labels = torch.stack([row[1] for row in selected]).to(device)
                count = int((labels[:, 1:] != -100).sum().item())
                context = torch.autocast("cuda", dtype=getattr(torch, precision)) if str(device).startswith("cuda") else nullcontext()
                with context:
                    output = model(ids, labels=labels)
                loss = float(output.loss)
                if not math.isfinite(loss) or not count:
                    raise RuntimeError("Non-finite/empty validation loss")
                total_nll += loss * count
                targets += count
        if targets == 0:
            raise ValueError("No validation targets")
        return total_nll / targets
    finally:
        model.train(was_training)
