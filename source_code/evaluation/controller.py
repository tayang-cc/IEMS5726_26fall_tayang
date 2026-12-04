"""Bounded model/tool interaction; no expert solver, hidden route or oracle input."""
from copy import deepcopy
import json
import re
import time

from source_code.common import compact
from source_code.data_pipeline.generate_smoke import SYSTEM
from source_code.environment.schema import ARGUMENT_MODELS, tool_schemas
from source_code.environment.tools import ToolExecutor
from source_code.environment.validator import ItineraryValidator
from source_code.inference.adapter import ContextLimit
from source_code.inference.tool_protocol import InvalidToolCall, _unique_object, _invalid_constant, parse_tool_calls


def clean_output(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    # The fixed no-thinking generation prefix already opens and closes this block.
    return text.replace("<|im_end|>", "").replace("<|endoftext|>", "").strip()


def parse_final(text):
    try:
        result = json.loads(clean_output(text), object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
    except (ValueError, RecursionError):
        return None
    return result if isinstance(result, dict) else None


def final_from_tool(result):
    if result.get("ok") and "itinerary" in result:
        plan = result["itinerary"]
        return {"status": "ok", "attraction_ids": plan["ids"], "total_cost": plan["cost"]["total"], "finish": plan["finish"]}
    proof = result.get("error", {}).get("global_infeasibility")
    if proof:
        return {"status": "infeasible", "reason": proof["reason"], "suggestion":
                "请提高门票与景点间交通预算。" if proof["reason"] == "budget" else "请延长可用游玩时段。"}
    return None


def assess_final(store, task, final, events):
    """A successful final must match an actually executed create result or proof."""
    if not final:
        return {"valid": False, "error": "INVALID_FINAL_JSON", "plan": None}
    if final.get("status") == "ok":
        for event in reversed(events):
            result = event["result"]
            if event["name"] != "create_itinerary" or not result.get("ok"):
                continue
            expected = final_from_tool(result)
            if any(final.get(key) != value for key, value in expected.items()) or type(final.get("total_cost")) is not int:
                continue
            check = ItineraryValidator(store).validate(task, result["itinerary"])
            return {"valid": check["valid"], "error": None if check["valid"] else "INVALID_ITINERARY",
                    "plan": result["itinerary"], "validation": check}
        return {"valid": False, "error": "FINAL_NOT_SUPPORTED_BY_VALID_TOOL_PLAN", "plan": None}
    if final.get("status") == "infeasible":
        proof = ItineraryValidator(store).prove_impossible(task)
        observed = [e["result"].get("error", {}).get("global_infeasibility") for e in events]
        valid = bool(proof and proof in observed and final.get("reason") == proof["reason"]
                     and isinstance(final.get("suggestion"), str) and final["suggestion"].strip())
        return {"valid": valid, "error": None if valid else "UNSUPPORTED_INFEASIBILITY", "plan": None,
                "global_proof": proof if valid else None}
    return {"valid": False, "error": "INVALID_FINAL_STATUS", "plan": None}


def run_model(adapter, store, task, utterance, config):
    # Only the public request and immutable request constraints enter this function.
    # No split/kind/reference_ids/global_proof/teacher trajectory is accepted.
    started = time.perf_counter()
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": utterance}]
    executor = ToolExecutor(store, task, max_calls=config["max_tool_calls"])
    generations, final = [], None
    reason, total = "TURN_LIMIT", 0
    for _ in range(config["max_assistant_turns"]):
        allowance = min(config["max_new_tokens_per_turn"], config["max_generated_tokens"] - total)
        if allowance <= 0:
            reason = "TOKEN_LIMIT"
            break
        if time.perf_counter() - started >= config["task_timeout_seconds"]:
            reason = "TIMEOUT"
            break
        try:
            generation = adapter.generate(messages, tool_schemas(), allowance, config["max_context_tokens"])
        except ContextLimit as exc:
            reason = "CONTEXT_LIMIT"
            generations.append({"error": str(exc)})
            break
        generations.append(generation)
        total += generation["generated_tokens"]
        if time.perf_counter() - started >= config["task_timeout_seconds"]:
            reason = "TIMEOUT"
            break
        text = generation["raw_output"]
        try:
            calls = parse_tool_calls(text, set(ARGUMENT_MODELS), max_calls=1)
        except (InvalidToolCall, RecursionError) as exc:
            generation["parse_error"] = str(exc)
            reason = "INVALID_TOOL_JSON"
            break
        generation["parsed_calls"] = calls
        if not calls:
            final = parse_final(text)
            reason = "FINAL" if final else "INVALID_FINAL_JSON"
            break
        if len(executor.events) >= config["max_tool_calls"]:
            reason = "CALL_LIMIT"
            break
        call = calls[0]
        result = executor.execute(call["name"], call["arguments"])
        messages.append({"role": "assistant", "content": "", "tool_calls": [{"type": "function", "function": call}]})
        messages.append({"role": "tool", "content": compact(result)})
    assessment = assess_final(store, task, final, executor.events)
    return {"producer": "model", "final": final, "termination": reason, "assessment": assessment,
            "events": executor.events, "generations": generations, "generated_tokens": total,
            "seconds": time.perf_counter() - started}


def repair_final(store, task, original):
    """E3: explicitly labelled system finalization from E2's real tool evidence.

    No new model inference, tool calls, route search, ID substitution or solver.
    Preserve E2 separately and count this only as a system enhancement.
    """
    started = time.perf_counter()
    result = deepcopy(original)
    result["producer"] = "E2_model_plus_system_finalization"
    result["repair"] = {"policy": "finalize_latest_valid_create_or_observed_global_proof_v1", "applied": False,
                        "original_final": deepcopy(original["final"]), "original_assessment": deepcopy(original["assessment"])}
    if not original["assessment"]["valid"]:
        for event in reversed(original["events"]):
            if event["name"] != "create_itinerary":
                continue
            candidate = final_from_tool(event["result"])
            check = assess_final(store, task, candidate, original["events"])
            if check["valid"]:
                result["final"], result["assessment"] = candidate, check
                result["repair"]["applied"] = True
                result["termination"] = "SYSTEM_FINALIZATION"
                break
    result["repair"]["seconds"] = time.perf_counter() - started
    result["seconds"] += result["repair"]["seconds"]
    return result
