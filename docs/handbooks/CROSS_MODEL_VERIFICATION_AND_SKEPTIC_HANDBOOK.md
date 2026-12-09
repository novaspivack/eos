# Cross-Model Verification & Skeptic Handbook

Never let the same AI model grade its own homework. This beginner-friendly guide explains why single-model self-reviews miss subtle bugs, how EOS mechanically enforces **`Writer != Auditor`** across independent model families without slowing down solo work, and how to pair cross-model Skeptic QA with EOS's Crucible, Audit, Hardening, and Zero-Mock Stranger E2E methodologies.

## Table of Contents

1. [Why Never Let the Same Model Grade Its Own Homework?](#why-never-let-the-same-model-grade-its-own-homework)
2. [Who Benefits and How](#who-benefits-and-how)
3. [How Mechanical `Writer != Auditor` Works](#how-mechanical-writer--auditor-works)
4. [Step-by-Step Setup](#step-by-step-setup)
5. [PR Proof Packet Integration (`Same-Model Self-Audit` vs. Hard Block)](#pr-proof-packet-integration-same-model-self-audit-vs-hard-block)
6. [Pairing Cross-Model Verification with EOS Methodologies](#pairing-cross-model-verification-with-eos-methodologies)
7. [Troubleshooting Cheat Sheet](#troubleshooting-cheat-sheet)
8. [Related Handbooks](#related-handbooks)

---

## Why Never Let the Same Model Grade Its Own Homework?

Every large language model has **correlated blind spots**—recurring patterns in edge cases, security assumptions, concurrency races, or API contracts that feel "natural" to that model family. When you ask the same model (or even two chats using the same model family) to write a patch and then review it, the reviewer often shares the exact same blind spot as the author.

EOS solves this by separating **who builds** from **who audits**:

- **Zero solo friction by default:** Cross-model enforcement starts **OFF** (`false`) so solo developers using a single AI provider are never blocked.
- **1-line opt-in for real enforcement:** Flipping one setting (`require_different_model_family: true`) turns on mechanical **`Writer != Auditor`** enforcement at card release, Skeptic QA, and PR Proof Gate time.
- **Anti-spoofing & enterprise policy locks:** Single-vendor CLI tools cannot falsely claim a different model family, and organizations can lock cross-model verification permanently via `~/.eos/master_policy.yaml` so no project config or `--skip-cross-model` flag can weaken it.

[↑ Back to Top](#table-of-contents)

---

## Who Benefits and How

| Stakeholder | Default / Mode | Value Delivered |
| :--- | :--- | :--- |
| **Solo Developers** | Default **OFF** (`require_different_model_family: false`) | Zero friction while prototyping; PR Proof Packets still show a friendly, non-blocking `Same-Model Self-Audit` notice as a reminder |
| **Multi-Agent Teams** | 1-line opt-in (`true` in `eos/eos_repo_config.yaml`) | Catches correlated LLM blind spots automatically before `done` transitions or PR merges |
| **Enterprises & Regulated Orgs** | Monotonic `~/.eos/master_policy.yaml` (`locked_true`) | Prevents any repo or agent from bypassing `Writer != Auditor` with `--skip-cross-model` or `--skip-skeptic` |
| **Security & Audit Teams** | Allowlists + tool attestation + Lean 4 gate proofs | Enforces approved writer/auditor models, detects tool-vs-model spoofing, and audits a formally verified 128-state decision gate |

[↑ Back to Top](#table-of-contents)

---

## How Mechanical `Writer != Auditor` Works

### Canonical Model Families (Not Just Agent Names)

Changing `--agent worker-1` to `--agent reviewer-1` does not change the underlying model. EOS normalizes raw model IDs and provider slugs into **canonical model families** while preserving the raw model name for audit logs and FinOps tracking:

| Canonical Family | Example Raw Model IDs Normalized to This Family |
| :--- | :--- |
| `anthropic_claude` | `claude-sonnet-4-5`, `claude-opus-4-5`, `anthropic/claude-*` |
| `google_gemini` | `gemini-2.5-pro`, `gemini-2.5-flash`, `google/gemini-*`, Antigravity `neon` / `hydrogen` / `carbon` |
| `openai` | `gpt-5`, `gpt-4o`, `o1`, `o3`, `o4`, `codex-*`, `openai/*` |
| `xai_grok` | `grok-4`, `grok-3`, `xai/*` |
| `open_weights` | `deepseek-*`, `qwen-*`, `llama-*`, `mistral-*`, `ollama/*` |

If a writer uses `claude-sonnet-4-5` and an auditor uses `claude-opus-4-5`, EOS recognizes both belong to `anthropic_claude` and blocks same-family sign-off when cross-model verification is enabled.

### Cross-Model Attestation (`enforce_cross_model_attestation`)

When `enforce_cross_model_attestation` is `true` *(default)*, EOS cross-checks single-vendor CLI tools against the declared model family:

- **Single-vendor tools** (such as `claude-code`, `codex`, or `gemini-cli`) are pinned to their vendor family (`anthropic_claude`, `openai`, `google_gemini`). Declaring a mismatched model family triggers `cross_model_attestation_conflict`.
- **Multi-model tools** (such as `opencode`, `cursor`, `windsurf`, `cline`, `roo`, `devin`, `openhands`, `amp`, and `goose`) can host multiple model families, so any declared valid model family is accepted without conflict.

### Formally Verified Gate Logic

The 128-state decision gate (`evaluate_cross_model_audit_gate()` in `framework/eos_orchestrator.py`) is exported into `formal/lean/EOSFormal/CrossModelAuditGateMatrix.lean` and verified at EOS build time with 8 public `decide` theorems (`0 sorry`, `0 axiom`)—proving that missing metadata, attestation conflicts, same-family pairs, and locked skips always fail closed. *(End users never install Lean 4; everything runs in pure Python.)*

[↑ Back to Top](#table-of-contents)

---

## Step-by-Step Setup

### Step 1: Enable Cross-Model Verification in `eos/eos_repo_config.yaml`

For most teams, a single line under `skeptic:` enables automatic `Writer != Auditor` enforcement on every `done` transition and PR Proof check:

```yaml
# eos/eos_repo_config.yaml
skeptic:
  require_different_model_family: true
```

Want to specify approved models, pairing suggestions, and attestation rules? Add the full optional configuration block:

```yaml
# eos/eos_repo_config.yaml
skeptic:
  auto_on_done: true
  require_different_agent: true
  require_different_model_family: true
  enforce_cross_model_attestation: true
  allow_unknown_model_family: false
  allowed_writer_models:
    - google_gemini
    - openai
  allowed_auditor_models:
    - anthropic_claude
    - google_gemini
  recommended_auditor_model: anthropic_claude
  recommended_pairings:
    google_gemini: anthropic_claude
    anthropic_claude: google_gemini
    openai: anthropic_claude
```

### Configuration Key Reference

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `skeptic.require_different_model_family` | `false` | Enables mechanical `Writer != Auditor` model-family enforcement (also auto-enables `auto_on_done` QA on card completion). |
| `skeptic.require_different_agent` | `false` | Requires the `--skeptic-by` auditor handle to differ from the card's worker agent handle. |
| `skeptic.enforce_cross_model_attestation` | `true` | Rejects mismatches between a single-vendor tool (`writer_tool`/`auditor_tool`) and declared model family. |
| `skeptic.allow_unknown_model_family` | `false` | Keep `false` so missing or unrecognized model names fail closed; set `true` only if using custom private model IDs. |
| `skeptic.allowed_writer_models` | `[]` *(any)* | Optional allowlist of raw model IDs or canonical families permitted to write code. |
| `skeptic.allowed_auditor_models` | `[]` *(any)* | Optional allowlist of raw model IDs or canonical families permitted to audit cards. |
| `skeptic.recommended_auditor_model` | `null` | Single recommended auditor model surfaced in hints whenever a self-audit or missing-metadata error occurs. |
| `skeptic.recommended_pairings` | `{google_gemini: anthropic_claude, anthropic_claude: google_gemini, openai: anthropic_claude}` | Mapping (or list of `[writer, auditor]` pairs) suggesting the best cross-model counterpart for each writer family. |

### Step 2: Lock Policy Monotonically for Teams or Enterprises (`~/.eos/master_policy.yaml`)

To ensure no repository, branch, or agent can disable cross-model verification or pass `--skip-cross-model`, lock it at the workstation or parent-policy level in `~/.eos/master_policy.yaml`:

```yaml
# ~/.eos/master_policy.yaml
enabled: true
root_human_handle: alice
skeptic:
  auto_on_done: true
  require_different_model_family: true
  enforce_cross_model_attestation: true
  reopen_on_defect: true
```

Under EOS's monotonic policy engine (`Master -> Parent -> Project`), child `eos/eos_repo_config.yaml` files can **tighten** rules further, but can **never** disable `require_different_model_family` or grant `--skip-cross-model` (`locked_true`). Inspect the resolved effective policy anytime:

```sh
# Inspect merged Master -> Parent -> Project policy and upstream_locked_true keys
python3 eos/epic.py orchestrator policy --json
```

### Step 3: Claim as the Writer Model & Release with an Independent Auditor

Pass `--model-family` when claiming (or verifying) the card as the Writer, then pass `--skeptic-by` and `--auditor-model-family` when an independent Auditor reviews and releases the card as `done`:

```sh
# 1. Writer claims the card and records its model family
python3 eos/epic.py claim S1-01 \
  --agent ag-writer \
  --model-family gemini-2.5-pro \
  --epic specs/EPIC_001_APP \
  --owns-paths src/auth/

# 2. Writer runs real tests through epic.py verify (optionally stamping --model-family)
python3 eos/epic.py verify S1-01 \
  --epic specs/EPIC_001_APP \
  --model-family gemini-2.5-pro \
  -- python3 -m pytest -q tests/test_auth.py

# 3. Independent Auditor (different model family) verifies and releases the card as done
python3 eos/epic.py release S1-01 \
  --agent ag-writer \
  --status done \
  --skeptic-by claude-auditor \
  --auditor-model-family claude-sonnet-4-5 \
  --auditor-tool claude-code \
  --note "Independent cross-model audit passed" \
  --epic specs/EPIC_001_APP
```

You can also run Skeptic QA manually on completed cards in solo or team mode:

```sh
# Run solo Skeptic QA across done cards with explicit auditor attribution
python3 eos/epic.py orchestrator skeptic \
  --solo \
  --by claude-auditor \
  --auditor-model-family anthropic_claude \
  --auditor-tool claude-code \
  --epic specs/EPIC_001_APP
```

### Step 4: How Reopening a Card Clears Stale Reviews Automatically

If a completed card is later reopened (`done` -> `todo` or `in_progress`)—whether manually or automatically by Skeptic QA—EOS immediately clears `reviewer_model`, `auditor_model`, `auditor_model_family`, `auditor_tool`, `skeptic_by`, `completed_by`, and `evidence_hashes`. That guarantees an old audit stamp from a previous commit can never silently carry over to new code.

[↑ Back to Top](#table-of-contents)

---

## PR Proof Packet Integration (`Same-Model Self-Audit` vs. Hard Block)

EOS's PR Proof Gate (`epic.py check-pr` and the 5-line `Verified by EOS` GitHub Action) integrates directly with Cross-Model Verification:

- **Inherits `skeptic.require_different_model_family` automatically:** Enabling `skeptic.require_different_model_family: true` (or locking it in Master Policy) automatically sets `pr_proof.require_cross_model` to `true`, even if you do not repeat it under `pr_proof:`.
- **When disabled (`false`):** If a card has no distinct auditor or uses the same model family, the PR still passes if tests and scope are green, and the PR Proof Packet displays a transparent, non-blocking **`Notice — Same-Model Self-Audit`** line so reviewers know a single model reviewed its own work.
- **When enabled (`true`):** Same-family or unattributed sign-offs fail closed with **`fail_cross_model_signoff`** until an independent model family signs off.

```sh
# Enforce cross-model sign-off during a local PR Proof check
python3 eos/epic.py check-pr --base main --head HEAD --require-cross-model --strict
```

See the [PR Proof Packets & Trust Handbook](PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) for the complete 5-line GitHub Action walkthrough.

[↑ Back to Top](#table-of-contents)

---

## Pairing Cross-Model Verification with EOS Methodologies

Cross-model verification works best when combined with EOS's full engineering discipline stack (also available via the `/eos` slash command pack):

| Methodology / Command | When to Run It | How Cross-Model Verification Amplifies It |
| :--- | :--- | :--- |
| **`/eos-crucible`** | Before writing code on major features, pricing, or security changes | Run parallel read-only specialist reviews (Security, Scale, UX) and have a second model family challenge assumptions before locking specs |
| **`/eos-audit`** | Before closing an epic or release gate | Dispatch a cold, read-only auditor from a different model family to run Cross-Seam Bug-Hunting + Skeptic QA + Align checks (`0 P0, 0 P1, 0 P2`) |
| **`/eos-harden`** | After major feature waves or before Beta / real-money launch | Have an independent auditor verify state-machine invariants, AST CI ratchets, chaos fuzzers, and Lean 4 / TLA+ models |
| **Zero-Mock Stranger E2E** (`tests/test_stranger_cli_e2e.py`) | Before shipping any new CLI workflow or release | Run literal end-to-end `subprocess.run` CLI workflows in fresh `git init -b main` repos with isolated `HOME` (zero hand-edited card YAML or internal imports), verified by a fresh-context auditor |

[↑ Back to Top](#table-of-contents)

---

## Troubleshooting Cheat Sheet

| Error / Behavior | Cause | Exact Remediation |
| :--- | :--- | :--- |
| **`same_model_family_denied`** / **`fail_cross_model_signoff`** | Writer and Auditor resolved to the same canonical model family (e.g., `claude-sonnet-4-5` vs. `claude-opus-4-5`) | Re-audit and release using an auditor from a different family (check `recommended_pairings` in the error hint). |
| **`missing_model_family_metadata`** | `require_different_model_family` is `true`, but `--model-family` on claim or `--skeptic-by` / `--auditor-model-family` on release was omitted or unknown | Stamp `--model-family` on claim/verify and pass `--skeptic-by` + `--auditor-model-family` on release. |
| **`cross_model_attestation_conflict`** | A single-vendor CLI tool (`--session-tool claude-code`, `--auditor-tool codex`) conflicts with the declared model family | Pass the real model matching the tool, or use a multi-model tool name (`opencode`, `cursor`, `cline`, `roo`, `devin`). |
| **`self_audit_not_allowed`** | `skeptic.require_different_agent` is `true` and `--skeptic-by` was omitted or matches the card's worker agent | Pass a distinct `--skeptic-by <verifier-agent>` handle on `release` or `orchestrator skeptic`. |
| **`disallowed_writer_model`** / **`disallowed_auditor_model`** | The declared writer or auditor model is not listed in `allowed_writer_models` / `allowed_auditor_models` | Use an approved model from your `eos/eos_repo_config.yaml` allowlist. |
| **Stale `reviewer_model` disappeared after reopen** | Expected safety behavior: reopening a `done` card to `todo` or `in_progress` clears `reviewer_model` and `auditor_*` fields | Re-run tests (`epic.py verify`) and record a fresh independent audit when the updated work finishes. |
| **`skip_cross_model_denied`** / **`skip_skeptic_denied`** | `--skip-cross-model` or `--skip-skeptic` was passed while locked by `~/.eos/master_policy.yaml` or Parent Policy (`locked_true`) | Complete the real cross-model audit instead of skipping (or ask the workstation/org owner to review `master_policy.yaml`). |

### Copy-Ready Remediation Commands

```sh
# 1. Check effective policy and whether Master Policy locked cross-model verification
python3 eos/epic.py orchestrator policy --json

# 2. Release a card cleanly with an independent cross-model auditor
python3 eos/epic.py release S1-01 \
  --agent ag-writer \
  --status done \
  --skeptic-by claude-auditor \
  --auditor-model-family anthropic_claude \
  --epic specs/EPIC_001_APP

# 3. Verify the full PR Proof Gate passes cross-model sign-off locally
python3 eos/epic.py check-pr --base main --head HEAD --strict
```

[↑ Back to Top](#table-of-contents)

---

## Related Handbooks

- **[PR Proof Packets & Trust Handbook](PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)** — Complete 5-minute walkthrough for `Verified by EOS`, `Owned Files SHA-256`, signed commits, and safe fork-PR workflows
- **[Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)** — Monotonic `Master -> Parent -> Project` policy ceilings, recursive escalations, and Skeptic QA automation
- **[EOS Best Practices Handbook](EOS_BEST_PRACTICES_HANDBOOK.md)** — Adversarial Crucibles, Cold-Eye & Align audits, and Zero-Mock Stranger E2E verification
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — How EOS exports live Python gates into Lean 4 (`CrossModelAuditGateMatrix.lean`, `PrProofGateMatrix.lean`) and TLA+

[↑ Back to Top](#table-of-contents)
