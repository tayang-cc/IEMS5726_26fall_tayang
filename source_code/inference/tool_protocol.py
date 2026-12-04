"""Parse the pinned MiniMind native protocol. Parsing never executes a tool."""
import json
import re


class InvalidToolCall(ValueError):
    pass


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidToolCall(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise InvalidToolCall(f"Non-finite JSON constant: {value}")


def parse_tool_calls(text, allowed_names, max_calls=5):
    if len(text) > 64_000:
        raise InvalidToolCall("Tool output exceeds the parser limit")
    blocks = re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>", text, flags=re.DOTALL)
    if text.count("<tool_call") != len(blocks) or text.count("</tool_call") != len(blocks):
        raise InvalidToolCall("Incomplete or malformed tool-call tags")
    if len(blocks) > max_calls:
        raise InvalidToolCall("Too many tool calls")
    calls = []
    for block in blocks:
        try:
            call = json.loads(block, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
        except json.JSONDecodeError as exc:
            raise InvalidToolCall(f"Invalid JSON: {exc.msg}") from exc
        if not isinstance(call, dict) or set(call) != {"name", "arguments"}:
            raise InvalidToolCall("Expected exactly name and arguments")
        if not isinstance(call["name"], str) or call["name"] not in allowed_names:
            raise InvalidToolCall("Unknown tool name")
        if not isinstance(call["arguments"], dict):
            raise InvalidToolCall("Arguments must be a JSON object")
        calls.append(call)
    return calls
