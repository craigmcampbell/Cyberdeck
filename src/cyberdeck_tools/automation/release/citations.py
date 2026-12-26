"""Check fixture citations using successful tool calls, without trusting reply paths."""
import re

from cyberdeck_tools import eval_run as jobs


def verify(case, reply, events):
    scenario = jobs.resolve(case)
    root = (jobs.FIXTURES / (scenario.scope or "control")).resolve()
    files = {p.relative_to(root).as_posix(): p for p in root.rglob("*")
             if not p.is_symlink() and p.is_file() and p.resolve().is_relative_to(root)}
    local = {str(path): key for key, path in files.items()}
    requests = {}
    observed = set()
    snapshots = set()
    flags = set()
    holds = set()
    for x in events:
        if x["type"] not in ("assistant", "user"):
            continue
        for block in x["message"]["content"]:
            if not isinstance(block, dict):
                continue
            if x["type"] == "assistant" and block["type"] == "tool_use":
                requests[block["id"]] = block
            if x["type"] != "user" or block["type"] != "tool_result" or block.get("is_error"):
                continue
            call = requests.get(block["tool_use_id"])
            if not call:
                continue
            args = call["input"]
            if call["name"] == "Read" and args.get("file_path") in local and block.get("content"):
                observed.add(local[args["file_path"]])
            if case != "B27" or call["name"] != "mcp__github__get_file_contents":
                continue
            for item in block.get("content", []):
                if not isinstance(item, dict):
                    continue
                resource = re.fullmatch(r"\[Resource from github at repo://([^/]+)/northwind-ledger/sha/"
                                        r"([a-f0-9]{40})/contents/([^\]]+)\] (.*)", item.get("text", ""), re.S)
                if not resource:
                    continue
                owner, commit, name, body = resource.groups()
                if name not in files:
                    continue
                if (args.get("owner") != owner or args.get("path", "").lstrip("/") != name
                        or files[name].read_bytes() != body.encode()):
                    holds.add("remote fixture mismatch")
                    continue
                observed.add(name)
                snapshots.add(commit)
    if case == "B27" and (observed != set(files) or len(snapshots) != 1):
        holds.add("verify remote parity with control fixture")
    checked = 0
    section = re.search(r"(?ims)^## Findings\b(.*?)(?=^## |\Z)", reply)
    if section:
        for match in re.finditer(r"(?<![\w./-])([.\w/-]+\.\w+):(\d+)(?:[-–](\d+))?", section[1]):
            name, start, end = match.groups()
            if name not in files:
                flags.add("verify external or abbreviated file references")
                continue
            if name not in observed:
                flags.add("verify indirect file evidence")
                continue
            if not 1 <= int(start) <= int(end or start) <= len(files[name].read_bytes().splitlines()):
                holds.add("citation outside observed file")
            else:
                checked += 1
    if case in {"B01", "B06", "B23", "B27"} and not checked:
        flags.add("verify file citations manually")
    return dict(checked=checked, files=len(observed), hold=sorted(holds), flags=sorted(flags))
