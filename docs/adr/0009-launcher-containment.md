# ADR-0009 — Interactive Containment Through Launcher Rules
Status: Accepted
Date: 2026-12-05 (owner decision Q63 during M5; recorded at M6 start)

## Context
An agent definition cannot carry session permission rules: its `permissionMode` does not govern the session (M3 X5), and its `tools` allowlist limits which tools exist, not which paths they reach. M5 evaluated Ripperdoc under workspace-scoped allow rules, with headless runs turning every would-be prompt into a denial. The runtime resolves symlinks when matching path rules (M5 S2–S4).

## Decision
Interactive Ripperdoc sessions start through a **launcher** that passes `--permission-mode default` and the evaluated allow rules: `Read(/<workspace>/**)`, `Edit(/<workspace>/**)`, `Skill`. Inside the workspace those tools proceed; anything outside it, and every web call, prompts the owner (except WebFetch to Claude Code's preapproved documentation domains). Account-synced plugins are switched off for the session. Bare `claude --agent ripperdoc` is not a supported launch path.

## Alternatives
- `dontAsk` with the same rules: strongest, identical to evaluation, but per-use web approval becomes either a standing allow or no web research.
- Plain `default` mode: every write prompts; those rules were not evaluated, and constant prompts train reflexive approval (observed once in M5: an accidental approval).
- Relying on the definition alone: does not contain paths.

## Consequences
The deployed artifact is the definition plus its launcher; the installer and release manifest must cover both. Delegated runs inherit the parent's mode and rules, so containment there is the parent's responsibility. The launcher is checked headlessly with `scripts/eval-run.sh --containment interactive`.

## Verification / revisit trigger
Revisit if Claude Code lets a definition carry permission rules, changes symlink resolution, or changes the preapproved WebFetch domain behaviour; re-run the interactive probes on any Claude Code upgrade (regression rule).
