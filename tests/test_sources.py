import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SRC = str(Path(__file__).resolve().parents[1] / "src")
sys.path.insert(0, SRC)


class FetchTests(unittest.TestCase):
    def setUp(self):
        from livingbible.sources import fetch

        self.fetch = fetch
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.payload = b"Checksum test data."
        self.revision = "a" * 40
        self.file = {
            "path": "data/file name.txt",
            "sha256": hashlib.sha256(self.payload).hexdigest(),
            "kind": "text",
        }
        self.lock = {
            "schema_version": 1,
            "sources": {
                "example": {
                    "repository": "https://github.com/example/corpus",
                    "revision": self.revision,
                    "files": [self.file],
                }
            },
        }
        self.target = self.root / "data/raw/example" / self.file["path"]

    def write_lock(self):
        (self.root / "sources.lock.json").write_text(json.dumps(self.lock))

    def test_fetch_uses_pinned_url_and_verified_cache(self):
        self.write_lock()
        with patch("livingbible.sources.urlopen", return_value=io.BytesIO(self.payload)) as download:
            result = self.fetch(self.root)
        download.assert_called_once_with(
            f"https://raw.githubusercontent.com/example/corpus/{self.revision}/data/file%20name.txt",
            timeout=60,
        )
        self.assertEqual(result, [self.target])
        self.assertEqual(self.target.read_bytes(), self.payload)
        with patch("livingbible.sources.urlopen", side_effect=AssertionError("Network used")):
            self.assertEqual(self.fetch(self.root), [self.target])

    def test_checksum_mismatch_does_not_publish_download(self):
        self.write_lock()
        with patch("livingbible.sources.urlopen", return_value=io.BytesIO(b"wrong bytes")):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                self.fetch(self.root)
        self.assertFalse(self.target.exists())
        self.assertEqual(list(self.target.parent.iterdir()), [])

    def test_fetch_replaces_corrupt_cache_with_verified_download(self):
        self.write_lock()
        self.target.parent.mkdir(parents=True)
        self.target.write_bytes(b"wrong bytes")
        with patch("livingbible.sources.urlopen", return_value=io.BytesIO(self.payload)):
            self.fetch(self.root)
        self.assertEqual(self.target.read_bytes(), self.payload)

    def test_fetch_validates_entire_lock_before_network_access(self):
        self.lock["sources"]["example"]["files"].append({
            **self.file, "path": "../outside",
        })
        self.write_lock()
        with patch("livingbible.sources.urlopen", side_effect=AssertionError("Network used")):
            with self.assertRaisesRegex(ValueError, "Unsafe file path"):
                self.fetch(self.root)

    def test_cli_reports_invalid_lock(self):
        self.file["sha256"] = "invalid"
        self.write_lock()
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (SRC, env.get("PYTHONPATH"))))
        result = subprocess.run(
            [sys.executable, "-m", "livingbible", "fetch", "--project-root", str(self.root)],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Invalid SHA-256", result.stderr)
