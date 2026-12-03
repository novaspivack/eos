# User and agent guide

Start with the project's short EOS_HOME handoff; then read state, owner card, decisions
and bound sources. Generate a brief for the task. Use `--help` on each tool for exact
arguments; the CLI is the source of truth for supported options.

## Daily work

1. `epic.py ready --epic PATH` lists work with completed dependencies. Read the
   charter and authorization before executing a ready item.
2. `epic.py brief ID --epic PATH` assembles the card, dependencies, decisions,
   evidence context and safety footer.
3. `epic.py status ID in_progress --epic PATH --note "..." --agent ID` records
   ownership. Use bounded scopes and coordinate concurrent card edits.
4. Record test/evidence paths and unresolved work, then change status with a reason.
   `--clear-agent` clears active assignment while preserving history.
5. The orchestrator runs `epic.py checkpoint --epic PATH` and updates EOS_HOME.
   Stale cards, stale views or inconsistent state must be reconciled, not hidden.

`init` refuses an existing `_eos/`; `new` refuses an existing card. Decisions are
append-only against the selected Git baseline except documented annotation fields.
Use supersession, moved records and preserved history when scope changes. Changes
outside Git cannot benefit from a committed-baseline comparison until committed.

## Evidence and federation

Use `audit_state.py lookup --epic PATH --query TEXT` to inspect current bindings.
Read the actual source sections, especially when hypotheses or freshness changed.
`claim_store.py` supports read, migrate, update, recover and guarded rollback. Take a
backup before migration, review expected digests, and keep the frozen source file.
Do not edit migrated generations by hand.

For source navigation, create a project-local knowledge config with explicit
repository IDs, roots, epic paths and optional inventory locations. Run
`knowledge.py inventory --root PATH --out INDEX --include docs src` before relying
on the index, then query or inspect impacts. Refreshing an index does not acknowledge
a consumer review or establish the meaning of a dependency.

## Optional artifact lifecycle

The hardened lifecycle expects an explicitly initialized ledger; it does not import
real projects automatically. The synthetic tests illustrate the schema. The interface
supports `export`, `commit`, `show`, `validate`, `recover`; all need `--epic PATH`.
A candidate commit needs the expected previous digest, actor and reason. `show`
requires a registered artifact identity and reports distinct technical, manuscript
and publication gates. State does not authorize external publication.

For migration from the compatibility module, compare schemas and receiver sets,
preserve both histories, bind the same source bytes, and independently review every
changed field. No automatic converter is supplied because identity/approval semantics
differ. The default framework can be used without the optional lifecycle.

## Hybrid registry epics (deferred ideas and structured notes)

Use a single living **hybrid registry epic** whenever a project needs a durable,
tag-searchable backlog of **deferred ideas / future evaluations** (for example
`EPIC_<EEE>_IDE` under `DEFERRED/`) or a separate **structured notes registry**
(for example `EPIC_<EEE>_NOT`) without creating a new epic per item:

1. **Master catalog `.md`:** Place one scannable catalog inside the registry epic
   (start from `eos_templates/HYBRID_REGISTRY_CATALOG.md`) listing each item's
   card ID, summary, tags, revisit trigger (or topic), **`Promoted / Target`**
   pointer, and optional detailed spec/note link — plus an optional
   *Quick-Capture Parking Lot* table for tiny one-line sparks.
2. **Compact per-item cards (`status: deferred`, `stage: D`):** Each substantial
   idea or note gets one compact `_eos/work/<ID>.md` card with searchable YAML
   `tags: [...]`, concrete revisit criteria, and optional links to standalone
   horizon specs or reference notes.
3. **Same-turn promotion and sync:** When a deferred idea is approved and carded
   into an active spec or epic, close the backlog card via native EOS `moved`
   (`epic.py status <ID> moved --moved-to <TARGET_EPIC>/<TARGET_CARD> --epic <PATH>`)
   rather than deleting it, update its **`Promoted / Target`** row in the master
   catalog with pointers to the new epic/card/spec, and run `epic.py checkpoint`.
   If an idea is analyzed and rejected, mark it `dropped` with the rationale in
   `History` / `DECISIONS.md` and note `Dropped (D-YYYYMMDD-NN)` in the catalog.
4. **Cross-epic verification:** `find_epic_folder()` resolves `moved_to` targets
   under `specs/`, `internal/specs/`, and `internal/founder-private/`, and
   `moved_to_re()` matches all standard and standing-ledger EOS card IDs
   (`S1+`, `X`, `Z`, `D`, `COND`, `PAP`, `CRM`, `IDE`, `WCH`, `NOT`).

## Standing ledger epics (CRM, watchlists, ideas, notes & chat handoffs)

EOS supports standing ledger stages (`CRM`, `IDE`, `WCH`, `NOT`, `PAP`) that validate
strictly with `epic.py checkpoint` while remaining excluded from engineering `ready`
queues and DAG critical paths:

- **Lightweight CRM & vendor/competitor watchlists:** Use `stage: CRM` (active outreach
  with investors, advisors, partners, vendors, or customers) or `stage: WCH`
  (monitored competitors, standards, or vendors) with optional structured YAML fields:
  `entity_type`, `contact`, `org`, `account`, `pipeline_stage`, `last_touch`,
  `next_due`, `related` (cross-epic / cross-ledger links), and `external_refs`.
  Start the master table from `eos_templates/CRM_INDEX.md`.
- **Fast rehydration & follow-up queries:** Run `epic.py ledger --epic PATH` (with
  optional `--tag`, `--entity-type`, `--pipeline-stage`, `--related`,
  `--awaiting-only`, or `--due-before YYYY-MM-DD`) to print a due-date-sorted summary
  highlighting overdue follow-ups.
- **Privacy boundary:** Store founder-confidential outreach, investor notes, and
  personal email logs inside a gitignored path (for example
  `internal/founder-private/CRM/EPIC_001_CRM/`) when the repo has collaborators,
  linking outward to shared technical specs via `related: [...]`.
- **Active chat timers (`_eos/AUTOMATIONS.md`):** Conversation-bound recurring
  schedules do not port across chat sessions. Record active crons, source chat IDs,
  baseline cursors, and exact prompts in `_eos/AUTOMATIONS.md` (from
  `eos_templates/AUTOMATIONS.md`) so moving to a fresh chat cleanly cancels old
  timers and re-registers them without duplication.

## Visual EOS Dashboard & Multi-Stream Site (`epic.py site`)

Render or serve a human-usable, read-only HTML dashboard across every EOS epic,
spec, idea backlog, CRM ledger, watchlist, notes directory, and `knowledge.py`
inventory in your repository:

```sh
# Generate a self-contained offline HTML site (default gitignored output: .eos-site/)
python eos/epic.py site build --out .eos-site

# Omit private/local streams (e.g. founder-private CRM) for a collaborator snapshot
python eos/epic.py site build --out .eos-site-shared --exclude-private

# Run a read-only live-refresh localhost dashboard alongside active agent work
python eos/epic.py site serve --port 8765

# Opt-in local Human Control Plane + Agentic Chat (strictly 127.0.0.1 + CSRF token)
python eos/epic.py site serve --port 8765 --writable
```

### How Human Dashboard Edits Reach Running Agents (Without Racing)

- **Claimed cards are locked:** Any card with `status: in_progress` or an active `agent:` is highlighted in cyan and **cannot be modified or dragged mid-flight** (`409 card_claimed_by_agent`). Instead, the UI and EOS Assistant chat let you **Add a Follow-On Task** (`depends_on: [<claimed_id>]`) or queue an **Owner Inbox directive**.
- **Priority & Hold affect `epic.py ready` directly:** Reordering unclaimed `todo` cards writes `priority:` (lower first), and clicking **Hold** writes `hold: true` (excluding the card from `epic.py ready` until cleared).
- **Owner Inbox (`_eos/OWNER_INBOX.md`):** Directives, answers, and follow-on notices are appended atomically to `_eos/OWNER_INBOX.md`. Every agent running `epic.py ready`, `brief`, `state`, or `checkpoint` sees pending items automatically and marks them processed via `epic.py inbox ack <ID> --epic <PATH>`.
- **Guardrailed Agentic Chat (`EOS Chat`) & Rolling Phased Memory:** Defaults to the `$0` offline deterministic engine (never assumes Gemini or any cloud API key). Open **Settings** in the Dashboard header to configure **Ollama**, **LM Studio** (with 1-click loopback **Detect Local Models**), **OpenRouter**, **OpenAI**, **Anthropic**, **Google Gemini**, or any custom OpenAI-compatible server. Settings persist outside Git (`~/.eos/settings.json` for global defaults, optional per-repo override in gitignored `.eos-chat/settings.json`) and store only environment variable names (never raw secrets). Chat turns persist in gitignored `.eos-chat/sessions/phase-NNN.jsonl`, auto-roll into fresh phases with compact `phase-NNN.summary.md` handoff capsules before hitting your configured soft token budget (or manually via `+ Phase`), and support full-text search across all past phases (`Phases` drawer + automatic cross-phase RAG retrieval). Every proposed mutation still requires `[Approve & Apply]` and obeys the server-side claimed-card lock.
- **Agent Session Auto-Capture & Live Transcript Peek:** Running `epic.py status <ID> in_progress --agent <name>` automatically captures `session_tool` and `session_id` from ambient tool env vars (`ANTIGRAVITY_CONVERSATION_ID`, `CLAUDE_SESSION_ID`, `CODEX_SESSION_ID`, `CURSOR_SESSION_ID`), with optional `--chat-title`. Clicking a claimed card in `site serve` displays tool-specific jump/copy controls (`conversation://`, `cursor://file/...`, `claude --resume`, `codex resume`) and a secret-redacted live transcript tail via `GET /api/transcript?uid=...` (never embedded in static builds).

### Configuring custom streams (shared + local-only)

With no `streams:` configuration, EOS auto-discovers epics (`_eos/EPIC.md`), ideas,
CRM, advisory, marketing, notes, and common watchlist files automatically. To pin exact
columns, titles, colors, or custom streams, add a `streams:` list to
`eos/eos_repo_config.yaml` — and put any gitignored/founder-private streams (such as a
private CRM) in a separate gitignored `eos/eos_local_streams.yaml` beside it (entries
there default to `private: true`):

```yaml
streams:
  - id: epics
    title: Build Epics
    kind: epics_dir
    category: epics
    path: internal/specs/INCOMPLETE/IN-PROCESS
  - id: ideas
    title: Ideas Backlog
    kind: epic_stream
    category: ideas
    path: internal/specs/INCOMPLETE/DEFERRED/EPIC_049_IDE
  - id: watchlist
    title: Tech Watchlist
    kind: markdown_table
    category: watchlist
    path: internal/notes/STANDARDS_AND_TECH_WATCHLIST.md
  - id: notes
    title: Notes
    kind: markdown_dir
    category: notes
    path: internal/notes
```

Supported stream kinds: `epics_dir`, `epic_stream`, `markdown_table`, `markdown_dir`,
and `knowledge_index` (pointing to a `knowledge.py` inventory directory containing
`CURRENT.json`).
