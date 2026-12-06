# Templates, Nested-Loop Blueprints & Optional UI Highlight Decks Handbook

A practical guide to EOS's pure-YAML **Card Templates**, **5 Nested-Loop Blueprints**, and optional zero-CDN **UI Highlight Decks** (`EPIC_008_BPL`).

---

## Table of Contents

1. [Overview & Design Philosophy](#1-overview--design-philosophy)
2. [Built-In Card Templates (`epic.py new --template`)](#2-built-in-card-templates-epicpy-new---template)
3. [Built-In Loop Blueprints (`epic.py blueprint apply`)](#3-built-in-loop-blueprints-epicpy-blueprint-apply)
4. [Authoring Repo-Local & Module Templates](#4-authoring-repo-local--module-templates)
5. [Optional Zero-CDN UI Highlight Decks (`epic.py showcase build`)](#5-optional-zero-cdn-ui-highlight-decks-epicpy-showcase-build)
6. [Security & Operational Guarantees](#6-security--operational-guarantees)

---

## 1. Overview & Design Philosophy

EOS separates **durable execution state** (cards in `_eos/work/`) from **reusable engineering and research methodologies**. Instead of re-prompting agents with multi-paragraph checklists every epic, EOS ships data-only YAML templates and multi-card blueprints that instantiate complete, validated dependency graphs in one atomic command.

- **Pure YAML, zero code:** Templates contain only declarative YAML fields and `{{variable}}` substitutions — never Python code or shell execution hooks.
- **All-or-nothing atomicity:** `epic.py blueprint apply` checks `required_modules`, `required_vars`, ID collisions, and DAG acyclicity under a single `epic_lock` before writing a single card.
- **Opt-in UI Highlight Decks:** Pure backend, research, or Lean repositories never see UI deck overhead; UI projects can build self-contained zero-CDN visual evolution decks on demand.

[↑ Back to Table of Contents](#table-of-contents)

---

## 2. Built-In Card Templates (`epic.py new --template`)

List all available card templates (built-in, enabled modules, and repo-local) — or pick them directly inside the Dashboard **`+ Quick Add`** modal (`+ From Template` & **Blueprint Quick-Apply**):

```bash
python3 eos/epic.py template list
```

Create a card from any template with `--var key=value` overrides:

```bash
python3 eos/epic.py new S1-01 --epic specs/EPIC_001_APP \
  --template crucible --var topic="Billing API Architecture"

python3 eos/epic.py new S3-01 --epic specs/EPIC_001_APP \
  --template human-gate --var gate_name="Production Launch"
```

### All 10 Built-In Card Templates

| Template | Default Stage | Purpose |
| :--- | :--- | :--- |
| `crucible` | `S1` | Parallel multi-specialist adversarial design/security/scale review + Round-2 cross-examination |
| `formal-verify` | `S2` | Surgical TLA+ (`_Buggy`/`_Fixed`), zero-`sorry` Lean 4 decision matrices, fuzzing & AST ratchets |
| `cold-eye-align` | `S2` | Fresh-context Cold-Eye walkthrough from tracked docs + spec-vs-code Align check |
| `cross-seam-hunt` | `S2` | Systematic cross-seam integration, auth, cache, and lifecycle bug hunt |
| `human-gate` | `S3` | Explicit Project Owner approval gate (automatically sets `awaiting: owner` + `question:`) |
| `visual-qa` | `S2` | Headless Chrome `1440x900 @2x` Light & Dark visual verification with 0 console errors |
| `ui-showcase-deck` | `S3` | Opt-in UI Highlight Deck capture & build card |
| `autoresearch-run` | `S2` | Karpathy-style mechanical-oracle AutoResearch candidate run (`_eos/experiments/ledger.jsonl`) |
| `lean-sorry-fill` | `S2` | Disjoint Lean 4 leaf proof card importing only frozen `*Defs.lean`/`*Stmt.lean` interfaces |
| `lean-audit` | `S3` | Smart-reviewer Lean 4 soundness, `#print axioms`, anti-vacuity & dead-branch audit |

[↑ Back to Table of Contents](#table-of-contents)

---

## 3. Built-In Loop Blueprints (`epic.py blueprint apply`)

Inspect available blueprints and preview cards before writing:

```bash
python3 eos/epic.py blueprint list
python3 eos/epic.py blueprint show hardened-epic
python3 eos/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP \
  --var feature="Checkout Flow" --var has_ui=true --dry-run
```

Apply atomically (all cards created together under `epic_lock`, or zero files written on error):

```bash
python3 eos/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP \
  --var feature="Checkout Flow" --var has_ui=true
```

### All 5 Built-In Loop Blueprints

| Blueprint | Required Modules | Topology |
| :--- | :--- | :--- |
| `hardened-epic` | *(none)* | `crucible` -> parallel build wave -> `cross-seam-hunt` + `formal-verify` -> `cold-eye-align` -> optional `ui-showcase-deck` (`has_ui=true`) -> `human-gate` |
| `nested-program` | *(none)* | Outer Program Loop architecture lock -> Wave 1 inner loop -> Sentinel emission (`--require-ci --verify-head`) -> Wave 2 inner loop -> Outer sign-off gate |
| `autoresearch` | `experiments` | Baseline & oracle SHA-256 lock -> parallel `autoresearch-run` fan-out -> ratchet eval -> next-wave sentinel |
| `lean-proof-campaign` | `lean` | Frozen interface lock -> `lean_dag` sync -> parallel `lean-sorry-fill` leaves -> `lean-audit` reviewers -> Assembly + `#print axioms` gate |
| `research-discovery` | `theory` | Falsifiable hypothesis -> prior art survey -> adversarial critique -> proof/simulation -> `theory` premise/supersession check -> freeze gate |

[↑ Back to Table of Contents](#table-of-contents)

---

## 4. Authoring Repo-Local & Module Templates

Place custom pure-YAML templates in your repository at:

- `eos/templates/cards/<slug>.yaml`
- `eos/templates/blueprints/<slug>.yaml`

Example repo-local blueprint (`eos/templates/blueprints/api-endpoint.yaml`):

```yaml
name: api-endpoint
title: "API Endpoint Delivery Loop"
description: "Schema design -> Implementation -> Security & contract tests."
vars:
  endpoint: "/v1/items"
cards:
  - key: schema
    stage: S1
    title: "Freeze OpenAPI & validation schema for {{endpoint}}"
    scope: "Define request/response schemas and error codes for {{endpoint}}."
    acceptance: "Schema reviewed and locked."
  - key: impl
    stage: S1
    title: "Implement handler for {{endpoint}}"
    depends_on: [schema]
    scope: "Build endpoint handler with strict input validation."
    acceptance: "Unit and integration tests pass."
  - key: seam_qa
    template: cross-seam-hunt
    stage: S2
    title: "Auth & RBAC cross-seam audit for {{endpoint}}"
    depends_on: [impl]
```

Conditional cards support `when: "var=value"` or `when: "var!=value"`. If a conditional card is skipped, downstream `depends_on` entries pointing at its key are cleanly omitted.

[↑ Back to Table of Contents](#table-of-contents)

---

## 5. Optional Zero-CDN UI Highlight Decks (`epic.py showcase build`)

For UI-facing epics, capture screenshots into `<epic>/screenshots/` (optionally with a `captions.json` mapping filenames to `{caption, card_id}`) and build a single-file offline HTML Highlight Deck:

```bash
# Single-epic UI Highlight Deck
python3 eos/epic.py showcase build --epic specs/EPIC_001_UI \
  --out .eos-site/showcase-EPIC_001_UI.html

# Multi-epic chronological visual evolution deck across the entire repository
python3 eos/epic.py showcase build --history --repo . \
  --out .eos-site/showcase-history.html
```

Every generated deck includes:

- Base64-embedded raster images (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`) with **zero external CDN links** and strict CSP (`default-src 'none'; img-src data:; ...`).
- Keyboard navigation (`ArrowLeft`, `ArrowRight`, `Home`, `End`, `Esc`, `T` for Light/Dark toggle).
- Click-to-zoom fullscreen lightbox and filmstrip thumbnail navigation.
- Epic filter bar in `--history` mode and per-slide badges (`epic_id`, `card_id`, Git `commit_sha`, UTC timestamp).

[↑ Back to Table of Contents](#table-of-contents)

---

## 6. Security & Operational Guarantees

- **Zero code execution in YAML:** Templates load strictly via `eos_config.yaml_safe_load` (`CSafeLoader`/`SafeLoader`) and substitute variables via regex without `eval` or Python format-string attribute traversal.
- **No symlink escapes:** Both `eos_blueprints.py` and `eos_showcase.py` refuse symlinks and verify containment inside approved roots.
- **Strict XSS & JSON escaping:** Showcase decks escape HTML entities and serialize JSON with `<`, `>`, `&`, `\u2028`, and `\u2029` escaped so untrusted captions can never break out of `<script>` tags.

[↑ Back to Table of Contents](#table-of-contents)
