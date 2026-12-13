# SwarmCNS™ Git-Native Knowledge Factory Handbook (`KFL`, `O(N)` GraphRAG Recall & Cross-Repo Links)

Turn any repository into a **Git-native Knowledge Factory** by capturing reusable skills, architecture rules, and private data playbooks as plain Markdown cards linked directly to the code and decisions they govern. This guide is written for both agent builders seeking a clear mental model and platform engineers configuring `O(N)` semantic GraphRAG (`eos recall`) and cross-repository dependency tracking (`cns_cross_repo.py`).

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

A **Knowledge Factory** turns scattered team know-how — reusable coding workflows (*Skills*), architecture truths (*Domain Knowledge*), and internal warehouse or endpoint playbooks (*Data Access*) — into Git-versioned Markdown cards (`KFL-*`) stored alongside the code and binding decisions (`DEC-*`) they govern. Instead of letting critical operational guidance rot inside chat logs or disconnected wikis, SwarmCNS connects every knowledge card to concrete file paths (`governs:`), verification evidence, and replacement lineage (`supersedes:`).

> [!IMPORTANT]
> **Non-Destructive Guarantee:** **SwarmCNS never deletes, purges, or silently expires knowledge.** Expiration dates (`valid_until`, `ttl_days`) are strictly **non-destructive doc-rot review reminders** that flag potentially outdated guidance for human verification while preserving full Git history and `supersedes:` lineage.

Three pillars make the Knowledge Factory practical at scale:

- **Three Curated Knowledge Pillars:** Separate public or team-scoped **`skill`** checklists, versioned **`domain_knowledge`** invariants, and fail-closed private **`data_access`** playbooks so sensitive schemas never leak into shared exports.
- **Zero-Database `O(N)` GraphRAG (`eos recall`):** Combine SQLite FTS5 chunk matching, path-bucket graph edges, weighted Personalized PageRank (PPR), and empirical `ResultsLedger` outcome salience with **zero external vector database** and strict pre-walk privacy isolation.
- **Symlink-Free Cross-Repo Links (`cns_cross_repo.py`):** Express upstream dependencies across local repositories without shared databases, automated remote fetches, or private-card leakage.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Team or Role | Trigger Event | How SwarmCNS Knowledge Factory Helps | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **Platform & API Engineers** | Shipping a breaking rate-limit, auth, or schema change | Links `KFL-*` architecture cards via `governs:` to implementation files and `docs/API.md` | `eos knowledge impact` surfaces every affected spec and decision before merge; `KFL-02` supersedes `KFL-01` cleanly without losing history |
| **Agent Builders & QA Leads** | Standardizing repeatable verification or release checklists | Stores verified procedures as `knowledge_kind: skill` cards | Skills are indexed safely while Layer-1 Lean 4 gates block any attempt to weaken `framework/` safety rules |
| **Data & Analytics Teams** | Documenting warehouse tables, query playbooks, or internal endpoints | Enforces `knowledge_kind: data_access` fail-closed privacy (`visibility: private`) | Agents recall internal query guidance locally while `--exclude-private` guarantees zero leakage to collaborators |
| **Multi-Repo Microservice Teams** | Downstream app depends on a shared `core-api` contract | Declares `cross_repo_depends_on: ["core-api:S1-04"]` via `~/.eos/repos.yaml` | `validate --strict` catches cycles and depth limits locally while redacting private foreign card details |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

### Story: When Rate-Limit Policy v2 Ships

1. **Baseline Guidance (`KFL-01`):** A platform team captures its API retry contract in `KFL-01` (*"API Rate Limits & Retry Contract"*), setting `governs: ["framework/cns_control.py", "docs/API.md"]` and a 90-day doc-rot review reminder (`ttl_days: 90`).
2. **90-Day Doc-Rot Review Reminder:** Ninety days later, the scheduled `knowledge-curator-loop` runs `eos knowledge check`. Instead of deleting or hiding `KFL-01`, SwarmCNS flags a non-destructive `ttl_expired` review reminder so an engineer inspects whether the policy still matches production code.
3. **Blast-Radius Inspection (`eos knowledge impact`):** Because Rate-Limit Policy v2 is about to ship, the engineer runs `eos knowledge impact KFL-01`. SwarmCNS walks `governs:` and dependency edges and lists the exact specs, decisions, and downstream cards that cite `KFL-01`.
4. **Superseding Card & `DEC-*` Signoff (`KFL-02`):** The engineer creates `KFL-02` documenting Policy v2 with `supersedes: [KFL-01]`, attaches a binding `DEC-*` decision signoff and passing test evidence, and marks `KFL-01` as superseded via `eos knowledge flag KFL-01 --classification superseded --superseded-by KFL-02`.
5. **GraphRAG Recall & Dashboard Visibility:** When an agent later runs `eos recall "rate limit retry"`, GraphRAG redirects along the `supersedes:` chain and ranks **`KFL-02` first** alongside its fresh evidence, while **`KFL-01` remains intact** in the epic and Dashboard **Knowledge Graph** for full historical traceability.

```text
@curator -> @reviewer: KFL-01 hit its 90-day doc-rot review reminder (`ttl_expired`).
Ran `eos knowledge impact KFL-01`: affects `docs/API.md` and 2 downstream cards.
Created KFL-02 (`supersedes: [KFL-01]`) with verified test receipt + DEC-* signoff.
KFL-01 preserved in lineage; `eos recall "rate limit"` now ranks KFL-02 #1.
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Scaffold a Knowledge Card or Curator Loop

Create individual `KFL-*` cards with `epic.py new --template knowledge-card`, or apply the 4-card `knowledge-curator-loop` blueprint (scheduled scan, flag triage, curate and supersede, and `DEC-*` signoff):

```sh
# 1. Create a single domain_knowledge card in an epic
python3 eos/epic.py new KFL-01 --epic specs/EPIC_001_KFL --template knowledge-card --var topic="API Rate Limits" --var knowledge_kind=domain_knowledge

# 2. Or scaffold the full 4-card knowledge-curator-loop blueprint
python3 eos/epic.py blueprint apply knowledge-curator-loop --epic specs/EPIC_001_KFL --var scope_label="Core API"
```

### Step 2: Run Non-Destructive Doc-Rot & Blast-Radius Checks

Audit review reminders (`ttl_expired` / `stale_governance`) and inspect downstream impact before changing a governing card:

```sh
# 1. Audit TTL review reminders and stale governance across an epic
python3 eos/epic.py knowledge check --epic specs/EPIC_001_KFL --json

# 2. Trace downstream blast radius before modifying a governing card
python3 eos/epic.py knowledge impact KFL-01 --epic specs/EPIC_001_KFL --json
```

### Step 3: Flag Outdated Knowledge & Record `supersedes:` Lineage

Preserve history while pointing agents to the replacement card (`KFL-02`):

```sh
# Flag superseded guidance cleanly with explicit replacement lineage
python3 eos/epic.py knowledge flag KFL-01 --classification superseded --superseded-by KFL-02 --reason "Replaced by v2 rate-limit policy" --epic specs/EPIC_001_KFL --json
```

### Step 4: Query Repository Knowledge at `O(N)` Scale with `eos recall`

Use GraphRAG recall with `--exclude-private` when sharing context and tune `--graph-weight` to balance lexical matches against graph proximity:

```sh
# 1. Query GraphRAG recall with tuned graph weight and strict private exclusion
python3 eos/epic.py recall "oauth token refresh" --graph-weight 0.45 --exclude-private --limit 12 --json

# 2. Disable 45-day recency decay when researching older standing architecture
python3 eos/epic.py recall "migration invariant" --no-decay --limit 10
```

### Step 5: Register Local Repositories for Cross-Repo Dependency Links

Declare local repo paths in `~/.eos/repos.yaml` (real non-symlink directories), reference upstream cards with `cross_repo_depends_on:`, and validate cleanly:

```yaml
repos:
  core-api:
    path: /path/to/core-api
    default_branch: main
  shared-specs:
    path: /path/to/shared-specs
    visibility: public
```

Cards in a downstream repository can then reference `core-api:S1-04` (or `core-api/EPIC_002_API:S1-04`) under `cross_repo_depends_on:` and verify status via `epic.py validate --strict`.

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### The Three Knowledge Factory Pillars (`KFL`)

SwarmCNS organizes curated institutional knowledge into three distinct pillars (`knowledge_kind`), stored as plain Markdown cards under the **`KFL`** stage alongside **`DEC`** decision gates:

| Pillar (`knowledge_kind`) | What It Captures | Default Visibility | Governance Protection |
| :--- | :--- | :--- | :--- |
| **`skill`** | Verified reusable workflows, prompts, and tool checklists | Public (or team-scoped) | **Layer-1 immutable** (`cns_skills.index_knowledge_skills()` + `KnowledgeCurationGateMatrix.lean` block edits to `framework/` safety walls) |
| **`domain_knowledge`** | Architecture invariants, API contracts, empirical findings, and product rules | Public or Private | Tracked via `governs:`, `ttl_days` / `valid_until`, and `supersedes:` chains |
| **`data_access`** | Warehouse schemas, query playbooks, internal endpoints, and access policies | **Fail-closed `visibility: private`** | Blocked from public exports and `exclude_private=True` surfaces by `evaluate_knowledge_curation_gate()` |

### Templates, Blueprints & Governance Drift (`ttl_expired`, `stale_governance`, `impact`)

SwarmCNS tracks freshness and downstream blast radius mechanically without ever deleting knowledge. Dedicated `KFL` / `DEC` templates include `knowledge-card`, `knowledge-flag`, `decision-gate`, and `human-gate`, paired with the **`knowledge-curator-loop`** blueprint (`4` cards: scheduled scan → flag triage → curate & supersede → `DEC-*` signoff).

- **Check freshness & stale governance (`eos knowledge check`):** Evaluates `ttl_expired()` (cards past `valid_until` or `ttl_days` review reminders) and `stale_governance()` (cards whose upstream `governs:` targets or cited decisions were superseded or refuted).
- **Flag candidate or stale knowledge (`eos knowledge flag`):** Creates or marks a `KFL` review flag (`stale_governance`, `ttl_expired`, `superseded`, or `candidate`) with optional `--superseded-by`.
- **Trace downstream impact (`eos knowledge impact <ID>`):** Walks `governs:` and dependency edges to list every card, decision, or spec affected if a knowledge card changes or passes its review window.

#### Example `KFL-*` Card Front Matter

```yaml
---
id: KFL-01
title: "API Rate Limits & Retry Contract"
stage: KFL
status: done
knowledge_kind: domain_knowledge   # skill | domain_knowledge | data_access
governs:
  - "framework/cns_control.py"
  - "docs/API.md"
valid_until: "2027-12-31"
ttl_days: 90
supersedes: []
evidence:
  - "tests/test_control_plane_and_chat.py"
---
```

#### Options Reference (`epic.py knowledge flag`)

| Flag | Values / Type | Purpose |
| :--- | :--- | :--- |
| `--classification` | `outdated \| contradicted \| superseded \| low_salience` | Required reason category recorded by the knowledge curation gate |
| `--superseded-by` | Card ID(s) | Links the newer replacement `KFL-*` card (required when superseding) |
| `--reason` | `str` | Concise rationale appended to the audit trail |
| `--confirm` | boolean flag | Explicit human confirmation required for permanent archival transitions |

### `O(N)` Large-Graph Semantic GraphRAG (`eos recall` Schema v2)

As repositories grow to thousands of cards, specs, and decisions, naive pairwise graph construction (`O(N^2)`) becomes too slow. SwarmCNS `v1.9.0` upgrades `framework/cns_recall.py` to **`SCHEMA_VERSION = 2`**, keeping indexing and retrieval fast at large-repo scale with **zero external vector database**:

- **Path-Bucket Index (`_build_owns_paths_edges_bucketed`):** Replaces `O(N^2)` pairwise `owns_paths` overlap scanning with an inverted exact-path and directory-prefix bucket index (`MAX_PATH_BUCKET_DEGREE = 16`), building edges in **`O(N)` time**.
- **Chunked Document Tables (`doc_chunks` / `doc_chunks_private`):** Splits long specs and decisions into bounded chunks (`MAX_DOC_CHUNKS = 64`) stored inside separate public and private FTS5 tables (`fts_public` vs. `fts_private` + `doc_chunks` vs. `doc_chunks_private`) with indexed edge tables (`idx_edges_src`, `idx_edges_dst`).
- **Pre-Redirection `is_private = 0` Stripping:** When `exclude_private=True`, SwarmCNS strips **all private vertices and incident edges BEFORE chunk FTS, BEFORE weighted bounded Personalized PageRank (PPR), BEFORE `supersedes:` terminal-head redirection, and BEFORE 2-hop BFS bridges**. A public card can never jump through an intermediate private node or silently redirect onto a private superseding head.

### Weighted PPR, Tombstone Salience & `--graph-weight`

`eos recall` blends lexical BM25 + chunk matches, graph proximity, and empirical outcome salience in one deterministic query:

- **Weighted Bounded PPR (`_run_weighted_ppr`):** Runs bounded Personalized PageRank (`DEFAULT_PPR_ALPHA = 0.85`, `DEFAULT_PPR_MAX_ITERS = 15`) seeded from top FTS anchors over public-only graph edges (`depends_on`, `supersedes`, `governs`, `owns_paths`, `related`).
- **`ResultsLedger` Tombstone Salience:** Integrates `.eos-local/results_ledger.json` outcome salience — boosting verified wins while penalizing `tombstoned_by_rollback` or failed approaches (`_compute_doc_salience`).
- **Tunable `--graph-weight` (`DEFAULT_GRAPH_WEIGHT = 0.35`):** Control how strongly graph proximity influences ranking (`0.0` for pure lexical/recency, `1.0` for heavy structural traversal). Pass `--no-decay` to disable the 45-day recency decay when researching older standing architecture.

### Cross-Repo Dependency Links (`cns_cross_repo.py`)

Multi-repo teams can express explicit cross-repository card dependencies (`cross_repo_depends_on`) without creating a shared database or granting write access across repositories:

- **Canonical Ref Syntax:** Reference upstream cards using `<repo-slug>:<CARD_ID>` (or `<repo-slug>/<EPIC_ID>:<CARD_ID>`) validated by `parse_cross_repo_ref()`.
- **Symlink-Free Local Registry (`load_user_repo_registry`):** Resolves `<repo-slug>` strictly from your local user registry (`~/.eos/repos.yaml` or `~/.eos/repos.json`, verified symlink-free and never auto-fetching remote URLs).
- **Cycle, Max-Depth & Privacy Enforcement (`CrossRepoLinkGateMatrix.lean`):** `detect_cross_repo_cycles()` catches cross-repo dependency cycles and excessive chain depth during `epic.py validate --strict`, while `evaluate_cross_repo_link_gate()` blocks leaking private foreign card titles or bodies into public repositories (`_is_foreign_card_private()`).

### Privacy & Layer-1 Immutability Guarantees

- **Zero private-to-public leakage:** `data_access` cards fail closed unless `visibility: private`, `eos recall --exclude-private` strips private vertices before every graph walk, and cross-repo links redact private foreign summaries.
- **Zero Layer-1 weakening:** Knowledge curation (`evaluate_knowledge_curation_gate()`, `KnowledgeCurationGateMatrix.lean`) blocks any `KFL` card from modifying `Layer 0` / `Layer 0.5` constitutional files or bypassing `cns_skills` verification receipts.
- **MCP Read-Tier Coverage:** `cns_cross_repo_status` and `cns_recall_related` are available across `readonly`, `owner_readonly`, `cos`, and `full` MCP profiles with strict `exclude_private` parity.

### Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| `data_access` card rejected by `validate` | `visibility: private` missing on sensitive data playbook | Add `visibility: private` to card front matter and keep out of tracked exports |
| `eos knowledge check` flags `ttl_expired` | Card passed `valid_until` or `ttl_days` review window | Review evidence, create superseding `KFL-*` card with `supersedes:`, or renew TTL |
| Cross-repo ref fails to resolve | Missing entry in `~/.eos/repos.yaml` or symlinked path | Register a real non-symlink local path in `~/.eos/repos.yaml` |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Knowledge Base & Non-Code Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)** — Running SwarmCNS on zero-code repos, Deferred Ideas, and Knowledge Graphs.
- **[Hybrid Recall, `wake_on:` Triggers & Bake-Off Handbook](RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)** — Core dual-table FTS5 recall and conditional triggers.
- **[Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)** — `DEC-*` blocking decisions, `L0..L4` envelope, and Policy Studio.
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — All `28` card templates and `19` loop blueprints.
- **[CRM & Business Operations Handbook](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** — Custom streams, partner/investor CRM, and private stream isolation.

[↑ Back to Top](#table-of-contents)
