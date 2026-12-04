"""Render reproducible data-science figures from the exported EDA tables only."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from source_code.common import ROOT, file_sha, write_json

FIGURES = {
    "01_data_lineage": "Where the data came from",
    "02_cleaning_decisions": "Source selection and exclusions",
    "03_poi_profile": "Attraction coverage, prices, stays and coordinates",
    "04_task_distributions": "Synthetic request composition and constraints",
    "05_token_supervision": "Sequence lengths and actual training supervision",
    "06_tool_trajectories": "Saved expert tool exchanges",
    "07_native_representation": "A real sample: roles, token IDs and loss mask",
}


def render(directory):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, Patch
    import numpy as np

    directory = Path(directory).resolve()
    output = directory / "figures"
    if output.exists():
        raise FileExistsError("Keep earlier figures; render into a fresh EDA run")
    files = ["summary.json", "representation.json", "source_profile.csv", "poi_profile.csv",
             "task_profile.csv", "token_profile.csv", "tool_events.csv", "sample_token_mask.csv"]
    inputs = {name: file_sha(directory / name) for name in files}
    s = json.loads((directory / "summary.json").read_text())
    representation = json.loads((directory / "representation.json").read_text())
    def table(name):
        with (directory / name).open() as stream:
            return list(csv.DictReader(stream))
    pois, tasks, tokens, events, mask = [table(name) for name in files[3:]]
    # source_profile is independently available for auditing selection decisions.
    output.mkdir()
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titleweight": "bold", "axes.titlepad": 12, "savefig.dpi": 180,
        "svg.fonttype": "path", "svg.hashsalt": "light-travel-data-eda-v1"})
    colors = {"culture": "#527751", "nature": "#65a594", "art": "#c6955b",
              "train": "#527751", "val": "#cf9e59", "test": "#688dad"}
    paths = {}
    def save(fig, name, caption):
        fig.text(.02, .013, caption, fontsize=9, color="#526052", va="bottom")
        for ext in ("png", "svg"):
            path = output / f"{name}.{ext}"
            fig.savefig(path, metadata={"Date": None} if ext == "svg" else {"Software": "Light Travel EDA"})
            paths[str(path.relative_to(directory))] = file_sha(path)
        plt.close(fig)
    def grid(ax):
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=.16)

    # Provenance flow: distinguish published facts, scenario estimates and labels.
    fig, ax = plt.subplots(figsize=(12, 7.5))
    fig.subplots_adjust(left=.02, right=.98, top=.88, bottom=.12)
    ax.set(xlim=(0, 12), ylim=(0, 7)); ax.axis("off")
    fig.suptitle("Data lineage: published snapshot -> constructed SFT examples", fontsize=15)
    def box(x, y, w, h, title, body, color):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.12", ec=color, fc=color + "12", lw=1.3))
        ax.text(x+.17, y+h-.24, title, weight="bold", fontsize=10, va="top", color=color)
        ax.text(x+.17, y+h-.64, body, fontsize=9, va="top", linespacing=1.6)
    def arrow(a, b):
        ax.annotate("", xy=b, xytext=a, arrowprops={"arrowstyle": "->", "color": "#718271", "lw": 1.5})
    box(.15, 4.8, 3.2, 1.9, "PUBLISHED POI SNAPSHOT", f"ChinaTravel-Sandbox / CC BY 4.0\nPinned release 2026.08.2\n335 Beijing CSV records / {len(s['origin']['original_fields'])} fields", "#527751")
    box(4.1, 4.8, 3.2, 1.9, "CLEAN + REPRESENT", "335 -> 247 -> 182 -> 100 POIs\nExact cents, minutes, stable IDs\nRead-only SQLite + provenance", "#527751")
    box(8.05, 4.8, 3.65, 1.9, "CONSTRUCTED ENVIRONMENT", "9,900 directed inter-POI legs\nDistance-based time + fare estimates\n3 tools + shared constraint validator", "#956b3e")
    box(.15, 1.8, 3.2, 2.0, "SYNTHETIC REQUESTS", "Rule-based constraints / seed 42\n2,400 requests; grouped split\nTrain 2,000 / val 200 / test 200", "#527751")
    box(4.1, 1.8, 3.2, 2.0, "OFFLINE EXPERT LABELS", "Train + val only: 2,200 traces\n8,690 real local tool exchanges\nRegular / repair / infeasible", "#527751")
    box(8.05, 1.8, 3.65, 2.0, "NATIVE SFT REPRESENTATION", "JSONL conversations + string tools\nOfficial tokenizer / 3,072 tokens\nAssistant bodies + EOS supervised", "#527751")
    arrow((3.48, 5.75), (3.97, 5.75)); arrow((7.43, 5.75), (7.92, 5.75))
    arrow((5.7, 4.67), (1.75, 3.94)); arrow((3.48, 2.8), (3.97, 2.8))
    arrow((9.8, 4.67), (6.7, 3.94)); arrow((7.43, 2.8), (7.92, 2.8))
    ax.text(.25, .7, "TEST BOUNDARY   200 public requests; 0 native SFT traces. Expert answers stay outside model inputs.", fontsize=10, weight="bold")
    ax.text(.25, .13, "Model start: official MiniMind-3. Agent-STAR: method reference only; no imported data, code or weights.", fontsize=9)
    save(fig, "01_data_lineage", "Descriptive analysis of existing frozen data; no new training or model inference.")

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.7))
    fig.subplots_adjust(left=.22, right=.98, top=.83, bottom=.23, wspace=.63)
    fig.suptitle("335 source rows -> 100 fixed Beijing attractions", fontsize=15)
    stages = s["cleaning"]["stages"]
    bars = axes[0].barh(range(4), [r["rows"] for r in stages], color=["#bdcab8", "#9bb395", "#799a72", "#527751"])
    axes[0].set(yticks=range(4), yticklabels=[r["stage"] for r in stages], xlim=(0, 385), xlabel="Rows retained after each step")
    axes[0].invert_yaxis(); axes[0].bar_label(bars, padding=4)
    decisions = [("Outside fixed bounds", "outside_bbox"), ("Category outside MVP", "category_outside_mvp"),
                 ("Eligible, not selected", "eligible_not_selected"), ("Selected", "selected")]
    values = [s["cleaning"]["decisions"][key] for _, key in decisions]
    bars = axes[1].barh(range(4), values, color=["#bbb8b2"]*3+["#527751"])
    axes[1].set(yticks=range(4), yticklabels=[label for label, _ in decisions], xlim=(0, 120), xlabel="Mutually exclusive decisions (sum = 335)")
    axes[1].invert_yaxis(); axes[1].bar_label(bars, padding=4)
    save(fig, "02_cleaning_decisions", "No invalid-row rejection in this snapshot. Geographic/category scope and quotas are design choices, not model outcomes.\nSelection: round robin by source-zero/positive-price and original type, then source ID; seed and rules were fixed before training.")

    fig, axes = plt.subplots(2, 2, figsize=(12, 9.4))
    fig.subplots_adjust(left=.08, right=.97, top=.89, bottom=.16, hspace=.55, wspace=.3)
    fig.suptitle("POI EDA: a scoped, designed subset of a static source", fontsize=15)
    cats = list(colors)[:3]; x = np.arange(3)
    for offset, key, label, alpha in [(-.19, "eligible_category_counts", "Eligible within bounds (n=182)", .4),
                                      (.19, "category_counts", "Selected by quota (n=100)", 1)]:
        bars = axes[0,0].bar(x+offset, [s["poi"][key][c] for c in cats], .38, color=[colors[c] for c in cats], alpha=alpha, label=label)
        axes[0,0].bar_label(bars, padding=3, fontsize=9)
    axes[0,0].set(xticks=x, xticklabels=[c.title() for c in cats], ylabel="Attractions", ylim=(0, max(s["poi"]["eligible_category_counts"].values())*1.37), title="A. Category coverage is quota controlled")
    axes[0,0].legend(fontsize=8, frameon=False)
    positive = [int(p["price_cents"])/100 for p in pois if int(p["price_cents"]) > 0]
    axes[0,1].hist(positive, bins=np.arange(0,751,50), color="#c6955b", ec="white")
    axes[0,1].set(xlabel="Source positive ticket value (CNY)", ylabel="Attractions", title="B. 32 positive-price records")
    axes[0,1].text(.98, .95, "68/100 source zeros\n0 missing price fields\nAll prices unverified today", ha="right", va="top", transform=axes[0,1].transAxes, fontsize=9)
    stay = Counter(int(p["stay_minutes"]) for p in pois)
    bars = axes[1,0].bar([str(n) for n in sorted(stay)], [stay[n] for n in sorted(stay)], color="#65a594")
    axes[1,0].bar_label(bars, padding=3)
    axes[1,0].set(xlabel="Minimum recommended stay, converted to minutes", ylabel="Attractions", title="C. Source minimum hours -> ceiling minutes", ylim=(0,max(stay.values())*1.2))
    for cat in cats:
        rows = [p for p in pois if p["category"] == cat]
        axes[1,1].scatter([float(p["lon"]) for p in rows], [float(p["lat"]) for p in rows], s=23, color=colors[cat], alpha=.8, label=f"{cat.title()} ({len(rows)})")
    bbox = s["bbox"]
    axes[1,1].set(xlim=(bbox["west"], bbox["east"]), ylim=(bbox["south"],bbox["north"]), xlabel="Source longitude", ylabel="Source latitude", title="D. Coordinates in the fixed selection bounds")
    axes[1,1].legend(fontsize=8, frameon=False)
    for ax in axes.flat: grid(ax)
    save(fig, "03_poi_profile", "335 rows have no blank source fields; source IDs are unique. Unknown per-POI update dates: 100/100; CRS unverified: 100/100.\nZero is an observed source value, not a missing-value fill or a verified free ticket. Coordinate scatter is not a navigation map.")

    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    fig.subplots_adjust(left=.08, right=.97, top=.9, bottom=.16, hspace=.55, wspace=.3)
    fig.suptitle("Synthetic request EDA: distributions follow the generator", fontsize=15)
    splits = ["train", "val", "test"]; x = np.arange(3); bottom = np.zeros(3)
    for kind, color in [("regular", "#527751"), ("repair", "#cf9e59"), ("infeasible", "#688dad")]:
        values = [s["splits"][sp]["kind_counts"][kind] for sp in splits]
        percentages = [100*n/s["splits"][sp]["tasks"] for n,sp in zip(values,splits)]
        bars = axes[0,0].bar(x, percentages, bottom=bottom, color=color, label=kind)
        axes[0,0].bar_label(bars, labels=[str(v) for v in values], label_type="center", color="white", fontsize=9)
        bottom += percentages
    axes[0,0].set(xticks=x, xticklabels=[f"{sp}\nn={s['splits'][sp]['tasks']}; groups={s['splits'][sp]['groups']}" for sp in splits], ylabel="Requests (%)", ylim=(0,120), yticks=range(0,101,20), title="A. Kind labels: counts inside bars")
    axes[0,0].tick_params(axis="x",labelsize=9)
    axes[0,0].legend(ncol=3, fontsize=8, frameon=False, loc="upper center")
    for sp in splits:
        values = [int(r["budget_cents"])/100 for r in tasks if r["split"] == sp]
        axes[0,1].hist(values, bins=np.arange(0,751,50), weights=np.ones(len(values))*100/len(values), histtype="step", lw=1.7, color=colors[sp], label=f"{sp} (n={len(values)})")
    axes[0,1].set(xlabel="Synthetic budget cap (CNY)", ylabel="Requests per bin (%)", title="B. Includes intentional low-budget cases")
    axes[0,1].legend(fontsize=8, frameon=False)
    for index, sp in enumerate(splits):
        values = [s["splits"][sp]["stop_counts"].get(str(n),0) for n in [2,3,4]]
        bars = axes[1,0].bar(x+(index-1)*.24, [v/s["splits"][sp]["tasks"]*100 for v in values], .24, label=sp, color=colors[sp])
        axes[1,0].bar_label(bars, labels=[str(v) for v in values], fontsize=8, padding=2)
    axes[1,0].set(xticks=x, xticklabels=["2", "3", "4"], xlabel="Requested attraction count", ylabel="Requests (%)", title="C. Stop count: all 2,400 public requests", ylim=(0,55))
    axes[1,0].legend(fontsize=8, frameon=False)
    for index, sp in enumerate(splits):
        values = [s["splits"][sp][key] for key in ["with_required", "with_exclusions", "ordinary_requests"]]
        bars = axes[1,1].bar(x+(index-1)*.24, [v/s["splits"][sp]["tasks"]*100 for v in values], .24, color=colors[sp], label=sp)
        axes[1,1].bar_label(bars, labels=[str(v) for v in values], fontsize=8, padding=2)
    axes[1,1].set(xticks=x, xticklabels=["Required POI", "Excluded POI", "No required POI"], ylabel="Requests (%)", ylim=(0,100), title="D. Constraint flags can overlap")
    for ax in axes.flat: grid(ax)
    save(fig, "04_task_distributions", "Train/val/test share the same 100-POI environment. Group/anchor/template/target-set overlap checks are zero; task counts are not independent group counts.\nTest repair is a request-kind label, not an expert trajectory supplied to the model. This is not a survey of real traveler demand.")

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.9))
    fig.subplots_adjust(left=.08, right=.97, top=.83, bottom=.23, wspace=.28)
    fig.suptitle("Tokens: text context, supervised targets and padding are different", fontsize=15)
    for sp in ["train", "val"]:
        rows = [r for r in tokens if r["split"] == sp]
        axes[0].hist([int(r["text_tokens"]) for r in rows], bins=np.arange(2100,2851,50), weights=np.ones(len(rows))*100/len(rows), histtype="step", lw=1.7, color=colors[sp], label=f"{sp} (n={len(rows)})")
    axes[0].axvline(3072,color="#ae7044",ls="--",label="Fixed length: 3,072")
    axes[0].set(xlim=(2050,3130), xlabel="Rendered text tokens / example", ylabel="Examples per bin (%)", title="A. Maximum 2,781; no truncation")
    axes[0].legend(frameon=False,fontsize=8)
    for i, sp in enumerate(["train", "val"]):
        row = s["tokens"]["splits"][sp]; n = row["rows"]
        parts = [row["supervised_tokens"]/n, (row["nonpadding_text_tokens"]-row["supervised_tokens"])/n,
                 3072-row["nonpadding_text_tokens"]/n]
        bottom = 0
        for value, color, label in zip(parts,["#527751", "#93acb6", "#e1e4df"],["Assistant targets", "Ignored text / headers", "Ignored padding"]):
            axes[1].bar(i,value,bottom=bottom,color=color,label=label if i==0 else None)
            axes[1].text(i,bottom+value/2,f"{value:,.1f}",ha="center",va="center",fontsize=9)
            bottom += value
    axes[1].set(xticks=[0,1],xticklabels=["train", "val"],ylim=(0,3500),ylabel="Mean tokens / fixed-length example",title="B. Only labelled targets contribute to SFT loss")
    axes[1].legend(frameon=False,fontsize=8,loc="upper center",bbox_to_anchor=(.5,1.06))
    grid(axes[0]);grid(axes[1])
    save(fig, "05_token_supervision", "2,200 saved train/validation sequences: all exceed 2,048 tokens, none exceed 3,072. Test has no expert SFT sequences.\nOfficial tokenizer/template retained. Labels = -100 for system, user, tool, assistant headers and padding; assistant bodies + EOS are targets.")

    fig, axes = plt.subplots(1, 3, figsize=(13, 5.5))
    fig.subplots_adjust(left=.07, right=.98, top=.82, bottom=.3, wspace=.45)
    fig.suptitle("Expert trajectory EDA: actual saved tool exchanges, not model accuracy", fontsize=15)
    names = ["search_attractions", "get_attraction", "create_itinerary"]
    bars = axes[0].bar(range(3), [s["tools"]["counts"][n] for n in names],color=["#527751", "#65a594", "#c6955b"])
    axes[0].bar_label(bars,padding=3);axes[0].set(xticks=range(3),xticklabels=["search", "get", "create"],ylabel="Tool exchanges",ylim=(0,4600),title=f"A. Total = {len(events):,}")
    for i,sp in enumerate(["train", "val"]):
        counts = s["tokens"]["splits"][sp]["tool_calls_distribution"]
        bars = axes[1].bar(np.arange(3)+(i-.5)*.35,[int(counts[str(k)])/s["splits"][sp]["tasks"]*100 for k in [3,4,5]],.35,color=colors[sp],label=sp)
        axes[1].bar_label(bars,labels=[str(counts[str(k)]) for k in [3,4,5]],padding=3,fontsize=8)
    axes[1].set(xticks=range(3),xticklabels=["3", "4", "5"],xlabel="Tool calls / expert example",ylabel="Examples (%)",ylim=(0,82),title="B. Horizon stays within 5 tools")
    axes[1].legend(frameon=False,fontsize=8)
    negatives = [(k,v) for k,v in s["tools"]["response_counts"].items() if k != "OK"]
    bars = axes[2].bar(range(len(negatives)),[v for _,v in negatives],color="#c6955b")
    axes[2].bar_label(bars,padding=3,fontsize=8)
    axes[2].set(xticks=range(len(negatives)),xticklabels=[k.replace("_", "\n") for k,_ in negatives],ylabel="Negative tool responses",ylim=(0,390),title=f"C. Intentional negatives: {sum(v for _,v in negatives)}")
    axes[2].tick_params(axis="x",labelsize=7)
    for ax in axes: grid(ax)
    save(fig, "06_tool_trajectories", "2,200 offline expert examples (train + val): 8,030 OK responses and 660 intentional negative responses.\nRepair/infeasible examples teach correction or scoped refusal. Negative responses are neither dirty rows nor a model failure rate.")

    fig, axes = plt.subplots(2,1,figsize=(12,5.4),gridspec_kw={"height_ratios":[1,1]},sharex=True)
    fig.subplots_adjust(left=.12,right=.98,top=.78,bottom=.3,hspace=.75)
    fig.suptitle("One real training sample: native roles -> token IDs -> supervised labels",fontsize=15)
    fig.text(.12,.85,f"{representation['task_id']}  |  {representation['text_tokens']:,} text + {representation['padding_tokens']} pad = 3,072; {representation['supervised_tokens']} targets",fontsize=10)
    role_colors={"system":"#8c9fb4","user":"#c6af7f","tool":"#78aaa0","assistant":"#527751","padding":"#e1e4df"}
    for message in representation["messages"]:
        axes[0].broken_barh([(message["start"],message["tokens"])],(.15,.7),facecolors=role_colors[message["role"]],edgecolors="white",linewidth=.4)
    axes[0].broken_barh([(representation["text_tokens"],representation["padding_tokens"])],(.15,.7),facecolors=role_colors["padding"])
    axes[0].set(yticks=[.5],yticklabels=["Message roles"],ylim=(0,1),xlim=(0,3072))
    axes[0].legend(handles=[Patch(fc=c,label=r.title()) for r,c in role_colors.items()],ncol=5,fontsize=9,frameon=False,loc="lower center",bbox_to_anchor=(.5,1.05))
    supervision=[r["supervised"]=="True" for r in mask]
    starts=[0]+[i for i in range(1,len(supervision)) if supervision[i]!=supervision[i-1]]
    ends=starts[1:]+[len(supervision)]
    for start,end in zip(starts,ends):
        axes[1].broken_barh([(start,end-start)],(.15,.7),facecolors="#527751" if supervision[start] else "#e1e4df")
    axes[1].set(yticks=[.5],yticklabels=["Loss mask"],ylim=(0,1),xlabel="Token position in the fixed-length input (zero based)",xticks=[0,512,1024,1536,2048,2560,3072])
    axes[1].legend(handles=[Patch(fc="#527751",label="Target: label = input token ID"),Patch(fc="#e1e4df",label="Ignored: label = -100")],frameon=False,ncol=2,fontsize=9,loc="lower center",bbox_to_anchor=(.5,1.02))
    save(fig, "07_native_representation", "Tool responses use the official template's user wrappers; their labels stay ignored. Assistant role headers are ignored too.\nTargets include assistant bodies and EOS; causal prediction shifts labels by one token. Tokenizer only: no model forward/backward pass.")

    assert {name:file_sha(directory/name) for name in files} == inputs
    write_json(directory / "figure_manifest.json", {"inputs":inputs,"renderer_sha256":file_sha(Path(__file__)),
        "analysis_lock_sha256":file_sha(ROOT/"requirements-analysis.lock"),"figures":paths,"titles":FIGURES})
    return list(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(render(args.directory)))


if __name__ == "__main__":
    main()
