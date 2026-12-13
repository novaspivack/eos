# Cross-Model Verification & Skeptic Handbook

Never let the same AI model grade its own homework. This handbook explains why single-model self-reviews miss subtle bugs, how SwarmCNS™ mechanically enforces **`Writer != Auditor`** across independent model families without slowing down solo work, and how to pair cross-model Skeptic QA with SwarmCNS's Crucible, Audit, Hardening, and Zero-Mock Stranger E2E methodologies.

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

**Cross-Model Verification** is SwarmCNS's mechanical **`Writer != Auditor`** guardrail: a card cannot be marked complete—and a PR cannot pass a cross-model PR Proof Gate—unless an agent powered by a *different* AI model family independently reviews and signs off on the work.

### What Problem It Solves

Every large language model family exhibits **correlated blind spots**—shared assumptions around edge cases, concurrency races, security boundaries, or API contracts that feel natural to that model family. Asking two chats on the same model family to write a patch and review it often reproduces the exact same oversight, while changing an agent's `--agent` nickname alone does nothing to diversify the underlying model.

### Who It Is For

- **Solo developers** who want zero friction while prototyping (cross-model enforcement starts **OFF** by default) plus a gentle reminder in PR Proof Packets whenever work was self-audited.
- **Multi-agent teams** running mixed models (such as Gemini, Claude, GPT/Codex, or Grok) who want mechanical cross-model review before changes land on `main`.
- **Enterprises and security teams** who need approved model allowlists, anti-spoofing tool attestation, and non-bypassable workstation/organization policy locks.

### Key Mental Model & Core Terms

Think of cross-model verification as **two-person integrity across model architectures**:

- **Writer vs. Auditor:** The **Writer** claims, implements, and verifies the card (`--model-family`); the **Auditor** inspects and signs off at release or Skeptic QA time (`--skeptic-by`, `--auditor-model-family`).
- **Canonical Model Family:** SwarmCNS normalizes raw model names (such as `claude-sonnet-4-5` and `claude-opus-4-5`) into five canonical families (`anthropic_claude`, `google_gemini`, `openai`, `xai_grok`, `open_weights`) so two models from the same vendor cannot approve each other when cross-model mode is enabled.
- **Cross-Model Attestation:** Single-vendor CLI tools (such as `claude-code`, `codex`, or `gemini-cli`) are pinned to their vendor family so an agent cannot spoof a different model family.
- **Monotonic Master Policy:** An organization or workstation policy (`~/.cns/master_policy.yaml`) can lock cross-model enforcement (`locked_true`) so child repos and `--skip-cross-model` flags can never weaken it.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Stakeholder | Default / Mode | Value Delivered |
| :--- | :--- | :--- |
| **Solo Developers** | Default **OFF** (`require_different_model_family: false`) | Zero friction while prototyping; PR Proof Packets still show a friendly, non-blocking `Same-Model Self-Audit` notice as a reminder |
| **Multi-Agent Teams** | 1-line opt-in (`true` in `cns/cns_repo_config.yaml`) | Catches correlated LLM blind spots automatically before `done` transitions or PR merges |
| **Enterprises & Regulated Orgs** | Monotonic `~/.cns/master_policy.yaml` (`locked_true`) | Prevents any repo or agent from bypassing `Writer != Auditor` with `--skip-cross-model` or `--skip-skeptic` |
| **Security & Audit Teams** | Allowlists + tool attestation + Lean 4 gate proofs | Enforces approved writer/auditor models, detects tool-vs-model spoofing, and audits a formally verified 128-state decision gate |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose your team enables `require_different_model_family: true` in `cns/cns_repo_config.yaml` and needs to ship an authentication fix on card `S1-01` (`src/auth/`):

1. **Writer claims and implements:** An agent running Gemini (`ag-writer`, `--model-family gemini-2.5-pro`) claims `S1-01`, edits `src/auth/`, and runs real tests via `epic.py verify S1-01 --model-family gemini-2.5-pro`.
2. **Same-family self-audit is blocked:** If another Gemini session attempts to release `S1-01` as `done` (or if `ag-writer` omits independent auditor attribution), SwarmCNS resolves both to `google_gemini` and rejects the release (`same_model_family_denied` or `missing_model_family_metadata`), surfacing the recommended counterpart from `recommended_pairings` (`anthropic_claude`).
3. **Independent Auditor signs off:** A second session running Claude Code (`claude-auditor`, `--auditor-model-family claude-sonnet-4-5`, `--auditor-tool claude-code`) inspects the diff and tests, confirms `claude-code` attests cleanly to `anthropic_claude`, and releases `S1-01` as `done`.
4. **PR Proof Packet reflects verified sign-off:** Running `epic.py check-pr --base main --head HEAD --strict` succeeds with independent cross-model attribution (`require_cross_model` inherited automatically).
5. **Reopening clears stale stamps:** If a follow-up defect reopens `S1-01` (`done` -> `in_progress`), SwarmCNS clears all prior `reviewer_model`, `auditor_*`, `skeptic_by`, `completed_by`, and `evidence_hashes` metadata immediately so old approvals can never carry forward onto modified code.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Enable Cross-Model Verification in `cns/cns_repo_config.yaml`

For most teams, a single line under `skeptic:` enables automatic `Writer != Auditor` enforcement on every `done` transition and PR Proof check:

```yaml
# cns/cns_repo_config.yaml
skeptic:
  require_different_model_family: true
```

To specify approved models, pairing suggestions, and attestation rules, add the full optional configuration block:

```yaml
# cns/cns_repo_config.yaml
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

### Step 2: Lock Policy Monotonically for Teams or Enterprises *(Optional)*

To ensure no repository, branch, or agent can disable cross-model verification or pass `--skip-cross-model`, lock it at the workstation or parent-policy level in `~/.cns/master_policy.yaml`:

```yaml
# ~/.cns/master_policy.yaml
enabled: true
root_human_handle: alice
skeptic:
  auto_on_done: true
  require_different_model_family: true
  enforce_cross_model_attestation: true
  reopen_on_defect: true
```

Inspect the merged `Master -> Parent -> Project` policy and `upstream_locked_true` keys anytime:

```sh
# Inspect merged Master -> Parent -> Project policy and upstream_locked_true keys
python3 cns/epic.py orchestrator policy --json
```

### Step 3: Claim & Verify as the Writer Model

Pass `--model-family` when claiming and verifying the card as the Writer:

```sh
# 1. Writer claims the card and records its model family
python3 cns/epic.py claim S1-01 \
  --agent ag-writer \
  --model-family gemini-2.5-pro \
  --epic specs/EPIC_001_APP \
  --owns-paths src/auth/

# 2. Writer runs real tests through epic.py verify (optionally stamping --model-family)
python3 cns/epic.py verify S1-01 \
  --epic specs/EPIC_001_APP \
  --model-family gemini-2.5-pro \
  -- python3 -m pytest -q tests/test_auth.py
```

### Step 4: Release with an Independent Cross-Model Auditor

Have an Auditor from a different model family verify and release the card as `done` (or run Skeptic QA manually):

```sh
# 1. Independent Auditor (different model family) verifies and releases the card as done
python3 cns/epic.py release S1-01 \
  --agent ag-writer \
  --status done \
  --skeptic-by claude-auditor \
  --auditor-model-family claude-sonnet-4-5 \
  --auditor-tool claude-code \
  --note "Independent cross-model audit passed" \
  --epic specs/EPIC_001_APP

# 2. Or run solo Skeptic QA across done cards with explicit auditor attribution
python3 cns/epic.py orchestrator skeptic \
  --solo \
  --by claude-auditor \
  --auditor-model-family anthropic_claude \
  --auditor-tool claude-code \
  --epic specs/EPIC_001_APP
```

### Step 5: Verify PR Proof Gate Integration

Verify locally that your branch satisfies cross-model PR Proof requirements before pushing:

```sh
# Enforce cross-model sign-off during a local PR Proof check
python3 cns/epic.py check-pr --base main --head HEAD --require-cross-model --strict
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Canonical Model Families & Normalization

Changing `--agent worker-1` to `--agent reviewer-1` does not change the underlying model. SwarmCNS normalizes raw model IDs and provider slugs into **canonical model families** while preserving the raw model name for audit logs and FinOps tracking:

| Canonical Family | Example Raw Model IDs Normalized to This Family |
| :--- | :--- |
| `anthropic_claude` | `claude-sonnet-4-5`, `claude-opus-4-5`, `anthropic/claude-*` |
| `google_gemini` | `gemini-2.5-pro`, `gemini-2.5-flash`, `google/gemini-*`, Antigravity `neon` / `hydrogen` / `carbon` |
| `openai` | `gpt-5`, `gpt-4o`, `o1`, `o3`, `o4`, `codex-*`, `openai/*` |
| `xai_grok` | `grok-4`, `grok-3`, `xai/*` |
| `open_weights` | `deepseek-*`, `qwen-*`, `llama-*`, `mistral-*`, `ollama/*` |

OpenRouter slugs (`openrouter:anthropic/claude-*`, `openrouter:google/gemini-*`, etc.) are unwrapped to their underlying vendor family on **every** primary and fallback hop via `cns_llm_router.resolve_model_family()`, while ambiguous `openrouter/auto` resolves to `"unknown"` and fails closed under cross-model verification.

If a writer uses `claude-sonnet-4-5` and an auditor uses `claude-opus-4-5`, SwarmCNS recognizes both belong to `anthropic_claude` and blocks same-family sign-off when cross-model verification is enabled.

### Cross-Model Tool Attestation (`enforce_cross_model_attestation`)

When `enforce_cross_model_attestation` is `true` *(default)*, SwarmCNS cross-checks single-vendor CLI tools against the declared model family:

- **Single-vendor tools** (such as `claude-code`, `codex`, or `gemini-cli`) are pinned to their vendor family (`anthropic_claude`, `openai`, `google_gemini`). Declaring a mismatched model family triggers `cross_model_attestation_conflict`.
- **Multi-model tools** (such as `opencode`, `cursor`, `windsurf`, `cline`, `roo`, `devin`, `openhands`, `amp`, and `goose`) can host multiple model families, so any declared valid model family is accepted without conflict.

### Monotonic Policy Engine & Formally Verified Gate Logic

- **Monotonic `Master -> Parent -> Project` hierarchy:** Child `cns/cns_repo_config.yaml` files can **tighten** rules further, but can **never** disable `require_different_model_family` or grant `--skip-cross-model` (`locked_true`) once locked upstream in `~/.cns/master_policy.yaml`.
- **Formally verified 128-state gate:** `evaluate_cross_model_audit_gate()` in `framework/cns_orchestrator.py` is exported into `formal/lean/CnsFormal/CrossModelAuditGateMatrix.lean` and verified at SwarmCNS build time with 8 public `decide` theorems (`0 sorry`, `0 axiom`)—proving that missing metadata, attestation conflicts, same-family pairs, and locked skips always fail closed. *(End users never install Lean 4; everything runs in pure Python.)*

### Configuration Key Reference (`skeptic.*`)

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `skeptic.scope` | `delivery_epics` | Scope of `auto_on_done`: `delivery_epics` (engineering epics only; stops false friction on non-code standing streams), `all`, or `code_cards`. |
| `skeptic.require_different_model_family` | `false` | Enables mechanical `Writer != Auditor` model-family enforcement (also auto-enables `auto_on_done` QA on card completion). |
| `skeptic.require_different_agent` | `false` | Requires the `--skeptic-by` auditor handle to differ from the card's worker agent handle. |
| `skeptic.enforce_cross_model_attestation` | `true` | Rejects mismatches between a single-vendor tool (`writer_tool`/`auditor_tool`) and declared model family. |
| `skeptic.allow_unknown_model_family` | `false` | Keep `false` so missing or unrecognized model names fail closed; set `true` only if using custom private model IDs. |
| `skeptic.allowed_writer_models` | `[]` *(any)* | Optional allowlist of raw model IDs or canonical families permitted to write code. |
| `skeptic.allowed_auditor_models` | `[]` *(any)* | Optional allowlist of raw model IDs or canonical families permitted to audit cards. |
| `skeptic.recommended_auditor_model` | `null` | Single recommended auditor model surfaced in hints whenever a self-audit or missing-metadata error occurs. |
| `skeptic.recommended_pairings` | `{google_gemini: anthropic_claude, anthropic_claude: google_gemini, openai: anthropic_claude}` | Mapping (or list of `[writer, auditor]` pairs) suggesting the best cross-model counterpart for each writer family. |

### PR Proof Packet Integration, Stream-Scoped Skeptic & 3-Tier `--override-skeptic`

- **Stream-scoped `skeptic_policy` & non-overridable code guard:** Individual streams in `cns_repo_config.yaml` (or gitignored `.cns-local/cns_local_streams.yaml` for private streams) can set `skeptic_policy` to `inherit`, `require`, `skip_non_code` (default on `inbox`, `crm`, `notes`, `ideas`, `watchlist`), or `skip`. **Code-touching cards are never exempted:** any card with non-empty code `owns_paths`, git diff outside the stream's `_cns/` directory, or inside a `delivery_epic` still requires Skeptic QA (`cns_backlog.promote_card` also blocks laundering code cards into skip streams).
- **3-tier pre-mutation `--override-skeptic` gate (`SkepticDoneGateMatrix.lean`):** Authorization executes **before** writing `status: done` (eliminating transient `done` states):
  - **Explicit Human (Interactive CLI / CSRF+Host writable Dashboard):** Allowed with mandatory non-empty `--override-reason` unless Master Policy sets `lock_even_for_human: true`.
  - **Mandated Orchestrator Agent:** Default DENY; allowed only when all 4 mechanical proofs hold (`allow_mandated_orchestrator_override: true`, human-activated `mandates.yaml` rule for `action: skeptic_override` matching `leader_id`, orchestrator != writer/holder, non-empty reason).
  - **Worker Agent / MCP Client:** Unconditionally denied (`cns_override_skeptic`/`cns_skip_skeptic` are blocked in `HUMAN_ONLY_ESCAPE_TOOLS` and absent from `cns_release`).
  - **Honest provenance:** Overrides stamp `skeptic_override_by`, `skeptic_override_actor_kind`, `skeptic_override_reason`, and `skeptic_override_at` (never forging `skeptic_by`), log to `.cns-local/flight_recorder.jsonl`, and surface transparently in `cns_proof.py`.
- **Inherits `skeptic.require_different_model_family` automatically:** Enabling `skeptic.require_different_model_family: true` (or locking it in Master Policy) automatically sets `pr_proof.require_cross_model` to `true`, even if omitted under `pr_proof:`.
- **`Same-Model Self-Audit` vs. hard block:** When disabled (`false`), PRs without a distinct auditor still pass if tests and scope are green, and the PR Proof Packet displays a transparent, non-blocking **`Notice — Same-Model Self-Audit`** line. When enabled (`true`), same-family or unattributed sign-offs fail closed with **`fail_cross_model_signoff`**.
- **Automatic clearing on card reopen:** Reopening a completed card (`done` -> `todo` or `in_progress`)—whether manually or automatically by Skeptic QA—immediately clears `reviewer_model`, `auditor_model`, `auditor_model_family`, `auditor_tool`, `skeptic_by`, `completed_by`, and `evidence_hashes` so stale audit stamps can never carry over to new code.

### Pairing Cross-Model Verification with SwarmCNS Methodologies

Cross-model verification works best when combined with SwarmCNS's full engineering discipline stack (also available via the `/eos` slash command pack):

| Methodology / Command | When to Run It | How Cross-Model Verification Amplifies It |
| :--- | :--- | :--- |
| **`/cns-crucible`** | Before writing code on major features, pricing, or security changes | Run parallel read-only specialist reviews (Security, Scale, UX) and have a second model family challenge assumptions before locking specs |
| **`/cns-audit`** | Before closing an epic or release gate | Dispatch a cold, read-only auditor from a different model family to run Cross-Seam Bug-Hunting + Skeptic QA + Align checks (`0 P0, 0 P1, 0 P2`) |
| **`/cns-harden`** | After major feature waves or before Beta / real-money launch | Have an independent auditor verify state-machine invariants, AST CI ratchets, chaos fuzzers, and Lean 4 / TLA+ models |
| **Zero-Mock Stranger E2E** (`tests/test_stranger_cli_e2e.py`) | Before shipping any new CLI workflow or release | Run literal end-to-end `subprocess.run` CLI workflows in fresh `git init -b main` repos with isolated `HOME` (zero hand-edited card YAML or internal imports), verified by a fresh-context auditor |

### Troubleshooting Cheat Sheet & Remediation Commands

| Error / Behavior | Cause | Exact Remediation |
| :--- | :--- | :--- |
| **`same_model_family_denied`** / **`fail_cross_model_signoff`** | Writer and Auditor resolved to the same canonical model family (e.g., `claude-sonnet-4-5` vs. `claude-opus-4-5`) | Re-audit and release using an auditor from a different family (check `recommended_pairings` in the error hint). |
| **`missing_model_family_metadata`** | `require_different_model_family` is `true`, but `--model-family` on claim or `--skeptic-by` / `--auditor-model-family` on release was omitted or unknown | Stamp `--model-family` on claim/verify and pass `--skeptic-by` + `--auditor-model-family` on release. |
| **`cross_model_attestation_conflict`** | A single-vendor CLI tool (`--session-tool claude-code`, `--auditor-tool codex`) conflicts with the declared model family | Pass the real model matching the tool, or use a multi-model tool name (`opencode`, `cursor`, `cline`, `roo`, `devin`). |
| **`self_audit_not_allowed`** | `skeptic.require_different_agent` is `true` and `--skeptic-by` was omitted or matches the card's worker agent | Pass a distinct `--skeptic-by <verifier-agent>` handle on `release` or `orchestrator skeptic`. |
| **`disallowed_writer_model`** / **`disallowed_auditor_model`** | The declared writer or auditor model is not listed in `allowed_writer_models` / `allowed_auditor_models` | Use an approved model from your `cns/cns_repo_config.yaml` allowlist. |
| **Stale `reviewer_model` disappeared after reopen** | Expected safety behavior: reopening a `done` card to `todo` or `in_progress` clears `reviewer_model` and `auditor_*` fields | Re-run tests (`epic.py verify`) and record a fresh independent audit when the updated work finishes. |
| **`skip_cross_model_denied`** / **`skip_skeptic_denied`** | `--skip-cross-model` or `--skip-skeptic` was passed while locked by `~/.cns/master_policy.yaml` or Parent Policy (`locked_true`) | Complete the real cross-model audit instead of skipping (or ask the workstation/org owner to review `master_policy.yaml`). |

```sh
# 1. Check effective policy and whether Master Policy locked cross-model verification
python3 cns/epic.py orchestrator policy --json

# 2. Release a card cleanly with an independent cross-model auditor
python3 cns/epic.py release S1-01 \
  --agent ag-writer \
  --status done \
  --skeptic-by claude-auditor \
  --auditor-model-family anthropic_claude \
  --epic specs/EPIC_001_APP

# 3. Verify the full PR Proof Gate passes cross-model sign-off locally
python3 cns/epic.py check-pr --base main --head HEAD --strict
```

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[PR Proof Packets & Trust Handbook](PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)** — Complete 5-minute walkthrough for `Verified by SwarmCNS`, `Owned Files SHA-256`, signed commits, and safe fork-PR workflows
- **[Metaswarm Master Orchestrator Handbook](METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)** — Monotonic `Master -> Parent -> Project` policy ceilings, recursive escalations, and Skeptic QA automation
- **[SwarmCNS Best Practices Handbook](CNS_BEST_PRACTICES_HANDBOOK.md)** — Adversarial Crucibles, Cold-Eye & Align audits, and Zero-Mock Stranger E2E verification
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — How SwarmCNS exports live Python gates into Lean 4 (`CrossModelAuditGateMatrix.lean`, `PrProofGateMatrix.lean`) and TLA+

[↑ Back to Top](#table-of-contents)
