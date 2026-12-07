# Custom Modules Development Handbook

This handbook explains how to design, register, test, and package optional zero-dependency EOS modules under `modules/<name>/`. It is written for EOS maintainers and repository authors adding domain-specific schemas, CLI subcommands, validation gates, and Dashboard views without bloating core EOS.

## Table of Contents

1. [Module Architecture & Core Invariants](#1-module-architecture--core-invariants)
2. [Module Layout & Hook Contract (`hooks.py`)](#2-module-layout--hook-contract-hookspy)
3. [Typed Card Schemas & Dynamic Extra Stages](#3-typed-card-schemas--dynamic-extra-stages)
4. [Dashboard Projections (`snapshot["modules"][name]`)](#4-dashboard-projections-snapshotmodulesname)
5. [Registering Module CLI Subcommands & Templates](#5-registering-module-cli-subcommands--templates)
6. [Zero-Trust Packaging, SHA-256 Pinning & AST Ratchets](#6-zero-trust-packaging-sha-256-pinning--ast-ratchets)
7. [Verification Checklist](#7-verification-checklist)
8. [Related Documentation](#8-related-documentation)

---

## 1. Module Architecture & Core Invariants

Optional EOS modules extend EOS for specialized domains (`theory`, `lean`, `experiments`, `releases`, `ops`) while keeping core EOS clean, fast, and zero-bloat for projects that do not enable them. Rather than baking domain fields into every repo, EOS discovers enabled modules dynamically at runtime from `eos/eos_repo_config.yaml`.

Every module MUST obey five hard invariants enforced by EOS tests and AST ratchets:

1. **100% Opt-In & Invisible When Disabled:** A module is imported **only** when listed under `modules:` in `eos/eos_repo_config.yaml`. When disabled, zero module code executes and core schemas, stages, and Dashboard tabs remain unchanged.
2. **Zero External Dependencies:** Modules may use only the Python 3.10+ standard library, `PyYAML`, and core `framework/` helpers. Never add third-party packages to `framework/` or `modules/`.
3. **One-Way Dependency Boundary:** Core `framework/` files NEVER directly import `modules/*`, and modules NEVER directly import sibling modules (`modules/A` must never import `modules/B`).
4. **Multi-Repo Hook Isolation:** `eos_config._MODULE_HOOKS` caches hooks by `(resolved_module_dir, name)` so a multi-repo Dashboard or MCP server never leaks one repository's module hooks into another.
5. **Trusted Runtime SHA-256 Integrity:** Under `EOS_TRUSTED_RUNTIME=1` (`~/.eos/bin/eos`), modules load **only** from read-only `0444` `~/.eos/trusted/modules/<name>/` after verifying every `.py` file's SHA-256 against `OFFICIAL_MANIFEST.json`.

[↑ Back to Top](#table-of-contents)

---

## 2. Module Layout & Hook Contract (`hooks.py`)

Each module lives in its own self-contained directory at `modules/<name>/` and exposes a single `hooks.py` module entrypoint. Keeping all framework integration inside `hooks.py` lets core EOS stay decoupled from domain internals.

```text
modules/<name>/
  hooks.py            # Required entrypoint discovered by eos_config.module_hooks()
  <DOMAIN>_RULES.md   # Optional agent rulebook installed with the module
  templates/          # Optional pure-YAML cards/ and blueprints/
    cards/
    blueprints/
  <helper>.py         # Pure-stdlib domain logic
```

### Supported `hooks.py` Attributes & Callbacks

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

[↑ Back to Top](#table-of-contents)

---

## 3. Typed Card Schemas & Dynamic Extra Stages

Modules add domain-specific card stages and front-matter fields declaratively so `epic.py validate --strict` catches schema errors automatically without custom boilerplate. Declare your stage prefixes in `EXTRA_STAGES` (or `EXTRA_LEDGER_STAGES` for non-queued ledger cards) and your field types in `CARD_SCHEMA`.

```python
EXTRA_STAGES = ("EXP",)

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
```

### Supported `CARD_SCHEMA` Type Specifications

`eos_config.validate_typed_field()` enforces strict type validation across all registered module fields:

| Type Spec | Validation Rule |
| :--- | :--- |
| `str` | Non-boolean string value |
| `int` | Integer value (explicitly rejects Python `bool`) |
| `float` | Numeric `int` or `float` value (explicitly rejects Python `bool`) |
| `bool` | Strict boolean (`true` / `false`) |
| `list[str]` | List of non-empty strings |
| `date` | String formatted as `YYYY-MM-DD` or `YYYY-MM-DD HH:MM` |
| `enum:opt1,opt2,...` | String matching one of the listed allowed values |

### Automatic Regex & Stage Propagation

When a module is enabled in `eos/eos_repo_config.yaml`, `EXTRA_STAGES` automatically extends EOS's stage helpers so cards like `EXP-01` or `LN-P-01` work everywhere out of the box:

- **Core stage registry:** `eos_config.all_stages()` includes your custom stage prefixes.
- **Card & migration IDs:** `eos_config.card_id_re()` and `eos_config.moved_to_re()` accept your stage prefixes during `new`, `validate`, and `moved_to`.
- **Knowledge Graph cross-references:** `streams.card_id_ref_re()` recognizes your card IDs inside Markdown notes and tables.

[↑ Back to Top](#table-of-contents)

---

## 4. Dashboard Projections (`snapshot["modules"][name]`)

Modules surface custom KPIs, tables, and audit findings in the EOS Dashboard without touching core frontend code by returning a JSON-serializable summary from `site_snapshot(repo_root)`. Keeping projections strictly data-only ensures the single-file Dashboard renders cleanly offline with zero XSS risk.

```python
def site_snapshot(repo_root):
    return {
        "summary": {"total": 12, "passing": 11},
        "items": [],
    }
```

- **Snapshot mounting:** `streams.collect_repo_snapshot()` stores your return value under `snapshot["modules"][name]` (while retaining the legacy `snapshot["reasoning"]` alias for `theory`).
- **Automatic UI integration:** The Dashboard renders enabled modules inside the unclipped **`Modules ▾`** dropdown in `.tabs-bar` and injects strictly zero DOM nodes when no modules are enabled.
- **Safety boundary:** Return strictly JSON-primitive dicts, lists, strings, numbers, and booleans — never return raw HTML, `<script>` tags, or host-private paths.

[↑ Back to Top](#table-of-contents)

---

## 5. Registering Module CLI Subcommands & Templates

Modules can add `epic.py <subcommand>` commands and bundle pure-YAML templates without editing `framework/epic.py`. During startup, `epic.py build_parser()` calls `register_cli(subparsers, common_parent)` on every enabled module, and `eos_blueprints` discovers any YAML files under `TEMPLATES_DIR`.

```python
from pathlib import Path

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


def _handle_my_cmd(args, epic_mod) -> int:
    print("module command ok")
    return 0


def register_cli(subparsers, common_parent) -> None:
    p = subparsers.add_parser("mymod", help="example module commands")
    sub = p.add_subparsers(dest="mymod_cmd", required=True)
    st = sub.add_parser("status", parents=[common_parent], help="show module status")
    st.set_defaults(_module_handler=_handle_my_cmd)
```

Pass `parents=[common_parent]` on leaf subcommands so standard flags like `--repo` and `--json` work consistently across core and module commands. See the [Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) for the pure-YAML structure expected inside `TEMPLATES_DIR`.

[↑ Back to Top](#table-of-contents)

---

## 6. Zero-Trust Packaging, SHA-256 Pinning & AST Ratchets

When a module ships as an official EOS module, it participates in EOS's global trusted runtime and supply-chain verification. Every official module file is hashed into `OFFICIAL_MANIFEST.json` so `eos verify-repo --strict` and `EOS_TRUSTED_RUNTIME=1` reject tampered code automatically.

1. **Register the official module slug:** Add the module name to `eos_config.KNOWN_MODULES` (the single source of truth consumed by `scripts/install.py`).
2. **Add an agent rule pointer:** Register a one-line rule pointer in `scripts/install.py` (`MODULE_POINTERS[name]`).
3. **Verify global trusted installation:** Confirm `scripts/install_global.py` copies `modules/<name>/` into read-only `0444` `~/.eos/trusted/modules/<name>/` and pins every file's SHA-256 in `OFFICIAL_MANIFEST.json`.
4. **Pass AST & security ratchets:** Ensure `scripts/check_eos_invariants.py` passes with zero non-stdlib/PyYAML imports, zero banned APIs (`eval`, `exec`, `pickle`, `shell=True`, raw `yaml.load`), zero cross-module imports, and zero leaked secrets or local paths.

[↑ Back to Top](#table-of-contents)

---

## 7. Verification Checklist

Run the full test suite, AST invariant checks, and strict validation across the reference example before shipping a new module or modifying an existing hook.

```sh
# 1. Run full unit and integration test suite
python3 -m pytest -q

# 2. Verify AST, dependency-boundary, secret-hygiene, and security invariants
python3 scripts/check_eos_invariants.py

# 3. Verify rule lint, cross-repo evidence freshness, and strict example validation
python3 framework/epic.py check-rules --strict
python3 framework/epic.py stale --strict
python3 framework/epic.py validate --strict --epic examples/EPIC_001_DEM
```

Always test multi-module composition in a temporary repository by enabling your new module alongside `theory` (`modules: [theory, <your-module>]`) and confirming zero `CARD_SCHEMA`, `EXTRA_STAGES`, CLI subcommand, or `snapshot["modules"]` collisions. Also add negative tests proving repositories with the module disabled remain 100% unchanged.

[↑ Back to Top](#table-of-contents)

---

## 8. Related Documentation

- **[Optional Modules Overview](../../modules/README.md)** — Summary of the five official opt-in modules (`theory`, `lean`, `experiments`, `releases`, `ops`).
- **[Templates, Blueprints & Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Authoring pure-YAML card templates and loop blueprints.
- **[Releases & Postmortems Handbook](RELEASES_AND_POSTMORTEMS_HANDBOOK.md)** · **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** · **[Lean 4 Proof Swarms Handbook](LEAN_PROOF_SWARMS_HANDBOOK.md)**
- **[EOS Architecture](../ARCHITECTURE.md)** · **[Security Model](../../SECURITY.md)** · **[Verification Ledger](../VERIFICATION.md)**

[↑ Back to Top](#table-of-contents)
