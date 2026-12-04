"""Download only the P0 audit assets at the revisions captured in public metadata.

No authentication, training, paid service, or model publication is performed.
LFS files are verified against upstream SHA256 and size; plain files are hashed.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
META = ROOT / "results/p0/hf_metadata"


def metadata(repo):
    return json.loads((META / (repo.replace("/", "__") + ".json")).read_text())["metadata"]


def download(job):
    repo, kind, filename, target = job
    meta = metadata(repo)
    entry = next(s for s in meta["siblings"] if s["rfilename"] == filename)
    expected = (entry.get("lfs") or {}).get("sha256")
    dest = ROOT / target
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/{'datasets/' if kind == 'datasets' else ''}{repo}/resolve/{meta['sha']}/{filename}"
    if not dest.exists():
        partial = dest.with_suffix(dest.suffix + ".partial")
        request = Request(url, headers={"User-Agent": "MiniMind-Travel-P0-audit"})
        with urlopen(request, timeout=60) as response, partial.open("wb") as f:
            while chunk := response.read(1024 * 1024):
                f.write(chunk)
        # A partial or mismatched download never becomes the official checkpoint.
        size = partial.stat().st_size
        with partial.open("rb") as f:
            sha = hashlib.file_digest(f, "sha256").hexdigest()
        if size != entry["size"] or (expected and sha != expected):
            raise ValueError(f"Integrity check failed: {filename}, {size}, {sha}")
        partial.replace(dest)
    with dest.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    if dest.stat().st_size != entry["size"] or (expected and sha != expected):
        raise ValueError(f"Existing file failed integrity check: {target}")
    print(f"verified {target} ({dest.stat().st_size} bytes)", flush=True)
    return {"repo": repo, "revision": meta["sha"], "source_file": filename,
            "local_path": target, "bytes": dest.stat().st_size,
            "sha256": sha, "upstream_lfs_sha256": expected, "url": url}


def main():
    jobs = [
        ("jingyaogong/minimind-3-pytorch", "models", "full_sft_768.pth", "models/official/minimind3/full_sft_768.pth"),
        ("jingyaogong/minimind-3", "models", "tokenizer.json", "source_code/vendor/minimind/model/tokenizer.json"),
        ("jingyaogong/minimind-3", "models", "config.json", "models/official/hf_reference/config.json"),
        ("jingyaogong/minimind-3", "models", "tokenizer_config.json", "models/official/hf_reference/tokenizer_config.json"),
        ("jingyaogong/minimind-3", "models", "chat_template.jinja", "models/official/hf_reference/chat_template.jinja"),
        ("LAMDA-NeSy/ChinaTravel-Sandbox", "datasets", "raw/ChinaTravel_sandbox_zh.zip", "data/raw/chinatravel/ChinaTravel_sandbox_zh.zip"),
        ("LAMDA-NeSy/ChinaTravel-Sandbox", "datasets", "release_manifest.json", "data/raw/chinatravel/release_manifest.json"),
        ("LAMDA-NeSy/ChinaTravel-Sandbox", "datasets", "manifests/SHA256SUMS.zh", "data/raw/chinatravel/SHA256SUMS.zh"),
    ]
    for repo, prefix in [
        ("LAMDA-NeSy/ChinaTravel", "data/raw/chinatravel/queries"),
        ("xxwu/Agent-STAR-TravelDataset", "data/raw/agentstar/queries"),
        ("xxwu/Agent-STAR-TravelDatabase", "data/raw/agentstar/database"),
    ]:
        for entry in metadata(repo)["siblings"]:
            name = entry["rfilename"]
            # Audit heterogeneous queries and small DB tables. Skip the 305 MB flight table.
            if name.endswith((".csv", ".jsonl")) and entry["size"] < 20_000_000:
                jobs.append((repo, "datasets", name, f"{prefix}/{name}"))
    with ThreadPoolExecutor(max_workers=6) as pool:
        records = list(pool.map(download, jobs))
    output = ROOT / "results/p0/download_manifest.json"
    if output.exists() and json.loads(output.read_text()) != records:
        raise FileExistsError("Preserve the original download manifest; use a new audit directory")
    output.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
