---
id: IDE-29-B
title: "Unified Optional Model Router & Per-Task BYO API Routing (framework/eos_llm_router.py) — Deferred Part B of IDE-29"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_033_GOV/S1-04"
owner: null
depends_on: [IDE-28]
decisions: []
spec: []
evidence: []
tags: [idea, llm-router, api-keys, openrouter, deepseek, per-task-routing, finops, fallback-chain, companion-node, v1.10.0]
created: "2026-12-10"
created_by: owner
updated: "2026-12-10"
---

# IDE-29-B — Unified Optional Per-Task Model Router & Fallback Chains (Part B)

## Scope

Deferred Part B of `IDE-29` (`v1.10.0`, paired with `IDE-28` Always-On Companion Node). Part A (first-class direct provider presets for **DeepSeek**, **xAI / Grok**, **Groq**, and **Mistral** alongside OpenRouter, OpenAI, Anthropic, Gemini, Ollama, LM Studio, and Custom OpenAI-Compatible) shipped in `v1.9.1` (`EPIC_031_HRD/S2-02`).

Remaining Part B scope for `v1.10.0`:
1. **Named Model Profiles & Per-Task Routing (`framework/eos_llm_router.py`):** Reusable profiles (`fast_cheap`, `deep_reasoner`, `verifier_alt`, `local_ollama`) optionally bound per surface (`dashboard_chat`, `email_cos`, `inbox_triage`, `autopilot_reflex`, `headless_worker`, `companion_node`, `cross_model_verifier`, `summarizer_and_digest`) with per-card `model_profile:` frontmatter overrides.
2. **Ordered Fallback Chains & Strict Failure Modes:** Explicit per-task fallback lists handling `429`/timeout/outage cleanly without ever silently escalating to an unapproved expensive model, and failing loudly on `MAX_TOKENS`/`finish_reason`.
3. **Hard FinOps Guardrails & Formal Verification:** Per-call token/USD recording in `eos usage`, hard ceilings (`max_usd_per_day`, `max_usd_per_card`, `max_tokens_per_call`) downgrading safely to `$0` deterministic mode, and Lean 4 `ModelRoutingBudgetGateMatrix.lean` (`0 sorry`, `0 axiom`).
4. **Dashboard Settings UI (`Settings -> Model Profiles & Task Routing`, 14 Locales + RTL):** Simple vs. Advanced per-task routing controls + `docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md`.

## Acceptance

- Pure-stdlib `framework/eos_llm_router.py` consumed cleanly by `eos_chat_store.py`, `eos_email_cos.py`, Autopilot, Cross-Model Verifier, and `IDE-28` Companion Node.
- Lean 4 `ModelRoutingBudgetGateMatrix.lean` (`0 sorry`, `0 axiom`) + full pytest coverage (`429` fallback, `MAX_TOKENS` fail-loud, distinct-family verifier enforcement, budget-cap downgrade to `$0`).
- Full 14-locale Dashboard Settings UI + `docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md`.

## Key facts

- Split from `IDE-29` after Part A (`4` direct LLM presets) shipped in `v1.9.1` (`EPIC_031_HRD/S2-02`); Part B remains queued for `v1.10.0` paired with `IDE-28`.

## History

- 2026-12-10 10:36 ET — created as clean deferred Part B split of `IDE-29` (`v1.10.0` per-task model router `framework/eos_llm_router.py` + fallback chains + FinOps caps) after `IDE-29` Part A shipped in `v1.9.1`.
- 2026-12-10 22:36 ET — status deferred → moved. Promoted into EOS v1.9.4 (EPIC_033_GOV/S1-04, S2-02, S3-02 per D-20261210-04; decoupled from IDE-28 Companion Node)

## Remaining

- Promote into `v1.10.0` alongside `IDE-28`.
