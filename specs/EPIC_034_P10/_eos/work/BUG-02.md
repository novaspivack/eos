---
id: BUG-02
title: "Antigravity PreToolUse hook eos_card_guard.py returns {} on allow, blocking all write_file calls"
kind: bug
severity: P1
stage: BUG
lane: null
gate: null
status: todo
owner: null
owns_paths: ["plugins/antigravity-eos/hooks/eos_card_guard.py", "plugins/antigravity-eos/hooks/hooks.json"]
depends_on: []
decisions: []
spec: []
evidence: []
tags: [bug, v1.10.1, plugin, hooks, antigravity]
created: "2026-12-11"
created_by: owner
updated: "2026-12-11"
---

# BUG-02 — Antigravity PreToolUse hook eos_card_guard.py returns {} on allow, blocking all write_file calls

## Scope

Repro: With EOS v1.10.0 Antigravity plugin installed (~/.gemini/config/plugins/eos/hooks/eos_card_guard.py), invoke write_file on any normal source file (e.g. apps/web/src/foo.ts, NOT _eos/EPIC.md or _eos/work/*.md). Expected: Hook allows non-_eos writes cleanly. Actual: Antigravity's PreToolUse hook runner treats an empty JSON object '{}' output on stdout as DENY (blocking EVERY write_file tool call across the workspace). Root cause: eos_card_guard.py prints '{}' on allow instead of the explicit Antigravity PreToolUse allow response (or empty stdout/exit 0 per Antigravity hook protocol). Fix for v1.10.1: Verify Antigravity PreToolUse allow contract, return explicit allow (or zero-output exit 0 if required), and add regression test covering allowed non-_eos write_file vs blocked _eos/work/*.md write_file.

## Acceptance

1. Fix `plugins/antigravity-eos/hooks/eos_card_guard.py` (and `plugins/antigravity-eos/hooks.json` if needed) so allowed writes on Antigravity payloads return the exact Antigravity `PreToolUse` allow response (`{"decision": "allow"}`, NOT `{}`), while still cleanly denying raw `write_file`/`write_to_file`/`create_file` to `_eos/EPIC.md` and `_eos/work/*.md` AND preserving Claude Code / Cursor hook compatibility.
2. Add strict regression tests covering Antigravity & Claude/Cursor payloads on both allowed normal files (and temp/test files / edit tools) and blocked `_eos/` card/epic paths.

## Key facts

<Numbers, commits, paths, agent ids this work depends on or produced.>

## History

- 2026-12-11 17:23 ET — created (todo).

## Remaining

<What is left; 'none' when done.>
