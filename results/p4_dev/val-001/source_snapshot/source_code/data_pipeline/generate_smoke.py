"""Deterministic grouped task sampling -> real tool trajectories -> native SFT.

Offline expert data, not model predictions. No teacher API, training or test replay
is used. Base-task feasibility is checked before grouping; language and repair
augmentation happen only after split assignment. Test has tasks/oracles, no SFT.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import random

from source_code.common import ROOT, compact, digest, file_sha, write_json, write_jsonl
from source_code.environment.schema import TaskSpec, tool_schemas
from source_code.environment.solver import solve_candidates
from source_code.environment.store import SnapshotStore
from source_code.environment.tools import ToolExecutor
from source_code.environment.validator import ItineraryValidator

VERSION = "smoke-tools-v1"
SYSTEM = ("你是离线北京一日游助手。金额均为人民币分，时间HH:MM。价格是静态快照，交通为估算；"
          "仅计门票和景点间交通，从首景点开始、末景点结束。先检索、查详情，再提交所选ID顺序校验；"
          "预算和时间必须与用户一致。最多5次调用；出错后修正参数。最终只输出JSON：成功含status=ok、"
          "attraction_ids、total_cost、finish；无解须有工具返回的全局证明，输出status=infeasible、reason和suggestion。")

TEMPLATES = {
    "train": [
        "我想在北京玩一天，{start}到{end}，预算{yuan}元，喜欢{pref}。安排{n}个景点，必须去{name}。",
        "帮我规划北京一日游：{start}出发、{end}结束，门票加景点间交通不超过{yuan}元。偏好{pref}，选{n}处，包含{name}。",
        "北京一个人的行程，时间{start}—{end}；希望玩{n}个景点，预算上限{yuan}元。我更喜欢{pref}，{name}不能漏。",
        "请选{n}处北京景点并排好顺序，必访{name}。可用时间{start}到{end}、费用最多{yuan}元，偏好{pref}。",
        "给我一天的北京路线，{start}开始、{end}前结束，想去{name}，一共{n}个景点。只算门票和景点间交通，预算{yuan}元，偏好{pref}。",
        "在北京独自游玩，重视{pref}；指定{name}必去。{start}至{end}内安排{n}个点，不要超过{yuan}元。",
        "预算{yuan}元，时间从{start}到{end}，请给北京{n}景点方案。我喜欢{pref}，并且需要包含{name}。",
        "我只在北京玩一天，{n}个景点就好。{start}开始到{end}结束，偏好{pref}，必须有{name}，门票和景点间交通合计最多{yuan}元。",
    ],
    "val": [
        "请按以下条件安排一天：城市北京；时段{start}至{end}；{n}个景点；{pref}优先；必访{name}；门票和景点间交通上限{yuan}元。",
        "为一位游客设计北京路线。TA偏好{pref}，一定要去{name}，从{start}到{end}共选{n}个景点，预算不得高于{yuan}元。",
    ],
    "test": [
        "我的北京行程清单要求是：{name}必到，景点总数{n}，时间边界{start}/{end}，支出边界{yuan}元。请兼顾{pref}并验证路线。",
        "有一位独行游客在北京，能用的时段为{start}到{end}，票价及景点间交通最多{yuan}元。请选{n}处，纳入{name}，偏好方向为{pref}。",
    ],
}


def candidate_pool(store, task):
    # Discovery uses only request constraints, never a hidden answer/solver route.
    args = {"city": task.city, "categories": list(task.preferences), "max_price": task.budget_cents, "limit": 4}
    result = ToolExecutor(store, task).execute("search_attractions", args)
    if not result["ok"]:
        raise ValueError("Invalid task discovery")
    ids = list(dict.fromkeys([*task.required_ids, *(r["id"] for r in result["attractions"])]))
    return args, ids


def task_key(task):
    data = task.model_dump(mode="json")
    for field in ["preferences", "required_ids", "excluded_ids"]:
        data[field] = sorted(data[field])
    return digest(data)


def make_bases(store, seed):
    bases, discarded = [], []
    validator = ItineraryValidator(store)
    seen = set()
    for anchor in store.all():
        rng = random.Random(f"{seed}:{anchor['id']}")
        for variant in range(4):
            kind = "regular" if variant < 2 else "repair" if variant == 2 else "infeasible"
            task = solution = None
            for attempt in range(16):
                count = 2 + (int(anchor["source_id"]) + variant + attempt) % 3
                start = rng.choice(["08:00", "08:30", "09:00", "09:30"])
                end = "23:59" if anchor["open_minute"] >= 1080 or attempt >= 8 else rng.choice(["18:00", "19:00", "20:00"])
                budget = rng.choice([20000, 25000, 30000, 40000, 50000]) + variant * 100
                preferences = (anchor["category"],) if variant % 2 == 0 else tuple(sorted({anchor["category"], rng.choice(["culture", "nature", "art"])}))
                values = {"city": "北京", "budget_cents": budget, "start_time": start, "end_time": end,
                          "min_stops": count, "max_stops": count, "preferences": preferences, "required_ids": (anchor["id"],)}
                if kind == "infeasible":
                    if int(anchor["source_id"]) % 2:
                        values["budget_cents"] = 0
                    else:
                        values.update(start_time="09:00", end_time="09:01")
                task = TaskSpec(**values)
                _, pool = candidate_pool(store, task)
                solution = solve_candidates(store, task, pool)
                if kind == "infeasible":
                    proof = validator.prove_impossible(task)
                    if proof is None or solution["ids"] is not None:
                        raise AssertionError("Infeasible construction lacks an independent proof")
                    break
                if solution["ids"] is not None:
                    break
            if kind != "infeasible" and solution["ids"] is None:
                discarded.append({"anchor": anchor["id"], "variant": variant, "reason": "bounded_candidate_search_exhausted_not_global_infeasibility"})
                continue
            key = task_key(task)
            if key in seen:
                continue
            seen.add(key)
            bases.append({"task_id": "task-" + key[:16], "task_key": key, "anchor_id": anchor["id"], "kind": kind,
                          "spec": task.model_dump(mode="json"), "expert_ids": solution["ids"],
                          "solver_enumerated": solution["enumerated"], "solver_scope": solution["scope"]})
    return bases, discarded


def assign_groups(bases, seed):
    # Keep anchor families, normalized requests, AND identical expert target sets
    # in one connected component before generating any utterance/repair trajectory.
    parent = {b["task_id"]: b["task_id"] for b in bases}

    def root(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    owners = {}
    for base in bases:
        features = [("anchor", base["anchor_id"]), ("request", base["task_key"])]
        if base["expert_ids"]:
            features.append(("target_set", tuple(sorted(base["expert_ids"]))))
        for feature in features:
            if feature in owners:
                a, b = root(base["task_id"]), root(owners[feature])
                parent[max(a, b)] = min(a, b)
            else:
                owners[feature] = base["task_id"]
    groups = defaultdict(list)
    for base in bases:
        groups[root(base["task_id"])].append(base)
    stable = []
    for values in groups.values():
        group_id = "group-" + digest(sorted(b["task_id"] for b in values))[:16]
        stable.append((digest([seed, group_id]), group_id, values))
    stable.sort()
    heldout_groups = max(8, len(stable) // 8)
    assigned = {"train": [], "val": [], "test": []}
    for index, (_, group_id, values) in enumerate(stable):
        split = "val" if index < heldout_groups else "test" if index < heldout_groups * 2 else "train"
        assigned[split].extend({**b, "group_id": group_id, "split": split} for b in values)
    selected = {}
    for split, quotas in {"train": {"regular": 70, "repair": 15, "infeasible": 15},
                          "val": {"regular": 14, "repair": 3, "infeasible": 3},
                          "test": {"regular": 14, "repair": 3, "infeasible": 3}}.items():
        rows = []
        for kind, quota in quotas.items():
            values = sorted([b for b in assigned[split] if b["kind"] == kind], key=lambda b: digest([seed, b["task_id"]]))
            if len(values) < quota:
                raise ValueError(f"Not enough independent groups for {split}/{kind}: {len(values)} < {quota}")
            rows.extend(values[:quota])
        selected[split] = sorted(rows, key=lambda b: b["task_id"])
    return selected, {s: {"groups": len({b["group_id"] for b in rows}), "base_candidates": len(rows)} for s, rows in assigned.items()}


def utterance(store, base, seed):
    task = TaskSpec.model_validate(base["spec"])
    poi = store.poi(base["anchor_id"])
    split = base["split"]
    index = int(digest([seed, base["task_id"]])[:8], 16) % len(TEMPLATES[split])
    names = {"culture": "历史文化", "nature": "自然公园", "art": "艺术展馆"}
    text = TEMPLATES[split][index].format(start=task.start_time, end=task.end_time,
        yuan=f"{task.budget_cents // 100}.{task.budget_cents % 100:02d}", pref="和".join(names[p] for p in task.preferences),
        n=task.min_stops, name=poi["name"], id=poi["id"])
    return text, f"{split}-{index}"


def trajectory(store, base, text):
    task = TaskSpec.model_validate(base["spec"])
    executor = ToolExecutor(store, task)
    messages = [{"role": "system", "content": SYSTEM, "tools": compact(tool_schemas())}, {"role": "user", "content": text}]

    def call(name, args):
        messages.append({"role": "assistant", "content": "", "tool_calls": compact([{"type": "function", "function": {"name": name, "arguments": args}}])})
        result = executor.execute(name, args)
        messages.append({"role": "tool", "content": compact(result)})
        return result

    anchor = store.poi(base["anchor_id"])
    lookup = call("search_attractions", {"city": task.city, "query": anchor["name"], "limit": 1})
    if not lookup["ok"] or [p["id"] for p in lookup["attractions"]] != list(task.required_ids):
        raise AssertionError("Mandatory ID must be retrieved from the name, not supplied by a hidden oracle")
    args, expected_pool = candidate_pool(store, task)
    discovered = call("search_attractions", args)
    pool = list(dict.fromkeys([*(r["id"] for r in lookup["attractions"]), *(r["id"] for r in discovered["attractions"])]))
    if pool != expected_pool:
        raise AssertionError("Discovery drift")
    if len(pool) < task.min_stops:
        raise AssertionError("Fixture requires enough real IDs for a concrete failed/successful submission")
    details = call("get_attraction", {"ids": pool})
    if not details["ok"]:
        raise AssertionError(details)
    ids = base["expert_ids"] or pool[:task.min_stops]
    create_args = {"attraction_ids": ids, "start_time": task.start_time, "end_time": task.end_time, "budget": task.budget_cents}
    if base["kind"] == "repair":
        bad = {**create_args}
        if int(base["task_key"][:2], 16) % 2:
            bad["budget"] += 100
        else:
            bad["attraction_ids"] = [*ids[:-1], "BJ9999"]
        failed = call("create_itinerary", bad)
        if failed["ok"]:
            raise AssertionError("Repair augmentation did not cause the intended error")
    result = call("create_itinerary", create_args)
    if base["kind"] == "infeasible":
        proof = result.get("error", {}).get("global_infeasibility")
        if result["ok"] or not proof:
            raise AssertionError("Infeasible conclusion must follow a proof in the actual tool response")
        final = {"status": "infeasible", "reason": proof["reason"],
                 "suggestion": "请提高门票与景点间交通预算。" if proof["reason"] == "budget" else "请延长可用游玩时段。"}
    else:
        if not result["ok"]:
            raise AssertionError(result)
        if not ItineraryValidator(store).validate(task, result["itinerary"])["valid"]:
            raise AssertionError("Independent validator rejected expert trajectory")
        final = {"status": "ok", "attraction_ids": result["itinerary"]["ids"],
                 "total_cost": result["itinerary"]["cost"]["total"], "finish": result["itinerary"]["finish"]}
    messages.append({"role": "assistant", "content": compact(final)})
    return {"conversations": messages}, executor.events, final


def generate(output, db, seed=42):
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("Use a fresh directory; preserve previous datasets")
    output.mkdir(parents=True, exist_ok=True)
    store = SnapshotStore.from_sqlite(db)
    bases, discarded = make_bases(store, seed)
    selected, group_stats = assign_groups(bases, seed)
    split_stats = {}
    examples = {}
    for split, rows in selected.items():
        tasks, native, metadata, oracles = [], [], [], []
        for base in rows:
            text, template_id = utterance(store, base, seed)
            tasks.append({k: base[k] for k in ["task_id", "task_key", "group_id", "split", "kind", "spec"]} | {"utterance": text, "template_id": template_id})
            if split == "test":
                proof = ItineraryValidator(store).prove_impossible(TaskSpec.model_validate(base["spec"])) if base["kind"] == "infeasible" else None
                oracles.append({"task_id": base["task_id"], "feasible": base["kind"] != "infeasible", "reference_ids": base["expert_ids"], "global_proof": proof})
                continue
            sample, events, final = trajectory(store, base, text)
            native.append(sample)
            metadata.append({"row": len(native) - 1, "task_id": base["task_id"], "task_key": base["task_key"],
                             "group_id": base["group_id"], "split": split, "kind": base["kind"], "seed": seed,
                             "generator_version": VERSION, "template_id": template_id,
                             "tool_calls": len(events), "tool_names": [e["name"] for e in events], "events_sha256": digest(events),
                             "target_set": sorted(final.get("attraction_ids", [])), "solver_scope": base["solver_scope"]})
            if split == "train" and base["kind"] not in examples:
                examples[base["kind"]] = {"producer": "offline_deterministic_expert_not_language_model", "task": tasks[-1], "sample": sample,
                                           "actual_tool_events": events, "final": final}
        write_jsonl(output / "tasks" / f"{split}.jsonl", tasks)
        if split != "test":
            write_jsonl(output / "native_sft" / f"{split}.jsonl", native)
            write_jsonl(output / "metadata" / f"{split}.jsonl", metadata)
        else:
            write_jsonl(output / "oracles/test.jsonl", oracles)
        split_stats[split] = {"tasks": len(tasks), "native_sft_rows": len(native), "groups": len({r["group_id"] for r in tasks}),
                              "kind_counts": dict(Counter(t["kind"] for t in tasks)),
                              "stop_counts": dict(Counter(str(t["spec"]["min_stops"]) for t in tasks)),
                              "template_ids": sorted({t["template_id"] for t in tasks})}
    write_json(output / "examples.json", examples)
    files = {str(p.relative_to(output)): file_sha(p) for p in sorted(output.rglob("*")) if p.is_file()}
    manifest = {"generator_version": VERSION, "seed": seed, "database_content_sha256": store.metadata["content_sha256"],
                "base_tasks_before_split": len(bases), "base_group_assignment": group_stats, "discarded": discarded,
                "splits": split_stats, "files": files, "tool_schema_sha256": digest(tool_schemas()), "system_prompt_sha256": digest(SYSTEM),
                "grouping": ["normalized effective constraints", "all variants of the same mandatory-POI anchor", "identical unordered expert target sets"],
                "order": "base feasibility -> connected-component group split -> language/repair augmentation -> real tools -> native JSONL",
                "test_policy": "Test tasks/oracles only. No test SFT or full test tool trajectories. No test model inference has run.",
                "scope": "P1 smoke: 100 train, 20 val, 20 initial test tasks; not the final 2000+/150+/200+ dataset.",
                "training_started": False}
    write_json(output / "manifest.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ROOT / "data/processed/beijing-100-v1/travel.sqlite")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if (args.output / "manifest.json").exists():
        from source_code.data_pipeline.verify_dataset import verify_dataset
        checked = verify_dataset(args.output, SnapshotStore.from_sqlite(args.database))
        print(compact({"existing_immutable_dataset_verified": True, "split_counts": checked["split_counts"]}))
        return
    report = generate(args.output, args.database, args.seed)
    print(compact({"generator": report["generator_version"], "splits": report["splits"], "discarded": len(report["discarded"])}))


if __name__ == "__main__":
    main()
