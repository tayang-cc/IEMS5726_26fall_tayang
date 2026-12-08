"""Build the formal report from audited saved evidence; no model execution."""
import argparse
import json
from pathlib import Path

from source_code.common import ROOT, file_sha, write_json
from source_code.reporting.document import Paper, font


def build(work,output,identity):
    work,output=Path(work).resolve(),Path(output).resolve()
    output.mkdir(parents=True,exist_ok=True)
    d=json.loads((work/"report_data.json").read_text())
    for name,sha in d["input_hashes"].items():
        if file_sha(ROOT/name)!=sha:raise ValueError(f"Report evidence changed: {name}")
    figures=work/"figures";m=d["metrics"]["modes"]
    figure_manifest=json.loads((work/"figure_manifest.json").read_text())
    assert figure_manifest["data_sha256"]==file_sha(work/"report_data.json")
    assert figure_manifest["producer_sha256"]==file_sha(ROOT/"source_code/reporting/plot_figures.py")
    for name,sha in figure_manifest["files"].items():
        if file_sha(figures/name)!=sha:raise ValueError(f"Report figure changed: {name}")
    assert m["E2"]["feasible_task_success"]["numerator"]==49
    paper=Paper(identity);p=paper.p;h=paper.heading;table=paper.table;picture=paper.picture
    notes={
        "model":{"text":"jingyaogong and contributors, MiniMind, source commit 96de8920ad12d888fb5c1c8ab4a42065f4c2ed98 (2026), Apache License 2.0.","title":"Source repository","url":"https://github.com/jingyaogong/minimind/tree/96de8920ad12d888fb5c1c8ab4a42065f4c2ed98"},
        "data":{"text":"Jie-Jing Shao et al., ChinaTravel sandbox dataset, release 2026.08.2; fixed revision 885c7dad143bf040238ddca263f4788d582ee0f4. Dataset license: CC BY 4.0.","title":"Published dataset","url":"https://huggingface.co/datasets/LAMDA-NeSy/ChinaTravel-Sandbox/tree/885c7dad143bf040238ddca263f4788d582ee0f4"},
        "method":{"text":"Xixi Wu et al., Agent-STAR (2026), arXiv:2603.21972. Cited for the sampling and feasibility-checking methodology only.","title":"Research paper","url":"https://arxiv.org/abs/2603.21972"},
        "weights":{"text":"jingyaogong, MiniMind-3 PyTorch weights, revision edba70ec15e06bc4280fbb96ac3383d73a7eab91. The project starts from full_sft_768.pth.","title":"Official checkpoint","url":"https://huggingface.co/jingyaogong/minimind-3-pytorch/tree/edba70ec15e06bc4280fbb96ac3383d73a7eab91"},
        "torch":{"text":"PyTorch contributors, PyTorch 2.6 documentation. PyTorch provides the native model, optimization and checkpoint implementation.","title":"PyTorch documentation","url":"https://pytorch.org/docs/2.6/"},
        "web":{"text":"FastAPI contributors, FastAPI documentation; the application uses FastAPI 0.165.1 with Starlette 1.10.0 and Uvicorn 0.55.0.","title":"Framework documentation","url":"https://fastapi.tiangolo.com/"},
        "vue":{"text":"Vue contributors, Vue 3 documentation. The frontend uses Vue 3.5.47, Vite 8.4.1 and TypeScript 5.9.3.","title":"Vue documentation","url":"https://vuejs.org/guide/"}}

    title=paper.doc.add_paragraph(style="Title");font(title.add_run("MiniMind-Travel"),18,bold=True)
    subtitle=paper.doc.add_paragraph(style="Subtitle");font(subtitle.add_run("Local day-trip planning through supervised fine-tuning"),13)
    p("IERG4320 / IEMS5726A: Data Science in Practice, 2026-27",size=11)
    p(f"{identity['name']}\nStudent ID: {identity['student_id']}\n8 December 2026",size=11)
    h("Abstract",2)
    p("MiniMind-Travel studies whether domain supervision can make a small language model useful for constrained travel planning on a personal computer. The system combines a fixed Beijing attraction snapshot, rule-generated requests, independently checked expert trajectories and a browser interface. Full-parameter supervised fine-tuning (SFT) uses 2,000 training conversations from an official MiniMind-3 checkpoint. On 200 held-out synthetic requests, the tuned model produces valid routes for 49 of 170 feasible tasks and correctly refuses 23 of 30 infeasible tasks. The official baseline scores zero on both measures under the same strict protocol. Strong tool-call syntax does not translate into equally strong planning: repeated calls and unsupported final answers remain common. The application runs on Mac CPU without a remote accelerator at inference time. The main outcome is an auditable data-to-application workflow, together with a measured account of its planning limitations.")
    h("1. Problem definition")
    p("A day-trip request combines several conditions that must hold simultaneously: places must exist, visits must fit opening hours, the trip must finish on time, and counted costs must remain within the original budget. Fluent itinerary text alone cannot establish these conditions. The project therefore asks whether a roughly 64-million-parameter model can learn a short tool workflow and produce plans that a separate program can verify.",note=notes["model"])
    p("The scope is one visitor, one day in Beijing and two to four attractions. Budget and time limits, attraction count, required places and exclusions are hard constraints; interests are soft preferences. Cost includes tickets and estimated travel between attractions. Meals, accommodation, travel to the first attraction, return travel, booking and real-time navigation are outside the task. Success requires a tool-supported valid route, or an infeasibility claim supported by an observed global lower-bound proof.")

    h("2. Data collection and preprocessing",new_page=True)
    h("2.1 Published data and project constructions",2)
    p("Attraction records come from the Chinese ChinaTravel-Sandbox archive at a fixed revision. The Beijing CSV contains 335 records and ten fields: identifier, name, type, latitude, longitude, opening time, closing time, price, and minimum/maximum recommended stay. The ZIP and selected CSV member are SHA256-checked before processing. This is a published static snapshot; the project did not collect new visitor logs or verify each venue in person.",note=notes["data"])
    picture(figures/"01_pipeline.png","Figure 1. Data lineage. Published POIs, constructed transport, synthetic requests and expert supervision have distinct origins; test conversations are not SFT inputs.")
    h("2.2 Selection, quality checks and provenance",2)
    table(["Stage","Retained","Removed at stage","Rule"],[
        ["Beijing source CSV",335,0,"Pinned archive member"],
        ["Geographic scope",247,88,"Latitude 39.75-40.10; longitude 116.10-116.65"],
        ["Mapped categories",182,65,"Fixed culture/nature/art mapping"],
        ["Quota-selected snapshot",100,82,"55 culture, 32 nature, 13 art"]],widths=[1.55,.65,1.0,3.3],caption="Selection of the fixed Beijing subset.")
    p("All 335 source records have a recorded selection decision. The original fields contain no blanks, invalid rows, duplicate identifiers or duplicate names in this version. Most exclusions define the task scope; they are not evidence that 235 records were corrupted. Selection cycles through source-zero/positive-price and original-type buckets, sorted by source identifier. It does not depend on model results. Each selected row retains its original record, source revision, archive member and CSV row number.")

    h("2.3 Data representation and exploratory analysis",new_page=True)
    p("Prices are parsed with exact decimal arithmetic and stored as integer cents. Opening intervals become minutes after midnight. The minimum recommended stay, originally in hours, is multiplied by 60 and rounded upward to minutes. Missing values are never filled with zero. Source identifiers become stable city-prefixed keys, and unknown coordinate systems and update dates remain explicitly unknown.")
    table(["Summer Palace, source row 6","Raw value","Stored representation"],[
        ["Identifier","4","BJ0004; source_id = 4"],
        ["Price","30.0 yuan","3,000 cents"],
        ["Opening interval","06:00-20:00","360-1,200 minutes after midnight"],
        ["Minimum suggested stay","0.5 hours","30 minutes"],
        ["Source type","Cultural tourism area (translated)","culture; original type retained"],
        ["Update date / coordinate system","Unspecified","null / unverified"]],widths=[2.1,1.9,2.5],caption="An observed source row converted to typed fields; the source type is translated for display.")
    picture(figures/"02_poi_profile.png","Figure 2. The selected 100-POI snapshot. The positive-price histogram excludes 68 source-zero values; zero does not establish that a ticket is currently free.")
    p("The eligible pool contains 137 cultural, 32 nature and 13 art attractions. Quotas reduce the cultural share from 75.3% of eligible records to 55% of the final snapshot, while retaining all eligible nature/art records. Coverage is therefore designed rather than representative of Beijing as a whole. There are 32 positive prices, with a median of CNY 32 and maximum of CNY 698. Minimum suggested stays range from 30 to 180 minutes, with median 90. All 100 records lack verified individual update dates and coordinate reference systems.")
    p("The database also contains 100 x 99 = 9,900 directed inter-attraction legs. For rounded spherical distance d metres, time is ceil(d/500) + 5 minutes and cost is 1,200 + ceil(200d/1,000) cents. These are fixed scenario estimates, not road distances or actual taxi charges. The median estimated leg is 23 minutes and CNY 29.71. The runtime reads an immutable SQLite snapshot shared with data generation and validation.")

    h("3. Synthetic requests and grouped evaluation data",new_page=True)
    p("Requests are generated from explicit constraints with seed 42: budget, time window, two to four stops, preference combinations and optional required/excluded attractions. Language is produced by project templates, not by sampling actual traveler demand. Agent-STAR informs the order of element sampling and feasibility checking; its code, datasets and weights are not imported, and its reinforcement-learning stages are not used.",note=notes["method"])
    table(["Split","Requests","Groups","Regular","Repair","Infeasible","SFT rows"],[
        ["Train",2000,86,1400,300,300,2000],["Validation",200,29,140,30,30,200],["Test",200,18,140,30,30,0]],widths=[1.05,.95,.8,1,.8,1.1,.8],size=10,caption="Formal grouped splits and expert-trajectory availability.")
    p("Normalized constraints, required-attraction families and identical expert target sets are grouped before language/repair augmentation. Initial held-out families are protected. Group, task, request, wording, anchor, template and target-set overlap checks are zero across splits. All splits share the POI environment. The 2,000 training requests form only 86 groups, not 2,000 independent task families.")
    picture(figures/"03_requests.png","Figure 3. Synthetic public-request distributions. Bar labels are counts within each split; percentages use split-specific denominators. Test distributions include all 200 requests.")
    p("Requests without a required attraction number 400/40/40; exclusions occur in 679/80/72. These flags can overlap. Cultural preference appears in 50.2% of train and 69.0% of test requests; multi-label preferences need not sum to 100%. This distribution shift is retained after evaluation.")
    p("Feasible examples require a solution in the declared candidate pool. Restricted-search failure is rejected, not labelled globally impossible. Zero-budget or one-minute infeasible examples require an independent global lower-bound certificate. Test contains 170 feasible and 30 infeasible requests. Its repair label denotes a request type, not an expert conversation supplied as input.")

    h("3.1 Expert trajectories and native SFT representation",new_page=True)
    table(["Tool","Function in the trajectory"],[
        ["search_attractions","Discover identifiers from names or category/price conditions; at most five results"],
        ["get_attraction","Retrieve selected identifiers and their actual snapshot attributes"],
        ["create_itinerary","Schedule the chosen order and independently check the original hard constraints"]],widths=[1.65,4.85],caption="Runtime tools shared by expert supervision and model inference.")
    p("The offline expert selects a candidate route and executes the same local tools used by the model. Required names are searched before identifiers are used. Repair examples insert one budget mismatch or unknown identifier before the corrected call. Training and validation contain 8,690 saved tool exchanges: 3,960 searches, 2,200 detail calls and 2,530 itinerary calls. Of these responses, 660 are intentional repair/infeasibility teaching events. They are not rollout error rates. All exchanges were replayed against the shared environment.")
    p("Native JSONL stores only conversations; task identifiers, split labels and seeds live in separate metadata. Tool schemas and calls use the JSON-string fields required by the original loader. The official tokenizer and chat template remain unchanged. Fixed preprocessing retains the empty thought markers in the traces. System/user/tool content, assistant headers and padding receive label -100; assistant bodies and end-of-sequence tokens are supervised. Causal loss predicts labels[:, 1:] from logits[:, :-1].")
    picture(figures/"04_tokens.png","Figure 4. Native training representation. All 2,200 train/validation sequences exceed 2,048 text tokens and fit 3,072. The saved example has 2,394 text positions, 678 padding positions and 346 supervised targets.")
    p("Training length has median 2,410, P95 2,668.1 and maximum 2,781 tokens, with no truncation at 3,072. Each epoch uses 6,144,000 compute positions, 4,859,584 text tokens and 709,845 supervised tokens. Independent masks and shifted-loss checks distinguish actual supervision from context and padded computation.")

    h("4. Model and supervised fine-tuning",new_page=True)
    p("Full-parameter SFT starts from official Dense MiniMind-3 full_sft_768.pth: 63,912,192 unique parameters, eight blocks, hidden size 768 and vocabulary size 6,400. Architecture, tokenizer and chat template are unchanged. No pretraining or reinforcement learning is performed.",note=notes["weights"])
    table(["Setting","Actual value"],[
        ["Run and data","formal-001; formal-v1, 2,000 train / 200 validation"],
        ["Hardware / precision","AutoDL RTX 4090, 24 GB; native BF16"],
        ["Epochs / optimizer updates","2 / 1,000"],
        ["Batch / gradient accumulation","4 / 1"],
        ["Maximum sequence length / seed","3,072 / 42"],
        ["Optimizer / learning rate","AdamW / 0.00001"],
        ["Weight decay / warmup / clipping","0.01 / 5% / norm 1.0"],
        ["Observed process time / peak allocation","219.48 seconds / 6.56 GiB CUDA allocated"]],widths=[2.6,3.9],caption="Observed full-parameter SFT configuration and compute measurements.")
    p("Native PyTorch training processes 4,000 example presentations, 12,288,000 compute positions and 1,419,690 supervised tokens, with no overflow skips. Validation NLL selects update 1,000. Four inference/recovery versions preserve weights, optimizer and random-number state at updates 0, 1, 500 and 1,000. All 80 backup files were hash-verified after return to the Mac.",note=notes["torch"])
    picture(figures/"05_training.png","Figure 5. Saved training and validation NLL. GPU validation falls from 0.694742 to 0.019217; the returned checkpoint gives Mac CPU validation NLL 0.019188. The smoothed curve is token-weighted.")
    p("A complete rental invoice was unavailable; process time does not establish total project cost. Teacher-forced loss is evaluated separately from interactive planning success.")

    h("5. Independent task evaluation",new_page=True)
    p("The final evaluation is frozen before inference and uses all 200 test requests. E0 is a deterministic expert over request-derived candidates. E1 is the official checkpoint; E2 is Travel-SFT. E3 reuses the unchanged E2 trace and finalizes an answer only from an observed valid itinerary or global infeasibility proof. E3 adds no model generation, tool call or route solver. It measures system finalization, not further SFT.")
    p("E1/E2 share the controller, prompt, tools, data and validator. Decoding uses greedy CPU FP32 on an Apple M1 Pro with 32 GiB memory and four inference threads: at most five executed tool calls, six assistant turns and 1,536 generated tokens. Original constraints cannot be raised by model arguments. Feasible success requires a supported valid plan; infeasible requests require an observed certificate. Failures remain in denominators. Loading and warmup are excluded from task latency.")
    rows=[]
    for mode,label in [("E0","Expert"),("E1","Official"),("E2","SFT"),("E3","Finalization")]:
        r=m[mode];a=r["feasible_task_success"];b=r["infeasible_correct_refusal"];c=r["all_task_correct"];lat=r["latency_seconds_excludes_load_warmup"]
        rows.append([f"{mode} {label}",f"{a['numerator']}/{a['denominator']}",f"{b['numerator']}/{b['denominator']}",f"{c['numerator']}/{c['denominator']}",f"{lat['mean']:.2f}",f"{lat['p95']:.2f}"])
    table(["Mode","Feasible","Refusal","All correct","Mean (s)","P95 (s)"],rows,widths=[1.35,1,1,1.05,1.05,1.05],size=10,caption="Independent outcomes and all-task latency; loading/warmup excluded.")
    picture(figures/"06_outcomes.png","Figure 6. Frozen test outcomes with denominators. E0 is an offline reference; E3 depends on E2. The official baseline's zero is specific to this strict task/protocol, not a measure of its general language competence.")
    p("E2 achieves 28.8% feasible success and 76.7% correct refusal, or 72/200 correct tasks overall. E3 improves three refusals to 26/30 but creates no additional feasible successes. E2 mean/median/P95 latency is 7.84/8.42/9.37 seconds. The shorter official-model runtime partly reflects early invalid termination; it is not a quality-adjusted speed advantage. Saved outputs cover 800 mode-task records, and 2,780 tool events were independently replayed after evaluation.")

    h("5.1 Failure analysis and coverage limits",new_page=True)
    table(["E2 diagnostic","Numerator / denominator","Meaning"],[
        ["Tool-call JSON valid","1,010 / 1,020 (99.0%)","Raw tool-call attempts"],
        ["Typed arguments valid","940 / 1,020 (92.2%)","Same attempted-call denominator"],
        ["Executed tool returned OK","569 / 919 (61.9%)","Actually executed tool events"],
        ["Repeated calls","140 / 919 (15.2%)","Executed events rejected as repeats"],
        ["Valid final JSON","95 / 200 (47.5%)","Syntax only; not necessarily a valid plan"]],widths=[2.0,2,2.5],size=10,caption="SFT protocol and execution diagnostics with distinct denominators.")
    picture(figures/"07_failures.png","Figure 7. Final errors are mutually exclusive across 128 unsuccessful tasks. Stop-count success uses only the 170 feasible requests, unlike Figure 3's all-request distributions. These are descriptive strata, not significance tests.")
    p("Of 105 invalid-final cases, 91 reach the call limit, ten follow invalid tool JSON and four follow invalid final JSON. The other 23 failures contain unsupported plans or infeasibility claims. Expert repairs cover budget mismatches and unknown IDs, whereas rollouts expose additional count, timing and repetition problems. This suggests a coverage gap; no ablation isolates its causal effect.")
    table(["Prior violation","Any of 200 tasks","Among 128 final failures"],[
        ["Visit count",112,98],["Time exceeded",28,14],["Opening hours",23,13],["Budget exceeded",23,9],["Missing required place",3,3]],widths=[2.3,2.0,2.2],size=10,caption="Non-exclusive task incidence of intermediate violations in separate populations.")
    p("Incidence is non-exclusive. Fourteen correct infeasibility refusals previously encountered a visit-count violation: hence 112 across all tasks versus 98 in final failures. Neither is the total failure count. Feasible success by two/three/four stops is 22/68, 15/56 and 12/46. Eighteen test groups and synthetic demand restrict generalization.")

    h("6. System architecture and local deployment",new_page=True)
    p("A Vue/Vite interface connects to FastAPI, a shared MiniMind adapter, typed tools and the fixed SQLite snapshot. The controller parses native calls; the validator recomputes costs, travel and hard constraints. The model selects IDs/order. Runtime tools do not substitute expert routes or relax the request.",note=notes["web"])
    picture(figures/"08_architecture.png","Figure 8. Implemented architecture. The offline expert belongs to supervision and reference evaluation. It is not in the live request path. Saved artifacts support separately labelled replay and analysis views.")
    table(["Component","Responsibility"],[
        ["Input and controller","Extract explicit fields for review; send confirmed constraints; enforce generation/tool limits"],
        ["Model adapter","Verify weight hash; load strictly; cache CPU FP32 model and perform a bounded warmup"],
        ["Tools and validator","Typed arguments, stable identifiers, immutable constraints and structured errors"],
        ["Evidence and interface","Persist raw generations/events; show a verified route, refusal or visible failure"]],widths=[1.7,4.8],caption="Responsibilities of the implemented system modules.")
    p("The backend serializes inference, rejects concurrent work explicitly, and caches lazily loaded models. Production assets share the local origin; no development server, online model service or map tiles are required. Separate inference, web and plotting environments preserve fixed dependencies.")
    p("Rule-based extraction proposes explicit fields for review; it does not plan a route. Users confirm constraints before generation. The interface shows a busy indicator, then the complete real tool trace. Saved replays are labelled separately from live inference.",note=notes["vue"])

    h("6.1 User interface and observed examples",new_page=True)
    p("Travel Planner exposes constraints and route/cost checks. Arena compares confirmed inputs or labelled replays. Data & Experiments connects provenance, preprocessing, synthetic requests, tool trajectories, token masks and actual experimental results.")
    screen=ROOT/"results/p5_app/browser-005/planner_live.png"
    picture(screen,"Figure 9. Actual Planner input and result header from the local application. The request is confirmed before real generation; the result retains the LIVE label and validation status.",crop=(260,264,1138,405))
    table(["Observed three-stop example","Actual result"],[
        ["Confirmed conditions","09:00-18:00; CNY 300; culture; no required/excluded places"],
        ["Model-selected route","Palace Museum > National Museum of China > Summer Palace"],
        ["Costs and finish","CNY 30 tickets + CNY 57.64 estimated transport; finish 13:44"]],widths=[2.1,4.4],size=10,caption="One selected live example; the cost scope excludes first/last-mile travel and meals.")
    picture(ROOT/"results/recording_readiness/recording-001/arena_live_compare.png","Figure 10. Actual same-input LIVE comparison: the official model is invalid and Travel-SFT is valid in this selected case. This screenshot illustrates behavior; Table 6 and Figure 6 provide independent denominators.",crop=(260,498,1138,430))
    p("With two requested stops, the model selects three IDs and reaches the call limit after repeated failed calls. The original arguments and failure remain visible. Desktop/mobile checks found no page exceptions, HTTP errors or unintended external requests in the exercised flows. These checks establish operation, not planning accuracy.")

    h("7. Challenges and limitations",new_page=True)
    h("7.1 Source consistency and numerical representation",2)
    p("The same data had to support synthesis, tool execution and evaluation without unit drift. Fixed source hashes, stable identifiers, exact cents/minutes and a shared read-only database resolve that engineering problem. Unknown freshness and coordinate systems remain unknown, and source-zero prices remain visibly unverified. Data validity in the constructed environment is separated from real-world accuracy.")
    h("7.2 Leakage across related requests",2)
    p("Independent wording alone would not prevent related requests from appearing in different splits. Protected anchors, canonical constraints and expert target-set groups are assigned before language or repair augmentation. Explicit overlap checks and byte-identical regeneration make the split auditable. Group protection also reduces the number of independent families; the report does not treat every request as independent evidence.")
    h("7.3 Native protocol, supervision and sequence length",2)
    p("Tool schemas, JSON-string calls and tool-response wrappers had to match the original loader. A fixed wrapper removes preprocessing randomness, independent masks verify which tokens contribute to loss, and shifted-loss checks verify causal alignment. The observed 2,781-token maximum requires 3,072 positions despite schema compression. Silent truncation is rejected rather than allowed to remove a final call or answer.")
    h("7.4 Reproducible execution and Mac deployment",2)
    p("Separate platform locks, complete configurations, deterministic seeds and immutable checkpoint versions make the short GPU run inspectable. Weight and recovery states are independently preserved and hash-verified after transfer. Strict Mac loading and real browser tests establish local deployment. The result does not depend on keeping the rented GPU online. Saved raw generations and failures support later inspection without replaying inference as if it were new.")
    h("7.5 Remaining limitations and conclusion",2)
    p("The unresolved difficulty is reliable multi-step planning, not deployment. A low validation NLL and high call-syntax validity coexist with only 49/170 feasible successes. The training requests are templated, repair types are narrow, price/freshness metadata are unverified, and travel is a simplified estimate. A single seed, one city, limited task groups and no real-user study restrict the conclusions. No additional-model, reinforcement-learning or post-test prompt experiment is claimed.")
    p("Under the locked protocol, domain SFT increases feasible success from 0/170 to 49/170 with an unchanged architecture, but 121 feasible requests remain unresolved. The local application makes both routes and failures inspectable through their exact tool results. Static prices, constructed demand and small group counts bound the evidence; reliability for actual trips remains unestablished.")

    h("8. Reproducibility and references",new_page=True)
    p("The locked evaluation uses source commit a7a4311f777fc8ac6cd3f0b286ff4d6160c30e7c and its archived source snapshot. Later reporting modules are post-experiment code, not part of that frozen execution. Data versions are beijing-100-v1 and formal-v1; the training run is formal-001. Configurations, dependency locks, raw traces and checksums are retained with the source. Historical evaluation must use its matching revision rather than silently replacing frozen files.",size=11)
    p("Selected SFT weight SHA256:\nceea0f994738811260ec229a19d8e199e190464a89801ee9c12ae1da7d71896e\nDataset manifest SHA256:\n3edfc0c4e5477c450212d43012c6cc7b1ce4f8900fa17e3dfc5630c8055bac05",size=9)
    p("Core recorded versions: Python 3.12, PyTorch 2.6.0, Transformers 4.57.6, Datasets 3.6.0, NumPy 1.26.4, Pydantic 2.11.5 and Matplotlib 3.10.1; web versions are specified in Section 6 notes and the lock files. The source includes original pipeline/application modules and unmodified vendored MiniMind files with their license. Local startup is make app after installing the locked requirements and building the frontend; plotting reads saved records rather than rerunning models.",size=11)
    h("References",2)
    paper.ref("jingyaogong and contributors. MiniMind. Source commit 96de8920ad12d888fb5c1c8ab4a42065f4c2ed98. Apache License 2.0.","Source repository","https://github.com/jingyaogong/minimind/tree/96de8920ad12d888fb5c1c8ab4a42065f4c2ed98")
    paper.ref("jingyaogong. MiniMind-3 PyTorch checkpoints. Revision edba70ec15e06bc4280fbb96ac3383d73a7eab91.","Official weights","https://huggingface.co/jingyaogong/minimind-3-pytorch/tree/edba70ec15e06bc4280fbb96ac3383d73a7eab91")
    paper.ref("Shao, Jie-Jing, et al. 'ChinaTravel: An Open-Ended Travel Planning Benchmark with Compositional Constraint Validation for Language Agents.' ICLR, 2026. Sandbox release 2026.08.2, CC BY 4.0.","Paper and project","https://openreview.net/forum?id=0YRVlxY9BH")
    paper.ref("Wu, Xixi, et al. 'Demystifying Reinforcement Learning for Long-Horizon Tool-Using Agents: A Comprehensive Recipe.' arXiv:2603.21972, 2026.","Paper","https://arxiv.org/abs/2603.21972")
    paper.ref("PyTorch contributors. PyTorch 2.6 documentation. Native model execution and AdamW optimization.","Documentation","https://pytorch.org/docs/2.6/")
    paper.ref("Hugging Face contributors. Transformers and Datasets documentation. Tokenizer and native-record loading.","Transformers","https://huggingface.co/docs/transformers/")
    paper.ref("Pydantic contributors. Pydantic version 2 documentation. Typed constraints and tool arguments.","Documentation","https://docs.pydantic.dev/latest/")
    paper.ref("FastAPI, Starlette and Uvicorn contributors. Project documentation. Local API and serving stack.","FastAPI","https://fastapi.tiangolo.com/")
    paper.ref("Vue, Vite and TypeScript contributors. Project documentation. Browser interface and build tools.","Vue guide","https://vuejs.org/guide/")
    paper.ref("Matplotlib contributors. Matplotlib documentation, version 3.10. Figures are computed from saved project records.","Documentation","https://matplotlib.org/3.10.1/")
    paper.ref("Creative Commons. Attribution 4.0 International. License for the source sandbox and its attributed data derivatives.","License terms","https://creativecommons.org/licenses/by/4.0/")
    path=output/"MiniMind_Travel_Report.docx";paper.save(path)
    write_json(work/"document_manifest.json",{"document":str(path.relative_to(ROOT)),"sha256":file_sha(path),"native_footnotes":paper.notes,
        "data_sha256":file_sha(work/"report_data.json"),"builder_sha256":file_sha(Path(__file__)),
        "figure_manifest_sha256":file_sha(work/"figure_manifest.json"),
        "layout_helper_sha256":file_sha(ROOT/"source_code/reporting/document.py"),"receipt_attached":False,
        "group_omitted_as_requested":True,"training_started":False})
    return path


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work",type=Path,required=True);parser.add_argument("--output",type=Path,required=True);parser.add_argument("--identity",type=Path,required=True)
    args=parser.parse_args();print(build(args.work,args.output,json.loads(args.identity.read_text())))
