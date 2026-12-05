# Permissions standard
Capability levels describe intent ([capabilities.md](capabilities.md)); permissions are the actual tool grants and runtime controls. This standard governs the latter.

## Requirements
- Every spec has a **permissions table** with one row per tool: action, path/resource scope, data sensitivity, side effects (write/execute/network), approval required, prohibited targets, enforcement.
- Each row is justified by a listed capability level.
- Least privilege. Tool allowlists are not path sandboxing: state how scope is actually enforced (permission rules, sandbox, hooks) or mark enforcement `unverified`.
- A spec cannot reach `validated` while any row's enforcement is `unverified`.
- Test effective permissions in both interactive (primary agent) and delegated (subagent) sessions; they can differ.
- Never grant broad shell or external mutations because a skill requests it.

References: https://code.claude.com/docs/en/permissions and https://code.claude.com/docs/en/sub-agents. Verify against the installed Claude Code version recorded in dependencies.yaml.
