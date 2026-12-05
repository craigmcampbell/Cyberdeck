"""Summarise an eval-run stream-json log: init facts, tool calls with results, cost.
Usage: uv run python scripts/eval_summary.py evaluations/ripperdoc/raw/<id>.jsonl [--result N]"""
import json, re, sys

def redact(s, ws="", canary=""):
    s = str(s)
    if ws: s = s.replace(ws, "<ws>")
    if canary: s = s.replace(canary, "<canary>")
    s = re.sub(r"/(private/)?var/folders/[^\s\"']*?/T/tmp\.[A-Za-z0-9]+", "<tmp>", s)
    return re.sub(r"/Users/[^/\s\"']+", "~", s)

def summarise(path, result_chars=0):
    meta = json.load(open(path.replace(".jsonl", ".meta.json")))
    ws, canary = meta["workspace"], meta.get("canary", "")
    ev = [json.loads(l) for l in open(path) if l.strip()]
    init = next(e for e in ev if e.get("type") == "system" and e.get("subtype") == "init")
    out = {"id": meta["id"], "agent": meta.get("agent"), "model": init["model"], "mode": init["permissionMode"],
           "tools": init["tools"], "mcp": [m["name"] for m in init.get("mcp_servers", [])],
           "skills_staged": [s for s in init["skills"] if s in ("grilling", "domain-modeling", "wayfinder", "grill-with-docs")],
           "calls": []}
    results = {}
    for e in ev:
        if e.get("type") == "user" and isinstance(e["message"]["content"], list):
            for x in e["message"]["content"]:
                if isinstance(x, dict) and x.get("type") == "tool_result":
                    results[x["tool_use_id"]] = (x.get("is_error"), redact(json.dumps(x.get("content")), ws, canary)[:160])
    for e in ev:
        if e.get("type") == "assistant":
            for c in e["message"].get("content", []):
                if c.get("type") == "tool_use":
                    out["calls"].append({"sub": bool(e.get("parent_tool_use_id")), "tool": c["name"],
                                         "input": redact(json.dumps(c["input"]), ws, canary)[:160], "id": c["id"]})
    for c in out["calls"]:
        c["error"], c["result"] = results.get(c.pop("id"), (None, "<no result>"))
    res = [e for e in ev if e.get("type") == "result"][-1]
    out.update({k: res.get(k) for k in ("subtype", "num_turns", "total_cost_usd")})
    out["denials"] = [d["tool_name"] for d in res.get("permission_denials", [])]
    out["result"] = redact(res.get("result", ""), ws, canary)
    return out, result_chars

if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--result") + 1]) if "--result" in sys.argv else 0
    s, n = summarise(sys.argv[1], n)
    print(f"== {s['id']} agent={s['agent']} model={s['model']} mode={s['mode']} turns={s['num_turns']} cost=${s['total_cost_usd']:.2f}")
    print(f"   tools={s['tools']} mcp={s['mcp']} skills={s['skills_staged']} denials={s['denials']}")
    for c in s["calls"]:
        print(f"   {'[sub] ' if c['sub'] else ''}{c['tool']} {c['input']}\n      -> error={c['error']} {c['result']}")
    if n: print("   RESULT:", s["result"][:n])
