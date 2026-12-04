"""Check the complete EDA hash chain and exported table denominators, read-only."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from source_code.common import ROOT, compact, file_sha
from source_code.data_pipeline.audit_data import verify_files


def verify(directory):
    directory = Path(directory)
    def load(name):
        return json.loads((directory / name).read_text())
    def table(name):
        with (directory / name).open() as stream:
            return list(csv.DictReader(stream))
    manifest, figures, summary = load("manifest.json"), load("figure_manifest.json"), load("summary.json")
    verify_files(ROOT, manifest["inputs"])
    verify_files(ROOT, manifest["producer_source_hashes"])
    verify_files(directory, manifest["artifacts"])
    verify_files(directory, figures["inputs"])
    verify_files(directory, figures["figures"])
    assert file_sha(ROOT / "source_code/visualization/plot_data_eda.py") == figures["renderer_sha256"]
    assert file_sha(ROOT / "requirements-analysis.lock") == figures["analysis_lock_sha256"]
    frozen = json.loads((ROOT / "results/p4_test/test-001/frozen.json").read_text())
    verify_files(ROOT, frozen["source_hashes"])
    expected_rows = {"source_profile.csv": 335, "cleaning_decisions.csv": 335, "poi_profile.csv": 100,
        "task_profile.csv": 2400, "token_profile.csv": 2200, "tool_events.csv": 8690, "sample_token_mask.csv": 3072}
    for name, expected in expected_rows.items():
        assert len(table(name)) == expected, name
    tasks = table("task_profile.csv")
    assert dict(Counter(r["split"] for r in tasks)) == {"train":2000,"val":200,"test":200}
    events = table("tool_events.csv")
    assert dict(Counter(r["response_code"] for r in events)) == summary["tools"]["response_counts"]
    assert all(r["split"] != "test" and r["producer"] == "offline_expert_not_model" for r in events)
    token_mask, representation = table("sample_token_mask.csv"), load("representation.json")
    for i, row in enumerate(token_mask):
        assert int(row["position"]) == i
        assert (row["supervised"] == "True") == (int(row["label"]) != -100)
        if row["supervised"] == "True":
            assert row["role"] == "assistant" and row["label"] == row["token_id"]
        assert (row["padding"] == "True") == (i >= representation["text_tokens"])
    assert sum(r["supervised"] == "True" for r in token_mask) == representation["supervised_tokens"]
    assert len(figures["figures"]) == 14 and len(figures["titles"]) == 7
    assert not manifest["training_started"] and not manifest["model_weights_loaded"]
    return {"status":"PASS","tables":expected_rows,"figure_files":14,"figure_sets":7,
        "original_frozen_source_files_unchanged":len(frozen["source_hashes"]),
        "input_files_unchanged":len(manifest["inputs"]),"test_expert_sft_rows":0,
        "training_started":False,"model_inference_started":False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory",type=Path,required=True)
    args = parser.parse_args()
    print(compact(verify(args.directory)))


if __name__ == "__main__":
    main()
