# Multi-User Metaswarm Admin Handbook: Cross-Device Sync & Team Governance

Scale EOS beyond one computer in two distinct tracks:

- **Track A (Single Owner, Multiple Devices):** Sync your own second laptop or cloud worker node over hidden orphan Git sibling refs (`eos/epic.py board sync`) with **zero invites** and **zero clutter on `main`**.
- **Track B (Team Leader & Multi-User Governance):** Enable `team.mode: multi_user` in `eos/eos_repo_config.yaml`, issue 10-minute expiring invites, enforce out-of-repo supply-chain verification (`~/.eos/bin/eos verify-repo --strict`), keep mandatory joiner sandboxing and SETI@home quotas intact, moderate peer messages/directives, and administer offline crashes, kicks, and leader transfers.

---

## Table of Contents

1. [Track A vs. Track B: Two Devices vs. Multiple Humans](#track-a-vs-track-b-two-devices-vs-multiple-humans)
2. [Track A: Syncing Your Own Second Device or Cloud Node](#track-a-syncing-your-own-second-device-or-cloud-node)
3. [Track B: Team Leader Setup and Configuration](#track-b-team-leader-setup-and-configuration)
4. [Serverless 10-Minute Invites and Joiner Workflow](#serverless-10-minute-invites-and-joiner-workflow)
5. [Local Execution Sovereignty, Card Consent, and SETI@home Quotas](#local-execution-sovereignty-card-consent-and-setihome-quotas)
6. [Moderation Queue, Owner Inbox Arbitration, and Global Pause](#moderation-queue-owner-inbox-arbitration-and-global-pause)
7. [Handling Offline Laptops, Reclaim, Kick, and Leader Transfer](#handling-offline-laptops-reclaim-kick-and-leader-transfer)
8. [Async Git-Ref Consistency Boundaries and Pluggable BoardTransport](#async-git-ref-consistency-boundaries-and-pluggable-boardtransport)

---

## Track A vs. Track B: Two Devices vs. Multiple Humans

| Dimension | Track A: Same Owner, 2+ Devices | Track B: Multi-User Team Metaswarm |
| :--- | :--- | :--- |
| **`team.mode`** | `solo` *(default)* | `multi_user` |
| **Invites needed?** | **No** | **Yes** (`eos team invite` -> `team join` -> `team accept-join`) |
| **Hidden Git refs used** | `refs/eos/board` *(or per-user refs if `board.layout: per_user_refs`)* | `refs/eos/users/<handle>` (per member) + `refs/eos/control` (Leader) |
| **Joiner sandbox & consent** | Zero friction (all machines are yours) | Mandatory joiner OCI sandbox + canonical SHA-256 `trust approve` + `DangerousCardError` |
| **Messaging & inbox rules** | Direct | `all_authorized`, `moderated`, or `leader_only` + `conflict_held` arbitration |

### Do You Strictly Need Invites If Everyone Already Has GitHub Access?

**No — invites are optional for basic async Git workflows, but strongly recommended for concurrent multi-user Metaswarms.** Two teammates with Git push/pull access can run EOS in default `solo` mode and still see card statuses in `_eos/work/` whenever they push and pull `main`. However, without `team invite` → `team join` (`team.mode: multi_user`), you give up per-user identities & Team Roster messaging (`Message @<handle>`), isolated SSH-signed `refs/eos/users/<handle>` shards, Leader Pause/Resume (`refs/eos/control`), moderation & `team kick`, automatic `verify-repo` + mandatory joiner OCI sandboxing + SETI@home quotas, and `<untrusted_peer_content>` prompt-injection fencing.

[↑ Back to Top](#table-of-contents)

---

## Track A: Syncing Your Own Second Device or Cloud Node

POSIX `flock` works only on one machine's filesystem. To coordinate between your laptop, desktop, and a cloud worker node without touching `main`, EOS uses hidden orphan Git refs as a zero-infrastructure sync bus:

```sh
# Fetch remote board state, merge locally, and push your updated snapshot
python3 eos/epic.py board sync

# Pull-only (inspect peer claims/messages before acting) or push-only
python3 eos/epic.py board sync --pull-only
python3 eos/epic.py board sync --push-only

# Sync against a custom remote or orphan ref
python3 eos/epic.py board sync --remote origin --ref refs/eos/board --json
```

### What `board sync` Does Under the Hood

1. **Zero `main` clutter:** Uses Git plumbing (`git fetch`, `git commit-tree`, `git push`) on orphan refs (`refs/eos/board` in solo mode). Your `main` branch commit graph is untouched.
2. **Lock-free network I/O:** Network `git fetch` and `git push` run **strictly outside** `board_lock` (`GIT_TERMINAL_PROMPT=0`, 30-second timeout).
3. **Deterministic merge:**
   - **Presence:** Last-write-wins by `last_seen` (with `300s` clock-skew clamping).
   - **Messages:** Set-union deduplicated by message `id`, respecting `archive_watermark_ts` so archived messages never resurrect.
   - **Reservations:** Merged cleanly, surfacing any offline duplicate path/card/epic reservations in `reservation_conflicts`.
4. **Card-level distributed lock on `main` (*Pull -> Claim -> Push*):** For actual card status changes in `_eos/work/<ID>.md`, pull `main`, claim your card, and push that single-file claim commit before coding on a card branch so Git's non-fast-forward check catches simultaneous offline claims.

[↑ Back to Top](#table-of-contents)

---

## Track B: Team Leader Setup and Configuration

EOS has **no** separate `eos team init` subcommand. As the repository owner / Team Leader, you enable multi-user governance directly in `eos/eos_repo_config.yaml` (and manage ongoing policies via the Dashboard **Identity & Team Governance** modal).

### 1. Configure Team and Reclaim Governance in Repo Config

```yaml
repo_id: my-project
approval_authority: Team Leader

team:
  mode: multi_user
  leader: alice
  messaging_policy: moderated        # all_authorized | moderated | leader_only
  require_signed_board: false        # set true once members register SSH signing keys
  allowed_signers_file: eos/allowed_signers
  members:
    - uid: alice
      handle: alice
      display_name: Alice
      role: leader
      git_emails:
        - alice@example.com
      aliases: []

reclaim:
  auto_reclaim_enabled: false
  idle_timeout_minutes: 60
  blocking_timeout_minutes: 30
  max_blocking_claim_minutes: 120
  local_stall_minutes: 20
  local_dirty_action: block          # block | todo
  remote_uncommitted_action: todo    # todo | block
  boost_blocking_priority: true
  notify_board: true
```

### 2. Understand Roles and Authority Ranks

| Role | Rank | Capabilities |
| :--- | :--- | :--- |
| `leader` | `3` | All member capabilities + `team invite/accept-join/kick`, `board approve/reject`, `inbox approve/resolve`, `board resume`, `--force` reclaim, and updating `eos/eos_repo_config.yaml` governance |
| `member` | `2` | Claim/release cards, post board messages (subject to `messaging_policy`), sync own `refs/eos/users/<handle>`, propose directives |
| `contributor` | `1` | Same board/card participation with lower directive authority rank than `member` |
| `observer` | `0` | Read-only participation; `MESSAGING_POLICY_MATRIX` denies board posts across all messaging policies |

### 3. Enable SSH Commit Signing for Board Refs (Recommended)

When `team.require_signed_board: true` is set (or when `eos/allowed_signers` exists and Git SSH signing is enabled), `board sync` signs commits with `git commit-tree -S` and verifies incoming peer commits via `git -c gpg.ssh.allowedSignersFile=... verify-commit --raw`:

1. Configure Git SSH signing locally (`gpg.format = ssh`, `user.signingkey = ~/.ssh/id_ed25519.pub`).
2. Add the Leader's entry to `eos/allowed_signers`:

   ```text
   alice ssh-ed25519 AAAA... alice@example.com
   ```

3. When joiners redeem an invite with `--ssh-pub`, `team accept-join` appends their principal key line to `eos/allowed_signers` and resets `.eos-board/verified_refs.json`. Unsigned or mismatched-principal commits are **quarantined** rather than ingested.

### 4. Validate and Commit Configuration

In `multi_user` mode, the **Metaswarm Master Orchestrator** (`orchestrator.enabled`) defaults to **`true`** with conservative safe defaults (`leader_type: human`, `escalation_target: human`, `max_escalation_depth: 3`), monotonically capped by each participant's `~/.eos/master_policy.yaml` so no project config can widen personal safety ceilings or delegate Root Human Escapes (`team kick`, `team leave`, `accept-application`, `decline-application`, `trust revoke`, `allow-unsandboxed`). Set `orchestrator: {enabled: false}` as a 1-switch kill-switch if you want to disable outer-loop ticks. See [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md).

Run strict validation and inspect the resolved monotonic policy before committing:

```sh
python3 eos/epic.py orchestrator policy --json
```

```sh
python3 eos/epic.py validate --strict --epic specs/<ACTIVE_EPIC>
git add eos/eos_repo_config.yaml eos/allowed_signers
git commit -m "Enable multi-user EOS Metaswarm governance"
git push origin main
```

[↑ Back to Top](#table-of-contents)

---

## Serverless 10-Minute Invites and Joiner Workflow

EOS uses **single-use, 10-minute expiring invite URIs** (`eos-invite://v1/...`) that store **only** a SHA-256 `token_hash` on `refs/eos/control` — plaintext invite secrets are never written to disk or Git.

### Step 1 (Leader): Issue an Invite and Sync `refs/eos/control`

```sh
# Issue a 10-minute (600s default; valid range 60..86400s) invite
python3 eos/epic.py team invite --github bob-dev --role member --handle bob --ttl 600

# Push the token_hash to refs/eos/control so the joiner can fetch and redeem it
python3 eos/epic.py board sync --push-only
```

Send the printed `eos-invite://v1/...` notice (containing provenance warnings and the official EOS source URL `https://github.com/novaspivack/eos`) to the invitee over a private channel. You can list pending/active invites anytime:

```sh
python3 eos/epic.py team invites
python3 eos/epic.py team invites --all
```

### Step 2 (Joiner): Verify First with the Global Trusted CLI, Then Join

Never run `<external-repo>/eos/epic.py` from an untrusted checkout. Install the read-only out-of-repo Global Trusted CLI (`~/.eos/trusted/` `0444`, `~/.eos/bin/eos`) once from the official upstream repo:

```sh
python3 /path/to/official-eos/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules
```

Then clone with Git hooks disabled, verify supply-chain integrity strictly, sync `refs/eos/control`, and redeem the invite:

```sh
# 1. Clone without executing repo hooks
git clone -c core.hooksPath=/dev/null <repo-url> target-repo

# 2. Verify EOS_MANIFEST.json, .git/config, .vscode/tasks.json, .devcontainer, MCP configs, and Unicode tags
~/.eos/bin/eos verify-repo --strict --repo target-repo

# 3. Fetch refs/eos/control so the invite hash is present locally
~/.eos/bin/eos board sync --pull-only --repo target-repo

# 4. Redeem the 10-minute invite (enables require_sandbox: true + conservative joiner caps)
~/.eos/bin/eos team join "eos-invite://v1/..." --ssh-pub ~/.ssh/id_ed25519.pub --repo target-repo

# 5. Push your join_requested record on refs/eos/users/<handle>
~/.eos/bin/eos board sync --push-only --repo target-repo
```

What `team join` enforces automatically:

- Runs `verify_repo_security()` and aborts on critical findings (`TamperedRepoError`, exit code `3`).
- Writes `.eos-local/identity.json` (`0600`) with `uid`, `handle`, `role`, `github_username`, and `invite_id`.
- Writes `.eos-local/policy.json` (`0600`) with `joined_multi_user: true`, `require_sandbox: true`, `allow_unsandboxed: false`, and `block_high_risk_cards: true`.
- Writes conservative `.eos-local/device_profile.json` (`0600`) defaults (`max_tier: standard`, GPU/Docker disabled, `max_concurrent_agents: 1`, `max_subagents_per_card: 2`, `max_cards_per_day: 5`).

*(Only a human who fully trusts a repository on bare metal may opt out of sandboxing via `--opt-out-sandbox --ack-host-risk` or `eos trust allow-unsandboxed --ack-host-risk`; agents must never pass these flags.)*

### Step 3 (Leader): Accept the Redeemed Join Request

```sh
# Pull the joiner's refs/eos/users/<handle> shard, accept the invite, and push updated refs/eos/control
python3 eos/epic.py board sync --pull-only
python3 eos/epic.py team accept-join INV-20261206-120000-a1b2c3
python3 eos/epic.py board sync
```

`team accept-join` marks the invite `accepted` (single-use), registers the member in `.eos-board/users.json` with collision checks, and appends their SSH public key to `eos/allowed_signers`. Remember to also add the member to `team.members` in `eos/eos_repo_config.yaml` and commit `eos/allowed_signers` + `eos/eos_repo_config.yaml` to `main` if you want tracked team membership and SSH signing verification on `main`.

[↑ Back to Top](#table-of-contents)

---

## Local Execution Sovereignty, Card Consent, and SETI@home Quotas

In `team.mode: multi_user`, no remote peer push or board message can silently execute code on your machine:

### 1. Canonical SHA-256 Card Consent (`ConsentRequiredError`)

Every peer-authored card is hashed across its execution-relevant fields (`id`, `title`, `stage`, `owns_paths`, `spec`, `decisions`, `depends_on`, `resources`, and body excluding `## History`). Before a collaborator can claim a peer card, a human inspects it and records local approval in gitignored `.eos-local/approvals.json` (`0600`):

```sh
# Review the card and approve its current canonical SHA-256 hash
~/.eos/bin/eos trust approve S1-03 --epic specs/EPIC_001_APP --repo target-repo

# Inspect repo trust status, policy, sandbox detection, and approved count
~/.eos/bin/eos trust status --repo target-repo
```

If a peer later modifies the card's scope or `owns_paths`, the SHA-256 hash changes and `claim` fails closed again until re-approved. *(Note: `claim --accept-remote-card` is disabled for `joined_multi_user` collaborators and disabled across all MCP profiles; only `team.leader` may use it interactively on non-dangerous cards.)*

### 2. Protected-Path & High-Risk Payload Block (`DangerousCardError`)

`claim` and `trust approve` automatically block peer cards targeting any of the default protected paths (`eos/**`, `.eos-local/**`, `.eos-board/**`, `.github/**`, `.git/**`, `.gitmodules`, `.gitattributes`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.windsurfrules`, `.clinerules`, `.cursor/**`, `.vscode/**`, `.devcontainer/**`, `.devcontainer.json`, `.mcp.json`, `.gemini/**`, `.claude/**`, `.codex/**`, `.env`, `.env.*`, or custom `security.protected_paths`) or containing high-risk shell/exfil patterns (`curl|sh`, `~/.ssh`, `~/.aws`, `.env`, `base64 -d`, `/dev/tcp`, `nc -e`, rule overrides).

Only an interactive human in a local terminal can override this after inspecting every line:

```sh
~/.eos/bin/eos trust approve S1-03 --epic specs/EPIC_001_APP --allow-protected-paths --allow-high-risk --repo target-repo
```

### 3. Mandatory Joiner Sandbox & SETI@home Rolling 24h Quotas

- **Joiner Sandbox (`SandboxRequiredError`):** Work inside `~/.eos/bin/eos sandbox shell --repo target-repo`, `eos sandbox run`, or `.eos-local/devcontainer/`. See [CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md).
- **SETI@home Quotas (`QuotaExceededError`):** Joiners and contributors cap local resource donations in `.eos-local/device_profile.json` (or Dashboard **Identity & Team Governance** -> **Save Capacity & Quota Limits**) and track rolling 24h usage in `.eos-local/usage_ledger.json` (`0600`):

```sh
~/.eos/bin/eos usage show --repo target-repo
~/.eos/bin/eos usage record --tokens 12000 --cost-usd 0.08 --card S1-03 --repo target-repo
~/.eos/bin/eos usage reset --repo target-repo
```

Quota keys: `max_concurrent_agents`, `max_subagents_per_card`, `max_cards_per_day`, `max_daily_tokens`, and `max_daily_cost_usd`.

[↑ Back to Top](#table-of-contents)

---

## Moderation Queue, Owner Inbox Arbitration, and Global Pause

### 1. Peer Message Firewall and Moderation Queue

All non-`local_self` board messages and peer cards are sanitized (stripping ANSI/VT100, C0/C1, bidi overrides, and `U+E0000..U+E007F` Unicode tags), stamped `peer_cannot_authorize_execution: true`, and wrapped in `<untrusted_peer_content>` fences.

When `team.messaging_policy` is `moderated` (or `leader_only` for targeted non-broadcast posts), non-leader messages enter `.eos-board/moderation.json` (`pending_moderation`). The Leader reviews them in the Dashboard **Board & Swarms** tab (**Moderation Queue**, plus opt-in **`🔔 Alerts`** desktop notifications for escalations and pauses) or via CLI:

```sh
# List pending (or --all) moderated messages
python3 eos/epic.py board moderation
python3 eos/epic.py board moderation --all

# Approve (optionally editing the message) or reject
python3 eos/epic.py board approve MSG-20261206-120500-ab12cd
python3 eos/epic.py board reject MSG-20261206-120501-ef34ab --reason "Off-topic broadcast"

# Publish moderation receipts on refs/eos/control
python3 eos/epic.py board sync
```

### 2. Owner Inbox Moderation and Conflict Arbitration

- Lower-rank directives in `multi_user` mode land in `pending_moderation` until approved by the Leader:

  ```sh
  python3 eos/epic.py inbox approve OI-20261206-121000-001 --epic specs/EPIC_001_APP
  ```

- When two equal-rank peers issue conflicting scoped directives (`conflict_held`), `claim` blocks affected cards until the Leader picks a winner:

  ```sh
  python3 eos/epic.py inbox resolve --epic specs/EPIC_001_APP \
    --winner OI-20261206-121000-001 --supersedes OI-20261206-121005-002 \
    --note "Use strict schema validation first"
  ```

### 3. Global Emergency Pause and Causal Control Lattice

When the Leader (or solo owner) pauses the Metaswarm:

```sh
python3 eos/epic.py board pause --message "Stop all claims: hotfix landing on main"
python3 eos/epic.py board sync
```

- `refs/eos/control` carries `.eos-board/control.json` schema v2 (`pause_epoch`, `control_id`, `supersedes_control_id`, `authority_rank`, `paused`).
- Concurrent control merges follow a formally verified **causal control lattice** (`EOSControlSync.tla`, `2.9M+` states): **Pause always beats concurrent Resume**, and corrupt `control.json` files fail closed (`paused: true`) with quarantine.
- Only the **Team Leader** can lift a global pause (`eos board resume`), unless a local participant explicitly sets `"ignore_remote_pause": true` in their own `.eos-local/policy.json` (which only affects local claims and never overrides the Leader's `refs/eos/control`).

[↑ Back to Top](#table-of-contents)

---

## Handling Offline Laptops, Reclaim, Kick, and Leader Transfer

### 1. Reclaiming Offline or Stalled Cards

If a teammate closes their laptop or an agent process crashes mid-card, the rest of the swarm keeps working on unrelated cards. To inspect and recover the stalled card:

```sh
# 4-signal stall check (claim age, presence last_seen, local transcript mtime, owner_pid + dirty tree)
python3 eos/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP

# Reclaim a specific stalled/offline card (returns remote_offline to todo by default)
python3 eos/epic.py reclaim S1-04 --by alice --reason "Teammate laptop offline > 60m" --epic specs/EPIC_001_APP

# Sweep all stalled cards under eos_repo_config.yaml `reclaim:` thresholds
python3 eos/epic.py reclaim --sweep --epic specs/EPIC_001_APP
```

- **Leader-only `--force`:** In `multi_user` mode, only `team.leader` can pass `--force` to reclaim a card whose holder appears healthy.
- **Priority boost:** Reclaimed blocking cards are automatically boosted to top-of-queue priority when `reclaim.boost_blocking_priority` is `true` (default).
- **Safety for stale sessions:** Reclaim increments `claim_epoch`. When the offline laptop later reconnects, any stale write fails closed with `StaleClaimEpochError`.

### 2. Revoking a Member (`team kick`)

If a contributor leaves the project or compromises a key, the Team Leader runs:

```sh
python3 eos/epic.py team kick bob --by alice --reason "Contract ended"
python3 eos/epic.py board sync
```

`team kick` atomically (verified across `CommunityMembershipMatrix.lean` `288` states and `EOSCommunityApplicationFlow.tla` `401` states):

1. Records `bob` in `control.revoked_members` (bumping `pause_epoch` / `control_id`) so peers stop ingesting `refs/eos/users/bob`.
2. Marks any open invites for `bob` as `revoked`.
3. Strips `bob`'s SSH keys from `eos/allowed_signers` and clears `.eos-board/verified_refs.json`.
4. Drops all active reservations held by `bob`, marks `bob`'s presence `offline`, reclaims active claimed cards, and prints your GitHub repository Access Settings URL so you remember to revoke Git push access on GitHub as well. *(Remember to commit and push the updated `eos/allowed_signers` and remove `bob` from `team.members` in `eos/eos_repo_config.yaml`.)*

### 3. Transferring Leadership

The current `team.leader` can transfer leadership in the Dashboard **Identity & Team Governance** modal (which invokes `update_team_governance(transfer_leader_to=...)` to atomically update `team.leader` and member roles in `eos/eos_repo_config.yaml`) or by editing `team.leader` and `team.members` directly in `eos/eos_repo_config.yaml`, committing to `main`, and running `board sync`.

[↑ Back to Top](#table-of-contents)

---

## Async Git-Ref Consistency Boundaries and Pluggable BoardTransport

### Honest Async Consistency Boundaries

- **Git-ref sync is asynchronous / eventual:** `refs/eos/users/<handle>` and `refs/eos/control` do not provide real-time distributed locks across disconnected machines. Two offline teammates can claim the same card locally before syncing; `board sync` surfaces the `reservation_conflicts` deterministically, and *Pull -> Claim -> Push* on `main` prevents silent overwrites.
- **Built-in anti-DoS and clock-skew bounds (`framework/eos_board.py`):** Sync enforces `2 MiB` max snapshot blob (`MAX_SYNC_BLOB_BYTES`), `2048 B` max message (`MAX_MESSAGE_BYTES`), `100` active messages per peer (`MAX_MESSAGES_PER_PEER`), `300s` future clock-skew clamp (`MAX_CLOCK_SKEW_SECONDS`), `7200s` max reservation TTL, and `20` max reservations per user.
- **Git host access control matters:** Because `refs/eos/users/<handle>` and `refs/eos/control` live on your Git remote, anyone with Git push access to the repo can write refs on the remote; signed board verification (`require_signed_board: true`) ensures only valid SSH-signed commits matching `eos/allowed_signers` are accepted by peers, and `team kick` reminds you to revoke Git remote permissions on your Git host.

### Pluggable `BoardTransport` (Sub-Second Real-Time Sync)

Teams needing millisecond cross-host sync (e.g., Redis, NATS, or an internal HTTP relay) can implement a `BoardTransport` subclass (`on_presence_updated`, `on_message_posted`, `pull_remote`):

1. Configure `board.transport: "my_pkg.eos_transport:RedisBoardTransport"` in `eos/eos_repo_config.yaml`.
2. Because Git-tracked config can never authorize arbitrary Python imports, **every participant** must explicitly allowlist that exact `module:Class` string in their local gitignored `.eos-local/policy.json` (or `~/.eos/local_policy.json`, mode `0600`):

```json
{
  "allowed_transports": [
    "my_pkg.eos_transport:RedisBoardTransport"
  ]
}
```

Unallowlisted transports fail closed with `BoardPolicyError`.

### Cross-User Rule and Naming Alignment (4-Layer Precedence)

When multiple contributors bring different personal IDE rules (`~/.cursor/`, `~/.claude/`, `~/.gemini/`), EOS prevents cross-user schema drift via a strict 4-layer precedence order:

1. **Local Host Safety:** A contributor's own zero-trust protections (`~/.eos/bin/eos`, `verify-repo --strict`, container sandbox, `DangerousCardError`, local SETI@home quotas) always win on their own machine.
2. **EOS Mechanical Invariants:** `epic.py` and `validate --strict` reject incompatible card IDs (`CARD_ID_RE`), decision IDs (`D-YYYYMMDD-NN`), edited past decisions, or missing fields mechanically — a teammate's personal rule cannot corrupt the repo's EOS graph.
3. **Shared Repo Contract:** Committed `eos/eos_repo_config.yaml`, `AGENTS.md`, `_eos/EPIC.md`, and `_eos/DECISIONS.md` define one team-wide epic/spec naming and workflow contract (defaulting to unique-keyed `EPIC_<EEE>_<XXX>` / `<EEE>_<NNN>_<XXX>_<NAME>.md` for new work).
4. **Personal User Rules:** Personal ergonomics apply only where they do not conflict with Layers 1–3; agents flag any clash immediately with a recommended resolution instead of silently diverging.

### Further Reading

- [Security Model](../../SECURITY.md)
- [Cloud Workers & Sandboxes Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)
- [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)
- [Verification Matrix](../VERIFICATION.md)

[↑ Back to Top](#table-of-contents)
