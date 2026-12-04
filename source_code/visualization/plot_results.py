"""Standalone publication figures derived exclusively from saved actual records."""
import argparse
import csv
import json
from pathlib import Path


def render(training, evaluation, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "savefig.dpi": 180, "svg.fonttype": "none"})
    training = Path(training)
    metrics = json.loads((training / "training_metrics.json").read_text())
    steps = list(csv.DictReader((training / "training_steps.csv").open()))
    x = np.array([int(r["group_step"]) for r in steps])
    y = np.array([float(r["loss"]) for r in steps])
    fig, ax = plt.subplots(figsize=(8, 4.2), layout="constrained")
    ax.plot(x, y, alpha=.24, color="#2563eb", linewidth=.7, label="Actual minibatch loss")
    groups = [steps[i:i + 25] for i in range(0, len(steps), 25)]
    smooth = [sum(float(r["loss"]) * int(r["batch_supervised_tokens"]) for r in group) /
              sum(int(r["batch_supervised_tokens"]) for r in group) for group in groups]
    ax.plot([int(group[-1]["group_step"]) for group in groups], smooth, color="#2563eb", label="25-update token-weighted loss")
    vals = metrics["validation"]
    ax.plot([r["group_step"] for r in vals], [r["masked_token_loss"] for r in vals],
            "o--", color="#e87924", label="GPU validation NLL (200 rows)")
    ax.set(xlabel="Actual optimizer updates", ylabel="Masked-token NLL (log scale)", yscale="log",
           title="formal-001: real full-parameter SFT")
    ax.grid(alpha=.18)
    ax.legend(loc="upper right", frameon=False)
    paths = []

    def save(figure, name):
        for extension in ["png", "svg", "pdf"]:
            path = output / f"{name}.{extension}"
            figure.savefig(path)
            paths.append(str(path))
        plt.close(figure)

    save(fig, "training_loss")
    if evaluation:
        result = json.loads((Path(evaluation) / "metrics.json").read_text())
        modes = list(result["modes"])
        positions = np.arange(len(modes))
        fig, ax = plt.subplots(figsize=(8, 4.7), layout="constrained")
        width = .34
        for offset, key, label, color in [(-width/2, "feasible_task_success", "Feasible tasks", "#2563eb"),
                                         (width/2, "infeasible_correct_refusal", "Correct infeasible refusal", "#14b8a6")]:
            values = [result["modes"][mode][key] for mode in modes]
            bars = ax.bar(positions + offset, [100 * (v["fraction"] or 0) for v in values], width, label=label, color=color)
            ax.bar_label(bars, labels=[f"{v['numerator']}/{v['denominator']}" for v in values], padding=3, fontsize=9)
        ax.set(xticks=positions, xticklabels=modes, ylim=(0, 115), ylabel="Success (%)")
        fig.suptitle(f"{result['split'].title()} tasks: fixed controller and greedy CPU inference")
        ax.legend(loc="lower center", bbox_to_anchor=(.5, 1.01), ncol=2, frameon=False, fontsize=9)
        fig.supxlabel("E0: offline expert   E1: official   E2: SFT   E3: SFT + system finalization", fontsize=9)
        save(fig, "task_success")
        fig, ax = plt.subplots(figsize=(7, 4.2), layout="constrained")
        means = [result["modes"][mode]["latency_seconds_excludes_load_warmup"]["mean"] for mode in modes]
        p95 = [result["modes"][mode]["latency_seconds_excludes_load_warmup"]["p95"] for mode in modes]
        ax.bar(positions - .18, means, .36, color="#2563eb", label="Mean")
        ax.bar(positions + .18, p95, .36, color="#94a3b8", label="P95")
        ax.set(xticks=positions, xticklabels=modes, ylabel="Seconds per task", title="Mac CPU FP32 task latency")
        ax.legend(frameon=False)
        fig.supxlabel("Excludes loading / warmup; E3 includes reused E2 + finalization time", fontsize=9)
        save(fig, "task_latency")
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training", type=Path, default=Path("results/p3_formal"))
    parser.add_argument("--evaluation", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(render(args.training, args.evaluation, args.output)))


if __name__ == "__main__":
    main()
