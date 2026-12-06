# EOS Assistant Knowledge Base

- **EOS Version:** `0.7.0`
- **Maintainer Rule:** Whenever any EOS feature, CLI command, Dashboard control, or coordination safeguard is added or changed, update this file and keep `EOS Version` synchronized with `framework/eos_version.py` and `CHANGELOG.md`.

## What EOS Is
**EOS (Epic Operating System)** is a Git-native, plain-Markdown execution, memory, and multi-agent coordination layer for AI coding agents (Antigravity, Claude Code, Codex, Grok Build / Cursor, Windsurf, and terminal CLIs). EOS keeps live state, work cards, append-only decisions, evidence hashes, and cross-session coordination in plain repository files (`_eos/`, gitignored `.eos-board/`, and gitignored `.eos-local/`).

## Where Everything Lives (File & Directory Map for Agents & Chat Assistants)
- **Project handoff:** `specs/EOS_HOME.md` (active epic, gate, next authorized action, holds).
- **Per-epic live state:** `<EPIC>/_eos/STATE.md`, `<EPIC>/_eos/EPIC.md`, `<EPIC>/_eos/DECISIONS.md` (append-only), `<EPIC>/_eos/OWNER_INBOX.md`, `<EPIC>/_eos/work/<CARD_ID>.md`, and `<EPIC>/_eos/generated/{DAG.md,LEDGER.md}`.
- **Live Cross-Session Board & Presence (gitignored, shared across all worktrees via primary checkout):**
  - `.eos-board/presence.json` — live active and recently released/completed agent sessions (`agent`, `role`, `tool`, `user`, `host`, `epic`, `card`, `last_card`, `owns_paths`, `status`, `last_seen`).
  - `.eos-board/messages.jsonl` — active cross-session message stream (up to 500 live messages; supports `sender_type`, `priority`, `needs_human`, `pause_epoch`, `requires_checkin`, `approval_state`, `directive`/`checkin`/`escalation` kinds).
  - `.eos-board/reservations.json` — TTL-backed atomic reservations (`epic:NNN`, `card:EPIC/ID`, `path:rel/path`).
  - `.eos-board/control.json` — Emergency Pause/Resume Metaswarm state (schema v2: `paused`, `pause_epoch`, `control_id`, `supersedes_control_id`, `paused_by`, `paused_by_role`, `paused_at`, `resumed_at`, `resume_message`, `last_owner_prompt_id`, `checkins`, `revoked_members`).
  - `.eos-board/cursors.json` — per-agent and human attention (`human:<uid or handle>`) read cursors keyed by immutable `uid`.
  - `.eos-board/queue_revs.json` — monotonic per-epic sequence numbers for deterministic `queue_rev` CAS.
  - `.eos-board/moderation.json`, `.eos-board/users.json`, `.eos-board/invites.json`, `.eos-board/verified_refs.json` — multi-user moderation queue, handle registry, SHA-256 `token_hash` invites, and verified signed-ref cache.
- **Local Sovereignty & Policy (gitignored `.eos-local/`, mode `0600`):**
  - `.eos-local/policy.json` (or `~/.eos/local_policy.json`) — local allowlist for custom `board.transport` / validate / render plugins and `ignore_remote_pause`.
  - `.eos-local/approvals.json` — canonical SHA-256 execution approvals for peer-authored cards (`epic.py trust approve`).
  - `.eos-local/owner_inbox.md` — local human directives in `multi_user` mode (merged via `load_effective_owner_inbox()`).
  - `.eos-local/identity.json` — local user identity (`uid`, `handle`, `display_name`, `role`).
  - `~/.eos/device_profile.json` & `.eos-local/device_profile.json` — stdlib local hardware capacity profile (`epic.py device detect | show`).
- **Archived Board History (non-destructive rolling archive — nothing is silently dropped):**
  - `.eos-board/archive/index.json` — top-level manifest of every archived board chunk (`id`, `epic`, `file`, `created_at`, `archived_by`, `reason`, `count`, `first_ts`, `last_ts`, `agents`, `preview`) plus `archive_watermark_ts`.
  - `.eos-board/archive/<epic_or_session>/board-NNN.jsonl` — immutable archived message logs grouped by epic/session folder.
- **Dashboard Chat Archive & Upgrade Manifest:**
  - `.eos-chat/sessions/index.json` & `.eos-chat/sessions/phase-NNN.jsonl` — rolling phased chat history (flock-protected via `.eos-chat/.chat.lock`).
  - `.eos-chat/settings.json` (per-repo) or `~/.eos/settings.json` (global) — Dashboard Assistant model/provider config (never stores raw API keys).
  - `eos/EOS_MANIFEST.json` — shipped file SHA-256 manifest for fork-safe `--upgrade` drift detection.
- **Operating rules & knowledge:** `eos/EOS_AGENT_RULES.md`, `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`, and `eos/EOS_ASSISTANT_KNOWLEDGE.md` (this file).

## Core Multi-Agent & Metaswarm Safeguards (`v0.5.4` – `v0.7.0`)
1. **Atomic Card Claiming, Precedence Gate & `claim_epoch` (`epic.py claim` / `release`):**
   - Uses POSIX `flock` + compare-and-swap writes on the primary checkout (`git rev-parse --git-common-dir`) so concurrent IDEs or worktrees cannot double-claim cards.
   - **Fail-closed claim precedence (`QueuePrecedenceError`, exit code `2`):** Refuses claiming out-of-order cards when unacked approved Owner Inbox directives apply, a higher-ranked locally eligible ready card exists under the unified `(priority, p0_bug_rank, card_sort_key)` comparator, or `--queue-rev` is stale (audited override: `--ack-precedence "<reason>"`).
   - **Chat-Prompt Conflict Rule:** Open-ended queue prompts pivot cleanly to the new top card after `inbox ack`; pinned-scope chat prompts conflicting with a Kanban reorder escalate (`--kind escalation --to @owner`) before claiming.
   - **Fail-closed `release` & `claim_epoch` fencing:** `release` refuses when a card is claimed by another agent (even if `--agent` is omitted); every `claim` increments monotonic `claim_epoch` so displaced/offline sessions fail closed with `StaleClaimEpochError`.
2. **Declared File Scopes (`--owns-paths` / `owns_paths:`), Cross-Epic Checks & `renumber`:**
   - Hard-refuses overlapping file, directory, or glob claims across the active epic and cross-epic active claims via unified `_paths_overlap()` (supporting mid-flight expansion via `epic.py claim <ID> --agent <self> --owns-paths <file>`).
   - `epic.py renumber <OLD_ID> <NEW_ID> --epic ...` cleanly resolves offline duplicate card IDs across `depends_on`, `related`, and `OWNER_INBOX.md`.
3. **Cross-Session Presence & Message Board (Metaswarms — `epic.py board`):**
   - Enables **Metaswarms**: multiple independent swarms or standalone sessions across Antigravity, Claude Code, Codex, Grok Build, and separate machines coordinating cleanly without clobbering each other.
   - **Strict non-interference:** Intra-swarm workers use their native IDE swarm board; only standalone sessions and swarm coordinators use `epic.py board`. Solo mode stays 100% quiet—except unacked `human_owner` / `human_collaborator` or `high` / `critical` messages, which always surface in a `📣 OWNER PRIORITY DIRECTIVES` banner.
   - **Typed Threaded Collaboration & Comments:** Supports `note`, `handoff`, `question`, `answer`, `proposal`, `debug`, `warning`, `request`, `reservation`, `directive`, `checkin`, and `escalation` with `--reply-to` / `--thread-id`, plus persistent card `## Comments` (`epic.py comment <ID> --by <agent> --message "..."`).
   - **Recently Completed Roster:** `--done` on `board post` (or a `handoff` after `release`) preserves `status: released` and `last_card` under **Recently Completed / Released**.
4. **Atomic TTL-Backed Reservations (`epic.py board reserve epic|card|path`, `unreserve`):**
   - Atomically reserves `EPIC_<NNN>`, `<STAGE>-<NN>` card IDs, or not-yet-created file/glob paths (capped at `7200s` TTL and `20` per user; non-leader wildcard-all `.` / `*` / `**` rejected). `unreserve` stays allowed during pause so agents can release locks cleanly.
5. **Emergency Pause / Interrupt, Check-Ins & `board watch` (`epic.py board pause|resume|watch`):**
   - Pausing writes `.eos-board/control.json` v2 (`paused: true`, `pause_epoch`), hard-blocks new `claim`, `board reserve`, and agent `new`/`bug`, and prints `⏸ PAUSE STILL ACTIVE (epoch N)` across `status`, `ready`, `brief`, `state`, `checkpoint`, and `board read`.
   - Human prompts posted while paused stamp `pause_epoch` + `requires_checkin: true` and **never** lift the pause; agents post `--kind checkin --reply-to <MSG-ID>` and wait via `stat()`-gated `epic.py board watch --agent <id> --timeout <sec>` (exit `0`=`RESUMED`, `10`=`OWNER_PROMPT_WHILE_PAUSED`, `11`=`STILL_PAUSED_TIMEOUT`).
6. **Crash/Zombie-Lock Recovery & Policy Auto-Reclaim (`epic.py reclaim`):**
   - Evaluates 4 liveness signals (presence `last_seen`, local transcript tail mtime, same-host `owner_pid`, dirty working tree) to inspect stalls (`--check-stalls`), run policy-driven sweeps (`--sweep`, configurable `reclaim:` in `eos_repo_config.yaml` with `idle_timeout_minutes`, `blocking_timeout_minutes`, `max_blocking_claim_minutes`, `local_dirty_action: block|todo`), automatically boost reclaimed blocking cards to top-of-queue priority, or execute Leader `--force` release.
7. **Security Hardening, Local Sovereignty & Device Capacity (`EPIC_002_SEC`):**
   - **Allowlists & Path Containment:** Custom `board.transport` and validate/render plugins must be explicitly allowlisted in `.eos-local/policy.json` (`0600`); strict `is_relative_to(repo_root)` checks guard doc/worktree/watchlist/seed paths; Dashboard enforces zero-CDN CSP, loopback `Host` checks, `safeUrl()` link stripping, and `CSafeLoader` YAML parsing (`yaml_safe_load()`).
   - **Zero-Nested-Lock & Lock-Free Sync:** `epic_lock` always releases before `board_lock`; `git fetch`/`push` run outside `board_lock` with `2 MiB` blob / `2048 B` message / `100` active msgs-per-peer DoS bounds and `300s` clock-skew clamp; corrupt `control.json` fails closed (`paused: True`).
   - **Prompt-Injection Fencing & Canonical Card Consent:** Peer messages, cards, comments, and chat history are sanitized and wrapped in `<untrusted_*>` fences (`trust_tier`: `local_self` | `verified_peer` | `unverified_peer`) with `security.protected_paths` alerts. In `team.mode: multi_user`, `claim` requires a local canonical SHA-256 approval in `.eos-local/approvals.json` (`epic.py trust approve <ID> --epic ...` or `--accept-remote-card`), ignoring Kanban priority/hold/History edits.
   - **Stdlib Device Profiler (`epic.py device detect|show`):** Checks CPU, RAM, disk, GPU, and optional Docker into `~/.eos/device_profile.json`; `ready --fit-local` filters oversized cards and `claim` enforces card `resources:` unless `--override-capacity`.
8. **Multi-User Governance, Signed Refs & Serverless Invites (`team:` + `epic.py team`):**
   - Optional `team:` config (`solo` | `multi_user`, `leader`, `messaging_policy: all_authorized|moderated|leader_only`, `require_signed_board`, `allowed_signers_file`, `members`) with unique handle enforcement and `uid`-keyed cursors/approvals.
   - **Moderation & Directive Conflicts:** Non-leader messages in `moderated` mode queue in `.eos-board/moderation.json` (`epic.py board moderation|approve|reject`); Owner Inbox entries carry `Approval:` and `Scope:` with Leader `epic.py inbox approve|resolve` for `pending_moderation` and `conflict_held` pairs.
   - **Sibling Signed Git Refs & Causal Control Lattice:** `multi_user` syncs each user via `refs/eos/users/<handle>` and Leader state via `refs/eos/control` (preserving solo `refs/eos/board`), verifies SSH commit signatures (`verified_refs.json` cache), and resolves control state via a causal lattice where concurrent Pause beats Resume.
   - **Serverless 10-Min Invites & Kick (`epic.py team invite|invites|join|accept-join|kick`):** Leader issues single-use `eos-invite://v1/...` links storing only SHA-256 `token_hash` in `refs/eos/control`; `team kick` revokes the member, strips `eos/allowed_signers`, and auto-reclaims their locks/reservations.
9. **Board Archives, Search & Fork-Safe Upgrades:**
   - `epic.py board archives`, `board read --offset N --archive board-NNN`, `board search "<query>"`, and `board archive --confirm` (blocked while paused or unread escalations/moderation exist unless `--force`, persisting `archive_watermark_ts` so sync never resurrects archived messages).
   - `eos/EOS_MANIFEST.json` protects local forks during `scripts/install.py --upgrade` (refusing if shipped files were modified or cards are `in_progress` unless `--force`); `epic.py upgrade-check` is strictly opt-in (`updates.check_enabled: false` default).
10. **Formal Verification & Engineering Guardrails (`EPIC_005_FVR` — EOS Source Repo):**
   - Installed consumer `eos/` copies stay strictly zero-dependency (`Python 3.10+` stdlib + `PyYAML`), while the EOS source repo verifies concurrency, RBAC, and hygiene via `.github/workflows/formal.yml`:
     - `python3 scripts/check_eos_invariants.py` — `<1s` static AST & hygiene ratchets (zero-dep imports, dangerous APIs, zero nested `epic_lock`+`board_lock`, zero CDN/XSS assets, Unicode tags, rule isolation, public secret/path hygiene, TLA+/Lean sync).
     - `python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto` — TLA+ / TLC checks (`EOSClaimReorder.tla` `11,448` states PASS / `_Buggy` `78` states; `EOSControlSync.tla` `2,922,408` states PASS / `_Buggy` `1,941` states).
     - `python3 scripts/export_eos_tables_to_lean.py --check` — auto-exports live Python governance (`45`-arm `evaluateMessaging`, RBAC) & causal control/lifecycle matrices to zero-`sorry` Lean 4 `decide` proofs (`formal/lean/`).
     - `python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json` (6-process Metaswarm race, `623` ops, `0` violations) and `--scale-bench --json` (50 epics / 1,500 cards, `claim p95 19.6ms`, `warm snapshot p95 25.8ms`, `board poll p95 0.36ms`, `archive search p95 4.9ms`).
   - Documentation & onboarding parity is maintained across `README.md` (clickable TOC + `[↑ Back to Top](#table-of-contents)` + Formal Verification guide) and `QUICKSTART.md` (`--with-starter`, writable Dashboard, `claim`/`release`/`comment`, Metaswarm `board post`/`pause`/`resume`, `validate --strict`), enforced by `tests/test_readme_and_quickstart.py`.

## EOS Dashboard Features (`epic.py site serve --writable`)
- **Tabs:** Overview, Kanban (single-lock sparse drag-to-prioritize + hover-reveal quick actions), Epics & Specs, Dependency Graph (DAG), Knowledge Graph, Decisions & Audit, **Chronology** (`#tab-chronology`, normalized `ET`→`UTC` timeline with filters & JSON/Markdown export), and **Board & Presence**.
- **Human Attention Inbox & Governance UI:** Asymmetric 2-column Board workspace with a priority **Human Attention** rail (`@owner`/`@leader`/`@humans`/`@<handle>`, escalations, pause check-ins, cross-tab unread amber dot), **Moderation Queue**, and **Identity & Governance** modal (`@<handle> ★ Leader`, Invite/Kick, Messaging & Auto-Reclaim policies, 1-click Reclaim, Device Capacity).
- **Universal Card Actions & Export:** Every card offers **Edit Card** (unclaimed, bi-directional `_eos/work/<ID>.md`), **`💬 Message @<agent>`** (claimed), **`💬 Discuss on Board`**, and persistent **`## Comments`**. Every tab includes zero-CDN **Copy Screenshot (PNG)** / **Download SVG** and an **`Export ▾`** menu (`Tab JSON`, `Tab Markdown`, `Full Snapshot JSON`).
- **Live Scaling & Assistant Chat:** Perf-3 `(mtime_ns, size, ino)` caching, `ETag`/`304`, `gzip`, `lite` live payloads, decoupled `board_hash` auto-refresh, and `$0` local or BYO-LLM Assistant chat over live/archived board and `.eos-chat/` history.
