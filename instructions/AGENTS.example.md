# Project instructions using SwarmCNS™

> **Full Agent Operating Rules, Assistant Knowledge & Optional Discipline Playbook:** See `framework/CNS_AGENT_RULES.md` (installed as `cns/CNS_AGENT_RULES.md`) for the complete, repo-independent SwarmCNS rulebook and localization checklist (`<PYTHON_BIN>`, `<CNS_DIR>`, `<SPECS_ROOT>`, `<APPROVAL_AUTHORITY>`, `<PRIVATE_DIR>`, `<PUSH_POLICY>`), and `framework/CNS_ASSISTANT_KNOWLEDGE.md` (installed as `cns/CNS_ASSISTANT_KNOWLEDGE.md`) for the current SwarmCNS version, board/archive file map, and capabilities reference. For optional spec-first numbering, Crucible/Cold-Eye/Align reviews, cloud resilience/scaling, turn-end touchpoint audits, and a recommended 3-layer global/sub-rule structure, read `framework/EPIC_DEVELOPMENT_DISCIPLINE.md` on demand (your repo's `AGENTS.md` and global rules always take precedence). SwarmCNS relies on these operating rules being active in your project instructions (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/`).

## Start and resume

First check Metaswarm pause and directive-conflict state (`python framework/epic.py board status`; also surfaced at line 1 of `status`, `brief`, `ready`, `state`, and `checkpoint`) and verify no active Pause or `conflict_held` alert blocks your scope. Then begin with `specs/CNS_HOME.md`, the short project handoff. Identify the current scope,
owner, next action and explicit holds. Read the owning epic's `_cns/STATE.md`,
`_cns/EPIC.md`, `_cns/PLAN.md`, relevant `_cns/DECISIONS.md` entries and work card.
After a restart or context reset, reopen these records; a running card is not new authorization.

Generate the relevant brief before work:

```sh
python framework/epic.py brief S1-01 --epic specs/EPIC_001_DEM
```

If a knowledge configuration is installed, query it and read the returned bound sources:

```sh
python framework/knowledge.py query --config path/to/knowledge.yaml --query topic --limit 10
```

Do not infer authorization or truth from a search result, generated view, old handoff,
done card, successful build or dependency edge. Verify actual source bytes, commit,
working-tree differences and relevant scope. Missing coverage is unknown.

## Work ownership and source discipline

Always claim work atomically before editing code, and release it when finished:

```sh
python framework/epic.py claim S1-01 --agent <your-tool-id> --epic specs/EPIC_001_DEM --owns-paths <files...>
python framework/epic.py release S1-01 --agent <your-tool-id> --status done --note "Verified tests" --epic specs/EPIC_001_DEM
```

- **Dirty-tree & concurrent-writer stop rule:** Before editing code, inspect `git status` and active claimed cards (`epic.py ready`). If you see unexpected uncommitted changes by another session in files you are about to modify, **STOP and ask the owner** rather than silently overwriting them.
- **File-scope guards & dynamic mid-flight path claims (`--owns-paths`):** Declaring `owns_paths:` on a card hard-refuses overlapping path claims on a shared working tree by default. If you discover additional files to edit mid-flight (for example during bug fixing or integration), expand your active claim atomically before editing them (`epic.py claim <YOUR_CARD> --agent <you> --owns-paths <new_file>`)—if another active card already owns that path, wait until it releases or isolate into a `git worktree` + branch (`--worktree` / `--branch`). `epic.py claim` and `release` automatically resolve the primary checkout via `git rev-parse --git-common-dir` so locks stay visible across every worktree.
- **Queue Precedence Gate & Chat-Prompt Conflict Rule (`QueuePrecedenceError`, exit `2`):** `epic.py claim` enforces Owner Inbox queue directives (`inbox ack`) and locally-eligible priority order; use `--ack-precedence "<reason>"` only for justified audited exceptions. Open-ended queue prompts pivot cleanly to the new top card after `inbox ack`; pinned-scope prompts conflicting with a Kanban drag MUST escalate (`epic.py board post --kind escalation --to @owner`) and ask the owner before claiming.
- **Crash/Stall Recovery (`claim_epoch`, `epic.py reclaim` & `epic.py diff`):** `release` is fail-closed—never silently steal or force-release another live agent's card. Use `epic.py reclaim --check-stalls` / `reclaim <ID> [--diff]` (`stalled_dirty` -> `blocked` protection) and `epic.py diff <ID>` to inspect bounded, secret-redacted dirty worktree diffs stored locally in `.cns-local/reclaim-diffs/`; if a stale session wakes after reclaim, `StaleClaimEpochError` warns it to inspect/rebase rather than overwrite.
- **Cross-Swarm Coordinator Protocol & Tool-Agnostic `/swarm` Handling:** Only standalone sessions and swarm/orchestrator coordinators (such as Antigravity `/swarm` coordinators or Claude Code / Codex / Cursor multi-subagent orchestrators) use `framework/epic.py board` (intra-swarm workers continue using **only** their native IDE swarm/subagent channel). If a user prefixes a prompt with `/swarm` in a tool that has no built-in `/swarm` command (Claude Code, Codex, Cursor, Windsurf, Cline, Gemini CLI), treat it as a directive to start the task as coordinator — delegating independent work to subagents if supported, or executing sequentially if not.
  - If `epic.py ready` or `epic.py board presence` shows another active session or swarm on the repo, introduce your session and scope via `epic.py board post --from <you> --to @all --role coordinator --message "..."` (and reserve new epic numbers, card IDs, or future file paths via `epic.py board reserve epic|card|path`).
  - Coordinate shared interfaces, handoffs, and cross-swarm blockers using typed threaded messages (`--kind question|answer|proposal|handoff|debug|warning|directive|checkin|escalation` + `--reply-to <MSG-ID>`); pass `--done` on final completion handoffs so presence stays `released`.
  - **Message Live Swarms Directly (Never Ask Humans to Copy-Paste Into Running Chats):** Always run `epic.py board presence` first, then follow the **3-step mid-run routing ladder** when the user adds an item, approval, or change while swarms are running: (1) if `--role program-lead` is active, post directly to `@program-lead` via `epic.py board post` (immediately if authorized, or state *"Once you approve, I will post this directly to `@program-lead` on the SwarmCNS message board (no copy-pasting needed)."*); (2) else route directly to the active swarm — if a live session is active on that epic: send authorized updates directly via `epic.py board post --to-epic <EPIC_ID> --priority high --kind directive|handoff --message "..."` (or `--to @<agent>`) and report the `MSG-...` ID and live recipient(s); if human approval is needed first, state under `## Decisions for you`: *"Once you approve, I will post this directly to the running `<EPIC>` swarm on the SwarmCNS message board (no copy-pasting needed)."* Reserve copy-paste prompts for brand-new sessions, offline epics, or hard delivery boundaries (stating why); (3) if `>= 2` swarms are active or Sentinel-chained with no Orchestrator yet, also offer the optional Program Orchestrator below. Running coordinators check `epic.py board read --unread` between waves alongside automatic `OWNER PRIORITY DIRECTIVES` banners.
  - **Uncommitted-Work Handoff (Producer Rule) & Dangling-Files Sweep (Consumer Rule):** Any side chat holding off on committing/pushing finished files because another swarm is running MUST immediately post a structured handoff on `.cns-board/` (to `@program-lead` if active on `board presence`, else `@coordinator` / `--to-epic <EPIC_ID>`) listing exact file paths (`--paths ...`), `ready-to-commit` vs `draft` status, and a suggested commit summary so the user can safely close/unpin the chat. Once the execution swarm pushes, an active `--role program-lead` Orchestrator sweeps those handoffs and `git status` — committing explicitly `ready-to-commit` handoffs in a clean separate scoped commit and escalating any unexplained mystery dirty files under `## Decisions for you`. If no Orchestrator is running, the finishing Swarm Coordinator runs that exact sweep right after pushing its own work (never silently bundling or ignoring unexplained dirty files — always surfacing them under `## Decisions for you`).
  - **Proactive Multi-Swarm Program Orchestrator Offer (`--role program-lead`):** The Program Orchestrator is **explicitly optional** (never offered for 1 standalone swarm). Whenever delivering `2+` Sentinel-chained `/swarm` prompts for separate chats (or detecting `>= 2` concurrent/chained swarms with no `--role program-lead` active on `.cns-board/presence.json`), proactively offer under `## Decisions for you`: (1) **Default (Recommended):** current planning chat stays on as the strictly read-only Program Orchestrator (`--role program-lead`, zero file/git edits while swarms hold cards, steering via `.cns-board/` `epic.py board post --to-epic <EPIC_ID>` and periodic 15–20 min status pulses) — defaulting to this if the user does not specify otherwise; (2) **Optional:** emit a ready-to-paste prompt for a dedicated Program Orchestrator in a separate chat; or (3) skip orchestrator. **Announce-on-Join Rule:** On its very first turn, a `--role program-lead` Orchestrator MUST post a high-priority `@all` directive (`python3 framework/epic.py board post --from program-lead --role program-lead --to @all --priority high --kind directive --message "..."`) announcing that it is live, which epics/sentinel chain it oversees, and that swarms/side chats should route escalations, gate completions, and uncommitted-file handoffs to `@program-lead` (which also registers `program-lead` in `.cns-board/presence.json`).
  - Check `epic.py board read --for <you> --unread` at wave boundaries **and immediately before every `git push`, release tag, or epic close (Pre-Push Last-Minute Directives Check)** (also run `epic.py board sync --pull-only` in multi-device/multi-user repos and `epic.py inbox list` when Owner Inbox is active, acknowledging any late directives with `--kind answer --reply-to <MSG-ID>` before pushing), acknowledge processed threads with `epic.py board ack --agent <you>`, and search older/archived board runs via `epic.py board archives`, `epic.py board read --archive board-NNN`, or `epic.py board search "<query>"` (indexed at `.cns-board/archive/index.json`).
  - **Device Capacity, Local Sovereignty & Serverless Metaswarm Teams:** Run `epic.py device detect|show` and `epic.py ready --fit-local` to respect hardware limits; in `multi_user` mode, peer cards require local SHA-256 consent (`epic.py trust approve <ID>`) and Leaders manage membership via `epic.py team invite|join|kick`.
  - **Emergency Pause & Pause-Mode Check-In Loop (`epic.py board watch`):** If any SwarmCNS command displays `⏸ METASWARM PAUSED BY ...` (`.cns-board/control.json`), never lift Pause or resume work when the owner sends a message while paused. Finish your current atomic step cleanly and run `epic.py board watch --agent <you> --timeout 30`: reply to owner prompts (exit `10`) with `board post --kind checkin --reply-to <MSG-ID>` and re-enter `board watch` until exit `0` (`RESUMED`).
  - **Workspace Lock Hygiene (`DOC-18`–`DOC-19`) & Expand-Contract Migrations:** Run `epic.py doctor` (`DOC-18`) when stale `.git/*.lock` or stuck `MERGE_HEAD` issues appear (`--fix-stale-locks` for TOCTOU-safe `>=120s` stale lock removal); `DOC-19` checks governance/ledger/`PRIV-05` hygiene when configured and stays silent on standard Non-Autopilot repos. Use `expand-contract-migration` for zero-downtime schema/contract rollouts, `eval-regression-gate` for quality-sensitive changes, `ready --score` for `$0` readiness scoring, `cns factory` for declarative `cns_factory.yaml` config compilation, `rel init-playbook`/`gate-check` for `HEAD`-pinned release gates, `/cns-design` for non-trivial design reviews, and `/cns-govern` when opting in to Policy Studio governance.
  - **Layer `0.5` AI Constitution, `DEC-*` Gates, `wait-human`, Stream Skeptic & Reversible Trash:** Never modify `cns/constitution.yaml` or Layer-0 walls (including `.cns-local/cns_local_streams.yaml`), never claim cards blocked by pending `DEC-*` decisions (`epic.py decide`), use `epic.py wait-human` / `resume-human` (or `$0` `epic.py wait-card <ID>` for downstream unblocks), and use `epic.py archive` / `trash` / `restore` instead of permanent deletions (agents cannot trash `done`/verified/`BUG`/audit cards; `cns purge` is human-only). Per-stream `skeptic_policy: skip_non_code` applies only to non-code standing streams (never code-owning cards); `--override-skeptic` requires explicit human `--override-reason` or 4-proof mandated orchestrator (`cns_release`/workers denied).
  - **Destructive-Command Guard (`cns guard`), `/freeze`, `push_policy`, Models & External Skills:** Check risky shell commands via `epic.py guard check-cmd` and lock debugging edits with `cns guard freeze <path>`. Respect `push_policy` (`no_push` default, `push_on_release`, or narrowed `push_on_complete`; `RL-10` flags auto-push contradictions). Every `claim`/`release`/`checkpoint` updates `.cns-board/sentinels/<epic_id_lower>.json`, optional `cns models` routing defaults `$0` local (`0o600` `.cns-local/models.json`), `skills.trusted_catalogs` stays off by default (human-gated OSI + SHA-pinned admission; `cns skills context-bill` audits frontmatter budget), locally installed `garrytan/gstack` (MIT) skills stay policy-sandboxed (`L0..L4`), `review_contract:` enforces required review receipts on `release`, and `cns service` remains strictly opt-in (`[y/N]`).
  - **Quarantined `#1 Inbox` & Email Bridge (`cns intake`, `<mailbox>+cns-inbox[-<repo>]@<domain>`):** External drops (`INB-*`) stay quarantined in Stream #1 `Inbox` (`auto_dispatch: false`, `trust_tier: untrusted_external`) until human triage (`intake triage --action promote --confirm | route | drop`). Every drop posts a metadata-only `<untrusted_intake_notice>` to `.cns-board/` for instant `PreInvocation` pickup, backed by `$0` 60s `board watch --wake-on-message --watch-inbox` fallback polling (exit `13`). Keep personal/work addresses isolated in `0o600` `.cns-local/inbox_bridge.yaml`.
  - **Swarm Chains, Follow-On Ledger & Local Strategy Brief (`cns chain`, `cns followon`, `cns digest --strategy`):** Run background swarms under one human-started `chain-sidecar` (`max_concurrent` default `2`, ceiling `8`, dry-run + `--approve` SHA-256 gate, zero recursive self-spawning); capture follow-ons via `cns followon`; keep `cns digest --strategy` strictly in `0o600` `.cns-local/STRATEGY_BRIEF.md`.

Use one active writer per epic for Markdown records. Give independent workers bounded,
non-overlapping cards and explicit source paths, acceptance criteria and exclusions.
Use card dependencies to sequence work. Keep technical implementation, independent
review, artifact revision and external release as separate states.

Do not weaken acceptance criteria to make a test pass. Preserve assumptions, rejected
approaches, unresolved gaps and source versions. Never refresh an evidence hash merely
to silence a stale-source warning: inspect the change and record renewed review.
Any code, workflow, config, policy, or UI change added after `epic.py verify`, a
Cross-Seam Bug Hunt, or a Cross-Model `@verifier` PASS invalidates prior audit receipts
for affected surfaces: the coordinator MUST analyze completed gates/steps (tests, proofs,
ratchets, UI QA, docs/i18n, Cross-Seam, Cold `@verifier`) and run full, targeted-delta,
or updated re-runs without wasting cycles on unaffected steps. Whenever any rule changes
while a swarm/session is live (`epic.py board presence`), immediately post the rule delta
via `epic.py board post --to coordinator --kind directive --priority high`.
Before closing a major milestone, CLI/workflow change, or release, run real consumer-path
(Zero-Mock Stranger E2E) subprocess/API/UI checks with realistic user configs rather than
relying solely on mocked fixtures, and verify cited external action/package refs resolve.
Source-owned findings remain in their originating project; downstream consumers record
review receipts and receiving duties rather than rewriting upstream conclusions.

## Checkpoint and handoff

Record changed facts, evidence, results and remaining work in the owning card. Append
decisions and historical entries rather than silently rewriting prior decisions. The
orchestrator runs:

```sh
python framework/epic.py checkpoint --epic specs/EPIC_001_DEM
```

A checkpoint validates and stamps workflow state (run `epic.py check-pr --strict` before PR merges to verify blast-radius `owns_paths`, receipts, `Git HEAD` drift, Holdout Scenarios `holdout.paths`, Typed Personas `can_edit_code`, and optional `Writer != Auditor` sign-off; use `epic.py recall "<query>"` to inspect past shipped work & standing decisions, and `epic.py sim-lab --json` for `$0` real-process verification). Individual `epic.py` file writes
are crash-atomic (tempfile + `fsync` + `os.replace`), while multi-file checkpoints
remain coordinated single-writer updates (not multi-file ACID transactions or backups).
Keep durable evidence and tested backups. Update the short `CNS_HOME.md` handoff when
the active milestone or next action changes.

To inspect all repo streams (epics, specs, ideas, CRM, watchlists, notes, knowledge
graph, and decisions) visually without risking write contention, run:

```sh
python framework/epic.py site build --out .cns-site
# or live read-only loopback viewer:
python framework/epic.py site serve --port 8765
```

- **Human-Readable Epic, Spec & Release Summaries in Chat & Terminal:** Whenever referencing, listing, or reporting on an epic, spec, or release in chat or terminal, **always** pair the ID with: (1) a crisp 1-sentence plain-English catchphrase explaining what it is about so humans never have to decode bare IDs; (2) plain-English bullet points summarizing what it does; and (3) a compact drill-down footer with the epic/card ID, a clickable local Dashboard link (e.g., `http://127.0.0.1:8765/#epic=<EPIC_ID>`) / file link, and a copyable CLI inspection command (`python3 cns/epic.py status --epic specs/<EPIC_ID>`).

## Hybrid registry epics (deferred ideas and notes)

When the owner asks to **"add this idea"**, **"remember this idea"**, or
**"card this idea"** (or to maintain a separate structured **notes registry**),
use one living hybrid registry epic (e.g., `DEFERRED/EPIC_<EEE>_IDE` for deferred
ideas or `EPIC_<EEE>_NOT` for durable notes):

- Keep one scannable master catalog `.md` (from `cns_templates/HYBRID_REGISTRY_CATALOG.md`)
  with a `Promoted / Target` column and an optional Quick-Capture Parking Lot for
  one-line sparks.
- Create one compact card (`status: deferred`, `stage: D`) per substantial item with
  searchable YAML `tags: [...]`, a concrete revisit trigger (`wake_on:` stays strictly read-only until explicit human wake), and optional
  links to detailed specs/notes.
- **Same-turn promotion sync:** When a deferred idea becomes approved work in an
  active spec or epic, run `python framework/epic.py promote <ID> --from-epic <IDE_EPIC> --to-epic <TARGET_EPIC>`
  (atomically creating the target card with `promoted_from:` and marking the
  backlog card `status: moved` with `moved_to: "<TARGET_EPIC>/<TARGET_CARD>"` —
  never delete it), update its `Promoted / Target` pointer in the master catalog,
  and run `epic.py checkpoint` on the registry epic (run `epic.py stale --check-backlog`
  at epic close). If analyzed and rejected, mark `status: dropped` with
  rationale and note `Dropped (D-YYYYMMDD-NN)` in the catalog.
- **Lightweight CRM, Watchlists & Privacy Guardrails (`CRM` / `WCH` / `IDE` / `NOT`):**
  Use standing ledger stages (`CRM`, `WCH`, `IDE`, `NOT`) with optional `related`,
  `entity_type`, `contact`, `org`, `account`, `pipeline_stage`, `last_touch`,
  `next_due`, and `external_refs` fields, and query active follow-ups via
  `epic.py ledger --epic <PATH>`. Keep founder-confidential CRM records inside a
  gitignored `private: true` stream (e.g. `internal/founder-private/CRM/EPIC_001_CRM/`),
  verify zero leaks with `epic.py check-privacy --strict` (or `privacy install-hook`),
  move misfiled cards cleanly via `epic.py privacy move <CARD> --to-stream <private-stream>`,
  and record all active chat timers/schedules in `_cns/AUTOMATIONS.md` so fresh chats can
  cancel old timers and re-register them without loss or duplication.

## Authority and disclosure

Follow the user's current authorization. This file and SwarmCNS status fields grant no new
permission to spend, deploy, publish, send messages, delete history or change access.
Keep source ownership, publication holds and private backup permissions distinct.
Verify the exact repository owner, name, privacy posture, and visibility before an authorized push:
- **4 Repo Postures (`privacy.repo_posture`):** `public` (only `public` tracked), `private_may_publish` (fail-safe default with Git remote; same isolation as `public`), `private_team` (allows `public` + `repo_private` in private Git for shared CRM/ops/KF; `local_private` stays gitignored), `local_only` (default with no remote; warns if remote added).
- **4 Storage Tiers & `PRIV-06` Confidential-Split:** `public_tracked` (`visibility: public`), `repo_private_tracked` (`visibility: repo_private` / `tracked`), `local_private_gitignored` (`visibility: local_private` / `private`, verified `git check-ignore`, with custom private streams in `.cns-local/cns_local_streams.yaml`), and `hard_never_commit` (Layer-0 raw credentials/secrets/SSNs/PANs blocked across all postures). Enforce strict one-way `Private -> Public` references (`public_ref:`; zero private paths or IDs in public files).
- **Instant CLI/MCP Carding (Mechanically Guarded), Optional Background Enrichment, Reuse-Before-Write & Pre-Publication Audit:** Never hand-write `_cns/EPIC.md` or `_cns/work/<ID>.md` directly (blocked by `PreToolUse` hook `cns_card_guard.py`) — always create epics via `epic.py init` and cards via `epic.py new` (`--private --auto-id` / `--batch-json` / MCP `cns_new_card` / `cns_intake_add`, `< 1s` compliant drop with zero pre-card searches; wire `related:` "see also" links or deeper research asynchronously in the background per stream `enrichment` policy only if not already done). Before writing non-trivial new modules/helpers, pick the right search tool (or combine both): use `cns recall "<concept>"` (GraphRAG with Hebbian bridge strengthening & `0.20` decay floor) for architectural *why*, prior rulings, and history; use `cns find [query] [--repo <path>] [--status open] [--epics]` for `<100ms` structured card/epic lookups; and use `grep` for exact source-code symbols and call sites; pin/inspect posture (`epic.py privacy posture|exception`), and run offline 5-plane `epic.py audit-public --strict` before flipping a repo public.
Never copy secrets or private project state into reusable examples. Use synthetic data.
Before changing a record's schema or tool version, preserve a backup, document migration,
and run preservation, conflict, recovery and compatibility tests.

## Optional isolated worktrees

Use the normal primary checkout for serial solo work, and do **not** nest manual `git worktree`s inside already-isolated IDE swarm workspaces (such as Antigravity `/swarm` `workspace: "share"`/`"branch"`). Use a dedicated `git worktree` + unique branch (`git worktree add -b feat/<card-id> ../<repo>-wt-<card-id> main`) whenever concurrent chats, separate IDEs, or overlapping scopes run on the same machine — see `cns/CNS_AGENT_RULES.md` §8.4 for the full 5-step workflow:

- **Place outside the repo on a unique branch:** Always create worktrees in a sibling directory outside the repo root (never inside the repo working tree) and never check out `main` or an already-active branch in two worktrees.
- **Work strictly inside the worktree path & expect untracked deps:** Run all edits, tests, and commits against the worktree's exact path (`git -C <worktree>`), remembering that `git worktree add` only checks out tracked files (not gitignored `.env`, `.venv`, or `node_modules`).
- **Keep one control checkout for `_cns/` & zero unmerged checkpoints:** `epic.py claim` / `release` resolve the primary checkout automatically via `git-common-dir`; never edit `_cns/` or run `epic.py checkpoint` inside worker worktrees. Never mark a card `done` while its commits sit unmerged in a worktree branch — merge from the primary checkout, confirm `git merge-base --is-ancestor <branch> main`, verify tests, then release with `--clear-worktree` and checkpoint once on `main`. Audit `git worktree list` and `git branch --no-merged main` (and `epic.py doctor` `DOC-08`) at wave boundaries so no unmerged checkpoints lie around.
- **Safe handoff, rewind & cleanup:** Record agent, absolute worktree path, branch and reviewed commit on the owning card. Stop the worker before inspecting a handoff, verify `git status` is clean and commits are merged before cleanup (`epic.py worktree check` / `epic.py worktree gc --dry-run` -> `--confirm`), and use `epic.py rewind` for archive-before-reset rollback + Negative Memory (never blind `git clean -fd`). Monitor active fleets via `epic.py top`. Never infer permission to delete, reset, merge or push from a successful check.
- **Multi-Chat Worktree & Sibling `STATE.md` Isolation:** Whenever a sibling chat is active (Ambient Peer Radar, `cns board presence`, or dirty `_cns/STATE.md` / legacy `_eos/STATE.md`), prefer an isolated Git worktree (`cns worktree spawn` / `git worktree add` or IDE *Fork in New Git Worktree*) before editing; never scoop, commit, or revert another session's uncommitted `STATE.md` or card edits (`git add <explicit-paths>` only; coordinate via `.cns-board/` or `cns ambient`); run `cns migrate --dry-run` / `--apply` only at a quiet checkpoint for legacy `_eos/` repos.
- **Conversation Forking Discipline (`Antigravity v2.39.0` / CLI `/fork` — *"Fork in Current Folder"* & *"Fork in New Git Worktree"*):**
  1. Immediately inspect `epic.py board presence`, `epic.py worktree list`, `git status`, and `git worktree list` before editing code or `_cns/`.
  2. Never assume inherited ownership of cards claimed before the fork; never `release` or edit a card still owned by the parent conversation (`ForkedSessionError`, exit `2`, blocks colliding `session_id` re-claims/releases unless `epic.py reclaim` recovers a genuinely dead parent).
  3. Always adopt a fresh `--agent` handle (e.g., `<tool>-fork-<short>`) and never launch a duplicate `/swarm` against an epic that already has an active coordinator on `.cns-board/presence.json`.
  4. When using *"Fork in New Git Worktree"*, follow §8.4 Git Worktree Discipline (`claim --worktree`, `epic.py worktree` / `rewind` / `top`, keep `_cns/` checkpoints on primary checkout, merge & verify ancestry before `done`, and check `DOC-08`).

Use `epic.py worktree` (`list|spawn|bind|check|gc`) and `epic.py rewind` for native worktree & pre-claim rollback workflows (`examples/worktrees/README.md` retains legacy preview helpers). `--clear-agent` retains branch/path metadata; `--clear-worktree` clears metadata after verified merge/gc.
- **Streams, `wait-card`, `push_policy` & Upstream Radar:** Stream routing/prefix settings stay under `L0`; use `$0` `cns wait-card` instead of polling; respect `push_policy: no_push`; `cns upstream` stays opt-in (`enabled: false` default, core-boundary guarded).
