# ADR-0008 — Python Tooling
Status: Proposed
Date: 2026-12-05

## Context
Cyberdeck design rounds and v0.1 learning project.

## Decision
Python 3.12+, uv, PyYAML and pytest for utilities.

## Alternatives
Shell-only is brittle for YAML; TypeScript adds tooling complexity.

## Consequences
Minimal dependencies; lock and test during M1; no runtime service.
