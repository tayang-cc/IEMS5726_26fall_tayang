"""Collect public upstream metadata only; does not download weights or train.

Run once for discovery. Preserve the resulting revisions in sources.lock.json.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.request import Request, urlopen

SOURCES = [
    ("models", "jingyaogong/minimind-3-pytorch"),
    ("models", "jingyaogong/minimind-3"),
    ("datasets", "jingyaogong/minimind_dataset"),
    ("datasets", "LAMDA-NeSy/ChinaTravel"),
    ("datasets", "LAMDA-NeSy/ChinaTravel-Sandbox"),
    ("datasets", "xxwu/Agent-STAR-TravelDataset"),
    ("datasets", "xxwu/Agent-STAR-TravelDatabase"),
]


def collect(source, output):
    kind, repo = source
    url = f"https://huggingface.co/api/{kind}/{repo}?blobs=true"
    dest = output / (repo.replace("/", "__") + ".json")
    if dest.exists():
        raise FileExistsError(f"Preserve existing audit evidence: {dest}")
    with urlopen(Request(url, headers={"User-Agent": "MiniMind-Travel-P0-audit"}), timeout=60) as response:
        metadata = json.load(response)
    record = {
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "api_url": url,
        "metadata": metadata,
    }
    dest.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    return {
        "repo": repo, "revision": metadata["sha"],
        "license": metadata.get("cardData", {}).get("license"),
        "private": metadata.get("private"), "gated": metadata.get("gated"),
        "files": [{k: s.get(k) for k in ("rfilename", "size", "lfs")} for s in metadata.get("siblings", [])],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/p0/hf_metadata"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=7) as executor:
        for result in executor.map(lambda s: collect(s, args.output), SOURCES):
            print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
