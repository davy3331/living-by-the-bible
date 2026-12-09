import builtins
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import runpy
import shutil
import socket
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from livingbible.cli import NetworkBlocked, main, no_network
from livingbible.db import import_corpus
from livingbible.providers import AnthropicProvider


CASE = "My employer asks me to work overtime. Should I agree?"


def run_cli(*args, stdin="", root=ROOT):
    out, err = StringIO(), StringIO()
    if root is not None:
        args = (*args, "--project-root", str(root))
    with patch("sys.stdin", StringIO(stdin)), redirect_stdout(out), redirect_stderr(err):
        try:
            code = main(args)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class AskToolingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workspace = tempfile.TemporaryDirectory()
        cls.addClassCleanup(workspace.cleanup)
        cls.directory = Path(workspace.name)
        cls.database = cls.directory / "fixtures.sqlite"
        import_corpus(ROOT, cls.database, fixtures=True)

    def ask(self, *args, stdin=""):
        return run_cli("ask", "--db", str(self.database), *args, stdin=stdin)

    def test_positional_file_and_standard_input_have_the_same_result(self):
        path = self.directory / "case.txt"
        path.write_text(CASE, encoding="utf-8")
        code, out, err = self.ask("--json", stdin=CASE)
        self.assertEqual(code, 0, err)
        expected = json.loads(out)
        self.assertTrue(expected["analysis_shown"])
        for options in ([CASE], ["--file", str(path)]):
            with self.subTest(options=options):
                code, out, err = self.ask("--json", *options, stdin="Different case")
                self.assertEqual(code, 0, err)
                self.assertEqual(json.loads(out), expected)

    def test_positional_text_and_file_conflict(self):
        code, out, err = self.ask(CASE, "--file", str(self.directory / "missing.txt"))
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("positional case text", err)
        self.assertIn("--file", err)

    def test_anthropic_preview_matches_sdk_request_and_saves_offline_audit(self):
        history = self.directory / "history.sqlite"
        connect = Mock(side_effect=NetworkBlocked)
        sdk_import = Mock(side_effect=ModuleNotFoundError("anthropic"))
        original_import = builtins.__import__

        def watch_import(name, *args, **kwargs):
            if name == "anthropic" or name.startswith("anthropic."):
                return sdk_import(name)
            return original_import(name, *args, **kwargs)

        @contextmanager
        def watch_connections():
            with (patch.object(socket.socket, "connect", connect),
                  patch.object(socket.socket, "connect_ex", connect),
                  patch.object(socket, "create_connection", connect)):
                yield

        @contextmanager
        def watch_offline_connections():
            with no_network(), watch_connections():
                yield

        with (patch("builtins.__import__", watch_import), watch_connections(),
              patch("livingbible.cli.no_network", watch_offline_connections)):
            code, out, err = self.ask("--show-external-payload", "--provider", "anthropic", "--model", "test-model",
                                      "--save", "--history", str(history), stdin=CASE)
        connect.assert_not_called()
        sdk_import.assert_not_called()
        self.assertEqual(code, 0, err)
        self.assertIn("Nothing was sent.", err)

        _, offline, _ = self.ask("--json", stdin=CASE)
        create = Mock(return_value=SimpleNamespace(stop_reason="refusal"))
        sdk = SimpleNamespace(Anthropic=lambda: SimpleNamespace(beta=SimpleNamespace(
            messages=SimpleNamespace(create=create))))
        with patch.dict(sys.modules, {"anthropic": sdk}):
            AnthropicProvider("test-model").summarize(CASE, json.loads(offline))
        create.assert_called_once()
        self.assertEqual(json.loads(out), create.call_args.kwargs)

        code, saved, err = run_cli("history", "show", "1", "--history", str(history), root=None)
        self.assertEqual(code, 0, err)
        session = json.loads(saved)
        self.assertFalse(session["result"]["audit"]["network_used"])
        code, listed, err = run_cli("history", "list", "--history", str(history), root=None)
        self.assertEqual(code, 0, err)
        self.assertIn("external_sent=False", listed)

    def test_offline_preview_reports_that_offline_sends_nothing(self):
        code, _, err = self.ask("--show-external-payload", "--provider", "offline", stdin=CASE)
        self.assertEqual(code, 0, err)
        self.assertIn("The offline provider sends nothing.", err)

    def test_preview_does_not_send_even_when_external_use_is_allowed(self):
        with patch.object(AnthropicProvider, "summarize") as summarize:
            code, out, err = self.ask("--show-external-payload", "--provider", "anthropic",
                                      "--allow-external", stdin=CASE)
        summarize.assert_not_called()
        self.assertEqual(code, 0, err)
        self.assertIn("messages", json.loads(out))
        self.assertIn("Nothing was sent.", err)

    def test_urgent_preview_shows_only_the_safety_response(self):
        urgent = "My partner is punching me right now."
        options = ["ask", "--db", str(self.directory / "missing.sqlite"), "--json"]
        expected = run_cli(*options, stdin=urgent)
        for safety_override in ([], ["--i-am-safe"]):
            with self.subTest(safety_override=safety_override):
                actual = run_cli(*options, "--show-external-payload", "--provider", "anthropic",
                                 "--allow-external", *safety_override, stdin=urgent)
                self.assertEqual(actual, expected)
                self.assertEqual(actual[0], 0)
                self.assertFalse(json.loads(actual[1])["analysis_shown"])


class CheckDataTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def copy_curated_data(self):
        shutil.copytree(ROOT / "data" / "curated", self.root / "data" / "curated")
        shutil.copytree(ROOT / "data" / "canon", self.root / "data" / "canon")
        # Translation records name reference archives by the hashes in the lock file.
        shutil.copy2(ROOT / "sources.lock.json", self.root / "sources.lock.json")
        return self.root / "data" / "curated"

    def test_real_data_passes_without_corpus(self):
        code, out, err = run_cli("check-data", "--db", str(self.root / "missing.sqlite"))
        self.assertEqual(code, 0, out + err)
        self.assertIn("Corpus not available: passage resolution was not checked.", out)

    def test_reports_broken_doctrine_link_and_unknown_book_together(self):
        path = self.copy_curated_data() / "topics.json"
        topics = json.loads(path.read_text(encoding="utf-8"))
        topics[0]["doctrine"][0] = ["CCC", 999999]
        topics[0]["primary_passages"][0] = "Unknown Book 2:3"
        path.write_text(json.dumps(topics), encoding="utf-8")
        code, out, err = run_cli("check-data", root=self.root)
        self.assertEqual(code, 1, out + err)
        lines = out.splitlines()
        self.assertEqual(len(lines), 3, out)
        self.assertTrue(any("999999" in line for line in lines), out)
        self.assertTrue(any("Unknown Book" in line for line in lines), out)

    def test_reports_unknown_books_in_rules_and_passage_note_prose(self):
        curated = self.copy_curated_data()
        for filename, old, new in (("deliberation-rules.json", "Acts 5:29", "Unknown Book 5:29"),
                                   ("passage-notes.json", "Romans 13:1-7,", "Unknown Book 13:1-7,")):
            path = curated / filename
            text = path.read_text(encoding="utf-8")
            self.assertIn(old, text)
            path.write_text(text.replace(old, new, 1), encoding="utf-8")
        code, out, err = run_cli("check-data", root=self.root)
        self.assertEqual(code, 1, out + err)
        self.assertTrue(any("deliberation-rules.json" in line and "Unknown Book 5:29" in line
                            for line in out.splitlines()), out)
        self.assertTrue(any("passage-notes.json" in line and "Unknown Book 13:1-7" in line
                            for line in out.splitlines()), out)

    def test_reports_malformed_prose_references(self):
        path = self.copy_curated_data() / "deliberation-rules.json"
        text = path.read_text(encoding="utf-8")
        original = "tahot:Pro 15:22"
        self.assertIn(original, text)
        for reference in ("Acts 5:29-", "Acts 5:29 - 6:", "Acts 5:", "Acts :29", "Acts 5:29:30",
                          "Acts 99:29-", "Acts 5:29, 30"):
            with self.subTest(reference=reference):
                path.write_text(text.replace(original, reference, 1), encoding="utf-8")
                code, out, err = run_cli("check-data", root=self.root)
                self.assertEqual(code, 1, out + err)
                self.assertIn("deliberation-rules.json", out)
                self.assertIn(reference, out)
                self.assertEqual(len(out.splitlines()), 2, out)

    def test_round3_review_reference_forms(self):
        path = self.copy_curated_data() / "deliberation-rules.json"
        text = path.read_text(encoding="utf-8")
        original = "tahot:Pro 15:22"
        for reference, expected in (("Acts 5:29 , 30", 1), ("Acts:29", 1), ("Acts5:29", 1),
                                    ("Acts 5:29, 1 Corinthians 13:4", 0)):
            with self.subTest(reference=reference):
                path.write_text(text.replace(original, reference, 1), encoding="utf-8")
                code, out, err = run_cli("check-data", root=self.root)
                self.assertEqual(code, expected, out + err)

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_reports_incomplete_passage_ranges(self):
        path = self.copy_curated_data() / "topics.json"
        topics = json.loads(path.read_text(encoding="utf-8"))
        database = ROOT / "data" / "corpus.sqlite"
        for reference in ("Proverbs 14:35-15:1", "Acts 5:42-43"):
            with self.subTest(reference=reference):
                topics[0]["primary_passages"][0] = reference
                path.write_text(json.dumps(topics), encoding="utf-8")
                code, out, err = run_cli("check-data", "--db", str(database), root=self.root)
                self.assertEqual(code, 1, out + err)
                self.assertIn(f"{reference!r} does not resolve to a complete passage", out)

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_real_data_passes_with_full_corpus(self):
        database = ROOT / "data" / "corpus.sqlite"
        result = subprocess.run(
            [sys.executable, "-m", "livingbible", "check-data", "--db", str(database)],
            cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "")


class StrictRunnerTests(unittest.TestCase):
    def test_runner_fails_when_a_test_is_skipped(self):
        runner = ROOT / "scripts" / "run_tests_strict.py"
        suite = unittest.TestSuite([unittest.FunctionTestCase(lambda: self.skipTest("test skip"))])
        out = StringIO()
        with (patch.object(unittest.TestLoader, "discover", return_value=suite),
              redirect_stdout(out), redirect_stderr(out), self.assertRaises(SystemExit) as exit_status):
            runpy.run_path(str(runner), run_name="__main__")
        self.assertEqual(exit_status.exception.code, 1)
        lines = out.getvalue().splitlines()
        self.assertTrue(lines[0].startswith("Git commit: "))
        self.assertTrue(lines[1].startswith("sources.lock.json SHA-256: "))
        self.assertTrue(lines[2].startswith("Python version: "))
        self.assertTrue(lines[3].startswith("SQLite version: "))
        self.assertIn("test skip", out.getvalue())
