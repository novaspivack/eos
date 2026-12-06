# EOS Releases & Incident Postmortems Handbook

**Git-native release engineering (`REL-*`), mandatory pre-release gates, auto-generated changelogs, and blameless incident postmortems (`INC-*`) via `modules/releases/`.**

---

## Table of Contents

1. [Overview & Installation](#1-overview--installation)
2. [Stages & Typed `CARD_SCHEMA`](#2-stages--typed-card_schema)
3. [Pre-Release Gate Enforcement](#3-pre-release-gate-enforcement)
4. [CLI Workflow (`epic.py rel ...`)](#4-cli-workflow-epicpy-rel-)
5. [Blameless Postmortems (`INC-*`)](#5-blameless-postmortems-inc-)
6. [Relationship to Core `epic.py release`](#6-relationship-to-core-epicpy-release)

---

## 1. Overview & Installation

Enable `modules/releases/` in repositories that manage versioned releases, release checklists, or production incident tracking:

```sh
python scripts/install.py --destination /path/to/repo --upgrade --with-module releases
```

This copies `eos/modules/releases/` (`RELEASES_RULES.md`, `releases.py`, `hooks.py`), adds `releases` to `eos/eos_repo_config.yaml`, enables `REL` and `INC` card stages, and registers `epic.py rel ...` plus `snapshot["modules"]["releases"]` (**Modules ▾ → Releases** in the EOS Dashboard).

[↑ Back to Table of Contents](#table-of-contents)

---

## 2. Stages & Typed `CARD_SCHEMA`

- **`REL-*` cards** track release readiness, target tags, gates, and rollback procedures.
- **`INC-*` cards** track production or operational incidents, severity (`SEV0`–`SEV3`), root-cause linkage, and preventive action items.

| Field | Type | Used On | Purpose |
| :--- | :--- | :--- | :--- |
| `release_tag` | `str` | `REL` | Target Git tag (e.g. `v1.0.0`) |
| `previous_tag` | `str` | `REL` | Prior Git tag for changelog diffing |
| `release_gates` | `list[str]` | `REL` | Required verification gates (`ci_green`, `security_scan`, etc.) |
| `rollback_plan` | `str` | `REL` | Explicit rollback steps (mandatory before `REL-*` can be `done`) |
| `incident_severity` | `enum:SEV0,SEV1,SEV2,SEV3` | `INC` | Severity classification (`SEV0`/`SEV1` block releases) |
| `root_cause_card` | `str` | `INC` | Linked `BUG-*` or work card ID (`EPIC_ID/CARD_ID` supported) |
| `action_items` | `list[str]` | `INC` | Concrete preventive follow-on tasks |

[↑ Back to Table of Contents](#table-of-contents)

---

## 3. Pre-Release Gate Enforcement

`epic.py validate` (and `epic.py rel gate-check <REL-ID>`) blocks marking a `REL-*` card `done` whenever any of the following blockers exist:

1. **Unresolved `depends_on`:** Any dependency card in `depends_on` is missing or not in `done`/`dropped`.
2. **Open `P0`/`P1` Bugs:** Any open `BUG-*` card in the epic or repository has `severity: P0` or `P1`.
3. **Open `SEV0`/`SEV1` Incidents:** Any open `INC-*` card in the epic or repository has `incident_severity: SEV0` or `SEV1`.
4. **Missing `rollback_plan`:** `rollback_plan` is missing or blank.

[↑ Back to Table of Contents](#table-of-contents)

---

## 4. CLI Workflow (`epic.py rel ...`)

```sh
# 1. Run mandatory gate checks on REL-01 (exit 0 when ready, exit 1 when blocked)
python eos/epic.py rel gate-check REL-01 --epic specs/EPIC_002_REL

# 2. Generate a structured CHANGELOG.md draft from done cards and decisions since v0.9.0
python eos/epic.py rel draft --tag v1.0.0 --since v0.9.0 --out CHANGELOG.md

# 3. Validate the epic strictly before cutting the tag
python eos/epic.py validate --strict --epic specs/EPIC_002_REL
```

`rel draft --tag <vX.Y.Z> --since <prev_tag>` inspects Git changes since `<prev_tag>` (plus local working-tree updates), groups `done` cards by category (`Features & Engineering`, `Bug Fixes`, `Incidents & Hardening`, `Experiments`, `Release Tracking`), and appends matching `DECISIONS.md` rulings.

[↑ Back to Table of Contents](#table-of-contents)

---

## 5. Blameless Postmortems (`INC-*`)

When closing an `INC-*` card as `done`, `epic.py validate` requires either `root_cause_card` or a non-empty `action_items` list. Generate a Markdown postmortem directly from the card's `Scope`, `History`, `Key facts`, `root_cause_card`, and `action_items`:

```sh
python eos/epic.py rel postmortem INC-01 --epic specs/EPIC_002_REL --out docs/postmortems/INC-01.md
```

[↑ Back to Table of Contents](#table-of-contents)

---

## 6. Relationship to Core `epic.py release`

Core EOS already uses `epic.py release <CARD_ID>` to atomically release a claimed agent lock on a work card. To preserve 100% backward compatibility with core `epic.py release`, release-engineering commands live under `epic.py rel` (`draft`, `gate-check`, `postmortem`).

---

**Related Documentation:** [Modules README](../../modules/README.md) · [Incident and Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md) · [Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md)
