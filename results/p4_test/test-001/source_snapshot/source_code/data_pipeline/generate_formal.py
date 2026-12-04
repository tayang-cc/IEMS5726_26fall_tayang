"""Formal 2000/200/200 grouped SFT data; real tools, no LLM or teacher API.

Preserves the initial smoke held-out anchor/target families. Samples distinct
effective constraints before language/repair augmentation. Ordinary requests,
mandatory places and explicit exclusions stay in the existing one-day MVP.
"""
import argparse
from collections import Counter
import itertools
import json
from pathlib import Path
import random

from source_code.common import ROOT, compact, digest, file_sha, read_jsonl, write_json, write_jsonl
from source_code.data_pipeline.generate_smoke import SYSTEM, candidate_pool, task_key
from source_code.environment.schema import TaskSpec, hhmm, tool_schemas
from source_code.environment.solver import solve_candidates
from source_code.environment.store import SnapshotStore
from source_code.environment.tools import ToolExecutor
from source_code.environment.validator import ItineraryValidator

VERSION = "formal-tools-v1"
COUNTS = {"train": 2000, "val": 200, "test": 200}
KINDS = ["regular"] * 14 + ["repair"] * 3 + ["infeasible"] * 3


def initial_owners():
    root = ROOT / "data/splits/smoke-v1"
    anchors, targets = {}, {}
    for split in COUNTS:
        for row in read_jsonl(root / f"tasks/{split}.jsonl"):
            for identifier in row["spec"]["required_ids"]:
                if identifier in anchors and anchors[identifier] != split:
                    raise AssertionError("Initial anchor split drift")
                anchors[identifier] = split
        if split == "test":
            sets = [r["reference_ids"] for r in read_jsonl(root / "oracles/test.jsonl") if r["feasible"]]
        else:
            sets = [r["target_set"] for r in read_jsonl(root / f"metadata/{split}.jsonl") if r["target_set"]]
        for values in sets:
            key = tuple(sorted(values))
            if key in targets and targets[key] != split:
                raise AssertionError("Initial target split drift")
            targets[key] = split
    return anchors, targets


def sample_bases(store, seed):
    anchors, targets = initial_owners()
    for poi in store.all():
        if poi["id"] not in anchors:
            bucket = int(digest([seed, "new-anchor", poi["id"]])[:8], 16) % 10
            anchors[poi["id"]] = "val" if bucket == 0 else "test" if bucket == 1 else "train"
    pools = {s: [p for p in store.all() if anchors[p["id"]] == s] for s in COUNTS}
    randoms = {s: random.Random(f"{seed}:formal:{s}") for s in COUNTS}
    rows = {s: [] for s in COUNTS}
    seen, rejected = set(), Counter()
    validator = ItineraryValidator(store)
    preferences = [tuple(values) for size in range(1, 4) for values in itertools.combinations(["culture", "nature", "art"], size)]
    attempts = Counter()
    while any(len(rows[s]) < COUNTS[s] for s in COUNTS):
        for split in ["val", "test", "train"]:
            if len(rows[split]) >= COUNTS[split]:
                continue
            rng = randoms[split]
            attempts[split] += 1
            if attempts[split] > COUNTS[split] * 200:
                raise RuntimeError(f"Insufficient distinct grouped tasks for {split}")
            index = len(rows[split])
            kind = KINDS[index % len(KINDS)]
            ordinary = index % 10 < 2
            anchor = None if ordinary else rng.choice(pools[split])
            pref = rng.choice(preferences)
            if anchor and rng.random() < 0.6:
                pref = (anchor["category"],)
            available = [p for p in store.all() if p["category"] in pref and (not anchor or p["id"] != anchor["id"])]
            exclude_count = rng.choice([0, 1, 2]) if ordinary else 1 if index % 10 < 4 else 0
            exclusions = tuple(sorted(p["id"] for p in rng.sample(available[:12], min(exclude_count, len(available)))))
            count = rng.choice([2, 3, 4])
            values = {"city": "北京", "budget_cents": rng.randrange(5000, 70001, 100),
                      "start_time": hhmm(rng.randrange(420, 721, 15)), "end_time": rng.choice(["16:00", "17:00", "18:00", "19:00", "20:00", "21:00", "23:59"]),
                      "min_stops": count, "max_stops": count, "preferences": pref,
                      "required_ids": (anchor["id"],) if anchor else (), "excluded_ids": exclusions}
            if kind == "infeasible":
                if rng.randrange(2):
                    values["budget_cents"] = 0
                else:
                    minute = rng.randrange(480, 901, 15)
                    values.update(start_time=hhmm(minute), end_time=hhmm(minute + 1))
            task = TaskSpec(**values)
            key = task_key(task)
            if key in seen:
                rejected["duplicate_constraints"] += 1
                continue
            _, candidates = candidate_pool(store, task)
            if len(candidates) < count:
                rejected["too_few_discovered_candidates"] += 1
                continue
            solution = solve_candidates(store, task, candidates)
            if kind == "infeasible":
                if solution["ids"] is not None or validator.prove_impossible(task) is None:
                    raise AssertionError("Infeasibility must have an independent global proof")
            elif solution["ids"] is None:
                rejected["restricted_search_no_solution_not_global_infeasibility"] += 1
                continue
            target = tuple(sorted(solution["ids"] or []))
            if target and targets.get(target, split) != split:
                rejected["protected_target_family_other_split"] += 1
                continue
            if target:
                targets[target] = split
            seen.add(key)
            rows[split].append({"task_id": "task-" + key[:16], "task_key": key, "split": split, "kind": kind,
                                "anchor_id": anchor["id"] if anchor else None, "spec": task.model_dump(mode="json"),
                                "expert_ids": solution["ids"], "solver_scope": solution["scope"]})
    # Connected components join anchor families AND identical target sets before
    # any text/repair trajectory is generated. Ownership rejection above ensures
    # that these components can never cross an already frozen split.
    all_rows = [row for values in rows.values() for row in values]
    parent = {r["task_id"]: r["task_id"] for r in all_rows}
    def root(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key
    owners = {}
    for row in all_rows:
        features = [("request", row["task_key"])]
        if row["anchor_id"]:
            features.append(("anchor", row["anchor_id"]))
        if row["expert_ids"]:
            features.append(("target", tuple(sorted(row["expert_ids"]))))
        for feature in features:
            if feature in owners:
                prior = owners[feature]
                if prior["split"] != row["split"]:
                    raise AssertionError("Cross-split component")
                a, b = root(row["task_id"]), root(prior["task_id"])
                parent[max(a, b)] = min(a, b)
            else:
                owners[feature] = row
    for row in all_rows:
        row["group_id"] = "formal-group-" + root(row["task_id"])[5:]
    return rows, dict(rejected), dict(attempts)


def utterance(store, base, seed):
    task = TaskSpec.model_validate(base["spec"])
    rng = random.Random(f"{seed}:language:{base['task_id']}")
    split = base["split"]
    pref = "、".join({"culture": "历史文化", "nature": "自然公园", "art": "艺术展馆"}[p] for p in task.preferences)
    yuan = f"{task.budget_cents / 100:.2f}"
    prefixes = {"train": ["帮我安排北京一日游", "我想一个人在北京逛一天", "请设计一条北京游玩路线", "给我一个北京当天行程", "我在北京只有一天时间", "北京单人游请帮我规划", "想去北京玩，麻烦安排一下", "请做北京一天的景点计划"],
                "val": ["请为一位游客编排北京日程", "以下是我这次北京出游的要求", "能否按这些边界制定北京路线"],
                "test": ["这是一份北京旅行需求，请落实为行程", "有位旅客需要当天游览北京", "为北京的一日访问列出可验证安排"]}[split]
    styles = {
        "train": [[f"时间从{task.start_time}到{task.end_time}", f"{task.start_time}开始，{task.end_time}前结束", f"可用时段是{task.start_time}—{task.end_time}"],
                  [f"门票加景点间交通最多{yuan}元", f"预算上限{yuan}元，只算门票和景点间交通", f"门票与景点间路费合计不要超过{yuan}元"],
                  [f"选{task.min_stops}个景点", f"总共安排{task.min_stops}处景点", f"这次想逛{task.min_stops}个点"],
                  [f"偏好{pref}", f"我更喜欢{pref}", f"优先考虑{pref}"]],
        "val": [[f"游览边界为{task.start_time}至{task.end_time}", f"请在{task.start_time}/{task.end_time}之间完成"],
                [f"门票及景点间交通的总限额为{yuan}元", f"可用于门票与景点间交通的资金是{yuan}元"],
                [f"地点数量定为{task.min_stops}处", f"景点总数要求为{task.min_stops}"], [f"偏好方向：{pref}", f"请兼顾{pref}兴趣"]],
        "test": [[f"日程不能早于{task.start_time}也不能晚于{task.end_time}", f"允许活动的时间窗口：{task.start_time}到{task.end_time}"],
                 [f"支出边界{yuan}元，范围为门票和景点间交通", f"门票与景点间交通费用必须控制在{yuan}元以内"],
                 [f"最终应有{task.min_stops}个游览地点", f"游览地点合计{task.min_stops}处"], [f"兴趣类别是{pref}", f"旅行侧重于{pref}"]],
    }[split]
    choices = [rng.randrange(len(values)) for values in styles]
    clauses = [values[index] for values, index in zip(styles, choices)]
    if task.required_ids:
        clauses.append("必须包含" + "、".join(store.poi(i)["name"] for i in task.required_ids))
    if task.excluded_ids:
        clauses.append("不要安排" + "、".join(store.poi(i)["name"] for i in task.excluded_ids))
    order = list(range(len(clauses)))
    rng.shuffle(order)
    prefix = rng.randrange(len(prefixes))
    text = prefixes[prefix] + "。" + "；".join(clauses[i] for i in order) + "。"
    return text, f"{split}-formal-{prefix}-{'-'.join(map(str, choices))}-{digest(order)[:8]}"


def trajectory(store, base, text):
    task = TaskSpec.model_validate(base["spec"])
    executor = ToolExecutor(store, task)
    messages = [{"role": "system", "content": SYSTEM, "tools": compact(tool_schemas())}, {"role": "user", "content": text}]
    def call(name, args):
        messages.append({"role": "assistant", "content": "", "tool_calls": compact([{"type": "function", "function": {"name": name, "arguments": args}}])})
        result = executor.execute(name, args)
        messages.append({"role": "tool", "content": compact(result)})
        return result
    if task.required_ids:
        anchor = store.poi(task.required_ids[0])
        lookup = call("search_attractions", {"city": task.city, "query": anchor["name"], "limit": 1})
        if not lookup["ok"] or [p["id"] for p in lookup["attractions"]] != list(task.required_ids):
            raise AssertionError("Mandatory IDs must be discovered from names")
    args, expected = candidate_pool(store, task)
    result = call("search_attractions", args)
    pool = list(dict.fromkeys([*task.required_ids, *(p["id"] for p in result["attractions"])]))
    if pool != expected or not call("get_attraction", {"ids": pool})["ok"]:
        raise AssertionError("Discovery/detail mismatch")
    ids = base["expert_ids"] or pool[:task.min_stops]
    create = {"attraction_ids": ids, "start_time": task.start_time, "end_time": task.end_time, "budget": task.budget_cents}
    if base["kind"] == "repair":
        bad = dict(create)
        if int(base["task_key"][:2], 16) % 2:
            bad["budget"] += 100
        else:
            bad["attraction_ids"] = [*ids[:-1], "BJ9999"]
        if call("create_itinerary", bad)["ok"]:
            raise AssertionError("Repair did not fail first")
    result = call("create_itinerary", create)
    if base["kind"] == "infeasible":
        proof = result.get("error", {}).get("global_infeasibility")
        if result["ok"] or not proof:
            raise AssertionError("No global infeasibility proof")
        final = {"status": "infeasible", "reason": proof["reason"], "suggestion": "请提高门票与景点间交通预算。" if proof["reason"] == "budget" else "请延长可用游玩时段。"}
    else:
        if not result["ok"] or not ItineraryValidator(store).validate(task, result["itinerary"])["valid"]:
            raise AssertionError("Expert route failed independent validation")
        plan = result["itinerary"]
        final = {"status": "ok", "attraction_ids": plan["ids"], "total_cost": plan["cost"]["total"], "finish": plan["finish"]}
    messages.append({"role": "assistant", "content": compact(final)})
    return {"conversations": messages}, executor.events, final


def generate(output, database, seed=42):
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("Use a new immutable formal dataset directory")
    output.mkdir(parents=True, exist_ok=True)
    store = SnapshotStore.from_sqlite(database)
    selected, rejected, attempts = sample_bases(store, seed)
    stats, examples = {}, {}
    for split, bases in selected.items():
        tasks, native, metadata, oracles = [], [], [], []
        for base in sorted(bases, key=lambda b: b["task_id"]):
            text, template = utterance(store, base, seed)
            task_row = {k: base[k] for k in ["task_id", "task_key", "group_id", "split", "kind", "spec"]} | {"utterance": text, "template_id": template}
            tasks.append(task_row)
            if split == "test":
                proof = ItineraryValidator(store).prove_impossible(TaskSpec.model_validate(base["spec"])) if base["kind"] == "infeasible" else None
                oracles.append({"task_id": base["task_id"], "feasible": base["kind"] != "infeasible", "reference_ids": base["expert_ids"], "global_proof": proof})
                continue
            sample, events, final = trajectory(store, base, text)
            native.append(sample)
            metadata.append({"row": len(native) - 1, "task_id": base["task_id"], "task_key": base["task_key"], "group_id": base["group_id"],
                             "split": split, "kind": base["kind"], "seed": seed, "generator_version": VERSION, "template_id": template,
                             "tool_calls": len(events), "tool_names": [e["name"] for e in events], "events_sha256": digest(events),
                             "target_set": sorted(final.get("attraction_ids", [])), "solver_scope": base["solver_scope"]})
            if split == "train" and base["kind"] not in examples:
                examples[base["kind"]] = {"producer": "offline_deterministic_expert_not_language_model", "task": task_row, "sample": sample, "actual_tool_events": events, "final": final}
        write_jsonl(output / f"tasks/{split}.jsonl", tasks)
        if split == "test":
            write_jsonl(output / "oracles/test.jsonl", oracles)
        else:
            write_jsonl(output / f"native_sft/{split}.jsonl", native)
            write_jsonl(output / f"metadata/{split}.jsonl", metadata)
        stats[split] = {"tasks": len(tasks), "native_sft_rows": len(native), "groups": len({r["group_id"] for r in tasks}),
                        "kind_counts": dict(Counter(r["kind"] for r in tasks)), "ordinary_requests": sum(not r["spec"]["required_ids"] for r in tasks),
                        "with_exclusions": sum(bool(r["spec"]["excluded_ids"]) for r in tasks), "template_ids": sorted({r["template_id"] for r in tasks})}
    write_json(output / "examples.json", examples)
    files = {p.relative_to(output).as_posix(): file_sha(p) for p in sorted(output.rglob("*")) if p.is_file()}
    manifest = {"generator_version": VERSION, "seed": seed, "database_content_sha256": store.metadata["content_sha256"],
                "splits": stats, "files": files, "rejected": rejected, "attempts": attempts,
                "tool_schema_sha256": digest(tool_schemas()), "system_prompt_sha256": digest(SYSTEM),
                "grouping": ["normalized effective constraints", "mandatory anchor families protected from initial smoke", "identical unordered expert target sets"],
                "order": "protected grouped constraints/feasibility -> frozen split -> diverse language/repair -> real tool events",
                "test_policy": "Tasks and isolated oracles only; no test SFT, no model test inference", "training_started": False}
    write_json(output / "manifest.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/splits/formal-v1")
    parser.add_argument("--database", type=Path, default=ROOT / "data/processed/beijing-100-v1/travel.sqlite")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    report = generate(args.output, args.database, args.seed)
    print(compact({"generator": VERSION, "splits": {s: {k: v for k, v in r.items() if k != "template_ids"} for s, r in report["splits"].items()}, "manifest_sha256": file_sha(args.output / "manifest.json")}))


if __name__ == "__main__":
    main()
