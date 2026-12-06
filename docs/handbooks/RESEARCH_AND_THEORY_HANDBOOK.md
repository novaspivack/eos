# EOS Research and Theory Handbook

**Using EOS and the optional `theory` module for scientific research, mathematics, formal proofs, simulations, and long-horizon theory programmes.**

Research programmes fail in ways that regular software projects do not. A promising hypothesis turns out to rest on an edge case; a counterexample refutes an earlier lemma three weeks later; a simulation script changes silently after a figure was written; or an AI agent confuses *"I finished running the notebook"* (`status: done`) with *"the theorem is true."*

**EOS (Epic Operating System)** solves this with plain Git-versioned Markdown and YAML files — zero external databases, zero SaaS lock-in, and zero required LLM API keys. When you enable the opt-in **`theory` module**, EOS adds structured homes for hypotheses, open questions, notes, derivations, proofs, refutations, and findings, validates five typed reasoning relations across epics, binds proof/derivation sections by SHA-256 hash, and surfaces live review signals in both the CLI and the Dashboard **Reasoning** and **Knowledge Graph** views.

> **New to EOS?** Start with the [Quick Start](../../QUICKSTART.md), [Vocabulary](../VOCABULARY.md), and [User Guide](../USER_GUIDE.md). For general non-code knowledge bases, see the [Knowledge Base and Non-Code Handbook](KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md).

---

## Table of Contents

1. [Core Principle: Workflow Receipts Are Not Scientific Truth](#1-core-principle-workflow-receipts-are-not-scientific-truth)
2. [Installing and Enabling the Optional Theory Module](#2-installing-and-enabling-the-optional-theory-module)
3. [Where Every Research Item Lives](#3-where-every-research-item-lives)
4. [The Five Typed Reasoning Relations and Derived States](#4-the-five-typed-reasoning-relations-and-derived-states)
5. [SHA-256 Evidence Binding for Proofs, Simulations, and Lean 4 Artifacts](#5-sha-256-evidence-binding-for-proofs-simulations-and-lean-4-artifacts)
6. [Querying Supersession Heads, Reasoning Chains, and Contested Premises](#6-querying-supersession-heads-reasoning-chains-and-contested-premises)
7. [Using the Knowledge Graph and Theory Module View](#7-using-the-knowledge-graph-and-theory-module-view)
8. [Coordinating Multi-Agent Research Epics Safely](#8-coordinating-multi-agent-research-epics-safely)
9. [Copy-Paste Templates and Stream Configuration](#9-copy-paste-templates-and-stream-configuration)
10. [Honest Operational Boundaries](#10-honest-operational-boundaries)

---

## 1. Core Principle: Workflow Receipts Are Not Scientific Truth

Before creating a single hypothesis or claim, internalize the non-negotiable boundary enforced across [`modules/theory/THEORY_RULES.md`](../../modules/theory/THEORY_RULES.md) and [`framework/audit_state.py`](../../framework/audit_state.py):

- **A card's `status: done` means the work item finished — not that a conjecture was proved.**
- **A card's `status: dropped` means the task was abandoned — not that the claim was refuted.**
- **Scientific verdicts (`established`, `conditional`, `open`, `refuted`, `superseded`) live only in `_eos/audit/claims.yaml`**, bound by SHA-256 hash to the exact Markdown section carrying the argument.
- **Derived relation states (`refuted`, `superseded`, `contested`, `undermined`, `stale_premise`, `live`) are review signals, never automated proofs or refutations.** When an upstream premise changes or falls, EOS flags every downstream item so a human or specialist agent inspects it explicitly.

This separation prevents the most common failure mode in AI-assisted research: an agent marking a task complete, summarizing it optimistically in chat, and letting downstream work build on an unverified or invalidated premise.

[↑ Back to Top](#table-of-contents)

---

## 2. Installing and Enabling the Optional Theory Module

The `theory` module is **opt-in and off by default** ([`modules/README.md`](../../modules/README.md)). Do **not** install it in code-only repositories — without `modules: [theory]` in `eos/eos_repo_config.yaml`, core EOS never imports it and behaves identically to a standard engineering install.

### Fresh install with `theory` enabled

```sh
python scripts/install.py --destination /path/to/research-repo --with-module theory
```

### Add `theory` to an existing EOS repository

```sh
python scripts/install.py --destination /path/to/research-repo --upgrade --with-module theory
```

### Refresh an existing installation later

```sh
python scripts/install.py --destination /path/to/research-repo --upgrade
```

*(Plain `--upgrade` refreshes every module already installed without adding new ones.)*

### What `--with-module theory` does

1. Copies `modules/theory/` (`THEORY_RULES.md`, `relations.py`, `hooks.py`) into `<repo>/eos/modules/theory/`.
2. Adds `theory` to the `modules:` list in `<repo>/eos/eos_repo_config.yaml` (`modules: [theory]`) without altering your other settings.
3. Prints the one-line pointer to add to your repository's agent instructions (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/eos.mdc`; on fresh installs it is also appended to `AGENTS.eos.example.md`). The installer never overwrites your `AGENTS.md`:

> Theory and reasoning work (hypotheses, open questions, notes, proofs, refutations, supersession and support/refutation chains) follows `eos/modules/theory/THEORY_RULES.md` (EOS optional module `theory`).

> [!IMPORTANT]
> **Off means off.** If you remove `theory` from `modules:` in `eos/eos_repo_config.yaml`, core EOS stops importing `modules/theory/hooks.py` immediately and rejects relation keys (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`) on cards as unknown front-matter keys. Conversely, listing `theory` in `modules:` without `eos/modules/theory/hooks.py` installed raises an `EosConfigError` naming the `--upgrade --with-module theory` command.

[↑ Back to Top](#table-of-contents)

---

## 3. Where Every Research Item Lives

The `theory` module gives every kind of theoretical artifact exactly one canonical home inside an epic (`EPIC_<EEE>_<XXX>`), as defined in [`modules/theory/THEORY_RULES.md`](../../modules/theory/THEORY_RULES.md):

| Research Item | Canonical Home | Stage & Tags | CLI Creation / Update |
| :--- | :--- | :--- | :--- |
| **Round of work** *(experiment, derivation, calculation, search)* | Work card in `EPIC/_eos/work/`; `spec:` points to the round plan or pre-registration | `S1`–`S7`; topic tags | `python eos/epic.py new S3-R1 --epic EPIC --title "..." --stage S3 --spec rounds/r1/PLAN.md --depends-on <IDs> --decisions <D-IDs> --tags <topic>` |
| **Untested hypothesis or idea** | Standing card with `status: deferred` and concrete revisit trigger under `## Remaining` | `IDE` (or `D`); `hypothesis` or `idea` + topic tags | `python eos/epic.py new IDE-H1 --epic EPIC --title "Hypothesis: ..." --stage IDE --status deferred --tags hypothesis <topic>` |
| **Open question inside a task** | Numbered `Q1`, `Q2`, ... in the card's `## Open questions` section | — | Edit the card; keep the line and record the answer + source when resolved |
| **Open question needing a person's ruling** | Same `## Open questions` section + card set to `blocked` (`STATE.md` surfaces it) | — | `python eos/epic.py status <ID> blocked --epic EPIC --awaiting owner --question "..." --note "..."` |
| **Note** *(literature digest, sketch, reading note)* | Standing card; long prose in a round folder or `knowledge/` file linked by the card | `NOT`; `note` + topic tags | `python eos/epic.py new NOT-lit1 --epic EPIC --title "..." --stage NOT --tags note <topic> --related <IDs>` |
| **Derivation or proof** | Markdown section in an evidence file (e.g., `evidence/round1.md`), owned by a work card, bound by a claim | `S1`–`S7`; `proof` or `derivation` | Write the section, compute SHA-256, add entry to `_eos/audit/claims.yaml` |
| **Refutation or counterexample** | Bound section + claim with verdict `established` (or `conditional`) and a `refutes` link to the target | `refutation` | `python eos/modules/theory/relations.py relate <CARD> refutes <TARGET> --epic EPIC --note "..."` |
| **New version of a result, model, card, or decision** | A **new** item carrying `supersedes` pointing to the old item (never overwrite the old item in place) | — | `python eos/modules/theory/relations.py relate <NEW_CARD> supersedes <OLD_CARD> --epic EPIC --note "..."` |
| **Decision** *(accepted assumption, ruling, method choice)* | `EPIC/_eos/DECISIONS.md` (`D-YYYYMMDD-NN`, append-only) | — | Append entry to `DECISIONS.md`; cite via `--decisions D-YYYYMMDD-NN` |
| **Finding** *(result, dead end, lead, prediction, method, datum)* | Claim in `EPIC/_eos/audit/claims.yaml` bound to its exact source section | — | Register in `claims.yaml` and run `audit_state.py validate --epic EPIC` |
| **Separate major line of research** | New epic linked in `EOS_HOME.md`; cross-linked via `--related EPIC_ID/<card>` | — | `python eos/epic.py init --epic specs/EPIC_00N_XXX --id EPIC_00N_XXX --title "..."` |

### Lifecycle of a hypothesis

1. **Record it:** Create `IDE-H1` with `--stage IDE --status deferred --tags hypothesis <topic>` and write a concrete revisit trigger under `## Remaining`.
2. **Test it:**
   - *Within the same epic:* open a work card (`S2-T1`) with `--related IDE-H1` and leave `IDE-H1` open as the proposal record (`moved` is refused inside one epic).
   - *From a repo-wide ideas backlog epic into an active epic:* create the active test card first, then run `python eos/epic.py status IDE-H1 moved --epic <BACKLOG_EPIC> --moved-to <TARGET_EPIC>/<TARGET_CARD> --note "..."`.
3. **Settle it:** Add a claim in `_eos/audit/claims.yaml` owned by the test card. If confirmed, set `verdict: established` (or `conditional`). If disproved, record the disproof claim (`verdict: established` or `conditional`) with a `refutes` link to the hypothesis card or hypothesis claim (whose verdict becomes `refuted`).
4. **Close the card:** Mark `done` once settled (recording the claim ID in `## Remaining` or `## History`). Use `dropped` only if abandoned without a verdict. **Never delete a hypothesis card — refutations are valuable research results.**

### Recommended theory card sections

Alongside standard EOS sections (`## Scope`, `## Acceptance`, `## Key facts`, `## History`, `## Remaining`), theory cards may include:

- `## Hypotheses retained` — explicit assumptions the result relies on so later readers do not reuse it outside those conditions.
- `## Open questions` — numbered `Q1`, `Q2`, ...; answered questions remain inline with their resolution and source.
- `## Result` — one concise summary paragraph naming the resulting claim IDs.

[↑ Back to Top](#table-of-contents)

---

## 4. The Five Typed Reasoning Relations and Derived States

The `theory` module defines five validated relations in [`modules/theory/relations.py`](../../modules/theory/relations.py). They are stored as plain YAML lists in card front matter or claim entries in `_eos/audit/claims.yaml` (decisions continue to use their existing `supersedes` field). No external graph database is required — the tools rebuild the reasoning graph from your Git-tracked files on every call.

### The 5 relations (`A rel B`)

| Relation | Meaning (`A rel B`) | Validation Rules (Hard Errors if Violated) | Effect on Verdicts |
| :--- | :--- | :--- | :--- |
| `supersedes` | `A` is the newer version of `B` | Same kind on both sides (`card`↔`card`, `claim`↔`claim`, `decision`↔`decision`); no cycles; **one live head per chain** (a fork where two items supersede `B` is an error). New versions do **not** inherit old links — restate links that still hold on `A`. | `A` keeps its own verdict (`established`, `conditional`, or `open`); `B` gets `verdict: superseded` (a `refuted` target stays `refuted`). |
| `supports` | `A` is evidence or an argument for `B` | No circular `supports` / `derives_from` cycles; `A` cannot both support and refute/contradict `B`. | Neither verdict changes directly. If `A` is refuted later, `B` is flagged `undermined`. |
| `derives_from` | `A` was derived from premise `B` | Same cycle and conflict rules as `supports`. | `A` is at most as strong as its premises: `conditional` while any `derives_from` premise is `open` or `conditional`. |
| `refutes` | `A` is a counterexample or disproof of `B` | `A` cannot also support `B`. | `A` carries `established` (or `conditional`); `B` gets `verdict: refuted`. **Never mark `A` as `refuted`** (tools ignore refuters whose own verdict is `refuted`). |
| `contradicts` | `A` and `B` cannot both hold | Symmetric (write once); `A` cannot also support `B`. | Both keep their own verdicts and show `contested` until one is refuted or superseded. |

### Reference syntax

References use the form `[EPIC_ID/][card:|claim:|decision:]ID`:

- Without a kind prefix, a reference targets the **same kind** as the item holding the field (except `D-YYYYMMDD-NN`, which is always resolved as `decision`).
- Without an epic prefix, a reference targets an item in the **same epic**.
- Examples on a card: `supersedes: [S2-V1]`, `derives_from: [claim:LEMMA-2]`, `refutes: [EPIC_002_ALT/claim:H7]`.
- Examples on a claim: `supersedes: [B-OLD]`, `derives_from: [card:S2-L1]`.

### Dead-end and negative-result naming rule

Because CLI lookups and briefs print the claim title beside its verdict, align the claim title with what it asserts:

- **If the title states the killed idea** (*"X follows from Y"*): its verdict is **`refuted`**. Point to the disproof using a `refutes` link on the work card (`relations.py relate <card> refutes claim:<ID> --epic EPIC --note "..."`) or on a separate disproof claim.
- **If the title states the negative result** (*"X does not follow from Y"*): its verdict is **`established`** (or `conditional`), with a `refutes` link pointing to the killed hypothesis item if one exists.

### Derived review states (computed, never stored)

`relations.py` computes a derived state for every node in the graph in strict precedence order:

1. **`refuted`** — claim verdict is `refuted`, or at least one counted item holds a `refutes` link to it (a refuter whose own verdict is `refuted` is ignored).
2. **`superseded`** — a newer version points to it via `supersedes`; `latest` resolves the chain head.
3. **`contested`** — neither refuted nor superseded, and linked via `contradicts` to an item that is also neither refuted nor superseded.
4. **`undermined`** — an upstream premise (`supports` or `derives_from`) is `refuted`.
5. **`stale_premise`** — an upstream premise has a newer version (`superseded`).
6. **`live`** — none of the above apply.

> [!NOTE]
> `epic.py validate` and `checkpoint` surface both **hard errors** (dangling/malformed refs, self-links, cross-kind `supersedes`, supersession forks/cycles, circular support/derivation, simultaneous support + refute/contradict) and **coherence warnings** (e.g., an `established` claim deriving from an `open` or `conditional` claim, a superseded card still open, two live items contradicting each other, or mismatched `supersedes`/`superseded_by` on `EPIC.md`).

[↑ Back to Top](#table-of-contents)

---

## 5. SHA-256 Evidence Binding for Proofs, Simulations, and Lean 4 Artifacts

Scientific claims in `EPIC/_eos/audit/claims.yaml` (`schema_version: 1`) bind the exact Markdown section(s) carrying the argument using UTF-8 SHA-256 digests verified by [`framework/audit_state.py`](../../framework/audit_state.py).

### How SHA-256 section binding works

`audit_state.extract_section()` reads the epic-relative Markdown file (`path`), locates the single exact ATX heading (`heading`, without `#` prefixes), and hashes the exact UTF-8 bytes from that heading up to (but excluding) the next heading of equal or higher level (ignoring headings inside fenced code blocks).

Compute a section hash from your repository root:

```sh
python -c "import sys; sys.path.insert(0, 'eos'); import audit_state; print(audit_state.section_hash('specs/EPIC_001_THY', {'path': 'evidence/round1.md', 'heading': 'Refutation of H1'}))"
```

*(Run with your project's Python interpreter; if running directly inside the EOS source repo, insert `'framework'` instead of `'eos'`.)*

### Binding computational, simulation, and Lean 4 proof artifacts

1. **Keep derivations, simulation writeups, and proof interpretations in `evidence/*.md`** (or `rounds/*/`) with unambiguous section headings.
2. **Declare exact gaps honestly:** Per [`modules/theory/THEORY_RULES.md`](../../modules/theory/THEORY_RULES.md), a theorem in a proof assistant (such as Lean 4), a passing numerical simulation, or a green test suite supports a claim **only for exactly what it formally states**. Record any gap between the formalized/simulated statement and the broader scientific claim in the claim's `remaining` field.
3. **Never refresh a hash blindly:** Whenever a bound section is edited, `audit_state.py validate` flips the claim's `binding_status` to `NEEDS_REVIEW` and clears `current_verdict` to `None`. Re-read the modified argument and re-evaluate the verdict before updating `sha256`.
4. **Optional lexical source inventory (`framework/knowledge.py`):** For multi-file LaTeX, Python, and Lean 4 repositories, build a sharded SHA-256 file and declaration inventory:

```sh
python eos/knowledge.py inventory --root . --out .eos-knowledge --include docs src formal
```

`knowledge.py inventory` hashes `.tex`, `.md`, `.lean`, `.py`, `.bib`, and `.mdc` files, extracts Lean declarations (`theorem`, `lemma`, `def`, `axiom`, `structure`, `class`, `inductive`) and LaTeX `\cite`/`\ref`/`\label` links, and marks declarations explicitly as `lexical-not-kernel-checked` — it complements, rather than replaces, your Lean 4 compiler (`lake build`) and test runner.

### Strict validation across all epics

```sh
# Validate claim bindings and render AUDIT_STATE.md + AUDIT_DEPENDENCIES.mmd
python eos/audit_state.py validate --epic specs/EPIC_001_THY
python eos/audit_state.py render --epic specs/EPIC_001_THY

# Checkpoint the epic (renders views, runs strict validation + theory relation checks, stamps STATE.md)
python eos/epic.py checkpoint --epic specs/EPIC_001_THY

# Scan ALL epics for missing/moved evidence files or drifted claim hashes
python eos/epic.py stale --strict
```

In CI, add `--tracked-only` (and `--exclude-private` if private streams exist) to `epic.py stale --strict`.

[↑ Back to Top](#table-of-contents)

---

## 6. Querying Supersession Heads, Reasoning Chains, and Contested Premises

Use [`modules/theory/relations.py`](../../modules/theory/relations.py), [`framework/audit_state.py`](../../framework/audit_state.py), and [`framework/epic.py`](../../framework/epic.py) to inspect the live state of any line of inquiry from the terminal (every `relations.py` query accepts `--format json` for agent pipelines):

### Query supersession heads (`latest` and `heads`)

```sh
# Follow supersedes forward from any old version to the single live head
python eos/modules/theory/relations.py latest S2-V1 --epic specs/EPIC_001_THY

# List every supersession chain head across the repo (marked LIVE or DEAD)
python eos/modules/theory/relations.py heads
python eos/modules/theory/relations.py heads --epic specs/EPIC_001_THY
```

If `latest` reports `fork`, `cycle`, or `depth_exceeded`, there is no single live head — resolve the fork (make one version supersede the other, or mark them `contradicts`) rather than guessing.

### Walk derivation and support chains (`chain` and `show`)

```sh
# Show one item's derived state, incoming links, and outgoing links
python eos/modules/theory/relations.py show claim:LEMMA-2 --epic specs/EPIC_001_THY

# Walk upstream premises and downstream conclusions (default --direction both, --depth 64)
python eos/modules/theory/relations.py chain S2-T1 --epic specs/EPIC_001_THY
python eos/modules/theory/relations.py chain claim:THM-1 --epic specs/EPIC_001_THY --direction upstream
```

`chain` prints every upstream premise, downstream conclusion, terminal end point, and any `REFUTED`, `CONTESTED`, or `SUPERSEDED` node encountered along the path.

### Find contested, undermined, and stale-premise items (`contested` and `validate`)

```sh
# List all refuted, contested, undermined, and stale_premise items
python eos/modules/theory/relations.py contested
python eos/modules/theory/relations.py contested --epic specs/EPIC_001_THY

# Run full cross-epic relation validation (returns exit 1 on errors)
python eos/modules/theory/relations.py validate
```

### Query claims and hypotheses directly

```sh
# Search claims by text, card ID, paper ID, or verdict
python eos/audit_state.py lookup --epic specs/EPIC_001_THY --query "boundary" --format text
python eos/audit_state.py lookup --epic specs/EPIC_001_THY --verdict NEEDS_REVIEW --format text
python eos/audit_state.py lookup --epic specs/EPIC_001_THY --card S2-T1 --format text

# List hypotheses, reading notes, or rulings waiting on the research lead
python eos/epic.py ledger --epic specs/EPIC_001_THY --tag hypothesis --include-closed
python eos/epic.py ledger --epic specs/EPIC_001_THY --stage NOT
python eos/epic.py ledger --epic specs/EPIC_001_THY --awaiting-only
```

[↑ Back to Top](#table-of-contents)

---

## 7. Using the Knowledge Graph and Theory Module View

Build or serve the zero-CDN local Dashboard to explore your research graph visually:

```sh
# Static HTML build (written to gitignored .eos-site/)
python eos/epic.py site build --out .eos-site

# Live loopback server (127.0.0.1 only; add --writable to enable Quick Add and Inbox controls)
python eos/epic.py site serve --port 8765
```

When `modules: [theory]` is active in `eos/eos_repo_config.yaml`, `hooks.site_snapshot()` populates `snapshot["modules"]["theory"]` (retaining `snapshot["reasoning"]` for compatibility) and mounts **`Modules ▾ → Theory & Reasoning`** in the Dashboard tab bar (`#reasoning` redirects cleanly; hidden when the module is off):

- **KPI Strip:** Live counts for `Links`, `Live heads`, `Dead heads`, `Refuted`, `Contested`, `Undermined`, `Stale premise`, and `Errors`.
- **Relation Errors & Warnings:** Immediate list of broken references, forks, cycles, or verdict-vs-link mismatches.
- **Chain Explorer:** Select any card, claim, or decision to inspect its `Latest version` (when superseded), upstream **`Rests on (premises, upstream)`** tree, downstream **`Leads to (conclusions, downstream)`** tree, and other links (`refutes`, `contradicts`, `supersedes`), with one-click jumps to open the card, open the decision, or center it in **Graphs → Knowledge Graph**.
- **Latest Versions Panel:** Displays every supersession chain oldest → head, badged `LIVE` or `DEAD`.
- **Needs Review Panel:** Groups `Refuted`, `Contested`, `Undermined`, and `Stale premise` items under the reminder: *"Derived states are review signals, not verdicts."*
- **Graphs Tab (`Knowledge Graph`):** Combines epics, specs, cards, decisions, claims, notes, watchlists, and optional `knowledge.py` inventories in one searchable neighborhood viewer, coloring reasoning edges (`supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`) alongside `depends_on`, `related`, `cites_decision`, `implements_spec`, and `owned_by`.

[↑ Back to Top](#table-of-contents)

---

## 8. Coordinating Multi-Agent Research Epics Safely

Whether running multiple subagents in one IDE (`/swarm`) or coordinating across separate AI tools (**Antigravity + Claude Code + Codex + Cursor**), apply EOS's concurrency discipline to keep research records uncorrupted:

1. **Always check board pause and read the claim before reusing a prior result:** Run `python eos/epic.py board status`, generate `python eos/epic.py brief <ID> --epic <EPIC>`, and inspect `audit_state.py lookup` plus the bound Markdown section. A missing claim means a result's status is **unknown**, not cleared.
2. **Atomic card claiming and file-scope locks:** Claim work cards with explicit `owns_paths` (`python eos/epic.py claim S2-T1 --agent worker-1 --epic EPIC --owns-paths rounds/r1/ evidence/round1.md`) so two agents do not overwrite the same derivation or simulation script concurrently.
3. **Single checkpoint coordinator:** Inside a swarm, only `@coordinator` runs `epic.py checkpoint` and updates cross-epic links; worker agents never edit `_eos/**` files outside their declared scope unless explicitly assigned.
4. **Independent read-only `@verifier`:** Have a read-only verifier (ideally on a separate model) re-run numerical checks or Lean builds (`lake build`), verify `audit_state.py validate --epic EPIC` and `relations.py validate`, and check that `remaining` honestly documents any gap between verified checks and stated claims.
5. **Cross-epic coordination:** When a programme spans multiple epics (e.g., `EPIC_001_THY` for theory and `EPIC_002_SIM` for numerical verification), link cards with `--related EPIC_002_SIM/S1-01` and run `relations.py validate` across the whole repo.

[↑ Back to Top](#table-of-contents)

---

## 9. Copy-Paste Templates and Stream Configuration

### Repository stream configuration

```yaml
repo_id: research-programme
approval_authority: Principal Investigator
epic_id:
  pattern: ^EPIC_(?P<num>\d+)_(?P<suffix>[A-Z0-9]{3})$
  allow_lowercase_folder: false
  logical_id_map: {}
push_policy: no_push
worktree:
  enabled: false
validate:
  worktree_check: false
  plugins: [optional_audit]
render:
  plugins: [optional_audit]
brief:
  footer_template: portable
tool_path: eos/epic.py
modules: [theory]
site:
  title: Research Programme EOS
  auto_discover: false
streams:
  - id: epics
    title: Research Epics
    kind: epics_dir
    category: epics
    path: specs/epics
    description: Active derivations, simulations, proofs, and verification rounds.
  - id: hypotheses
    title: Hypotheses & Deferred Ideas
    kind: epic_stream
    category: ideas
    path: specs/deferred/EPIC_099_IDE
    description: Untested conjectures and deferred explorations with revisit triggers.
  - id: notes
    title: Literature & Working Notes
    kind: markdown_dir
    category: notes
    path: knowledge
    description: Reading digests, theorem sketches, and technical memos.
  - id: index
    title: Source & Lean Lexical Inventory
    kind: knowledge_index
    category: knowledge
    path: .eos-knowledge
    max_nodes: 400
    description: SHA-256 indexed .tex, .lean, .py, and .md files (lexical only).
```

### Theory hypothesis card template

```markdown
---
id: IDE-H1
title: "Hypothesis: Spectral gap bounds mixing time under condition C"
stage: IDE
lane: theory
gate: G1
status: deferred
owner: research-lead
depends_on: []
decisions: [D-20261101-01]
spec: ["rounds/r1/PREREGISTRATION.md"]
evidence: []
tags: [hypothesis, spectral-bounds]
related: ["S2-T1"]
created: "2026-11-01"
updated: "2026-11-01"
---

# IDE-H1 — Hypothesis: Spectral gap bounds mixing time under condition C

## Scope

Test whether the spectral gap implies the O(n log n) mixing bound when condition C holds without symmetry.

## Acceptance

Either establish the claim with a bound proof/counterexample in `_eos/audit/claims.yaml` or record a `refutes` link from the disproof card.

## Key facts

Proposed after reviewing Lemma 2 (`S1-L2`).

## History

- 2026-11-01 10:00 ET — recorded hypothesis card.

## Remaining

Revisit trigger: once `S1-L2` stabilizes and benchmark script `rounds/r1/check_c.py` is ready.
```

### Claim registry entry template

```yaml
schema_version: 1
updated: "2026-11-05"
claims:
  - id: H1-REF
    title: "Spectral gap alone does not bound mixing time under condition C"
    aliases: [counterexample-h1]
    verdict: established
    resolution: answered
    summary: "Explicit n=4 non-reversible chain satisfies condition C with spectral gap >= 1/4 yet exhibits exponential mixing time."
    refutes: ["card:IDE-H1"]
    reuse: "Do not assume spectral-gap mixing without reversibility or condition D."
    remaining: "Whether adding weak reversibility D restores O(n log n) mixing remains open."
    owners: [S2-T1]
    papers: []
    depends_on: []
    refs:
      - path: evidence/round1.md
        heading: "Refutation of H1"
        sha256: "0000000000000000000000000000000000000000000000000000000000000000"
```

*(Replace the placeholder 64-hex `sha256` with the output of `audit_state.section_hash(...)` after writing `evidence/round1.md`.)*

### End-to-end CLI workflow

```sh
E=specs/epics/EPIC_001_THY
REL=eos/modules/theory/relations.py

python eos/epic.py new IDE-H1 --epic $E --title "Hypothesis: X follows from Y" \
  --stage IDE --status deferred --tags hypothesis topic-a
python eos/epic.py new NOT-lit1 --epic $E --title "Reading note on Z" \
  --stage NOT --tags note topic-a --related IDE-H1
python eos/epic.py new S2-T1 --epic $E --title "Test H1" --stage S2 \
  --tags test topic-a --related IDE-H1

# Ask owner for a ruling if needed
python eos/epic.py status S2-T1 blocked --epic $E --awaiting owner \
  --question "Accept assumption A for the test?" --note "needs a ruling"
# After appending D-YYYYMMDD-01 to DECISIONS.md:
python eos/epic.py status S2-T1 in_progress --epic $E --clear-awaiting --note "A accepted (D-YYYYMMDD-01)"

# Record reasoning relations
python $REL relate S2-L2 derives_from S2-L1 --epic $E --note "L2 uses L1 in step 3"
python $REL relate S2-L2 supports S2-T1 --epic $E --note "T1 follows from L2"
python $REL relate S2-CX refutes S2-L1 --epic $E --note "n=3 counterexample"
python $REL relate S2-V2 supersedes S2-V1 --epic $E --note "fixes boundary term"

# Validate and inspect
python eos/audit_state.py validate --epic $E
python eos/epic.py checkpoint --epic $E
python eos/epic.py stale --strict
python $REL chain S2-T1 --epic $E
python $REL latest S2-V1 --epic $E
python $REL contested --epic $E
```

[↑ Back to Top](#table-of-contents)

---

## 10. Honest Operational Boundaries

- **Git is required:** EOS relies on Git history (`git HEAD`) to verify append-only `DECISIONS.md` and track card/claim evolution. Do not run EOS outside a Git repository.
- **Structural checks, not theorem proving:** `audit_state.py` and `relations.py` verify YAML schema, SHA-256 byte matches, graph acyclicity, and verdict-vs-link consistency. They do **not** run Lean 4 type-checking, check mathematical soundness, or execute Python/Julia/R simulations.
- **No automatic verdict propagation:** `depends_on` edges on claims and `supports`/`derives_from` edges on cards/claims produce review signals (`undermined`, `stale_premise`, `dependency_warnings`), never automatic verdict flips. Humans and reviewers must inspect affected derivations manually.
- **Heading uniqueness rule:** `audit_state.section_hash()` requires the bound `heading` to appear **exactly once** in the target Markdown file (outside fenced code blocks). Duplicate headings in the same file fail validation until disambiguated.
- **POSIX filesystem requirement:** Advisory `flock` and atomic writes assume macOS or Linux on a local POSIX filesystem.
- **External publication is separate:** Passing `validate`, `checkpoint`, and `stale --strict` never authorizes publishing a preprint, depositing a DOI, or posting external claims.

---

**Related Documentation:** [EOS README](../../README.md) · [Optional Modules](../../modules/README.md) · [Theory Rules Reference](../../modules/theory/THEORY_RULES.md) · [User Guide](../USER_GUIDE.md) · [Verification Ledger](../VERIFICATION.md)
