# EOS Releases & Incident Postmortems Handbook

This handbook covers Git-native release engineering (`REL-*`), mandatory pre-release safety gates, automated changelog generation, and blameless incident postmortems (`INC-*`) using the optional `releases` module. It is written for maintainers and release leads who want repeatable release readiness checks directly inside Git.

## Table of Contents

1. [Overview & Installation](#1-overview--installation)
2. [Stages & Typed Card Schema](#2-stages--typed-card-schema)
3. [Pre-Release Gate Enforcement & Customizable Consumer Release Playbook](#3-pre-release-gate-enforcement--customizable-consumer-release-playbook)
4. [CLI Workflow (`epic.py rel ...`)](#4-cli-workflow-epicpy-rel-)
5. [Blameless Postmortems (`INC-*`)](#5-blameless-postmortems-inc-)
6. [Relationship to Core `epic.py release`](#6-relationship-to-core-epicpy-release)
7. [Related Documentation](#7-related-documentation)

---

## 1. Overview & Installation

Software releases often fail because critical checks — open P0 bugs, active outages, unresolved blockers, or missing rollback steps — live in scattered chat messages instead of the repository itself. The opt-in `releases` module turns release readiness and post-incident learning into strict, versioned EOS cards.

Enable `modules/releases/` only in repositories that cut versioned releases, enforce pre-release checklists, or track production incidents:

```sh
# Install or upgrade an existing EOS repository with the releases module enabled
python3 scripts/install.py --destination /path/to/repo --upgrade --with-module releases
```

Enabling `releases` copies `eos/modules/releases/` (`RELEASES_RULES.md`, `releases.py`, `hooks.py`), adds `releases` to `eos/eos_repo_config.yaml`, activates the `REL` and `INC` card stages, and registers `epic.py rel ...` alongside `snapshot["modules"]["releases"]` (**Modules ▾ → Releases** in the EOS Dashboard).

[↑ Back to Top](#table-of-contents)

---

## 2. Stages & Typed Card Schema

The `releases` module introduces two dedicated card stages so release trains and incident records validate strictly without cluttering everyday engineering stages (`S1`–`S7`):

- **`REL-*` cards:** Track release readiness, target Git tags, verification gates, and explicit rollback instructions.
- **`INC-*` cards:** Track production or operational incidents, severity (`SEV0`–`SEV3`), root-cause linkage, and preventive action items.

### Typed Release & Incident Front-Matter Fields

| Field | Type | Used On | Purpose |
| :--- | :--- | :--- | :--- |
| `release_tag` | `str` | `REL` | Target Git tag (e.g., `v1.0.0`) |
| `previous_tag` | `str` | `REL` | Prior Git tag for changelog diffing |
| `release_gates` | `list[str]` | `REL` | Required verification gates (e.g., `ci_green`, `security_scan`, `migration_tested`) |
| `rollback_plan` | `str` | `REL` | Explicit rollback steps (mandatory before `REL-*` can be marked `done`) |
| `incident_severity` | `enum:SEV0,SEV1,SEV2,SEV3` | `INC` | Severity classification (`SEV0` and `SEV1` block releases) |
| `root_cause_card` | `str` | `INC` | Linked `BUG-*` or work card ID (`EPIC_ID/CARD_ID` supported) |
| `action_items` | `list[str]` | `INC` | Concrete preventive follow-on tasks |

[↑ Back to Top](#table-of-contents)

---

## 3. Pre-Release Gate Enforcement & Customizable Consumer Release Playbook

Instead of relying on memory before tagging a release, EOS enforces mechanical release blockers automatically. Both `epic.py validate` and `epic.py rel gate-check <REL-ID>` block marking a `REL-*` card `done` whenever any of the following blockers exist:

| Release Blocker | Enforcement Rule |
| :--- | :--- |
| **Unresolved `depends_on`** | Any dependency card in `depends_on` is missing or not in `done` or `dropped` |
| **Open `P0`/`P1` Bugs** | Any open `BUG-*` card in the epic or repository has `severity: P0` or `P1` |
| **Open `SEV0`/`SEV1` Incidents** | Any open `INC-*` card in the epic or repository has `incident_severity: SEV0` or `SEV1` |
| **Missing `rollback_plan`** | `rollback_plan` is missing or blank on the `REL-*` card |
| **Dirty tree / `HEAD` drift (`release_playbook`)** | When `release_playbook:` (or `--strict-playbook`) is active, enforces clean working tree, valid SHA-256 verification receipts, `receipt_git_head == HEAD` (`eos_proof.check_receipt_head_freshness()`), and optional `Writer != Auditor` cross-model sign-off |

### Customizing `release_playbook:` (`minimal` | `standard` | `high_assurance`)

Consumer repositories can configure a minimal 4-gate release playbook (plus opt-in `formal_qa`, `visual_qa`, `i18n_sync`, and `publish_channels`) in `eos/eos_repo_config.yaml` via `epic.py rel init-playbook`:

```sh
# Preview or write a release_playbook section into eos/eos_repo_config.yaml
python3 eos/epic.py rel init-playbook --profile standard --write --json
```

### Example `release_playbook:` Config (`eos/eos_repo_config.yaml`)

```yaml
release_playbook:
  profile: standard          # minimal | standard | high_assurance
  require_clean_tree: true
  require_head_fresh_receipts: true
  require_cross_model_signoff: false
  formal_qa: false
  visual_qa: false
  i18n_sync: false
```

### Example `REL-*` & `INC-*` Card Front Matter

```yaml
# REL-01.md
---
id: REL-01
title: "Release v1.0.0"
stage: REL
status: todo
release_tag: "v1.0.0"
previous_tag: "v0.9.0"
release_gates: ["tests_green", "head_receipt_fresh", "security_scan"]
rollback_plan: "Revert tag v1.0.0, redeploy v0.9.0 wheel, and open INC-* if regressions persist."
depends_on: [S2-01, S2-02]
---
```

```yaml
# INC-01.md
---
id: INC-01
title: "Webhook worker 502 spike on v0.9.8"
stage: INC
status: done
incident_severity: SEV1      # SEV0 | SEV1 | SEV2 | SEV3
root_cause_card: "BUG-14"
action_items:
  - "Add circuit breaker + retry jitter regression test in tests/test_webhooks.py"
  - "Alert when 5xx rate exceeds 1% over 5m window"
---
```

[↑ Back to Top](#table-of-contents)

---

## 4. CLI Workflow (`epic.py rel ...`)

Use `epic.py rel` commands to verify release gates before tagging, generate structured release notes from completed work, and validate the release epic strictly.

```sh
# 1. Run mandatory gate checks on REL-01 (exits 0 when ready, 1 when blocked)
python3 eos/epic.py rel gate-check REL-01 --epic specs/EPIC_002_REL --strict-playbook

# 2. Generate a structured CHANGELOG.md draft from done cards and decisions since v0.9.0
python3 eos/epic.py rel draft --tag v1.0.0 --since v0.9.0 --out CHANGELOG.md

# 3. Validate the epic strictly before cutting the Git tag
python3 eos/epic.py validate --strict --epic specs/EPIC_002_REL
```

`rel draft --tag <vX.Y.Z> --since <prev_tag>` inspects Git changes since `<prev_tag>` (plus local working-tree updates), groups `done` cards by category (**Features & Engineering**, **Bug Fixes**, **Incidents & Hardening**, **Experiments**, **Release Tracking**), and appends matching `DECISIONS.md` rulings.

[↑ Back to Top](#table-of-contents)

---

## 5. Blameless Postmortems (`INC-*`)

Every incident should produce durable institutional memory rather than a forgotten chat thread. When closing an `INC-*` card as `done`, `epic.py validate` requires either a linked `root_cause_card` or a non-empty `action_items` list so preventive work is never dropped.

Generate a clean, blameless Markdown postmortem report directly from the card's `Scope`, `History`, `Key facts`, `root_cause_card`, and `action_items`:

```sh
# Render a structured postmortem document from INC-01
python3 eos/epic.py rel postmortem INC-01 --epic specs/EPIC_002_REL --out docs/postmortems/INC-01.md
```

[↑ Back to Top](#table-of-contents)

---

## 6. Relationship to Core `epic.py release`

Core EOS already uses `epic.py release <CARD_ID>` to atomically release a claimed agent lock on a work card. To preserve 100% backward compatibility with core `epic.py release`, all release-engineering commands live under the `epic.py rel` namespace (`draft`, `init-playbook`, `gate-check`, `postmortem`).

### Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| `rel gate-check` fails on `HEAD` drift | Code or docs changed after the last `epic.py verify` receipt | Re-run tests and `epic.py verify <CARD_ID> -- <cmd>` on current `HEAD` |
| `REL-*` blocked from `done` | Open `P0`/`P1` `BUG-*`, `SEV0`/`SEV1` `INC-*`, or blank `rollback_plan` | Resolve/drop blocking bugs or incidents and record an explicit `rollback_plan` |
| `INC-*` validation error on `done` | Missing both `root_cause_card` and `action_items` | Link the root-cause `BUG-*` card or list preventive `action_items` |

[↑ Back to Top](#table-of-contents)

---

## 7. Related Documentation

- **[EOS Release Playbook (Gates 0–6)](../RELEASE_PLAYBOOK.md)** — Mandatory pre-push, formal verification, visual QA, and multi-channel release standard for EOS itself.
- **[Modules Overview](../../modules/README.md)** · **[Releases Module Rules](../../modules/releases/RELEASES_RULES.md)**
- **[Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md)** — Recovering stalled agent locks, collisions, and security gate failures.
- **[Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md)** — How optional EOS modules integrate with core validation and CLI subcommands.
- **[User Guide](../USER_GUIDE.md)** · **[FAQ](../FAQ.md)** · **[Vocabulary](../VOCABULARY.md)** · **[Security Model](../../SECURITY.md)**

[↑ Back to Top](#table-of-contents)
