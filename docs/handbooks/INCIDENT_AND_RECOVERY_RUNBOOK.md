# EOS Incident & Recovery Runbook (Troubleshooting & Emergency Controls)

When multiple AI coding agents, IDEs, worktrees, or remote teammates operate on one repository, real operational incidents happen: laptops sleep mid-claim, agents crash with dirty files, priority directives preempt queued tasks, or supply-chain checks flag a suspect repo.

This runbook provides fast **Symptom → Diagnosis → Command** recovery paths grounded directly in [`framework/epic.py`](../../framework/epic.py), [`framework/eos_trust.py`](../../framework/eos_trust.py), and [`framework/eos_config.py`](../../framework/eos_config.py).

## Table of Contents

1. [Quick Triage Table](#quick-triage-table)
2. [Sleeping Laptop or Crashed Agent Recovery](#sleeping-laptop-or-crashed-agent-recovery)
3. [Queue Precedence and CAS Conflicts](#queue-precedence-and-cas-conflicts)
4. [Supply-Chain Tamper Alerts](#supply-chain-tamper-alerts)
5. [Zero-Trust Sandbox, Dangerous Card, Consent, Capacity and Quota Blocks](#zero-trust-sandbox-dangerous-card-consent-capacity-and-quota-blocks)
6. [Emergency Metaswarm Pause and Resume](#emergency-metaswarm-pause-and-resume)
7. [Stale Evidence and Append-Only Decisions Failures](#stale-evidence-and-append-only-decisions-failures)
8. [Overlapping Owned Paths, Duplicate IDs and Interrupted Writes](#overlapping-owned-paths-duplicate-ids-and-interrupted-writes)
9. [Honest Operational Boundaries](#honest-operational-boundaries)

---

## Quick Triage Table

| Error / Symptom | Exit Code | Root Cause | Jump To |
| :--- | :--- | :--- | :--- |
| Agent crashed / laptop slept holding a card | `1` (`CardClaimedError` / `StaleClaimEpochError`) | Orphaned claim or stale `claim_epoch` | [Sleeping Laptop or Crashed Agent](#sleeping-laptop-or-crashed-agent-recovery) |
| `QueuePrecedenceError` on `claim` | `2` | Unacked Owner Inbox, higher ready card, or stale `--queue-rev` | [Queue Precedence and CAS Conflicts](#queue-precedence-and-cas-conflicts) |
| `TamperedRepoError` on `verify-repo` | `3` | Manifest mismatch, Git/IDE/MCP trap, override, or Unicode tags | [Supply-Chain Tamper Alerts](#supply-chain-tamper-alerts) |
| `SandboxRequiredError` / `DangerousCardError` / `ConsentRequiredError` / `CapacityExceededError` / `QuotaExceededError` | `1` | Local zero-trust, hardware, or 24h contribution guardrail | [Zero-Trust and Quota Blocks](#zero-trust-sandbox-dangerous-card-consent-capacity-and-quota-blocks) |
| `METASWARM PAUSED` / `BoardPausedError` | `1` (`10`/`11` in `watch`) | Active emergency pause in `.eos-board/control.json` | [Emergency Metaswarm Pause and Resume](#emergency-metaswarm-pause-and-resume) |
| `epic.py stale --strict` or `DECISIONS.md` failure | `1` | Moved/changed evidence artifact or edited past decision | [Stale Evidence and Decisions Failures](#stale-evidence-and-append-only-decisions-failures) |
| Overlapping paths, duplicate IDs, or partial claim failure | `1` | Active `owns_paths`/reservation, offline race, or aborted claim | [Overlapping Paths and Interrupted Writes](#overlapping-owned-paths-duplicate-ids-and-interrupted-writes) |

[↑ Back to Top](#table-of-contents)

---

## Sleeping Laptop or Crashed Agent Recovery

**Symptom:** An agent session crashed, closed, or its laptop went to sleep while holding an `in_progress` card. Other agents hitting `epic.py claim` or `epic.py release` fail closed with `CardClaimedError` (never steal another live agent's card with `release`!).

### Diagnosis: Inspect 4-Signal Liveness

Run non-mutating stall inspection first:

```sh
python3 eos/epic.py reclaim --epic <EPIC_DIR> --check-stalls
```

EOS evaluates **four liveness signals** for every claimed card:

1. **Board presence `last_seen`** (`.eos-board/presence.json` heartbeat age).
2. **Local transcript mtime** (freshness of the linked IDE/CLI session log, if local).
3. **Same-host OS process liveness (`owner_pid`)** (whether the claiming PID still exists).
4. **Working-tree dirtiness** (`git status` uncommitted edits).

Assessments classify stalled cards as:

- `stalled_clean`: Safe to return to `todo` (`recommended_status: todo`).
- `stalled_dirty`: Uncommitted local edits exist (`recommended_status: blocked` by default so crash work is protected rather than overwritten, triggering a high-priority `@owner` escalation on the board).

### Recovery Commands

```sh
# 1. Reclaim a specific confirmed-stalled card (bumps claim_epoch, clears agent)
python3 eos/epic.py reclaim <CARD_ID> --epic <EPIC_DIR> \
  --by <your_handle> \
  --reason "Agent session crashed; laptop offline >30m"

# 2. Or sweep all stalled/long-locked cards in the epic automatically
python3 eos/epic.py reclaim --epic <EPIC_DIR> --sweep --by <your_handle>

# 3. Leader-only force reclaim when liveness still reports healthy (e.g. hung process)
#    Note: in multi_user mode, --force is restricted to team.leader.
python3 eos/epic.py reclaim <CARD_ID> --epic <EPIC_DIR> \
  --by <leader_handle> \
  --reason "Confirmed hung process; force reclaiming" \
  --force --to-status todo --boost-priority
```

### Zombie Agent Wakeup Protection (Claim Epoch Fencing)

Every `claim` and `reclaim` increments the card's monotonic `claim_epoch` counter. If the sleeping laptop later wakes up and attempts to `claim` or `release` using `--expected-claim-epoch <old_epoch>`, EOS raises `StaleClaimEpochError`:

- **What to do if you hit `StaleClaimEpochError`:** Do **not** force-overwrite the new holder's card. Inspect `git status` and `git diff`, save/rebase any valuable uncommitted edits onto a new branch, and check `epic.py ready` for the current state.

### Enabling Automatic Policy Sweeps

To let `epic.py ready` and `epic.py claim` sweep expired claims automatically before serving work, configure `reclaim:` in `eos/eos_repo_config.yaml` (or toggle it in the Dashboard **Identity & Team Governance** modal):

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

[↑ Back to Top](#table-of-contents)

---

## Queue Precedence and CAS Conflicts

**Symptom:** `epic.py claim` exits with **code `2`** (`QueuePrecedenceError`).

### Diagnosis

`QueuePrecedenceError` has three distinct `reason_code` causes:

1. `unacked_owner_inbox`: An unacknowledged directive in `_eos/OWNER_INBOX.md` (or `.eos-local/owner_inbox.md`) blocks claiming until acknowledged.
2. `higher_priority_ready`: Another locally eligible ready card (lower numeric `priority` or `P0` bug) ranks ahead of the card you tried to claim.
3. `queue_rev_mismatch`: You passed `--queue-rev <REV>`, and a Kanban drag or priority update changed the queue before your claim landed.

### Recovery Commands

```sh
# 1. Inspect pending Owner Inbox entries and current ready order (plus queue_rev)
python3 eos/epic.py inbox list --epic <EPIC_DIR>
python3 eos/epic.py ready --epic <EPIC_DIR> --json

# 2. If an Owner Inbox entry is pending moderation or conflict_held (multi_user Leader):
python3 eos/epic.py inbox approve <ENTRY_ID> --epic <EPIC_DIR> --by <leader_handle>
python3 eos/epic.py inbox resolve --epic <EPIC_DIR> \
  --winner <WINNING_ID> --supersedes <OTHER_ID> --by <leader_handle> --note "Leader ruling"

# 3. Acknowledge handled Owner Inbox directives before claiming
python3 eos/epic.py inbox ack <ENTRY_ID> --epic <EPIC_DIR> \
  --by <your_agent> --note "Reviewed and pivoting to top card"

# 4. Claim the highest-ranked ready card (or pass --queue-rev from the fresh `ready --json`)
python3 eos/epic.py claim <TOP_CARD_ID> --agent <your_agent> --epic <EPIC_DIR>
```

**Chat-Prompt Conflict Rule & Audited Override:**

- If your prompt was open-ended (*"take the next ready card"*), pivot cleanly to the new top card after `inbox ack`.
- If your prompt pinned a specific card that now conflicts with a Kanban drag or Owner Inbox directive, **do not bypass precedence silently**: post an `@owner` escalation and wait for ruling:

```sh
python3 eos/epic.py board post --from <your_agent> --to @owner --kind escalation \
  --epic <EPIC_DIR> --card <CARD_ID> \
  --message "Pinned task <CARD_ID> conflicts with higher-ranked <TOP_ID>; proceed or pivot?"
```

- Only for an explicit, justified exception (e.g., an owner-authorized parallel lane), pass `--ack-precedence "<reason>"`, which logs `[ack_precedence: ...]` into card `## History` and posts an `@owner` audit note on `.eos-board/`.

[↑ Back to Top](#table-of-contents)

---

## Supply-Chain Tamper Alerts

**Symptom:** `~/.eos/bin/eos verify-repo --strict` fails with **exit code `3`** (`TamperedRepoError`), or `team join` refuses to proceed.

### Diagnosis: Inspect Exact Findings in JSON

Never open an external or untrusted repo in an AI IDE before checking it with your **out-of-repo** global trusted CLI (`~/.eos/bin/eos`, installed via [`scripts/install_global.py`](../../scripts/install_global.py)):

```sh
~/.eos/bin/eos verify-repo --repo /path/to/target-repo --strict --json
```

`verify-repo --strict` inspects four attack surfaces and marks `status: "critical_failed"` or `"warnings"`:

1. **Vendored `eos/` integrity:** Cross-checks `eos/EOS_MANIFEST.json` against your out-of-repo `~/.eos/trusted/OFFICIAL_MANIFEST.json` (plus optional `EOS_MANIFEST.json.sig` SSH signature). Detects modified `eos/*.py` files, missing manifests, non-official `upstream_repo`, or executable code tampering.
2. **Git traps:** Scans `.git/config` (`core.fsmonitor`, `core.hooksPath`, `[include*]`, `credential.helper`, custom smudge/clean filters), executable `.git/hooks/*`, and `.gitattributes` custom drivers.
3. **IDE & DevContainer / MCP traps:** Scans `.vscode/tasks.json` (`folderOpen` autoruns, including JSONC comments and `\u004f` escapes), `.devcontainer/devcontainer.json` & `.eos-local/devcontainer/devcontainer.json` (`initializeCommand`, `privileged: true`, `dockerComposeFile`, `$HOME`/`~/.ssh`/`docker.sock` mounts), and repo-local MCP configs (`.mcp.json`, `.cursor/mcp.json`, `.gemini/settings.json`, `.claude/settings.json`, `.vscode/mcp.json`).
4. **Instruction poisoning & invisible Unicode:** Scans `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.windsurfrules`, `.clinerules`, and `.github/copilot-instructions.md` for rule-override patterns and invisible Unicode Bidi/Tag characters (`U+E0000..U+E007F`).

### Recovery Action

- **If joining an external repo:** **STOP IMMEDIATELY.** Do not open the folder in an AI IDE, do not pass `--allow-unverified-repo`, and do not run `<repo>/eos/epic.py`. Inspect every `critical_findings` and `warnings` entry with the repository maintainer first.
- **If it is your own repo after an intentional upgrade:** Ensure the repo's `eos/` copy was upgraded cleanly via `scripts/install.py --upgrade` from the official EOS release so `eos/EOS_MANIFEST.json` matches `~/.eos/trusted/OFFICIAL_MANIFEST.json`.

[↑ Back to Top](#table-of-contents)

---

## Zero-Trust Sandbox, Dangerous Card, Consent, Capacity and Quota Blocks

In `multi_user` Metaswarms (and on resource-tagged cards), EOS enforces local sovereignty via five fail-closed exceptions. **Coding agents must NEVER pass bypass flags autonomously** (see [`instructions/EOS_GLOBAL_SAFETY_RULE.md`](../../instructions/EOS_GLOBAL_SAFETY_RULE.md)); only a human operator may execute interactive override commands after reviewing the risk.

### 1. `SandboxRequiredError` (Bare-Metal Joiner Block)

- **Cause:** A non-leader collaborator in `multi_user` mode attempted to claim a card outside a verified OCI container (`/.eos-sandbox-verified`) or recognized Cloud Agent environment.
- **Legitimate Path (Recommended):** Run inside the hardened EOS container sandbox (`.eos-local/` mounted read-only, `--cap-drop=ALL`, `--network=none` by default, `--pids-limit=256`):

```sh
~/.eos/bin/eos sandbox status --repo /path/to/repo
~/.eos/bin/eos sandbox init-devcontainer --repo /path/to/repo
~/.eos/bin/eos sandbox shell --repo /path/to/repo
# Or run a single command:
~/.eos/bin/eos sandbox run --repo /path/to/repo -- python3 -m pytest -q
```

- **Legitimate Human Opt-Out (Only if you fully trust the repo on bare metal):**

```sh
~/.eos/bin/eos trust allow-unsandboxed --ack-host-risk --repo /path/to/repo
# Re-enable mandatory sandbox anytime:
~/.eos/bin/eos trust require-sandbox --repo /path/to/repo
```

### 2. `DangerousCardError` (Protected Paths or High-Risk Payloads)

- **Cause:** A peer-authored card's `owns_paths:` targets any of the 23 `DEFAULT_PROTECTED_PATHS` (e.g., `AGENTS.md`, `CLAUDE.md`, `.cursor/`, `.git/`, `.github/workflows/`, `eos/`, `eos_repo_config.yaml`) or contains high-risk shell/override patterns.
- **Legitimate Human Path:** Inspect every line of the card Markdown first (`cat <EPIC_DIR>/_eos/work/<CARD_ID>.md`). Only if you verified and intend the change, run interactively as a human:

```sh
~/.eos/bin/eos trust approve <CARD_ID> --epic <EPIC_DIR> --allow-protected-paths --allow-high-risk
```

### 3. `ConsentRequiredError` (Unapproved or Modified Peer Card)

- **Cause:** Under `multi_user`, a peer-authored card has not been locally SHA-256 approved in `.eos-local/approvals.json`, **or** a peer edited the card's execution payload after you approved it (breaking its canonical hash). (Kanban priority/hold/History edits never break approval.) Note that `--accept-remote-card` is disabled for non-leader joiners.
- **Legitimate Human Path:** Review the card and approve its current SHA-256 digest:

```sh
~/.eos/bin/eos trust status --repo /path/to/repo
~/.eos/bin/eos trust approve <CARD_ID> --epic <EPIC_DIR>
```

### 4. `CapacityExceededError` (Local Hardware / Offered-Cap Limit)

- **Cause:** Card `resources:` exceed either auto-detected hardware (`~/.eos/device_profile.json`) or user-lowered offered caps (`.eos-local/device_profile.json` / Dashboard Governance `Save Capacity Limits`).
- **Legitimate Path:** Filter eligible work with `--fit-local`, adjust offered caps in the Dashboard Governance modal if needed, or intentionally override:

```sh
python3 eos/epic.py device detect
python3 eos/epic.py device show
python3 eos/epic.py ready --epic <EPIC_DIR> --fit-local
# Intentional human override on a single card:
python3 eos/epic.py claim <CARD_ID> --agent <your_agent> --epic <EPIC_DIR> --override-capacity
```

### 5. `QuotaExceededError` (Rolling 24h Contribution Cap)

- **Cause:** Reached a local cap in `.eos-local/usage_ledger.json` (`max_concurrent_agents`, `max_subagents_per_card`, `max_cards_per_day`, `max_daily_tokens`, or `max_daily_cost_usd`).
- **Legitimate Human Path:** Inspect 24h usage, wait for the rolling window, raise caps in Dashboard Governance, reset if testing, or run an interactive human override:

```sh
~/.eos/bin/eos usage show --repo /path/to/repo
# Human-only interactive overrides:
~/.eos/bin/eos usage reset --repo /path/to/repo
~/.eos/bin/eos claim <CARD_ID> --agent <your_agent> --epic <EPIC_DIR> --override-quota
```

[↑ Back to Top](#table-of-contents)

---

## Emergency Metaswarm Pause and Resume

**Symptom:** You need to halt all agents across sessions/IDEs/devices immediately—or agents see `⏸ METASWARM PAUSED BY ...` / `BoardPausedError` and refuse new `claim`, `board reserve`, and agent `new`/`bug` calls.

### Triggering and Lifting Pause (CLI or Chief of Staff MCP)

```sh
# 1. Check current pause and board state
python3 eos/epic.py board status

# 2. Activate Emergency Pause (writes .eos-board/control.json schema v2, bumps pause_epoch)
python3 eos/epic.py board pause --message "Hold all claims: schema migration in progress" --by owner

# 3. Sync pause across devices/teammates (when using cross-device Metaswarm)
python3 eos/epic.py board sync

# 4. Lift Emergency Pause once safe (Leader-only in multi_user mode)
python3 eos/epic.py board resume --message "Migration complete; re-check ready queue" --by owner
```

**Via Chief of Staff MCP (`cos` or `full` profile):** A CoS orchestrator can call `eos_pause(message="...")` and `eos_resume(message="...")` directly (`eos_resume` remains Leader-restricted in `multi_user` mode).

### Agent Pause-Mode Check-In Protocol (`board watch`)

Sending a chat or board message while paused stamps `requires_checkin=true` and **never lifts the pause**. Agents must:

1. Finish their current atomic step without claiming new cards.
2. Enter the `stat()`-gated watch loop:

```sh
python3 eos/epic.py board watch --agent <your_agent> --timeout 30
```

- **Exit code `10` (`OWNER_PROMPT_WHILE_PAUSED`):** Reply via `board post --kind checkin --reply-to <MSG-ID> --to @owner --message "..."`, keep `--status paused`, and re-enter `board watch`.
- **Exit code `11` (`STILL_PAUSED_TIMEOUT`):** Remain paused and re-enter `board watch`.
- **Exit code `0` (`RESUMED`):** Only after explicit `board resume` (or `eos_resume`). Re-check `board status`, `inbox list`, and `ready` before claiming.

### What If `.eos-board/control.json` Is Corrupted?

EOS fails closed: any unreadable or malformed `.eos-board/control.json` reports `corrupted: true` and `paused: true`, blocking new claims until the Leader inspects and runs `epic.py board resume` (which writes a fresh valid v2 state at the next `pause_epoch`).

[↑ Back to Top](#table-of-contents)

---

## Stale Evidence and Append-Only Decisions Failures

### 1. Stale Evidence Drift (`epic.py stale --strict`)

**Symptom:** `epic.py checkpoint` warns about cross-epic stale evidence, or `epic.py stale --strict` exits `1`.

**Diagnosis:** One or more files listed in card `evidence:` (or hash-bound audit claims) were moved, deleted, or modified since they were last verified.

**Recovery:**

```sh
# 1. Inspect every stale item across all epics (use --tracked-only --exclude-private in CI)
python3 eos/epic.py stale --strict --json

# 2. Open the modified/moved file, verify the behavior/tests still hold,
#    update the card's evidence: path (if moved) and History with renewed verification,
#    and re-checkpoint (never blindly refresh a hash to silence warnings!).
python3 eos/epic.py checkpoint --epic <EPIC_DIR>
```

### 2. Append-Only `DECISIONS.md` Integrity Failure

**Symptom:** `epic.py validate --strict` (or `checkpoint`) fails with errors like:

- `DECISIONS.md: D-20261201-01 was edited since HEAD; decisions are append-only`
- `DECISIONS.md: D-20261201-01 exists at HEAD but was removed`
- `DECISIONS.md: existing entries were reordered since HEAD` or `new entries must be appended after all existing entries`

**Diagnosis:** `epic.py validate` diffs `_eos/DECISIONS.md` against `--decisions-base` (default `HEAD`). Only three annotation fields (`DECISION_ANNOTATION_FIELDS`) may be added or edited in place on an already-committed decision:

- `Standing`
- `Amends`
- `Reviewed_by_owner`

Every other edit, deletion, reordering, or mid-file insertion fails validation. *(Note: during an active `git merge`/`rebase`/`cherry-pick`, validate emits a warning and skips the `HEAD` diff until the Git operation completes.)*

**Recovery:**

1. Restore the committed historical decision text (`git diff HEAD -- <EPIC_DIR>/_eos/DECISIONS.md` to inspect).
2. Append a **new** entry at the bottom of `_eos/DECISIONS.md` referencing the old decision via `**Supersedes:** D-YYYYMMDD-NN`:

```markdown
## D-YYYYMMDD-02 — Revised configuration schema ruling

- **Decision:** Adopt schema v2 for stream configs.
- **Rationale:** Supports private local stream isolation cleanly.
- **Supersedes:** D-YYYYMMDD-01
```

3. Re-run `python3 eos/epic.py validate --strict --epic <EPIC_DIR>`.

[↑ Back to Top](#table-of-contents)

---

## Overlapping Owned Paths, Duplicate IDs and Interrupted Writes

### 1. Overlapping Owned Paths or Active Board Reservations

**Symptom:** `claim` fails with `CardClaimedError` citing overlapping `owns_paths` on another active card or an active path reservation in `.eos-board/reservations.json`.

**Recovery:**

```sh
# 1. Inspect active sessions and reservations
python3 eos/epic.py board presence
python3 eos/epic.py board reservations

# 2a. Wait for the other card to release, OR isolate in a separate git worktree:
git worktree add ../wt-<CARD_ID> -b feat/<CARD_ID>
python3 eos/epic.py claim <CARD_ID> --agent <your_agent> --epic <EPIC_DIR> \
  --worktree ../wt-<CARD_ID> --branch feat/<CARD_ID>
# (Allowed unless strict_path_locks: true is set in eos_repo_config.yaml)

# 2b. If an expired or orphaned path reservation is blocking you:
python3 eos/epic.py board unreserve path:<rel/path> --agent <your_agent>
# Or with --force if owned by a confirmed-dead agent:
python3 eos/epic.py board unreserve path:<rel/path> --force

# 2c. Only if you intentionally want concurrent shared-tree edits with manual merge:
python3 eos/epic.py claim <CARD_ID> --agent <your_agent> --epic <EPIC_DIR> --allow-overlap
```

### 2. Offline Duplicate Card IDs (`epic.py renumber`)

**Symptom:** Two collaborators or offline devices created cards with the same ID (e.g., both created `S2-04`) before merging.

**Recovery:** Rename one card cleanly—`renumber` updates the card file, front matter `id:`, heading, and every `depends_on`, `related`, and `OWNER_INBOX.md` reference across the epic:

```sh
python3 eos/epic.py renumber S2-04 S2-05 --epic <EPIC_DIR> --note "Resolve offline ID collision"
python3 eos/epic.py checkpoint --epic <EPIC_DIR>
```

### 3. Interrupted Claim Writes and Storage Recovery

- **Single-file atomicity (`framework/_atomic.py`):** All card, decision, state, and board JSON writes use same-directory `mkstemp` + `flush` + `os.fsync` + `os.replace`. A crash mid-write leaves either the intact previous file or the complete new file—never a truncated zero-byte file.
- **Two-phase claim rollback (`_rollback_claimed_card`):** Because `epic_lock` and `board_lock` are never nested, `claim_card()` writes `_eos/work/<ID>.md` under `epic_lock`, releases `epic_lock`, and then records `.eos-board/` presence under `board_lock`. If the board layer rejects the claim (`BoardPausedError` or `ReservationConflictError`), EOS automatically restores the pre-claim card text cleanly. If the process was `SIGKILL`ed between the two steps, the card sits in `in_progress` without fresh board presence—and `epic.py reclaim --check-stalls` / `reclaim` recovers it safely.
- **Optional claim-store or paper-trail journal recovery:** If your repo enables the legacy `claim_store.py` authority migration or optional `paper_trail.py` artifact lifecycle and a crash leaves an uncommitted marker or tip mismatch, diagnose and recover without silently discarding uncommitted work:

```sh
python3 eos/claim_store.py recover --epic <EPIC_DIR>
python3 eos/paper_trail.py recover --epic <EPIC_DIR>
```

[↑ Back to Top](#table-of-contents)

---

## Honest Operational Boundaries

- **Local POSIX `flock` only:** Card locks, `claim_epoch` CAS, and `_atomic.py` guarantees apply to local POSIX filesystems (macOS/Linux). They are **not** validated on distributed/network filesystems (NFS/SMB) or Windows native locking.
- **Cross-machine locking is eventual:** Across separate laptops or cloud nodes syncing via `epic.py board sync` (`refs/eos/board` or `refs/eos/users/<handle>`), two offline peers can claim the same card before syncing; EOS detects and surfaces the conflict deterministically (`claim_epoch`, `renumber`, `reclaim`, `inbox resolve`) rather than pretending to provide distributed consensus.
- **Multi-file checkpoints are coordinated single-writer:** Keep one checkpoint coordinator per epic and maintain Git history/backups (see [ARCHITECTURE.md](../ARCHITECTURE.md)).

[↑ Back to Top](#table-of-contents)
