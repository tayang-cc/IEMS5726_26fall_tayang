"""Strict, offline MiniMind CPU adapter shared by evaluation and the future app."""
import json
import os
from pathlib import Path
import time

from source_code.common import ROOT, file_sha

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


class ContextLimit(ValueError):
    pass


class MiniMindAdapter:
    def __init__(self, weight, expected_sha256, *, threads=4, seed=42):
        import torch
        from transformers import AutoTokenizer
        from source_code.vendor.minimind.model.model_minimind import MiniMindConfig, MiniMindForCausalLM

        self.weight = Path(weight)
        self.weight_sha256 = file_sha(self.weight)
        if self.weight_sha256 != expected_sha256:
            raise ValueError("Weight does not match the frozen evaluation identity")
        torch.set_num_threads(threads)
        torch.manual_seed(seed)
        started = time.perf_counter()
        config = json.loads((ROOT / "source_code/configs/minimind3.json").read_text())
        self.model = MiniMindForCausalLM(MiniMindConfig(**config)).eval()
        self.model.load_state_dict(torch.load(self.weight, map_location="cpu", weights_only=True), strict=True)
        self.tokenizer = AutoTokenizer.from_pretrained(ROOT / "source_code/vendor/minimind/model", local_files_only=True)
        self.load_seconds = time.perf_counter() - started

    def generate(self, messages, tools, max_new_tokens, max_context_tokens):
        import torch

        prompt = self.tokenizer.apply_chat_template(messages, tools=tools, tokenize=False,
            add_generation_prompt=True, open_thinking=False)
        inputs = self.tokenizer(prompt, return_tensors="pt", add_special_tokens=False)
        count = inputs.input_ids.shape[1]
        if count + max_new_tokens > max_context_tokens:
            raise ContextLimit(f"Prompt {count} + output allowance {max_new_tokens} exceeds {max_context_tokens}")
        started = time.perf_counter()
        with torch.inference_mode():
            output = self.model.generate(**inputs, do_sample=False, use_cache=True,
                max_new_tokens=max_new_tokens, eos_token_id=self.tokenizer.eos_token_id)
        ids = output[0, count:].tolist()
        return {"prompt": prompt, "input_tokens": count, "generated_token_ids": ids,
                "generated_tokens": len(ids), "raw_output": self.tokenizer.decode(ids, skip_special_tokens=False),
                "ended_with_eos": bool(ids and ids[-1] == self.tokenizer.eos_token_id),
                "seconds": time.perf_counter() - started}

    def warmup(self):
        return self.generate([{"role": "user", "content": "你好"}], None, 8, 4096)
