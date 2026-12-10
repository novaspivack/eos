# EOS Git-Native Knowledge Factory Handbook (`KFL`, `O(N)` GraphRAG Recall & Cross-Repo Links)

This handbook explains how to turn any repository into a **Git-Native Knowledge Factory** — curating *Skills*, *Domain Knowledge*, and *Data Access Guidance* with explicit `governs:` edges, expiration TTLs (`ttl_days` / `valid_until`), and `supersedes:` lineage (`KFL` / `DEC`), querying large repositories at **`O(N)` scale** with **`eos recall` (`SCHEMA_VERSION = 2` GraphRAG)**, and tracking **Cross-Repo Dependency Links (`eos_cross_repo.py`)** cleanly across multiple local repositories.

## Table of Contents

1. [The Three Knowledge Factory Pillars (`KFL`)](#1-the-three-knowledge-factory-pillars-kfl)
2. [Templates, Blueprints & Governance Drift (`ttl_expired`, `stale_governance`, `impact`)](#2-templates-blueprints--governance-drift-ttl_expired-stale_governance-impact)
3. [`O(N)` Large-Graph Semantic GraphRAG (`eos recall` Schema v2)](#3-on-large-graph-semantic-graphrag-eos-recall-schema-v2)
4. [Weighted PPR, Tombstone Salience & `--graph-weight`](#4-weighted-ppr-tombstone-salience----graph-weight)
5. [Cross-Repo Dependency Links (`eos_cross_repo.py`)](#5-cross-repo-dependency-links-eos_cross_repopy)
6. [Privacy & Layer-1 Immutability Guarantees](#6-privacy--layer-1-immutability-guarantees)
7. [Related Documentation](#7-related-documentation)

---

## 1. The Three Knowledge Factory Pillars (`KFL`)

EOS organizes curated institutional knowledge into three distinct pillars (`knowledge_kind`), stored as plain Markdown cards under the **`KFL`** stage alongside **`DEC`** decision gates:

| Pillar (`knowledge_kind`) | What It Captures | Default Visibility | Governance Protection |
| :--- | :--- | :--- | :--- |
| **`skill`** | Verified reusable workflows, prompts, and tool checklists | Public (or team-scoped) | **Layer-1 immutable** (`eos_skills.index_knowledge_skills()` + `KnowledgeCurationGateMatrix.lean` block edits to `framework/` safety walls) |
| **`domain_knowledge`** | Architecture invariants, API contracts, empirical findings, and product rules | Public or Private | Tracked via `governs:`, `ttl_days` / `valid_until`, and `supersedes:` chains |
| **`data_access`** | Warehouse schemas, query playbooks, internal endpoints, and access policies | **Fail-closed `visibility: private`** | Blocked from public exports and `exclude_private=True` surfaces by `evaluate_knowledge_curation_gate()` |

[↑ Back to Top](#table-of-contents)

---

## 2. Templates, Blueprints & Governance Drift (`ttl_expired`, `stale_governance`, `impact`)

Knowledge decays silently unless freshness and downstream blast radius are tracked mechanically. EOS ships dedicated `KFL` / `DEC` templates (`knowledge-card`, `knowledge-flag`, `decision-gate`, `human-gate`) and the **`knowledge-curator-loop`** blueprint (`4` cards: scheduled scan → flag triage → curate & supersede → `DEC-*` signoff).

### Curation & Impact Commands (`epic.py knowledge`)

- **Check freshness & stale governance (`eos knowledge check`):** Evaluates `ttl_expired()` (cards past `valid_until` or `ttl_days`) and `stale_governance()` (cards whose upstream `governs:` targets or cited decisions were superseded or refuted).
- **Flag candidate or stale knowledge (`eos knowledge flag`):** Creates or marks a `KFL` review flag (`stale_governance`, `ttl_expired`, `superseded`, or `candidate`) with optional `--superseded-by`.
- **Trace downstream impact (`eos knowledge impact <ID>`):** Walks `governs:` and dependency edges to list every card, decision, or spec affected if a knowledge card changes or expires.

```sh
# 1. Scaffold a Knowledge Card or full Knowledge Curator Loop
python3 eos/epic.py new KFL-01 --epic specs/EPIC_001_KFL --template knowledge-card --var topic="API Rate Limits" --var knowledge_kind=domain_knowledge
python3 eos/epic.py blueprint apply knowledge-curator-loop --epic specs/EPIC_001_KFL --var scope_label="Core API"

# 2. Audit TTL expiration and stale governance across an epic
python3 eos/epic.py knowledge check --epic specs/EPIC_001_KFL --json

# 3. Inspect downstream blast radius before modifying a governing knowledge card
python3 eos/epic.py knowledge impact KFL-01 --epic specs/EPIC_001_KFL --json

# 4. Flag superseded or outdated knowledge with explicit lineage
python3 eos/epic.py knowledge flag KFL-01 --classification superseded --superseded-by KFL-02 --reason "Replaced by v2 rate-limit policy" --epic specs/EPIC_001_KFL --json
```

### Example `KFL-*` Card Front Matter

```yaml
---
id: KFL-01
title: "API Rate Limits & Retry Contract"
stage: KFL
status: done
knowledge_kind: domain_knowledge   # skill | domain_knowledge | data_access
governs:
  - "framework/eos_control.py"
  - "docs/API.md"
valid_until: "2027-12-31"
ttl_days: 90
supersedes: []
evidence:
  - "tests/test_control_plane_and_chat.py"
---
```

### Options Reference (`epic.py knowledge flag`)

| Flag | Values / Type | Purpose |
| :--- | :--- | :--- |
| `--classification` | `outdated \| contradicted \| superseded \| low_salience` | Required reason category recorded by the knowledge curation gate |
| `--superseded-by` | Card ID(s) | Links the newer replacement `KFL-*` card (required when superseding) |
| `--reason` | `str` | Concise rationale appended to the audit trail |
| `--confirm` | boolean flag | Explicit human confirmation required for permanent archival transitions |

[↑ Back to Top](#table-of-contents)

---

## 3. `O(N)` Large-Graph Semantic GraphRAG (`eos recall` Schema v2)

As repositories grow to thousands of cards, specs, and decisions, naive pairwise graph construction (`O(N^2)`) becomes too slow. EOS `v1.9.0` upgrades `framework/eos_recall.py` to **`SCHEMA_VERSION = 2`**, keeping indexing and retrieval fast at large-repo scale with **zero external vector database**:

- **Path-Bucket Index (`_build_owns_paths_edges_bucketed`):** Replaces `O(N^2)` pairwise `owns_paths` overlap scanning with an inverted exact-path and directory-prefix bucket index (`MAX_PATH_BUCKET_DEGREE = 16`), building edges in **`O(N)` time**.
- **Chunked Document Tables (`doc_chunks` / `doc_chunks_private`):** Splits long specs and decisions into bounded chunks (`MAX_DOC_CHUNKS = 64`) stored inside separate public and private FTS5 tables (`fts_public` vs. `fts_private` + `doc_chunks` vs. `doc_chunks_private`) with indexed edge tables (`idx_edges_src`, `idx_edges_dst`).
- **Pre-Redirection `is_private = 0` Stripping:** When `exclude_private=True`, EOS strips **all private vertices and incident edges BEFORE chunk FTS, BEFORE weighted bounded Personalized PageRank (PPR), BEFORE `supersedes:` terminal-head redirection, and BEFORE 2-hop BFS bridges**. A public card can never jump through an intermediate private node or silently redirect onto a private superseding head.

[↑ Back to Top](#table-of-contents)

---

## 4. Weighted PPR, Tombstone Salience & `--graph-weight`

`eos recall` blends lexical BM25 + chunk matches, graph proximity, and empirical outcome salience in one deterministic query:

- **Weighted Bounded PPR (`_run_weighted_ppr`):** Runs bounded Personalized PageRank (`DEFAULT_PPR_ALPHA = 0.85`, `DEFAULT_PPR_MAX_ITERS = 15`) seeded from top FTS anchors over public-only graph edges (`depends_on`, `supersedes`, `governs`, `owns_paths`, `related`).
- **`ResultsLedger` Tombstone Salience:** Integrates `.eos-local/results_ledger.json` outcome salience — boosting verified wins while penalizing `tombstoned_by_rollback` or failed approaches (`_compute_doc_salience`).
- **Tunable `--graph-weight` (`DEFAULT_GRAPH_WEIGHT = 0.35`):** Control how strongly graph proximity influences ranking (`0.0` for pure lexical/recency, `1.0` for heavy structural traversal).

```sh
# Query GraphRAG recall with tuned graph weight and strict private exclusion
python3 eos/epic.py recall "oauth token refresh" --graph-weight 0.45 --exclude-private --limit 12 --json

# Disable 45-day recency decay when researching older standing architecture
python3 eos/epic.py recall "migration invariant" --no-decay --limit 10
```

[↑ Back to Top](#table-of-contents)

---

## 5. Cross-Repo Dependency Links (`eos_cross_repo.py`)

Multi-repo teams can express explicit cross-repository card dependencies (`cross_repo_depends_on`) without creating a shared database or granting write access across repositories:

- **Canonical Ref Syntax:** Reference upstream cards using `<repo-slug>:<CARD_ID>` (or `<repo-slug>/<EPIC_ID>:<CARD_ID>`) validated by `parse_cross_repo_ref()`.
- **Symlink-Free Local Registry (`load_user_repo_registry`):** Resolves `<repo-slug>` strictly from your local user registry (`~/.eos/repos.yaml` or `~/.eos/repos.json`, verified symlink-free and never auto-fetching remote URLs).
- **Cycle, Max-Depth & Privacy Enforcement (`CrossRepoLinkGateMatrix.lean`):** `detect_cross_repo_cycles()` catches cross-repo dependency cycles and excessive chain depth during `epic.py validate --strict`, while `evaluate_cross_repo_link_gate()` blocks leaking private foreign card titles or bodies into public repositories (`_is_foreign_card_private()`).

### Example `~/.eos/repos.yaml` Cross-Repo Registry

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

### Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| `data_access` card rejected by `validate` | `visibility: private` missing on sensitive data playbook | Add `visibility: private` to card front matter and keep out of tracked exports |
| `eos knowledge check` flags `ttl_expired` | Card passed `valid_until` or `ttl_days` window | Review evidence, create superseding `KFL-*` card with `supersedes:`, or renew TTL |
| Cross-repo ref fails to resolve | Missing entry in `~/.eos/repos.yaml` or symlinked path | Register a real non-symlink local path in `~/.eos/repos.yaml` |

[↑ Back to Top](#table-of-contents)

---

## 6. Privacy & Layer-1 Immutability Guarantees

- **Zero private-to-public leakage:** `data_access` cards fail closed unless `visibility: private`, `eos recall --exclude-private` strips private vertices before every graph walk, and cross-repo links redact private foreign summaries.
- **Zero Layer-1 weakening:** Knowledge curation (`evaluate_knowledge_curation_gate()`, `KnowledgeCurationGateMatrix.lean`) blocks any `KFL` card from modifying `Layer 0` / `Layer 0.5` constitutional files or bypassing `eos_skills` verification receipts.
- **MCP Read-Tier Coverage:** `eos_cross_repo_status` and `eos_recall_related` are available across `readonly`, `owner_readonly`, `cos`, and `full` MCP profiles with strict `exclude_private` parity.

[↑ Back to Top](#table-of-contents)

---

## 7. Related Documentation

- **[Knowledge Base & Non-Code Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)** — Running EOS on zero-code repos, Deferred Ideas, and Knowledge Graphs.
- **[Hybrid Recall, `wake_on:` Triggers & Bake-Off Handbook](RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)** — Core dual-table FTS5 recall and conditional triggers.
- **[Autonomous Project Lifecycle Handbook](AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)** — `DEC-*` blocking decisions, `L0..L4` envelope, and Policy Studio.
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — All `23` card templates and `14` loop blueprints.

[↑ Back to Top](#table-of-contents)
