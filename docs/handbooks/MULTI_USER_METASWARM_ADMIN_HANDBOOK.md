# Multi-User Metaswarm Admin Handbook: Cross-Device Sync & Team Governance

Scale SwarmCNS™ beyond a single computer—either across your own second laptop and cloud nodes (`solo` mode) or across a full multi-user team (`multi_user` mode) with expiring invites, supply-chain verification, joiner sandboxing, moderation, and crash recovery. This guide is for multi-device solo developers, repository Team Leaders, and contributing teammates.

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

SwarmCNS **Multi-User Metaswarm Administration** is the coordination and governance layer that lets AI agent teams operate across multiple machines or multiple human contributors on one Git repository without any central coordination server.

SwarmCNS separates **single-owner multi-device sync** (**Track A**) from **multi-user team governance** (**Track B**) so solo users get zero security ceremony across their own machines while multi-human teams get full zero-trust protection.

### What Problem It Solves

Local OS file locks only protect one workstation at a time. When you move work onto a second laptop, spin up a cloud worker, or invite teammates to collaborate on the same repository, two new risks appear immediately:

- **Cross-machine collisions without cluttering `main`:** Polling and presence heartbeats should never pollute your repository's main commit history, yet agents on separate hosts still need to see who claimed which card.
- **Supply-chain, prompt-injection, and host-execution risks:** In a multi-user repository, a remote peer's push or board message is untrusted external input until verified. Without hard boundaries, a peer card could target IDE configs or run dangerous shell commands on a collaborator's machine.

SwarmCNS solves both problems using hidden Git sibling refs for serverless sync, read-only out-of-repo verification for joiners, canonical SHA-256 human card consent, mandatory container sandboxes for joiners, and a causal global pause lattice.

### Who It Is For

- **Multi-device solo developers** syncing work between a primary workstation, a travel laptop, and an elastic cloud worker node.
- **Repository owners and Team Leaders** setting up multi-user team governance, expiring invites, moderation queues, and emergency pause controls.
- **Contributing teammates and external collaborators** joining a shared repository safely inside an isolated sandbox with explicit local hardware and spend caps.

### Key Mental Model & Core Terms

Think of SwarmCNS multi-host coordination as **two tracks built on plain Git objects**:

- **Metaswarm:** Multiple independent AI coding sessions, IDEs, or machines collaborating on the same SwarmCNS repository and epic.
- **Hidden Git Sibling Refs:** Orphan Git references outside `main` (such as `refs/eos/board`, `refs/eos/users/<handle>`, and `refs/eos/control`) used as a zero-server sync bus without cluttering your branch history.
- **Global Trusted CLI:** A read-only installation of SwarmCNS (`~/.eos/bin/eos`) in your home directory that verifies an external repository before any repo-local script can execute.
- **Canonical Card Consent:** A local SHA-256 approval recorded by a human before claiming a peer-authored card, ensuring remote edits cannot silently expand execution scope.
- **SETI@home Quotas:** Contributor-controlled daily card, concurrency, token, and dollar limits stored locally so no shared Metaswarm can exhaust your machine or budget.

| Dimension | Track A: Same Owner, 2+ Devices | Track B: Multi-User Team Metaswarm |
| :--- | :--- | :--- |
| **`team.mode`** | `solo` *(default)* | `multi_user` |
| **Invites needed?** | **No** | **Yes** (`team invite` → `team join` → `team accept-join`) |
| **Hidden Git refs used** | `refs/eos/board` *(or per-user refs if `board.layout: per_user_refs`)* | `refs/eos/users/<handle>` (per member) + `refs/eos/control` (Leader) |
| **Joiner sandbox & consent** | Zero friction (all machines are yours) | Mandatory joiner OCI sandbox, canonical SHA-256 `trust approve`, and `DangerousCardError` |
| **Messaging & inbox rules** | Direct | `all_authorized`, `moderated`, or `leader_only` plus `conflict_held` arbitration |

### Do You Strictly Need Invites If Everyone Already Has GitHub Access?

**No — invites are optional for basic async Git workflows, but strongly recommended for concurrent multi-user Metaswarms.** Two teammates with Git push/pull access can run SwarmCNS in default `solo` mode and still share `_eos/work/` card state whenever they push and pull `main`.

However, enabling `team.mode: multi_user` with `team invite` → `team join` unlocks six team-safety guarantees that `solo` mode does not provide:

- **Per-user identities & Team Roster:** Address teammates directly (`Message @<handle>`) with unambiguous attribution.
- **Isolated SSH-signed shards:** Each member writes only to their own `refs/eos/users/<handle>` ref rather than overwriting a shared ref.
- **Leader Pause/Resume (`refs/eos/control`):** Halt all claims globally during hotfixes or security reviews.
- **Moderation & revocation (`team kick`):** Moderate peer messages/directives and revoke departed or compromised contributors atomically.
- **Supply-chain & sandbox protection:** Automatic `verify-repo` integrity checks, mandatory joiner OCI sandboxes, and rolling 24-hour SETI@home quotas.
- **Prompt-injection fencing:** Peer-authored content is sanitized and wrapped in `<untrusted_peer_content>` delimiters automatically.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Team | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Solo Developer (Laptop + Cloud Worker)** | Moves between a laptop and a cloud GPU node | Uses Track A (`board sync`) to exchange presence, reservations, and messages over hidden Git refs without touching `main` |
| **Repository Team Leader** | Onboards a new teammate onto a shared Metaswarm | Issues a 10-minute serverless invite URI, verifies their SSH public key, and keeps `moderated` messaging enabled |
| **Contributing Teammate (Joiner)** | Joins an external team repo for the first time | Verifies the checkout out-of-repo with `~/.eos/bin/eos`, runs inside a mandatory OCI sandbox, and caps daily card/token donations |
| **Distributed Engineering Team** | A contributor closes their laptop mid-card | Runs 4-signal `reclaim` to free stalled work safely while `StaleClaimEpochError` blocks stale writes when the laptop reconnects |
| **Team Lead During Hotfix or Incident** | Needs all parallel agents to stop claiming new cards | Broadcasts a global pause over `refs/eos/control` so every node halts new claims deterministically |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Follow how a Team Leader (**Alice**) and a new contributor (**Bob**) run a safe multi-user Metaswarm on `my-project`:

1. **Leader configures governance:** Alice enables `team.mode: multi_user` with `messaging_policy: moderated` in `eos/cns_repo_config.yaml`, registers her SSH signing key in `eos/allowed_signers`, checks her monotonic policy via `orchestrator policy --json`, and pushes to `main`.
2. **Serverless 10-minute invite:** Alice generates a single-use `eos-invite://v1/...` URI for Bob and pushes its SHA-256 `token_hash` to `refs/eos/control` via `board sync --push-only`. No plaintext invite secret ever lands in Git.
3. **Out-of-repo verification & sandboxed join:** Bob clones the repo with Git hooks disabled, runs `~/.eos/bin/eos verify-repo --strict` using his Global Trusted CLI, pulls `refs/eos/control`, and redeems the invite (`team join`) with his SSH public key. SwarmCNS automatically locks Bob's local policy to require an OCI sandbox and caps him at 1 concurrent agent and 5 cards per day.
4. **Acceptance & canonical card consent:** Alice pulls Bob's join request, runs `team accept-join` (which adds Bob's key to `eos/allowed_signers`), and pushes. When Bob picks up peer card `S1-03`, SwarmCNS halts with `ConsentRequiredError` until Bob inspects the card and approves its canonical SHA-256 hash (`trust approve S1-03`).
5. **Moderation, pause & offline reclaim:** Bob posts a status update on the board; it lands in Alice's Dashboard **Board & Swarms** Moderation Queue for approval. Later, when Bob's laptop goes offline mid-card on `S1-04`, Alice checks 4-signal liveness (`reclaim --check-stalls`), reclaims `S1-04` cleanly, and knows that when Bob reconnects, his stale session cannot overwrite the reassigned card.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Sync Your Own Devices (Track A — Solo Mode)

If every machine belongs to you, skip invites and team config entirely. Use `board sync` to synchronize board presence, messages, and reservations across your devices via hidden orphan Git refs:

```sh
# Fetch remote board state, merge locally, and push your updated snapshot
python3 eos/epic.py board sync

# Pull-only (inspect peer claims/messages before acting) or push-only
python3 eos/epic.py board sync --pull-only
python3 eos/epic.py board sync --push-only

# Sync against a custom remote or orphan ref
python3 eos/epic.py board sync --remote origin --ref refs/eos/board --json
```

For actual card status changes in `_eos/work/<ID>.md`, always follow **Pull → Claim → Push** on `main` before coding on a card branch so Git's non-fast-forward check catches simultaneous offline claims.

### Step 2: Configure Team Governance as Team Leader (Track B)

SwarmCNS has **no** separate `eos team init` subcommand. Enable multi-user governance directly in `eos/cns_repo_config.yaml` (and manage ongoing policies in the Dashboard **Identity & Team Governance** modal):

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

Configure Git SSH signing locally (`gpg.format = ssh`, `user.signingkey = ~/.ssh/id_ed25519.pub`) and add the Leader's principal line to `eos/allowed_signers`:

```text
alice ssh-ed25519 AAAA... alice@example.com
```

Inspect resolved orchestrator policy, validate strictly, and commit to `main`:

```sh
# 1. Inspect resolved monotonic Master -> Parent -> Project policy
python3 eos/epic.py orchestrator policy --json

# 2. Validate active epic and commit governance config to main
python3 eos/epic.py validate --strict --epic specs/<ACTIVE_EPIC>
git add eos/cns_repo_config.yaml eos/allowed_signers
git commit -m "Enable multi-user SwarmCNS Metaswarm governance"
git push origin main
```

### Step 3: Issue, Redeem, and Accept Serverless 10-Minute Invites

#### Leader: Issue an Invite and Push `refs/eos/control`

```sh
# Issue a 10-minute invite (600s default; valid range 60..86400s)
python3 eos/epic.py team invite --github bob-dev --role member --handle bob --ttl 600

# Push the token_hash to refs/eos/control so the joiner can fetch and redeem it
python3 eos/epic.py board sync --push-only

# List active or all invites anytime
python3 eos/epic.py team invites
python3 eos/epic.py team invites --all
```

Send the printed `eos-invite://v1/...` notice (which includes provenance warnings and the official SwarmCNS URL `https://github.com/swarmcns/swarmcns`) to the invitee over a private channel.

#### Joiner: Verify Out-of-Repo First, Then Redeem the Invite

Never execute `<external-repo>/eos/epic.py` from an untrusted checkout. Install the read-only out-of-repo **Global Trusted CLI** once from the official upstream repo:

```sh
# Install the out-of-repo Global Trusted CLI once
python3 /path/to/official-eos/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules
```

Then clone with Git hooks disabled, run strict supply-chain verification, fetch `refs/eos/control`, and redeem the invite:

```sh
# 1. Clone without executing repo hooks
git clone -c core.hooksPath=/dev/null <repo-url> target-repo

# 2. Verify CNS_MANIFEST.json, .git/config, IDE tasks, DevContainer, MCP configs, and Unicode tags
~/.eos/bin/eos verify-repo --strict --repo target-repo

# 3. Fetch refs/eos/control so the invite hash is present locally
~/.eos/bin/eos board sync --pull-only --repo target-repo

# 4. Redeem the 10-minute invite (enables require_sandbox: true + conservative joiner caps)
~/.eos/bin/eos team join "eos-invite://v1/..." --ssh-pub ~/.ssh/id_ed25519.pub --repo target-repo

# 5. Push your join_requested record on refs/eos/users/<handle>
~/.eos/bin/eos board sync --push-only --repo target-repo
```

*(Only a human who inspects and fully trusts a repository on bare metal may opt out of sandboxing from a local terminal; agents must never pass bare-metal opt-out flags.)*

```sh
# Human-only bare-metal sandbox opt-out (never run autonomously by an agent)
~/.eos/bin/eos trust allow-unsandboxed --ack-host-risk --repo target-repo
```

#### Leader: Accept the Redeemed Join Request

```sh
# Pull the joiner's refs/eos/users/<handle> shard, accept the invite, and sync refs/eos/control
python3 eos/epic.py board sync --pull-only
python3 eos/epic.py team accept-join INV-20261206-120000-a1b2c3
python3 eos/epic.py board sync
```

Remember to also add the member to `team.members` in `eos/cns_repo_config.yaml` and commit `eos/allowed_signers` + `eos/cns_repo_config.yaml` to `main` for tracked membership and SSH signing verification.

### Step 4: Approve Peer Cards, Track Quotas, Moderate, and Pause

```sh
# Review a peer card and approve its current canonical SHA-256 hash
~/.eos/bin/eos --repo target-repo trust approve S1-03 --epic specs/EPIC_001_APP

# Inspect repo trust status, policy, sandbox detection, and approved card count
~/.eos/bin/eos trust status --repo target-repo

# Human-only explicit override after reviewing protected paths and payload content
~/.eos/bin/eos --repo target-repo trust approve S1-03 --epic specs/EPIC_001_APP \
  --allow-protected-paths --allow-high-risk
```

Inspect or record rolling 24-hour local SETI@home usage:

```sh
# Inspect rolling 24h usage, record spend, or reset the local ledger
~/.eos/bin/eos usage show --repo target-repo
~/.eos/bin/eos usage record --tokens 12000 --cost-usd 0.08 --card S1-03 --repo target-repo
~/.eos/bin/eos usage reset --repo target-repo
```

Moderate board messages, arbitrate Owner Inbox conflicts, and trigger a global pause as Team Leader:

```sh
# List pending (or --all) moderated messages
python3 eos/epic.py board moderation
python3 eos/epic.py board moderation --all

# Approve or reject a moderated message
python3 eos/epic.py board approve MSG-20261206-120500-ab12cd
python3 eos/epic.py board reject MSG-20261206-120501-ef34ab --reason "Off-topic broadcast"

# Publish moderation receipts on refs/eos/control
python3 eos/epic.py board sync

# Approve a pending lower-rank Owner Inbox directive
python3 eos/epic.py inbox approve OI-20261206-121000-001 --epic specs/EPIC_001_APP

# Arbitrate conflicting equal-rank directives by choosing a winner
python3 eos/epic.py inbox resolve --epic specs/EPIC_001_APP \
  --winner OI-20261206-121000-001 --supersedes OI-20261206-121005-002 \
  --note "Use strict schema validation first"

# Pause all new claims globally and push control state
python3 eos/epic.py board pause --message "Stop all claims: hotfix landing on main"
python3 eos/epic.py board sync
```

### Step 5: Reclaim Stalled Cards, Revoke Members, and Transfer Leadership

```sh
# Check 4-signal stall status across active cards
python3 eos/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP

# Reclaim a specific offline/stalled card (returns remote_offline to todo by default)
python3 eos/epic.py reclaim S1-04 --by alice --reason "Teammate laptop offline > 60m" --epic specs/EPIC_001_APP

# Sweep all stalled cards under cns_repo_config.yaml `reclaim:` thresholds
python3 eos/epic.py reclaim --sweep --epic specs/EPIC_001_APP

# Revoke member access and sync the revocation control record
python3 eos/epic.py team kick bob --by alice --reason "Contract ended"
python3 eos/epic.py board sync
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### What `board sync` Does Under the Hood

- **Zero `main` clutter:** Uses Git plumbing (`git fetch`, `git commit-tree`, `git push`) on orphan refs (`refs/eos/board` in `solo` mode), leaving your `main` branch commit graph untouched.
- **Lock-free network I/O:** Network `git fetch` and `git push` execute **strictly outside** `board_lock` (`GIT_TERMINAL_PROMPT=0`, `30`-second timeout).
- **Deterministic merge:** Presence uses last-write-wins by `last_seen` (with `300s` clock-skew clamping); messages merge by set-union on message `id` while honoring `archive_watermark_ts` so archived messages never resurrect; reservations merge cleanly and surface offline duplicates in `reservation_conflicts`.
- **Card-level distributed lock on `main` (*Pull → Claim → Push*):** For actual card status changes in `_eos/work/<ID>.md`, pull `main`, claim your card, and push that single-file claim commit before coding on a card branch so Git's non-fast-forward check catches simultaneous offline claims.

### Team Roles, Authority Ranks & SSH Commit Signing

Every participant holds one of four ranked roles enforced by `MESSAGING_POLICY_MATRIX` and SwarmCNS governance checks:

| Role | Rank | Capabilities |
| :--- | :---: | :--- |
| **`leader`** | `3` | Full governance: issue/accept invites (`team invite`, `team accept-join`), revoke members (`team kick`), moderate messages/inbox (`board approve`/`reject`, `inbox approve`/`resolve`), resume pauses (`board resume`), `--force` reclaim, and edit `eos/cns_repo_config.yaml`. |
| **`member`** | `2` | Claim and release cards, post board messages (subject to `messaging_policy`), sync own `refs/eos/users/<handle>`, and propose directives. |
| **`contributor`** | `1` | Same board and card participation as `member`, with lower directive authority rank during Owner Inbox arbitration. |
| **`observer`** | `0` | Read-only participation; `MESSAGING_POLICY_MATRIX` denies board posts across all messaging policies. |

When `team.require_signed_board: true` is set — or whenever `eos/allowed_signers` exists and Git SSH signing is configured — `board sync` signs commits with `git commit-tree -S` and verifies incoming peer commits via `git -c gpg.ssh.allowedSignersFile=... verify-commit --raw`:

- When joiners redeem an invite with `--ssh-pub`, `team accept-join` marks the invite `accepted` (single-use), registers the member in `.eos-board/users.json` with collision checks, appends their principal key line to `eos/allowed_signers`, and resets `.eos-board/verified_refs.json`.
- Unsigned or mismatched-principal commits are **quarantined** rather than ingested.

### Outer-Loop Orchestrator Policy Ceilings

In `multi_user` mode, the **Metaswarm Master Orchestrator** (`orchestrator.enabled`) defaults to **`true`** with conservative defaults (`leader_type: human`, `escalation_target: human`, `max_escalation_depth: 3`). Every participant's local `~/.eos/master_policy.yaml` monotonically caps project policy so no repo config can widen authority or delegate Root Human Escapes (`team kick`, `team leave`, `accept-application`, `decline-application`, `trust revoke`, `allow-unsandboxed`).

To disable outer-loop orchestrator ticks with a single switch, add `orchestrator: {enabled: false}` to `eos/cns_repo_config.yaml` (see the [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

### Joiner Provisioning & Local Execution Sovereignty Gates

In `team.mode: multi_user`, no remote peer push or board message can silently execute code on your machine. `team join` automatically enforces:

- **Strict verification gate:** Runs `verify_repo_security()` and aborts on critical findings (`TamperedRepoError`, exit code `3`).
- **Private local identity (`0600`):** Writes `.eos-local/identity.json` with `uid`, `handle`, `role`, `github_username`, and `invite_id`.
- **Mandatory sandbox policy (`0600`):** Writes `.eos-local/policy.json` with `joined_multi_user: true`, `require_sandbox: true`, `allow_unsandboxed: false`, and `block_high_risk_cards: true`.
- **Conservative hardware & quota caps (`0600`):** Writes `.eos-local/device_profile.json` defaulting to `max_tier: standard`, GPU and Docker disabled, `max_concurrent_agents: 1`, `max_subagents_per_card: 2`, and `max_cards_per_day: 5`.

Three independent local gates protect your host, credentials, and LLM budget:

1. **Canonical SHA-256 Card Consent (`ConsentRequiredError`):** Every peer-authored card is hashed across its execution-relevant fields (`id`, `title`, `stage`, `owns_paths`, `spec`, `decisions`, `depends_on`, `resources`, and body excluding `## History`). Before you can claim a peer card, a human inspects it and records approval in gitignored `.eos-local/approvals.json` (`0600`). If a peer later modifies the card's scope or `owns_paths`, the SHA-256 hash changes and `claim` fails closed again until re-approved. *(Note: `claim --accept-remote-card` is disabled for `joined_multi_user` collaborators and disabled across all MCP profiles; only `team.leader` may use it interactively on non-dangerous cards.)*
2. **Protected-Path & High-Risk Payload Block (`DangerousCardError`):** `claim` and `trust approve` automatically block peer cards that target sensitive files or contain dangerous shell/exfiltration patterns (overridable only by an interactive human in a local terminal with `--allow-protected-paths --allow-high-risk`):

| Protection Category | Paths / Patterns Blocked by Default |
| :--- | :--- |
| **SwarmCNS & Git Internals** | `eos/**`, `.eos-local/**`, `.eos-board/**`, `.git/**`, `.github/**`, `.gitmodules`, `.gitattributes` |
| **Agent Rules & IDE Configs** | `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.windsurfrules`, `.clinerules`, `.cursor/**`, `.vscode/**`, `.gemini/**`, `.claude/**`, `.codex/**` |
| **Containers, MCP & Secrets** | `.devcontainer/**`, `.devcontainer.json`, `.mcp.json`, `.env`, `.env.*`, plus custom `security.protected_paths` |
| **High-Risk Shell / Exfil Patterns** | `curl|sh`, `~/.ssh`, `~/.aws`, `.env`, `base64 -d`, `/dev/tcp`, `nc -e`, and rule-override phrases |

3. **Mandatory Joiner Sandbox (`SandboxRequiredError`) & SETI@home Quotas (`QuotaExceededError`):** Joiners must work inside a verified OCI container (`eos sandbox shell` or `eos sandbox run`) or `.eos-local/devcontainer/` (see [Cloud Workers & Sandboxes Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)). Joiners and contributors cap local resource donations in `.eos-local/device_profile.json` (or via Dashboard **Identity & Team Governance** → **Save Capacity & Quota Limits**) and track rolling 24-hour usage in `.eos-local/usage_ledger.json` (`0600`):

| Quota Key | Joiner Default | Meaning |
| :--- | :---: | :--- |
| `max_concurrent_agents` | `1` | Max simultaneous active local claims on this repo |
| `max_subagents_per_card` | `2` | Exported as `CNS_MAX_SUBAGENTS` inside sandboxes |
| `max_cards_per_day` | `5` | Max `claim` events allowed in a rolling 24-hour window |
| `max_daily_tokens` | `null` *(unlimited)* | Max tokens logged in a rolling 24-hour window |
| `max_daily_cost_usd` | `null` *(unlimited)* | Max USD cost logged in a rolling 24-hour window |

### Peer Message Firewall, Moderation Queue & Causal Control Lattice

- **Deterministic sanitizer:** Every non-`local_self` board message and peer card passes through a deterministic sanitizer before your agents or Dashboard see it. SwarmCNS strips ANSI/VT100 escapes, C0/C1 control characters, bidi overrides, and `U+E0000..U+E007F` Unicode tags, stamps `peer_cannot_authorize_execution: true`, and wraps the text in `<untrusted_peer_content>` delimiters.
- **Moderation queue:** When `team.messaging_policy` is `moderated` (or `leader_only` for targeted non-broadcast posts), non-leader messages enter `.eos-board/moderation.json` (`pending_moderation`). The Team Leader reviews them in the Dashboard **Board & Swarms** tab (**Moderation Queue**, paired with opt-in **`🔔 Alerts`** desktop notifications) or via the CLI.
- **Owner Inbox arbitration:** Lower-rank directives in `multi_user` mode land in `pending_moderation` until approved by the Team Leader. When two equal-rank peers issue conflicting scoped directives (`conflict_held`), `claim` blocks affected cards until the Leader picks a winner (`inbox resolve`).
- **Causal control lattice:** When the Team Leader (or solo owner) pauses the Metaswarm, the pause signal propagates via `refs/eos/control` (`.eos-board/control.json` schema v2 carrying `pause_epoch`, `control_id`, `supersedes_control_id`, `authority_rank`, and `paused`). Concurrent control merges obey a formally verified **causal control lattice** (`CnsControlSync.tla`, `2.9M+` states): **Pause always beats concurrent Resume**, and corrupt `control.json` files fail closed (`paused: true`) with quarantine. Only the **Team Leader** can lift a global pause (`board resume`), unless a local participant sets `"ignore_remote_pause": true` in their own `.eos-local/policy.json` (which affects only local claims and never overrides `refs/eos/control`).

### Reclaim Liveness Signals, Atomic Member Revocation & Leadership Transfer

- **4-signal liveness & reclaim:** SwarmCNS inspects claim age, board presence `last_seen`, local transcript mtime, and OS `owner_pid` + dirty tree check. In `multi_user` mode, only `team.leader` can pass `--force` to reclaim a card whose holder appears healthy. Reclaimed blocking cards automatically move to top-of-queue priority when `reclaim.boost_blocking_priority` is `true` (default). Reclaim increments `claim_epoch`; when an offline laptop later reconnects, any stale write fails closed with `StaleClaimEpochError`.
- **Atomic `team kick`:** Verified across `CommunityMembershipMatrix.lean` (`288` states) and `CnsCommunityApplicationFlow.tla` (`401` states), `team kick` atomically:
  1. **Records revocation:** Adds the member to `control.revoked_members` (bumping `pause_epoch` and `control_id`) so peers immediately stop ingesting `refs/eos/users/<handle>`.
  2. **Invalidates invites:** Marks any open invites for the member as `revoked`.
  3. **Strips SSH keys:** Removes the member's keys from `eos/allowed_signers` and clears `.eos-board/verified_refs.json`.
  4. **Cleans active locks & prompts GitHub check:** Drops active reservations, marks the member `offline`, reclaims active claimed cards, and prints your GitHub repository Access Settings URL so you remember to revoke Git push access on GitHub as well. *(Remember to commit and push updated `eos/allowed_signers` and remove the user from `team.members` in `eos/cns_repo_config.yaml`.)*
- **Transferring leadership:** The current `team.leader` can transfer leadership from the Dashboard **Identity & Team Governance** modal (which invokes `update_team_governance(transfer_leader_to=...)` to atomically update `team.leader` and member roles in `eos/cns_repo_config.yaml`), or by editing `team.leader` and `team.members` directly, committing to `main`, and running `board sync`.

### Honest Async Consistency Boundaries & Anti-DoS Bounds

- **Git-ref sync is asynchronous / eventual:** `refs/eos/users/<handle>` and `refs/eos/control` do not provide real-time distributed locks across disconnected machines. Two offline teammates can claim the same card locally before syncing; `board sync` surfaces `reservation_conflicts` deterministically, and *Pull → Claim → Push* on `main` prevents silent overwrites.
- **Git host access control matters:** Anyone with Git push access to the repository can write refs on the remote. Enabling `require_signed_board: true` ensures peers only ingest SSH-signed commits matching `eos/allowed_signers`, and `team kick` reminds you to revoke Git host permissions too.
- **Built-in anti-DoS and clock-skew bounds (`framework/cns_board.py`):**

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

1. Configure `board.transport: "my_pkg.cns_transport:RedisBoardTransport"` in `eos/cns_repo_config.yaml`.
2. Because Git-tracked config can never authorize arbitrary Python imports, **every participant** must explicitly allowlist that exact `module:Class` string in their local gitignored `.eos-local/policy.json` (or `~/.eos/local_policy.json`, mode `0600`). Unallowlisted transports fail closed with `BoardPolicyError`:

```json
{
  "allowed_transports": [
    "my_pkg.cns_transport:RedisBoardTransport"
  ]
}
```

### Cross-User Rule and Naming Alignment (4-Layer Precedence)

When multiple contributors bring different personal IDE rules (`~/.cursor/`, `~/.claude/`, `~/.gemini/`), SwarmCNS prevents cross-user schema drift using a strict 4-layer precedence order:

1. **Local Host Safety:** A contributor's own zero-trust protections (`~/.eos/bin/eos`, `verify-repo --strict`, container sandbox, `DangerousCardError`, local SETI@home quotas) always win on their machine.
2. **SwarmCNS Mechanical Invariants:** `epic.py` and `validate --strict` reject incompatible card IDs (`CARD_ID_RE`), decision IDs (`D-YYYYMMDD-NN`), edited past decisions, or missing fields mechanically — a teammate's personal rule cannot corrupt the SwarmCNS graph.
3. **Shared Repo Contract:** Committed `eos/cns_repo_config.yaml`, `AGENTS.md`, `_eos/EPIC.md`, and `_eos/DECISIONS.md` define one team-wide epic/spec naming and workflow contract (defaulting to unique-keyed `EPIC_<EEE>_<XXX>` / `<EEE>_<NNN>_<XXX>_<NAME>.md` for new work).
4. **Personal User Rules:** Personal ergonomics apply only where they do not conflict with Layers 1–3; agents flag any clash immediately with a recommended resolution instead of silently diverging.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- [Security Model](../../SECURITY.md)
- [SwarmCNS User Guide](../USER_GUIDE.md)
- [SwarmCNS FAQ](../FAQ.md)
- [SwarmCNS Vocabulary](../VOCABULARY.md)
- [Verification Matrix](../VERIFICATION.md)
- [Cloud Workers & Sandboxes Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)
- [Local Metaswarm Handbook](LOCAL_METASWARM_HANDBOOK.md)
- [Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)
- [Community Swarm Portal Handbook](COMMUNITY_SWARM_PORTAL_HANDBOOK.md)
- [Rules & Conflict Linter Handbook](RULES_AND_CONFLICT_LINTER_HANDBOOK.md)

[↑ Back to Top](#table-of-contents)
