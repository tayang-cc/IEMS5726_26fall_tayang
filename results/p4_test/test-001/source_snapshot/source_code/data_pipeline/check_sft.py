"""Audit all train/val trajectories: native fields, control tokens, lengths, masks.

No model training or test inference. Optionally check one actual no-grad forward.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from source_code.common import ROOT, compact, read_jsonl, write_json
from source_code.training.dataset import FixedSFTDataset
from source_code.inference.tool_protocol import parse_tool_calls

import numpy as np
import torch
from transformers import AutoTokenizer


def independent_mask_check(tokenizer, prompt, ids, labels):
    encoding = tokenizer(prompt, add_special_tokens=False, return_offsets_mapping=True)
    assert ids[:len(encoding.input_ids)].tolist() == encoding.input_ids
    spans = [(m.start(2), m.end(), m[1], m[2]) for m in re.finditer(r"<\|im_start\|>(system|user|assistant)\n(.*?)<\|im_end\|>\n", prompt, re.DOTALL)]
    supervised, calls, responses = 0, 0, 0
    for start, end, role, body in spans:
        if role == "assistant" and "<tool_call>" in body:
            calls += len(parse_tool_calls(body, {"search_attractions", "get_attraction", "create_itinerary"}))
        if role == "user":
            responses += body.count("<tool_response>")
    for i, (start, end) in enumerate(encoding.offset_mapping):
        expected = any(role == "assistant" and start >= low and end <= high and end > start for low, high, role, _ in spans)
        assert (labels[i].item() != -100) == expected, (i, tokenizer.decode([ids[i].item()]))
        if expected:
            assert labels[i] == ids[i]
            assert i > 0  # this label is predicted by the prior position's logits
            supervised += 1
    assert (labels[len(encoding.input_ids):] == -100).all()
    assert calls == responses
    return len(encoding.input_ids), supervised, calls


def audit_sft(dataset_dir, report_dir, check_forward=False):
    dataset_dir, report_dir = Path(dataset_dir), Path(report_dir)
    tokenizer = AutoTokenizer.from_pretrained(ROOT / "source_code/vendor/minimind/model", local_files_only=True)
    lengths = {}
    for split in ["train", "val"]:
        rows = read_jsonl(dataset_dir / "native_sft" / f"{split}.jsonl")
        # Rendering only, before selecting a padded length. No __getitem__ truncation.
        ds = FixedSFTDataset(dataset_dir / "native_sft" / f"{split}.jsonl", tokenizer, max_length=8192)
        lengths[split] = [len(tokenizer(ds.render(i), add_special_tokens=False).input_ids) for i in range(len(rows))]
    maximum = max(max(values) for values in lengths.values())
    selected_length = next((n for n in [768, 1024, 1536, 2048, 3072, 4096, 6144, 8192] if maximum <= n), None)
    if selected_length is None:
        raise ValueError("Trajectories too long; compress schema/results rather than truncate")
    stats = {}
    per_sample = []
    longest = None
    for split in ["train", "val"]:
        ds = FixedSFTDataset(dataset_dir / "native_sft" / f"{split}.jsonl", tokenizer, max_length=selected_length)
        metas = read_jsonl(dataset_dir / "metadata" / f"{split}.jsonl")
        supervised = []
        calls = Counter()
        for index in range(len(ds)):
            ids, labels = ds[index]
            prompt = ds.render(index)
            length, count, tool_count = independent_mask_check(tokenizer, prompt, ids, labels)
            assert tool_count == metas[index]["tool_calls"]
            # Repeat after changing global RNG to prove no random preprocessing is used.
            import random
            random.seed(index + 10_000)
            again = ds[index]
            assert torch.equal(ids, again[0]) and torch.equal(labels, again[1])
            supervised.append(count)
            calls[tool_count] += 1
            per_sample.append({"task_id": metas[index]["task_id"], "split": split, "text_tokens": length,
                               "supervised_tokens": count, "padding_tokens": selected_length - length,
                               "tool_calls": tool_count, "truncated": False})
            if split == "train" and (longest is None or length > longest[0]):
                longest = (length, ids, labels)
        values = lengths[split]
        stats[split] = {"rows": len(ds), "length": {"min": min(values), "p50": float(np.percentile(values, 50)),
                         "p95": float(np.percentile(values, 95)), "p99": float(np.percentile(values, 99)), "max": max(values)},
                        "nonpadding_text_tokens": sum(values), "supervised_tokens": sum(supervised),
                        "padded_compute_tokens_per_epoch": len(ds) * selected_length,
                        "text_token_utilization": sum(values) / (len(ds) * selected_length),
                        "truncation_at_candidate_lengths": {str(n): {"count": sum(v > n for v in values), "rate": sum(v > n for v in values) / len(values)} for n in [768, 1024, 1536, 2048, 3072]},
                        "tool_calls_distribution": dict(calls), "fixed_preprocessing": True, "independent_masks_passed": len(ds)}
    report = {"selected_max_seq_len": selected_length, "thinking_policy": "preserve native empty think tags; open_thinking=false at inference",
              "tool_schema_tokens": len(tokenizer(compact(json.loads(read_jsonl(dataset_dir / 'native_sft/train.jsonl')[0]['conversations'][0]['tools']))).input_ids),
              "splits": stats, "per_sample": per_sample, "test_trajectories_generated": False, "training_started": False}
    report_dir.mkdir(parents=True, exist_ok=True)
    if check_forward:
        from source_code.vendor.minimind.model.model_minimind import MiniMindConfig, MiniMindForCausalLM
        from source_code.common import file_sha
        checkpoint = ROOT / "models/official/minimind3/full_sft_768.pth"
        assert file_sha(checkpoint) == "5b8c49f6c9d965092e651cafeeaeb8705558632b3fd4ac8ab319cbc5a3cbc4a0"
        torch.set_num_threads(4)
        model = MiniMindForCausalLM(MiniMindConfig()).eval()
        model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True), strict=True)
        _, ids, labels = longest
        with torch.inference_mode():
            output = model(ids.unsqueeze(0), labels=labels.unsqueeze(0))
            manual = torch.nn.functional.cross_entropy(output.logits[0, :-1].contiguous(), labels[1:].contiguous(), ignore_index=-100)
        assert torch.isfinite(output.loss) and torch.allclose(output.loss, manual, atol=1e-6)
        report["forward_shift_check"] = {"actual_loss": output.loss.item(), "independent_ce": manual.item(), "sample_text_tokens": longest[0],
                                          "checkpoint_sha256": file_sha(checkpoint), "note": "One no-grad compatibility check, not validation loss or task-quality evaluation"}
    rows = read_jsonl(dataset_dir / "native_sft/train.jsonl")
    examples = json.loads((dataset_dir / "examples.json").read_text())
    regular_id = examples["regular"]["task"]["task_id"]
    metas = read_jsonl(dataset_dir / "metadata/train.jsonl")
    index = next(i for i, row in enumerate(metas) if row["task_id"] == regular_id)
    ds = FixedSFTDataset(dataset_dir / "native_sft/train.jsonl", tokenizer, max_length=selected_length)
    write_json(report_dir / "sft_raw_example.json", rows[index])
    (report_dir / "sft_rendered_example.txt").write_text(ds.render(index))
    write_json(report_dir / "token_mask_report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--report-dir", type=Path, required=True)
    parser.add_argument("--check-forward", action="store_true")
    args = parser.parse_args()
    result = audit_sft(args.dataset, args.report_dir, args.check_forward)
    print(compact({"selected_max_seq_len": result["selected_max_seq_len"], "splits": result["splits"]}))


if __name__ == "__main__":
    main()
