"""One collection per candidate. Regrade existing evidence before spending on new slots."""
import json
from pathlib import Path
import uuid

from .. import queue
from ..evidence import digest, inspect_session, require
from cyberdeck_tools import cli, evaluation, repo_scope_hook as hook

FIRST = (("B06", 1), ("B23", 1), ("B27", 1))


def plan():
    rows = evaluation.plan("regression", True)
    def rank(row):
        pair = row["scenario"], row["run"]
        return FIRST.index(pair) if pair in FIRST else len(FIRST)
    return sorted(rows, key=rank)


def report(batch):
    from .rubric import render
    return render(batch)


def check_row(row, batch, records, org):
    from .rubric import grade
    result = inspect_session(row, records, org)
    require(result["transcript_sha256"] == row["score"]["transcript_sha256"], "transcript changed")
    record = json.loads((records / (row["record"] + ".json")).read_text())
    require(record["harness"] == batch["runtime"]["harness"], "session harness changed")
    row["score"] = result
    row["grade"] = grade(row, record)


def verify_plan(batch, expected, revision, runtime):
    require(batch.get("release") is True and batch["suite"] == "regression"
            and batch["mode"] == "headless" and batch["revision"] == revision
            and batch["runtime"] == runtime, "release candidate or runtime changed")
    require([(r["scenario"], r["run"]) for r in batch["rows"]] ==
            [(r["scenario"], r["run"]) for r in expected], "release plan mismatch")
    used = set()
    for row in batch["rows"]:
        require(row["status"] in {"pending", "review", "running", "stopped"}, "invalid checkpoint")
        if row["status"] == "review":
            require(row["session_id"] not in used, "reused session")
            used.add(row["session_id"])


def run(args, records):
    revision = evaluation.revision()
    rows = plan()
    folder = records / "release"
    path = folder / (revision + ".json")
    if args.plan and not path.exists():
        print(f"{len(rows)} unattended release slots. First three: B06 #1, B23 #1, B27 #1.")
        return 0
    config = hook.CONFIG_DIR / hook.EVAL_CONFIG_NAME
    org = hook.load_org(config)
    runtime = dict(harness=cli.harness_version(), org_sha256=digest(config.read_bytes()))
    if path.exists():
        batch = json.loads(path.read_text())
        verify_plan(batch, rows, revision, runtime)
        for row in batch["rows"]:
            if row["status"] == "review":
                check_row(row, batch, records, org)
    else:
        require(not args.resume and args.command != "results", "no release batch for current candidate")
        batch = dict(id=str(uuid.uuid4()), suite="regression", mode="headless", release=True,
                     revision=revision, runtime=runtime, automation=queue.fingerprint(),
                     keychain=args.keychain, rows=rows)
    todo = [r for r in batch["rows"] if r["status"] != "review"]
    if args.command == "results" or args.plan or not todo:
        print(report(batch))
        return 0
    require(batch["keychain"] == args.keychain, "repeat original credential source")
    require(batch["automation"] == queue.fingerprint(), "collection code changed, inspect before continuing")
    for row in todo:
        if row["status"] in {"running", "stopped"}:
            require(args.retry, "check failed attempt before explicit retry")
    if path.exists() and not args.resume:
        print(report(batch))
        print("Existing batch preserved. Use --resume to continue.")
        return 0
    if evaluation.doctor("regression", args.keychain):
        return 3
    folder.mkdir(mode=0o700, exist_ok=True)
    queue.persist(path, batch)
    print(f"Release scorecard {path.with_suffix('.md')}", flush=True)
    for row in todo[:args.limit]:
        require(queue.fingerprint() == batch["automation"] and runtime["org_sha256"] == digest(config.read_bytes())
                and cli.harness_version() == runtime["harness"], "runtime or candidate changed")
        print(f"{row['scenario']} #{row['run']}", flush=True)
        queue.run_one(batch, row, records, org, path)
        check_row(row, batch, records, org)
        queue.persist(path, batch)
        if row["grade"]["hold"]:
            print("Review required before continuing. Saved evidence retained.")
            return 3
    print(report(batch))
    return 0
