"""Post-training data EDA: frozen source -> cleaning -> representation evidence.

Reads local artifacts only. Tokenizes one training example, never loads model
weights, performs a forward/backward pass, generates test answers or changes data.
"""
import argparse
from collections import Counter
from contextlib import closing
import csv
from decimal import Decimal, ROUND_CEILING
import io
import json
import math
from pathlib import Path
import re
import sqlite3
import subprocess
from zipfile import ZipFile

from source_code.common import ROOT, compact, file_sha, read_jsonl, write_json

VERSION = "data-eda-v1"
SPLITS = ("train", "val", "test")


def numeric_profile(values):
    """Describe actual observed values; None is missing, zero is an observation."""
    present = sorted(float(v) for v in values if v is not None)
    if any(not math.isfinite(v) for v in present):
        raise ValueError("Non-finite value in EDA input")
    if not present:
        return {"observed": 0, "missing": len(values), "zero": 0, "min": None, "p50": None, "p95": None, "max": None}
    def quantile(q):
        position = (len(present) - 1) * q
        low, high = math.floor(position), math.ceil(position)
        return present[low] + (present[high] - present[low]) * (position - low)
    return {"observed": len(present), "missing": len(values) - len(present), "zero": present.count(0.0),
            "min": present[0], "p50": quantile(.5), "p95": quantile(.95), "max": present[-1]}


def cleaning_profile(decisions):
    counts = Counter(row["status"] for row in decisions)
    allowed = {"outside_bbox", "category_outside_mvp", "eligible_not_selected", "selected", "invalid"}
    if set(counts) - allowed or counts["invalid"]:
        raise ValueError("Review unexpected/invalid raw records before using the frozen selection funnel")
    raw = len(decisions)
    central = raw - counts["outside_bbox"]
    eligible = central - counts["category_outside_mvp"]
    selected = counts["selected"]
    if eligible != selected + counts["eligible_not_selected"]:
        raise ValueError("Selection decisions do not reconcile")
    return {"stages": [{"stage": name, "rows": n} for name, n in
                       [("Beijing source CSV", raw), ("Inside geographic bounds", central),
                        ("Mapped MVP categories", eligible), ("Fixed selected snapshot", selected)]],
            "decisions": dict(sorted(counts.items())), "decision_rows": raw}


def task_profile(rows):
    specs = [row["spec"] for row in rows]
    counts = Counter(row["kind"] for row in rows)
    return {"tasks": len(rows), "groups": len({r["group_id"] for r in rows}), "kind_counts": dict(sorted(counts.items())),
            "stop_counts": dict(sorted(Counter(str(r["min_stops"]) for r in specs).items())),
            "ordinary_requests": sum(not r["required_ids"] for r in specs),
            "with_required": sum(bool(r["required_ids"]) for r in specs),
            "with_exclusions": sum(bool(r["excluded_ids"]) for r in specs),
            "preference_counts": dict(sorted(Counter(category for r in specs for category in r["preferences"]).items())),
            "budget_cents": numeric_profile([r["budget_cents"] for r in specs]),
            "window_minutes": numeric_profile([time_minute(r["end_time"]) - time_minute(r["start_time"]) for r in specs])}


def time_minute(text):
    hour, minute = map(int, text.split(":"))
    return hour * 60 + minute


def tool_rows(conversations, task_id, split, kind):
    """Count real expert exchanges, including intentional negative responses."""
    rows, pending = [], None
    for message in conversations:
        if message.get("tool_calls"):
            if pending is not None:
                raise ValueError("New call before the preceding tool response")
            calls = json.loads(message["tool_calls"])
            if message["role"] != "assistant" or len(calls) != 1:
                raise ValueError("Expected one assistant tool call")
            pending = calls[0]["function"]
        elif message["role"] == "tool":
            if pending is None:
                raise ValueError("Orphan tool response")
            result = json.loads(message["content"])
            if type(result.get("ok")) is not bool:
                raise ValueError("Tool response lacks its boolean execution status")
            rows.append({"task_id": task_id, "split": split, "kind": kind, "step": len(rows) + 1,
                         "tool": pending["name"], "ok": result["ok"],
                         "response_code": "OK" if result["ok"] else result["error"]["code"],
                         "producer": "offline_expert_not_model"})
            pending = None
    if pending is not None:
        raise ValueError("Call without a real tool response")
    return rows


def write_csv(path, rows):
    if not rows:
        raise ValueError("Do not publish empty EDA tables")
    with Path(path).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def verify_files(root, expected):
    for relative, sha in expected.items():
        if file_sha(Path(root) / relative) != sha:
            raise ValueError(f"Frozen input hash mismatch: {relative}")


def representation_example(data, output, metadata, token_report):
    # Existing native loader + independent mask reference, tokenizer only.
    from transformers import AutoTokenizer
    from source_code.training.dataset import FixedSFTDataset
    from source_code.data_pipeline.check_sft import independent_mask_check

    index = next(i for i, row in enumerate(metadata) if row["kind"] == "regular")
    tokenizer = AutoTokenizer.from_pretrained(ROOT / "source_code/vendor/minimind/model", local_files_only=True)
    dataset = FixedSFTDataset(data / "native_sft/train.jsonl", tokenizer, max_length=3072)
    prompt = dataset.render(index)
    ids, labels = dataset[index]
    length, supervised, calls = independent_mask_check(tokenizer, prompt, ids, labels)
    record = token_report[metadata[index]["task_id"]]
    assert (length, supervised, calls) == (record["text_tokens"], record["supervised_tokens"], record["tool_calls"])
    encoding = tokenizer(prompt, add_special_tokens=False, return_offsets_mapping=True)
    messages = []
    roles = ["padding"] * len(ids)
    for match in re.finditer(r"<\|im_start\|>(system|user|assistant)\n(.*?)<\|im_end\|>\n", prompt, re.DOTALL):
        encoded_role, body = match[1], match[2]
        role = "tool" if encoded_role == "user" and "<tool_response>" in body else encoded_role
        indices = [i for i, (a, b) in enumerate(encoding.offset_mapping) if a >= match.start() and b <= match.end() and b > a]
        for i in indices:
            roles[i] = role
        messages.append({"role": role, "encoded_role": encoded_role, "start": min(indices), "end_exclusive": max(indices) + 1,
                         "tokens": len(indices), "supervised_tokens": sum(labels[i].item() != -100 for i in indices)})
    assert "padding" not in roles[:length]
    token_rows = [{"position": i, "token_id": int(token), "label": int(labels[i]), "role": roles[i],
                   "supervised": bool(labels[i] != -100), "padding": i >= length} for i, token in enumerate(ids)]
    assert sum(row["supervised"] for row in token_rows) == supervised
    assert all(not row["supervised"] for row in token_rows if row["role"] in {"system", "user", "tool", "padding"})
    raw = dataset.samples[index]["conversations"]
    write_json(output / "native_sft_example.json", {"conversations": raw})
    (output / "native_rendered_example.txt").write_text(prompt)
    write_csv(output / "sample_token_mask.csv", token_rows)
    return {"task_id": metadata[index]["task_id"], "split": "train", "producer": "offline_expert_not_model",
            "text_tokens": length, "supervised_tokens": supervised, "padding_tokens": 3072 - length,
            "max_length": 3072, "messages": messages, "roles": dict(Counter(roles)),
            "user_request": raw[1]["content"], "first_call": raw[2], "first_result": raw[3],
            "native_fields": ["conversations", "role", "content", "tools (JSON string)", "tool_calls (JSON string)"],
            "notes": ["This is a real saved expert training example, not a model prediction",
                      "Tools are serialized natively; tool responses render inside user wrappers",
                      "Only assistant bodies and their EOS receive labels; headers/context/padding are ignored",
                      "Causal loss predicts labels[:,1:] from logits[:,:-1]; no model forward was run here"]}


def collect(output):
    output = Path(output).resolve()
    if not output.is_relative_to(ROOT / "results"):
        raise ValueError("EDA outputs belong in a fresh directory under results/")
    if output.exists():
        raise FileExistsError("Preserve earlier analysis; select a new EDA_RUN directory")
    config_path = ROOT / "source_code/configs/data_v1.json"
    config = json.loads(config_path.read_text())
    processed = ROOT / "data/processed" / config["version"]
    snapshot_file = processed / "manifest.json"
    snapshot = json.loads(snapshot_file.read_text())
    data = ROOT / "data/splits/formal-v1"
    manifest_file = data / "manifest.json"
    manifest = json.loads(manifest_file.read_text())
    expected_manifest = "3edfc0c4e5477c450212d43012c6cc7b1ce4f8900fa17e3dfc5630c8055bac05"
    if file_sha(manifest_file) != expected_manifest:
        raise ValueError("Use the actual frozen formal-v1 dataset")
    input_paths = [config_path, snapshot_file, data / "manifest.json", ROOT / config["raw_zip"], processed / "travel.sqlite",
                   ROOT / "results/p3_formal/token_mask_report.json", ROOT / "results/p3_formal/data_verification.json",
                   ROOT / "results/p4_test/test-001/frozen.json"]
    input_paths.extend((ROOT / "source_code/vendor/minimind/model").glob("*.json"))
    if file_sha(ROOT / config["raw_zip"]) != config["raw_sha256"] or file_sha(processed / "travel.sqlite") != snapshot["sqlite_sha256"]:
        raise ValueError("Raw source or processed SQLite changed")
    relevant = {rel: sha for rel, sha in manifest["files"].items() if rel.startswith(("tasks/", "metadata/", "native_sft/"))}
    verify_files(data, relevant)
    input_paths.extend(data / rel for rel in relevant)
    if (data / "native_sft/test.jsonl").exists():
        raise ValueError("Test must not contain an expert SFT trajectory")
    input_hashes = {str(p.relative_to(ROOT)): file_sha(p) for p in sorted(set(input_paths))}
    with ZipFile(ROOT / config["raw_zip"]) as archive:
        raw_bytes = archive.read(config["member"])
    import hashlib
    if hashlib.sha256(raw_bytes).hexdigest() != snapshot["member_sha256"]:
        raise ValueError("CSV member hash mismatch")
    raw_text = raw_bytes.decode("utf-8-sig")
    raw_rows = list(csv.DictReader(io.StringIO(raw_text)))
    with closing(sqlite3.connect((processed / "travel.sqlite").as_uri() + "?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        pois = [dict(row) for row in connection.execute("SELECT * FROM attractions ORDER BY id")]
        legs = [dict(row) for row in connection.execute("SELECT * FROM travel_times ORDER BY origin_id,destination_id")]
    raw_by_id = {int(row["id"]): (index + 2, row) for index, row in enumerate(raw_rows)}
    for poi in pois:
        line, raw = raw_by_id[poi["source_id"]]
        assert line == poi["source_row"] and json.loads(poi["source_record"]) == raw
        assert Decimal(raw["price"]) * 100 == poi["price_cents"]
        assert int((Decimal(raw["recommendmintime"]) * 60).to_integral_value(rounding=ROUND_CEILING)) == poi["stay_minutes"]
        assert (time_minute(raw["opentime"]), time_minute(raw["endtime"])) == (poi["open_minute"], poi["close_minute"])
        assert config["category_mapping"][raw["type"]] == poi["category"]
        assert poi["source_revision"] == config["source_revision"] and poi["id"] == f"BJ{int(raw['id']):04d}"
    cleaning = cleaning_profile(snapshot["decisions"])
    assert cleaning["stages"][-1]["rows"] == len(pois) == 100 and len(legs) == 100 * 99
    decisions_by_id = {row["source_id"]: row for row in snapshot["decisions"]}
    raw_profile = [{"source_id": row["id"], "name": row["name"], "source_type": row["type"],
                    "category": config["category_mapping"].get(row["type"], "outside_mvp"),
                    "lat": float(row["lat"]), "lon": float(row["lon"]), "price_yuan": row["price"],
                    "status": decisions_by_id[row["id"]]["status"]} for row in raw_rows]
    task_rows, task_summaries, tool_events, native_counts = [], {}, [], {}
    train_metadata = None
    for split in SPLITS:
        tasks = read_jsonl(data / "tasks" / f"{split}.jsonl")
        task_summaries[split] = task_profile(tasks)
        declared = manifest["splits"][split]
        for key in ["tasks", "groups", "kind_counts", "ordinary_requests", "with_exclusions"]:
            assert task_summaries[split][key] == declared[key], (split, key)
        for row in tasks:
            spec = row["spec"]
            task_rows.append({"task_id": row["task_id"], "split": split, "group_id": row["group_id"], "kind": row["kind"],
                              "budget_cents": spec["budget_cents"], "stops": spec["min_stops"],
                              "start_minute": time_minute(spec["start_time"]), "end_minute": time_minute(spec["end_time"]),
                              "required_count": len(spec["required_ids"]), "excluded_count": len(spec["excluded_ids"]),
                              "preferences": "+".join(spec["preferences"]), "producer": "synthetic_request_not_real_traveler"})
        native_counts[split] = 0
        if split != "test":
            records = read_jsonl(data / "native_sft" / f"{split}.jsonl")
            metadata = read_jsonl(data / "metadata" / f"{split}.jsonl")
            assert len(records) == len(metadata) == len(tasks)
            if split == "train":
                train_metadata = metadata
            native_counts[split] = len(records)
            for task, meta, native in zip(tasks, metadata, records, strict=True):
                assert task["task_id"] == meta["task_id"]
                events = tool_rows(native["conversations"], meta["task_id"], split, meta["kind"])
                assert len(events) == meta["tool_calls"] and [e["tool"] for e in events] == meta["tool_names"]
                tool_events.extend(events)
    assert len(tool_events) == 8690
    mask = json.loads((ROOT / "results/p3_formal/token_mask_report.json").read_text())
    token_rows = mask["per_sample"]
    for split in ["train", "val"]:
        rows = [r for r in token_rows if r["split"] == split]
        assert len(rows) == native_counts[split]
        assert sum(r["text_tokens"] for r in rows) == mask["splits"][split]["nonpadding_text_tokens"]
        assert sum(r["supervised_tokens"] for r in rows) == mask["splits"][split]["supervised_tokens"]
        assert all(r["text_tokens"] + r["padding_tokens"] == 3072 and not r["truncated"] for r in rows)
    selected_example = next(poi for poi in pois if poi["price_cents"] > 0)
    source_example = {"name": selected_example["name"], "source_row": selected_example["source_row"],
                      "raw": json.loads(selected_example["source_record"]),
                      "processed": {key: selected_example[key] for key in ["id", "source_id", "category", "price_cents", "open_minute", "close_minute", "stay_minutes", "coordinate_crs", "source_updated_at"]}}
    verification = json.loads((ROOT / "results/p3_formal/data_verification.json").read_text())
    summary = {"version": VERSION, "purpose": "posthoc descriptive EDA and representation audit; no training/model inference",
               "origin": {"dataset": config["source_repo"], "revision": config["source_revision"], "release": config["source_release"],
                          "license": "CC BY 4.0", "url": f"https://huggingface.co/datasets/{config['source_repo']}/tree/{config['source_revision']}",
                          "raw_zip": config["raw_zip"], "raw_zip_sha256": config["raw_sha256"], "member": config["member"],
                          "member_sha256": snapshot["member_sha256"], "source_update_dates_known": False, "coordinate_crs_verified": False,
                          "original_fields": list(raw_rows[0]), "real_snapshot_rows": len(raw_rows),
                          "real_vs_constructed": {"POIs": "published static source snapshot", "requests": "project rule-based synthetic requests",
                                                  "SFT_trajectories": "offline expert choices with real local tool execution",
                                                  "transport": "project spherical-distance scenario estimates",
                                                  "MiniMind": "official tokenizer/template/model starting point",
                                                  "Agent_STAR": "method reference only; no data/code/weights used"}},
               "cleaning": cleaning, "selection_policy": config["selection"], "bbox": config["bbox"],
               "category_mapping": config["category_mapping"], "category_quotas": config["category_quotas"],
               "poi": {"rows": len(pois), "category_counts": dict(Counter(p["category"] for p in pois)),
                       "eligible_category_counts": dict(Counter(p["category"] for p in raw_profile if p["status"] in {"selected", "eligible_not_selected"})),
                       "price_cents": numeric_profile([p["price_cents"] for p in pois]),
                       "positive_price_cents": numeric_profile([p["price_cents"] for p in pois if p["price_cents"] > 0]),
                       "stay_minutes": numeric_profile([p["stay_minutes"] for p in pois]),
                       "raw_missing_fields": {k: sum(not str(r.get(k, "")).strip() for r in raw_rows) for k in raw_rows[0]},
                       "raw_duplicate_source_ids": len(raw_rows) - len({r["id"] for r in raw_rows}),
                       "raw_duplicate_names": len(raw_rows) - len({r["name"] for r in raw_rows}),
                       "invalid_raw_rows": sum(r["status"] == "invalid" for r in snapshot["decisions"]),
                       "unknown_update_dates": sum(p["source_updated_at"] is None for p in pois),
                       "unverified_crs": sum(p["coordinate_crs"] == "unspecified_by_source" for p in pois),
                       "all_prices_currently_unverified": True},
               "transport": {"directed_legs": len(legs), "policy": config["transport"],
                             "duration_minutes": numeric_profile([r["duration_minutes"] for r in legs]),
                             "cost_cents": numeric_profile([r["cost_cents"] for r in legs]), "all_estimated": all(r["is_estimated"] for r in legs)},
               "splits": task_summaries, "native_sft_rows": native_counts,
               "tools": {"events": len(tool_events), "counts": dict(Counter(e["tool"] for e in tool_events)),
                         "response_counts": dict(Counter(e["response_code"] for e in tool_events)),
                         "producer": "offline_expert_not_model", "negative_responses_are_intentional_training_examples": True},
               "tokens": {"max_seq_len": mask["selected_max_seq_len"], "compact_schema_tokens": mask["tool_schema_tokens"], "splits": mask["splits"]},
               "split_overlap_audit": verification["overlap_counts"], "source_example": source_example,
               "limits": ["Static data has unknown per-POI freshness/CRS and unverified zero prices",
                          "Requests/trajectories are synthetic, not real traveler demand or human chat logs",
                          "Transport is estimated and excludes meals/hotels/first-last mile",
                          "Shared POI environment is not an unseen-city test; groups are fewer than tasks",
                          "These are descriptive data statistics, not model performance or causal findings"]}
    output.mkdir(parents=True)
    write_csv(output / "source_profile.csv", raw_profile)
    write_csv(output / "cleaning_decisions.csv", [{k: row.get(k, "") for k in ["source_row", "source_id", "id", "name", "status", "reason"]} for row in snapshot["decisions"]])
    write_csv(output / "poi_profile.csv", [{k: row[k] for k in ["id", "source_id", "name", "source_type", "category", "lat", "lon", "price_cents", "price_status", "open_minute", "close_minute", "stay_minutes", "source_row", "source_updated_at", "coordinate_crs"]} for row in pois])
    write_csv(output / "task_profile.csv", task_rows)
    write_csv(output / "tool_events.csv", tool_events)
    write_csv(output / "token_profile.csv", token_rows)
    write_json(output / "representation.json", representation_example(data, output, train_metadata, {r["task_id"]: r for r in token_rows}))
    write_json(output / "summary.json", summary)
    verify_files(ROOT, input_hashes)
    frozen = json.loads((ROOT / "results/p4_test/test-001/frozen.json").read_text())
    verify_files(ROOT, frozen["source_hashes"])
    write_json(output / "historical_integrity.json", {"all_input_hashes_unchanged": True,
        "original_frozen_python_config_files_unchanged": len(frozen["source_hashes"]),
        "new_eda_modules_are_posthoc_not_part_of_original_inference": True,
        "frozen_test_identity": frozen["identity_sha256"], "training_started": False, "model_inference_started": False,
        "test_oracle_read_by_this_analysis": False, "frozen_test_results_modified": False})
    code = ["source_code/data_pipeline/audit_data.py", "source_code/training/dataset.py", "source_code/data_pipeline/check_sft.py",
            "source_code/data_pipeline/build_snapshot.py", "source_code/data_pipeline/generate_formal.py", "source_code/common.py",
            "source_code/data_pipeline/verify_eda.py", "source_code/visualization/plot_data_eda.py", "requirements-mac.lock", "requirements-analysis.lock"]
    write_json(output / "manifest.json", {"version": VERSION, "inputs": input_hashes,
        "producer_source_hashes": {p: file_sha(ROOT / p) for p in code},
        "artifacts": {p.name: file_sha(p) for p in sorted(output.iterdir()) if p.is_file()},
        "project_commit_before_eda": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "input_files_preserved": True, "network_used": False, "model_weights_loaded": False, "training_started": False})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results/data_eda/eda-001")
    args = parser.parse_args()
    result = collect(args.output)
    print(compact({"version": result["version"], "cleaning": result["cleaning"], "native_sft_rows": result["native_sft_rows"], "tool_events": result["tools"]["events"]}))


if __name__ == "__main__":
    main()
