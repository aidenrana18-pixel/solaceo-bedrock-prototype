"""Attach source identity to offline evaluations, including uncommitted inputs."""

import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def revision():
    def git(*args):
        return (
            subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT)
            .decode()
            .strip()
        )

    digest = hashlib.sha256()
    paths = [
        "app",
        "scripts",
        "datasets",
        "frontend/hazel",
        "tests",
        "pyproject.toml",
        "requirements*.txt",
    ]
    files = git(
        "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", *paths
    )
    for name in sorted(set(files.split("\0")) - {""}):
        path = ROOT / name
        if path.is_file():
            digest.update(
                name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest()
            )
    return {
        "commit": git("rev-parse", "HEAD"),
        "source": digest.hexdigest(),
        "dirty": bool(git("status", "--porcelain", "--", *paths)),
    }


def finish(initial):
    return {**initial, "stable": initial == revision()}


def current(report, build):
    return report.get("build") == {**build, "stable": True}
