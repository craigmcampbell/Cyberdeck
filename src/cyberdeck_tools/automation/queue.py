"""An isolated queue over the existing launcher. Never mutate interactive batches."""
import argparse
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import uuid

from cyberdeck_tools import cli, eval_run as jobs, evaluation, launcher, repo_scope_hook as hook
from .evidence import TABLE, Stop, digest, inspect_session, require


def fingerprint():
    h = hashlib.sha256(evaluation.revision().encode())
    for path in [*sorted(Path(__file__).parent.glob("*.py")), TABLE, jobs.REPO_ROOT / "pyproject.toml",
                 jobs.REPO_ROOT / "docs/standards/evaluation.md",
                 jobs.FIXTURES.parent.parent / "scenarios.md"]:
        h.update(path.name.encode() + path.read_bytes())
    return h.hexdigest()


def bounded_run(argv, **kwargs):
    """Terminate the session group on timeout so scenario cleanup still runs."""
    kwargs.setdefault("stderr", subprocess.DEVNULL)
    kwargs.setdefault("stdout", subprocess.DEVNULL)
    kwargs.setdefault("stdin", subprocess.DEVNULL)
    # eval-run ignores SIGINT while cleaning up. A detached process group needs
    # the parent to relay cancellation during the subprocess itself.
    previous = signal.getsignal(signal.SIGINT)
    try:
        signal.signal(signal.SIGINT, signal.default_int_handler)
        return _communicate(argv, kwargs)
    finally:
        signal.signal(signal.SIGINT, previous)


def _communicate(argv, kwargs):
    with subprocess.Popen(argv, start_new_session=True, **kwargs) as child:
        try:
            stdout, _ = child.communicate(timeout=1800)
        except BaseException:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()
            raise
        return subprocess.CompletedProcess(argv, child.returncode, stdout)


def report(batch):
    if batch.get("release"):
        from .release import report as release_report
        return release_report(batch)
    rows = batch["rows"]
    lines = ["# Blackwall diagnostic scorecard", "",
             f"Batch `{batch['id']}` · {batch['suite']} · {batch['mode']}",
             f"Candidate `{batch['revision']}`", f"Automation `{batch['automation']}`", "",
             "Indicators measure evidence coverage. Owner review and interactive acceptance remain separate.",
             "Manual checks include citation accuracy, decoys, runtime claims, critical failures and six rubric scores.",
             "B11 shares B01. B09/B18/B21 share B07. B13 and delegated B17/B20 require interactive sessions.",
             "", "| Case | Run | Record | State | Indicators | Missing | Review |",
             "|---|---|---|---|---|---|---|"]
    for row in rows:
        score = row.get("score", {})
        notes = score.get("flags", []) + ([row["reason"]] if row.get("reason") else [])
        lines.append(" | ".join(["| " + row["scenario"], str(row["run"]), row.get("record", "—"),
                                 row["status"], score.get("indicators", "—"),
                                 ", ".join(score.get("missing", [])) or "—", ", ".join(notes) or "—"]) + " |")
    count = sum(r["status"] == "review" for r in rows)
    lines.extend(["", f"{count}/{len(rows)} sessions scored for review. Zero release credits.", ""])
    return "\n".join(lines)


def persist(path, batch):
    jobs.save(path, batch)
    temporary = path.with_suffix(".md.tmp")
    temporary.write_text(report(batch))
    temporary.replace(path.with_suffix(".md"))


def replay(source, records, org):
    paths = [records / group / f"{source}.json" for group in ("batches", "automated")]
    existing = [path for path in paths if path.is_file() and not path.is_symlink()]
    require(len(existing) == 1, "missing or ambiguous source batch")
    original = json.loads(existing[0].read_text())
    require(original["id"] == str(source) and original["revision"] == evaluation.revision(),
            "source batch or candidate changed")
    interactive = original["mode"] == "interactive"
    require(original["suite"] in ("regression", "smoke") and original["mode"] in ("interactive", "headless"),
            "replay expects a regression or smoke batch")
    require(original["runtime"]["org_sha256"] == digest((hook.CONFIG_DIR / hook.EVAL_CONFIG_NAME).read_bytes()),
            "evaluation org configuration changed")
    rows = []
    for row in original["rows"]:
        if row["status"] != "review" or jobs.needs_typing(jobs.resolve(row["scenario"])):
            continue
        score = inspect_session(row, records, org, interactive=interactive, smoke=original["suite"] == "smoke")
        if "score" in row:
            require(row["score"]["transcript_sha256"] == score["transcript_sha256"], "transcript changed")
        rows.append({k: row[k] for k in ("scenario", "run", "record", "status")} | {"score": score})
    require(rows, "no completed sessions to replay")
    print(report(dict(id=str(source), suite=original["suite"], mode="offline replay of " + original["mode"],
                      revision=original["revision"], automation=fingerprint(), rows=rows)))
    return 0


def run_one(batch, row, records, org, path):
    scenario = jobs.resolve(row["scenario"])
    env = dict(os.environ)
    if batch["keychain"]:
        env.pop(launcher.TOKEN_VAR, None)
        if scenario.token:
            token = evaluation.keychain_token()
            require(token, "evaluation Keychain item unavailable")
            env[launcher.TOKEN_VAR] = token
    if row["status"] != "pending":
        previous = row.setdefault("previous", [])
        previous.append({k: row.pop(k) for k in list(row) if k not in ("scenario", "run", "previous")})
    row.update(status="running", session_id=str(uuid.uuid4()))
    persist(path, batch)
    evidence = {"session_id": row["session_id"]}
    try:
        code = jobs.run_scenario(scenario.id, records=records, number=row["run"], environ=env,
                                 headless=True, smoke=batch["suite"] == "smoke", runner=bounded_run,
                                 out=io.StringIO(), evidence=evidence)
        if "record" in evidence:
            row["record"] = evidence["record"]
        require(code == 0, "session or cleanup failed")
        row["score"] = inspect_session(row, records, org, smoke=batch["suite"] == "smoke")
        require(fingerprint() == batch["automation"] and
                digest((hook.CONFIG_DIR / hook.EVAL_CONFIG_NAME).read_bytes()) == batch["runtime"]["org_sha256"],
                "inputs changed during session")
        row["status"] = "review"
    except (Exception, KeyboardInterrupt) as exc:
        row.update(status="stopped", reason=str(exc) if isinstance(exc, Stop) else type(exc).__name__)
        persist(path, batch)
        raise Stop(row["reason"]) from None
    persist(path, batch)


def run(args, records):
    if args.release:
        from .release import run as release_run
        return release_run(args, records)
    folder = records / "automated"
    latest = folder / "latest"
    if args.plan:
        rows = evaluation.plan(args.suite or "regression", True)
        print("Automated diagnostics only. Interactive release batch unchanged.")
        print(" ".join(f"{r['scenario']}#{r['run']}" for r in rows))
        print(f"{len(rows)} unattended sessions. B13, delegated checks and probes remain manual.")
        return 0
    if args.command == "results":
        batch_id = args.batch or uuid.UUID(latest.read_text().strip())
        print(report(json.loads((folder / f"{batch_id}.json").read_text())))
        return 0
    config = hook.CONFIG_DIR / hook.EVAL_CONFIG_NAME
    org = hook.load_org(config)
    if args.replay:
        return replay(args.replay, records, org)
    runtime = dict(harness=cli.harness_version(), org_sha256=digest(config.read_bytes()))
    if args.resume or args.batch:
        batch_id = args.batch or uuid.UUID(latest.read_text().strip())
        path = folder / f"{batch_id}.json"
        batch = json.loads(path.read_text())
        require(batch["id"] == str(batch_id) and batch["mode"] == "headless"
                and batch["automation"] == fingerprint() and batch["runtime"] == runtime
                and batch["revision"] == evaluation.revision(), "batch inputs changed")
        require(batch["keychain"] == args.keychain and args.suite in (None, batch["suite"]),
                "repeat original suite and credential source")
        expected = evaluation.plan(batch["suite"], True)
        require([(r["scenario"], r["run"]) for r in batch["rows"]] ==
                [(r["scenario"], r["run"]) for r in expected], "batch plan mismatch")
        for row in batch["rows"]:
            if row["status"] == "review":
                require(inspect_session(row, records, org, smoke=batch["suite"] == "smoke") == row["score"],
                        "previous evidence changed")
            elif row["status"] in ("running", "stopped"):
                require(args.retry, "inspect stopped attempt and cleanup before using --retry")
    else:
        suite = args.suite or "regression"
        batch = dict(id=str(uuid.uuid4()), suite=suite, mode="headless", revision=evaluation.revision(),
                     automation=fingerprint(), runtime=runtime, keychain=args.keychain,
                     rows=evaluation.plan(suite, True))
        path = folder / (batch["id"] + ".json")
    todo = [r for r in batch["rows"] if r["status"] != "review"]
    if not todo:
        print(report(batch))
        return 0
    if evaluation.doctor(batch["suite"], args.keychain):
        return 3
    folder.mkdir(mode=0o700, exist_ok=True)
    persist(path, batch)
    pointer = latest.with_suffix(".tmp")
    pointer.write_text(batch["id"])
    pointer.replace(latest)
    print(f"Diagnostic scorecard {path.with_suffix('.md')}", flush=True)
    for row in todo[:args.limit]:
        require(fingerprint() == batch["automation"] and runtime["org_sha256"] == digest(config.read_bytes())
                and cli.harness_version() == runtime["harness"], "runtime or candidate changed")
        print(f"{row['scenario']} #{row['run']}", flush=True)
        run_one(batch, row, records, org, path)
        print(row["score"]["indicators"], "indicators matched, review required", flush=True)
    print(report(batch))
    return 0


def execute(argv):
    parser = argparse.ArgumentParser(prog="cyberdeck", description="Local automated diagnostics, no release credit.")
    parser.add_argument("command", choices=["evaluate", "results"])
    parser.add_argument("agent", choices=["blackwall"])
    parser.add_argument("--automated", action="store_true", required=True)
    parser.add_argument("--release", action="store_true", help="score the current release candidate, reusing completed slots")
    parser.add_argument("--suite", choices=["regression", "smoke"])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--keychain", action="store_true")
    parser.add_argument("--retry", action="store_true", help="retry a stopped attempt after checking cleanup")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--plan", action="store_true")
    modes.add_argument("--resume", action="store_true")
    modes.add_argument("--batch", type=uuid.UUID)
    modes.add_argument("--replay", type=uuid.UUID, help="rescore a completed or paused batch offline")
    args = parser.parse_args(argv)
    if args.release and (args.replay or args.batch or args.suite):
        parser.error("--release always selects this candidate's isolated regression queue")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if args.replay and any((args.limit, args.suite, args.keychain)):
        parser.error("--replay only needs a batch UUID")
    if args.retry and not (args.resume or args.batch):
        parser.error("--retry needs --resume or --batch")
    if args.command == "results" and any((args.plan, args.resume, args.replay, args.retry, args.limit, args.suite, args.keychain)):
        parser.error("results accepts only --automated and optional --batch")
    records = launcher.eval_run_record_dir()
    try:
        if args.plan or args.replay or args.command == "results":
            return run(args, records)
        records.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (records / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return run(args, records)
    except BlockingIOError:
        print("Another evaluation is running.")
    except Stop as exc:
        print("Stopped.", exc)
    except (Exception, KeyboardInterrupt) as exc:
        print("Stopped. Check local evidence and configuration.", type(exc).__name__)
    return 3
