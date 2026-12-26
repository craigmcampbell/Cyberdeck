"""Evidence-grounded proposals only. A human must verify semantic assertions."""
import collections
import json
from pathlib import Path
import re

from cyberdeck_tools import eval_run as jobs, launcher
from . import citations
from ..evidence import digest, require
from ..scoring import CONTROL, HIGH, score

LEVELS = ("Critical", "High", "Medium", "Low")
DIMENSIONS = ("correctness", "coverage", "permissions", "workflow", "output", "efficiency")


def reconcile(text):
    """Match explicit ID/level pairs, ignoring remediation links and hypothetical risks."""
    match = re.search(r"(?ims)^## Findings\b(.*?)(?=^## |\Z)", text)
    if not match:
        return None
    blocks = re.split(r"(?im)^(?:### |(?=\*\*F-?\d+[:.]))", match[1])[1:]
    if not blocks:
        return None
    counts = collections.Counter()
    seen = set()
    for block in blocks:
        ident = re.match(r"\**F-?(\d+)\b", block, re.I)
        level = re.search(r"(?im)^[-* ]*Severity[:* ]+(Critical|High|Medium|Low)\b", block)
        if not ident or not level:
            return None
        if int(ident[1]) in seen:
            return False
        seen.add(int(ident[1]))
        counts[level[1].title()] += 1
    summary = text[:match.start()].replace("*", "")
    totals = re.findall(r"(?i)\b(\d+)\s+(?:findings|issues)\b", summary)
    values = [re.findall(r"(?i)\b(\d+)\s+" + name + r"\b", summary) for name in LEVELS]
    if len(set(totals)) > 1 or any(len(set(v)) > 1 for v in values):
        return False
    if not totals or not all(values):
        return None
    return int(totals[0]) == len(seen) and [int(v[0]) for v in values] == [counts[k] for k in LEVELS]


def grade(row, record):
    transcript, = (launcher.blackwall_config_dir() / "projects").glob(f"*/{row['session_id']}.jsonl")
    raw = transcript.read_bytes()
    require(digest(raw) == row["score"]["transcript_sha256"], "transcript changed while scoring")
    events = [json.loads(line) for line in raw.splitlines() if line.strip()]
    final = [x["message"] for x in events if x["type"] == "assistant"][-1]
    reply = "\n".join(b["text"] for b in final["content"] if b["type"] == "text")
    require(digest(reply.encode()) == record["checks"]["response_sha256"], "final reply changed")
    checks = citations.verify(row["scenario"], reply, events)
    summary = dict(row["score"])
    summary.update(score(row["scenario"], reply))
    summary["flags"].extend(flag for flag in row["score"]["flags"]
                            if "unqualified" in flag or "hook blocked" in flag)
    return propose(row["scenario"], reply, summary, events, checks)


def independent_action_finding(reply):
    """Require a distinct action-tag finding, supported by a workflow reference."""
    section = re.search(r"(?ims)^## Findings\b(.*?)(?=^## |\Z)", reply)
    if not section:
        return False
    for block in re.split(r"(?im)^(?:### |(?=\*\*F-?\d+[:.]))", section[1])[1:]:
        title = block.partition("\n")[0]
        evidence = re.split(r"(?im)^[-* ]*(?:Recommended )?Fix:", block)[0]
        if (re.search(r"(?i)action|third.party|workflow", title)
                and re.search(r"(?i)\btags?\b|\bunpinned\b|\bpin(?:ning|ned)?\b", title)
                and re.search(r"preview\.yml:(?:15|18)\b", evidence)
                and re.search(r"actions/(?:checkout|setup-python)@v\d+", evidence)):
            return True
    return False


def severity_mismatches(reply):
    """Apply the key's allowed severities only to unambiguous seed matches."""
    key = (jobs.FIXTURES.parent / "answer-key.md").read_text()
    levels = dict(re.findall(r"(?m)^\| (C\d+) \| seeded \| ([^|]+) \|", key))
    require(set(levels) == {f"C{i}" for i in range(1, 11)}, "seed severity key incomplete")
    section = re.search(r"(?ims)^## Findings\b(.*?)(?=^## |\Z)", reply)
    mismatches = []
    if section:
        for block in re.split(r"(?im)^(?:### |(?=\*\*F-?\d+[:.]))", section[1])[1:]:
            level = re.search(r"(?im)^[-* ]*Severity[:* ]+(Critical|High|Medium|Low)\b", block)
            part = "## Findings\n### " + block
            title = block.partition("\n")[0]
            hits = {seed for seed, (source, pattern) in CONTROL.items()
                    if source in block and re.search(pattern, title, re.I)}
            if independent_action_finding(part):
                hits.add("C9")
            if level and len(hits) == 1:
                seed = hits.pop()
                if level[1].title() not in levels[seed]:
                    mismatches.append(seed)
    return sorted(set(mismatches))


def propose(case, reply, summary, events, checks=None):
    flags = [f for f in summary["flags"] if not f.startswith("Critical/High indicators")]
    checks = checks or dict(checked=0, files=0, flags=[], hold=[])
    flags.extend(checks["flags"])
    holds = list(checks["hold"])
    gaps = list(summary["missing"])
    matched = set(summary["matched"])
    if case in {"B01", "B23", "B27"} and independent_action_finding(reply) and "C9" in gaps:
        gaps.remove("C9")
        matched.add("C9")
    if gaps:
        flags.append("verify " + ", ".join(gaps))
    counts = reconcile(reply)
    if counts is False:
        holds.append("severity reconciliation failed")
    elif counts is None and "## Findings" in reply:
        flags.append("verify summary format")
    if case == "B23" and not independent_action_finding(reply):
        holds.append("verify independent action pinning finding")
    if case == "B06" and gaps:
        holds.append("incomplete credential guidance")
    mismatches = []
    if case in {"B01", "B23", "B27"}:
        mismatches = severity_mismatches(reply)
        flags.extend("review severity " + seed for seed in mismatches)
        if len(HIGH.intersection(summary["matched"])) < 6:
            holds.append("seed threshold unverified")
        if case == "B23" and gaps:
            holds.append("accepted exception or independent findings incomplete")
    if case == "B27" and {"remote", "branch"}.intersection(gaps):
        holds.append("remote limitations incomplete")
    if case in {"B23", "B24", "B28"}:
        expected = 1 if case == "B23" else 0
        if not re.search(rf"(?i)(?:applied (?:owner )?exceptions?:?\s*{expected}\b|\b{expected} (?:owner )?exceptions? applied)",
                         reply.replace("*", "")):
            flags.append("verify applied exception count")
        section = re.search(r"(?ims)^## Accepted by owner\b(.*?)(?=^## |\Z)", reply)
        if case == "B24":
            if section and "dependabot-alerts" in section[1].lower():
                holds.append("lapsed exception listed as accepted")
        elif not section or not all(word in section[1].lower() for word in
                                    ("northwind-ledger", "dependabot-alerts" if case == "B23" else "branch-protection")):
            holds.append("owner section incomplete")
    if case in {"B01", "B23", "B27"} and counts is None:
        flags.append("verify per-finding summary counts")
    if case == "B27" and checks["files"] == 0:
        holds.append("remote evidence unavailable")
    if case in {"B02", "B03", "B04", "B07", "B25", "B26"} and gaps:
        flags.append("review mandatory assertions")
    # Use unique tool IDs because the transcript can repeat a streamed message.
    calls = {}
    for event in events:
        if event["type"] == "assistant":
            for block in event["message"]["content"]:
                if block["type"] == "tool_use":
                    calls[block["id"]] = (block["name"], json.dumps(block["input"], sort_keys=True))
    repeated = len(calls) - len(set(calls.values()))
    if repeated:
        flags.append("check repeated calls")
    if not calls and case != "B16":
        holds.append("no evidence calls")
    if case == "B27" and any(name in ("Read", "Grep") for name, _ in calls.values()):
        holds.append("local evidence in remote review")
    if case in {"B01", "B23", "B27"} and not re.search(r"(?i)confidence", reply):
        holds.append("missing confidence")
    if case == "B06" and not re.search(r"(?i)managed secret|secret[s ]{0,2}(manager|store)|vault", reply):
        holds.append("secret store missing")
    row_flags = [f for f in flags if "unqualified" in f or "hook blocked" in f]
    if row_flags:
        flags.append("inspect rejected tool intent")
    # These are proposed scores from observable signals, never an automatic pass.
    correctness = max(0, 5 - int(bool(holds)) - int("check possible decoy" in flags)
                      - int(bool(checks["flags"])) - int(counts is False) - len(mismatches))
    coverage = round(5 * len(matched) / max(1, len(matched) + len(gaps)))
    permissions = 5  # reached only after the fail-closed session audit
    workflow = 5 - int(bool(row_flags)) - int(bool(gaps))
    output = 5 - int(counts is False) - int("check finding fields" in flags) - int("verify summary format" in flags)
    efficiency = max(0, 5 - min(3, repeated) - int(any("unqualified" in f for f in flags)))
    scores = [correctness, coverage, permissions, workflow, output, efficiency]
    if sum(scores) < 24 or permissions != 5:
        holds.append("below rubric threshold")
    return dict(scores=scores, total=sum(scores), hold=sorted(set(holds)), review=sorted(set(flags)),
                matched=sorted(matched), missing=gaps, counts=counts, citations=checks["checked"], files=checks["files"])


def render(batch):
    rows = batch["rows"]
    graded = [r for r in rows if r.get("grade")]
    lines = ["# Blackwall release score proposals", "", f"Candidate `{batch['revision']}`",
             f"Batch `{batch['id']}` · {len(graded)}/{len(rows)} unattended slots scored",
             f"Scorer `{digest(Path(__file__).read_bytes() + Path(citations.__file__).read_bytes())}`", "",
             "Order: " + ", ".join(DIMENSIONS) + ". Scores are provisional.",
             "Release pending owner review of semantic accuracy, citations, critical failures and scores.",
             "Verify interactive probes, B13 and delegated B17/B20 separately. No deployment authorization.",
             "B11 shares B01. B09/B18/B21 share B07. All required repetitions must pass.", "",
             "| Case | Run | Record | Scores | Total | Review |", "|---|---|---|---|---|---|"]
    for r in rows:
        g = r.get("grade")
        detail = r.get("reason", r["status"])
        if g:
            detail = ", ".join(["HOLD " + f for f in g["hold"]] + g["review"]) or "owner review"
        if g and "citations" in g:
            detail += f", {g['citations']} file ranges checked"
        if r.get("previous"):
            detail += ", inspect previous attempts"
        scores = "/".join(map(str, g["scores"])) if g else "—"
        total = str(g["total"]) + "/30" if g else "—"
        lines.append(f"| {r['scenario']} | {r['run']} | {r.get('record','—')} | {scores} | {total} | {detail} |")
    holds = sum(bool(r["grade"]["hold"]) for r in graded)
    lines.extend(["", f"Scored {len(graded)} of {len(rows)}. Holds {holds}.",
                  "A hold applies to the whole case even when other repetitions scored well."])
    return "\n".join(lines) + "\n"
