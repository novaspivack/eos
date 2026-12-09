# 028_000_V17 — Master Orchestration: EOS `v1.7.0` Autopilot Safety Kernel, Zero-Token Reactive Reflex Tree, Admitted Skill & Rule Library, Native EOS ACP Adapter, Opt-In `modules/autopilot/` & `<= 5s` Global Kill-Switch

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md`.
> **Release Scope:** Minor release **`v1.7.0`** (100% Free / AGPL-3.0 OSS, zero LLM SDKs, zero network runtime dependencies in core, zero arbitrary dynamic `importlib` plugin loading). Supersedes `EPIC_026_AUT` deferred Part B into a single unified 3-wave DAG (`12` strictly disjoint cards).

## Goal

Ship **EOS `v1.7.0`** separating **Layer 1 (Immutable Mechanical Safety Kernel)** from **Layer 2 (Opt-In Local Autopilot & Pluggable Middleware SPI)** across six formally verified pillars:

1. **Layer-1 Immutable Autopilot Safety Kernel (`framework/eos_autopilot_kernel.py`):** Declarative `allow:`/`deny:` lattice monotonically clamped by `master_policy.yaml` + `protected_paths` + `holdout.paths` (default-deny); Green (`<60%`) → Amber (`60–80%`) → Orange (`80–95%`, freeze new launches) → Red (`>=100%`, hard halt) budget pacing; symmetric Positive+Negative `ResultsLedger` (`.eos-local/results_ledger.json`, `0o600`); strict short-term vs. long-term memory decoupling (`StartupContextMiddleware`); and out-of-process stdio JSON-RPC Composable Middleware Open Plugin SPI (`on_wakeup -> before_tool -> after_tool -> on_obstacle -> on_finish`, declared strictly in gitignored local policy).
2. **Zero-Token Local Reactive Reflex Tree (`framework/eos_reflex.py`):** Expands `v1.6.0` `eos_triggers.py` into `$0` local deterministic reflexes waking LLMs ONLY on `addressed`, `failed`, or `approval`, gated by `evaluate_reflex_dispatch_gate()` (`board_paused`, budget band `green|amber`, cooldown, `hop_count < max_reflex_hops`, `trust_tier != unverified_peer`, atomic slot cap).
3. **Admitted Skill & Rule Library (`framework/eos_skills.py`):** Separates raw observations (`.eos-local/skill_observations.json`, `0o600`) → `verify` → `eos_bakeoff` improvement proof → SHA-256-pinned `epic.py skills admit`, hard-barred from mutating `master_policy.yaml`, `protected_paths`, or Layer-1 gates, with `eos_trust` trap scanning.
4. **Native EOS ACP (Agent Client Protocol) Adapter (`framework/eos_acp.py`, `epic.py acp serve`):** Pure-stdlib JSON-RPC stdio ACP server for Zed and ACP editors alongside MCP, reusing `eos_mcp.py` framing and enforcing `evaluate_mcp_resource_gate()` + `evaluate_mcp_tool_gate()` + `exclude_private` + `<untrusted_*>` fencing.
5. **Opt-In `modules/autopilot/` & Local Agent Registry + `<= 5s` Global Kill-Switch (`modules/autopilot/`, `framework/eos_board.py`, `framework/eos_device.py`):** Progressive `basic`/`engineer` profiles (`~/.eos/autopilot_profiles/`), isolated `eos_worktree` dispatch + `eos rewind` on stall/failure, `5s` watchdog (`SIGTERM -> 5s -> SIGKILL` via `os.killpg` + `board pause` + archive-before-reset), scrubbed child env (zero `GH_TOKEN`/`SSH_AUTH_SOCK`/`git push`/human-only escapes).
6. **Formal Verification & `$0` Sim-Lab Autopilot Gate:** `5` new auto-exported Lean 4 `decide` modules (`31 -> 36`, `0 sorry`, `0 axiom`), `1` new bounded TLA+ model (`EOSAutopilotKillSwitch.tla`, `6` models / `12` configs), extended AST/static-export/lock ratchets, seeded chaos fuzzing, 14-language RTL Dashboard UI (including `modules.autopilot`), and full `docs/RELEASE_PLAYBOOK.md` Gates 0–6 verification.

## Wave & Disjoint Ownership Plan (12 Cards, 3 Waves)

| Wave | Cards | Focus | Gate |
| :--- | :--- | :--- | :--- |
| **Wave 1A** | `S1-01`..`S1-04` | Pure-stdlib `eos_autopilot_kernel.py`, `eos_reflex.py`, `eos_acp.py`, `eos_skills.py` | `G1` |
| **Wave 1B** | `S1-05`, `S1-06` | Opt-in `modules/autopilot/` + Agent Registry (`presence.json`), `<= 5s` Kill-Switch & Budget-Band Hooks | `G1` |
| **Wave 2** | `S2-01`, `S2-02`, `S2-03` | CLI/Config/Trust/Installers (`KNOWN_MODULES += "autopilot"`), MCP + `DOC-17` + `$0` Sim-Lab Autopilot Cycle, and 14-Language RTL Dashboard UI | `G2` |
| **Wave 3** | `S3-01` -> `S3-02` -> `S3-03` | 5 Lean 4 Matrices (`31 -> 36`) + `EOSAutopilotKillSwitch.tla` + Ratchets/Chaos -> `v1.7.0` Manifests/Docs/33rd Handbook/14 `docs/i18n/` -> Cold `@verifier` (`0 P0/P1/P2`), Live Chrome Visual QA & Gate 5–6 Release | `G3` |
