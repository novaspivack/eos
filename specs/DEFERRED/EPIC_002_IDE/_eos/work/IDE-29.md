---
id: IDE-29
title: "Unified Optional Model Router & BYO API Key Profiles (Per-Task/Role Routing Across OpenRouter, DeepSeek, Gemini, Anthropic, OpenAI, xAI, Groq, Mistral & Local Models)"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_031_HRD/S2-02"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, llm-router, api-keys, openrouter, deepseek, per-task-routing, finops, fallback-chain, companion-node, v1.10.0]
created: "2026-12-09"
created_by: owner
updated: "2026-12-10"
---

# IDE-29 — Unified Optional Model Router & BYO API Key Profiles (Per-Task Routing)

## Why This Matters

Today (`v1.9.x`), `framework/eos_chat_store.py` already supports **OpenRouter**, **OpenAI**, **Anthropic**, **Google Gemini**, **Ollama**, **LM Studio**, and **Custom OpenAI-Compatible** endpoints — **zero third-party SDK dependencies, pure stdlib HTTP, env-var-name-only storage** — *but* only for a **single global Dashboard Chat model**.

EOS cannot yet:
1. Route **specific EOS tasks or agent roles** to different user-configured model API keys (e.g., cheap `DeepSeek` or `OpenRouter` Flash for Email-to-CoS / inbox triage, `Anthropic` or `Gemini` for bounded headless workers, a distinct model family via `OpenRouter` for automated cross-model `@verifier`, and `$0` built-in rules or local Ollama when offline),
2. Offer first-class direct presets for **DeepSeek** (`DEEPSEEK_API_KEY`), **xAI / Grok** (`XAI_API_KEY`), **Groq** (`GROQ_API_KEY`), and **Mistral** (`MISTRAL_API_KEY`) alongside **OpenRouter** (`OPENROUTER_API_KEY`), OpenAI, Anthropic, Gemini, Ollama, LM Studio, and Custom OpenAI-Compatible, or
3. Share one unified, budget-capped, fallback-capable LLM router across **Dashboard Chat**, **Email-to-CoS**, **Autopilot Reflex**, **Headless Workers**, **Cross-Model Verifier**, and the **`v1.10.0` Always-On Companion Node (`IDE-28`)**.

## Scope

1. **100% Optional & Zero-Key Default:**
   - Default behavior remains **IDE-native + `$0` Built-In Commands Only** — zero API keys required for any user who runs EOS purely inside Antigravity, Claude Code, Codex, or Cursor.
   - Users opt in globally (`~/.eos/settings.json`), per-repo (gitignored `.eos-local/models.json`), or per-card (`model_profile:` frontmatter override).
2. **Expanded Zero-Dependency First-Class Provider Catalog (Pure Stdlib HTTP):**
   - Keep **OpenRouter** (`OPENROUTER_API_KEY`, `https://openrouter.ai/api/v1`) front and center as the universal multi-model router.
   - Add direct first-class presets for **DeepSeek** (`DEEPSEEK_API_KEY`, `https://api.deepseek.com/v1`, `deepseek-chat` / `deepseek-reasoner`), **xAI / Grok** (`XAI_API_KEY`, `https://api.x.ai/v1`), **Groq** (`GROQ_API_KEY`, `https://api.groq.com/openai/v1`), and **Mistral** (`MISTRAL_API_KEY`, `https://api.mistral.ai/v1`), alongside existing **Google Gemini**, **Anthropic**, **OpenAI**, **Ollama**, **LM Studio**, and **Custom OpenAI-Compatible** (`vLLM`, `LiteLLM`, `Together`, etc.).
   - **Zero-leak secret discipline:** Config files store **ONLY env var names** (never raw keys); `check-privacy --strict` and `eos doctor` reject any committed key material.
3. **Named Model Profiles & Per-Task Routing (`framework/eos_llm_router.py`):**
   - Users define reusable named profiles (e.g., `fast_cheap`, `deep_reasoner`, `verifier_alt`, `local_ollama`) and optionally bind them per EOS task/surface:
     - `dashboard_chat` (interactive Q&A / drafting)
     - `email_cos` & `inbox_triage` (inbound email classification & Owner Email-to-CoS replies)
     - `autopilot_reflex` (deterministic `$0` first, optional lightweight LLM fallback)
     - `headless_worker` / `companion_node` (used by `IDE-28` when no desktop IDE is running)
     - `cross_model_verifier` (mechanically enforces a distinct provider/model family from the author model via `verify_distinct_family`)
     - `summarizer_and_digest` (standups, phase rollovers, PR proof summaries)
   - **Ordered Fallback Chain:** Per-task fallback list (e.g., `["local_ollama", "deepseek_chat", "openrouter_flash", "deterministic_local"]`) handling `429`/timeout/outage cleanly — never silently dropping to an unapproved expensive model, and respecting `MAX_TOKENS`/`finish_reason` loudly.
4. **Hard FinOps Guardrails & Usage Ledger Integration:**
   - Every API call records actual provider, model, prompt/completion tokens, and estimated USD into EOS's FinOps ledger (`eos usage`).
   - Enforces tightening ceilings (`max_usd_per_day`, `max_usd_per_card`, `max_tokens_per_call`) — failing closed to `$0` deterministic mode + alerting the owner on cap breach.
   - Formal Lean 4 proof (`ModelRoutingBudgetGateMatrix.lean`, `0 sorry`) verifying cross-model family separation, budget-cap fail-closed behavior, and strict opt-in (zero unauthorized API spend when unconfigured).
5. **Dashboard Settings UI (`Settings -> Model Profiles & Task Routing`, 14 Locales + RTL):**
   - Clean progressive disclosure: **Simple mode** (pick one provider/model or keep `$0` local) vs. **Advanced Per-Task Routing** (assign profiles per task, configure fallback order, set daily USD cap, one-click `Test Connection` checking env var presence + live ping without ever echoing keys).

## Acceptance

- Pure-stdlib `framework/eos_llm_router.py` consumed cleanly by `eos_chat_store.py`, `eos_email_cos.py`, Autopilot, Cross-Model Verifier, and `IDE-28` Companion Node.
- First-class provider presets verified for OpenRouter, DeepSeek, Gemini, Anthropic, OpenAI, xAI, Groq, Mistral, Ollama, LM Studio, and Custom OpenAI-Compatible.
- Lean 4 `ModelRoutingBudgetGateMatrix.lean` (`0 sorry`, `0 axiom`) + full pytest coverage (including `429` fallback, `MAX_TOKENS` fail-loud, distinct-family verifier enforcement, and budget-cap downgrade to `$0`).
- Full 14-locale Dashboard Settings UI + `docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md`.

## Key facts

- Unified optional per-task model router & BYO API key profiles (OpenRouter, DeepSeek, Gemini, Anthropic, OpenAI, xAI, Groq, Mistral, Ollama/vLLM); provider presets split into `v1.9.1`, full router deferred for `v1.10.0`.

## History

- 2026-12-09 21:39 ET — created (deferred, candidate for `v1.10.0` paired with `IDE-28` Companion Node) per Project Owner request for optional per-task BYO API key routing across OpenRouter, DeepSeek, and all major/local providers.
- 2026-12-09 21:40 ET — Project Owner confirmed split: direct first-class provider presets (`DeepSeek`, `xAI / Grok`, `Groq`, `Mistral` alongside existing `OpenRouter`) land in `v1.9.1` (`EPIC_031_HRD/S2-02`); full unified per-task `eos_llm_router.py`, ordered fallback chains, cross-model verifier API routing, and FinOps hard caps ship in `v1.10.0` paired with `IDE-28`.
- 2026-12-10 10:36 ET — status deferred → moved. Part A (4 direct LLM provider presets: DeepSeek, xAI/Grok, Groq, Mistral) shipped in EPIC_031_HRD/S2-02 (v1.9.1); full per-task eos_llm_router.py split cleanly into IDE-29-B for v1.10.0.

## Remaining

- Promote into `v1.10.0` alongside `IDE-28` once `v1.9.0` and `v1.9.1` ship.
