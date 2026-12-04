"""Fetch the existing hashed Linux lock for offline installation; never trains.

Works around slow/stalled pip network streaming. Optional CUDA reuse copies only
matching distributions after verifying every available SHA256 RECORD entry; the
base environment is never modified. All downloaded wheel SHA256s must be in the
existing lock, independently of index metadata. No credentials are requested.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sysconfig
import time
from urllib.request import Request, urlopen

from pip._vendor.packaging.tags import sys_tags
from pip._vendor.packaging.utils import parse_wheel_filename


def sha256(path):
    with Path(path).open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def pins_from_lock(path):
    joined = re.sub(r"\\\n\s*", " ", Path(path).read_text())
    result = {}
    for line in joined.splitlines():
        match = re.match(r"^([\w.-]+)==([^\s;]+)", line)
        if match:
            hashes = set(re.findall(r"--hash=sha256:([0-9a-f]{64})", line))
            if not hashes:
                raise ValueError("Every pinned dependency needs SHA256 hashes")
            result[match[1].lower().replace("_", "-")] = (match[2], hashes)
    return result


def reuse_cuda(pins, base_site):
    destination = Path(sysconfig.get_paths()["purelib"])
    copied = []
    for distribution in metadata.distributions(path=[str(base_site)]):
        name = distribution.metadata["Name"].lower().replace("_", "-")
        if not name.startswith("nvidia-") or name not in pins or distribution.version != pins[name][0]:
            continue
        checked, total = 0, 0
        for record in distribution.files or []:
            relative = Path(str(record))
            if relative.is_absolute() or ".." in relative.parts or "__pycache__" in relative.parts:
                continue
            source, target = Path(base_site) / relative, destination / relative
            if not source.is_file():
                raise ValueError(f"Missing base CUDA file: {relative}")
            if record.hash:
                if record.hash.mode != "sha256":
                    raise ValueError("Unexpected base RECORD algorithm")
                expected = base64.urlsafe_b64encode(bytes.fromhex(sha256(source))).decode().rstrip("=")
                if expected != record.hash.value:
                    raise ValueError(f"Base CUDA RECORD mismatch: {relative}")
                checked += 1
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            total += source.stat().st_size
        copied.append({"name": name, "version": distribution.version, "record_sha256_files_checked": checked, "bytes_copied": total})
        print(json.dumps({"event": "reused_matching_cuda", **copied[-1]}), flush=True)
    return copied


def read_json(url):
    with urlopen(Request(url, headers={"User-Agent": "Python-urllib/3.12"}), timeout=25) as response:
        return json.load(response)


def download(name, pin, wheelhouse, tags):
    version, allowed = pin
    info = read_json(f"https://pypi.org/pypi/{name}/{version}/json")
    options = []
    for file in info["urls"]:
        if not file["filename"].endswith(".whl") or file["digests"]["sha256"] not in allowed:
            continue
        _, _, _, supported = parse_wheel_filename(file["filename"])
        ranks = [tags[tag] for tag in supported if tag in tags]
        if ranks:
            options.append((min(ranks), file["filename"], file))
    if not options:
        raise ValueError(f"No locked compatible wheel: {name}=={version}")
    item = min(options)[2]
    target = wheelhouse / item["filename"]
    expected = item["digests"]["sha256"]
    if target.exists() and target.stat().st_size == item["size"] and sha256(target) == expected:
        return {"name": name, "version": version, "filename": target.name, "bytes": item["size"], "sha256": expected, "cached": True}
    urls = [item["url"].replace("https://files.pythonhosted.org/", "https://pypi.tuna.tsinghua.edu.cn/"), item["url"]]
    errors = []
    for url in urls:
        partial = target.with_suffix(target.suffix + ".partial")
        try:
            started = time.monotonic()
            with urlopen(Request(url, headers={"User-Agent": "Python-urllib/3.12"}), timeout=30) as response, partial.open("wb") as output:
                while block := response.read(1024 * 1024):
                    output.write(block)
            if partial.stat().st_size != item["size"] or sha256(partial) != expected:
                raise ValueError("Downloaded wheel differs from the pinned hash/size")
            os.replace(partial, target)
            result = {"name": name, "version": version, "filename": target.name, "bytes": item["size"], "sha256": expected,
                      "seconds": round(time.monotonic() - started, 3), "download_url": url}
            print(json.dumps({"event": "wheel_verified", **result}), flush=True)
            return result
        except Exception as error:
            errors.append(type(error).__name__ + ": " + str(error)[:160])
            if partial.exists():
                partial.unlink()
    raise RuntimeError(f"Cannot download {name}: {errors}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--wheelhouse", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--base-site-packages", type=Path)
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("Only run this downloader on the authorized Linux x86_64 target")
    args.wheelhouse.mkdir(parents=True, exist_ok=True)
    pins = pins_from_lock(args.lock)
    copied = reuse_cuda(pins, args.base_site_packages) if args.base_site_packages else []
    installed = {d.metadata["Name"].lower().replace("_", "-"): d.version for d in metadata.distributions() if d.metadata["Name"]}
    pending = {name: value for name, value in pins.items() if installed.get(name) != value[0]}
    tags = {tag: index for index, tag in enumerate(sys_tags())}
    wheels = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(download, name, value, args.wheelhouse, tags) for name, value in pending.items()]
        for future in as_completed(futures):
            wheels.append(future.result())
    receipt = {"lock_sha256": sha256(args.lock), "reused_identical_version_cuda": copied, "downloaded_wheels": sorted(wheels, key=lambda x: x["name"]),
               "all_downloads_checked_against_original_lock": True, "training_started": False}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"status": "PASS", "downloaded_wheels": len(wheels), "reused_cuda_packages": len(copied)}), flush=True)


if __name__ == "__main__":
    main()
