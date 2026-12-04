"""Explicit-denominator metrics from real traces, scored only after inference."""
from collections import Counter, defaultdict
import json
import re
import statistics

from pydantic import ValidationError

from source_code.environment.schema import ARGUMENT_MODELS
from source_code.inference.tool_protocol import _unique_object, _invalid_constant


def rate(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "fraction": numerator / denominator if denominator else None}


def percentiles(values):
    if not values:
        return {"mean": None, "median": None, "p95": None}
    values = sorted(values)
    p = (len(values) - 1) * .95
    i = int(p)
    return {"mean": statistics.mean(values), "median": statistics.median(values),
            "p95": values[i] + (values[min(i + 1, len(values) - 1)] - values[i]) * (p - i)}


def tool_counts(result):
    counts = Counter()
    for generation in result["generations"]:
        text = generation.get("raw_output", "")
        if "<tool_call" not in text and "</tool_call" not in text:
            continue
        blocks = re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>", text, flags=re.DOTALL)
        attempts = max(1, text.count("<tool_call"), text.count("</tool_call"))
        counts["attempts"] += attempts
        if len(blocks) != attempts:
            continue
        for block in blocks:
            try:
                call = json.loads(block, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
            except (ValueError, RecursionError):
                continue
            counts["json_valid"] += 1
            if not isinstance(call, dict) or set(call) != {"name", "arguments"}:
                continue
            if not isinstance(call["name"], str) or call["name"] not in ARGUMENT_MODELS:
                continue
            counts["known_name"] += 1
            try:
                ARGUMENT_MODELS[call["name"]].model_validate(call["arguments"])
            except (ValidationError, TypeError, ValueError):
                continue
            counts["typed_arguments_valid"] += 1
    return counts


def summarize(records, labels):
    output = {}
    for mode in sorted({r["mode"] for r in records}):
        rows = [r for r in records if r["mode"] == mode]
        feasible = [r for r in rows if labels[r["task_id"]]["feasible"]]
        impossible = [r for r in rows if not labels[r["task_id"]]["feasible"]]

        def success(r):
            expected = "ok" if labels[r["task_id"]]["feasible"] else "infeasible"
            return bool(r["assessment"]["valid"] and (r["final"] or {}).get("status") == expected)

        plans = [r for r in feasible if r["assessment"].get("plan")]
        counters = sum((tool_counts(r) for r in rows), Counter())
        events = [e for r in rows for e in r["events"]]
        errors = Counter(e["result"].get("error", {}).get("code") for e in events if not e["result"].get("ok"))
        failures = Counter(r["assessment"].get("error") or r["termination"] for r in rows if not success(r))
        strata = defaultdict(lambda: [0, 0])
        for r in rows:
            label = labels[r["task_id"]]
            spec = label["spec"]
            keys = [f"kind:{label['kind']}", f"stops:{spec['min_stops']}",
                    "mandatory:" + str(bool(spec["required_ids"])), "excluded:" + str(bool(spec["excluded_ids"]))]
            keys.extend(f"preference:{category}" for category in spec["preferences"])
            for key in keys:
                strata[key][0] += int(success(r))
                strata[key][1] += 1
        preference_ok = lambda r: bool(r["assessment"].get("validation", {}).get("valid") and
            set(labels[r["task_id"]]["spec"]["preferences"]) <= set(r["assessment"]["validation"].get("preferences_covered", [])))
        required = [r for r in feasible if labels[r["task_id"]]["spec"]["required_ids"]]
        excluded = [r for r in feasible if labels[r["task_id"]]["spec"]["excluded_ids"]]
        output[mode] = {
            "tasks": len(rows), "all_task_correct": rate(sum(success(r) for r in rows), len(rows)),
            "feasible_task_success": rate(sum(success(r) for r in feasible), len(feasible)),
            "infeasible_correct_refusal": rate(sum(success(r) for r in impossible), len(impossible)),
            "valid_final_json": rate(sum(r["final"] is not None for r in rows), len(rows)),
            "tool_json_valid": rate(counters["json_valid"], counters["attempts"]),
            "known_tool_name": rate(counters["known_name"], counters["attempts"]),
            "typed_arguments_valid": rate(counters["typed_arguments_valid"], counters["attempts"]),
            "executed_tool_ok": rate(sum(bool(e["result"].get("ok")) for e in events), len(events)),
            "unknown_id_call_rate": rate(errors["UNKNOWN_ID"], len(events)),
            "repeated_call_rate": rate(errors["REPEATED_CALL"], len(events)),
            "tool_timeout_rate": rate(errors["TIMEOUT"], len(events)),
            "budget_satisfied_all_feasible": rate(sum(bool(r["assessment"].get("validation", {}).get("budget_satisfied")) for r in feasible), len(feasible)),
            "time_satisfied_all_feasible": rate(sum(bool(r["assessment"].get("validation", {}).get("time_satisfied")) for r in feasible), len(feasible)),
            "preference_full_coverage_all_feasible": rate(sum(preference_ok(r) for r in feasible), len(feasible)),
            "preference_full_coverage_valid_plans": rate(sum(preference_ok(r) for r in plans), len(plans)),
            "required_coverage_all_applicable_feasible": rate(sum(bool(r["assessment"].get("plan") and
                set(labels[r["task_id"]]["spec"]["required_ids"]) <= set(r["assessment"]["plan"]["ids"])) for r in required), len(required)),
            "excluded_satisfied_all_applicable_feasible": rate(sum(bool(r["assessment"].get("plan") and not
                set(labels[r["task_id"]]["spec"]["excluded_ids"]) & set(r["assessment"]["plan"]["ids"])) for r in excluded), len(excluded)),
            "latency_seconds_excludes_load_warmup": percentiles([r["seconds"] for r in rows]),
            "generated_tokens": percentiles([r["generated_tokens"] for r in rows]),
            "tool_calls": percentiles([len(r["events"]) for r in rows]),
            "tool_error_counts": dict(sorted(errors.items())), "failure_counts": dict(sorted(failures.items())),
            "termination_counts": dict(sorted(Counter(r["termination"] for r in rows).items())),
            "task_timeout": rate(sum(r["termination"] == "TIMEOUT" for r in rows), len(rows)),
            "system_finalizations": sum(bool(r.get("repair", {}).get("applied")) for r in rows),
            "strata_all_task_correct": {key: rate(*value) for key, value in sorted(strata.items())}}
    return output
