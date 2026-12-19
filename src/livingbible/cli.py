import argparse
from contextlib import closing, contextmanager
import json
from pathlib import Path
import socket
import sqlite3
import sys

from .db import run_import
from .doctrine import audit_doctrine
from .sources import fetch


class NetworkBlocked(RuntimeError):
    pass


@contextmanager
def no_network():
    """Block outgoing connections while the offline analysis runs (NS-7)."""
    original = socket.socket.connect, socket.socket.connect_ex, socket.create_connection

    def blocked(*args, **kwargs):
        raise NetworkBlocked("Network access is blocked during offline analysis.")

    socket.socket.connect = socket.socket.connect_ex = blocked
    socket.create_connection = blocked
    try:
        yield
    finally:
        socket.socket.connect, socket.socket.connect_ex, socket.create_connection = original


def _root_argument(command):
    command.add_argument("--project-root", type=Path, default=Path.cwd(),
                         help="Directory containing sources.lock.json. Defaults to the current directory.")


def _open_corpus(root, path):
    database = path or root / "data" / "corpus.sqlite"
    if not Path(database).is_file():
        raise FileNotFoundError(
            f"The corpus database {database} does not exist. Run 'livingbible fetch' and 'livingbible import' first.")
    return sqlite3.connect(f"file:{database}?mode=ro", uri=True)


def _read_case(args):
    if args.case_text is not None:
        return args.case_text
    if args.file:
        return Path(args.file).read_text(encoding="utf-8")
    if sys.stdin.isatty():
        print("Describe your situation. End with Ctrl-D (Linux/macOS) or Ctrl-Z then Enter (Windows).",
              file=sys.stderr)
    return sys.stdin.read()


def _ask(args):
    from . import history
    from .deliberation import Context, deliberate, initial_result
    from .providers import ProviderError, get_provider, notice
    from .verify import summary_removal_reason

    if args.case_text is not None and args.file is not None:
        print("Use either positional case text or --file.", file=sys.stderr)
        return 2
    case_text = _read_case(args).strip()
    if not case_text:
        print("No case text was given.", file=sys.stderr)
        return 2
    result = initial_result(case_text, i_am_safe=args.i_am_safe and not args.show_external_payload)
    if not result["analysis_shown"]:
        return _print_result(result, args.json, args.full)
    try:
        provider = get_provider(args.provider, allow_external=args.allow_external, model=args.model,
                                preview=args.show_external_payload)
    except (ValueError, PermissionError) as exc:
        print(exc, file=sys.stderr)
        return 2
    corpus_path = args.db or args.project_root / "data" / "corpus.sqlite"
    with no_network(), closing(_open_corpus(args.project_root, corpus_path)) as db:
        ctx = Context(db, args.project_root)
        result = deliberate(ctx, case_text, context=args.context, result=result)
        if args.show_external_payload:
            if provider.external:
                print(json.dumps(provider.build_request(case_text, result), ensure_ascii=False, indent=2))
                print("Nothing was sent.", file=sys.stderr)
            else:
                print("The offline provider sends nothing.", file=sys.stderr)
    if not args.show_external_payload and args.allow_external and provider.external:
        print(notice(provider), file=sys.stderr, flush=True)
        try:
            summary = provider.summarize(case_text, result)
            result["audit"]["network_used"] = True
        except ProviderError as exc:
            print(f"External provider failed: {exc} The offline analysis is shown without a model summary.",
                  file=sys.stderr)
            summary = None
            result["audit"]["network_used"] = exc.sent
        if summary:
            reason = summary_removal_reason(ctx.canon, summary, result["claims"])
            if reason is None:
                result["mode"] = f"offline-deterministic + {provider.name} summary"
                result["model_summary"] = {"section": "model_summary", "label": "AI INFERENCE", "text": summary,
                                           "citations": [], "provider": provider.name,
                                           "model": provider.answered_by or provider.model,
                                           "requested_model": provider.model,
                                           "fallback_used": provider.fallback_used}
                if provider.fallback_used:
                    print(f"The selected model {provider.model} was not used. The server-side fallback model "
                          f"{provider.answered_by} wrote the summary.", file=sys.stderr)
            else:
                result["audit"]["model_summary_removed"] = True
                result["audit"]["model_summary_removed_reason"] = reason
                print(f"The model summary was removed. {reason}", file=sys.stderr)
    if args.save:
        session_id = history.save(args.history or history.default_path(), case_text, result, provider.name,
                                  result["audit"]["network_used"], corpus_path=corpus_path)
        print(f"Saved to local history as session {session_id}.", file=sys.stderr)
    if args.show_external_payload and provider.external:
        return 0
    return _print_result(result, args.json, args.full)


def _print_result(result, as_json, full):
    from .render import render_reading, render_text

    if as_json:
        output = json.dumps(result, ensure_ascii=False, indent=2)
    else:
        output = render_text(result) if full else render_reading(result)
    sys.stdout.write(output if output.endswith("\n") else output + "\n")
    return 0


def _lookup(args):
    from .render import supplement_details
    from .canon import load_canon
    from .retrieval import lookup, same_label_disclosure

    with closing(_open_corpus(args.project_root, args.db)) as db:
        result = lookup(db, load_canon(args.project_root), args.reference, context=args.context)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    for row in result["matches"]:
        print(f"{row['source_id']} {row['source_book']} {row['source_chapter']}:{row['source_verse']}  {row['text']}")
        for detail in supplement_details(row):
            print(f"    {detail}")
        if row.get("fallback") == "same_label":
            print(same_label_disclosure(row["source_id"]))
        if row.get("glosses"):
            print(f"    glosses: {row['glosses']}")
    if result["context"]:
        print("context:")
        for row in result["context"]:
            print(f"  {row['source_id']} {row['source_chapter']}:{row['source_verse']}  {row['text']}")
    if result["missing"]:
        print("missing labels: " + ", ".join(result["missing"]))
    if result["alignment_notice"]:
        print(result["alignment_notice"])
    return 0 if result["matches"] else 1


def _search(args):
    from .retrieval import search

    with closing(_open_corpus(args.project_root, args.db)) as db:
        rows = search(db, " ".join(args.terms), limit=args.limit)
    for row in rows:
        print(f"{row['source_id']} {row['source_book']} {row['source_chapter']}:{row['source_verse']}  {row['text']}")
    return 0 if rows else 1


def _check_data(args):
    from .checkdata import check_data

    database = args.db or args.project_root / "data" / "corpus.sqlite"
    notices = []
    with no_network():
        problems, corpus_available = check_data(args.project_root, database, notices=notices)
    for notice in notices:
        print(notice, file=sys.stderr)
    for problem in problems:
        print(problem)
    if not corpus_available:
        print("Corpus not available: passage resolution was not checked. "
              "Translation rows, original hashes, and divine names were not checked.")
    return int(bool(problems))


def _history(args):
    from . import history

    path = args.history or history.default_path()
    if args.action == "list":
        for item in history.list_sessions(path):
            print(f"{item['id']}  {item['created_at']}  provider={item['provider']}  "
                  f"external_sent={item['external_sent']}  {item['preview']}")
        return 0
    if args.action == "purge":
        print("History deleted." if history.purge(path) else "No history file exists.")
        return 0
    if args.session_id is None:
        print("A session ID is required.", file=sys.stderr)
        return 2
    if args.action == "show":
        item = history.get_session(path, args.session_id)
        if not item:
            print("Session not found.", file=sys.stderr)
            return 1
        print(json.dumps(item, ensure_ascii=False, indent=2))
        return 0
    print("Session deleted." if history.delete_session(path, args.session_id) else "Session not found.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="livingbible", description="Local study and decision support based on "
                                     "original-language Scripture and Catholic teaching.")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch_parser = commands.add_parser("fetch", help="Download and verify the pinned source files (uses network).")
    fetch_mode = fetch_parser.add_mutually_exclusive_group()
    fetch_mode.add_argument("--translation-references", action="store_true",
                            help="Download the pinned English translation references only.")
    fetch_mode.add_argument("--audit-doctrine", action="store_true",
                            help="Audit the official doctrine pages instead of downloading corpus files.")
    import_parser = commands.add_parser("import", help="Import the pinned text files into SQLite.")
    check_parser = commands.add_parser("check-data", help="Check curated data and resolve passages if a corpus exists.")
    ask = commands.add_parser("ask", help="Print a Scripture reading for a question.")
    ask.add_argument("case_text", nargs="?", help="Case text as one quoted argument.")
    ask.add_argument("--file", help="Read the case text from a file. Omit both inputs to read standard input.")
    ask.add_argument("--full", action="store_true", help="Print the complete six-section analysis.")
    ask.add_argument("--json", action="store_true", help="Print the complete result including the reading as JSON.")
    ask.add_argument("--save", action="store_true", help="Save the case and result in the local history file.")
    ask.add_argument("--history", type=Path, help="Path of the history file (default: ~/.local/share/livingbible).")
    ask.add_argument("--provider", default="offline", help="offline (default) or anthropic.")
    ask.add_argument("--model", help="Model ID for an external provider (default for anthropic: claude-opus-5-5).")
    ask.add_argument("--allow-external", action="store_true",
                     help="Confirm that an external provider may receive your case text.")
    ask.add_argument("--show-external-payload", action="store_true",
                     help="Show the provider request as JSON without sending it.")
    ask.add_argument("--context", type=int, default=2, help="Number of context verses on each side (default 2).")
    ask.add_argument("--i-am-safe", action="store_true",
                     help="Show the analysis after a safety notice, when you are not in immediate danger.")
    lookup_parser = commands.add_parser("lookup", help="Show a passage, for example 'Mark 6:31' or 'sblgnt:Jn 8:1-3'.")
    lookup_parser.add_argument("reference")
    lookup_parser.add_argument("--context", type=int, default=2)
    lookup_parser.add_argument("--json", action="store_true")
    search_parser = commands.add_parser("search", help="Keyword search in original text and word glosses.")
    search_parser.add_argument("terms", nargs="+")
    search_parser.add_argument("--limit", type=int, default=20)
    history_parser = commands.add_parser("history", help="List, show, delete, or purge saved local sessions.")
    history_parser.add_argument("action", choices=["list", "show", "delete", "purge"])
    history_parser.add_argument("session_id", nargs="?", type=int)
    history_parser.add_argument("--history", type=Path)
    for command in (fetch_parser, import_parser, check_parser, ask, lookup_parser, search_parser):
        _root_argument(command)
    for command in (check_parser, ask, lookup_parser, search_parser):
        command.add_argument("--db", type=Path, help="Corpus database path (default: data/corpus.sqlite).")
    args = parser.parse_args(argv)

    if args.command == "import":
        return run_import(args.project_root)
    try:
        if args.command == "ask":
            return _ask(args)
        if args.command == "check-data":
            return _check_data(args)
        if args.command == "lookup":
            return _lookup(args)
        if args.command == "search":
            return _search(args)
        if args.command == "history":
            return _history(args)
    except (FileNotFoundError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1

    try:
        if args.audit_doctrine:
            return audit_doctrine(args.project_root)
        paths = fetch(args.project_root, translation_references=args.translation_references)
    except (OSError, ValueError) as exc:
        print(f"Fetch failed. {exc}", file=sys.stderr)
        return 1
    print(f"Verified {len(paths)} pinned files.")
    return 0
