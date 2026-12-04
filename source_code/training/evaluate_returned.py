"""Mac CPU validation of a returned, fully verified SFT backup. Never trains.

Only val is supported. Greedy first-call probes are qualitative protocol checks,
not complete planning success rates. No test or oracle files are read.
"""
import argparse
import json
from pathlib import Path
import time

from source_code.common import ROOT, compact, digest, file_sha, read_jsonl, write_json
from source_code.training.backup import verify_backup
from source_code.training.checkpoints import verify_checkpoint
from source_code.training.config import DATA_SHA256
from source_code.training.dataset import FixedSFTDataset
from source_code.training.metrics import masked_validation_loss
from source_code.inference.tool_protocol import InvalidToolCall, parse_tool_calls

import torch
from transformers import AutoTokenizer
from source_code.vendor.minimind.model.model_minimind import MiniMindConfig, MiniMindForCausalLM


def evaluate(directory, output, selection="best_trained", probes=3):
    directory, output = Path(directory).resolve(), Path(output)
    if output.exists():
        raise FileExistsError("Use a fresh validation output path")
    if not 0 <= probes <= 3:
        raise ValueError("At most three qualitative first-call probes in the smoke verifier")
    receipt = verify_backup(directory)
    identity = json.loads((directory / "context.json").read_text())["identity"]
    pointer = json.loads((directory / f"{selection}.json").read_text())
    checkpoint = (directory / pointer["checkpoint"]).resolve()
    if checkpoint.parent != directory / "checkpoints":
        raise ValueError("Invalid checkpoint selection")
    manifest = verify_checkpoint(checkpoint, identity)
    if file_sha(checkpoint / "manifest.json") != pointer["manifest_sha256"] or manifest["progress"]["optimizer_updates"] < 1:
        raise ValueError("Select an actually updated SFT checkpoint, not the step-zero official copy")
    data = ROOT / identity["config"]["dataset_directory"]
    if file_sha(data / "manifest.json") != DATA_SHA256:
        raise ValueError("Use the original frozen P1 validation data")
    val = data / "native_sft/val.jsonl"
    if file_sha(val) != identity["input_hashes"]["native_sft/val.jsonl"]:
        raise ValueError("Validation file changed")
    values = json.loads((directory / "model_config.json").read_text())
    if digest(values) != identity["model_config_sha256"]:
        raise ValueError("Model configuration mismatch")
    tokenizer = AutoTokenizer.from_pretrained(directory / "tokenizer", local_files_only=True)
    model = MiniMindForCausalLM(MiniMindConfig(**values)).eval()
    model.load_state_dict(torch.load(checkpoint / "weights.pth", map_location="cpu", weights_only=True), strict=True)
    torch.set_num_threads(4)
    dataset = FixedSFTDataset(val, tokenizer, max_length=identity["config"]["max_seq_len"])
    rows = [dataset[i] for i in range(len(dataset))]
    started = time.perf_counter()
    loss = masked_validation_loss(model, rows, batch_size=1, device="cpu")
    seconds = time.perf_counter() - started
    records = read_jsonl(val)
    generated = []
    for row in records[:probes]:
        raw = row["conversations"][:2]
        tools = json.loads(raw[0]["tools"])
        messages = [{"role": r["role"], "content": r["content"]} for r in raw]
        prompt = tokenizer.apply_chat_template(messages, tools=tools, tokenize=False, add_generation_prompt=True, open_thinking=False)
        inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False)
        with torch.inference_mode():
            tokens = model.generate(**inputs, do_sample=False, max_new_tokens=128, eos_token_id=tokenizer.eos_token_id)
        ids = tokens[0, inputs.input_ids.shape[1]:].tolist()
        text = tokenizer.decode(ids, skip_special_tokens=False)
        try:
            calls = parse_tool_calls(text, {"search_attractions", "get_attraction", "create_itinerary"}, max_calls=1)
            valid, error = len(calls) == 1, None
        except InvalidToolCall as exc:
            calls, valid, error = [], False, str(exc)
        generated.append({"input_messages": messages, "prompt": prompt, "generated_ids": ids, "raw_output": text,
                          "parsed_calls": calls, "single_call_parse_valid": valid, "parse_error": error})
    result = {"purpose": "returned SFT checkpoint Mac validation; not test or full planning evaluation", "device": "cpu", "dtype": "float32",
              "checkpoint": checkpoint.name, "weight_sha256": file_sha(checkpoint / "weights.pth"), "optimizer_updates": manifest["progress"]["optimizer_updates"],
              "validation_rows": len(rows), "validation_masked_token_loss": loss, "validation_seconds": seconds,
              "backup_receipt": receipt, "qualitative_first_call_probes": generated, "training_started": False, "test_accessed": False}
    write_json(output, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--selection", choices=["best_trained", "latest"], default="best_trained")
    parser.add_argument("--probes", type=int, default=3)
    args = parser.parse_args()
    result = evaluate(args.directory, args.output, args.selection, args.probes)
    print(compact({k: v for k, v in result.items() if k not in {"qualitative_first_call_probes", "backup_receipt"}}))


if __name__ == "__main__":
    main()
