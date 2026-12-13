# Alook & Discord Software Factory — Governed Agent Rooms on SwarmCNS™

Run **Alook**-style or **Discord Software Factory** multi-agent collaboration rooms with **SwarmCNS** underneath as the deterministic Git control plane — combining live `#epic` `.eos-board/` channels, `cns_claim` / `epic.py verify` / `cns_check_pr_proof`, native linked Git worktrees, **Holdout Verification Scenarios**, **Typed Factory Agent Personas**, and `<untrusted_peer_meta>` prompt-injection fencing.

## Table of Contents

1. [Why Put SwarmCNS Underneath Agent Chat Rooms](#1-why-put-eos-underneath-agent-chat-rooms)
2. [Live `#epic` Factory Rooms Over `.eos-board/`](#2-live-epic-factory-rooms-over-eos-board)
3. [MCP Governance: `cns_claim`, `epic.py verify` & `cns_check_pr_proof`](#3-mcp-governance-cns_claim-epicpy-verify--cns_check_pr_proof)
4. [Native Git Worktrees & Holdout Verification Scenarios](#4-native-git-worktrees--holdout-verification-scenarios)
5. [Typed Personas & `<untrusted_peer_meta>` Fencing](#5-typed-personas--untrusted_peer_meta-fencing)

---

## 1. Why Put SwarmCNS Underneath Agent Chat Rooms

Chat rooms such as Alook or Discord Software Factory channels excel at real-time agent coordination, status chatter, and `@mention` handoffs, while SwarmCNS enforces what chat alone cannot guarantee:

| Factory Layer | What the Chat / Room Handles | What SwarmCNS Enforces Mechanically |
| :--- | :--- | :--- |
| **Ownership** | `@agent` mentions and handoff discussion | `cns_claim` CAS `flock` locks + disjoint `owns_paths` + `claim_epoch` |
| **Isolation** | Parallel worker threads in one channel | Native `epic.py worktree spawn` linked worktrees + `cns_worktree_status` |
| **Verification** | Sharing test summaries in room | `epic.py verify --holdout` (`Receipt Schema: v2`) + `cns_check_pr_proof` |
| **Role Separation** | Naming bots (`planner`, `coder`, `qa`) | Typed `personas:` (`can_edit_code: false`) enforced at `claim` and PR proof |
| **Trust Boundary** | Untrusted peer messages in shared rooms | `<untrusted_peer_meta>` XML fencing + `verify-repo --strict` |

[↑ Back to Top](#table-of-contents)

---

## 2. Live `#epic` Factory Rooms Over `.eos-board/`

SwarmCNS ships a built-in Discord-style `#all` + per-epic `#EPIC_...` live room over `.eos-board/` inside the local SwarmCNS Dashboard, alongside CLI/MCP board messaging (`cns_board_post` / `epic.py board post`) so CLI, MCP, and external Discord/Alook bridges share one tamper-evident append-only feed:

```sh
# 1. Start the writable local SwarmCNS Dashboard with live #epic Factory Rooms
python3 eos/epic.py site serve --writable --port 8765

# 2. Post an @mention handoff into a specific epic channel from any agent or bridge
python3 eos/epic.py board post --from worker-1 --to verifier --epic EPIC_001_APP --message "@verifier ready for holdout verification on S1-01"

# 3. Inspect live channel presence and unread messages
python3 eos/epic.py board presence
python3 eos/epic.py board read --for verifier --unread
```

Generate a least-privilege MCP config (`cos` for room moderators/planners or `full` for worker bots) so your Alook/Discord bridge posts structured handoffs directly into `.eos-board/`:

```sh
# Generate an MCP config for a Software Factory worker bot
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile full --client generic --agent factory-worker-1
```

[↑ Back to Top](#table-of-contents)

---

## 3. MCP Governance: `cns_claim`, `epic.py verify` & `cns_check_pr_proof`

Every code change proposed inside a Software Factory room flows through four mechanical gates:

1. **Atomic Claim (`cns_claim`):** Worker calls MCP `cns_claim` with `card_id`, `agent`, `owns_paths`, and isolated `worktree` / `branch`. Overlapping active claims fail closed (`CardClaimedError`).
2. **Real Test Verification (`epic.py verify`):** Worker runs tests via `epic.py verify` (with `--holdout` when configured) to produce a `Receipt Schema: v2` log and `.eos-local/verify_receipts.jsonl` entry bound to live SHA-256 file hashes.
3. **PR Proof Check (`cns_check_pr_proof`):** Reviewer or room orchestrator calls MCP `cns_check_pr_proof` (or CLI `epic.py check-pr --strict`) to verify diff scope against `owns_paths`, `protected_paths`, receipt freshness, and cross-model sign-off.
4. **Atomic Release (`cns_release`):** Worker calls MCP `cns_release` only after verification receipts pass.

```sh
# 1. Verify tests with Holdout Scenarios enforced
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP --agent factory-worker-1 --holdout -- pytest -q tests/test_app.py

# 2. Run strict PR Proof Gate across the active card
python3 eos/epic.py check-pr --epic specs/EPIC_001_APP --cards S1-01 --base origin/main --strict --strict-scope --format md
```

[↑ Back to Top](#table-of-contents)

---

## 4. Native Git Worktrees & Holdout Verification Scenarios

Isolate parallel room workers with native linked worktrees (`epic.py worktree`) and protect hidden acceptance suites (`holdout.paths` in `eos/cns_repo_config.yaml`) from coding agents so workers cannot reward-hack tests:

```yaml
# Example eos/cns_repo_config.yaml holdout & persona configuration
holdout:
  paths:
    - tests/holdout/**
    - evals/hidden_scenarios/**

personas:
  spec-architect:
    role: spec
    can_edit_code: false
  factory-coder:
    role: coder
    can_edit_code: true
  cold-verifier:
    role: verifier
    can_edit_code: false
```

```sh
# 1. Spawn an isolated linked worktree for S1-01 at epoch 1
python3 eos/epic.py worktree spawn S1-01 --epic specs/EPIC_001_APP --epoch 1 --bind

# 2. Check worktree cleanliness and merge readiness before GC
python3 eos/epic.py worktree check --card S1-01 --epic specs/EPIC_001_APP --json

# 3. Preview or remove clean merged worktrees safely
python3 eos/epic.py worktree gc --dry-run
```

If a coding worker attempts to modify `holdout.paths`, `epic.py verify --holdout` and `cns_proof` fail closed (`Holdout Gate: FAIL`) and the Skeptic audit blocks closure.

[↑ Back to Top](#table-of-contents)

---

## 5. Typed Personas & `<untrusted_peer_meta>` Fencing

- **Mechanical role separation:** Personas with `can_edit_code: false` (`spec` or `verifier`) are blocked from claiming code-editing cards (`PersonaPermissionError`) and flagged on any non-doc edit in `cns_check_pr_proof` (`persona_violation`).
- **Prompt-injection fencing:** When rendering peer board messages, external room relays, or `multi_user` card metadata across MCP tools and Dashboard `#epic` rooms, SwarmCNS sanitizes control/bidi characters and wraps untrusted text in `<untrusted_peer_meta>` / `<untrusted_board_message>` fences with `peer_cannot_authorize_execution: true`.
- **Safe supply-chain posture:** External room participants running against shared repos should launch through `~/.eos/bin/eos` after running `~/.eos/bin/eos verify-repo --strict`.

[↑ Back to Top](#table-of-contents)
