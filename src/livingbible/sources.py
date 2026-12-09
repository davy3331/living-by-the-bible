"""Source lock validation and checksum-verified downloads."""

from datetime import date
import hashlib
import json
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlsplit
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


REFERENCE_ROLE = "translation reference (not Scripture, not shown to users)"


def gated_translation_references(lock: dict) -> dict:
    """Return editions with verified license evidence and a complete file pin."""
    editions = lock.get("translation_references", {})
    if not isinstance(editions, dict):
        raise ValueError("Expected a translation_references object in the source lock.")
    gated = {}
    for edition_id, entry in editions.items():
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", edition_id) or not isinstance(entry, dict):
            raise ValueError(f"Invalid translation reference entry {edition_id!r}.")
        if entry.get("status") == "unverified":
            continue
        fields = ("publisher", "url", "download_date", "sha256", "license", "license_url", "attribution")
        if (entry.get("status") != "verified" or entry.get("role") != REFERENCE_ROLE
                or any(not isinstance(entry.get(field), str) or not entry[field].strip() for field in fields)
                or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
                or any(urlsplit(entry[field]).scheme != "https" or not urlsplit(entry[field]).hostname
                       for field in ("url", "license_url"))
                or not urlsplit(entry["url"]).path.endswith(".zip")
                or (edition_id == "eng-web-c" and not entry.get("trademark"))):
            raise ValueError(f"Incomplete license or file pin for translation reference {edition_id}.")
        if date.fromisoformat(entry["download_date"]).isoformat() != entry["download_date"]:
            raise ValueError(f"Invalid download date for translation reference {edition_id}.")
        gated[edition_id] = entry
    return gated


def translation_reference_path(root: Path, edition_id: str) -> Path:
    return root / "data" / "raw" / "translation-references" / f"{edition_id}.zip"


def _fetch_file(target, url, expected, description):
    if not target.is_file() or sha256_file(target) != expected:
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, delete_on_close=False) as temp:
            with urlopen(url, timeout=60) as response:
                shutil.copyfileobj(response, temp)
            temp.close()
            if sha256_file(Path(temp.name)) != expected:
                raise ValueError(f"SHA-256 mismatch for {description}.")
            Path(temp.name).replace(target)
    return target


def fetch(root: Path, *, translation_references=False) -> list[Path]:
    lock = load_lock(root)
    if translation_references:
        return [
            _fetch_file(translation_reference_path(root, edition_id), entry["url"],
                        entry["sha256"], edition_id)
            for edition_id, entry in gated_translation_references(lock).items()
        ]
    return [
        _fetch_file(root / "data" / "raw" / source_id / entry["path"], source_url(source, entry),
                    entry["sha256"], f"{source_id} {entry['path']}")
        for source_id, source in lock["sources"].items()
        for entry in source["files"]
    ]
