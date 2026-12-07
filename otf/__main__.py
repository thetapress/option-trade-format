"""Command line interface: python -m otf {validate,to-compact,from-compact}."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .compact import CompactError, from_compact, to_compact
from .validate import validate


def _load(path: str) -> dict:
    text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    return json.loads(text)


def _report(issues, label: str) -> bool:
    for issue in issues:
        print(f"{label}: {issue}", file=sys.stderr)
    return not issues


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="otf", description="Option Trade Format 1.0 reference tool")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("validate", help="validate JSON trade documents")
    p.add_argument("files", nargs="+", help="JSON files, or - for standard input")
    p = sub.add_parser("to-compact", help="print the compact form of a JSON trade document")
    p.add_argument("file", help="JSON file, or - for standard input")
    p = sub.add_parser("from-compact", help="print the JSON document for a compact string")
    p.add_argument("text", help="compact string (quote it)")
    args = parser.parse_args(argv)

    try:
        if args.command == "validate":
            ok = True
            for path in args.files:
                if _report(validate(_load(path)), path):
                    print(f"{path}: valid")
                else:
                    ok = False
            return 0 if ok else 1

        if args.command == "to-compact":
            doc = _load(args.file)
            if not _report(validate(doc), args.file):
                return 1
            print(to_compact(doc))
            return 0

        doc = from_compact(args.text)
        if not _report(validate(doc), "compact"):
            return 1
        print(json.dumps(doc, indent=2))
        return 0
    except (OSError, json.JSONDecodeError, CompactError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
