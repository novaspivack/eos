# EOS Optional Module `releases`: Release Engineering & Incident Postmortems

**Module:** `releases` · **Status:** optional, opt-in · **Installs to:** `<EOS_DIR>/modules/releases/`
(`RELEASES_RULES.md`, `releases.py`, `hooks.py`) and adds `releases` to `modules:` in `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories that cut versioned releases, require pre-release readiness gates, auto-generate changelogs from completed EOS cards, or track production incidents and blameless postmortems.

**Core compatibility.** Core `epic.py release <CARD_ID>` releases a claimed card lock; release management commands live under `epic.py rel ...` (`draft`, `gate-check`, `postmortem`) so the core claim-release command stays 100% intact.

---

## 1. Stages & Typed `CARD_SCHEMA`

- **Stages:** `REL` (release tracking cards like `REL-01`), `INC` (incident & postmortem cards like `INC-01`).

| Field | Type | Purpose |
| :--- | :--- | :--- |
| `release_tag` | `str` | Target release tag (e.g. `v1.0.0`) |
| `previous_tag` | `str` | Baseline Git tag for changelog generation |
| `release_gates` | `list[str]` | Named checklist gates (e.g. `ci_green`, `security_scan`, `migration_tested`) |
| `rollback_plan` | `str` | Explicit rollback procedure (required before `REL-*` can become `done`) |
| `incident_severity` | `enum:SEV0,SEV1,SEV2,SEV3` | Incident severity tier (`SEV0`/`SEV1` block releases) |
| `root_cause_card` | `str` | Linked root-cause card ID (e.g. `BUG-03` or `EPIC_001_APP/BUG-03`) |
| `action_items` | `list[str]` | Concrete preventive follow-on tasks |

---

## 2. CLI Commands (`epic.py rel ...`)

```sh
# Draft a CHANGELOG.md section from done cards and decisions since v0.9.0
python eos/epic.py rel draft --tag v1.0.0 --since v0.9.0 --out CHANGELOG.md

# Check pre-release gates on a REL-* card (exit 0 = ready, exit 1 = blocked)
python eos/epic.py rel gate-check REL-01 --epic specs/EPIC_002_REL

# Generate a blameless postmortem report from an INC-* card
python eos/epic.py rel postmortem INC-01 --epic specs/EPIC_002_REL
```

---

## 3. Mandatory Validation Gates

`epic.py validate` blocks marking a `REL-*` card `done` if any of the following hold:
1. Any `depends_on` card is unresolved (not `done` or `dropped`).
2. Any open `P0` or `P1` `BUG-*` card exists in the epic or repository.
3. Any open `SEV0` or `SEV1` `INC-*` card exists in the epic or repository.
4. `rollback_plan` is missing or empty.

`epic.py validate` blocks marking an `INC-*` card `done` unless it links a `root_cause_card` or lists preventive `action_items`.
