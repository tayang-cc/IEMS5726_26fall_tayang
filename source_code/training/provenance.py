"""Project Git provenance, also preserved when a transfer has no .git directory."""
import json
import subprocess

from source_code.common import ROOT


def project_git():
    transfer = ROOT / "transfer_manifest.json"
    if transfer.is_file():
        return json.loads(transfer.read_text())["project_git"]
    # Never discover an unrelated parent repository after extracting the bundle.
    if not (ROOT / ".git").exists():
        return {"head_commit": None, "branch": None, "dirty": None, "source": "no project Git metadata; use exact file hashes"}
    def git(*args):
        result = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=10)
        return result.stdout.strip() if result.returncode == 0 else None
    head = git("rev-parse", "--verify", "HEAD")
    changes = git("status", "--porcelain", "--untracked-files=normal")
    return {"head_commit": head, "branch": git("branch", "--show-current"),
            "dirty": changes != "" if changes is not None else None,
            "source": "project checkout; exact packaged files additionally hashed"}
