# EOS Optional Module `releases`: Release Engineering & Incident Postmortems

**Module:** `releases` · **Status:** optional, opt-in · **Installs to:** `<EOS_DIR>/modules/releases/`
(`RELEASES_RULES.md`, `releases.py`, `hooks.py`) and adds `releases` to `modules:` in `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories that cut versioned releases, require pre-release readiness gates, auto-generate changelogs from completed EOS cards, or track production incidents and blameless postmortems.

**Core compatibility.** Core `epic.py release <CARD_ID>` releases a claimed card lock; release management commands live under `epic.py rel ...` (`init-playbook`, `draft`, `gate-check`, `postmortem`) so the core claim-release command stays 100% intact.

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

## 2. Release Playbook Profiles (`epic.py rel init-playbook`)

Configure a customizable `release_playbook:` block in `<EOS_DIR>/eos_repo_config.yaml` using `epic.py rel init-playbook`:

| Profile | Core 4-Gate Check | Formal QA (`formal_qa`) | Cross-Model `Writer != Auditor` | Visual QA (`visual_qa`) |
| :--- | :--- | :--- | :--- | :--- |
| `minimal` | Enabled (deps/bugs, `rollback_plan`, clean tree, verified receipt) | Disabled (`tier: none`) | Optional (`false`) | Disabled (`false`) |
| `standard` | Enabled | Enabled (`tier: standard`) | Optional (`false`) | Disabled (`false`) |
| `high_assurance` (`--profile high-assurance`) | Enabled | Enabled (`tier: high_assurance`) | Required (`true`) | Enabled (`true`) |

All profiles also expose customizable `i18n_sync: {enabled: false}`, `formal_qa.commands: []`, and `publish_channels: []` fields. Any stricter setting in `~/.eos/master_policy.yaml` (such as `skeptic.require_different_model_family: true` or `release_playbook` locks) applies monotonically and cannot be weakened by repo config.

---

## 3. CLI Commands (`epic.py rel ...`)

```sh
# Preview a release_playbook block without modifying eos_repo_config.yaml
python eos/epic.py rel init-playbook --profile standard

# Atomically merge a high-assurance release_playbook block into eos/eos_repo_config.yaml
python eos/epic.py rel init-playbook --profile high-assurance --write

# Run HEAD-pinned pre-release & Formal QA gate checks (exit 0 = allow_release, exit 1 = denied)
python eos/epic.py rel gate-check --epic specs/EPIC_002_REL --card REL-01

# Draft a CHANGELOG.md section from done cards and decisions since v0.9.0
python eos/epic.py rel draft --tag v1.0.0 --since v0.9.0 --out CHANGELOG.md

# Generate a blameless postmortem report from an INC-* card
python eos/epic.py rel postmortem INC-01 --epic specs/EPIC_002_REL
```

---

## 4. Mandatory Validation & `HEAD`-Pinned Drift Invalidation Gates

`epic.py validate` blocks marking a `REL-*` card `done` if any of the following hold:
1. Any `depends_on` card is unresolved (not `done` or `dropped`).
2. Any open `P0` or `P1` `BUG-*` card exists in the epic or repository.
3. Any open `SEV0` or `SEV1` `INC-*` card exists in the epic or repository.
4. `rollback_plan` is missing or empty.
5. `release_playbook:` in `<EOS_DIR>/eos_repo_config.yaml` fails schema validation.

When `release_playbook:` is configured (or `--strict-playbook` / `--require-cross-model` / `~/.eos/master_policy.yaml` is active), `epic.py rel gate-check` evaluates the 6-input fail-closed `evaluate_release_formal_qa_gate(...)` matrix and denies release on any of:
1. Open blockers, unresolved `depends_on`, open `P0`/`P1` bugs, or open `SEV0`/`SEV1` incidents (`deny_open_blockers_or_bugs`).
2. Missing or empty `rollback_plan` (`deny_missing_rollback_plan`).
3. Dirty or uncommitted Git working tree (`deny_dirty_working_tree`).
4. Missing, failed, or SHA-256 tampered verification receipt (`deny_invalid_or_missing_receipt`).
5. Post-verification Git `HEAD` drift (`receipt_git_head != HEAD` or owned-file hash mismatch — any post-verify code/config edit invalidates prior verification and requires re-verification against `HEAD`, `deny_post_verification_head_drift`).
6. Missing independent `Writer != Auditor` cross-model sign-off when required by the playbook or `~/.eos/master_policy.yaml` (`deny_missing_cross_model_signoff`).

`epic.py validate` blocks marking an `INC-*` card `done` unless it links a `root_cause_card` or lists preventive `action_items`.
