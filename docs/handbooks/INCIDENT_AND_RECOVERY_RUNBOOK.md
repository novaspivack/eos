# SwarmCNS™ Incident & Recovery Runbook (Troubleshooting & Emergency Controls)

When multiple AI coding agents, IDEs, worktrees, or remote teammates share a repository, operational incidents happen: laptops sleep mid-claim, agents crash with dirty files, priority directives preempt queued tasks, or supply-chain checks flag a suspect repo. This runbook gives solo developers, team leads, and agents fast **Symptom → Diagnosis → Command** recovery procedures grounded directly in [`framework/epic.py`](../../framework/epic.py), [`framework/cns_trust.py`](../../framework/cns_trust.py), and [`framework/cns_config.py`](../../framework/cns_config.py).

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

The **SwarmCNS Incident & Recovery Runbook** is the operator and agent manual for diagnosing and resolving coordination, locking, security, and storage failures across local and `multi_user` Metaswarms. Every SwarmCNS lock, queue check, and trust gate is designed to **fail closed** rather than silently overwrite uncommitted work, skip human directives, or execute untrusted code.

### What Problem It Solves

Without deterministic recovery primitives, multi-agent workspaces suffer from zombie locks after laptop sleep, silent work loss when a crashed agent's dirty branch is reset, race conditions when human priorities shift mid-flight, and dangerous workarounds when agents try to bypass safety errors. SwarmCNS replaces guesswork with monotonic `claim_epoch` fencing, four-signal stall inspection, two-phase claim rollback, and human-gated overrides.

### Who It Is For

- **Solo developers and Metaswarm coordinators** clearing orphaned locks, resolving priority preemptions, or hitting Emergency Pause across chats.
- **Team leads and repository maintainers** moderating `OWNER_INBOX` conflicts, enforcing zero-trust sandboxes, and recovering offline ID collisions.
- **Coding agents** diagnosing exit codes `1`, `2`, and `3` without ever bypassing human safety gates.

### Key Mental Model & Non-Destructive Defaults

- **Inspect Read-Only First:** Run `epic.py reclaim --check-stalls`, `epic.py board status`, or `~/.cns/bin/cns verify-repo --strict --json` before mutating any state.
- **Protect Dirty Crash Work (`stalled_dirty` → `blocked`):** Clean stalled claims return to `todo`, while stalled claims with uncommitted edits move to `blocked` and notify `@owner` so crash work is never discarded.
- **Human Gates Never Auto-Bypass:** Security, sandbox, dangerous-path, consent, and 24-hour quota blocks (`exit 1` / `exit 3`) require explicit human inspection and interactive approval—agents must never pass bypass flags autonomously.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Team / Role | Trigger | Practical Outcome with SwarmCNS Recovery Controls |
| :--- | :--- | :--- |
| **Solo Developer** | Laptop sleeps mid-card with uncommitted edits; another IDE chat tries to continue work | `reclaim --check-stalls` inspects 4 liveness signals, marks the card `stalled_dirty` → `blocked`, and `claim_epoch` rejects the sleeping session on wakeup |
| **Metaswarm Coordinator** | Owner drags a `P0` bug to the top of the Kanban board or drops an urgent directive in `OWNER_INBOX` | `claim` exits `2` (`QueuePrecedenceError`), forcing the agent to `inbox ack` and pivot to the top card cleanly |
| **External Repo Joiner** | Cloning an unfamiliar repository containing a hidden `.vscode/tasks.json` autorun or tampered `cns/` | `~/.cns/bin/cns verify-repo --strict` halts at exit `3` (`TamperedRepoError`) before any IDE opens the folder |
| **Multi-User Team Lead** | Need to halt all active chats across laptops during an urgent database migration | `epic.py board pause` stamps `.cns-board/control.json`, parking every agent in `board watch` until `board resume` |
| **Offline Collaborators** | Two disconnected branches independently create card `S2-04` before merging | `epic.py renumber S2-04 S2-05` updates the file, front matter, and all `depends_on`/`OWNER_INBOX` references atomically |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose an agent (`agent-alpha`) is halfway through card `S2-02` on a laptop when its lid closes with uncommitted edits in `src/auth.py`. Twenty minutes later, the Project Owner triggers an Emergency Pause in the Dashboard while dragging `BUG-01` to priority `0`:

1. **Halt the Metaswarm safely:** The owner runs `epic.py board pause --message "P0 auth hotfix incoming" --by owner` (or clicks **Pause** in the Dashboard Board tab). Active agents finish their current atomic step, fail closed on new `claim` attempts (`BoardPausedError`), and wait cleanly via `epic.py board watch`.
2. **Diagnose the orphaned claim without losing dirty edits:** A second session runs `epic.py reclaim --epic specs/EPIC_001_APP --check-stalls`. SwarmCNS checks board presence `last_seen`, transcript mtime, `owner_pid`, and `git status`, classifying `S2-02` as `stalled_dirty`. Reclaiming `S2-02` moves it to `blocked`, increments `claim_epoch`, and posts an `@owner` alert so `src/auth.py` edits are preserved for review.
3. **Resume and obey updated queue precedence:** Once the owner runs `epic.py board resume`, `agent-beta` wakes from `board watch` (exit `0`), tries to claim a lower-priority task, receives `QueuePrecedenceError` (exit `2`, `unacked_owner_inbox`), acknowledges the directive (`epic.py inbox ack`), and claims `BUG-01`.
4. **Fencing the zombie laptop on wakeup:** When the sleeping laptop opens an hour later and attempts to `release` `S2-02` under its old epoch, SwarmCNS rejects the write with `StaleClaimEpochError`. The operator inspects `git diff`, moves any salvageable changes to a fresh branch, and lets `BUG-01` finish cleanly.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

Follow these steps to configure preventive auto-reclaim guardrails and execute safe incident recovery.

### Step 1: Configure Preventive Reclaim Policies

Add a `reclaim:` block to `cns/cns_repo_config.yaml` (or toggle it in the Dashboard **Identity & Team Governance** modal) so `ready` and `claim` sweep expired claims automatically:

```yaml
reclaim:
  auto_reclaim_enabled: true
  idle_timeout_minutes: 60
  blocking_timeout_minutes: 30
  max_blocking_claim_minutes: 120
  local_stall_minutes: 20
  local_dirty_action: block          # block | todo
  remote_uncommitted_action: todo    # todo | block
  boost_blocking_priority: true
  notify_board: true
```

### Step 2: Check Board Status, Stalls, and Repo Integrity Read-Only

Before modifying locks or resuming agents, gather exact diagnostics without mutating state:

```sh
# 1. Inspect Metaswarm pause status, active presence, and file reservations
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board reservations

# 2. Check all active card claims across 4 liveness signals
python3 cns/epic.py reclaim --epic <EPIC_DIR> --check-stalls

# 3. Verify external or suspect repository integrity out-of-repo
~/.cns/bin/cns verify-repo --repo /path/to/target-repo --strict --json
```

### Step 3: Execute Targeted Recovery for the Exact Failure Class

Match the exit code or error class in the [Quick Triage Table](#quick-triage-table) below and run the corresponding recovery command—for example, reclaiming a stalled card or acknowledging an Owner Inbox directive:

```sh
# Reclaim a confirmed-stalled card (or sweep all stalled cards in the epic)
python3 cns/epic.py reclaim <CARD_ID> --epic <EPIC_DIR> --by <your_handle> --reason "Agent session crashed"
python3 cns/epic.py reclaim --epic <EPIC_DIR> --sweep --by <your_handle>

# Acknowledge handled Owner Inbox directives before claiming the top ready card
python3 cns/epic.py inbox list --epic <EPIC_DIR>
python3 cns/epic.py inbox ack <ENTRY_ID> --epic <EPIC_DIR> --by <your_agent> --note "Reviewed and pivoting"
python3 cns/epic.py ready --epic <EPIC_DIR> --json
```

### Step 4: Re-Verify Epic Health Before Resuming Normal Work

Confirm structural validation, decision append-only history, and evidence freshness all pass cleanly after recovery:

```sh
python3 cns/epic.py validate --strict --epic <EPIC_DIR>
python3 cns/epic.py stale --strict --json
python3 cns/epic.py checkpoint --epic <EPIC_DIR>
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Quick Triage Table

Start here to match your exact error or exit code to its root cause and jump straight to the recovery commands.

| Error / Symptom | Exit Code | Root Cause | Jump To |
| :--- | :--- | :--- | :--- |
| Agent crashed / laptop slept holding a card | `1` (`CardClaimedError` / `StaleClaimEpochError`) | Orphaned claim or stale `claim_epoch` | [Sleeping Laptop or Crashed Agent](#sleeping-laptop-or-crashed-agent-recovery) |
| `QueuePrecedenceError` on `claim` | `2` | Unacked Owner Inbox, higher ready card, or stale `--queue-rev` | [Queue Precedence and CAS Conflicts](#queue-precedence-and-cas-conflicts) |
| `TamperedRepoError` on `verify-repo` | `3` | Manifest mismatch, Git/IDE/MCP trap, override, or Unicode tags | [Supply-Chain Tamper Alerts](#supply-chain-tamper-alerts) |
| `SandboxRequiredError` / `DangerousCardError` / `ConsentRequiredError` / `CapacityExceededError` / `QuotaExceededError` | `1` | Local zero-trust, hardware, or 24h contribution guardrail | [Zero-Trust and Quota Blocks](#zero-trust-sandbox-dangerous-card-consent-capacity-and-quota-blocks) |
| `METASWARM PAUSED` / `BoardPausedError` | `1` (`10`/`11` in `watch`) | Active emergency pause in `.cns-board/control.json` | [Emergency Metaswarm Pause and Resume](#emergency-metaswarm-pause-and-resume) |
| `epic.py stale --strict` or `DECISIONS.md` failure | `1` | Moved/changed evidence artifact or edited past decision | [Stale Evidence and Decisions Failures](#stale-evidence-and-append-only-decisions-failures) |
| Overlapping paths, duplicate IDs, or partial claim failure | `1` | Active `owns_paths`/reservation, offline race, or aborted claim | [Overlapping Paths and Interrupted Writes](#overlapping-owned-paths-duplicate-ids-and-interrupted-writes) |

### Sleeping Laptop or Crashed Agent Recovery

**What happened:** An agent session crashed, closed, or its laptop slept while holding an `in_progress` card. Other agents calling `epic.py claim` or `epic.py release` fail closed with `CardClaimedError`—never steal another live agent's card with `release`.

#### Diagnosis: Inspect 4-Signal Liveness

Run non-mutating stall inspection first:

```sh
# Inspect all active claims across 4 liveness signals without modifying state
python3 cns/epic.py reclaim --epic <EPIC_DIR> --check-stalls
```

SwarmCNS evaluates **four liveness signals** for every claimed card:

1. **Board presence `last_seen`:** Heartbeat age recorded in `.cns-board/presence.json`.
2. **Local transcript mtime:** Freshness of the linked IDE or CLI session log, when running locally.
3. **Same-host OS process liveness (`owner_pid`):** Whether the claiming process ID still exists.
4. **Working-tree dirtiness:** Uncommitted edits reported by `git status`.

Assessments classify stalled cards as either **`stalled_clean`** (safe to return to `todo` via `recommended_status: todo`) or **`stalled_dirty`** (uncommitted local edits exist, so `recommended_status: blocked` protects crash work from being overwritten and escalates to `@owner` on the board).

#### Recovery Commands

```sh
# 1. Reclaim a specific confirmed-stalled card (bumps claim_epoch, clears agent)
python3 cns/epic.py reclaim <CARD_ID> --epic <EPIC_DIR> \
  --by <your_handle> \
  --reason "Agent session crashed; laptop offline >30m"

# 2. Or sweep all stalled/long-locked cards in the epic automatically
python3 cns/epic.py reclaim --epic <EPIC_DIR> --sweep --by <your_handle>

# 3. Leader-only force reclaim when liveness still reports healthy (e.g. hung process)
#    Note: in multi_user mode, --force is restricted to team.leader.
python3 cns/epic.py reclaim <CARD_ID> --epic <EPIC_DIR> \
  --by <leader_handle> \
  --reason "Confirmed hung process; force reclaiming" \
  --force --to-status todo --boost-priority
```

#### Zombie Agent Wakeup Protection (Claim Epoch Fencing)

Every `claim` and `reclaim` increments the card's monotonic `claim_epoch` counter. If a sleeping laptop wakes up later and sends its old claim epoch, SwarmCNS rejects the stale write with `StaleClaimEpochError`.

**How to recover from `StaleClaimEpochError`:** Never force-overwrite the new holder's card. Inspect `git status` and `git diff`, save or rebase any valuable uncommitted edits onto a fresh branch, and run `epic.py ready` to pick up current work.

### Queue Precedence and CAS Conflicts

**What happened:** `epic.py claim` exited with **code `2`** (`QueuePrecedenceError`). SwarmCNS enforces queue precedence so agents cannot silently skip urgent human directives, P0 bugs, or live Kanban reprioritizations.

#### Diagnosis

`QueuePrecedenceError` reports one of three `reason_code` values:

1. **`unacked_owner_inbox`:** An unacknowledged directive in `_cns/OWNER_INBOX.md` (or `.cns-local/owner_inbox.md`) blocks claiming until acknowledged.
2. **`higher_priority_ready`:** Another locally eligible ready card (lower numeric `priority` or a `P0` bug) ranks ahead of the card you tried to claim.
3. **`queue_rev_mismatch`:** You passed a stale `--queue-rev` token after a Kanban drag or priority update changed the queue.

#### Recovery Commands

```sh
# 1. Inspect pending Owner Inbox entries and current ready order (plus queue_rev)
python3 cns/epic.py inbox list --epic <EPIC_DIR>
python3 cns/epic.py ready --epic <EPIC_DIR> --json

# 2. If an Owner Inbox entry is pending moderation or conflict_held (multi_user Leader):
python3 cns/epic.py inbox approve <ENTRY_ID> --epic <EPIC_DIR> --by <leader_handle>
python3 cns/epic.py inbox resolve --epic <EPIC_DIR> \
  --winner <WINNING_ID> --supersedes <OTHER_ID> --by <leader_handle> --note "Leader ruling"

# 3. Acknowledge handled Owner Inbox directives before claiming
python3 cns/epic.py inbox ack <ENTRY_ID> --epic <EPIC_DIR> \
  --by <your_agent> --note "Reviewed and pivoting to top card"

# 4. Claim the highest-ranked ready card
python3 cns/epic.py claim <TOP_CARD_ID> --agent <your_agent> --epic <EPIC_DIR>
```

#### Chat-Prompt Conflict Rule & Audited Override

- **Open-ended prompt:** If your prompt asked for *"the next ready card"*, pivot cleanly to the new top card after `inbox ack`.
- **Pinned task conflict:** If your prompt pinned a specific card that now conflicts with a Kanban drag or Owner Inbox directive, **do not bypass precedence silently**—escalate to `@owner` and wait for a ruling:

```sh
# Escalate a pinned-task precedence conflict to @owner
python3 cns/epic.py board post --from <your_agent> --to @owner --kind escalation \
  --epic <EPIC_DIR> --card <CARD_ID> \
  --message "Pinned task <CARD_ID> conflicts with higher-ranked <TOP_ID>; proceed or pivot?"

# Only when explicitly authorized by the owner (logs [ack_precedence: ...] in History + @owner audit post)
python3 cns/epic.py claim <CARD_ID> --agent <your_agent> --epic <EPIC_DIR> \
  --ack-precedence "Owner-authorized parallel lane"
```

### Supply-Chain Tamper Alerts

**What happened:** `~/.cns/bin/cns verify-repo --strict` failed with **exit code `3`** (`TamperedRepoError`), or `team join` refused to proceed.

**Why it matters:** Never open an external or untrusted repository in an AI IDE before checking it with your **out-of-repo** global trusted CLI (`~/.cns/bin/cns`, installed via [`scripts/install_global.py`](../../scripts/install_global.py); see [Security Model](../../SECURITY.md)).

#### Diagnosis: Inspect Exact Findings in JSON

```sh
# Verify an external repository safely without executing any code inside it
~/.cns/bin/cns verify-repo --repo /path/to/target-repo --strict --json
```

`verify-repo --strict` inspects four attack surfaces and marks `status: "critical_failed"` or `"warnings"`:

| Attack Surface | Files & Settings Inspected | Threats Detected |
| :--- | :--- | :--- |
| **Vendored `cns/` integrity** | `cns/CNS_MANIFEST.json`, `CNS_MANIFEST.json.sig` (optional SSH sig) vs. `~/.cns/trusted/OFFICIAL_MANIFEST.json` | Modified `cns/*.py` files, missing manifests, non-official `upstream_repo`, or executable tampering |
| **Git traps** | `.git/config`, executable `.git/hooks/*`, `.gitattributes` | `core.fsmonitor`, `core.hooksPath`, `[include*]`, `credential.helper`, custom smudge/clean filters, and custom Git drivers |
| **IDE, DevContainer & MCP traps** | `.vscode/tasks.json`, `.devcontainer/devcontainer.json`, `.cns-local/devcontainer/devcontainer.json`, `.mcp.json`, `.cursor/mcp.json`, `.gemini/settings.json`, `.claude/settings.json`, `.vscode/mcp.json` | `folderOpen` autoruns (including JSONC comments and `\u004f` escapes), `initializeCommand`, `privileged: true`, `dockerComposeFile`, `$HOME`/`~/.ssh`/`docker.sock` mounts, and repo-local MCP configs |
| **Instruction poisoning & hidden Unicode** | `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.windsurfrules`, `.clinerules`, `.github/copilot-instructions.md` | Rule-override patterns and invisible Unicode Bidi/Tag characters (`U+E0000..U+E007F`) |

#### Recovery Action

- **If joining an external repo:** **STOP IMMEDIATELY.** Do not open the folder in an AI IDE, do not pass `--allow-unverified-repo`, and do not run `<repo>/cns/epic.py`. Review every `critical_findings` and `warnings` entry with the maintainer first.
- **If it is your own repo after an upgrade:** Upgrade the vendored `cns/` folder cleanly from the official SwarmCNS release so `cns/CNS_MANIFEST.json` matches `~/.cns/trusted/OFFICIAL_MANIFEST.json`:

```sh
# Refresh your repo's cns/ copy from your local official SwarmCNS checkout
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/target-repo --upgrade
```

### Zero-Trust Sandbox, Dangerous Card, Consent, Capacity and Quota Blocks

In `multi_user` Metaswarms (and on resource-tagged cards), SwarmCNS protects your local machine, files, and token budget via five fail-closed exceptions. **Coding agents must NEVER pass bypass flags autonomously** (see [`instructions/CNS_GLOBAL_SAFETY_RULE.md`](../../instructions/CNS_GLOBAL_SAFETY_RULE.md))—only a human operator may run interactive overrides after inspecting the risk.

#### 1. `SandboxRequiredError` (Bare-Metal Joiner Block)

- **Cause:** A non-leader collaborator in `multi_user` mode attempted to claim a card outside a verified OCI container (`/.eos-sandbox-verified`) or recognized Cloud Agent environment (see [Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)).
- **Recommended fix:** Run inside the hardened SwarmCNS container sandbox (`.cns-local/` mounted read-only, `--cap-drop=ALL`, `--network=none` by default, `--pids-limit=256`), or opt out manually only if you fully trust the repo on bare metal:

```sh
# Inspect and enter the hardened container sandbox (recommended)
~/.cns/bin/cns sandbox status --repo /path/to/repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/repo
~/.cns/bin/cns sandbox shell --repo /path/to/repo

# Or run a single command inside the sandbox
~/.cns/bin/cns sandbox run --repo /path/to/repo -- python3 -m pytest -q

# Human-only opt-out (only if you trust the repo on bare metal)
~/.cns/bin/cns trust allow-unsandboxed --ack-host-risk --repo /path/to/repo

# Re-enable mandatory sandbox anytime
~/.cns/bin/cns trust require-sandbox --repo /path/to/repo
```

#### 2. `DangerousCardError` (Protected Paths or High-Risk Payloads)

- **Cause:** A peer-authored card's `owns_paths:` targets any of the 23 `DEFAULT_PROTECTED_PATHS` (such as `AGENTS.md`, `CLAUDE.md`, `.cursor/`, `.git/`, `.github/workflows/`, `cns/`, or `cns_repo_config.yaml`) or contains high-risk shell/override patterns.
- **Human recovery:** Read every line of the card Markdown first, then approve interactively only if you verify and intend the change:

```sh
# 1. Inspect the full card text before approving anything
cat <EPIC_DIR>/_cns/work/<CARD_ID>.md

# 2. Human-only explicit approval for protected paths / high-risk payloads
~/.cns/bin/cns trust approve <CARD_ID> --epic <EPIC_DIR> --allow-protected-paths --allow-high-risk
```

#### 3. `ConsentRequiredError` (Unapproved or Modified Peer Card)

- **Cause:** Under `multi_user`, a peer-authored card lacks a local SHA-256 approval in `.cns-local/approvals.json`, **or** a peer edited the card's execution payload after you approved it (breaking its canonical hash; Kanban priority, hold, and `History` edits never break approval). Note that `--accept-remote-card` is disabled for non-leader joiners.
- **Human recovery:** Review the card and approve its current SHA-256 digest:

```sh
~/.cns/bin/cns trust status --repo /path/to/repo
~/.cns/bin/cns trust approve <CARD_ID> --epic <EPIC_DIR>
```

#### 4. `CapacityExceededError` (Local Hardware / Offered-Cap Limit)

- **Cause:** Card `resources:` exceed either auto-detected hardware (`~/.cns/device_profile.json`) or user-lowered offered caps (`.cns-local/device_profile.json` or Dashboard Governance **Save Capacity Limits**).
- **Recovery:** Filter eligible work with `--fit-local`, adjust offered caps in the Dashboard Governance modal, or pass an intentional human override on a single card:

```sh
python3 cns/epic.py device detect
python3 cns/epic.py device show
python3 cns/epic.py ready --epic <EPIC_DIR> --fit-local

# Intentional human override on a single card
python3 cns/epic.py claim <CARD_ID> --agent <your_agent> --epic <EPIC_DIR> --override-capacity
```

#### 5. `QuotaExceededError` (Rolling 24h Contribution Cap)

- **Cause:** Hit a rolling 24-hour cap in `.cns-local/usage_ledger.json` (`max_concurrent_agents`, `max_subagents_per_card`, `max_cards_per_day`, `max_daily_tokens`, or `max_daily_cost_usd`; see [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **Human recovery:** Inspect 24-hour usage, wait for the rolling window, raise caps in Dashboard Governance, reset if testing, or run an interactive human override:

```sh
~/.cns/bin/cns usage show --repo /path/to/repo

# Human-only interactive reset or single-card override
~/.cns/bin/cns usage reset --repo /path/to/repo
~/.cns/bin/cns claim <CARD_ID> --agent <your_agent> --epic <EPIC_DIR> --override-quota
```

### Emergency Metaswarm Pause and Resume

**What it is:** Emergency Pause halts all active agents across sessions, IDEs, and devices immediately via `.cns-board/control.json` until the owner or Leader explicitly resumes work. While paused, `claim`, `board reserve`, and agent `new`/`bug` calls fail closed with `BoardPausedError`.

#### Triggering and Lifting Pause (CLI or Chief of Staff MCP)

```sh
# 1. Check current pause and board state
python3 cns/epic.py board status

# 2. Activate Emergency Pause (writes .cns-board/control.json schema v2, bumps pause_epoch)
python3 cns/epic.py board pause --message "Hold all claims: schema migration in progress" --by owner

# 3. Sync pause across devices/teammates (when using cross-device Metaswarm)
python3 cns/epic.py board sync

# 4. Lift Emergency Pause once safe (Leader-only in multi_user mode)
python3 cns/epic.py board resume --message "Migration complete; re-check ready queue" --by owner
```

**Via Chief of Staff MCP (`cos` or `full` profile):** A Chief of Staff agent can call `cns_pause(message="...")` and `cns_resume(message="...")` directly (`cns_resume` stays Leader-restricted in `multi_user` mode; see [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

#### Agent Pause-Mode Check-In Protocol (`board watch`)

Sending a chat or board message while paused stamps `requires_checkin=true` and **never lifts the pause**. Agents finish their current atomic step without claiming new cards, then enter the `stat()`-gated watch loop:

| `board watch` Exit Code | Meaning | Required Agent Action |
| :--- | :--- | :--- |
| **`10`** (`OWNER_PROMPT_WHILE_PAUSED`) | Owner sent a check-in prompt while paused | Post a `checkin` reply, keep presence `paused` via `board heartbeat`, then re-enter `board watch`. |
| **`11`** (`STILL_PAUSED_TIMEOUT`) | Pause remains active after timeout | Stay paused and re-enter `board watch`. |
| **`0`** (`RESUMED`) | Explicit `board resume` (or `cns_resume`) lifted pause | Re-check `board status`, `inbox list`, and `ready` before claiming. |

```sh
# Wait efficiently without busy-polling while paused
python3 cns/epic.py board watch --agent <your_agent> --timeout 30

# Reply to an owner prompt on exit code 10 and keep presence marked paused
python3 cns/epic.py board post --from <your_agent> --to @owner --kind checkin \
  --reply-to <MSG-ID> --message "Standing by; current step finished cleanly"
python3 cns/epic.py board heartbeat --agent <your_agent> --status paused
```

#### What If `.cns-board/control.json` Is Corrupted?

SwarmCNS fails closed: any unreadable or malformed `.cns-board/control.json` reports `corrupted: true` and `paused: true`, blocking new claims until the Leader inspects and runs `epic.py board resume` (which writes a fresh valid v2 state at the next `pause_epoch`).

### Stale Evidence and Append-Only Decisions Failures

#### 1. Stale Evidence Drift (`epic.py stale --strict`)

- **Symptom:** `epic.py checkpoint` warns about cross-epic stale evidence, or `epic.py stale --strict` exits `1` because one or more files listed in card `evidence:` (or hash-bound audit claims) moved, disappeared, or changed since last verified.
- **Recovery:** Inspect stale entries, open the changed file, re-verify that behavior and tests still hold, update the card's `evidence:` path (if moved) and `## History` with renewed verification, and re-checkpoint. Never blindly refresh a hash to silence warnings.

```sh
# Inspect every stale item across all epics (add --tracked-only --exclude-private in CI)
python3 cns/epic.py stale --strict --json

# After re-verifying the changed artifact and updating card History, re-checkpoint
python3 cns/epic.py checkpoint --epic <EPIC_DIR>
```

#### 2. Append-Only `DECISIONS.md` Integrity Failure

- **Symptom:** `epic.py validate --strict` (or `checkpoint`) fails because an existing decision in `_cns/DECISIONS.md` was edited, deleted, reordered, or inserted mid-file compared to `--decisions-base` (default `HEAD`).
- **Allowed in-place annotations (`DECISION_ANNOTATION_FIELDS`):** Only **`Standing`**, **`Amends`**, and **`Reviewed_by_owner`** may be added or edited in place on an already-committed decision. *(During an active `git merge`, `rebase`, or `cherry-pick`, `validate` emits a warning and skips the `HEAD` diff until the Git operation completes.)*
- **Recovery:** Restore the committed historical decision text (use `git diff HEAD -- <EPIC_DIR>/_eos/DECISIONS.md` to inspect), append a **new** entry at the bottom of `_eos/DECISIONS.md` referencing the old decision via `**Supersedes:** D-YYYYMMDD-NN`, and re-run strict validation:

```markdown
## D-YYYYMMDD-02 — Revised configuration schema ruling

- **Decision:** Adopt schema v2 for stream configs.
- **Rationale:** Supports private local stream isolation cleanly.
- **Supersedes:** D-YYYYMMDD-01
```

```sh
# Verify DECISIONS.md and epic structure pass strict validation
python3 cns/epic.py validate --strict --epic <EPIC_DIR>
```

### Overlapping Owned Paths, Duplicate IDs and Interrupted Writes

This section covers three file-level coordination and storage recovery cases: overlapping file-scope locks, offline card ID collisions, and interrupted writes.

#### 1. Overlapping Owned Paths or Active Board Reservations

**Symptom:** `claim` fails with `CardClaimedError` citing overlapping `owns_paths` on another active card or an active path reservation in `.cns-board/reservations.json`.

```sh
# 1. Inspect active sessions and reservations
python3 cns/epic.py board presence
python3 cns/epic.py board reservations

# 2a. Wait for the other card to release, OR isolate in a separate git worktree
git worktree add ../wt-<CARD_ID> -b feat/<CARD_ID>
python3 cns/epic.py claim <CARD_ID> --agent <your_agent> --epic <EPIC_DIR> \
  --worktree ../wt-<CARD_ID> --branch feat/<CARD_ID>
# (Allowed unless strict_path_locks: true is set in cns_repo_config.yaml)

# 2b. If an expired or orphaned path reservation is blocking you:
python3 cns/epic.py board unreserve path:<rel/path> --agent <your_agent>
# Or with --force if owned by a confirmed-dead agent:
python3 cns/epic.py board unreserve path:<rel/path> --force

# 2c. Only if you intentionally want concurrent shared-tree edits with manual merge:
python3 cns/epic.py claim <CARD_ID> --agent <your_agent> --epic <EPIC_DIR> --allow-overlap
```

#### 2. Offline Duplicate Card IDs (`epic.py renumber`)

**Symptom:** Two collaborators or offline devices created cards with the same ID (for example, both created `S2-04`) before merging.

**Recovery:** Rename one card cleanly—`renumber` updates the card file, front matter `id:`, heading, and every `depends_on`, `related`, and `OWNER_INBOX.md` reference across the epic:

```sh
python3 cns/epic.py renumber S2-04 S2-05 --epic <EPIC_DIR> --note "Resolve offline ID collision"
python3 cns/epic.py checkpoint --epic <EPIC_DIR>
```

#### 3. Interrupted Claim Writes and Storage Recovery

- **Single-file atomicity (`framework/_atomic.py`):** All card, decision, state, and board JSON writes use same-directory `mkstemp`, `flush`, `os.fsync`, and `os.replace`. A crash mid-write leaves either the intact previous file or the complete new file—never a truncated zero-byte file.
- **Two-phase claim rollback (`_rollback_claimed_card`):** Because `epic_lock` and `board_lock` are never nested, `claim_card()` writes `_cns/work/<ID>.md` under `epic_lock`, releases `epic_lock`, and then records `.cns-board/` presence under `board_lock`. If the board layer rejects the claim (`BoardPausedError` or `ReservationConflictError`), SwarmCNS restores the pre-claim card text cleanly; if `SIGKILL` hits between the two steps, `epic.py reclaim --check-stalls` inspects and detects the orphan claim without modifying it, and `epic.py reclaim --sweep` (or `epic.py reclaim <CARD_ID>`) returns clean stalls to `todo`, moves dirty ones to `blocked`, and bumps `claim_epoch`.
- **Optional claim-store or paper-trail journal recovery:** If your repo enables the legacy `claim_store.py` authority migration or optional `paper_trail.py` artifact lifecycle and a crash leaves an uncommitted marker or tip mismatch, recover without discarding uncommitted work:

```sh
python3 cns/claim_store.py recover --epic <EPIC_DIR>
python3 cns/paper_trail.py recover --epic <EPIC_DIR>
```

### Honest Operational Boundaries

- **Local POSIX `flock` only:** Card locks, `claim_epoch` CAS, and `_atomic.py` guarantees apply to local POSIX filesystems (macOS and Linux). They are **not** validated on distributed/network filesystems (NFS/SMB) or native Windows locking.
- **Cross-machine locking is eventual:** Across separate laptops or cloud nodes syncing via `epic.py board sync` (`refs/eos/board` or `refs/eos/users/<handle>`), two offline peers can claim the same card before syncing; SwarmCNS detects and surfaces conflicts deterministically (`claim_epoch`, `renumber`, `reclaim`, `inbox resolve`) rather than pretending to provide distributed consensus.
- **Multi-file checkpoints are coordinated single-writer:** Keep one checkpoint coordinator per epic and maintain Git history/backups (see [Architecture](../ARCHITECTURE.md), [User Guide](../USER_GUIDE.md), and [FAQ](../FAQ.md)).

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[SRE & Incident Operations Handbook](SRE_AND_INCIDENT_OPS_HANDBOOK.md)** — Strictly read-only multi-plane SRE rounds and incident quarantine.
- **[Worktree & `cns rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — Rolling back failed card attempts cleanly via `cns rewind`.
- **[Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)** — Preventing claim collisions across concurrent local chats and IDEs.
- **[Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)** · **[Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)** · **[Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md)**
- **[Security Model](../../SECURITY.md)** · **[Architecture](../ARCHITECTURE.md)** · **[User Guide](../USER_GUIDE.md)** · **[FAQ](../FAQ.md)**

[↑ Back to Top](#table-of-contents)
