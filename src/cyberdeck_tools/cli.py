"""`cyberdeck` command-line entry point.

Exit codes: 0 passed, 1 failed, 2 usage error, 3 not run / blocked.
A check that did not run must never report as passed.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from cyberdeck_tools import __version__
from cyberdeck_tools.agent_definition import build_session_json
from cyberdeck_tools.installer import apply_install, apply_rollback, plan_install, plan_rollback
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

    agent_json = sub.add_parser(
        "agent-json",
        help="print session-only --agents JSON for an agent definition (never writes files)",
    )
    agent_json.add_argument("path", help="path to an agent definition, e.g. agents/ripperdoc.md")

    install = sub.add_parser("install", help="install a released definition (dry run unless --apply)")
    install.add_argument("manifest", help="release manifest, e.g. releases/ripperdoc-0.1.0.yaml")
    rollback = sub.add_parser("rollback", help="undo the latest install of an agent (dry run unless --apply)")
    rollback.add_argument("agent", help="agent name, e.g. ripperdoc")
    for p in (install, rollback):
        p.add_argument("--apply", action="store_true", help="perform the change (default: dry run)")
        p.add_argument("--target-dir", type=Path, default=Path.home() / ".claude" / "agents")
        p.add_argument("--backup-dir", type=Path, default=Path(__file__).resolve().parents[2] / ".cyberdeck" / "backups")
    return parser


def cmd_validate(args: argparse.Namespace) -> int:
    result = validate_spec(args.path)
    print(f"{result.outcome.value} {args.path} (schema, approval freshness, definition alignment; not behaviour)")
    for finding in result.findings:
        print(f"  {'BLOCKED' if finding.blocking else finding.code}: {finding.message}")
    return {
        Outcome.PASSED: EXIT_PASSED,
        Outcome.FAILED: EXIT_FAILED,
        Outcome.BLOCKED: EXIT_NOT_RUN,
    }[result.outcome]


def cmd_agent_json(args: argparse.Namespace) -> int:
    result = build_session_json(args.path)
    # Status goes to stderr so stdout is pure JSON for `claude --agents "$(...)"`.
    print(f"{result.outcome.value} {args.path} (definition syntax and policy only)", file=sys.stderr)
    for finding in result.findings:
        print(f"  {'BLOCKED' if finding.blocking else finding.code}: {finding.message}", file=sys.stderr)
    if result.payload is not None:
        print(json.dumps(result.payload, indent=2))
    return _exit_code(result.outcome)


def harness_version() -> str | None:
    """Installed Claude Code version, e.g. '2.1.332'; None if it cannot be determined."""
    try:
        out = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.split()[0] if out.returncode == 0 and out.stdout.split() else None


def _print_findings(result) -> None:
    for finding in result.findings:
        print(f"  {'BLOCKED' if finding.blocking else 'FAILED'} {finding.code}: {finding.message}")


def cmd_install(args: argparse.Namespace) -> int:
    plan = plan_install(args.manifest, args.target_dir, harness_version())
    mode = "APPLY" if args.apply else "DRY RUN"
    print(f"{mode} install {args.manifest} -> {plan.target or args.target_dir}: plan {plan.outcome.value}")
    _print_findings(plan)
    print(plan.diff or "  (no change)" if plan.target else "  (no diff: plan stopped early)")
    if not args.apply:
        return _exit_code(plan.outcome)
    result = apply_install(plan, args.backup_dir)
    print(f"install {result.outcome.value}")
    _print_findings(result)
    return _exit_code(result.outcome)


def cmd_rollback(args: argparse.Namespace) -> int:
    plan = plan_rollback(args.agent, args.backup_dir)
    action = "restore previous copy" if plan.restore is not None else "remove installed copy"
    mode = "APPLY" if args.apply else "DRY RUN"
    print(f"{mode} rollback {args.agent}: plan {plan.outcome.value}" + (f" ({action} at {plan.target})" if plan.target else ""))
    _print_findings(plan)
    if not args.apply:
        return _exit_code(plan.outcome)
    result = apply_rollback(plan)
    print(f"rollback {result.outcome.value}")
    _print_findings(result)
    return _exit_code(result.outcome)


def _exit_code(outcome: Outcome) -> int:
    return {Outcome.PASSED: EXIT_PASSED, Outcome.FAILED: EXIT_FAILED, Outcome.BLOCKED: EXIT_NOT_RUN}[outcome]


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        return cmd_validate(args)
    if args.command == "agent-json":
        return cmd_agent_json(args)
    if args.command == "install":
        return cmd_install(args)
    if args.command == "rollback":
        return cmd_rollback(args)
    return EXIT_USAGE  # unreachable: argparse enforces a subcommand


if __name__ == "__main__":
    sys.exit(main())
