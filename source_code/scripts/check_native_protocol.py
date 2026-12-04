"""Exercise the pinned SFTDataset and inspect labels/causal shift; never train.

The single real-data serialization fixture is an audit probe, not an SFT dataset.
"""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import random
import re
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
os.environ["HF_HOME"] = str(ROOT / ".cache/huggingface")
os.environ["HF_DATASETS_CACHE"] = str(ROOT / ".cache/huggingface/datasets")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
sys.path.insert(0, str(ROOT / "source_code/vendor/minimind"))
sys.path.insert(0, str(ROOT))

import torch
from transformers import AutoTokenizer
from dataset.lm_dataset import SFTDataset, post_processing_chat
from model.model_minimind import MiniMindConfig, MiniMindForCausalLM
from source_code.inference.tool_protocol import InvalidToolCall, parse_tool_calls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("results/local/protocol"))
    args = parser.parse_args()
    out = args.output_dir
    if any(out.glob("native_*")):
        raise FileExistsError("Use a fresh output directory to preserve prior protocol probes")
    out.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(4)
    random.seed(42)
    tokenizer = AutoTokenizer.from_pretrained(ROOT / "source_code/vendor/minimind/model", local_files_only=True)
    with ZipFile(ROOT / "data/raw/chinatravel/ChinaTravel_sandbox_zh.zip") as z:
        rows = list(csv.DictReader(io.StringIO(z.read("database/attractions/beijing/attractions.csv").decode("utf-8-sig"))))
    records = [{"id": f"BJ{int(r['id']):04d}", "name": r["name"],
                "source_price_yuan": r["price"]} for r in rows[:2]]
    tools = [{"type": "function", "function": {"name": "search_attractions", "description": "检索城市的景点快照。",
              "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}]
    call = {"type": "function", "function": {"name": "search_attractions", "arguments": {"city": "北京"}}}
    fixture = {"conversations": [
        {"role": "system", "content": "你是离线旅行助手，只使用数据快照。", "tools": json.dumps(tools, ensure_ascii=False)},
        {"role": "user", "content": "查询北京的景点。"},
        {"role": "assistant", "content": "", "tool_calls": json.dumps([call], ensure_ascii=False)},
        {"role": "tool", "content": json.dumps(records, ensure_ascii=False)},
        {"role": "assistant", "content": "已查询到景点快照；具体行程还需要进一步校验。"},
    ]}
    path = out / "native_tool_fixture.jsonl"
    path.write_text(json.dumps(fixture, ensure_ascii=False) + "\n")
    ds = SFTDataset(str(path), tokenizer, max_length=768)
    assert len(ds) == 1
    rendered = ds.create_chat_prompt(ds.samples[0]["conversations"])
    processed = post_processing_chat(rendered, remove_empty_think=True)
    input_ids, labels = ds[0]  # seed 42 deterministically takes the empty-think removal path
    encoding = tokenizer(processed, return_offsets_mapping=True)
    assert len(encoding.input_ids) <= ds.max_length
    assert input_ids[:len(encoding.input_ids)].tolist() == encoding.input_ids
    spans = []
    for match in re.finditer(r"<\|im_start\|>(system|user|assistant)\n(.*?)<\|im_end\|>\n", processed, re.DOTALL):
        spans.append({"role": match[1], "start": match.start(2), "end": match.end(), "body": match[2]})
    assistant = [s for s in spans if s["role"] == "assistant"]
    assert len(assistant) == 2
    assert parse_tool_calls(assistant[0]["body"], {"search_attractions"}) == [{"name": "search_attractions", "arguments": {"city": "北京"}}]
    assert assistant[0]["body"].count("<tool_call>") == 1
    assert processed.count("<tool_response>") == 1
    roles = {"system": 0, "user": 0, "tool_response": 0, "assistant": 0, "padding": 0}
    expected_supervised = []
    for i, (start, end) in enumerate(encoding.offset_mapping):
        expected = any(s["role"] == "assistant" and start >= s["start"] and end <= s["end"] and end > start for s in spans)
        assert (labels[i].item() != -100) == expected, (i, tokenizer.decode([input_ids[i].item()]))
        if expected:
            assert labels[i] == input_ids[i]
            expected_supervised.append(i)
            roles["assistant"] += 1
        else:
            for s in spans:
                if start >= s["start"] and end <= s["end"]:
                    roles["tool_response" if "<tool_response>" in s["body"] else s["role"]] += 1
                    break
    assert (labels[len(encoding.input_ids):] == -100).all()
    roles["padding"] = ds.max_length - len(encoding.input_ids)
    # Confirm actual model loss uses logits[t-1] against labels[t], with no backward pass.
    checkpoint = ROOT / "models/official/minimind3/full_sft_768.pth"
    with checkpoint.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    assert sha == "5b8c49f6c9d965092e651cafeeaeb8705558632b3fd4ac8ab319cbc5a3cbc4a0"
    model = MiniMindForCausalLM(MiniMindConfig()).eval()
    model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True), strict=True)
    with torch.inference_mode():
        result = model(input_ids.unsqueeze(0), labels=labels.unsqueeze(0))
        manual = torch.nn.functional.cross_entropy(result.logits[0, :-1].contiguous(), labels[1:].contiguous(), ignore_index=-100)
    assert torch.isfinite(result.loss)
    assert torch.allclose(result.loss, manual, atol=1e-6)
    # Parse failures must be explicit; the parser has no executor and no eval().
    invalid = [
        '<tool_call>{"name":"search_attractions","arguments":{}}</tool_call',
        '<tool_call>{"name":"search_attractions","arguments":{}}</tool_call><tool_call>',
        '<tool_call>{"name":"run_shell","arguments":{}}</tool_call>',
        '<tool_call>{"name":"search_attractions","arguments":"北京"}</tool_call>',
        '<tool_call>{"name":"search_attractions","name":"run_shell","arguments":{}}</tool_call>',
        '<tool_call>{"name":"search_attractions","arguments":{"limit":NaN}}</tool_call>',
    ]
    for text in invalid:
        try:
            parse_tool_calls(text, {"search_attractions"})
        except InvalidToolCall:
            pass
        else:
            raise AssertionError(f"Invalid call accepted: {text}")
    report = {
        "fixture_purpose": "P0 serialization audit only; no training/splits/task-success claim",
        "tokenizer_vocab_size": len(tokenizer), "bos_eos_pad_ids": [tokenizer.bos_token_id, tokenizer.eos_token_id, tokenizer.pad_token_id],
        "rendered_tokens_with_empty_think": len(tokenizer(rendered).input_ids),
        "tokens_after_fixed_empty_think_removal": len(encoding.input_ids),
        "max_length": ds.max_length, "truncated": False,
        "supervised_token_count": len(expected_supervised), "role_token_counts_excluding_headers": roles,
        "supervised_tool_call": True, "supervised_final_answer": True,
        "system_user_tool_padding_masked": True, "shift_verified_by_actual_forward": True,
        "model_loss": result.loss.item(), "manual_shifted_loss": manual.item(),
        "loss_note": "One fixture compatibility check, not validation loss or model quality evidence.",
        "first_shifted_targets": [{"logit_position": i - 1, "target_position": i, "target_token": tokenizer.decode([input_ids[i].item()])} for i in expected_supervised[:8]],
        "negative_parser_checks_passed": len(invalid), "training_started": False,
        "preprocessing_issue": "Pinned SFTDataset randomly removes empty think tags (80%). P1 must make this deterministic and match inference without changing the tokenizer/template.",
    }
    (out / "native_tool_render_with_think.txt").write_text(rendered)
    (out / "native_tool_render.txt").write_text(processed)
    (out / "native_protocol_check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
