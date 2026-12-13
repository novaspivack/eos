# SwarmCNS™ Knowledge Base and Non-Code Collaboration Handbook

Use SwarmCNS as an open-ended, Git-native knowledge operating system for repositories with zero application code—managing deferred ideas, reading lists, watchlists, editorial pipelines, and shared wikis in plain Markdown alongside the local Dashboard, Knowledge Graph, and Rolling Phased Chat.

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

Nothing in core SwarmCNS requires compilers, test suites, or application source code. Built on pure **Python 3.10+ stdlib + `PyYAML`** over Git-versioned Markdown and YAML files, SwarmCNS turns any plain-Markdown folder—a personal second brain, a lab wiki, a reading list, an editorial calendar, or a tool watchlist—into a structured, graph-connected workspace with a zero-CDN local **SwarmCNS Dashboard**, instant **`⌘K` / `Ctrl+K` Universal Search**, an interactive **Knowledge Graph**, and **Rolling Phased Chat** (`$0` offline or bring-your-own model).

### What Problem It Solves

Non-code knowledge typically fractures across disconnected notes apps, stale spreadsheets, and forgotten chat threads. Good ideas get lost in flat `IDEAS.md` files without revisit triggers, bookmarks lack links to active projects, and long-running chats run out of context—while migrating everything into proprietary databases risks vendor lock-in. SwarmCNS indexes your existing Markdown folders and tables in place while giving substantial ideas and editorial milestones real Git provenance.

### Who It Is For

- **Researchers, writers, and analysts** organizing literature digests, reading lists, watchlists, and long-form editorial pipelines.
- **Non-developers and solo thinkers** who want a plain-text second brain synced cleanly across devices via Git without SaaS fees.
- **Cross-functional teams** connecting everyday notes and deferred ideas to formal institutional knowledge or partner pipelines.

### How Non-Code Knowledge Bases Pair With Knowledge Factory & CRM

SwarmCNS keeps everyday knowledge curation cleanly separated from—yet directly linkable to—its two specialized sibling workflows:

- **Everyday Notes & Deferred Ideas (this handbook):** Capture raw sparks (`IDE-*`), standing literature notes (`NOT-*`), Markdown directories (`markdown_dir`), GFM reading/watchlist tables (`markdown_table`), and editorial tracks (`EPIC_...`) in open-ended plain Markdown.
- **Pairing with [Git-Native Knowledge Factory](KNOWLEDGE_FACTORY_HANDBOOK.md):** When insights mature into authoritative team rules, reusable AI skills, or warehouse query playbooks, graduate them into formal `KFL` cards (`knowledge-card`, `ttl_days` / `valid_until` expiration, `governs:` blast-radius links, `supersedes:` lineage, `DEC` decision gates, and `O(N)` GraphRAG `cns recall`).
- **Pairing with [CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md):** When knowledge tracking crosses into partner/investor pipelines, outreach follow-ups, or confidential deal notes, keep those records in dedicated `CRM` streams (or gitignored `cns/cns_local_streams.yaml` with `private: true`) while linking relevant research notes or epics by ID.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Scenario | Trigger | Practical Outcome |
| :--- | :--- | :--- |
| **Deferred Ideas Vault (`EPIC_001_IDE`)** | A promising idea arises mid-project that isn't ready for implementation | Captures an `IDE-*` card with tags and revisit triggers, then promotes cleanly via `status: moved` (`--moved-to`) without losing Git provenance |
| **Lab Wiki & Literature Digests** | Indexing existing `wiki/` Markdown notes alongside structured reading notes | `markdown_dir` indexes existing files without renaming them, while `stage: NOT` cards track `## History` and `## Comments` |
| **Reading Lists & Tool Watchlists** | Tracking books, papers, and ecosystem tools (`WATCHLIST.md`, `READING_LIST.md`) | `markdown_table` turns every table row into a searchable Knowledge Graph node; Dashboard **`+ Quick Add`** appends rows directly |
| **Editorial & Book Pipelines (`EPIC_003_EDT`)** | Coordinating an essay, whitepaper, or curriculum across outline → draft → sign-off | Runs multi-stage cards (`S1-01`..`S5-01`), pauses for editorial tone approval (`--awaiting owner`), and validates evidence files (`stale --strict`) |
| **Graduate to Knowledge Factory or CRM** | A wiki note becomes a governing engineering rule or links to a partner pilot | Graduates governing specs into `KFL` / `DEC` cards ([Knowledge Factory](KNOWLEDGE_FACTORY_HANDBOOK.md)) or cross-links confidential deal threads in [CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md) |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose a research writer maintains a Git-backed knowledge vault (`knowledge-vault`) across solo notes, a reading list, and an editorial track:

1. **Index existing notes & capture an idea:** `cns/cns_repo_config.yaml` registers `wiki/` (`markdown_dir`), `READING_LIST.md` (`markdown_table`), `vault/EPIC_001_IDE` (`epic_stream`), and `projects/` (`epics_dir`). The writer captures `IDE-01` (*"Interactive Glossary Export for Onboarding"*) with `status: deferred` and logs *"How to Take Smart Notes"* in `READING_LIST.md` referencing `IDE-01`.
2. **Explore connections & query past notes:** Opening the local Dashboard (`epic.py site serve --writable`), the writer presses `⌘K` to jump to `IDE-01`, inspects its SVG **Incoming & Outgoing Neighborhood** in **Graphs → Knowledge Graph**, and asks **SwarmCNS Assistant Chat** across prior phases (`GET /api/chat/search`) what spacing research already landed.
3. **Promote the idea without losing history:** Once approved by decision `D-20261124-02`, the writer creates the active editorial card inside `EPIC_003_EDT`, runs `epic.py status IDE-01 moved --moved-to EPIC_003_EDT/S1-01`, and updates the Master Catalog. Both the DAG and Knowledge Graph draw a `moved_to` edge from `IDE-01` to the active card.
4. **Graduate rules & isolate partner notes:** As the glossary guidelines stabilize into an organization-wide standard, the team promotes the canonical spec into a `KFL` card with a 90-day TTL in the [Git-Native Knowledge Factory](KNOWLEDGE_FACTORY_HANDBOOK.md), while keeping confidential publisher outreach isolated in a gitignored private stream via [CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md).

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Initialize a Zero-Code Git Repository & `.gitignore`

Create a Git repository, install SwarmCNS with the starter workspace, and add `.gitignore` rules for generated local state:

```sh
# 1. Create and initialize a Git repository
mkdir my-knowledge-base
cd my-knowledge-base
git init

# 2. Install SwarmCNS with the starter workspace
python3 /path/to/swarmcns/scripts/install.py --destination . --with-starter
```

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

### Step 2: Configure Streams in `cns/cns_repo_config.yaml`

Point SwarmCNS at your editorial projects, deferred ideas vault, reading/watchlist tables, and Markdown directories without renaming existing files:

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
tool_path: cns/epic.py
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

### Step 3: Create Deferred Ideas, Notes, Reading Lists & Watchlists

Initialize the Deferred Ideas Vault, capture tagged `IDE-*` or `NOT-*` cards, or copy-paste plain-Markdown notes and tables:

```sh
# 1. Initialize the deferred ideas vault epic
python3 cns/epic.py init --epic vault/EPIC_001_IDE --id EPIC_001_IDE --title "Deferred Ideas Vault"

# 2. Create a tagged deferred idea card with a related epic reference
python3 cns/epic.py new IDE-01 \
  --epic specs/deferred/EPIC_001_IDE \
  --title "Interactive Glossary Export for Onboarding" \
  --stage IDE \
  --status deferred \
  --tags documentation onboarding \
  --related EPIC_002_DOC/S1-01 \
  --scope "Generate a single-page printable glossary when onboarding new team members."

# 3. Create a standing literature-digest note card with external URL and topic tags
python3 cns/epic.py new NOT-01 \
  --epic specs/notes/EPIC_002_NOT \
  --title "Literature Digest: Spaced Repetition Systems" \
  --stage NOT \
  --tags learning memory-systems \
  --external-refs "https://example.org/paper" \
  --scope "Summary of spacing intervals and retrieval practice benchmarks."
```

**Copy-paste Markdown note (`wiki/spaced-repetition.md`):**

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

**Copy-paste reading list & watchlist table (`READING_LIST.md`):**

```markdown
# Reading List, Bookmarks & Tool Watchlist

| Item | Category | URL | Status / Verdict | Tags | Key Takeaways | Linked Card |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **How to Take Smart Notes** | Book | https://example.org/smart-notes | **Read** | notes, pkm | Evergreen atomic notes + explicit cross-links | `IDE-01` |
| **Local-First Software** | Essay | https://example.org/local-first | **Watch** | architecture, git | Plain files outlive proprietary cloud apps | `EPIC_001_IDE/IDE-02` |
```

### Step 4: Launch the Dashboard, Promote Ideas & Verify Editorial Pipelines

Serve the writable local Dashboard (or build a static offline HTML site), promote approved ideas via `status: moved`, and verify editorial evidence paths:

```sh
# 1. Serve the writable local Dashboard (127.0.0.1 only)
python3 cns/epic.py site serve --port 8765 --writable

# 2. Or build a static offline HTML site you can open or archive anywhere
python3 cns/epic.py site build --out .cns-site

# 3. Promote a deferred idea cross-epic without losing provenance
python3 cns/epic.py status IDE-01 moved \
  --epic specs/deferred/EPIC_001_IDE \
  --moved-to EPIC_016_OBS/S2-01 \
  --note "Promoted to active epic per D-20261124-02"

# 4. Escalate an editorial draft card for human approval and verify cited evidence files exist
python3 cns/epic.py status S4-01 blocked --epic specs/EPIC_003_EDT --awaiting owner --question "Approve final tone?" --note "Ready for editorial review"
python3 cns/epic.py stale --strict
```

### Step 5: Sync Across Devices or Collaborate With Teammates

Sync solo devices over hidden orphan Git refs (`board sync`) or invite teammates with out-of-repo safety verification:

```sh
# 1. Solo multi-device / multi-chat sync without touching main
python3 cns/epic.py board sync

# 2. Team Leader: mint a 10-minute invite URI for a collaborator
python3 cns/epic.py team invite --github alice-dev --role member --handle alice

# 3. Collaborator: verify repo safety out-of-repo first, then join
~/.cns/bin/cns verify-repo --strict --repo /path/to/shared-kb
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/shared-kb

# 4. Leave a persistent timestamped comment on a shared note or draft card
python3 cns/epic.py comment NOT-01 --epic specs/notes/EPIC_002_NOT --by alice --message "Added 2026 citation"
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Stream Kinds & Indexing Behavior (`framework/streams.py`)

[`framework/streams.py`](../../framework/streams.py) unifies multiple plain-Markdown formats into one Dashboard and Knowledge Graph via `streams:` in `cns/cns_repo_config.yaml`:

| Stream `kind` | Best For | How SwarmCNS Indexes It |
| :--- | :--- | :--- |
| `epic_stream` | **Deferred Ideas** (`EPIC_001_IDE`), **Standing Notes** (`EPIC_002_NOT`), **Watchlists** (`EPIC_003_WCH`) | Full SwarmCNS cards (`_cns/work/<ID>.md`) with tags, statuses, `related`, `external_refs`, `## History`, and `## Comments` |
| `markdown_dir` | **Team Wikis**, **Reading Notes**, **Research Digests**, **Essays** | Scans all `*.md` files (or custom `glob:`) in a folder; reads optional YAML front matter (`title`, `tags`, `status`, `owner`), headings, excerpts, and any card or `D-YYYYMMDD-NN` decision IDs mentioned |
| `markdown_table` | **Reading Lists**, **Bookmarks / Knowledge Sites**, **Tool Watchlists** | Parses every GFM Markdown table in a file; turns each row into a searchable item and Knowledge Graph node, extracting status/verdict, tags, URLs, card refs, and decision IDs |
| `epics_dir` | **Editorial Pipelines**, **Book Chapters**, **Grant/Curriculum Tracks** | Discovers all `EPIC_<EEE>_<XXX>` projects under a folder (`specs/epics` or `projects/`) with full dependency DAGs |
| `knowledge_index` | **Large Cross-Referenced Archives** | Reads a sharded SHA-256 index created by `knowledge.py inventory` (up to `max_nodes`, default `400`) |

You do **not** have to migrate existing Markdown folders into SwarmCNS cards to browse them in the Dashboard: pointing a `markdown_dir` stream at `wiki/` or a `markdown_table` stream at `BOOKMARKS.md` indexes them in place without renaming a single file.

### Deferred Idea Lifecycle & Provenance Rules (`moved` & `dropped`)

SwarmCNS models ideas using the **Hybrid Registry Epic** pattern ([User Guide](../USER_GUIDE.md) and [`framework/cns_templates/HYBRID_REGISTRY_CATALOG.md`](../../framework/cns_templates/HYBRID_REGISTRY_CATALOG.md)):

- **One Master Catalog (`README.md`):** Lives inside your ideas epic (`EPIC_001_IDE`) holding a scannable summary table plus a *Quick-Capture Parking Lot* for tiny one-line sparks.
- **One compact card per substantial idea:** Stored at `_eos/work/IDE-01.md` (or `D-01.md`) with `stage: IDE` (or legacy `D`), `status: deferred`, searchable `tags`, optional `related`, and a concrete **revisit trigger** under `## Remaining`. You can also tell an agent *"Card this idea"* in plain English or click **`+ Quick Add` → `New Deferred Idea Card`** in `--writable` mode.
- **Cross-epic promotion (`status: moved`):** `moved` is enforced cross-epic only (`epic.py validate` refuses `moved` pointing within the same epic). Downstream cards depending on a moved card continue resolving cleanly through `moved_to` (up to `MAX_MOVED_HOPS = 5`), and both the **DAG** and **Knowledge Graph** draw a `moved_to` edge from the original idea to the active card. Update the `Promoted / Target` cell in `README.md` and run `epic.py checkpoint` on both epics.
- **Rejected ideas (`status: dropped`):** Never delete a rejected idea card; mark it `status: dropped` with the rationale recorded in `## History` or `_cns/DECISIONS.md`.

### Notes, Watchlists, Editorial Pipelines & Knowledge Factory / CRM Pairing

- **Research Notes (`markdown_dir` & `stage: NOT`):** Plain Markdown notes in `wiki/` or `notes/` have card IDs and `D-YYYYMMDD-NN` references extracted automatically; `NOT-<slug>` cards add formal `## History`, `## Comments`, `related:`, and `epic.py ledger` support.
- **Bookmarks & Watchlists (`markdown_table` & `stage: WCH`):** Keep a curated `BOOKMARKS.md`, `READING_LIST.md`, or [`framework/cns_templates/WATCHLIST.md`](../../framework/cns_templates/WATCHLIST.md) with *Status / Verdict* (`Watch`, `Selective Borrow`, `Ignore`), *What to Watch For*, and *Trigger to Re-Evaluate*. In `--writable` Dashboard mode, **`+ Quick Add` → `Add Watchlist Row`** appends rows directly to your configured `markdown_table` stream without opening an editor.
- **Editorial Pipelines (`EPIC_003_EDT`):** Model long-form writing across `S1-01` (Outline & thesis, `spec: drafts/outline.md`), `S2-01` (Source research & citations, `depends_on: [S1-01]`), `S3-01` (First complete draft, `evidence: [drafts/article.md]`), `S4-01` (Editorial approval gate), and `S5-01` (Publication checklist & archive).
- **Graduating to Knowledge Factory vs. CRM & Business Operations:**
  - Promote evergreen team rules, reusable skills, or private data-access playbooks into `KFL` cards (`knowledge-card`, `ttl_days` / `valid_until`, `governs:`, `supersedes:`, `DEC` gates) via the [Git-Native Knowledge Factory Handbook](KNOWLEDGE_FACTORY_HANDBOOK.md).
  - Route partner outreach, investor pipelines, and confidential call dossiers into `CRM` streams or gitignored `cns/cns_local_streams.yaml` (`private: true`) via [CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md).

### Knowledge Graph Layers & Command Palette Exports

Built by `collect_repo_snapshot()` in [`framework/streams.py`](../../framework/streams.py) and rendered in [`framework/site_assets/app.js`](../../framework/site_assets/app.js) under **Graphs → Knowledge Graph**:

| Graph Layer | Included Elements |
| :--- | :--- |
| **Nodes** | Epics (`epic`), Specs (`spec`), Cards (`card`), Decisions (`decision`), Watchlist / Reading-List rows (`item/...`), Markdown directory notes (`note/...`), Claims (`claim`), and Knowledge Index entries (`kg/...`) |
| **Edges** | `card_of`, `spec_of`, `decision_of`, `cites_decision`, `implements_spec`, `depends_on`, `moved_to`, `related`, `supersedes` (decisions), `owned_by` (claims), plus optional `theory` relations when enabled |
| **Interactive exploration** | Click any node to view its SVG **Incoming & Outgoing Neighborhood** diagram, open its card or decision inspector, filter by `kind`, `stream`, or `stale only`, sort by `newest`, `oldest`, `updated`, or `alpha`, and filter live across IDs, labels, summaries, tags, and paths |

- **Universal Search (`⌘K` / `Ctrl+K`):** Jump across epics, cards, bugs, deferred ideas, notes, and decisions; run quick commands (`Open Chronology Timeline`, `Open SwarmCNS Assistant Chat`, `Filter Ready Now in Kanban`, `Switch Theme: Light / Dark`) or quick-capture actions (`Quick Add Idea / Card / Inbox Note`, `Report New Bug`) in `--writable` mode; and export zero-CDN views (`Copy Screenshot (PNG)`, `Download SVG`, `Export Tab JSON`, `Export Tab Markdown`, `Export Full Snapshot JSON`).

### Rolling Phased Chat Architecture (`framework/cns_chat_store.py`)

- **`$0` Offline Local Mode vs. BYO-LLM:** Default `local` mode runs the `$0` offline deterministic engine (`eos-local`). Via Dashboard **Settings**, optionally connect local `$0` servers (**Ollama** at `http://127.0.0.1:11434/v1` or **LM Studio** at `http://127.0.0.1:1234/v1` with one-click **Detect Local Models**) or cloud providers (**OpenRouter**, **OpenAI** / compatible endpoints, **Anthropic Claude**, or **Google Gemini**).
- **Zero-leak secret handling:** Settings persist outside Git (`~/.cns/settings.json` globally, optional per-repo override in gitignored `.cns-chat/settings.json`) and store **only environment variable names** (such as `OPENAI_API_KEY` or `OPENROUTER_API_KEY`), never raw API keys.
- **Per-phase logs & rolling rollover:** Turns append to `<repo>/.cns-chat/sessions/phase-NNN.jsonl`. When a phase nears its soft token budget—or when you click **`+ Phase`** (`POST /api/chat/new-phase`)—SwarmCNS seals the phase, writes `phase-NNN.summary.md`, and carries only the rolling summary into `phase-(N+1)` while keeping all history searchable in the **Phases** drawer (`GET /api/chat/search`).
- **Human-gated proposals:** In `site serve --writable`, chat suggestions never mutate cards silently—you review and click **`[Approve & Apply]`**, while active claimed-card locks (`HTTP 409`) remain strictly enforced.

### Multi-Device & Multi-User Git Collaboration Model

- **Solo Thinker:** Zero invites and zero sandboxes required; the Cross-Session Board stays silent when `<= 1` session is active. Sync presence and notes across devices via hidden orphan Git refs (`epic.py board sync`), and claim cards with `owns_paths` when running parallel AI chats.
- **Multi-User Mode:** Supports `leader`, `member`, `reviewer`, `contributor`, and `observer` roles, 10-minute invite URIs (`epic.py team invite`), out-of-repo verification (`cns verify-repo --strict`), persistent timestamped card comments (`epic.py comment`), and gitignored personal scratch notes in `cns/cns_local_streams.yaml` (`private: true`) filtered out of shared exports with `--exclude-private`.

### Honest Operational Boundaries

- **Git is still required (even with zero code):** `epic.py validate --strict` verifies append-only `DECISIONS.md` against `git HEAD`, and `.gitignore` separates tracked knowledge from `.cns-chat/`, `.cns-site/`, and private streams. Always run `git init` and make an initial commit.
- **`markdown_dir` and `markdown_table` are lightweight views:** `markdown_dir` files are indexed read-only into the Dashboard and Knowledge Graph. `markdown_table` supports appending new watchlist rows in `--writable` mode, while full status transitions (`deferred` → `moved`), `depends_on` wiring, `History`, and `## Comments` require `_cns/work/<ID>.md` cards.
- **Large binary media:** Git-native Markdown shines for text, code snippets, diagrams, and small screenshots. Keep large PDFs, datasets, or video recordings outside raw Git history (using external URLs in `external_refs:` or Git LFS).
- **Local POSIX locking:** Concurrent multi-agent claiming (`flock`) is designed for macOS and Linux local filesystems.
- **Dashboard chat context limits:** The `$0` offline local chat mode uses deterministic keyword and snapshot retrieval over your SwarmCNS data rather than generative synthesis; configure Ollama, LM Studio, or an API-backed provider in **Settings** when you want open-ended synthesis across long Markdown notes.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Git-Native Knowledge Factory Handbook](KNOWLEDGE_FACTORY_HANDBOOK.md)** — Graduating mature guidance into `KFL` cards, `DEC` gates, `ttl_days` expiration, and `O(N)` GraphRAG `cns recall`.
- **[CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** — Managing partner/investor pipelines and gitignored private streams.
- **[Research & Theory Handbook](RESEARCH_AND_THEORY_HANDBOOK.md)** — Tracking hypotheses, derivations, and SHA-256 bound claims with `--with-module theory`.
- **[Autonomous Bot Fleet & Company Ops Handbook](AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)** — Coordinating multi-bot non-code company operations on a private Git-backed repo.
- **[Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)** — Collaborating across devices and teammates with zero central server.
- **[SwarmCNS README](../../README.md)** · **[Quick Start](../../QUICKSTART.md)** · **[User Guide](../USER_GUIDE.md)** · **[FAQ](../FAQ.md)** · **[Vocabulary](../VOCABULARY.md)**
- **[Hybrid Registry Catalog Template](../../framework/cns_templates/HYBRID_REGISTRY_CATALOG.md)** · **[Security Model](../../SECURITY.md)**

[↑ Back to Top](#table-of-contents)
