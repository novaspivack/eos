---
id: IDE-22
title: "Optional macOS Built-In On-Device LLM Provider (Apple Foundation Models $0 Zero-Install Offline Chat Fallback)"
stage: IDE
lane: null
gate: null
status: deferred
owner: null
depends_on:
  - IDE-21
decisions: []
spec: []
evidence: []
tags: [idea, macos, apple-intelligence, foundation-models, local-llm, offline, dashboard, chat, post-v1.9]
created: "2026-12-09"
created_by: owner
updated: "2026-12-09"
---

# IDE-22 — Optional macOS Built-In On-Device LLM Provider (Apple Foundation Models `$0` Zero-Install Fallback)

## Scope

Add an optional, **macOS-only**, zero-install `$0` on-device LLM provider option in EOS Dashboard Chat (`framework/eos_chat_store.py` + `framework/eos_control.py`) leveraging macOS's built-in Apple Foundation Models (macOS 26+ on Apple Silicon) when available locally — giving Mac users a real offline lightweight LLM for Dashboard Chat even when neither Ollama/LM Studio nor any cloud API key is installed:

1. **Opt-In Toggle, Detection & Ordered Fallback Chain (`framework/eos_chat_store.py`):**
   - Probe platform (`sys.platform == "darwin"`) and availability of the macOS on-device model bridge/CLI without failing or emitting warnings on Linux, Windows, Intel Macs, or older macOS versions.
   - Expose an explicit on/off option (`"Apple On-Device Model (macOS Built-In, $0, Offline)"`) and an optional **ordered provider fallback chain** (e.g., `Primary LLM (Cloud or Ollama/LM Studio) -> Secondary Local Fallback (Ollama / LM Studio / macOS Built-In On-Device Model) -> Built-In Commands Only ($0, No AI)`) so users can turn any tier on or off and stay resilient offline.
2. **Tiny-Context Intent-to-`/slash` Command-Mapper Mode (`framework/eos_control.py`):**
   - Because built-in OS models (and tiny 1B–4B Ollama models) have a small context window (~4k tokens) and no tool-use, do **NOT** dump the full repo snapshot into them. Instead, feed only the compact `/slash` command grammar + mentioned card/epic IDs (if any) and ask the tiny model strictly to **translate natural English into a canonical `/slash` command** (e.g., `"Please put S1-02 on hold"` → `"/hold S1-02"`, `"Is S1-02 on hold?"` → `"/status S1-02"`). EOS's deterministic `/slash` engine (`IDE-21`) then runs the live repo lookup or builds the Approve-gated proposal with 100% grounding and zero hallucination!
   - Enforce strict timeouts, `<untrusted_*>` prompt-injection fencing, `_sanitize_llm_proposals()` allowlist checks, and automatic graceful fallback to Tier-1 `Built-In Commands Only ($0, No AI)` if unavailable or busy.
3. **Strict Cross-Platform Guarantee & Zero Dependencies:**
   - Core EOS and `IDE-21` remain 100% cross-platform (Linux, macOS, Windows); macOS built-in Apple Foundation Models is strictly an optional, opt-in fallback tier on Apple Silicon Macs (never required, zero impact on Linux/Windows/CI, zero third-party Python packages). All new UI labels localized across every locale in `framework/site_assets/i18n/locales.json`.

## Acceptance

- Cleanly detected on supported Apple Silicon macOS hosts and safely skipped (zero errors) on Linux/Windows/unsupported macOS.
- Enforces compact context budgeting, proposal allowlist validation, and graceful fallback to Built-In Commands mode.
- Full unit test coverage with mocked subprocess/probe responses and 100% 14-language i18n parity.

## Key facts

- Split out from `IDE-21` intentionally so `EPIC_030_V19` (`v1.9.0`) stays 100% cross-platform pure-stdlib without introducing macOS-OS-version dependencies before `v1.9.0` verification.

## History

- 2026-12-09 20:04 ET — created (deferred, post-`v1.9.0`) per owner suggestion for zero-install `$0` offline macOS chat fallback.

## Remaining

- Evaluate exact macOS built-in CLI/Swift bridge surface and promote into a post-`v1.9.0` epic after `IDE-21` lands.
