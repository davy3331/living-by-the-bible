"""Source lock validation and checksum-verified downloads."""

import hashlib
import json
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile
from urllib.parse import quote
from urllib.request import urlopen


def load_lock(root: Path) -> dict:
    lock = json.loads((root / "sources.lock.json").read_text(encoding="utf-8"))
    if not isinstance(lock, dict) or lock.get("schema_version") != 1:
        raise ValueError("Unsupported source lock version.")
    sources = lock.get("sources")
    if not isinstance(sources, dict) or not sources:
        raise ValueError("The source lock has no sources.")
    for source_id, source in sources.items():
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", source_id):
            raise ValueError(f"Invalid source ID {source_id!r}.")
        if not isinstance(source, dict):
            raise ValueError(f"Invalid source entry for {source_id}.")
        if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", str(source.get("repository"))):
            raise ValueError(f"Invalid repository for {source_id}.")
        if not re.fullmatch(r"[0-9a-f]{40}", str(source.get("revision"))):
            raise ValueError(f"Invalid commit SHA for {source_id}.")
        files = source.get("files")
        if not isinstance(files, list) or not files:
            raise ValueError(f"No files are pinned for {source_id}.")
        seen = set()
        for entry in files:
            if not isinstance(entry, dict):
                raise ValueError(f"Invalid file entry for {source_id}.")
            path = entry.get("path")
            if (not isinstance(path, str) or "\\" in path or "\0" in path
                    or any(part in ("", ".", "..") for part in path.split("/"))):
                raise ValueError(f"Unsafe file path for {source_id} {path!r}.")
            if path in seen:
                raise ValueError(f"Duplicate file path for {source_id} {path!r}.")
            seen.add(path)
            if not re.fullmatch(r"[0-9a-f]{64}", str(entry.get("sha256"))):
                raise ValueError(f"Invalid SHA-256 for {source_id} {path!r}.")
    return lock


def sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_url(source: dict, entry: dict) -> str:
    repository = source["repository"].removeprefix("https://github.com/")
    return f"https://raw.githubusercontent.com/{repository}/{source['revision']}/{quote(entry['path'])}"


def fetch(root: Path) -> list[Path]:
    lock = load_lock(root)
    verified = []
    for source_id, source in lock["sources"].items():
        for entry in source["files"]:
            target = root / "data" / "raw" / source_id / entry["path"]
            expected = entry["sha256"]
            if not target.is_file() or sha256_file(target) != expected:
                target.parent.mkdir(parents=True, exist_ok=True)
                with NamedTemporaryFile(dir=target.parent, delete_on_close=False) as temp:
                    with urlopen(source_url(source, entry), timeout=60) as response:
                        shutil.copyfileobj(response, temp)
                    temp.close()
                    if sha256_file(Path(temp.name)) != expected:
                        raise ValueError(f"SHA-256 mismatch for {source_id} {entry['path']}.")
                    Path(temp.name).replace(target)
            verified.append(target)
    return verified
