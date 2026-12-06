# EOS Knowledge Base and Non-Code Collaboration Handbook

**Using EOS as an open-ended, Git-native knowledge operating system — for repositories with zero code, deferred ideas, research notes, reading lists, watchlists, editorial pipelines, and team wikis.**

Even though EOS grew up coordinating AI coding agents, **nothing in core EOS requires application source code, compilers, or test suites.** If you have a Git folder of Markdown files — a personal second brain, a lab wiki, an editorial calendar, a reading list, a product-ideas vault, or a tool watchlist — EOS turns it into a structured, graph-connected, offline-first knowledge workspace.

You do not have to be a developer to run it. Initialize a folder once, open the zero-CDN **EOS Dashboard**, search everything instantly with **`⌘K` / `Ctrl+K`**, explore links visually in the **Knowledge Graph**, and ask questions across your whole archive using **Rolling Phased Chat** (`$0` offline or bring-your-own model).

> **New to EOS?** Read the [Quick Start](../../QUICKSTART.md), [Vocabulary](../VOCABULARY.md), and [User Guide](../USER_GUIDE.md). Running scientific proofs or hypotheses? See the [Research and Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md). Managing partners or outreach? See the [CRM, Outreach, and Operations Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md).

---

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

---

## 1. EOS Works With Zero Code

Core EOS is pure **Python 3.10+ stdlib + `PyYAML`** operating on Git-versioned Markdown and YAML files. A non-code repository needs only:

1. A Git folder (`git init` if starting from scratch).
2. EOS installed into `eos/` (`python /path/to/eos/scripts/install.py --destination /path/to/my-kb --with-starter`).
3. Optional `.gitignore` rules for generated local state (`.eos-site/`, `.eos-chat/`, `.eos-board/`, `.eos-local/`, `**/.eos.lock`, `eos/eos_local_streams.yaml`).

From there, every note, idea, reading digest, bookmark table, editorial milestone, and decision lives in plain text you own forever — readable in any text editor, diffable in Git, and browsable through the local EOS Dashboard.

[↑ Back to Top](#table-of-contents)

---

## 2. Configuring Streams for Non-Code Knowledge Bases

[`framework/streams.py`](../../framework/streams.py) lets you combine multiple plain-Markdown formats into one unified Dashboard and Knowledge Graph via `streams:` in `eos/eos_repo_config.yaml`:

| Stream `kind` | Best For | How EOS Indexes It |
| :--- | :--- | :--- |
| `epic_stream` | **Deferred Ideas** (`EPIC_001_IDE`), **Standing Notes** (`EPIC_002_NOT`), **Watchlists** (`EPIC_003_WCH`) | Full EOS cards (`_eos/work/<ID>.md`) with tags, statuses, `related`, `external_refs`, `## History`, and `## Comments` |
| `markdown_dir` | **Team Wikis**, **Reading Notes**, **Research Digests**, **Essays** | Scans all `*.md` files (or custom `glob:`) in a folder; reads optional YAML front matter (`title`, `tags`, `status`, `owner`), headings, excerpts, and any card IDs or `D-YYYYMMDD-NN` decision IDs mentioned in the text |
| `markdown_table` | **Reading Lists**, **Bookmarks / Knowledge Sites**, **Tool Watchlists** | Parses every GFM Markdown table in a file; turns each row into a searchable item & Knowledge Graph node, extracting status/verdict, tags, URLs, card refs, and decision IDs |
| `epics_dir` | **Editorial Pipelines**, **Book Chapters**, **Grant/Curriculum Tracks** | Discovers all `EPIC_<EEE>_<XXX>` projects under a folder (`specs/epics` or `projects/`) with full dependency DAGs |
| `knowledge_index` | **Large Cross-Referenced Archives** | Reads a sharded SHA-256 index created by `knowledge.py inventory` (up to `max_nodes`, default `400`) |

You do **not** have to migrate existing Markdown folders into EOS cards to see them in the Dashboard: point a `markdown_dir` stream at `wiki/` or `notes/` and a `markdown_table` stream at `BOOKMARKS.md`, and EOS indexes them in place without renaming a single file.

[↑ Back to Top](#table-of-contents)

---

## 3. Ideas and Deferred Ideas Without Losing Provenance

Good ideas die in two places: either they disappear in old chat transcripts, or they sit in an unsearchable `IDEAS.md` dump with no trigger for when to revisit them.

EOS models ideas using the **Hybrid Registry Epic** pattern ([`docs/USER_GUIDE.md`](../USER_GUIDE.md) and [`framework/eos_templates/HYBRID_REGISTRY_CATALOG.md`](../../framework/eos_templates/HYBRID_REGISTRY_CATALOG.md)):

1. **One Master Catalog (`README.md`)** inside your ideas epic (`EPIC_001_IDE`) holding a scannable summary table plus a *Quick-Capture Parking Lot* for tiny one-line sparks.
2. **One compact card per substantial idea** (`_eos/work/IDE-01.md` or `D-01.md`) with `stage: IDE` (or legacy `D`), `status: deferred`, searchable `tags: [...]`, optional `related: [...]`, and a concrete **revisit trigger** under `## Remaining`.

### Capture a deferred idea

```sh
python eos/epic.py new IDE-01 \
  --epic specs/deferred/EPIC_001_IDE \
  --title "Interactive Glossary Export for Onboarding" \
  --stage IDE \
  --status deferred \
  --tags documentation onboarding \
  --related EPIC_002_DOC/S1-01 \
  --scope "Generate a single-page printable glossary when onboarding new team members."
```

Or in natural language to your coding/Chief of Staff agent: *"Card this idea"* or *"Remember this idea"* (and in the writable Dashboard: **`+ Quick Add` → `New Deferred Idea Card`**).

### Promote an idea without losing history (`status: moved`)

When a deferred idea is approved for active work, **never delete the idea card**:

1. Create the active target card inside the destination epic (e.g., `EPIC_016_OBS/S2-01`) citing the originating idea card and decision ID.
2. Close the backlog card using native EOS **`moved`** with `--moved-to`:

   ```sh
   python eos/epic.py status IDE-01 moved \
     --epic specs/deferred/EPIC_001_IDE \
     --moved-to EPIC_016_OBS/S2-01 \
     --note "Promoted to active epic per D-20261124-02"
   ```

3. Update the `Promoted / Target` cell in your Master Catalog and run `epic.py checkpoint` on both epics.

> [!NOTE]
> **Provenance guarantees:** `moved` is enforced cross-epic only (`epic.py validate` refuses `moved` pointing within the same epic). Downstream cards that depended on a moved card continue resolving cleanly through `moved_to` (up to `MAX_MOVED_HOPS = 5`), and both the **DAG** and **Knowledge Graph** draw a `moved_to` edge from the original idea to the active card. If an idea is rejected after review, mark it `status: dropped` with the rationale in `## History` or `DECISIONS.md` rather than deleting it.

[↑ Back to Top](#table-of-contents)

---

## 4. Notes, Reading Lists, Bookmarks, Watchlists, and Editorial Pipelines

Because EOS stages, tags, and streams are open-ended, you can mix structured cards and plain Markdown directories/tables to match each kind of non-code knowledge:

### Research notes and team wikis

- **Option 1 (Plain Markdown files in `wiki/` or `notes/`):** Configure a `markdown_dir` stream (`path: wiki`). Add optional YAML front matter (`title:`, `tags:`, `status:`, `owner:`) at the top of each `.md` note. Whenever a note mentions a card ID (`S1-01`, `IDE-01`, `EPIC_002_DOC/S1-03`) or a decision ID (`D-20261101-01`), `streams.py` automatically extracts those references into the note's metadata!
- **Option 2 (Standing Note cards `stage: NOT`):** Create `NOT-<slug>` cards when you want formal `## History`, `## Comments`, `related:` links, and `epic.py ledger --stage NOT` queries:

  ```sh
  python eos/epic.py new NOT-01 \
    --epic specs/notes/EPIC_002_NOT \
    --title "Literature Digest: Spaced Repetition Systems" \
    --stage NOT \
    --tags learning memory-systems \
    --external-refs "https://example.org/paper" \
    --scope "Summary of spacing intervals and retrieval practice benchmarks."
  ```

### Reading lists, bookmarks, and knowledge sites

Keep a curated `BOOKMARKS.md` or `READING_LIST.md` file with a standard GFM table (`Item | Category | URL / Repo | Status / Verdict | Tags | Notes | Linked Card / Spec`) and register it as a `markdown_table` stream. `streams.py` parses every row, turns `http(s)://...` links into `external_refs`, parses comma/semicolon tags, and links any card or decision IDs found in the row.

### Tool and ecosystem watchlists (`WATCHLIST.md` or `stage: WCH`)

Start from [`framework/eos_templates/WATCHLIST.md`](../../framework/eos_templates/WATCHLIST.md) to monitor external tools, standards, AI models, or communities with columns for *Status / Verdict* (`Watch`, `Selective Borrow`, `Ignore`), *What to Watch For*, and *Trigger to Re-Evaluate*. In `--writable` Dashboard mode, `+ Quick Add → Add Watchlist Row` appends directly to your configured `markdown_table` stream without opening an editor.

### Writing and editorial pipelines

Treat an essay, whitepaper, documentation site, or book as an ordinary EOS epic (`EPIC_003_EDT`):

- `S1-01`: Outline and thesis (`spec:` points to `drafts/outline.md`).
- `S2-01`: Source research and citations (`depends_on: [S1-01]`).
- `S3-01`: First complete draft (`depends_on: [S2-01]`, `evidence: [drafts/article.md]`).
- `S4-01`: Editorial review (`status: blocked --awaiting owner --question "Approve final tone?"`).
- `S5-01`: Publication checklist and archive (`depends_on: [S4-01]`).

Running `python eos/epic.py stale --strict` verifies that every draft or published file cited in `evidence:` still exists where the card says it does.

[↑ Back to Top](#table-of-contents)

---

## 5. Visualizing Connections in the Knowledge Graph and Universal Search

As a knowledge base grows past dozens of notes, ideas, and bookmarks, folder browsing breaks down. The Dashboard solves navigation with two built-in discovery surfaces:

### Knowledge Graph view (**Graphs** tab)

Built automatically by `collect_repo_snapshot()` in [`framework/streams.py`](../../framework/streams.py) and rendered in [`framework/site_assets/app.js`](../../framework/site_assets/app.js) under **Graphs → Knowledge Graph**, the **Knowledge Graph** unifies every object in your repository into a single interactive map:

- **Nodes:** Epics (`epic`), Specs (`spec`), Cards (`card`), Decisions (`decision`), Watchlist / Reading-List rows (`item/...`), Markdown directory notes (`note/...`), Claims (`claim`), and Knowledge Index entries (`kg/...`).
- **Edges:** `card_of`, `spec_of`, `decision_of`, `cites_decision`, `implements_spec`, `depends_on`, `moved_to`, `related`, `supersedes` (decisions), `owned_by` (claims), plus optional `theory` relations when enabled.
- **Interactive Exploration:** Click any node to render an SVG **Incoming & Outgoing Neighborhood** diagram, jump straight to the full record or decision inspector, filter by `kind`, `stream`, or `stale only`, sort by `newest`, `oldest`, `updated`, or `alpha`, and filter live across IDs, labels, summaries, tags, and file paths.

### Universal Search (`⌘K` / `Ctrl+K` Command Palette)

Press **`⌘K`** (macOS) or **`Ctrl+K`** (Linux/Windows) from anywhere in the Dashboard to search instantly across:

- Epics, cards, bugs, deferred ideas, notes, and decisions.
- Quick navigation commands (`Open Chronology Timeline`, `Open EOS Assistant Chat`, `Filter Ready Now in Kanban`, `Switch Theme: Light / Dark`).
- Writable quick capture (`Quick Add Idea / Card / Inbox Note`, `Report New Bug`) when running `site serve --writable`.
- Zero-CDN exports (`Copy Screenshot (PNG)`, `Download SVG`, `Export Tab JSON`, `Export Tab Markdown`, `Export Full Snapshot JSON`).

[↑ Back to Top](#table-of-contents)

---

## 6. Querying Your Knowledge Base With Rolling Phased Chat

The EOS Dashboard includes a built-in **EOS Assistant Chat** backed by [`framework/eos_chat_store.py`](../../framework/eos_chat_store.py) — designed so non-coders and researchers can query an entire repository conversationally without hitting context limits or paying forced API fees.

### `$0` offline local mode or BYO-LLM

- **Default (`local`):** Uses the `$0` offline deterministic EOS engine (`eos-local`) — zero API keys, zero internet calls, instant grounded Q&A and safe action proposals.
- **Optional BYO-LLM via Settings:** Open **Settings** in the Dashboard header to select:
  - **Local ($0) servers:** **Ollama** (`http://127.0.0.1:11434/v1`) or **LM Studio** (`http://127.0.0.1:1234/v1`), each with one-click loopback **Detect Local Models**.
  - **Cloud providers:** **OpenRouter**, **OpenAI** (or OpenAI-compatible endpoints), **Anthropic Claude**, or **Google Gemini**.
- **Zero-leak secret handling:** Settings persist outside Git (`~/.eos/settings.json` globally, optional per-repo override in gitignored `.eos-chat/settings.json`) and store **only environment variable names** (such as `OPENAI_API_KEY` or `OPENROUTER_API_KEY`), never raw API keys.

### Rolling Phased Memory (never runs out of context)

Long-running knowledge bases outgrow single chat windows. EOS solves this natively:

1. **Per-phase JSONL logs:** Every turn is saved locally in gitignored `<repo>/.eos-chat/sessions/phase-NNN.jsonl`.
2. **Automatic or manual phase rollover:** When a phase approaches its soft token budget — or when you click **`+ Phase`** (`POST /api/chat/new-phase`) — EOS seals the current phase, writes a compact `phase-NNN.summary.md` handoff capsule, and opens `phase-(N+1)` carrying forward only the rolling summary.
3. **Full-text cross-phase search & RAG retrieval:** Open the **Phases** drawer or search across all prior phases (`GET /api/chat/search`) so insights from weeks ago remain immediately retrievable without bloating your active prompt.
4. **Human-gated proposals:** When running `site serve --writable`, chat suggestions that create or modify cards never execute silently — you review and click **`[Approve & Apply]`**, and active claimed-card locks (`HTTP 409`) remain strictly enforced.

[↑ Back to Top](#table-of-contents)

---

## 7. Solo Thinker to Multi-User Collaboration Through Git

EOS scales smoothly from a single person's notebook to a multi-author research or editorial group over standard Git remotes:

### Solo thinker (single or multiple devices)

- Zero invites, zero sandbox friction, and silent Cross-Session Board (`<= 1` session stays quiet).
- Sync active presence and board notes across two laptops using hidden orphan Git refs without cluttering `main`:

  ```sh
  python eos/epic.py board sync
  ```

- Run multiple AI chats simultaneously on the same knowledge base (for example, one chat organizing reading digests and another drafting an essay) — `epic.py claim` + `owns_paths` prevents them from editing the same file at once.

### Multi-user collaboration mode

- **Role-based collaboration:** Configure `leader`, `member`, `reviewer`, `contributor`, and `observer` roles; the Leader mints 10-minute invite URIs (`epic.py team invite --github <user> --role member`) and collaborators verify the repo before joining (`~/.eos/bin/eos verify-repo --strict` + `eos team join <token>`).
- **Persistent card discussions:** Leave timestamped review feedback directly inside any note, idea, or draft card using `epic.py comment <ID> --epic <PATH> --by <handle> --message "..."` (or from the Dashboard card drawer).
- **Shared vs. private views:** Keep personal scratch notes or private drafts in a `.gitignore`d directory registered in `eos/eos_local_streams.yaml` (`private: true`), and build group-safe Dashboard snapshots with `--exclude-private`.

[↑ Back to Top](#table-of-contents)

---

## 8. Copy-Paste Knowledge Base Setup and Templates

### Bootstrap a zero-code knowledge repository

```sh
mkdir my-knowledge-base
cd my-knowledge-base
git init
python /path/to/eos/scripts/install.py --destination . --with-starter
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

### Copy-paste repository configuration for a non-code KB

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

### Copy-paste Markdown note for a wiki folder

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

### Copy-paste Reading List and Bookmarks table

```markdown
# Reading List, Bookmarks & Tool Watchlist

| Item | Category | URL | Status / Verdict | Tags | Key Takeaways | Linked Card |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **How to Take Smart Notes** | Book | https://example.org/smart-notes | **Read** | notes, pkm | Evergreen atomic notes + explicit cross-links | `IDE-01` |
| **Local-First Software** | Essay | https://example.org/local-first | **Watch** | architecture, git | Plain files outlive proprietary cloud apps | `EPIC_001_IDE/IDE-02` |
```

### Launch the Dashboard and query your knowledge base

```sh
# Initialize the deferred ideas vault epic
python eos/epic.py init --epic vault/EPIC_001_IDE --id EPIC_001_IDE --title "Deferred Ideas Vault"

# Serve the writable local Dashboard (127.0.0.1 only)
python eos/epic.py site serve --port 8765 --writable

# Or build a static offline HTML site you can open or archive anywhere
python eos/epic.py site build --out .eos-site
```

[↑ Back to Top](#table-of-contents)

---

## 9. Honest Operational Boundaries

- **Git is still required (even with zero code):** `epic.py validate --strict` verifies append-only `DECISIONS.md` against `git HEAD`, and `.gitignore` enforces separation between tracked knowledge and local `.eos-chat/` / `.eos-site/` / private streams. Always run `git init` and make an initial commit.
- **`markdown_dir` and `markdown_table` are lightweight views:** `markdown_dir` files are indexed read-only into the Dashboard and Knowledge Graph; `markdown_table` supports appending new watchlist rows in `--writable` mode, while full status transitions (`deferred` → `moved`), `depends_on` DAG wiring, `History`, and `## Comments` require `_eos/work/<ID>.md` cards.
- **Large binary media:** Git-native Markdown shines for text, code snippets, diagrams, and small screenshots. Keep large PDFs, datasets, or video recordings outside raw Git history (using external URLs in `external_refs:` or Git LFS).
- **Local POSIX locking:** Concurrent multi-agent claiming (`flock`) is designed for macOS and Linux local filesystems.
- **Dashboard chat context limits:** The `$0` offline local chat mode uses deterministic keyword/snapshot retrieval over your EOS data rather than generative synthesis; configure Ollama, LM Studio, or an API-backed provider in **Settings** when you want open-ended natural-language synthesis across long Markdown notes.

---

**Related Documentation:** [EOS README](../../README.md) · [Quick Start](../../QUICKSTART.md) · [Vocabulary](../VOCABULARY.md) · [User Guide](../USER_GUIDE.md) · [Hybrid Registry Catalog Template](../../framework/eos_templates/HYBRID_REGISTRY_CATALOG.md)
