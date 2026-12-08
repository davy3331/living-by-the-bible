"""Run the full test suite and fail if any test was skipped."""

from hashlib import sha256
from pathlib import Path
import platform
import sqlite3
import subprocess
import unittest


def main():
    root = Path(__file__).resolve().parents[1]
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True,
                                         stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = "unknown (not a git checkout)"
    lock_hash = sha256((root / "sources.lock.json").read_bytes()).hexdigest()
    print(f"Git commit: {commit}", flush=True)
    print(f"sources.lock.json SHA-256: {lock_hash}", flush=True)
    print(f"Python version: {platform.python_version()}", flush=True)
    print(f"SQLite version: {sqlite3.sqlite_version}", flush=True)

    suite = unittest.defaultTestLoader.discover(str(root / "tests"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.skipped:
        print(f"Strict test run failed because {len(result.skipped)} tests were skipped.", flush=True)
    return int(not result.wasSuccessful() or bool(result.skipped))


if __name__ == "__main__":
    raise SystemExit(main())
