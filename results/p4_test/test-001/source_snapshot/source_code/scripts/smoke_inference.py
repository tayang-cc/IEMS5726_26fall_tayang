"""Strictly load the official SFT checkpoint and record offline inference probes.

These few probes measure compatibility, not travel-task success rate.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
os.environ["HF_HOME"] = str(ROOT / ".cache/huggingface")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
sys.path.insert(0, str(ROOT / "source_code/vendor/minimind"))
sys.path.insert(0, str(ROOT))

import psutil
import torch
from transformers import AutoTokenizer
from model.model_minimind import MiniMindConfig, MiniMindForCausalLM
from source_code.inference.tool_protocol import InvalidToolCall, parse_tool_calls

EXPECTED_SHA = "5b8c49f6c9d965092e651cafeeaeb8705558632b3fd4ac8ab319cbc5a3cbc4a0"
TOOLS = [{"type": "function", "function": {
    "name": "search_attractions", "description": "检索指定城市的景点。",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
}}]


class MemorySampler:
    def __init__(self, device):
        self.device = device
        self.stop = threading.Event()
        self.peaks = {"sampled_peak_rss_bytes": 0}
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        process = psutil.Process()
        while not self.stop.is_set():
            values = {"sampled_peak_rss_bytes": process.memory_info().rss}
            if self.device == "mps":
                values.update(sampled_peak_mps_tensor_bytes=torch.mps.current_allocated_memory(),
                              sampled_peak_mps_driver_bytes=torch.mps.driver_allocated_memory())
            for k, value in values.items():
                self.peaks[k] = max(self.peaks.get(k, 0), value)
            self.stop.wait(0.05)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=["cpu", "mps"], required=True)
    parser.add_argument("--dtype", choices=["float32", "float16"], default="float32")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--max-new-tokens", type=int, default=96)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a fresh output path to preserve prior probes")
    if args.device == "cpu" and args.dtype != "float32":
        raise ValueError("The required CPU baseline uses float32")
    if args.device == "mps" and not torch.backends.mps.is_available():
        raise RuntimeError("MPS is unavailable in this process")
    checkpoint = ROOT / "models/official/minimind3/full_sft_768.pth"
    with checkpoint.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    if sha != EXPECTED_SHA:
        raise ValueError("Official checkpoint checksum mismatch")
    torch.set_num_threads(args.threads)
    torch.manual_seed(42)
    sampler = MemorySampler(args.device)
    sampler.thread.start()
    started = time.perf_counter()
    config = MiniMindConfig(hidden_size=768, num_hidden_layers=8, use_moe=False)
    model = MiniMindForCausalLM(config)
    weights = torch.load(checkpoint, map_location="cpu", weights_only=True)
    checkpoint_dtype_counts = {}
    for tensor in weights.values():
        key = str(tensor.dtype)
        checkpoint_dtype_counts[key] = checkpoint_dtype_counts.get(key, 0) + 1
    incompatible = model.load_state_dict(weights, strict=True)
    del weights
    dtype = getattr(torch, args.dtype)
    model = model.to(device=args.device, dtype=dtype).eval()
    tokenizer = AutoTokenizer.from_pretrained(ROOT / "source_code/vendor/minimind/model", local_files_only=True)
    load_seconds = time.perf_counter() - started
    if args.device == "mps":
        torch.mps.synchronize()

    def generate(messages, tools=None, limit=None):
        prompt = tokenizer.apply_chat_template(messages, tools=tools, tokenize=False,
                                                add_generation_prompt=True, open_thinking=False)
        batch = tokenizer(prompt, add_special_tokens=False, return_tensors="pt").to(args.device)
        n = batch.input_ids.shape[1]
        if args.device == "mps":
            torch.mps.synchronize()
        start = time.perf_counter()
        with torch.inference_mode():
            output = model.generate(**batch, max_new_tokens=limit or args.max_new_tokens,
                                    do_sample=False, use_cache=True, eos_token_id=tokenizer.eos_token_id)
        if args.device == "mps":
            torch.mps.synchronize()
        elapsed = time.perf_counter() - start
        generated = output[0, n:].cpu().tolist()
        text = tokenizer.decode(generated, skip_special_tokens=False)
        try:
            calls = parse_tool_calls(text, {"search_attractions"})
            error = None
        except InvalidToolCall as exc:
            calls, error = [], str(exc)
        return {"messages": messages, "tools": tools, "rendered_prompt": prompt,
                "input_tokens": n, "generated_token_ids": generated, "generated_tokens": len(generated),
                "output_text": text, "seconds": elapsed, "tokens_per_second": len(generated) / elapsed,
                "ended_with_eos": bool(generated and generated[-1] == tokenizer.eos_token_id),
                "parsed_tool_calls": calls, "tool_parse_error": error}

    warmup = generate([{"role": "user", "content": "你好"}], limit=8)
    probes = []
    for name, messages, tools in [
        ("short_chinese", [{"role": "user", "content": "请用一句话介绍你自己。"}], None),
        ("tool_call", [{"role": "system", "content": "你是离线旅行助手，查询地点必须使用工具。"},
                       {"role": "user", "content": "请调用 search_attractions 查询北京的景点，只调用工具。"}], TOOLS),
    ]:
        probe = {"name": name, **generate(messages, tools)}
        probes.append(probe)
        print(json.dumps({k: v for k, v in probe.items() if k not in ("rendered_prompt", "generated_token_ids", "tools", "messages")}, ensure_ascii=False), flush=True)
    sampler.stop.set()
    sampler.thread.join()
    report = {"observed_at_utc": datetime.now(timezone.utc).isoformat(),
              "purpose": "P0 compatibility probes; not an evaluation dataset or training run",
              "upstream_commit": "96de8920ad12d888fb5c1c8ab4a42065f4c2ed98",
              "checkpoint": str(checkpoint.relative_to(ROOT)), "checkpoint_sha256": sha,
              "checkpoint_bytes": checkpoint.stat().st_size, "checkpoint_tensor_dtypes": checkpoint_dtype_counts,
              "strict_load": {"missing_keys": incompatible.missing_keys, "unexpected_keys": incompatible.unexpected_keys},
              "unique_parameters": sum(p.numel() for p in model.parameters()),
              "config": config.to_dict(), "device": args.device, "dtype": args.dtype,
              "torch_version": torch.__version__, "threads": args.threads, "seed": 42,
              "do_sample": False, "use_cache": True, "open_thinking": False,
              "load_seconds": load_seconds, "warmup": warmup, "probes": probes,
              "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024),
              "memory_sampling_interval_seconds": 0.05, **sampler.peaks,
              "memory_note": "RSS includes imports/loading/warmup; MPS values are sampled peaks, not an OS-wide physical-memory peak. Unified memory values must not be added together.",
              "training_started": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"saved {args.output}", flush=True)


if __name__ == "__main__":
    main()
