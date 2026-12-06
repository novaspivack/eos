# Custom Modules Development Handbook

How to design, implement, register, test, and package optional zero-dependency EOS modules under `modules/<name>/` (`EPIC_008_BPL`).

---

## Table of Contents

1. [Module Architecture & Core Invariants](#1-module-architecture--core-invariants)
2. [Module Layout & Hook Contract (`hooks.py`)](#2-module-layout--hook-contract-hookspy)
3. [Typed `CARD_SCHEMA` & Dynamic `EXTRA_STAGES`](#3-typed-card_schema--dynamic-extra_stages)
4. [Dashboard Projections (`snapshot["modules"][name]`)](#4-dashboard-projections-snapshotmodulesname)
5. [Registering Module CLI Subcommands & Templates](#5-registering-module-cli-subcommands--templates)
6. [Zero-Trust Packaging, SHA-256 Pinning & AST Ratchets](#6-zero-trust-packaging-sha-256-pinning--ast-ratchets)
7. [Verification Checklist](#7-verification-checklist)

---

## 1. Module Architecture & Core Invariants

Optional EOS modules extend EOS for specialized domains (`theory`, `lean`, `experiments`, `releases`, `ops`) while keeping core EOS clean, fast, and zero-bloat for projects that do not enable them.

Every module MUST obey five hard invariants:

1. **100% Opt-In & Invisible When Disabled:** A module is imported **only** when listed under `modules:` in `eos/eos_repo_config.yaml`. When disabled, zero module code executes and core schemas/stages remain unchanged.
2. **Zero External Dependencies:** Only Python 3.10+ standard library + `PyYAML` (and sibling core modules). Never add third-party packages to `framework/` or `modules/`.
3. **One-Way Dependency Boundary:** Core `framework/` files NEVER directly import `modules/*`, and modules NEVER directly import sibling modules (`modules/A` must never import `modules/B`).
4. **Multi-Repo Hook Isolation:** `eos_config._MODULE_HOOKS` caches hooks by `(resolved_module_dir, name)` so a multi-repo server never leaks one repository's module hooks into another.
5. **Trusted Runtime SHA-256 Integrity:** Under `EOS_TRUSTED_RUNTIME=1` (`~/.eos/bin/eos`), modules load **only** from read-only `0444` `~/.eos/trusted/modules/<name>/` after verifying every `.py` file's SHA-256 against `OFFICIAL_MANIFEST.json`.

[↑ Back to Table of Contents](#table-of-contents)

---

## 2. Module Layout & Hook Contract (`hooks.py`)

A standard module lives at `modules/<name>/`:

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
| `EXTRA_STAGES` | `tuple[str, ...]` | Additional work card stage prefixes (e.g. `("EXP",)`, `("LN",)`) |
| `EXTRA_LEDGER_STAGES` | `tuple[str, ...]` | Additional non-queued ledger stage prefixes |
| `TEMPLATES_DIR` | `Path` | Optional directory containing `cards/*.yaml` and `blueprints/*.yaml` |
| `validate(epic, cards, rep)` | function | Appends domain errors/warnings to `rep.errors` / `rep.warnings` |
| `card_kg_edges(epic_name, card_id, meta)` | function | Emits Knowledge Graph edges from card metadata |
| `claim_kg_edges(epic_name, claim)` | function | Emits Knowledge Graph edges from audit claim entries |
| `site_snapshot(repo_root)` | function | Returns JSON-primitive dict stored under `snapshot["modules"][name]` |
| `register_cli(subparsers, common_parent)` | function | Registers module CLI subcommands on `epic.py` (set `parser.set_defaults(_module_handler=fn)`) |

[↑ Back to Table of Contents](#table-of-contents)

---

## 3. Typed `CARD_SCHEMA` & Dynamic `EXTRA_STAGES`

Declare typed card fields in `CARD_SCHEMA` so `epic.py validate --strict` catches schema errors automatically:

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

Supported type specs in `eos_config.validate_typed_field()`:

- `str`, `int` (rejects booleans), `float` (accepts `int`/`float`, rejects booleans), `bool`
- `list[str]` (non-empty strings)
- `date` (`YYYY-MM-DD` or `YYYY-MM-DD HH:MM`)
- `enum:opt1,opt2,...`

When enabled, `EXTRA_STAGES` automatically extends `eos_config.all_stages()`, `eos_config.card_id_re()`, `eos_config.moved_to_re()`, and `streams.card_id_ref_re()` so cards like `EXP-01` work across `new`, `validate`, `moved_to`, and Knowledge Graph links.

[↑ Back to Table of Contents](#table-of-contents)

---

## 4. Dashboard Projections (`snapshot["modules"][name]`)

Return strictly JSON-primitive dicts/lists/strings/numbers from `site_snapshot(repo_root)`:

```python
def site_snapshot(repo_root):
    return {
        "summary": {"total": 12, "passing": 11},
        "items": [],
    }
```

`streams.collect_repo_snapshot()` mounts the return value under `snapshot["modules"][name]` (retaining the legacy `snapshot["reasoning"]` alias for `theory`), and the Dashboard automatically renders enabled modules inside the unclipped **`Modules ▾`** dropdown in `.tabs-bar` (strictly zero DOM nodes when no modules are enabled). Never return raw HTML, `<script>` tags, or host-private paths in snapshot projections.

[↑ Back to Table of Contents](#table-of-contents)

---

## 5. Registering Module CLI Subcommands & Templates

Modules can register their own `epic.py <subcommand>` parsers cleanly without modifying core `framework/epic.py`:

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

[↑ Back to Table of Contents](#table-of-contents)

---

## 6. Zero-Trust Packaging, SHA-256 Pinning & AST Ratchets

1. Register the official module slug in `eos_config.KNOWN_MODULES` (single source of truth consumed by `scripts/install.py`).
2. Add a pointer line in `scripts/install.py` (`MODULE_POINTERS[name]`).
3. Ensure `scripts/install_global.py` copies `modules/<name>/` into read-only `0444` `~/.eos/trusted/modules/<name>/` and pins every file in `OFFICIAL_MANIFEST.json`.
4. Run `python3 scripts/check_eos_invariants.py` to verify zero non-stdlib/PyYAML imports, zero banned APIs (`eval`, `exec`, `pickle`, `shell=True`, raw `yaml.load`), zero cross-module imports, and zero leaked secrets or local paths.

[↑ Back to Table of Contents](#table-of-contents)

---

## 7. Verification Checklist

Before shipping a new module, verify:

```bash
python3 -m pytest -q
python3 scripts/check_eos_invariants.py
python3 framework/epic.py check-rules --strict
python3 framework/epic.py stale --strict
python3 framework/epic.py validate --strict --epic examples/EPIC_001_DEM
```

Also verify multi-module composition: enable your new module alongside `theory` in a temporary test repository and confirm zero `CARD_SCHEMA`, `EXTRA_STAGES`, or `snapshot["modules"]` collisions.

[↑ Back to Table of Contents](#table-of-contents)
