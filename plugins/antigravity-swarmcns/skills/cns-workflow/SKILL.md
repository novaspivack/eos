---
name: cns-workflow
description: Execute SwarmCNS epics, pre-dispatch card claims, command verification receipts, Direct-to-Live-Swarm Messaging, Program Orchestrator coordination, and strict pre-push gates without bloating always-on context.
license: Apache-2.0
---

# SwarmCNS Workflow (On-Demand Execution Guide)

Use this skill whenever working in a repository managed by **SwarmCNS** (`specs/CNS_HOME.md`, `<EPIC>/_cns/`, `cns/epic.py`, or `framework/epic.py`).

## 1. Rehydrate State Before Acting

Never rely on chat memory or stale handoffs. Read live repository state first:

1. Check pause and directive-conflict state:
   ```sh
   python3 cns/epic.py board status
   ```
   *(Inside the SwarmCNS source repo itself, substitute `framework/epic.py`; for external/multi-user repos, always use `~/.cns/bin/cns --repo <path> ...`.)*
2. Read `specs/CNS_HOME.md` for active epics, current gates, next authorized action, and holds.
3. Read the owning epic's `_cns/STATE.md`, `_cns/EPIC.md`, relevant append-only `_cns/DECISIONS.md` entries (`D-YYYYMMDD-NN`; append with `supersedes:`, never edit past decisions in place), and target card `_cns/work/<ID>.md`.
4. Generate a card brief before non-trivial work:
   ```sh
   python3 cns/epic.py brief <CARD_ID> --epic <EPIC_DIR>
   ```

## 2. Pre-Dispatch Claim & Verification Receipts

- **Claim before editing or dispatching workers:** Swarm coordinators and solo agents acquire atomic locks on the primary checkout before starting work (automatically updating `.cns-board/sentinels/<epic_id_lower>.json`):
  ```sh
  python3 cns/epic.py claim <CARD_ID> --agent <agent-id> --epic <EPIC_DIR> --owns-paths <paths...>
  ```
  If `QueuePrecedenceError` (exit `2`) fires, honor Inbox directives (`inbox ack`) or higher-priority ready cards unless an audited `--ack-precedence "<reason>"` applies. Use `cns guard check-cmd "<cmd>"` before risky shell runs and `cns guard freeze <path>` when locking edits to one directory.
- **Run real command verification receipts (`epic.py verify`):** Execute verification commands through `epic.py verify` so SwarmCNS records a tamper-evident `SwarmCNS Verification Receipt` log (`evidence/verify-<ID>.log`) and binds its SHA-256 on completion (honoring any configured `review_contract:` specialist gates on `release`, and auditing passive skill overhead via `cns skills context-bill`):
  ```sh
  python3 cns/epic.py verify <CARD_ID> --epic <EPIC_DIR> -- pytest -q
  ```
- **Release, promote, and checkpoint on completion:** Never mark a card `done` while commits remain unmerged in a worktree branch. Merge, verify tests, then release and checkpoint (and use `epic.py promote` for atomic backlog-to-epic promotions with `promoted_from:` backlinks; inspect blocked dirty worktree diffs locally via `epic.py diff <CARD_ID>`):
  ```sh
  python3 cns/epic.py release <CARD_ID> --agent <agent-id> --status done --note "Verified" --epic <EPIC_DIR>
  python3 cns/epic.py promote <SRC_CARD> --from-epic <IDE_EPIC> --to-epic <EPIC_DIR>
  python3 cns/epic.py diff <CARD_ID> --epic <EPIC_DIR>
  python3 cns/epic.py checkpoint --epic <EPIC_DIR>
  ```
- **Conversation Forking Discipline (`Antigravity v2.39.0` / CLI `/fork` — *"Fork in Current Folder"* & *"Fork in New Git Worktree"*):**
  1. Immediately check `epic.py board presence`, `epic.py worktree list`, `git status`, and `git worktree list` before editing code or `_cns/`.
  2. Never assume inherited ownership of parent-claimed cards; never `release` or edit a card owned by the parent conversation (`ForkedSessionError`, exit `2`, fences colliding `session_id`s unless `epic.py reclaim` recovers a dead session).
  3. Always adopt a fresh `--agent` handle (e.g., `<tool>-fork-<short>`) and never launch a duplicate `/swarm` on an epic with an active coordinator in `.cns-board/presence.json`.
  4. When using *"Fork in New Git Worktree"*, use native v1.5.0 `epic.py worktree` (`claim --worktree`, `worktree spawn|bind|check|gc`) alongside §8.4 Git Worktree Discipline (keeping `_cns/` checkpoints on the primary checkout, merging & verifying ancestry before `done`, using `epic.py rewind` for safe archive-before-reset rollback + Negative Memory, monitoring via `epic.py top`, and auditing `DOC-08`).

## 3. Direct-to-Live-Swarm Messaging (Cross-Session Board)

- **LAN vs. WAN boundary:** Intra-swarm workers communicate only on their native IDE board. Standalone sessions and swarm coordinators coordinate across sessions on `.cns-board/`.
- **Message live swarms directly (never ask humans to copy-paste into running chats):** Check live recipients with `board presence` and steer running coordinators directly:
  ```sh
  python3 cns/epic.py board presence
  python3 cns/epic.py board post --to-epic <EPIC_ID> --priority high --kind directive --message "<update>"
  ```
- **Automatic live directive push, background watch & race-free acknowledgement:**
  - The Antigravity SwarmCNS plugin automatically checks `.cns-board/` on every turn via its `PreInvocation` hook (`hooks.json`), and `claim`, `release`, `verify`, and `checkpoint` automatically surface unread coordinator/active-epic directives. *(Note: Antigravity 2.39.0 fails open if a pre-tool hook crashes, so `PreInvocation` (`hooks.json`) is a convenience push while `board read --for coordinator --unread` before push and `epic.py`/MCP remain the fail-closed guards.)*
  - For non-hook IDEs or long unattended `/swarm` runs, arm a background watcher and acknowledge handled directives strictly up to the last read message ID (`--up-to <MSG-ID>`) so newer directives are never swallowed:
    ```sh
    python3 cns/epic.py board read --for coordinator --unread
    python3 cns/epic.py board watch --agent coordinator --epic <EPIC_ID> --wake-on-message
    python3 cns/epic.py board ack --agent coordinator --up-to <MSG-ID>
    ```

## 4. Pre-Push Last-Minute Directives Check & Strict Gates

Immediately before every `git push`, release tag, or epic close:

1. Check for late directives (`board read --for coordinator --unread`, plus `board sync --pull-only` in multi-user repos) and reply to any open directive (`--kind answer --reply-to <MSG-ID>`).
2. Run strict verification, PR Proof blast-radius checks, backlog reconciliation, and privacy gates (exit `0` required):
   ```sh
   python3 cns/epic.py check-pr --strict
   python3 cns/epic.py stale --strict --check-backlog
   python3 cns/epic.py check-privacy --strict
   python3 cns/epic.py validate --strict --epic <EPIC_DIR>
   python3 cns/epic.py check-rules --strict
   ```
3. **Post-Verification Drift Invalidation & Coordinator Late Add-On Re-Run Audit:** Any code, workflow, config, policy, or UI change added *after* `epic.py verify`, a Cross-Seam Bug Hunt, or a Cross-Model `@verifier` PASS invalidates prior audit receipts for affected surfaces — analyze completed gates/steps and run full, targeted-delta, or updated re-runs (including `epic.py audit-public` before flipping private repos public) against final `HEAD` without wasting cycles on unaffected steps.
4. **Preflight Coherence, Chains, Follow-Ons, Next-Batch Audit, Adoption Profiles, Provenance & Upstream Radar (`v2.3.0`–`v2.5.0`):** Run `cns preflight` (or MCP `cns_preflight_check`; `<200ms` Tier 1 Light default ON, `--deep` Tier 2 opt-in, `preflight_ok:<sha>` prompt receipts) before multi-card or cross-epic `/swarm` launches; use `cns upstream status` / `cns upstream check --dry-run` (or read-only MCP `cns_upstream_status`) only when `cns/upstream_watch.yaml` is explicitly opted in (default OFF, zero-noise `checked_clean` filter, hard consuming-repo core-boundary protection); use `cns today` / `cns find --since` for `<100ms` activity, `cns knowledge coverage` for output provenance coverage & unlinked-tail audits, `cns init --profile light|full` + reversible `cns upgrade-profile` + quiet dismissible `cns hints`, `cns next` (`cns backlog next`) for a `$0` repo-wide triage batch across intake, fast-filed cards, follow-ons, closeouts, drafts, and ready work (`tier1`/`tier2`/`tier3` Autopilot tiers); `cns new --draft`, `cns review <ID> --epic <E> --by <reviewer>`, and `cns recall --reviewed-only` to distinguish reviewed cards from unreviewed agent working notes; `cns chain` for single-orchestrator background swarm chains (dry-run + `--approve` SHA-256 gate, isolated worktrees, `max_concurrent` default `2` up to `8`, `<= 5s` cancel / kill switch); `cns followon` + `cns release --followon` for durable follow-ons (`explicit | implied | bug | decision`, backed mechanically by `cns_followon_harvest.py` `Stop` hook + `<50ms` `PreInvocation` transcript sweeper); `cns status --epic <EPIC_DIR>` to check derived `execution_state` (`planned | idle | running | blocked | complete`; an `[idle]` ambient peer or `planned` epic with `0 in_progress` is NOT an active swarm); `cns digest --strategy` for strictly local `0o600` `.cns-local/STRATEGY_BRIEF.md` briefs (blocked from tracked Git on `public` / `private_may_publish` repos); and `cns recall` (GraphRAG with `0.20` decay floor + receipt/author provenance weighting + utility-confirmed privacy-partitioned Hebbian boost) for cross-epic history (`cns find` / `grep` for exact paths/symbols).

## 5. Optional Interactive Program Orchestrator (`--role program-lead`)

- Offer `--role program-lead` only when **2 or more concurrent or Sentinel-chained swarms** are active without an existing `program-lead` in `.cns-board/presence.json` (never on a single standalone swarm).
- **Sentinel-Chained Program Orchestrator Rule:** Whenever delivering `2+` Sentinel-chained `/swarm` prompts for separate chats, offer the user a choice between:
  1. **Default (Recommended):** the current planning chat stays on as the strictly read-only Program Orchestrator (`--role program-lead`, zero file/git edits, steering via `.cns-board/`) — defaulting to this if the user does not specify otherwise; or
  2. **Optional:** emitting a ready-to-paste prompt to start a dedicated Program Orchestrator in a separate chat (plus an option to skip).
- On first turn, announce live oversight with `board post --from program-lead --role program-lead --to @all --priority high --kind directive --message "..."` and provide Dashboard/Portfolio launch commands.
- Maintain the **Strict Non-Collision Contract**: never edit, commit, or push repository files while execution swarms hold active cards; steer via `board post --to-epic <EPIC_ID>` and sweep `ready-to-commit` handoffs only after execution swarms push.

## 6. Zero-Trust Boundaries (`~/.cns/bin/cns` vs. `--no-global`)

- **External or `team.mode: multi_user` repos:** Never execute repo-local `cns/epic.py` directly. Always use the out-of-repo Global Trusted CLI (`~/.cns/bin/cns`) and verify supply-chain integrity first:
  ```sh
  ~/.cns/bin/cns verify-repo --strict --repo <repo_path>
  ~/.cns/bin/cns --repo <repo_path> ready --epic <EPIC_DIR>
  ```
- **Isolating local diagnostics:** Pass `--no-global` on `epic.py doctor --no-global --strict` when validating a local repo checkout without reading global `~/.cns` state.
- **Human-only security escapes:** Never automatically pass sandbox opt-outs, quota overrides, protected-path overrides, remote-card auto-accepts, or Skeptic skips; those flags are strictly human terminal actions and are denied over SwarmCNS MCP (`readonly` / `cos` / `full`).

## 7. Human-Readable Epic, Spec & Release Summaries in Chat & Terminal

Whenever referencing, listing, or reporting on an epic, spec, or release in chat or terminal, **always** pair the ID with:
1. A crisp **1-sentence catchphrase** explaining what it is about so humans never have to decode bare IDs.
2. **Plain-English bullet points** summarizing what it does.
3. A compact **drill-down footer** containing the epic/card ID, a clickable local Dashboard link (e.g., `http://127.0.0.1:8765/#epic=<EPIC_ID>`) or file link, and a copyable CLI inspection command (`python3 cns/epic.py status --epic specs/<EPIC_ID>`).

## 8. Antigravity `/goal` + `/swarm` Overnight Pattern *(Antigravity Only)*

*(Applicable strictly in **Antigravity**; non-Antigravity IDEs ignore this section.)*

For unattended or overnight multi-wave runs in Antigravity, pair `/goal` as the **outer relentless-completion wrapper** with bounded `/swarm` waves inside it:
- **Outer `/goal` loop:** Owns overall milestone completion, pre-dispatch card claims on the primary checkout, `epic.py checkpoint`, Sentinel chaining (`epic.py sentinel`), and final Gate 5 verification — refusing to stop early until all target cards and gates pass.
- **Inner bounded `/swarm` waves:** Execute disjoint file-scoped cards (`owns_paths`) in isolated worktrees/workspaces and verify every card via SHA-256 `epic.py verify` receipts.
- **Mechanical guardrails:** Daily spend and capability limits stay monotonically clamped by `~/.cns/master_policy.yaml` + the `<= 5s` global kill-switch (`cns kill-switch trigger`), while failed attempts roll back safely with `cns rewind` Negative Memory.
