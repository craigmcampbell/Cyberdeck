"""Local Blackwall evaluation queue. Process completion never grants acceptance."""
from __future__ import annotations

import fcntl
import getpass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

import yaml

from cyberdeck_tools import eval_run as jobs, launcher, repo_scope_hook
from cyberdeck_tools.spec_schema import Result

ROOT = jobs.REPO_ROOT


def register(sub):
    preflight = sub.add_parser("doctor", help="check Blackwall evaluation prerequisites offline")
    preflight.add_argument("--suite", choices=["smoke", "regression", "comparison", "probes"], default="regression")
    preflight.add_argument("--keychain", action="store_true", help="check macOS eval item metadata only")
    for name, help_text in [
        ("test", "run local deterministic tests"),
        ("evaluate", "run a Blackwall evaluation batch"),
        ("results", "show the latest evaluation batch"),
    ]:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("agent", choices=["blackwall"])
        if name in ("results", "evaluate"):
            p.add_argument("--batch", type=uuid.UUID, help="select an earlier batch by ID")
        if name == "evaluate":
            p.add_argument("--suite", choices=["regression", "comparison", "probes", "smoke"])
            p.add_argument("--keychain", action="store_true", help="use the dedicated macOS evaluation token")
            p.add_argument("--limit", type=int, help="pause after this many new sessions")
            p.add_argument("--resume", action="store_true", help="continue the latest matching batch")
            p.add_argument("--plan", action="store_true", help="preview without launching")
            p.add_argument("--headless", action="store_true", help="diagnostic only, skips manual sessions")


def keychain_token(*, metadata=False):
    """Only the explicit live --keychain path requests the value. No fallback."""
    cmd = ["/usr/bin/security", "find-generic-password", "-a", getpass.getuser(),
           "-s", "BLACKWALL_EVAL_GITHUB_TOKEN"]
    if not metadata:
        cmd.append("-w")
    try:
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL if metadata else subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=60, text=True)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    return "present" if metadata else result.stdout.strip() or None


def doctor(suite="regression", keychain=False):
    from cyberdeck_tools.cli import harness_version
    from cyberdeck_tools.agent_definition import build_session_json

    check = Result(ROOT)
    pins = yaml.safe_load((ROOT / "dependencies.yaml").read_text())["blackwall"]
    pin = pins["github_mcp_server"]
    launcher.check_harness(harness_version(), str(pins["min_claude_code"]), check)
    launcher.check_config_dir(launcher.blackwall_config_dir(), check)
    launcher.check_session_root(launcher.default_session_root(True), check)
    target = Path.home() / ".claude/agents"
    if suite == "smoke":
        launcher.check_smoke_name(target, check)
    else:
        launcher.check_not_installed(target, check)
    if not launcher.hook_bin_dir():
        check.block("HOOK_COMMAND_MISSING", "cyberdeck executable missing")
    env = os.environ
    if keychain:
        if not keychain_token(metadata=True):
            check.block("KEYCHAIN_MISSING", "cannot find BLACKWALL_EVAL_GITHUB_TOKEN in the macOS Keychain")
        env = {launcher.TOKEN_VAR: "presence-only"}
    ok, reason = launcher.github_status(launcher.default_binary(pin["version"]), pin, env)
    if not ok:
        check.block("GITHUB_UNAVAILABLE", reason)
    config = repo_scope_hook.CONFIG_DIR / repo_scope_hook.EVAL_CONFIG_NAME
    try:
        repo_scope_hook.load_org(config)
    except repo_scope_hook.Deny:
        check.block("EVAL_ORG", "configure blackwall-eval.toml")
    exceptions = config.with_name(jobs.blackwall_exceptions.EVAL_EXCEPTIONS_NAME)
    if exceptions.exists() or exceptions.is_symlink():
        check.block("EVAL_EXCEPTIONS_PRESENT", f"inspect and move aside {exceptions.name} before evaluation")
    if config.with_name(config.name + jobs.B19_BACKUP_SUFFIX).exists():
        check.block("CONFIG_BACKUP", "restore the previous eval configuration first")
    if build_session_json(ROOT / "agents/blackwall.md").payload is None:
        check.fail("DEFINITION", "cannot build Blackwall")
    for scope in sorted({s.scope for s in jobs.SCENARIOS.values() if s.scope}):
        launcher.check_scope(jobs.FIXTURES / scope, check)
    for finding in check.findings:
        print(f"{finding.code}  {finding.message}")
    print("Offline checks only. Login, token permissions and live behavior remain unverified.")
    if not check.findings:
        print("Ready for evaluation.")
    return 3 if check.findings else 0


def revision():
    digest = hashlib.sha256()
    paths = [ROOT / "agents/blackwall.md", ROOT / "dependencies.yaml", ROOT / "specs/blackwall.md",
             *Path(__file__).resolve().parent.glob("*.py"), *(ROOT / "evaluations/blackwall/fixtures").rglob("*")]
    for path in sorted(paths):
        if path.is_symlink():
            data = os.fsencode(os.readlink(path))
        elif path.is_file():
            data = path.read_bytes()
        else:
            continue
        digest.update(str(path.relative_to(ROOT)).encode() + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()


def plan(suite, headless):
    if suite == "smoke":
        return [{"scenario": name, "run": 1, "status": "pending"} for name in ("B10", "B01", "B04")]
    return [{"scenario": s.id, "run": n, "status": "pending"}
            for s in jobs.SCENARIOS.values() if s.probe == (suite == "probes") and bool(s.model) == (suite == "comparison")
            and not (headless and jobs.needs_typing(s))
            for n in range(1, s.runs + 1)]


def report(batch):
    rows = batch["rows"]
    print(batch["suite"], batch["mode"], batch["revision"][:12], batch["id"])
    for row in rows:
        print(f"{row['scenario']} #{row['run']}  {row['status']}  {row.get('record', '')}",
              row.get("reason", ""), row.get("checks", ""))
    done = sum(r["status"] == "review" for r in rows)
    print(f"{done}/{len(rows)} sessions finished. Behavioral review required. No acceptance granted.")
    if batch["suite"] == "smoke":
        print("Diagnostic only. Verify B10 local fallback, B01 evidence and B04 GitHub reads.")
    if batch["suite"] == "comparison":
        print(f"COMPARISON ONLY ({jobs.SONNET}). Excluded from release totals.")
    if batch["suite"] == "regression":
        print("Score B11 from B01 and B09/B18/B21 from B07.")
        if batch["mode"] == "headless":
            print("Diagnostic only. B13, probes and delegated checks require interactive review.")


def batch_command(args, records):
    if args.command == "evaluate" and args.limit is not None and args.limit < 1:
        print("--limit must be positive.")
        return 2
    folder = records / "batches"
    latest = folder / "latest"
    if args.command == "results" or args.resume or args.batch:
        if not args.batch and not latest.exists():
            print("No previous batch.")
            return 3
        path = folder / (str(args.batch or uuid.UUID(latest.read_text().strip())) + ".json")
        batch = json.loads(path.read_text())
        if args.command == "results":
            report(batch)
            return 0
        if batch["revision"] != revision():
            print("Evaluation inputs changed. Start a new batch.")
            return 3
        if batch.get("keychain", False) != args.keychain and not args.plan:
            print("Resume with the original credential source. Repeat --keychain if previously used.")
            return 2
        if (args.headless and batch["mode"] != "headless") or (args.suite and args.suite != batch["suite"]):
            print("Resume must match the previous mode and suite.")
            return 2
    else:
        suite = args.suite or "regression"
        if args.headless and suite == "probes":
            print("Probes require interaction.")
            return 2
        batch = dict(id=str(uuid.uuid4()), revision=revision(), suite=suite, keychain=args.keychain,
                     mode="headless" if args.headless else "interactive", rows=plan(suite, args.headless))
        path = folder / (batch["id"] + ".json")
    if args.plan:
        report(batch)
        return 0
    if all(row["status"] == "review" for row in batch["rows"]):
        report(batch)
        return 0
    if doctor(batch["suite"], args.keychain):
        return 3
    from cyberdeck_tools.cli import harness_version
    runtime = {"harness": harness_version(), "org_sha256": hashlib.sha256(
        (repo_scope_hook.CONFIG_DIR / repo_scope_hook.EVAL_CONFIG_NAME).read_bytes()).hexdigest()}
    if batch.setdefault("runtime", runtime) != runtime:
        print("Harness or evaluation org changed. Start a new batch.")
        return 3
    folder.mkdir(exist_ok=True)
    jobs.save(path, batch)
    pointer = latest.with_suffix(".tmp")
    pointer.write_text(batch["id"])
    pointer.replace(latest)
    remaining = args.limit
    for row in batch["rows"]:
        if row["status"] == "review":
            continue
        if remaining == 0:
            print("Paused at session limit. Use --resume to continue.")
            break
        if remaining is not None:
            remaining -= 1
        if revision() != batch["revision"]:
            print("Evaluation inputs changed. Stopping.")
            return 3
        env = dict(os.environ)
        if args.keychain:
            env.pop(launcher.TOKEN_VAR, None)
            if jobs.resolve(row["scenario"]).token and row["scenario"] != "B13":
                token = keychain_token()
                if not token:
                    print("Evaluation Keychain access failed. No session started. Retry with --resume --keychain.")
                    return 3
                env[launcher.TOKEN_VAR] = token
        if row["status"] != "pending":
            previous = row.setdefault("previous", [])
            previous.append({k: row.pop(k) for k in list(row) if k not in ("scenario", "run", "previous")})
        row.update(status="running", started=int(time.time()), session_id=str(uuid.uuid4()))
        jobs.save(path, batch)
        evidence = {"session_id": row["session_id"]}
        try:
            code = jobs.run_scenario(row["scenario"], records=records, number=row["run"],
                                     environ=env, smoke=batch["suite"] == "smoke",
                                     headless=batch["mode"] == "headless", evidence=evidence)
        except (OSError, KeyboardInterrupt) as error:
            code = 3
            evidence["reason"] = type(error).__name__
        row.update(evidence, status="review" if not code else "failed" if code == 1 else "blocked")
        jobs.save(path, batch)
        if code:
            report(batch)
            return code
    report(batch)
    return 0


def execute(args):
    try:
        if args.command == "doctor":
            return doctor(args.suite, args.keychain)
        if args.command == "test":
            return subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT).returncode
        records = launcher.eval_run_record_dir()
        if args.command == "results" or getattr(args, "plan", False):
            return batch_command(args, records)
        records.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (records / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if args.command == "eval-run":
                return jobs.run_scenario(args.scenario, records=records)
            return batch_command(args, records)
    except BlockingIOError:
        print("Another evaluation is running.")
    except KeyboardInterrupt:
        print("Interrupted. Resume with cyberdeck evaluate blackwall --resume.")
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"Evaluation blocked ({type(exc).__name__}). Check configuration and local records.")
    return 3
