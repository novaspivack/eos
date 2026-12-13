# Optional Per-Task Model Routing, OpenRouter & API Keys Handbook

Configure optional per-task LLM model routing, OpenRouter access, local Ollama/LM Studio endpoints, ordered fallback chains, and hard daily USD spending caps across SwarmCNS™ without storing raw API keys in Git or breaking SwarmCNS's `$0` zero-API-key default.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

SwarmCNS runs **100% free and offline by default (`$0` / zero API keys)**. Core coordination, card lifecycles, formal gates, and built-in slash commands never require an LLM API key. When you *do* want AI assistance for natural-language Dashboard chat, email Chief of Staff drafting, inbox triage, reactive reflexes, headless workers, cross-model verification, or periodic digests, SwarmCNS routes calls through one unified, pure-stdlib module (`framework/cns_llm_router.py`).

Instead of scattering provider URLs or API secrets across scripts and repos, SwarmCNS stores **named model profiles** and **per-task surface bindings** in a local, gitignored, owner-only (`0o600`) file `.eos-local/models.json`. That file saves **only environment-variable names** (such as `OPENROUTER_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY`), never raw secret values.

Key guarantees built into the router:

- **`$0` Local-First Default:** Every surface starts on `local_default` (`Built-In Commands Only ($0, No AI)`). Even when AI profiles are configured, exceeding your daily or per-card USD cap automatically downgrades cleanly back to `$0` deterministic mode and posts a deduplicated alert in Owner Inbox.
- **OpenRouter + 11 Other Provider Presets (`12` Total):** Route cleanly to `local`, `ollama`, `lmstudio`, `openrouter`, `openai`, `anthropic`, `gemini`, `deepseek`, `xai`, `groq`, `mistral`, or any custom OpenAI-compatible server (`openai_compat`).
- **Anti-Escalation Cost Guard:** Fallback chains stop unexpected bill spikes by blocking hops into a higher cost tier (`zero < low < standard < frontier`) unless you explicitly allow escalation and remain under your USD caps.
- **OpenRouter-Aware Cross-Model Verification:** When `cross_model_verifier` runs, SwarmCNS resolves the underlying vendor family on **every** primary and fallback hop (for example, mapping `openrouter:anthropic/claude-sonnet-4` to `anthropic_claude` and failing closed on `openrouter/auto`).
- **SSRF Defense & Fail-Loud Truncation:** Cloud endpoints require HTTPS and block private/link-local/metadata IPs and HTTP redirects; truncated responses (`MAX_TOKENS` / `length`) fail loudly (`truncated_max_tokens`) instead of silently corrupting JSON.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Who & Scenario | Trigger | How SwarmCNS Model Routing Helps |
| :--- | :--- | :--- |
| **Solo Developer (`$0` Local LLM)** | Wants natural-language Dashboard chat & digest summaries with zero cloud spend | Binds `dashboard_chat` and `summarizer_and_digest` to `local_ollama` (`127.0.0.1:11434`), keeping cloud APIs completely unconfigured. |
| **Multi-Model Team (OpenRouter Single Key)** | Wants one billing account while keeping `Writer != Auditor` strict | Creates `fast_or` (`openai/gpt-4.1-mini`) for `inbox_triage` and `claude_auditor` (`anthropic/claude-sonnet-4`) for `cross_model_verifier` using `OPENROUTER_API_KEY` + `data_collection: "deny"`. |
| **Cost-Capped Overnight Autopilot** | Runs headless workers and reflex hooks overnight with strict spend protection | Sets `max_usd_per_day` and `max_usd_per_card`; any cap breach downgrades to `$0` local mode and raises a single Owner Inbox alert instead of burning runaway credits. |
| **Resilient Hybrid Stack (`local_first_3_tier`)** | Prefers free local Ollama when on laptop GPU, falling back to cloud only when needed | Applies the `local_first_3_tier` preset (`local_ollama` → `low_tier` → `standard_tier`) with circuit breakers and explicit escalation control. |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose a maintainer wants **zero-cost local models first** for Dashboard Chat and Summarization, a **low-cost OpenRouter fallback** if Ollama is stopped, and a **strictly distinct vendor family** for Cross-Model Verification — all capped at `$2.50/day`.

1. **Export the API key in your shell (never stored in Git or `.eos-local/models.json`):**

```sh
export OPENROUTER_API_KEY="sk-or-v1-..."
```

2. **Create named profiles and apply the 3-tier routing preset:**

```sh
# 1. Define a zero-cost local Ollama profile and a low-cost OpenRouter profile
python3 eos/epic.py models profile local_ollama --provider ollama --model qwen2.5:14b
python3 eos/epic.py models profile fast_or --provider openrouter --model openai/gpt-4.1-mini --api-key-env OPENROUTER_API_KEY --cost-tier low --data-collection deny

# 2. Apply the local-first 3-tier preset and enforce a $2.50/day + $0.35/card hard cap
python3 eos/epic.py models set --preset local_first_3_tier --max-usd-per-day 2.50 --max-usd-per-card 0.35
```

3. **Bind `dashboard_chat` and `cross_model_verifier` explicitly and verify connectivity:**

```sh
# 3. Allow fallback to fast_or if Ollama is offline (requires --allow-escalation because low > zero)
python3 eos/epic.py models set --surface dashboard_chat --profile local_ollama --fallbacks fast_or --allow-escalation

# 4. Verify live auth & SSRF checks without echoing any key bytes
python3 eos/epic.py models test --profile fast_or
python3 eos/epic.py models status
```

4. **Check results in the Dashboard:** Open **Settings → Models & AI** (`http://127.0.0.1:8765`) in `Simple` mode to see your active preset and test buttons, or toggle `Advanced` to inspect per-surface fallbacks, circuit-breaker status, and live USD caps.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1 — Inspect Your Effective Configuration

See what SwarmCNS currently uses across all 7 active task surfaces (`local_default` `$0` by default):

```sh
python3 eos/epic.py models status
```

Add `--json` for machine-readable output:

```sh
python3 eos/epic.py models status --json
```

### Step 2 — Choose Simple Setup (Dashboard) or CLI Profiles

- **In the Dashboard (`site serve --writable`):** Click **Settings → Models & AI**. In **Simple** mode, pick a provider preset (`Built-In Commands Only ($0)`, `Ollama`, `LM Studio`, `OpenRouter`, `OpenAI`, `Anthropic`, `Google Gemini`, etc.), enter the model ID and **environment variable name** (never paste a raw secret into config fields), and click **Test Connection**.
- **In the CLI:** Create reusable named profiles with `epic.py models profile`:

```sh
# Local LM Studio ($0)
python3 eos/epic.py models profile studio_local --provider lmstudio --model local-model --cost-tier zero

# Anthropic Claude (standard tier, reads ANTHROPIC_API_KEY from environment)
python3 eos/epic.py models profile claude_std --provider anthropic --model claude-sonnet-4-20250514 --api-key-env ANTHROPIC_API_KEY --cost-tier standard
```

### Step 3 — Bind Surfaces, Fallback Chains & Hard Caps

Bind any surface to a primary profile and up to `4` fallback profiles (`5` total hops max):

```sh
python3 eos/epic.py models set --surface email_cos --profile claude_std --fallbacks studio_local
```

Set conservative hard caps (`max_usd_per_day`, `max_usd_per_card`, `max_tokens_per_call`):

```sh
python3 eos/epic.py models set --max-usd-per-day 5.00 --max-usd-per-card 0.50 --max-tokens-per-call 16384
```

### Step 4 — Test Profiles Before Running Workflows

Test SSRF validation, URL reachability, and auth headers safely (SwarmCNS scrubs secrets from errors and caps responses at `4 MiB`):

```sh
python3 eos/epic.py models test --surface email_cos
```

### Step 5 — Monitor Spend in FinOps & Owner Inbox

Every routed call records token and USD telemetry into SwarmCNS FinOps (`eos usage`):

```sh
python3 eos/epic.py usage show
```

If daily spend hits `max_usd_per_day` (or Policy Studio's monotonic `daily_cap_usd` ceiling), SwarmCNS downgrades paid surfaces to `$0` deterministic mode and logs a single deduplicated `[Model Router Cap]` notice in Owner Inbox.

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### 5.1 Provider Catalog (`12` Built-In Presets)

| Provider ID | Wire Format | Default Cost Tier | Default Base URL | Default Env Var |
| :--- | :--- | :--- | :--- | :--- |
| `local` | Deterministic `$0` (no HTTP) | `zero` | *(none)* | *(none)* |
| `ollama` | `openai_compat` | `zero` | `http://127.0.0.1:11434/v1` | *(none)* |
| `lmstudio` | `openai_compat` | `zero` | `http://127.0.0.1:1234/v1` | *(none)* |
| `openrouter` | `openai_compat` | `standard` | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` |
| `openai` | `openai_compat` | `standard` | `https://api.openai.com/v1` | `OPENAI_API_KEY` |
| `anthropic` | `anthropic` (`/v1/messages`) | `standard` | `https://api.anthropic.com/v1` | `ANTHROPIC_API_KEY` |
| `gemini` | `gemini` (REST API) | `standard` | `https://generativelanguage.googleapis.com/v1beta` | `GEMINI_API_KEY` |
| `deepseek` | `openai_compat` | `low` | `https://api.deepseek.com/v1` | `DEEPSEEK_API_KEY` |
| `xai` | `openai_compat` | `standard` | `https://api.x.ai/v1` | `XAI_API_KEY` |
| `groq` | `openai_compat` | `low` | `https://api.groq.com/openai/v1` | `GROQ_API_KEY` |
| `mistral` | `openai_compat` | `low` | `https://api.mistral.ai/v1` | `MISTRAL_API_KEY` |
| `openai_compat` | `openai_compat` | `zero` | `http://127.0.0.1:8000/v1` | `CNS_CUSTOM_API_KEY` |

OpenRouter requests automatically include `HTTP-Referer`, `X-Title`, and optional `provider.data_collection: "deny"` when configured on the profile.

### 5.2 Task Surfaces (`7` Active + `1` Reserved)

| Surface ID | Purpose | Default Profile |
| :--- | :--- | :--- |
| `dashboard_chat` | Dashboard Assistant chat & natural-language Q&A | `local_default` |
| `email_cos` | Chief of Staff email digest & reply drafting | `local_default` |
| `inbox_triage` | Advisory Stream `#1 Inbox` classification (quarantine-safe) | `local_default` |
| `autopilot_reflex` | Optional LLM fallback hook inside `$0` Reflex Tree | `local_default` |
| `headless_worker` | Headless/Autopilot worker execution surface | `local_default` |
| `cross_model_verifier` | Independent Skeptic / `Writer != Auditor` verification | `local_default` |
| `summarizer_and_digest` | Daily digests, handoff summaries, and changelog synthesis | `local_default` |
| `companion_node` | *(Reserved for future companion-node routing; decoupled)* | `local_default` |

### 5.3 Config Layering & Precedence

`load_effective_models_config()` merges layers in ascending precedence (strictly outside Git):

1. **Built-in `$0` default:** `local_default` on every surface.
2. **Global user settings:** `~/.eos/settings.json` (backward-compatible with legacy flat keys + optional `models` section).
3. **Legacy repo chat settings:** `.eos-chat/settings.json` (flat keys).
4. **Primary-repo models config:** Primary-checkout `.eos-local/models.json` (mode `0o600`, guarded by strictly non-nested `.eos-local/models.lock`).
5. **Environment overrides:** `CNS_ROUTER_PROFILE` (plus `CNS_CHAT_PROVIDER`, `CNS_CHAT_MODEL`, `CNS_CHAT_BASE_URL`, `CNS_CHAT_API_KEY_ENV`).
6. **Trust-gated per-card override (`model_profile:`):** Validated against `SAFE_PROFILE_NAME_RE` (`^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$`). **Denied** on quarantined/inbox cards and whenever the target profile sets `allow_card_override: false` (default `false` for `frontier` profiles).

### 5.4 Reliability, FinOps & Security Guarantees

- **Ordered Fallback Chains & Circuit Breaker:** Maximum `5` hops (`1` primary + up to `4` fallbacks). After `3` consecutive transport, `5xx`, or `429` failures, a profile's circuit opens along an exponential cooldown ladder (`60s` → `180s` → `600s`).
- **Anti-Escalation Cost Guard:** Cost tiers are ordered `zero < low < standard < frontier`. Any fallback hop with a higher cost tier than the primary profile is denied (`deny_unapproved_fallback_escalation`) unless both explicitly listed in `fallbacks` AND `allow_fallback_cost_escalation: true` AND within active USD caps.
- **Monotonic FinOps Caps & Pricing Table:** `max_usd_per_day` is monotonically tightened against Policy Studio `daily_cap_usd` (accounting for active autopilot reservations). `cns_finops` includes built-in starter fallback rates for DeepSeek, xAI, Groq, Mistral, OpenRouter slugs, and GPT-4.1 models.
- **`MAX_TOKENS` Fail-Loud:** Any provider response terminating with `length`, `max_tokens`, or `MAX_TOKENS` returns `LlmResult(ok=False, status="truncated_max_tokens", truncated=True)` — never silently parsed or masked.
- **SSRF & Secret-Hygiene Enforcement:**
  - `ollama` and `lmstudio` allow HTTP strictly on `127.0.0.1`, `localhost`, or `::1` (with proxy bypass and redirects disabled).
  - Cloud and custom HTTPS providers resolve DNS and reject private, loopback, CGNAT (`100.64.0.0/10`), and link-local/metadata (`169.254.0.0/16`, `metadata.google.internal`, `metadata.goog`, `instance-data`) addresses, block redirects via `_NoRedirectHandler`, strip `x-goog-api-key` on redirects, and cap response reads at `4 MiB`.
  - Secret scanner recognizes OpenRouter (`sk-or-v1-`), Groq (`gsk_`), xAI (`xai-`), OpenAI, Anthropic, and Gemini keys; `.eos-local/models.json` is constitutional `L0` immutable to agents (`framework/cns_llm_router.py` is likewise `L0`-locked).
- **Lean 4 Machine-Checked Proof (`ModelRoutingBudgetGateMatrix.lean`):** Exhaustively proves across all `256` input states (`v4.14.0`, `0 sorry`, `0 axiom`) that unconfigured profiles never spend, cap breaches downgrade cleanly to `$0`, same-family `cross_model_verifier` hops are denied, unapproved fallback cost escalations are denied, `MAX_TOKENS` never returns success, and untrusted cards never override `model_profile:`.

### 5.5 CLI Reference (`eos models`)

| Command | Purpose |
| :--- | :--- |
| `epic.py models status [--surface <S>] [--json]` | Show resolved profiles, surfaces, presets, and FinOps caps |
| `epic.py models profile <NAME> --provider <P> --model <M> [--api-key-env <VAR>] [--cost-tier zero\|low\|standard\|frontier] [--data-collection deny\|allow]` | Create or update a named profile in `.eos-local/models.json` |
| `epic.py models set --preset local_only\|local_first_3_tier` | Apply a built-in routing preset |
| `epic.py models set --surface <S> --profile <P> [--fallbacks P1,P2] [--allow-escalation\|--no-allow-escalation]` | Bind a task surface and ordered fallback chain |
| `epic.py models set [--max-usd-per-day N] [--max-usd-per-card N] [--max-tokens-per-call N]` | Configure hard FinOps spending and token caps |
| `epic.py models test [--profile <P> \| --surface <S>] [--json]` | Run SSRF, URL, and auth verification without leaking secrets |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Terminal Control Room (`eos top`) & Empirical FinOps Handbook](TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)** — Usage ledger, OTLP ingestion, budget cap enforcement, and cost-per-card leaderboards.
- **[Autopilot Safety Kernel, Reactive Reflexes & ACP Handbook](AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)** — How `autopilot_reflex` and `headless_worker` integrate with `cns_llm_router` and the `<= 5s` Global Kill-Switch.
- **[Cross-Model Verification & Skeptic Handbook](CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)** — `Writer != Auditor` vendor-family isolation across direct providers and OpenRouter slugs.
- **[Inbox Triage & Dual Email Bridge Handbook](INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)** — Quarantine-safe `inbox_triage` and `email_cos` routing.
- **[Security Model](../../SECURITY.md)** — `L0` immutability, SSRF guards, secret scanning, and zero-trust runtime boundaries.

[↑ Back to Top](#table-of-contents)
