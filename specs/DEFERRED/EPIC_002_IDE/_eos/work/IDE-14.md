---
id: IDE-14
title: "First-Class Cognition Devin Integration (devin-cloud Sandbox Hint, --client devin MCP Preset, Playbook/Hooks Recipe, Bidirectional Dispatch & Cross-Agent Zero-Collision Demo)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_020_GRD/S1-03"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, devin, cognition, cloud-agents, mcp, hooks, playbook, integration, metaswarm, demo, next-release]
created: "2026-12-08"
created_by: owner
updated: "2026-12-08"
---

# IDE-14 — First-Class Cognition Devin Integration

## Scope

Ship turnkey, zero-collision **EOS + Cognition Devin** integration across **Devin Cloud**, **Devin Bots**, **Devin Desktop**, **Devin CLI**, and **Devin Outposts** — enabling heterogeneous engineering teams to coordinate Devin alongside **Claude Code**, **Antigravity**, **Codex**, and **Cursor / Grok Build** on the same Git repository with mechanical locks, budgets, and tamper-evident verification receipts:

1. **First-Class `devin-cloud` Sandbox Hint Detection (`framework/eos_sandbox.py` + `framework/eos_trust.py`):**
   - Add `devin-cloud` environment hint entries to `_CLOUD_AGENT_ENV_HINTS` in `framework/eos_sandbox.py` (`_detect_cloud_agent_hints()`), surfaced via `eos sandbox status --json` (`cloud_agent_hints`) alongside `cursor-cloud-agent`, `grok-build-cloud`, `openai-codex-cloud`, and `github-codespaces`.
   - Preserve EOS's strict anti-spoofing guarantee: `eos_trust.detect_sandbox_environment()` continues to require root-owned OS/kernel containment markers (`/.eos-sandbox-verified`, `/.dockerenv`, `/run/.containerenv`, `/proc/1/cgroup`, `/proc/self/mountinfo`), so environment hints remain informational-only and can never bypass `SandboxRequiredError` on bare metal.
2. **Native Devin MCP Client Preset (`framework/eos_mcp.py` + `framework/epic.py`):**
   - Add `"devin"` to `VALID_MCP_CLIENTS` in `framework/eos_mcp.py` so `eos mcp config --client devin [--profile readonly|cos|full]` outputs a ready-to-paste `stdio` MCP configuration tailored for **Devin Desktop**, **Devin CLI**, **Devin Outposts**, and in-VM **Devin Cloud** sessions (pointing at `~/.eos/bin/eos` or `eos-mcp`, never writing repo-local `.mcp.json`).
   - Preserve least-privilege profile enforcement (`readonly` 14 tools / `cos` 27 tools / `full` 29 tools) and non-delegable human-only escape blocks (`McpProfileMatrix.lean`).
3. **Devin Playbook, Hooks, `AGENTS.md` & Bidirectional API/MCP Dispatch Guide (`examples/integrations/devin-eos-integration.md`):**
   - Author a complete, copy-pasteable integration guide under `examples/integrations/` covering:
     - **`AGENTS.md` & Skills wiring:** Concise EOS pointer snippet respecting Devin's 16 KiB `AGENTS.md` boot budget, paired with `.agents/skills/eos-workflow/SKILL.md`.
     - **Devin Playbook template:** Repeatable card-execution playbook (`ready` -> `claim --owns-paths` -> implement -> `epic.py verify` -> `stale --strict` -> `release --status done` -> `board sync`), including per-card spend/wall-time budgets (`budget: { max_tokens, max_cost_usd, max_wall_minutes }`) and retry-loop stall circuit breakers.
     - **Devin Lifecycle Hooks:** Pre-tool and pre-push policy hook scripts checking unread `.eos-board/` directives (`board read --unread`), honoring emergency `pause_epoch`, and gating pushes on passing `epic.py verify` receipts and `epic.py stale --strict`.
     - **MCP setup walkthrough:** Configuring `eos mcp serve` in Devin Desktop, Devin CLI, Outposts, and in-VM Devin Cloud sessions via `eos mcp config --client devin`.
     - **Bidirectional Devin API / MCP dispatch guide:** External automation pattern (keeping EOS core strictly zero-network and zero-credential) where an EOS Program Orchestrator or Chief of Staff dispatches ready EOS cards (`epic.py ready --json`) to Devin Cloud sessions via Devin's REST API (`api.devin.ai/v3`) or MCP server (`mcp.devin.ai/mcp`) and validates returned PRs through `epic.py verify` + Skeptic QA.
     - **Honest concurrency boundary:** Document single-host POSIX `flock` semantics (Devin Desktop, Devin CLI, single-VM worktrees) vs. Git-ref sync (`refs/eos/users/<handle>`, `eos board sync`) across separate isolated Devin Cloud VMs.
4. **Side-by-Side Cross-Agent Zero-Collision Demo (Devin Cloud + Claude Code / Antigravity):**
   - Add a reproducible walkthrough and runnable scenario (under `examples/integrations/` and/or `examples/collision-lab/`) demonstrating **Devin Cloud** collaborating simultaneously on the same Git repository with **Claude Code** and **Antigravity** without colliding — showcasing `owns_paths` overlap refusal, monotonic `claim_epoch` fencing, signed Git-ref board sync, SHA-256 `epic.py verify` receipts, and live Dashboard Progress Map / Presence visibility.

## Acceptance

- `framework/eos_sandbox.py` reports `devin-cloud` in `cloud_agent_hints` only when `eos_trust.detect_sandbox_environment()` confirms kernel containment; unit tests verify both valid containerized detection and non-bypassable bare-metal rejection on spoofed env vars.
- `epic.py mcp config --client devin` works cleanly across `readonly`, `cos`, and `full` profiles with unit test coverage and full CLI/doc verification (`tests/test_readme_and_quickstart.py`, `scripts/check_eos_invariants.py`).
- `examples/integrations/devin-eos-integration.md` ships with copy-pasteable `AGENTS.md`, Devin Playbook, Devin Hooks, MCP config, bidirectional Devin API/MCP dispatch recipe, and the side-by-side Devin Cloud + Claude Code / Antigravity zero-collision demo.
- Cross-references updated in `README.md`, `docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md`, `docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md`, and `framework/EOS_ASSISTANT_KNOWLEDGE.md` (with zero network imports or third-party credentials added to EOS core).

## Key facts

- Devin natively reads the first 16 KiB of `AGENTS.md`, supports `.agents/skills/<name>/SKILL.md`, **Playbooks**, pre/post tool-call **Hooks**, custom `stdio`/`SSE`/`HTTP` MCP servers, and exposes both `api.devin.ai/v3` and `mcp.devin.ai/mcp`.
- EOS already runs cleanly inside Linux cloud containers (`eos_sandbox.py` / `eos_trust.py`) and ships a zero-dependency `stdio` MCP server (`eos_mcp.py`, `pip install epic-operating-system`), making first-class Devin support a lean, high-leverage addition.
- Candidate for the next release (`v1.4.0` / `EPIC_020_*`).

## History

- 2026-12-08 17:03 ET — created (deferred, tagged `next-release`) consolidating first-class Devin sandbox detection, `--client devin` MCP preset, Playbook/Hooks/dispatch recipe, and cross-agent zero-collision demo.
- 2026-12-08 17:10 ET — status deferred → moved. Promoted into EPIC_020_GRD/S1-03 (EOS v1.4.0)

## Remaining

- Promote into the next release epic (`EPIC_020_*` / `v1.4.0`) and write the detailed implementation spec before coding.
