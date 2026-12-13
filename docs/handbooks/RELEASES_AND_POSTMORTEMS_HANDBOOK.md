# SwarmCNS™ Releases & Incident Postmortems Handbook

Manage Git-native release readiness (`REL-*`), enforce mandatory pre-release safety gates, generate structured changelogs, and capture blameless incident postmortems (`INC-*`) using the optional `releases` module. This handbook is for maintainers and release leads who want repeatable release verification and post-incident learning stored directly inside Git.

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

The opt-in `releases` module (`modules/releases/`) adds release-engineering and incident-tracking primitives directly into SwarmCNS: dedicated `REL-*` release cards, `INC-*` incident cards, customizable pre-release playbooks, automated changelog drafting, and structured postmortem generation.

### What Problem It Solves

Software releases often fail because critical checks—open P0 bugs, active outages, unresolved task dependencies, stale test receipts, or missing rollback steps—live in scattered chat threads instead of the repository itself. Similarly, incident lessons disappear into chat logs unless follow-up fixes are mechanically required before closing an incident.

### Who It Is For

- **Maintainers and release managers** cutting tagged software releases (`vX.Y.Z`) who want a deterministic go/no-go gate.
- **On-call engineers and SRE teams** tracking production incidents (`SEV0`–`SEV3`) and converting root causes into durable postmortems and preventive work.
- **High-assurance teams** requiring clean working trees, `HEAD`-fresh test receipts, and optional cross-model sign-off before tagging.

### Key Mental Model & Core Terms

Think of `modules/releases/` as a **mechanical flight-readiness checklist wired into Git**:

- **`REL-*` Release Cards:** Dedicated release-train cards that hold the target tag, prior tag, required gates, and an explicit rollback plan. SwarmCNS refuses to mark a `REL-*` card `done` while blocking dependencies, bugs, or incidents remain open.
- **`INC-*` Incident Cards:** Structured records for production or operational outages (`SEV0`–`SEV3`). High-severity incidents (`SEV0` and `SEV1`) block releases automatically, and no `INC-*` card can close without either a linked root-cause card or concrete preventive action items.
- **`epic.py rel` vs. `epic.py release`:** Core SwarmCNS already uses `epic.py release <CARD_ID>` to unlock a claimed agent card. To stay 100% backward-compatible, all release-engineering commands live under the `epic.py rel` namespace (`init-playbook`, `gate-check`, `draft`, `postmortem`).

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role or Scenario | Trigger Event | Practical Outcome |
| :--- | :--- | :--- |
| **Release Lead Preparing `v1.0.0`** | Sprint work is finished and the team is ready to cut a Git tag | `epic.py rel gate-check` blocks tagging if any `P0`/`P1` bug, `SEV0`/`SEV1` incident, dirty file, or stale `HEAD` receipt exists |
| **On-Call SRE Handling an Outage** | Webhook worker returns 502 errors after a deployment | Creates an `INC-01` card (`SEV1`), links `BUG-14` as `root_cause_card`, and blocks the next release until fixed |
| **Blameless Postmortem Author** | An `INC-*` incident is mitigated and ready to close | `epic.py rel postmortem` renders a clean Markdown postmortem from card scope, history, key facts, root cause, and action items |
| **Maintainer Drafting Release Notes** | Ready to summarize completed work since `v0.9.0` | `epic.py rel draft` groups completed cards by category and appends matching `DECISIONS.md` rulings into `CHANGELOG.md` |
| **Regulated / High-Assurance Repo** | Policy requires fresh verification on exact release `HEAD` plus `Writer != Auditor` sign-off | `release_playbook:` enforces `require_clean_tree`, `require_head_fresh_receipts`, and `require_cross_model_signoff` mechanically |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose a team is shipping `v1.0.0` from `specs/EPIC_002_REL` after fixing a webhook outage:

1. **Incident & root-cause tracking:** During `v0.9.8`, a webhook worker 502 spike occurs. The on-call engineer opens `INC-01` (`stage: INC`, `incident_severity: SEV1`), fixes the underlying defect in `BUG-14`, records two preventive `action_items`, and closes `INC-01` as `done` after passing `epic.py verify` on `BUG-14`.
2. **Release gate check:** The release lead initializes a `standard` release playbook in `cns/cns_repo_config.yaml` and runs `epic.py rel gate-check REL-01 --epic specs/EPIC_002_REL --strict-playbook`. SwarmCNS verifies that `S2-01` and `S2-02` are `done`, zero `P0`/`P1` bugs or `SEV0`/`SEV1` incidents remain open, `rollback_plan` is filled out, the working tree is clean, and verification receipts match current `Git HEAD`.
3. **Changelog & postmortem export:** Before tagging `v1.0.0`, the maintainer runs `epic.py rel draft --tag v1.0.0 --since v0.9.0 --out CHANGELOG.md` and exports `docs/postmortems/INC-01.md` via `epic.py rel postmortem`.
4. **Final validation & Dashboard inspection:** `epic.py validate --strict --epic specs/EPIC_002_REL` exits `0`, and **Modules ▾ → Releases** in the SwarmCNS Dashboard displays the green release gate alongside `INC-01` and `REL-01`.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Install or Enable the `releases` Module

Enable `modules/releases/` only in repositories that cut versioned releases, enforce pre-release checklists, or track production incidents:

```sh
# Install or upgrade an existing SwarmCNS repository with the releases module enabled
python3 scripts/install.py --destination /path/to/repo --upgrade --with-module releases
```

This copies `cns/modules/releases/` (`RELEASES_RULES.md`, `releases.py`, `hooks.py`), adds `releases` to `cns/cns_repo_config.yaml`, activates the `REL` and `INC` card stages, and registers `epic.py rel ...` alongside `snapshot["modules"]["releases"]` (**Modules ▾ → Releases** in the SwarmCNS Dashboard).

### Step 2: Configure Your Consumer `release_playbook:` *(Optional)*

Initialize a customizable release playbook (`minimal`, `standard`, or `high_assurance`) in `cns/cns_repo_config.yaml`:

```sh
# Preview or write a release_playbook section into cns/cns_repo_config.yaml
python3 cns/epic.py rel init-playbook --profile standard --write --json
```

### Step 3: Author `REL-*` and `INC-*` Cards

Create a `REL-*` card for your release train (with an explicit `rollback_plan`) and `INC-*` cards for any incidents, linking `root_cause_card` and `action_items`:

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

### Step 4: Run Pre-Release Gates, Draft Release Notes & Validate

Verify all gates, draft your structured changelog from completed work, and validate the release epic strictly before cutting a Git tag:

```sh
# 1. Run mandatory gate checks on REL-01 (exits 0 when ready, 1 when blocked)
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_002_REL --strict-playbook

# 2. Generate a structured CHANGELOG.md draft from done cards and decisions since v0.9.0
python3 cns/epic.py rel draft --tag v1.0.0 --since v0.9.0 --out CHANGELOG.md

# 3. Validate the epic strictly before cutting the Git tag
python3 cns/epic.py validate --strict --epic specs/EPIC_002_REL
```

### Step 5: Export Blameless Postmortems (`INC-*`)

Render a clean Markdown postmortem report directly from any incident card:

```sh
# Render a structured postmortem document from INC-01
python3 cns/epic.py rel postmortem INC-01 --epic specs/EPIC_002_REL --out docs/postmortems/INC-01.md
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Stages & Typed Card Schema

The `releases` module introduces two dedicated card stages so release trains and incident records validate strictly without cluttering everyday engineering stages (`S1`–`S7`):

- **`REL-*` cards:** Track release readiness, target Git tags, verification gates, and explicit rollback instructions.
- **`INC-*` cards:** Track production or operational incidents, severity (`SEV0`–`SEV3`), root-cause linkage, and preventive action items.

| Field | Type | Used On | Purpose |
| :--- | :--- | :--- | :--- |
| `release_tag` | `str` | `REL` | Target Git tag (e.g., `v1.0.0`) |
| `previous_tag` | `str` | `REL` | Prior Git tag for changelog diffing |
| `release_gates` | `list[str]` | `REL` | Required verification gates (e.g., `ci_green`, `security_scan`, `migration_tested`) |
| `rollback_plan` | `str` | `REL` | Explicit rollback steps (mandatory before `REL-*` can be marked `done`) |
| `incident_severity` | `enum:SEV0,SEV1,SEV2,SEV3` | `INC` | Severity classification (`SEV0` and `SEV1` block releases) |
| `root_cause_card` | `str` | `INC` | Linked `BUG-*` or work card ID (`EPIC_ID/CARD_ID` supported) |
| `action_items` | `list[str]` | `INC` | Concrete preventive follow-on tasks |

### Pre-Release Gate Enforcement Matrix

Both `epic.py validate` and `epic.py rel gate-check <REL-ID>` block marking a `REL-*` card `done` whenever any of the following blockers exist:

| Release Blocker | Enforcement Rule |
| :--- | :--- |
| **Unresolved `depends_on`** | Any dependency card in `depends_on` is missing or not in `done` or `dropped` |
| **Open `P0`/`P1` Bugs** | Any open `BUG-*` card in the epic or repository has `severity: P0` or `P1` |
| **Open `SEV0`/`SEV1` Incidents** | Any open `INC-*` card in the epic or repository has `incident_severity: SEV0` or `SEV1` |
| **Missing `rollback_plan`** | `rollback_plan` is missing or blank on the `REL-*` card |
| **Dirty tree / `HEAD` drift (`release_playbook`)** | When `release_playbook:` (or `--strict-playbook`) is active, enforces clean working tree, valid SHA-256 verification receipts, `receipt_git_head == HEAD` (`cns_proof.check_receipt_head_freshness()`), and optional `Writer != Auditor` cross-model sign-off |

### Customizing `release_playbook:` (`minimal` | `standard` | `high_assurance`)

Consumer repositories can configure a minimal 4-gate release playbook (plus opt-in `formal_qa`, `visual_qa`, `i18n_sync`, and `publish_channels`) in `cns/cns_repo_config.yaml` via `epic.py rel init-playbook`:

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

### Changelog Generation & Postmortem Guarantees

- **Changelog drafting (`rel draft --tag <vX.Y.Z> --since <prev_tag>`):** Inspects Git changes since `<prev_tag>` (plus local working-tree updates), groups `done` cards by category (**Features & Engineering**, **Bug Fixes**, **Incidents & Hardening**, **Experiments**, **Release Tracking**), and appends matching `DECISIONS.md` rulings.
- **Postmortem completion invariant (`INC-*`):** When closing an `INC-*` card as `done`, `epic.py validate` requires either a linked `root_cause_card` or a non-empty `action_items` list so preventive work is never dropped. `epic.py rel postmortem` renders a clean, blameless Markdown postmortem directly from the card's `Scope`, `History`, `Key facts`, `root_cause_card`, and `action_items`.
- **Namespace isolation (`rel` vs. `release`):** Core SwarmCNS uses `epic.py release <CARD_ID>` to release an atomic agent lock; all release-engineering commands live under `epic.py rel` (`draft`, `init-playbook`, `gate-check`, `postmortem`) for 100% backward compatibility.

### Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| `rel gate-check` fails on `HEAD` drift | Code or docs changed after the last `epic.py verify` receipt | Re-run tests and `epic.py verify <CARD_ID> -- <cmd>` on current `HEAD` |
| `REL-*` blocked from `done` | Open `P0`/`P1` `BUG-*`, `SEV0`/`SEV1` `INC-*`, or blank `rollback_plan` | Resolve/drop blocking bugs or incidents and record an explicit `rollback_plan` |
| `INC-*` validation error on `done` | Missing both `root_cause_card` and `action_items` | Link the root-cause `BUG-*` card or list preventive `action_items` |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[SwarmCNS Release Playbook (Gates 0–6)](../RELEASE_PLAYBOOK.md)** — Mandatory pre-push, formal verification, visual QA, and multi-channel release standard for SwarmCNS itself
- **[Modules Overview](../../modules/README.md)** · **[Releases Module Rules](../../modules/releases/RELEASES_RULES.md)**
- **[SRE & Incident Operations Handbook](SRE_AND_INCIDENT_OPS_HANDBOOK.md)** — Read-only multi-plane SRE health rounds and incident triage loops
- **[Incident & Recovery Runbook](INCIDENT_AND_RECOVERY_RUNBOOK.md)** — Recovering stalled agent locks, collisions, and security gate failures
- **[Custom Modules Development Handbook](CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md)** — How optional SwarmCNS modules integrate with core validation and CLI subcommands
- **[User Guide](../USER_GUIDE.md)** · **[FAQ](../FAQ.md)** · **[Vocabulary](../VOCABULARY.md)** · **[Security Model](../../SECURITY.md)**

[↑ Back to Top](#table-of-contents)
