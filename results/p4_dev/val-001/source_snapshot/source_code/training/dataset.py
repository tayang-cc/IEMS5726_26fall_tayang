"""Deterministic thin SFTDataset wrapper; original tokenizer/template stay intact.

Fail on truncation or raw control tags. Retain the template's empty think blocks,
without upstream random system insertion/removal. Uses original label generation.
"""
import json
import os
from pathlib import Path
import re

from source_code.common import ROOT

os.environ["HF_HOME"] = str(ROOT / ".cache/huggingface")
os.environ["HF_DATASETS_CACHE"] = str(ROOT / ".cache/huggingface/datasets")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import torch
from source_code.vendor.minimind.dataset.lm_dataset import SFTDataset

CONTROL = re.compile(r"<\|[^>]*\|>|</?(?:think|tool_call|tool_response|tools)>")
MESSAGE_FIELDS = {"role", "content", "reasoning_content", "tools", "tool_calls"}


def validate_conversations(conversations):
    if not isinstance(conversations, list) or len(conversations) < 3:
        raise ValueError("Missing conversation")
    if conversations[0].get("role") != "system" or not conversations[0].get("tools"):
        raise ValueError("A fixed system/tools message is required")
    if conversations[-1].get("role") != "assistant" or not conversations[-1].get("content") or conversations[-1].get("tool_calls"):
        raise ValueError("A complete final assistant answer is required")
    for index, message in enumerate(conversations):
        if not isinstance(message, dict) or set(message) - MESSAGE_FIELDS:
            raise ValueError("Unknown native message fields")
        if message.get("role") not in {"system", "user", "assistant", "tool"}:
            raise ValueError("Unknown role")
        if message["role"] == "system" and index != 0:
            raise ValueError("Only the initial fixed system message is allowed")
        for field, value in message.items():
            if value is not None and not isinstance(value, str):
                raise ValueError(f"Native {field} must be a string or null")
            if isinstance(value, str) and CONTROL.search(value):
                raise ValueError(f"Raw control tags in {field}; tool calls must use native fields")
        if message.get("tool_calls"):
            if message["role"] != "assistant" or message.get("content") or index + 1 >= len(conversations) or conversations[index + 1]["role"] != "tool":
                raise ValueError("Tool calls must be followed by real tool output; no duplicate content")
            calls = json.loads(message["tool_calls"])
            if not isinstance(calls, list) or len(calls) != 1:
                raise ValueError("One native tool call per message")
        if message["role"] == "tool" and (index == 0 or not conversations[index - 1].get("tool_calls")):
            raise ValueError("Orphan tool result")
    tools = json.loads(conversations[0]["tools"])
    if not isinstance(tools, list) or not tools:
        raise ValueError("Missing tool schema")


class FixedSFTDataset(SFTDataset):
    def __init__(self, jsonl_path, tokenizer, max_length=2048):
        for line in Path(jsonl_path).read_text().splitlines():
            row = json.loads(line)
            if set(row) != {"conversations"}:
                raise ValueError("Metadata must be stored separately from native SFT JSONL")
            validate_conversations(row["conversations"])
        super().__init__(str(jsonl_path), tokenizer, max_length)

    def render(self, index):
        return self.create_chat_prompt(self.samples[index]["conversations"])

    def __getitem__(self, index):
        prompt = self.render(index)
        ids = self.tokenizer(prompt, add_special_tokens=False).input_ids
        if len(ids) > self.max_length:
            raise ValueError(f"Truncation forbidden: sample {index}, {len(ids)} > {self.max_length}")
        if not prompt.endswith(f"{self.tokenizer.eos_token}\n"):
            raise ValueError("Incomplete final turn")
        ids += [self.tokenizer.pad_token_id] * (self.max_length - len(ids))
        labels = self.generate_labels(ids)
        labels = [-100 if token == self.tokenizer.pad_token_id else label for token, label in zip(ids, labels)]
        if all(label == -100 for label in labels):
            raise ValueError("No assistant supervision")
        return torch.tensor(ids, dtype=torch.long), torch.tensor(labels, dtype=torch.long)
