# Multi-User Metaswarm Admin Handbook: Cross-Device Sync & Team Governance

Scale EOS beyond a single computer — either across your own second laptop and cloud nodes (`solo` mode) or across a full multi-user team (`team.mode: multi_user`) with expiring invites, supply-chain verification, joiner sandboxing, moderation, and crash recovery. This guide is for multi-device solo developers, repository Team Leaders, and contributing teammates.

## Table of Contents

1. [Track A vs. Track B: Two Devices vs. Multiple Humans](#track-a-vs-track-b-two-devices-vs-multiple-humans)
2. [Track A: Syncing Your Own Second Device or Cloud Node](#track-a-syncing-your-own-second-device-or-cloud-node)
3. [Track B: Team Leader Setup and Configuration](#track-b-team-leader-setup-and-configuration)
4. [Serverless 10-Minute Invites and Joiner Workflow](#serverless-10-minute-invites-and-joiner-workflow)
5. [Local Execution Sovereignty, Card Consent, and SETI@home Quotas](#local-execution-sovereignty-card-consent-and-setihome-quotas)
6. [Moderation Queue, Owner Inbox Arbitration, and Global Pause](#moderation-queue-owner-inbox-arbitration-and-global-pause)
7. [Handling Offline Laptops, Reclaim, Kick, and Leader Transfer](#handling-offline-laptops-reclaim-kick-and-leader-transfer)
8. [Async Git-Ref Consistency Boundaries and Pluggable BoardTransport](#async-git-ref-consistency-boundaries-and-pluggable-boardtransport)
9. [Related Documentation](#related-documentation)

---

## Track A vs. Track B: Two Devices vs. Multiple Humans

EOS separates **single-owner multi-device sync** from **multi-user team governance** so solo users get zero security ceremony while teams get full zero-trust protection.

| Dimension | Track A: Same Owner, 2+ Devices | Track B: Multi-User Team Metaswarm |
| :--- | :--- | :--- |
| **`team.mode`** | `solo` *(default)* | `multi_user` |
| **Invites needed?** | **No** | **Yes** (`team invite` → `team join` → `team accept-join`) |
| **Hidden Git refs used** | `refs/eos/board` *(or per-user refs if `board.layout: per_user_refs`)* | `refs/eos/users/<handle>` (per member) + `refs/eos/control` (Leader) |
| **Joiner sandbox & consent** | Zero friction (all machines are yours) | Mandatory joiner OCI sandbox, canonical SHA-256 `trust approve`, and `DangerousCardError` |
| **Messaging & inbox rules** | Direct | `all_authorized`, `moderated`, or `leader_only` plus `conflict_held` arbitration |

### Do You Strictly Need Invites If Everyone Already Has GitHub Access?

**No — invites are optional for basic async Git workflows, but strongly recommended for concurrent multi-user Metaswarms.** Two teammates with Git push/pull access can run EOS in default `solo` mode and still share `_eos/work/` card state whenever they push and pull `main`.

However, enabling `team.mode: multi_user` with `team invite` → `team join` unlocks six team-safety guarantees that `solo` mode does not provide:

- **Per-user identities & Team Roster:** Address teammates directly (`Message @<handle>`) with unambiguous attribution.
- **Isolated SSH-signed shards:** Each member writes only to their own `refs/eos/users/<handle>` ref rather than overwriting a shared ref.
- **Leader Pause/Resume (`refs/eos/control`):** Halt all claims globally during hotfixes or security reviews.
- **Moderation & revocation (`team kick`):** Moderate peer messages/directives and revoke departed or compromised contributors atomically.
- **Supply-chain & sandbox protection:** Automatic `verify-repo` integrity checks, mandatory joiner OCI sandboxes, and rolling 24-hour SETI@home quotas.
- **Prompt-injection fencing:** Peer-authored content is sanitized and wrapped in `<untrusted_peer_content>` delimiters automatically.

[↑ Back to Top](#table-of-contents)

---

## Track A: Syncing Your Own Second Device or Cloud Node

POSIX `flock` works only on one machine's filesystem. To coordinate between your laptop, desktop, and a cloud worker node without touching `main`, EOS uses hidden orphan Git sibling refs as a zero-infrastructure sync bus (`board sync`):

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

- **Zero `main` clutter:** Uses Git plumbing (`git fetch`, `git commit-tree`, `git push`) on orphan refs (`refs/eos/board` in `solo` mode), leaving your `main` branch commit graph untouched.
- **Lock-free network I/O:** Network `git fetch` and `git push` execute **strictly outside** `board_lock` (`GIT_TERMINAL_PROMPT=0`, `30`-second timeout).
- **Deterministic merge:** Presence uses last-write-wins by `last_seen` (with `300s` clock-skew clamping); messages merge by set-union on message `id` while honoring `archive_watermark_ts` so archived messages never resurrect; reservations merge cleanly and surface offline duplicates in `reservation_conflicts`.
- **Card-level distributed lock on `main` (*Pull → Claim → Push*):** For actual card status changes in `_eos/work/<ID>.md`, pull `main`, claim your card, and push that single-file claim commit before coding on a card branch so Git's non-fast-forward check catches simultaneous offline claims.

[↑ Back to Top](#table-of-contents)

---

## Track B: Team Leader Setup and Configuration

EOS has **no** separate `eos team init` subcommand. As the repository owner and Team Leader, you enable multi-user governance directly in `eos/eos_repo_config.yaml` and manage ongoing policies in the Dashboard **Identity & Team Governance** modal.

### 1. Configure Team and Reclaim Governance in Repo Config

Add the `team:` and `reclaim:` blocks to `eos/eos_repo_config.yaml`:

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

Every participant holds one of four ranked roles enforced by `MESSAGING_POLICY_MATRIX` and EOS governance checks:

| Role | Rank | Capabilities |
| :--- | :---: | :--- |
| **`leader`** | `3` | Full governance: issue/accept invites (`team invite`, `team accept-join`), revoke members (`team kick`), moderate messages/inbox (`board approve`/`reject`, `inbox approve`/`resolve`), resume pauses (`board resume`), `--force` reclaim, and edit `eos/eos_repo_config.yaml`. |
| **`member`** | `2` | Claim and release cards, post board messages (subject to `messaging_policy`), sync own `refs/eos/users/<handle>`, and propose directives. |
| **`contributor`** | `1` | Same board and card participation as `member`, with lower directive authority rank during Owner Inbox arbitration. |
| **`observer`** | `0` | Read-only participation; `MESSAGING_POLICY_MATRIX` denies board posts across all messaging policies. |

### 3. Enable SSH Commit Signing for Board Refs (Recommended)

When `team.require_signed_board: true` is set — or whenever `eos/allowed_signers` exists and Git SSH signing is configured — `board sync` signs commits with `git commit-tree -S` and verifies incoming peer commits via `git -c gpg.ssh.allowedSignersFile=... verify-commit --raw`:

1. **Configure Git SSH signing locally:** Set `gpg.format = ssh` and `user.signingkey = ~/.ssh/id_ed25519.pub` in Git.
2. **Add the Leader's principal line to `eos/allowed_signers`:**

   ```text
   alice ssh-ed25519 AAAA... alice@example.com
   ```

3. **Auto-enroll joiner keys:** When joiners redeem an invite with `--ssh-pub`, `team accept-join` appends their principal key line to `eos/allowed_signers` and resets `.eos-board/verified_refs.json`. Unsigned or mismatched-principal commits are **quarantined** rather than ingested.

### 4. Validate, Inspect Orchestrator Policy, and Commit

In `multi_user` mode, the **Metaswarm Master Orchestrator** (`orchestrator.enabled`) defaults to **`true`** with conservative defaults (`leader_type: human`, `escalation_target: human`, `max_escalation_depth: 3`). Every participant's local `~/.eos/master_policy.yaml` monotonically caps project policy so no repo config can widen authority or delegate Root Human Escapes (`team kick`, `team leave`, `accept-application`, `decline-application`, `trust revoke`, `allow-unsandboxed`).

To disable outer-loop orchestrator ticks with a single switch, add `orchestrator: {enabled: false}` to `eos/eos_repo_config.yaml` (see the [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

Inspect your resolved policy, validate strictly, and push the configuration:

```sh
# 1. Inspect resolved monotonic Master -> Parent -> Project policy
python3 eos/epic.py orchestrator policy --json

# 2. Validate active epic and commit governance config to main
python3 eos/epic.py validate --strict --epic specs/<ACTIVE_EPIC>
git add eos/eos_repo_config.yaml eos/allowed_signers
git commit -m "Enable multi-user EOS Metaswarm governance"
git push origin main
```

[↑ Back to Top](#table-of-contents)

---

## Serverless 10-Minute Invites and Joiner Workflow

EOS requires no invite server. It mints **single-use, 10-minute expiring invite URIs** (`eos-invite://v1/...`) and stores **only** a SHA-256 `token_hash` on `refs/eos/control` — plaintext invite secrets are never written to disk or Git.

### Step 1 (Leader): Issue an Invite and Sync `refs/eos/control`

```sh
# Issue a 10-minute invite (600s default; valid range 60..86400s)
python3 eos/epic.py team invite --github bob-dev --role member --handle bob --ttl 600

# Push the token_hash to refs/eos/control so the joiner can fetch and redeem it
python3 eos/epic.py board sync --push-only

# List active or all invites anytime
python3 eos/epic.py team invites
python3 eos/epic.py team invites --all
```

Send the printed `eos-invite://v1/...` notice (which includes provenance warnings and the official EOS URL `https://github.com/novaspivack/eos`) to the invitee over a private channel.

### Step 2 (Joiner): Verify First With the Global Trusted CLI, Then Join

Never execute `<external-repo>/eos/epic.py` from an untrusted checkout. Install the read-only out-of-repo **Global Trusted CLI** (`~/.eos/trusted/` `0444`, `~/.eos/bin/eos`) once from the official upstream repo:

```sh
# Install the out-of-repo Global Trusted CLI once
python3 /path/to/official-eos/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules
```

Then clone with Git hooks disabled, run strict supply-chain verification, fetch `refs/eos/control`, and redeem the invite:

```sh
# 1. Clone without executing repo hooks
git clone -c core.hooksPath=/dev/null <repo-url> target-repo

# 2. Verify EOS_MANIFEST.json, .git/config, IDE tasks, DevContainer, MCP configs, and Unicode tags
~/.eos/bin/eos verify-repo --strict --repo target-repo

# 3. Fetch refs/eos/control so the invite hash is present locally
~/.eos/bin/eos board sync --pull-only --repo target-repo

# 4. Redeem the 10-minute invite (enables require_sandbox: true + conservative joiner caps)
~/.eos/bin/eos team join "eos-invite://v1/..." --ssh-pub ~/.ssh/id_ed25519.pub --repo target-repo

# 5. Push your join_requested record on refs/eos/users/<handle>
~/.eos/bin/eos board sync --push-only --repo target-repo
```

What `team join` enforces automatically on your machine:

- **Strict verification gate:** Runs `verify_repo_security()` and aborts on critical findings (`TamperedRepoError`, exit code `3`).
- **Private local identity (`0600`):** Writes `.eos-local/identity.json` with `uid`, `handle`, `role`, `github_username`, and `invite_id`.
- **Mandatory sandbox policy (`0600`):** Writes `.eos-local/policy.json` with `joined_multi_user: true`, `require_sandbox: true`, `allow_unsandboxed: false`, and `block_high_risk_cards: true`.
- **Conservative hardware & quota caps (`0600`):** Writes `.eos-local/device_profile.json` defaulting to `max_tier: standard`, GPU and Docker disabled, `max_concurrent_agents: 1`, `max_subagents_per_card: 2`, and `max_cards_per_day: 5`.

*(Only a human who inspects and fully trusts a repository on bare metal may opt out of sandboxing from a local terminal; agents must never pass bare-metal opt-out flags.)*

```sh
# Human-only bare-metal sandbox opt-out (never run autonomously by an agent)
~/.eos/bin/eos trust allow-unsandboxed --ack-host-risk --repo target-repo
```

### Step 3 (Leader): Accept the Redeemed Join Request

```sh
# Pull the joiner's refs/eos/users/<handle> shard, accept the invite, and sync refs/eos/control
python3 eos/epic.py board sync --pull-only
python3 eos/epic.py team accept-join INV-20261206-120000-a1b2c3
python3 eos/epic.py board sync
```

`team accept-join` marks the invite `accepted` (single-use), registers the member in `.eos-board/users.json` with collision checks, and appends their SSH public key to `eos/allowed_signers`. Remember to also add the member to `team.members` in `eos/eos_repo_config.yaml` and commit `eos/allowed_signers` + `eos/eos_repo_config.yaml` to `main` for tracked membership and SSH signing verification.

[↑ Back to Top](#table-of-contents)

---

## Local Execution Sovereignty, Card Consent, and SETI@home Quotas

In `team.mode: multi_user`, no remote peer push or board message can silently execute code on your machine. Three independent local gates protect your host, credentials, and LLM budget.

### 1. Canonical SHA-256 Card Consent (`ConsentRequiredError`)

Every peer-authored card is hashed across its execution-relevant fields (`id`, `title`, `stage`, `owns_paths`, `spec`, `decisions`, `depends_on`, `resources`, and body excluding `## History`). Before you can claim a peer card, a human inspects it and records approval in gitignored `.eos-local/approvals.json` (`0600`):

```sh
# Review the card and approve its current canonical SHA-256 hash
~/.eos/bin/eos --repo target-repo trust approve S1-03 --epic specs/EPIC_001_APP

# Inspect repo trust status, policy, sandbox detection, and approved card count
~/.eos/bin/eos trust status --repo target-repo
```

If a peer later modifies the card's scope or `owns_paths`, the SHA-256 hash changes and `claim` fails closed again until re-approved. *(Note: `claim --accept-remote-card` is disabled for `joined_multi_user` collaborators and disabled across all MCP profiles; only `team.leader` may use it interactively on non-dangerous cards.)*

### 2. Protected-Path & High-Risk Payload Block (`DangerousCardError`)

`claim` and `trust approve` automatically block peer cards that target sensitive files or contain dangerous shell/exfiltration patterns:

| Protection Category | Paths / Patterns Blocked by Default |
| :--- | :--- |
| **EOS & Git Internals** | `eos/**`, `.eos-local/**`, `.eos-board/**`, `.git/**`, `.github/**`, `.gitmodules`, `.gitattributes` |
| **Agent Rules & IDE Configs** | `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.windsurfrules`, `.clinerules`, `.cursor/**`, `.vscode/**`, `.gemini/**`, `.claude/**`, `.codex/**` |
| **Containers, MCP & Secrets** | `.devcontainer/**`, `.devcontainer.json`, `.mcp.json`, `.env`, `.env.*`, plus custom `security.protected_paths` |
| **High-Risk Shell / Exfil Patterns** | `curl|sh`, `~/.ssh`, `~/.aws`, `.env`, `base64 -d`, `/dev/tcp`, `nc -e`, and rule-override phrases |

Only an interactive human in a local terminal can override `DangerousCardError` after inspecting every line:

```sh
# Human-only explicit override after reviewing protected paths and payload content
~/.eos/bin/eos --repo target-repo trust approve S1-03 --epic specs/EPIC_001_APP \
  --allow-protected-paths --allow-high-risk
```

### 3. Mandatory Joiner Sandbox & SETI@home Rolling 24h Quotas

- **Joiner Sandbox (`SandboxRequiredError`):** Work inside a verified OCI container (`eos sandbox shell` or `eos sandbox run`) or `.eos-local/devcontainer/`. See the [Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) for container setup and kernel CFS limits.
- **SETI@home Quotas (`QuotaExceededError`):** Joiners and contributors cap local resource donations in `.eos-local/device_profile.json` (or via Dashboard **Identity & Team Governance** → **Save Capacity & Quota Limits**) and track rolling 24-hour usage in `.eos-local/usage_ledger.json` (`0600`):

| Quota Key | Joiner Default | Meaning |
| :--- | :---: | :--- |
| `max_concurrent_agents` | `1` | Max simultaneous active local claims on this repo |
| `max_subagents_per_card` | `2` | Exported as `EOS_MAX_SUBAGENTS` inside sandboxes |
| `max_cards_per_day` | `5` | Max `claim` events allowed in a rolling 24-hour window |
| `max_daily_tokens` | `null` *(unlimited)* | Max tokens logged in a rolling 24-hour window |
| `max_daily_cost_usd` | `null` *(unlimited)* | Max USD cost logged in a rolling 24-hour window |

```sh
# Inspect rolling 24h usage, record spend, or reset the local ledger
~/.eos/bin/eos usage show --repo target-repo
~/.eos/bin/eos usage record --tokens 12000 --cost-usd 0.08 --card S1-03 --repo target-repo
~/.eos/bin/eos usage reset --repo target-repo
```

[↑ Back to Top](#table-of-contents)

---

## Moderation Queue, Owner Inbox Arbitration, and Global Pause

### 1. Peer Message Firewall and Moderation Queue

Every non-`local_self` board message and peer card passes through a deterministic sanitizer before your agents or Dashboard see it. EOS strips ANSI/VT100 escapes, C0/C1 control characters, bidi overrides, and `U+E0000..U+E007F` Unicode tags, stamps `peer_cannot_authorize_execution: true`, and wraps the text in `<untrusted_peer_content>` delimiters.

When `team.messaging_policy` is `moderated` (or `leader_only` for targeted non-broadcast posts), non-leader messages enter `.eos-board/moderation.json` (`pending_moderation`). The Team Leader reviews them in the Dashboard **Board & Swarms** tab (**Moderation Queue**, paired with opt-in **`🔔 Alerts`** desktop notifications) or via the CLI:

```sh
# List pending (or --all) moderated messages
python3 eos/epic.py board moderation
python3 eos/epic.py board moderation --all

# Approve or reject a moderated message
python3 eos/epic.py board approve MSG-20261206-120500-ab12cd
python3 eos/epic.py board reject MSG-20261206-120501-ef34ab --reason "Off-topic broadcast"

# Publish moderation receipts on refs/eos/control
python3 eos/epic.py board sync
```

### 2. Owner Inbox Moderation and Conflict Arbitration

Lower-rank directives in `multi_user` mode land in `pending_moderation` until approved by the Team Leader. When two equal-rank peers issue conflicting scoped directives (`conflict_held`), `claim` blocks affected cards until the Leader picks a winner:

```sh
# Approve a pending lower-rank Owner Inbox directive
python3 eos/epic.py inbox approve OI-20261206-121000-001 --epic specs/EPIC_001_APP

# Arbitrate conflicting equal-rank directives by choosing a winner
python3 eos/epic.py inbox resolve --epic specs/EPIC_001_APP \
  --winner OI-20261206-121000-001 --supersedes OI-20261206-121005-002 \
  --note "Use strict schema validation first"
```

### 3. Global Emergency Pause and Causal Control Lattice

When the Team Leader (or solo owner) pauses the Metaswarm, the pause signal propagates via `refs/eos/control` (`.eos-board/control.json` schema v2 carrying `pause_epoch`, `control_id`, `supersedes_control_id`, `authority_rank`, and `paused`):

```sh
# Pause all new claims globally and push control state
python3 eos/epic.py board pause --message "Stop all claims: hotfix landing on main"
python3 eos/epic.py board sync
```

Concurrent control merges obey a formally verified **causal control lattice** (`EOSControlSync.tla`, `2.9M+` states): **Pause always beats concurrent Resume**, and corrupt `control.json` files fail closed (`paused: true`) with quarantine. Only the **Team Leader** can lift a global pause (`board resume`), unless a local participant sets `"ignore_remote_pause": true` in their own `.eos-local/policy.json` (which affects only local claims and never overrides `refs/eos/control`).

[↑ Back to Top](#table-of-contents)

---

## Handling Offline Laptops, Reclaim, Kick, and Leader Transfer

### 1. Reclaiming Offline or Stalled Cards

If a teammate closes their laptop or an agent process crashes mid-card, the rest of the swarm continues on unrelated cards. Inspect 4-signal liveness (claim age, board presence `last_seen`, local transcript mtime, and OS `owner_pid` + dirty tree check) and reclaim stalled cards cleanly:

```sh
# Check 4-signal stall status across active cards
python3 eos/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP

# Reclaim a specific offline/stalled card (returns remote_offline to todo by default)
python3 eos/epic.py reclaim S1-04 --by alice --reason "Teammate laptop offline > 60m" --epic specs/EPIC_001_APP

# Sweep all stalled cards under eos_repo_config.yaml `reclaim:` thresholds
python3 eos/epic.py reclaim --sweep --epic specs/EPIC_001_APP
```

- **Leader-only `--force`:** In `multi_user` mode, only `team.leader` can pass `--force` to reclaim a card whose holder appears healthy.
- **Blocking priority boost:** Reclaimed blocking cards automatically move to top-of-queue priority when `reclaim.boost_blocking_priority` is `true` (default).
- **Stale-session safety:** Reclaim increments `claim_epoch`. When the offline laptop later reconnects, any stale write fails closed with `StaleClaimEpochError`.

### 2. Revoking a Member (`team kick`)

If a contributor leaves the project or compromises a key, the Team Leader revokes them and syncs `refs/eos/control`:

```sh
# Revoke member access and sync the revocation control record
python3 eos/epic.py team kick bob --by alice --reason "Contract ended"
python3 eos/epic.py board sync
```

Verified across `CommunityMembershipMatrix.lean` (`288` states) and `EOSCommunityApplicationFlow.tla` (`401` states), `team kick` atomically:

1. **Records revocation:** Adds `bob` to `control.revoked_members` (bumping `pause_epoch` and `control_id`) so peers immediately stop ingesting `refs/eos/users/bob`.
2. **Invalidates invites:** Marks any open invites for `bob` as `revoked`.
3. **Strips SSH keys:** Removes `bob`'s keys from `eos/allowed_signers` and clears `.eos-board/verified_refs.json`.
4. **Cleans active locks & prompts GitHub check:** Drops `bob`'s active reservations, marks `bob` `offline`, reclaims active claimed cards, and prints your GitHub repository Access Settings URL so you remember to revoke Git push access on GitHub as well. *(Remember to commit and push updated `eos/allowed_signers` and remove the user from `team.members` in `eos/eos_repo_config.yaml`.)*

### 3. Transferring Leadership

The current `team.leader` can transfer leadership from the Dashboard **Identity & Team Governance** modal (which invokes `update_team_governance(transfer_leader_to=...)` to atomically update `team.leader` and member roles in `eos/eos_repo_config.yaml`), or by editing `team.leader` and `team.members` directly, committing to `main`, and running `board sync`.

[↑ Back to Top](#table-of-contents)

---

## Async Git-Ref Consistency Boundaries and Pluggable BoardTransport

### Honest Async Consistency Boundaries

- **Git-ref sync is asynchronous / eventual:** `refs/eos/users/<handle>` and `refs/eos/control` do not provide real-time distributed locks across disconnected machines. Two offline teammates can claim the same card locally before syncing; `board sync` surfaces `reservation_conflicts` deterministically, and *Pull → Claim → Push* on `main` prevents silent overwrites.
- **Git host access control matters:** Anyone with Git push access to the repository can write refs on the remote. Enabling `require_signed_board: true` ensures peers only ingest SSH-signed commits matching `eos/allowed_signers`, and `team kick` reminds you to revoke Git host permissions too.
- **Built-in anti-DoS and clock-skew bounds (`framework/eos_board.py`):**

| Guard Constant / Limit | Value | Purpose |
| :--- | :---: | :--- |
| `MAX_SYNC_BLOB_BYTES` | `2 MiB` | Caps synced board snapshot size |
| `MAX_MESSAGE_BYTES` | `2048 B` | Caps individual board message payload |
| `MAX_MESSAGES_PER_PEER` | `100` | Caps active messages retained per peer |
| `MAX_CLOCK_SKEW_SECONDS` | `300s` | Clamps future timestamps during presence merge |
| **Max reservation TTL** | `7200s` | Bounds path/card/epic reservation lifetimes |
| **Max reservations per user** | `20` | Prevents reservation exhaustion per peer |

### Pluggable `BoardTransport` (Sub-Second Real-Time Sync)

Teams needing millisecond cross-host sync (over Redis, NATS, or an internal HTTP relay) can implement a `BoardTransport` subclass (`on_presence_updated`, `on_message_posted`, `pull_remote`):

1. Configure `board.transport: "my_pkg.eos_transport:RedisBoardTransport"` in `eos/eos_repo_config.yaml`.
2. Because Git-tracked config can never authorize arbitrary Python imports, **every participant** must explicitly allowlist that exact `module:Class` string in their local gitignored `.eos-local/policy.json` (or `~/.eos/local_policy.json`, mode `0600`). Unallowlisted transports fail closed with `BoardPolicyError`:

```json
{
  "allowed_transports": [
    "my_pkg.eos_transport:RedisBoardTransport"
  ]
}
```

### Cross-User Rule and Naming Alignment (4-Layer Precedence)

When multiple contributors bring different personal IDE rules (`~/.cursor/`, `~/.claude/`, `~/.gemini/`), EOS prevents cross-user schema drift using a strict 4-layer precedence order:

1. **Local Host Safety:** A contributor's own zero-trust protections (`~/.eos/bin/eos`, `verify-repo --strict`, container sandbox, `DangerousCardError`, local SETI@home quotas) always win on their machine.
2. **EOS Mechanical Invariants:** `epic.py` and `validate --strict` reject incompatible card IDs (`CARD_ID_RE`), decision IDs (`D-YYYYMMDD-NN`), edited past decisions, or missing fields mechanically — a teammate's personal rule cannot corrupt the EOS graph.
3. **Shared Repo Contract:** Committed `eos/eos_repo_config.yaml`, `AGENTS.md`, `_eos/EPIC.md`, and `_eos/DECISIONS.md` define one team-wide epic/spec naming and workflow contract (defaulting to unique-keyed `EPIC_<EEE>_<XXX>` / `<EEE>_<NNN>_<XXX>_<NAME>.md` for new work).
4. **Personal User Rules:** Personal ergonomics apply only where they do not conflict with Layers 1–3; agents flag any clash immediately with a recommended resolution instead of silently diverging.

## Related Documentation

- [Security Model](../../SECURITY.md)
- [EOS User Guide](../USER_GUIDE.md)
- [EOS FAQ](../FAQ.md)
- [EOS Vocabulary](../VOCABULARY.md)
- [Verification Matrix](../VERIFICATION.md)
- [Cloud Workers & Sandboxes Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)
- [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)
- [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)
- [Community Swarm Portal Handbook](COMMUNITY_SWARM_PORTAL_HANDBOOK.md)
- [Rules & Conflict Linter Handbook](RULES_AND_CONFLICT_LINTER_HANDBOOK.md)

[↑ Back to Top](#table-of-contents)
