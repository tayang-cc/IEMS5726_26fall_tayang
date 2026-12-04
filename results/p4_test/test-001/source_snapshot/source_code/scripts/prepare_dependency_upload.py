"""Fetch originally locked Linux wheels using verified HTTP byte ranges.

Uses the target's actual compatibility tags and original lock hashes. Can run on
the target host; Linux packages are never installed/imported on Mac. Parts stay temporary
until the complete wheel passes its original SHA256 and size checks.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import time
from urllib.request import Request, urlopen

from packaging.tags import parse_tag
from packaging.utils import parse_wheel_filename


def checksum(path):
    with Path(path).open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def select_wheel(name, item, rank):
    for attempt in range(3):
        try:
            with urlopen(f"https://pypi.org/pypi/{name}/{item['version']}/json", timeout=60) as response:
                metadata = json.load(response)
            break
        except Exception:
            if attempt == 2:
                raise
    choices = []
    for file in metadata["urls"]:
        if not file["filename"].endswith(".whl") or file["digests"]["sha256"] not in item["allowed_sha256"]:
            continue
        _, _, _, tags = parse_wheel_filename(file["filename"])
        supported = [rank[t] for t in tags if t in rank]
        if supported:
            choices.append((min(supported), file["filename"], file))
    if not choices:
        raise ValueError(f"No originally locked target wheel for {name}")
    result = min(choices)[2]
    return {"name": name, "version": item["version"], "filename": result["filename"], "url": result["url"],
            "bytes": result["size"], "sha256": result["digests"]["sha256"]}


def fetch_part(spec, start, end, target):
    length = end - start + 1
    if target.exists() and target.stat().st_size == length:
        return length
    partial = target.with_name(target.name + ".partial")
    attempts = spec.get("network_attempts", 3)
    for attempt in range(attempts):
        try:
            urls = spec.get("download_urls", [spec["url"]])
            request = Request(urls[attempt % len(urls)], headers={"Range": f"bytes={start}-{end}"})
            with urlopen(request, timeout=spec.get("network_timeout", 30)) as response, partial.open("wb") as output:
                whole_file = response.status == 200 and start == 0 and end + 1 == spec["bytes"]
                valid_range = response.status == 206 and response.headers.get("Content-Range", "").split("/")[0] == f"bytes {start}-{end}"
                if not whole_file and not valid_range:
                    raise ValueError("Server did not honor the requested byte range")
                while block := response.read(65536):
                    output.write(block)
            if partial.stat().st_size != length:
                raise ValueError("Incomplete byte range")
            partial.replace(target)
            return length
        except Exception as error:
            print(json.dumps({"event": "range_retry", "package": spec["name"], "start": start,
                              "attempt": attempt + 1, "error_type": type(error).__name__, "detail": str(error)[:140]}), flush=True)
            if partial.exists():
                partial.unlink()
            if attempt == attempts - 1:
                raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mirror-base", help="Optional public PyPI mirror; original lock SHA256 still mandatory")
    parser.add_argument("--resolved-manifest", type=Path, help="Reuse previously verified PyPI metadata; avoids slow target metadata requests")
    parser.add_argument("--workers", type=int, choices=range(1, 33), default=16)
    parser.add_argument("--attempts", type=int, choices=range(1, 21), default=3)
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--mirror-only", action="store_true", help="Use only the explicitly chosen public mirror")
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    if checksum(args.lock) != plan["lock_sha256"]:
        raise ValueError("Target and local dependency locks differ")
    rank = {}
    for index, encoded in enumerate(plan["target_tags"]):
        for tag in parse_tag(encoded):
            rank.setdefault(tag, index)
    args.output.mkdir(parents=True, exist_ok=True)
    parts = args.output / ".parts"
    parts.mkdir(exist_ok=True)
    if args.resolved_manifest:
        resolved = json.loads(args.resolved_manifest.read_text())
        if resolved["lock_sha256"] != plan["lock_sha256"]:
            raise ValueError("Resolved metadata belongs to a different lock")
        specs = resolved["wheels"]
        if {s["name"] for s in specs} != set(plan["missing"]):
            raise ValueError("Resolved package set changed")
        for spec in specs:
            pinned = plan["missing"][spec["name"]]
            _, _, _, supported = parse_wheel_filename(spec["filename"])
            if (spec["version"] != pinned["version"] or spec["sha256"] not in pinned["allowed_sha256"]
                    or not any(t in rank for t in supported)
                    or not spec["url"].startswith("https://files.pythonhosted.org/packages/")):
                raise ValueError("Resolved metadata differs from original target/lock")
    else:
        with ThreadPoolExecutor(max_workers=6) as pool:
            specs = list(pool.map(lambda value: select_wheel(value[0], value[1], rank), plan["missing"].items()))
    if args.mirror_base:
        for spec in specs:
            suffix = spec["url"].removeprefix("https://files.pythonhosted.org/")
            spec["download_urls"] = [args.mirror_base.rstrip("/") + "/" + suffix,
                                     "https://pypi.tuna.tsinghua.edu.cn/" + suffix, spec["url"]]
            if args.mirror_only:
                spec["download_urls"] = spec["download_urls"][:1]
    for spec in specs:
        spec["network_timeout"], spec["network_attempts"] = args.timeout, args.attempts
    (args.output / "download_manifest.json").write_text(json.dumps({"lock_sha256": plan["lock_sha256"], "wheels": specs}, indent=2) + "\n")
    jobs = []
    started, received, last_report = time.monotonic(), 0, 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for spec in specs:
            target = args.output / spec["filename"]
            if target.exists() and target.stat().st_size == spec["bytes"] and checksum(target) == spec["sha256"]:
                continue
            for start in range(0, spec["bytes"], 8 * 1024**2):
                end = min(spec["bytes"] - 1, start + 8 * 1024**2 - 1)
                part = parts / f"{spec['filename']}.{start:012d}"
                jobs.append(pool.submit(fetch_part, spec, start, end, part))
        for future in as_completed(jobs):
            received += future.result()
            now = time.monotonic()
            if now - last_report >= 5:
                print(json.dumps({"event": "download_progress", "completed_range_bytes": received, "seconds": round(now - started, 1)}), flush=True)
                last_report = now
    for spec in specs:
        target = args.output / spec["filename"]
        if not target.exists() or target.stat().st_size != spec["bytes"] or checksum(target) != spec["sha256"]:
            assembled = target.with_suffix(".assembling")
            with assembled.open("wb") as output:
                for start in range(0, spec["bytes"], 8 * 1024**2):
                    with (parts / f"{spec['filename']}.{start:012d}").open("rb") as source:
                        while block := source.read(1024**2):
                            output.write(block)
            if assembled.stat().st_size != spec["bytes"] or checksum(assembled) != spec["sha256"]:
                raise ValueError(f"Whole-wheel hash mismatch: {spec['name']}; keep it uninstalled")
            assembled.replace(target)
        if target.stat().st_size != spec["bytes"] or checksum(target) != spec["sha256"]:
            raise ValueError(f"Wheel verification failed: {target.name}")
    receipt = {"status": "PASS", "files": len(specs), "bytes": sum(s["bytes"] for s in specs),
               "original_lock_sha256": plan["lock_sha256"], "all_wheel_hashes_verified": True,
               "linux_packages_installed_on_Mac": False, "training_started": False}
    (args.output / "ready.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()
