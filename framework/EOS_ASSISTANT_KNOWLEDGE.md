# EOS Assistant Knowledge Base

- **EOS Version:** `0.6.2`
- **Maintainer Rule:** Whenever any EOS feature, CLI command, Dashboard control, or coordination safeguard is added or changed, update this file and keep `EOS Version` synchronized with `framework/eos_version.py` and `CHANGELOG.md`.

## What EOS Is
**EOS (Epic Operating System)** is a Git-native, plain-Markdown execution, memory, and multi-agent coordination layer for AI coding agents (Antigravity, Claude Code, Codex, Cursor / Grok Build, Windsurf, and terminal CLIs). EOS keeps live state, work cards, append-only decisions, evidence hashes, and cross-session coordination in plain repository files (`_eos/` and gitignored `.eos-board/`).

## Where Everything Lives (File & Directory Map for Agents & Chat Assistants)
- **Project handoff:** `specs/EOS_HOME.md` (active epic, gate, next authorized action, holds).
- **Per-epic live state:** `<EPIC>/_eos/STATE.md`, `<EPIC>/_eos/EPIC.md`, `<EPIC>/_eos/DECISIONS.md` (append-only), `<EPIC>/_eos/OWNER_INBOX.md`, `<EPIC>/_eos/work/<CARD_ID>.md`, and `<EPIC>/_eos/generated/{DAG.md,LEDGER.md}`.
- **Live Cross-Session Board & Presence (gitignored, shared across all worktrees via primary checkout):**
  - `.eos-board/presence.json` — live active and recently released/completed agent sessions (`agent`, `role`, `tool`, `user`, `host`, `epic`, `card`, `last_card`, `owns_paths`, `status`, `last_seen`).
  - `.eos-board/messages.jsonl` — active cross-session message stream (up to 500 live messages).
  - `.eos-board/reservations.json` — TTL-backed atomic reservations (`epic:NNN`, `card:EPIC/ID`, `path:rel/path`).
  - `.eos-board/control.json` — Emergency Pause/Resume Metaswarm state (`paused`, `reason`, `paused_by`, `paused_at`, `resumed_at`, `resume_message`).
  - `.eos-board/cursors.json` — per-agent read cursors (`--unread` / `board ack`).
- **Archived Board History (non-destructive rolling archive — nothing is silently dropped):**
  - `.eos-board/archive/index.json` — top-level manifest of every archived board chunk (`id`, `epic`, `file`, `created_at`, `archived_by`, `reason`, `count`, `first_ts`, `last_ts`, `agents`, `preview`).
  - `.eos-board/archive/<epic_or_session>/board-NNN.jsonl` — immutable archived message logs grouped by epic/session folder.
- **Dashboard Chat Archive (gitignored):**
  - `.eos-chat/sessions/index.json` & `.eos-chat/sessions/phase-NNN.jsonl` — rolling phased chat history and summaries.
  - `.eos-chat/settings.json` (per-repo) or `~/.eos/settings.json` (global) — Dashboard Assistant model/provider config (never stores raw API keys).
- **Operating rules & knowledge:** `eos/EOS_AGENT_RULES.md`, `eos/EPIC_DEVELOPMENT_DISCIPLINE.md`, and `eos/EOS_ASSISTANT_KNOWLEDGE.md` (this file).

## Core Multi-Agent & Metaswarm Safeguards (`v0.5.4` – `v0.6.2`)
1. **Atomic Card Claiming (`epic.py claim` / `release`):**
   - Uses POSIX `flock` + compare-and-swap writes so two IDEs or chats cannot claim the same card simultaneously.
   - Automatically resolves linked `git worktree` checkouts onto the primary checkout via `git rev-parse --git-common-dir` so claims stay globally visible.
   - Claimed cards are locked against direct human edits in the Dashboard (HTTP 409); humans safely steer active work via **Add Follow-On Task** or **Owner Inbox** directives.
2. **Declared File Scopes (`--owns-paths` / `owns_paths:`):**
   - Hard-refuses overlapping file, directory, or glob claims on a shared working tree.
   - Supports dynamic mid-flight expansion (`epic.py claim <OWN_CARD> --agent <self> --owns-paths <new_file>`).
   - Across separate `git worktree`s, overlaps warn by default or hard-refuse when `strict_path_locks: true` is configured.
3. **Cross-Session Presence & Message Board (Metaswarms — `epic.py board`):**
   - Enables **Metaswarms**: multiple independent swarms or standalone sessions (across Antigravity chats, Claude Code, Codex, Cursor, or separate machines) collaborating cleanly without clobbering each other.
   - **Strict non-interference:** Intra-swarm workers keep using their native IDE swarm board; only standalone sessions and swarm coordinators post to `epic.py board`. Solo runs stay 100% quiet.
   - **Typed Threaded Collaboration:** Supports `note`, `handoff`, `question`, `answer`, `proposal`, `debug`, `warning`, `request`, and `reservation` messages with `--reply-to` / `--thread-id` and presence `--role` (`coordinator`, `worker`, `standalone`, `program-lead`).
   - **Recently Completed Roster:** Passing `--done` on a final `board post` (or posting a `handoff` after `release`) preserves `status: released` and `last_card`, displaying completed sessions under **Recently Completed / Released** so humans and peers know every swarm finished cleanly.
4. **Atomic TTL-Backed Reservations (`epic.py board reserve epic|card|path`):**
   - Prevents two parallel sessions from creating colliding `EPIC_<NNN>` numbers, `<STAGE>-<NN>` card IDs, or not-yet-created file paths before files exist on disk.
   - `epic.py claim` also refuses overlapping active path reservations held by another agent.
5. **Cross-Device Sync (`epic.py board sync`):**
   - Syncs presence, messages, reservations, and Pause/Resume control state across separate machines using an isolated orphan Git ref (`refs/eos/board`) via Git plumbing—never touching `main` or working trees.
   - Supports pluggable custom transports via `board.transport` in `eos_repo_config.yaml`.
6. **Emergency Pause / Interrupt & Resume (`epic.py board pause` / `resume`):**
   - Pausing writes `.eos-board/control.json` (`paused: true`), broadcasts a high-priority `warning` to `@all`, **hard-blocks** new `epic.py claim` and `board reserve` calls, and prints a loud `METASWARM PAUSED BY OWNER` banner on `ready`, `brief`, `release`, `checkpoint`, and `board read`.
   - Active agents finish their current atomic step cleanly, post a check-in on the board, and hold until resumed (`epic.py board resume --message "..."`).
7. **Reading Below the Fold & Searching Archived Board Sessions:**
   - `epic.py board read` reports if older active messages remain below the fold (`--offset N`) and how many archived chunks/messages exist in `.eos-board/archive/index.json`.
   - List all archived board chunks: `epic.py board archives`
   - Read a specific archived chunk: `epic.py board read --archive board-001 --limit 50 --offset 0`
   - Search across both active messages and all archived chunks: `epic.py board search "<query>"`
   - Archive active messages and start a fresh board view (non-destructive): `epic.py board archive --reason "Starting Phase 2" --confirm` (archives all active messages into `.eos-board/archive/<epic>/board-NNN.jsonl` and clears stale `released` presence entries without touching active sessions or reservations).

## EOS Dashboard Features (`epic.py site serve --writable`)
- **Tabs:** Overview, Kanban, Epics & Specs, Dependency Graph (DAG), Knowledge Graph, Decisions & Audit, and **Board & Presence** (live roster, Recently Completed, Reservations, Threaded Message Stream, Archive Search/Viewer, Pause/Resume controls, and Writable Compose form).
- **Live Auto-Refresh:** Automatically updates Board & Presence and repository snapshots in-place without full-page reloads (controlled by the **Auto-Refresh** checkbox; preserves unsent compose drafts).
- **EOS Assistant Chat & Settings:** Sees all epics, cards, live Board & Presence state, Pause/Resume status, and searches both `.eos-chat/` and `.eos-board/archive/` automatically. Defaults to `$0` offline deterministic mode and optionally connects to Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, or Gemini via **Settings** (API keys come only from shell env vars).
