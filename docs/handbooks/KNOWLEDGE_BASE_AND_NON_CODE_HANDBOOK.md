# EOS Knowledge Base and Non-Code Collaboration Handbook

This handbook explains how to use EOS as an open-ended, Git-native knowledge operating system for repositories with zero application code. It is written for non-developers, researchers, writers, and teams managing deferred ideas, reading lists, watchlists, editorial pipelines, and shared wikis in plain Markdown.

## Table of Contents

1. [EOS Works With Zero Code](#1-eos-works-with-zero-code)
2. [Configuring Streams for Non-Code Knowledge Bases](#2-configuring-streams-for-non-code-knowledge-bases)
3. [Ideas and Deferred Ideas Without Losing Provenance](#3-ideas-and-deferred-ideas-without-losing-provenance)
4. [Notes, Reading Lists, Bookmarks, Watchlists, and Editorial Pipelines](#4-notes-reading-lists-bookmarks-watchlists-and-editorial-pipelines)
5. [Visualizing Connections in the Knowledge Graph and Universal Search](#5-visualizing-connections-in-the-knowledge-graph-and-universal-search)
6. [Querying Your Knowledge Base With Rolling Phased Chat](#6-querying-your-knowledge-base-with-rolling-phased-chat)
7. [Solo Thinker to Multi-User Collaboration Through Git](#7-solo-thinker-to-multi-user-collaboration-through-git)
8. [Copy-Paste Knowledge Base Setup and Templates](#8-copy-paste-knowledge-base-setup-and-templates)
9. [Honest Operational Boundaries](#9-honest-operational-boundaries)
10. [Related Documentation](#10-related-documentation)

---

## 1. EOS Works With Zero Code

Even though EOS grew up coordinating AI coding agents, **nothing in core EOS requires application source code, compilers, or test suites.** If you have a Git folder of Markdown files — a personal second brain, a lab wiki, an editorial calendar, a reading list, or a tool watchlist — EOS turns it into a structured, graph-connected, offline-first knowledge workspace.

You do not have to be a developer to run it. Initialize a folder once, open the zero-CDN **EOS Dashboard**, search everything instantly with **`⌘K` / `Ctrl+K`**, explore links visually in the **Knowledge Graph**, and ask questions across your archive using **Rolling Phased Chat** (`$0` offline or bring-your-own model).

> **New to EOS?** Read the [Quick Start](../../QUICKSTART.md), [Vocabulary](../VOCABULARY.md), and [User Guide](../USER_GUIDE.md). Running scientific proofs or hypotheses? See the [Research and Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md). Managing partners or outreach? See the [CRM, Outreach, and Operations Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md). Coordinating a multi-bot company or non-code fleet across cloud tools? See the [Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md).

Core EOS is pure **Python 3.10+ stdlib + `PyYAML`** operating on Git-versioned Markdown and YAML files. A non-code repository needs only:

```sh
# 1. Initialize a Git repository and install EOS with the starter workspace
git init
python3 /path/to/eos/scripts/install.py --destination /path/to/my-kb --with-starter
```

Add optional `.gitignore` rules for generated local state (`.eos-site/`, `.eos-chat/`, `.eos-board/`, `.eos-local/`, `**/.eos.lock`, `eos/eos_local_streams.yaml`). Every note, idea, reading digest, bookmark table, editorial milestone, and decision lives in plain text you own forever — readable in any editor, diffable in Git, and browsable in the local Dashboard.

[↑ Back to Top](#table-of-contents)

---

## 2. Configuring Streams for Non-Code Knowledge Bases

[`framework/streams.py`](../../framework/streams.py) lets you combine multiple plain-Markdown formats into one unified Dashboard and Knowledge Graph via `streams:` in `eos/eos_repo_config.yaml`:

| Stream `kind` | Best For | How EOS Indexes It |
| :--- | :--- | :--- |
| `epic_stream` | **Deferred Ideas** (`EPIC_001_IDE`), **Standing Notes** (`EPIC_002_NOT`), **Watchlists** (`EPIC_003_WCH`) | Full EOS cards (`_eos/work/<ID>.md`) with tags, statuses, `related`, `external_refs`, `## History`, and `## Comments` |
| `markdown_dir` | **Team Wikis**, **Reading Notes**, **Research Digests**, **Essays** | Scans all `*.md` files (or custom `glob:`) in a folder; reads optional YAML front matter (`title`, `tags`, `status`, `owner`), headings, excerpts, and any card or `D-YYYYMMDD-NN` decision IDs mentioned |
| `markdown_table` | **Reading Lists**, **Bookmarks / Knowledge Sites**, **Tool Watchlists** | Parses every GFM Markdown table in a file; turns each row into a searchable item and Knowledge Graph node, extracting status/verdict, tags, URLs, card refs, and decision IDs |
| `epics_dir` | **Editorial Pipelines**, **Book Chapters**, **Grant/Curriculum Tracks** | Discovers all `EPIC_<EEE>_<XXX>` projects under a folder (`specs/epics` or `projects/`) with full dependency DAGs |
| `knowledge_index` | **Large Cross-Referenced Archives** | Reads a sharded SHA-256 index created by `knowledge.py inventory` (up to `max_nodes`, default `400`) |

You do **not** have to migrate existing Markdown folders into EOS cards to browse them in the Dashboard. Point a `markdown_dir` stream at `wiki/` or `notes/` and a `markdown_table` stream at `BOOKMARKS.md`, and EOS indexes them in place without renaming a single file.

[↑ Back to Top](#table-of-contents)

---

## 3. Ideas and Deferred Ideas Without Losing Provenance

Good ideas die in two places: either they disappear in old chat transcripts, or they sit in an unsearchable `IDEAS.md` dump with no trigger for when to revisit them. EOS models ideas using the **Hybrid Registry Epic** pattern ([User Guide](../USER_GUIDE.md) and [`framework/eos_templates/HYBRID_REGISTRY_CATALOG.md`](../../framework/eos_templates/HYBRID_REGISTRY_CATALOG.md)):

1. **One Master Catalog (`README.md`):** Lives inside your ideas epic (`EPIC_001_IDE`) holding a scannable summary table plus a *Quick-Capture Parking Lot* for tiny one-line sparks.
2. **One compact card per substantial idea:** Stored at `_eos/work/IDE-01.md` (or `D-01.md`) with `stage: IDE` (or legacy `D`), `status: deferred`, searchable `tags`, optional `related`, and a concrete **revisit trigger** under `## Remaining`.

### Capture a Deferred Idea

```sh
# Create a tagged deferred idea card with a related epic reference
python3 eos/epic.py new IDE-01 \
  --epic specs/deferred/EPIC_001_IDE \
  --title "Interactive Glossary Export for Onboarding" \
  --stage IDE \
  --status deferred \
  --tags documentation onboarding \
  --related EPIC_002_DOC/S1-01 \
  --scope "Generate a single-page printable glossary when onboarding new team members."
```

You can also tell your coding or Chief of Staff agent *"Card this idea"* in plain English, or click **`+ Quick Add` → `New Deferred Idea Card`** in the writable Dashboard.

### Promote an Idea Without Losing History (`status: moved`)

When a deferred idea is approved for active work, **never delete the idea card**:

1. **Create the active target card** inside the destination epic (such as `EPIC_016_OBS/S2-01`) citing the originating idea card and decision ID.
2. **Close the backlog card with `status: moved` and `--moved-to`:**

```sh
# Record cross-epic promotion so downstream links and graphs keep full provenance
python3 eos/epic.py status IDE-01 moved \
  --epic specs/deferred/EPIC_001_IDE \
  --moved-to EPIC_016_OBS/S2-01 \
  --note "Promoted to active epic per D-20261124-02"
```

3. **Update your Master Catalog:** Fill in the `Promoted / Target` cell in `README.md` and run `epic.py checkpoint` on both epics.

> [!NOTE]
> **Provenance guarantees:** `moved` is enforced cross-epic only (`epic.py validate` refuses `moved` pointing within the same epic). Downstream cards depending on a moved card continue resolving cleanly through `moved_to` (up to `MAX_MOVED_HOPS = 5`), and both the **DAG** and **Knowledge Graph** draw a `moved_to` edge from the original idea to the active card. If an idea is rejected after review, mark it `status: dropped` with the rationale in `## History` or `DECISIONS.md` rather than deleting it.

[↑ Back to Top](#table-of-contents)

---

## 4. Notes, Reading Lists, Bookmarks, Watchlists, and Editorial Pipelines

Because EOS stages, tags, and streams are open-ended, you can mix structured cards and plain Markdown directories or tables to match each kind of non-code knowledge.

### Research Notes and Team Wikis

- **Plain Markdown files (`markdown_dir`):** Point a `markdown_dir` stream at `wiki/` or `notes/`, with optional YAML front matter (`title`, `tags`, `status`, `owner`). Whenever a note mentions a card ID or a `D-YYYYMMDD-NN` decision ID, `streams.py` extracts those references automatically.
- **Standing Note cards (`stage: NOT`):** Create `NOT-<slug>` cards when you want formal `## History`, `## Comments`, `related:` links, and `epic.py ledger` queries:

```sh
# Create a standing literature-digest note card with external URL and topic tags
python3 eos/epic.py new NOT-01 \
  --epic specs/notes/EPIC_002_NOT \
  --title "Literature Digest: Spaced Repetition Systems" \
  --stage NOT \
  --tags learning memory-systems \
  --external-refs "https://example.org/paper" \
  --scope "Summary of spacing intervals and retrieval practice benchmarks."
```

### Reading Lists, Bookmarks, and Knowledge Sites

Keep a curated `BOOKMARKS.md` or `READING_LIST.md` file with a standard GFM table (`Item | Category | URL / Repo | Status / Verdict | Tags | Notes | Linked Card / Spec`) and register it as a `markdown_table` stream. `streams.py` parses every row, turns `http(s)://...` links into `external_refs`, parses comma or semicolon tags, and links any card or decision IDs found in the row.

### Tool and Ecosystem Watchlists (`WATCHLIST.md` or `stage: WCH`)

Start from [`framework/eos_templates/WATCHLIST.md`](../../framework/eos_templates/WATCHLIST.md) to monitor external tools, standards, AI models, or communities with columns for *Status / Verdict* (`Watch`, `Selective Borrow`, `Ignore`), *What to Watch For*, and *Trigger to Re-Evaluate*. In `--writable` Dashboard mode, **`+ Quick Add` → `Add Watchlist Row`** appends directly to your configured `markdown_table` stream without opening an editor.

### Writing and Editorial Pipelines

Treat an essay, whitepaper, documentation site, or book as an ordinary EOS epic (`EPIC_003_EDT`):

- **`S1-01` (Outline & thesis):** Set `spec:` to `drafts/outline.md`.
- **`S2-01` (Source research & citations):** Set `depends_on: [S1-01]`.
- **`S3-01` (First complete draft):** Set `depends_on: [S2-01]` and `evidence: [drafts/article.md]`.
- **`S4-01` (Editorial review):** Pause for human tone/approval sign-off when ready.
- **`S5-01` (Publication checklist & archive):** Set `depends_on: [S4-01]`.

```sh
# Escalate an editorial draft card for human approval and verify cited evidence files exist
python3 eos/epic.py status S4-01 blocked --epic specs/EPIC_003_EDT --awaiting owner --question "Approve final tone?" --note "Ready for editorial review"
python3 eos/epic.py stale --strict
```

[↑ Back to Top](#table-of-contents)

---

## 5. Visualizing Connections in the Knowledge Graph and Universal Search

As a knowledge base grows past dozens of notes, ideas, and bookmarks, folder browsing breaks down. The EOS Dashboard provides two zero-CDN navigation surfaces built automatically from your repository files.

### Knowledge Graph View (**Graphs** Tab)

Built by `collect_repo_snapshot()` in [`framework/streams.py`](../../framework/streams.py) and rendered in [`framework/site_assets/app.js`](../../framework/site_assets/app.js) under **Graphs → Knowledge Graph**, the graph unifies every object in your repository:

| Graph Layer | Included Elements |
| :--- | :--- |
| **Nodes** | Epics (`epic`), Specs (`spec`), Cards (`card`), Decisions (`decision`), Watchlist / Reading-List rows (`item/...`), Markdown directory notes (`note/...`), Claims (`claim`), and Knowledge Index entries (`kg/...`) |
| **Edges** | `card_of`, `spec_of`, `decision_of`, `cites_decision`, `implements_spec`, `depends_on`, `moved_to`, `related`, `supersedes` (decisions), `owned_by` (claims), plus optional `theory` relations when enabled |
| **Interactive exploration** | Click any node to view its SVG **Incoming & Outgoing Neighborhood** diagram, open its card or decision inspector, filter by `kind`, `stream`, or `stale only`, sort by `newest`, `oldest`, `updated`, or `alpha`, and filter live across IDs, labels, summaries, tags, and paths |

### Universal Search (`⌘K` / `Ctrl+K` Command Palette)

Press **`⌘K`** (macOS) or **`Ctrl+K`** (Linux/Windows) from anywhere in the Dashboard to search and navigate immediately:

- **Full-repo search:** Jump across epics, cards, bugs, deferred ideas, notes, and decisions in one list.
- **Quick navigation & capture:** Run quick commands (`Open Chronology Timeline`, `Open EOS Assistant Chat`, `Filter Ready Now in Kanban`, `Switch Theme: Light / Dark`) or quick-capture actions (`Quick Add Idea / Card / Inbox Note`, `Report New Bug`) in `--writable` mode.
- **Zero-CDN exports:** Export views offline via `Copy Screenshot (PNG)`, `Download SVG`, `Export Tab JSON`, `Export Tab Markdown`, or `Export Full Snapshot JSON`.

[↑ Back to Top](#table-of-contents)

---

## 6. Querying Your Knowledge Base With Rolling Phased Chat

The EOS Dashboard includes a built-in **EOS Assistant Chat** backed by [`framework/eos_chat_store.py`](../../framework/eos_chat_store.py), so non-coders and researchers can query an entire repository conversationally without hitting context limits or paying forced API fees.

### `$0` Offline Local Mode or BYO-LLM

- **Default (`local`):** Uses the `$0` offline deterministic EOS engine (`eos-local`) — zero API keys, zero internet calls, instant grounded Q&A, and safe action proposals.
- **Optional BYO-LLM via Settings:** Open **Settings** in the Dashboard header to connect local `$0` servers (**Ollama** at `http://127.0.0.1:11434/v1` or **LM Studio** at `http://127.0.0.1:1234/v1` with one-click **Detect Local Models**) or cloud providers (**OpenRouter**, **OpenAI** / compatible endpoints, **Anthropic Claude**, or **Google Gemini**).
- **Zero-leak secret handling:** Settings persist outside Git (`~/.eos/settings.json` globally, optional per-repo override in gitignored `.eos-chat/settings.json`) and store **only environment variable names** (such as `OPENAI_API_KEY` or `OPENROUTER_API_KEY`), never raw API keys.

### Rolling Phased Memory (Never Runs Out of Context)

Long-running knowledge bases outgrow single chat windows. EOS preserves full history across phases:

1. **Per-phase JSONL logs:** Every turn is saved locally in gitignored `<repo>/.eos-chat/sessions/phase-NNN.jsonl`.
2. **Automatic or manual phase rollover:** When a phase approaches its soft token budget — or when you click **`+ Phase`** (`POST /api/chat/new-phase`) — EOS seals the current phase, writes a compact `phase-NNN.summary.md` handoff capsule, and opens `phase-(N+1)` carrying forward only the rolling summary.
3. **Full-text cross-phase search & RAG retrieval:** Open the **Phases** drawer or search across all prior phases (`GET /api/chat/search`) so insights from weeks ago stay retrievable without bloating your active prompt.
4. **Human-gated proposals:** When running `site serve --writable`, chat suggestions that create or modify cards never execute silently — you review and click **`[Approve & Apply]`**, while active claimed-card locks (`HTTP 409`) remain strictly enforced.

[↑ Back to Top](#table-of-contents)

---

## 7. Solo Thinker to Multi-User Collaboration Through Git

EOS scales smoothly from a single person's notebook to a multi-author research or editorial group over standard Git remotes.

### Solo Thinker (Single or Multiple Devices)

- **Zero solo friction:** Solo repositories need zero invites and zero sandboxes, and the Cross-Session Board stays silent when `<= 1` session is active.
- **Sync across laptops or parallel chats:** Sync presence and board notes via hidden orphan Git refs without touching `main`, and claim cards with `owns_paths` when running multiple AI chats simultaneously:

```sh
# Sync active presence and Cross-Session Board notes across devices without touching main
python3 eos/epic.py board sync
```

### Multi-User Collaboration Mode

- **Role-based collaboration:** Configure `leader`, `member`, `reviewer`, `contributor`, and `observer` roles; the Leader mints 10-minute invite URIs and collaborators verify the repo out-of-repo before joining.
- **Persistent card discussions:** Leave timestamped review feedback directly inside any note, idea, or draft card (or via the Dashboard card drawer).
- **Shared vs. private views:** Keep personal scratch notes or private drafts in a `.gitignore`d directory registered in `eos/eos_local_streams.yaml` (`private: true`), and build group-safe Dashboard snapshots with `--exclude-private`.

```sh
# 1. Leader: mint a 10-minute invite URI for a collaborator
python3 eos/epic.py team invite --github alice-dev --role member --handle alice

# 2. Collaborator: verify repo safety out-of-repo first, then join
~/.eos/bin/eos verify-repo --strict --repo /path/to/shared-kb
~/.eos/bin/eos team join "eos-invite://v1/..." --repo /path/to/shared-kb

# 3. Leave a persistent timestamped comment on a shared note or draft card
python3 eos/epic.py comment NOT-01 --epic specs/notes/EPIC_002_NOT --by alice --message "Added 2026 citation"
```

[↑ Back to Top](#table-of-contents)

---

## 8. Copy-Paste Knowledge Base Setup and Templates

Use these ready-to-run blocks to bootstrap a zero-code knowledge repository, configure multiple Markdown streams, and create evergreen notes and reading tables.

### Bootstrap a Zero-Code Knowledge Repository

```sh
# 1. Create and initialize a Git repository
mkdir my-knowledge-base
cd my-knowledge-base
git init

# 2. Install EOS with the starter workspace
python3 /path/to/eos/scripts/install.py --destination . --with-starter
```

Add local ignore rules to `.gitignore`:

```gitignore
.eos-site/
.eos-chat/
.eos-board/
.eos-local/
**/.eos.lock
eos/eos_local_streams.yaml
```

### Copy-Paste Repository Configuration (`eos/eos_repo_config.yaml`)

```yaml
repo_id: knowledge-vault
approval_authority: Knowledge Lead
epic_id:
  pattern: ^EPIC_(?P<num>\d+)_(?P<suffix>[A-Z0-9]{3})$
  allow_lowercase_folder: false
  logical_id_map: {}
push_policy: push_on_complete
worktree:
  enabled: false
validate:
  worktree_check: false
  plugins: []
render:
  plugins: []
brief:
  footer_template: portable
tool_path: eos/epic.py
site:
  title: Knowledge Vault
  auto_discover: false
streams:
  - id: editorial
    title: Editorial & Writing Projects
    kind: epics_dir
    category: epics
    color: "#2563eb"
    path: projects
    description: Multi-stage essays, whitepapers, and curriculum tracks.
  - id: ideas
    title: Deferred Ideas Vault
    kind: epic_stream
    category: ideas
    color: "#9333ea"
    path: vault/EPIC_001_IDE
    description: Tagged future ideas with concrete revisit triggers and promoted links.
  - id: bookmarks
    title: Reading List & Knowledge Sites
    kind: markdown_table
    category: watchlist
    color: "#d97706"
    path: READING_LIST.md
    description: Curated books, papers, tools, and reference sites with verdicts.
  - id: wiki
    title: Notes & Team Wiki
    kind: markdown_dir
    category: notes
    color: "#4f46e5"
    path: wiki
    glob: "*.md"
    description: Evergreen Markdown notes, reading digests, and concept pages.
```

### Copy-Paste Markdown Note (`wiki/spaced-repetition.md`)

```markdown
---
title: "Spaced Repetition and Retrieval Practice"
tags: [learning, cognition, memory]
status: evergreen
owner: knowledge-lead
---

# Spaced Repetition and Retrieval Practice

Summary of spacing effects and active recall intervals.

- Related deferred idea: `EPIC_001_IDE/IDE-01`
- Governing decision: `D-20261101-01`
```

### Copy-Paste Reading List and Bookmarks Table (`READING_LIST.md`)

```markdown
# Reading List, Bookmarks & Tool Watchlist

| Item | Category | URL | Status / Verdict | Tags | Key Takeaways | Linked Card |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **How to Take Smart Notes** | Book | https://example.org/smart-notes | **Read** | notes, pkm | Evergreen atomic notes + explicit cross-links | `IDE-01` |
| **Local-First Software** | Essay | https://example.org/local-first | **Watch** | architecture, git | Plain files outlive proprietary cloud apps | `EPIC_001_IDE/IDE-02` |
```

### Launch the Dashboard and Initialize Your Vault

```sh
# 1. Initialize the deferred ideas vault epic
python3 eos/epic.py init --epic vault/EPIC_001_IDE --id EPIC_001_IDE --title "Deferred Ideas Vault"

# 2. Serve the writable local Dashboard (127.0.0.1 only)
python3 eos/epic.py site serve --port 8765 --writable

# 3. Or build a static offline HTML site you can open or archive anywhere
python3 eos/epic.py site build --out .eos-site
```

[↑ Back to Top](#table-of-contents)

---

## 9. Honest Operational Boundaries

- **Git is still required (even with zero code):** `epic.py validate --strict` verifies append-only `DECISIONS.md` against `git HEAD`, and `.gitignore` separates tracked knowledge from `.eos-chat/`, `.eos-site/`, and private streams. Always run `git init` and make an initial commit.
- **`markdown_dir` and `markdown_table` are lightweight views:** `markdown_dir` files are indexed read-only into the Dashboard and Knowledge Graph. `markdown_table` supports appending new watchlist rows in `--writable` mode, while full status transitions (`deferred` → `moved`), `depends_on` wiring, `History`, and `## Comments` require `_eos/work/<ID>.md` cards.
- **Large binary media:** Git-native Markdown shines for text, code snippets, diagrams, and small screenshots. Keep large PDFs, datasets, or video recordings outside raw Git history (using external URLs in `external_refs:` or Git LFS).
- **Local POSIX locking:** Concurrent multi-agent claiming (`flock`) is designed for macOS and Linux local filesystems.
- **Dashboard chat context limits:** The `$0` offline local chat mode uses deterministic keyword and snapshot retrieval over your EOS data rather than generative synthesis; configure Ollama, LM Studio, or an API-backed provider in **Settings** when you want open-ended synthesis across long Markdown notes.

[↑ Back to Top](#table-of-contents)

---

## 10. Related Documentation

- **[EOS README](../../README.md)** · **[Quick Start](../../QUICKSTART.md)** · **[User Guide](../USER_GUIDE.md)** · **[FAQ](../FAQ.md)** · **[Vocabulary](../VOCABULARY.md)**
- **[Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)** — Tracking hypotheses, derivations, and SHA-256 bound claims with `--with-module theory`.
- **[CRM, Outreach & Ops Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** — Managing partner/investor pipelines and gitignored private streams.
- **[Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)** — Coordinating Grok Bot, OpenClaw, Claude Cowork/Code, Codex, Dot, Duet, and cloud bots on a private Git-backed company repo.
- **[Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)** — Collaborating across devices and teammates with zero central server.
- **[Hybrid Registry Catalog Template](../../framework/eos_templates/HYBRID_REGISTRY_CATALOG.md)** · **[Security Model](../../SECURITY.md)**

[↑ Back to Top](#table-of-contents)
