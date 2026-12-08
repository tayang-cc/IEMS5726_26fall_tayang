"""Compact paper-sized charts from the independently audited report data."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from source_code.common import ROOT, file_sha, write_json


def plot(work):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, Patch
    import numpy as np

    work = Path(work)
    data = json.loads((work / "report_data.json").read_text())
    figures = work / "figures"
    figures.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Serif", "font.size": 9,
        "axes.titlesize": 10, "axes.labelsize": 9, "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5, "axes.spines.top": False, "axes.spines.right": False,
        "savefig.dpi": 300, "svg.fonttype": "path", "svg.hashsalt": "minimind-travel-report-v1"})
    green, blue, orange = "#3d6951", "#557e9f", "#b48149"
    palette = {"culture": green, "nature": "#75a69a", "art": orange, "train": green, "val": orange, "test": blue}
    outputs = {}
    def save(fig, name):
        for ext in ["png", "svg"]:
            path = figures / f"{name}.{ext}"
            fig.savefig(path, metadata={"Date":None} if ext=="svg" else {"Software":"Matplotlib"})
            outputs[path.name] = file_sha(path)
        plt.close(fig)
    def decorate(ax):
        ax.set_axisbelow(True); ax.grid(axis="y", alpha=.15)
    def boxes(ax, entries):
        for x,y,w,h,title,body,color in entries:
            ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=.035",fc=color+"10",ec=color,lw=.9))
            ax.text(x+.1,y+h-.12,title,fontsize=8.5,weight="bold",va="top",color=color)
            ax.text(x+.1,y+h-.39,body,fontsize=8,va="top",linespacing=1.45)
    def arrow(ax,a,b,style="-"):
        ax.annotate("",xy=b,xytext=a,arrowprops={"arrowstyle":"->","color":"#6c716e","lw":1,"linestyle":style})

    fig, ax=plt.subplots(figsize=(6.5,2.5))
    fig.subplots_adjust(left=.01,right=.99,top=.98,bottom=.04)
    ax.set(xlim=(0,10),ylim=(0,3.8));ax.axis("off")
    boxes(ax,[(.06,2.22,2.85,1.45,"Published source","ChinaTravel-Sandbox\n335 Beijing rows, 10 fields\nPinned release; CC BY 4.0",green),
        (3.48,2.22,2.85,1.45,"Scope and normalization","335 > 247 > 182 > 100\nStable IDs, cents, minutes\nRead-only POI snapshot",green),
        (6.9,2.22,2.95,1.45,"Constructed environment","9,900 estimated travel legs\n3 tools and one validator\nNo live navigation service",orange),
        (.06,.08,2.85,1.45,"Synthetic requests","Seed 42; grouped split\n2,000 train / 200 val / 200 test\nNo real traveler logs",blue),
        (3.48,.08,2.85,1.45,"Expert supervision","2,200 train/val conversations\n8,690 local tool exchanges\nTest SFT conversations: 0",blue),
        (6.9,.08,2.95,1.45,"Model and local system","Official MiniMind-3 > SFT\nFrozen test and saved traces\nMac CPU browser application",green)])
    for a,b in [((2.95,2.95),(3.4,2.95)),((6.37,2.95),(6.82,2.95)),((4.9,2.18),(1.48,1.57)),((2.95,.8),(3.4,.8)),((6.37,.8),(6.82,.8)),((8.4,2.18),(6.2,1.57))]:arrow(ax,a,b)
    save(fig,"01_pipeline")

    pois=data["pois"]; s=data["eda"]
    fig,axes=plt.subplots(1,3,figsize=(6.5,2.35))
    fig.subplots_adjust(left=.08,right=.99,top=.88,bottom=.24,wspace=.52)
    cats=["culture","nature","art"]
    bars=axes[0].bar(range(3),[s["poi"]["category_counts"][c] for c in cats],color=[palette[c] for c in cats])
    axes[0].bar_label(bars,padding=2,fontsize=8)
    axes[0].set(xticks=range(3),xticklabels=["Culture","Nature","Art"],ylabel="POIs",ylim=(0,68),title="(a) Selected categories")
    axes[0].tick_params(axis="x",labelrotation=20)
    positive=[int(p["price_cents"])/100 for p in pois if int(p["price_cents"])>0]
    axes[1].hist(positive,bins=np.arange(0,751,100),color=orange,edgecolor="white")
    axes[1].set(xlabel="Positive source price (CNY)",ylabel="POIs",title="(b) Positive-price tail",xticks=[0,300,600])
    axes[1].text(.98,.94,"32 positive\n68 zero\n0 missing",transform=axes[1].transAxes,ha="right",va="top",fontsize=7.5)
    stay=Counter(int(p["stay_minutes"]) for p in pois)
    axes[2].bar([str(n) for n in sorted(stay)],[stay[n] for n in sorted(stay)],color=palette["nature"])
    axes[2].set(xlabel="Minimum stay (min)",ylabel="POIs",title="(c) Minimum stay",ylim=(0,30))
    axes[2].tick_params(axis="x",labelsize=7)
    for ax in axes:decorate(ax)
    save(fig,"02_poi_profile")

    fig,axes=plt.subplots(1,2,figsize=(6.5,2.15))
    fig.subplots_adjust(left=.09,right=.99,top=.87,bottom=.23,wspace=.36)
    x=np.arange(3)
    for index,split in enumerate(["train","val","test"]):
        rows=[r for r in data["tasks"] if r["split"]==split]
        axes[0].hist([int(r["budget_cents"])/100 for r in rows],bins=np.arange(0,751,50),weights=np.ones(len(rows))*100/len(rows),histtype="step",lw=1.2,color=palette[split],label=f"{split} (n={len(rows):,})")
        counts=[s["splits"][split]["stop_counts"][str(n)] for n in [2,3,4]]
        bars=axes[1].bar(x+(index-1)*.23,[100*n/len(rows) for n in counts],.23,color=palette[split],label=split)
        axes[1].bar_label(bars,labels=[str(n) for n in counts],fontsize=7,padding=2)
    axes[0].set(xlabel="Synthetic budget cap (CNY)",ylabel="Requests per bin (%)",title="(a) Budget distribution")
    axes[0].legend(frameon=False,fontsize=7)
    axes[1].set(xticks=x,xticklabels=["2","3","4"],xlabel="Requested stops",ylabel="Requests (%)",ylim=(0,56),title="(b) Stop counts in all requests")
    axes[1].legend(frameon=False,fontsize=7,ncol=3,loc="upper center")
    for ax in axes:decorate(ax)
    save(fig,"03_requests")

    fig=plt.figure(figsize=(6.5,3.1))
    gs=fig.add_gridspec(2,2,height_ratios=[2,1],left=.09,right=.99,top=.89,bottom=.14,hspace=.86,wspace=.34)
    ax=fig.add_subplot(gs[0,0]); alloc=fig.add_subplot(gs[0,1]); mask=fig.add_subplot(gs[1,:])
    for split in ["train","val"]:
        rows=[r for r in data["tokens"] if r["split"]==split]
        ax.hist([int(r["text_tokens"]) for r in rows],bins=np.arange(2100,2851,75),weights=np.ones(len(rows))*100/len(rows),histtype="step",lw=1.25,color=palette[split],label=split)
    ax.axvline(3072,ls="--",lw=1,color=orange)
    ax.set(xlabel="Text tokens per example",ylabel="Examples per bin (%)",xlim=(2050,3120),title="(a) Length; maximum = 2,781")
    ax.legend(frameon=False,fontsize=7)
    for i,split in enumerate(["train","val"]):
        row=s["tokens"]["splits"][split];n=row["rows"]
        vals=[row["supervised_tokens"]/n,(row["nonpadding_text_tokens"]-row["supervised_tokens"])/n,3072-row["nonpadding_text_tokens"]/n]
        bottom=0
        for j,(v,col,lab) in enumerate(zip(vals,[green,blue,"#ddddda"],["Targets","Other text","Padding"])):
            alloc.bar(i,v,bottom=bottom,color=col,label=lab if i==0 else None)
            alloc.text(i,bottom+v/2,f"{v:.0f}",ha="center",va="center",fontsize=7.5,color="white" if j<2 else "black")
            bottom+=v
    alloc.set(xticks=[0,1],xticklabels=["train","val"],ylabel="Mean input positions",ylim=(0,3650),title="(b) Supervision and padding")
    alloc.legend(frameon=False,fontsize=6.7,ncol=3,loc="upper center")
    supervision=[r["supervised"]=="True" for r in data["mask"]]
    starts=[0]+[i for i in range(1,len(supervision)) if supervision[i]!=supervision[i-1]]
    for a,b in zip(starts,starts[1:]+[len(supervision)]):mask.broken_barh([(a,b-a)],(.2,.6),facecolors=green if supervision[a] else "#e0e3df")
    mask.axvline(2394,ls="--",lw=.8,color=orange)
    mask.set(xlim=(0,3210),ylim=(0,1),yticks=[],xlabel="Token position: actual train sample (346 targets, 678 padding)",title="(c) Actual label mask; green = supervised, grey = ignored",xticks=[0,768,1536,2394,3072])
    for a in [ax,alloc]:decorate(a)
    save(fig,"04_tokens")

    with (ROOT/"results/p3_formal/training_steps.csv").open() as stream: steps=list(csv.DictReader(stream))
    fig,ax=plt.subplots(figsize=(6.5,2.15));fig.subplots_adjust(left=.1,right=.99,top=.9,bottom=.22)
    ax.plot([int(r["group_step"]) for r in steps],[float(r["loss"]) for r in steps],color=blue,alpha=.22,lw=.6,label="Minibatch training NLL")
    chunks=[steps[i:i+25] for i in range(0,len(steps),25)]
    mean=[sum(float(r["loss"])*int(r["batch_supervised_tokens"]) for r in c)/sum(int(r["batch_supervised_tokens"]) for r in c) for c in chunks]
    ax.plot([int(c[-1]["group_step"]) for c in chunks],mean,color=blue,lw=1.5,label="25-update token-weighted mean")
    vals=data["training"]["validation"]
    ax.plot([r["group_step"] for r in vals],[r["masked_token_loss"] for r in vals],"o--",color=orange,ms=3,lw=1.1,label="Validation NLL (200 sequences)")
    ax.set(xlabel="Optimizer update",ylabel="Token NLL (log)",yscale="log")
    ax.legend(frameon=False,fontsize=7,loc="upper right");decorate(ax);save(fig,"05_training")

    fig,ax=plt.subplots(figsize=(6.5,2.55));fig.subplots_adjust(left=.09,right=.99,top=.85,bottom=.2)
    x=np.arange(4)
    for offset,key,label,col in [(-.18,"feasible_task_success","Feasible success (170 tasks)",blue),(.18,"infeasible_correct_refusal","Correct refusal (30 tasks)",green)]:
        values=[data["metrics"]["modes"][mode][key] for mode in ["E0","E1","E2","E3"]]
        bars=ax.bar(x+offset,[100*r["fraction"] for r in values],.36,color=col,label=label)
        ax.bar_label(bars,labels=[f"{r['numerator']}/{r['denominator']}" for r in values],fontsize=8,padding=2)
    ax.set(xticks=x,xticklabels=["E0 expert","E1 official","E2 SFT","E3 finalization"],ylim=(0,116),ylabel="Success (%)")
    ax.legend(frameon=False,fontsize=8,ncol=2,loc="lower center",bbox_to_anchor=(.5,1.0));decorate(ax);save(fig,"06_outcomes")

    fig,axes=plt.subplots(1,2,figsize=(6.5,2.2));fig.subplots_adjust(left=.09,right=.99,top=.87,bottom=.31,wspace=.38)
    fail=data["final_failure_counts"];labels=["Final JSON\ninvalid","Plan not\nsupported","Refusal not\nsupported"]
    values=[fail[k] for k in ["INVALID_FINAL_JSON","FINAL_NOT_SUPPORTED_BY_VALID_TOOL_PLAN","UNSUPPORTED_INFEASIBILITY"]]
    bars=axes[0].bar(range(3),values,color=[blue,orange,green]);axes[0].bar_label(bars,padding=2,fontsize=8)
    axes[0].set(xticks=range(3),xticklabels=labels,ylabel="Unsuccessful tasks",ylim=(0,128),title="(a) Final errors: 128/200 tasks")
    rows=[data["feasible_stop_strata"][str(n)] for n in [2,3,4]]
    bars=axes[1].bar(range(3),[100*r["success"]/r["tasks"] for r in rows],color=green)
    axes[1].bar_label(bars,labels=[f"{r['success']}/{r['tasks']}" for r in rows],padding=3,fontsize=8)
    axes[1].set(xticks=range(3),xticklabels=["2","3","4"],xlabel="Requested stops",ylabel="Feasible success (%)",ylim=(0,46),title="(b) Feasible requests only (n=170)")
    for ax in axes:decorate(ax)
    save(fig,"07_failures")

    fig,ax=plt.subplots(figsize=(6.5,2.85));fig.subplots_adjust(left=.01,right=.99,top=.98,bottom=.02)
    ax.set(xlim=(0,10),ylim=(0,4.4));ax.axis("off")
    boxes(ax,[(.05,2.65,2.85,1.5,"Browser interface","Vue / Vite / TypeScript\nReview explicit constraints\nPlanner, Arena, data views",blue),
        (3.48,2.65,2.85,1.5,"Local controller","FastAPI; serial inference\nGreedy CPU FP32 decoding\nLimits, parsing and logging",green),
        (6.9,2.65,2.95,1.5,"Runtime tools","Search > get > create\nRead-only SQLite snapshot\nIndependent hard checks",green),
        (.05,.25,2.85,1.5,"Offline expert","Synthetic train / val only\nCandidate solver and proofs\nNever called by live planner",orange),
        (3.48,.25,2.85,1.5,"Saved artifacts","Versioned model checkpoints\nFrozen test; complete traces\nMetrics, tables and figures",blue),
        (6.9,.25,2.95,1.5,"Inspection views","Explicit LIVE / REPLAY\nValid plan or visible failure\nCosts, tool events and EDA",blue)])
    for a,b in [((2.95,3.4),(3.4,3.4)),((6.37,3.4),(6.82,3.4)),((8.4,2.6),(8.4,1.8)),((4.9,2.6),(4.9,1.8)),((2.95,1),(3.4,1)),((6.37,1),(6.82,1))]:arrow(ax,a,b)
    save(fig,"08_architecture")
    write_json(work/"figure_manifest.json",{"data_sha256":file_sha(work/"report_data.json"),"producer_sha256":file_sha(Path(__file__)),"files":outputs,"model_inference_started":False,"training_started":False})
    return outputs


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--work",type=Path,required=True)
    args=parser.parse_args();print(json.dumps({"figure_files":len(plot(args.work))}))
