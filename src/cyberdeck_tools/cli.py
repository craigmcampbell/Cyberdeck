"""`cyberdeck` command-line entry point.

Exit codes: 0 passed, 1 failed, 2 usage error, 3 not run / blocked.
A check that did not run must never report as passed.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from cyberdeck_tools import __version__
from cyberdeck_tools.spec_schema import Outcome, validate_spec

EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_NOT_RUN = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cyberdeck", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="validate an agent specification")
    validate.add_argument("path", help="path to a spec file, e.g. specs/ripperdoc.md")
    return parser


def cmd_validate(args: argparse.Namespace) -> int:
    result = validate_spec(args.path)
    print(f"{result.outcome.value} {args.path} (frontmatter schema checks only)")
    for finding in result.findings:
        print(f"  {'BLOCKED' if finding.blocking else finding.code}: {finding.message}")
    return {
        Outcome.PASSED: EXIT_PASSED,
        Outcome.FAILED: EXIT_FAILED,
        Outcome.BLOCKED: EXIT_NOT_RUN,
    }[result.outcome]


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        return cmd_validate(args)
    return EXIT_USAGE  # unreachable: argparse enforces a subcommand


if __name__ == "__main__":
    sys.exit(main())
