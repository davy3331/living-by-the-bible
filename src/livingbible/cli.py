import argparse
from pathlib import Path
import sys

from .db import run_import
from .sources import fetch


def main(argv=None):
    parser = argparse.ArgumentParser(prog="livingbible")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch_parser = commands.add_parser("fetch", help="Download and verify the pinned source files.")
    import_parser = commands.add_parser("import", help="Import the pinned text files into SQLite.")
    for command in (fetch_parser, import_parser):
        command.add_argument("--project-root", type=Path, default=Path.cwd(),
                             help="Directory containing sources.lock.json. Defaults to the current directory.")
    args = parser.parse_args(argv)

    if args.command == "import":
        return run_import(args.project_root)

    try:
        paths = fetch(args.project_root)
    except (OSError, ValueError) as exc:
        print(f"Fetch failed. {exc}", file=sys.stderr)
        return 1
    print(f"Verified {len(paths)} pinned files.")
    return 0
