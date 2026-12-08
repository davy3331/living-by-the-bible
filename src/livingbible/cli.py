import argparse
from pathlib import Path
import sys

from .db import run_import
from .doctrine import audit_doctrine
from .sources import fetch


def main(argv=None):
    parser = argparse.ArgumentParser(prog="livingbible")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch_parser = commands.add_parser("fetch", help="Download and verify the pinned source files.")
    fetch_parser.add_argument("--audit-doctrine", action="store_true",
                              help="Audit the official doctrine pages instead of downloading corpus files.")
    import_parser = commands.add_parser("import", help="Import the pinned text files into SQLite.")
    for command in (fetch_parser, import_parser):
        command.add_argument("--project-root", type=Path, default=Path.cwd(),
                             help="Directory containing sources.lock.json. Defaults to the current directory.")
    args = parser.parse_args(argv)

    if args.command == "import":
        return run_import(args.project_root)

    try:
        if args.audit_doctrine:
            return audit_doctrine(args.project_root)
        paths = fetch(args.project_root)
    except (OSError, ValueError) as exc:
        print(f"Fetch failed. {exc}", file=sys.stderr)
        return 1
    print(f"Verified {len(paths)} pinned files.")
    return 0
