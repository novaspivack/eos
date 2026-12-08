---
id: IDE-06
title: "Support alphaXiv/OpenResearch (orx) integration via MCP + evidence snapshots & optional outreach"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_017_ECO/S2-02"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, integration, openresearch, mcp, research]
external_refs: ["https://github.com/alphaXiv/OpenResearch"]
created: "2026-12-07"
created_by: owner
updated: "2026-12-08"
---

# IDE-06 — Support alphaXiv/OpenResearch (orx) integration via MCP + evidence snapshots & optional outreach

## Scope

Support clean, complementary interoperability with [alphaXiv/OpenResearch](https://github.com/alphaXiv/OpenResearch) (`orx`) without competing against `orx`'s local GPU experiment tree or `orx-swarm` Director:

1. **Clear layer boundary:** `orx` owns literature search (alphaXiv/bioRxiv/PubMed), local SQL experiment trees, GPU compute dispatch (Slurm/K8s/Modal/Ray/HF Jobs), and per-run worktree swarms; **EOS** owns Git-versioned project specs, append-only architectural/scientific rulings (`DECISIONS.md`), SHA-256 hash-bound evidence & paper-claim provenance (`stale --strict`, `epic.py snapshot`, `_eos/audit/claims.yaml`), optional `lean`/`theory` modules, and multi-human serverless Metaswarm governance.
2. **MCP bridge (works today):** Because `orx` drives Claude Code, Codex, Antigravity, Cursor, and OpenCode, document registering `~/.eos/bin/eos mcp serve --profile cos` alongside `orx` (and optionally add an `--client openresearch` preset in `eos mcp config` if `orx` exposes user MCP server config).
3. **Artifact-to-evidence pinning recipe:** Document (or add a lightweight zero-dep helper/recipe for) pinning winning `orx` run outputs (`artifacts/*.json`, CSVs, figures) via `epic.py snapshot` so any newer training run or code edit automatically marks dependent paper claims and cards stale.

### Potential Outreach Post / Reply Draft (For Review Before Posting)

> Love what the `@alphaXiv` team is building with **OpenResearch (`orx`)** for local GPU experiment trees and research swarms.
>
> If anyone is pairing `orx` with larger codebases, multi-researcher repos, or paper drafts, **EOS (Epic Operating System)** complements it cleanly via MCP (`eos mcp serve --profile cos`) — zero overlap with `orx-swarm`:
> - `orx` runs your GPU experiments, literature loops, and local experiment tree
> - EOS gives the surrounding Git repo append-only decisions (`DECISIONS.md`), SHA-256 evidence & paper-claim freshness (`stale --strict` + `epic.py snapshot` when winning metrics change), optional Lean 4 proof swarms, and multi-human coordination over signed Git refs
>
> Happy to add an official `OpenResearch + EOS` integration guide or `orx` preset if helpful! https://github.com/novaspivack/eos

## Acceptance

- Revisit trigger: maintainer decides to prioritize OpenResearch ecosystem integration or receives interest from the alphaXiv / OpenResearch community.
- When promoted to an active epic: publish an `OpenResearch + EOS` handbook section / recipe (MCP setup + `epic.py snapshot` pinning of `orx` artifacts), add any `eos mcp config` preset + unit tests if applicable, and verify `pytest -q` and `validate --strict` pass cleanly.

## Key facts

- Inspected `alphaXiv/OpenResearch` (`README.md`, `SKILL.md`, `SYSTEM_PROMPT.md`, `agent-skills/orx-swarm/SKILL.md`): local-first Rust app (`orx up`) backed by local SQL DB + per-agent Git worktrees driving Claude Code, Codex, OpenCode, Cursor, and Antigravity.
- `orx` `SYSTEM_PROMPT.md` instructs agents to use `orx` delegation/status internally, so EOS should integrate as the outer Git-native memory/governance/evidence-freshness layer via MCP (`cos`/`readonly`) rather than duplicating `orx-swarm`.

## History

- 2026-12-07 11:35 ET — created (deferred).
- 2026-12-08 00:44 ET — status deferred → moved. Promoted into EPIC_017_ECO/S2-02 for EOS v1.2.0 release

## Remaining

- Maintainer review of whether to promote the integration guide/preset and whether to post the outreach message above.
