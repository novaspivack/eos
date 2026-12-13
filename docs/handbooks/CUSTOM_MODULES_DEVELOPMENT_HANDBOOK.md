# Custom Modules Development Handbook

This handbook explains how to design, register, test, and package optional zero-dependency SwarmCNS™ modules under `modules/<name>/`. It is written for SwarmCNS maintainers and repository authors adding domain-specific card schemas, CLI subcommands, validation gates, and Dashboard views without bloating core EOS.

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

Optional SwarmCNS modules extend **SwarmCNS** for specialized workflows—such as theoretical reasoning, Lean 4 formal proofs, AutoResearch optimization loops, release gates, CRM operations, external tracker sync, or local Autopilot dispatch—while keeping core SwarmCNS fast, minimal, and uniform for repositories that do not enable them. Rather than hardcoding domain fields into every project, SwarmCNS discovers enabled modules dynamically at runtime from a repository's configuration file.

### What Problem It Solves

Hardcoding domain-specific card fields, stage prefixes, and CLI commands into core SwarmCNS would bloat every repository's schema, slow down validation, and pollute the Dashboard UI with unused tabs. Conversely, ad-hoc scripts outside SwarmCNS lack strict schema checking, multi-repo isolation, Knowledge Graph integration, and zero-trust verification. The module hook architecture gives domain authors full extensibility while guaranteeing zero impact when a module is turned off.

### Who It Is For

- **SwarmCNS maintainers** building official domain extensions registered in the trusted runtime manifest.
- **Platform and research engineers** adding custom typed card stages, validation gates, pure-YAML workflows, or Dashboard KPI panels for specialized teams.
- **Security and release reviewers** auditing module isolation, supply-chain integrity, and AST safety invariants.

### Key Mental Model & Core Invariants

Every optional module connects to core SwarmCNS exclusively through a single entrypoint file (`hooks.py`) inside `modules/<name>/` and obeys five hard invariants enforced by automated tests and AST ratchets:

1. **100% Opt-In & Invisible When Disabled:** A module is imported **only** when listed under `modules:` in `cns/cns_repo_config.yaml`. When disabled, zero module code executes and core schemas, stages, and Dashboard tabs remain unchanged.
2. **Zero External Dependencies:** Modules may use only the Python 3.10+ standard library, `PyYAML`, and core `framework/` helpers. Never add third-party packages to `framework/` or `modules/`.
3. **One-Way Dependency Boundary:** Core `framework/` files NEVER directly import `modules/*`, and modules NEVER directly import sibling modules (`modules/A` must never import `modules/B`).
4. **Multi-Repo Hook Isolation:** `cns_config._MODULE_HOOKS` caches hooks by `(resolved_module_dir, name)` so a multi-repo Dashboard or MCP server never leaks one repository's module hooks into another.
5. **Trusted Runtime SHA-256 Integrity:** Under `CNS_TRUSTED_RUNTIME=1` (`~/.cns/bin/cns`), modules load **only** from read-only `0444` `~/.cns/trusted/modules/<name>/` after verifying every `.py` file's SHA-256 against `OFFICIAL_MANIFEST.json`.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Team / Role | Trigger | Practical Outcome with Custom SwarmCNS Modules |
| :--- | :--- | :--- |
| **Formal Methods Team** | Managing 50+ parallel Lean 4 proof tasks that need frozen theorem statement locks and axiom audits | Registers a `LN-*` stage, typed front-matter fields, and `epic.py lean audit` checks without modifying core `framework/` |
| **ML Optimization Lead** | Running deterministic benchmark sweeps that must track baseline metrics and rollback regressions | Declares `EXP-*` cards with typed numeric/enum fields and `epic.py exp evaluate` subcommands |
| **Release & SRE Engineering** | Blocking tagged releases whenever `SEV0`/`SEV1` incidents or missing rollback plans exist | Adds `REL-*` and `INC-*` stages plus a `validate()` hook that enforces release gates automatically |
| **Internal Platform Maintainer** | Shipping a new capability to multiple repositories under strict supply-chain rules | Bundles pure-YAML templates in `templates/`, registers `KNOWN_MODULES`, and pins SHA-256 digests in `OFFICIAL_MANIFEST.json` |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose an engineering team wants a lightweight `slos` module that tracks service-level objective checks on `SLO-*` cards, blocks strict validation if a `done` card lacks an error-budget measurement, and displays passing vs. total checks in the Dashboard's **`Modules ▾`** dropdown:

1. **Scaffold the isolated module directory:** The author creates `modules/slos/hooks.py` declaring `EXTRA_STAGES = ("SLO",)` and a typed `CARD_SCHEMA` (`service_name: "str"`, `budget_remaining_pct: "float"`, `tier: "enum:tier0,tier1,tier2"`). A pure-YAML card template is placed in `modules/slos/templates/cards/slo-review.yaml`.
2. **Implement validation, CLI, and Dashboard projection:** Inside `hooks.py`, `validate(epic, cards, rep)` checks that every `done` `SLO-*` card includes a numeric `budget_remaining_pct`, `register_cli()` wires `epic.py slos status`, and `site_snapshot(repo_root)` returns strictly JSON-primitive summary counts (`{"summary": {"total": 4, "passing": 4}, "items": [...]}`).
3. **Verify in both single-module and multi-module Metaswarm setups:** On a test repository configured with `modules: [theory, slos]`, an agent claims `SLO-01` via `epic.py claim SLO-01`, posts a status update on the board, runs `epic.py verify SLO-01 --epic specs/EPIC_001_SLO -- python3 -m pytest -q`, and opens `epic.py site serve` to inspect the `slos` entry under **`Modules ▾`**—while another repo without `slos` enabled sees zero schema changes and zero extra DOM nodes.
4. **Package and lock invariants:** After registering `"slos"` in `KNOWN_MODULES` and `MODULE_POINTERS`, running `scripts/check_cns_invariants.py`, `scripts/install_global.py`, and `python3 -m pytest -q` confirms zero external dependencies, zero cross-module imports, and valid SHA-256 manifest pinning.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

Follow these steps to create, wire, and verify a new optional module.

### Step 1: Create the Module Directory and `hooks.py`

Create `modules/<name>/` with a `hooks.py` entrypoint, optional pure-YAML templates under `templates/`, and optional rule guidance:

```sh
# 1. Create the module layout
mkdir -p modules/mymod/templates/cards modules/mymod/templates/blueprints

# 2. Verify repository invariants before and during development
python3 scripts/check_cns_invariants.py
```

### Step 2: Declare Stages, Typed `CARD_SCHEMA`, and Hooks

Define `EXTRA_STAGES`, `CARD_SCHEMA`, `validate`, `register_cli`, and `site_snapshot` in `modules/mymod/hooks.py`:

```python
from pathlib import Path

MODULE_NAME = "mymod"
EXTRA_STAGES = ("EXP",)
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

CARD_SCHEMA = {
    "metric_name": "str",
    "metric_direction": "enum:min,max",
    "wave": "int",
    "baseline_value": "float",
    "candidate_value": "float",
    "editable_paths": "list[str]",
    "verified_on": "date",
    "locked": "bool",
}


def _handle_my_cmd(args, epic_mod) -> int:
    print("module command ok")
    return 0


def register_cli(subparsers, common_parent) -> None:
    p = subparsers.add_parser("mymod", help="example module commands")
    sub = p.add_subparsers(dest="mymod_cmd", required=True)
    st = sub.add_parser("status", parents=[common_parent], help="show module status")
    st.set_defaults(_module_handler=_handle_my_cmd)


def site_snapshot(repo_root):
    return {
        "summary": {"total": 12, "passing": 11},
        "items": [],
    }
```

### Step 3: Register Official Packaging & Rule Pointers (If Shipping in Core SwarmCNS)

If your module ships as an official SwarmCNS module:

1. Add the canonical slug to `cns_config.KNOWN_MODULES` in [`framework/cns_config.py`](../../framework/cns_config.py).
2. Register a one-line rule pointer in `MODULE_POINTERS[name]` inside [`scripts/install.py`](../../scripts/install.py).
3. Update [`modules/README.md`](../../modules/README.md) with install-when / not-for guidance and a `<NAME>_RULES.md` rulebook.

### Step 4: Install Into a Test Repo & Run Full Verification

Enable the module alongside `theory` in a temporary repository, verify negative parity when disabled, and run all automated checks:

```sh
# 1. Run full unit and integration test suite
python3 -m pytest -q

# 2. Verify AST, dependency-boundary, secret-hygiene, and security invariants
python3 scripts/check_cns_invariants.py

# 3. Verify rule lint, cross-repo evidence freshness, and strict example validation
python3 framework/epic.py check-rules --strict
python3 framework/epic.py stale --strict
python3 framework/epic.py validate --strict --epic examples/EPIC_001_DEM
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Module Layout & Hook Contract (`hooks.py`)

Each module lives in its own self-contained directory at `modules/<name>/` and exposes a single `hooks.py` module entrypoint. Keeping all framework integration inside `hooks.py` lets core SwarmCNS stay decoupled from domain internals.

```text
modules/<name>/
  hooks.py            # Required entrypoint discovered by cns_config.module_hooks()
  <DOMAIN>_RULES.md   # Optional agent rulebook installed with the module
  templates/          # Optional pure-YAML cards/ and blueprints/
    cards/
    blueprints/
  <helper>.py         # Pure-stdlib domain logic
```

#### Supported `hooks.py` Attributes & Callbacks

| Symbol | Type | Purpose |
| :--- | :--- | :--- |
| `MODULE_NAME` | `str` | Canonical module slug (defaults to directory name) |
| `CARD_SCHEMA` | `dict[str, str]` | Typed front-matter fields added by this module |
| `CARD_KEYS` | `tuple[str, ...]` | Legacy list-of-strings fields (auto-typed as `list[str]`) |
| `EXTRA_STAGES` | `tuple[str, ...]` | Additional work card stage prefixes (e.g., `("EXP",)`, `("LN",)`) |
| `EXTRA_LEDGER_STAGES` | `tuple[str, ...]` | Additional non-queued ledger stage prefixes |
| `TEMPLATES_DIR` | `Path` | Optional directory containing `cards/*.yaml` and `blueprints/*.yaml` |
| `validate(epic, cards, rep)` | function | Appends domain errors and warnings to `rep.errors` / `rep.warnings` |
| `card_kg_edges(epic_name, card_id, meta)` | function | Emits Knowledge Graph edges from card metadata |
| `claim_kg_edges(epic_name, claim)` | function | Emits Knowledge Graph edges from audit claim entries |
| `site_snapshot(repo_root)` | function | Returns JSON-primitive dict stored under `snapshot["modules"][name]` |
| `register_cli(subparsers, common_parent)` | function | Registers module CLI subcommands on `epic.py` (set `parser.set_defaults(_module_handler=fn)`) |

### Typed Card Schemas & Dynamic Extra Stages

Modules add domain-specific card stages and front-matter fields declaratively so `epic.py validate --strict` catches schema errors automatically without custom boilerplate. Declare your stage prefixes in `EXTRA_STAGES` (or `EXTRA_LEDGER_STAGES` for non-queued ledger cards) and your field types in `CARD_SCHEMA`.

#### Supported `CARD_SCHEMA` Type Specifications

`cns_config.validate_typed_field()` enforces strict type validation across all registered module fields:

| Type Spec | Validation Rule |
| :--- | :--- |
| `str` | Non-boolean string value |
| `int` | Integer value (explicitly rejects Python `bool`) |
| `float` | Numeric `int` or `float` value (explicitly rejects Python `bool`) |
| `bool` | Strict boolean (`true` / `false`) |
| `list[str]` | List of non-empty strings |
| `date` | String formatted as `YYYY-MM-DD` or `YYYY-MM-DD HH:MM` |
| `enum:opt1,opt2,...` | String matching one of the listed allowed values |

#### Automatic Regex & Stage Propagation

When a module is enabled in `cns/cns_repo_config.yaml`, `EXTRA_STAGES` automatically extends SwarmCNS's stage helpers so cards like `EXP-01` or `LN-P-01` work everywhere out of the box:

- **Core stage registry:** `cns_config.all_stages()` includes your custom stage prefixes.
- **Card & migration IDs:** `cns_config.card_id_re()` and `cns_config.moved_to_re()` accept your stage prefixes during `new`, `validate`, and `moved_to`.
- **Knowledge Graph cross-references:** `streams.card_id_ref_re()` recognizes your card IDs inside Markdown notes and tables.

### Dashboard Projections (`snapshot["modules"][name]`)

Modules surface custom KPIs, tables, and audit findings in the SwarmCNS Dashboard without touching core frontend code by returning a JSON-serializable summary from `site_snapshot(repo_root)`. Keeping projections strictly data-only ensures the single-file Dashboard renders cleanly offline with zero XSS risk.

- **Snapshot mounting:** `streams.collect_repo_snapshot()` stores your return value under `snapshot["modules"][name]` (while retaining the legacy `snapshot["reasoning"]` alias for `theory`).
- **Automatic UI integration:** The Dashboard renders enabled modules inside the unclipped **`Modules ▾`** dropdown in `.tabs-bar` and injects strictly zero DOM nodes when no modules are enabled.
- **Safety boundary:** Return strictly JSON-primitive dicts, lists, strings, numbers, and booleans — never return raw HTML, `<script>` tags, or host-private paths.

### Registering Module CLI Subcommands & Templates

Modules can add `epic.py <subcommand>` commands and bundle pure-YAML templates without editing `framework/epic.py`. During startup, `epic.py build_parser()` calls `register_cli(subparsers, common_parent)` on every enabled module, and `cns_blueprints` discovers any YAML files under `TEMPLATES_DIR`.

Pass `parents=[common_parent]` on leaf subcommands so standard flags like `--repo` and `--json` work consistently across core and module commands. See the [Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) for the pure-YAML structure expected inside `TEMPLATES_DIR`.

### Zero-Trust Packaging, SHA-256 Pinning & AST Ratchets

When a module ships as an official SwarmCNS module, it participates in SwarmCNS's global trusted runtime and supply-chain verification. Every official module file is hashed into `OFFICIAL_MANIFEST.json` so `cns verify-repo --strict` and `CNS_TRUSTED_RUNTIME=1` reject tampered code automatically.

1. **Register the official module slug:** Add the module name to `cns_config.KNOWN_MODULES` (the single source of truth consumed by `scripts/install.py`).
2. **Add an agent rule pointer:** Register a one-line rule pointer in `scripts/install.py` (`MODULE_POINTERS[name]`).
3. **Verify global trusted installation:** Confirm `scripts/install_global.py` copies `modules/<name>/` into read-only `0444` `~/.cns/trusted/modules/<name>/` and pins every file's SHA-256 in `OFFICIAL_MANIFEST.json`.
4. **Pass AST & security ratchets:** Ensure `scripts/check_cns_invariants.py` passes with zero non-stdlib/PyYAML imports, zero banned APIs (`eval`, `exec`, `pickle`, `shell=True`, raw `yaml.load`), zero cross-module imports, and zero leaked secrets or local paths.

### Verification Checklist & Composition Testing

Always test multi-module composition in a temporary repository by enabling your new module alongside `theory` (`modules: [theory, <your-module>]`) and confirming zero `CARD_SCHEMA`, `EXTRA_STAGES`, CLI subcommand, or `snapshot["modules"]` collisions. Also add negative tests proving repositories with the module disabled remain 100% unchanged.

### Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| Module stage IDs (e.g., `EXP-01`) rejected by `validate` | Module not listed under `modules:` in `cns/cns_repo_config.yaml` or `EXTRA_STAGES` missing | Add the module slug to `cns_repo_config.yaml` and verify `EXTRA_STAGES` in `hooks.py` |
| `scripts/check_cns_invariants.py` fails on import | Module imported a sibling module (`modules/B`) or a third-party package outside stdlib/`PyYAML` | Move shared logic into core `framework/` or pure Python stdlib inside `modules/<name>/` |
| Module works locally but fails under `~/.cns/bin/cns` | Global trusted copy `~/.cns/trusted/` is stale relative to repo `modules/<name>/` | Re-run `python3 scripts/install_global.py --upgrade` to refresh `0444` trusted modules and `OFFICIAL_MANIFEST.json` |
| Dashboard shows raw text or breaks offline | `site_snapshot()` returned non-JSON objects or HTML markup | Return strictly JSON primitives (`dict`, `list`, `str`, `int`, `float`, `bool`, `None`) |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Optional Modules Overview](../../modules/README.md)** — Summary of the official opt-in modules (`theory`, `lean`, `experiments`, `releases`, `ops`, `github_bridge`, `trackers`, `autopilot`).
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Authoring pure-YAML card templates and loop blueprints.
- **[Releases & Postmortems Handbook](RELEASES_AND_POSTMORTEMS_HANDBOOK.md)** · **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** · **[Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)**
- **[CRM & Business Operations](CRM_OUTREACH_AND_OPS_HANDBOOK.md)** · **[SwarmCNS Architecture](../ARCHITECTURE.md)** · **[Security Model](../../SECURITY.md)** · **[Verification Ledger](../VERIFICATION.md)**

[↑ Back to Top](#table-of-contents)
