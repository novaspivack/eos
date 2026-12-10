---
id: IDE-21
title: "Hybrid Dashboard Chat: $0 Explicit /slash Fast-Path, Deterministic Pre-Extractor -> Lightweight LLM Adjudicator, Regex Crucible Hardening & Honest 14-Language Settings Copy"
stage: IDE
lane: null
gate: null
status: moved
moved_to: EPIC_030_V19/S3-02
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, dashboard, chat, llm, hybrid, slash-commands, regex, ux, i18n, v1.9.0]
created: "2026-12-09"
created_by: owner
updated: "2026-12-09"
---

# IDE-21 — Hybrid Dashboard Chat (`$0` `/slash` Fast-Path + Pre-Extractor -> Lightweight LLM Adjudicator + Honest Settings Copy)

## Scope

Replace the vague/suspicious `"Local Deterministic ($0, Offline) — safe proposal drafting"` chat UX and harden brittle regex matching in `framework/eos_control.py`, `framework/eos_chat_store.py`, and the Dashboard Settings/Chat UI (`framework/site_assets/`) with a clean **two-tier Hybrid Chat Architecture** (100% pure-stdlib, cross-platform, zero new dependencies):

1. **Tier 1 — Explicit `$0` `/slash` Fast-Path (`framework/eos_control.py`, `framework/eos_chat_store.py`):**
   - Add unambiguous, deterministic `/slash` commands that execute at `$0` in `<10ms` (even when an LLM provider is configured, gated by `local_slash_fast_path: true` default in `eos_chat_store.py`):
     - Read commands: `/help`, `/ready`, `/blocked`, `/board`, `/status`, `/claimed`
     - Proposal commands (always Approve-gated, never auto-executed, claimed-card lock preserved): `/pause [reason]`, `/resume [note]`, `/hold <CARD_ID> [reason]`, `/unhold <CARD_ID>`, `/prio <CARD_ID> [N]`, `/follow-on <CARD_ID>: <title>`, `/idea <title>`, `/inbox [EPIC_ID]: <message>`, `/answer <CARD_ID>: <reply>`
   - Keep core `/slash` commands immutable (no user-supplied arbitrary regexes — avoids ReDoS and `multi_user` prompt/action spoofing).
2. **Tier 2 — Deterministic Pre-Extractor -> Lightweight LLM Adjudicator (`framework/eos_control.py`):**
   - When an LLM provider is active (free `$0` local Ollama/LM Studio, or cheap lightweight cloud models like Gemini Flash-Lite, Claude Haiku, GPT-mini, OpenRouter), run a read-only deterministic pre-extractor on natural-language messages that resolves exact mentioned card/epic IDs, live lock state, matched `EOS_ASSISTANT_KNOWLEDGE.md` snippets, and any *candidate* heuristic intent (`candidate_intent`), passing that structured hint into `_build_relevant_context()`.
   - Instruct the LLM in `_SYSTEM_PROMPT` to treat `candidate_intent` strictly as an advisory hint — confirming/refining genuine requests, **rejecting false positives** (e.g. questions like `"Is S1-02 on hold?"` or negations like `"Don't pause the swarm"`), and handling open-ended Q&A/drafting directly.
   - Preserve all existing `<untrusted_*>` fencing, claimed-card lock rules, and `_sanitize_llm_proposals()` allowlist checks.
3. **Regex Crucible Hardening for Offline / No-LLM Fallback (`framework/eos_control.py`):**
   - Fix live false positives in `_local_grounded_chat()`:
     - Guard action regexes (`pause_board`, `resume_board`, `set_hold`, `set_priority`) against interrogative phrasing (`?`, `^(?:what|why|how|is|are|should|did|was|were|would|could)\b`) and negations (`\b(?:don't|do not|never|not|without|no longer)\b`) so `"Is S1-02 on hold?"`, `"What is the priority of S1-02?"`, and `"Don't pause all swarms"` answer from live state instead of proposing actions.
     - Allow polite leading prefixes (`please`, `go ahead and`) before `add idea`, `add follow-on`, `answer`, `note/directive` instead of brittle bare `^` anchors.
     - Prioritize explicit mentioned card/epic inspection ahead of broad generic doc blurbs when a user asks about a specific card/epic (e.g. `"Did we mention recall on S1-03?"`).
     - On fall-through in No-LLM mode, explicitly state that Built-In Command Mode didn't match a command, point to `/help`, and explain that switching to Ollama/LM Studio (`$0` local LLM) or a cheap lightweight cloud model in Settings enables full natural-language AI chat.
4. **Honest, Crystal-Clear Settings & Chat UI Copy Across All 14 Locales (`framework/eos_chat_store.py`, `framework/site_assets/app.js`, `index.html`, `i18n/*.json`):**
   - Rename provider label `"Local Deterministic ($0, Offline)"` → **`"Built-In Commands Only ($0, No AI)"`** and update notes/i18n copy to state plainly what it does (explicit `/commands` + grounded repo/doc lookup, **no LLM / no prose drafting**) vs. switching to a `$0` local LLM (Ollama / LM Studio) or a lightweight cloud model (Gemini Flash-Lite, Claude Haiku, GPT-mini, OpenRouter) for full natural-language chat & drafting.
   - Surface the **`Handle explicit /commands locally ($0) before calling LLM`** toggle (`local_slash_fast_path`, default `true`) cleanly in the Chat Model settings panel.
   - Zero hardcoded English strings; 100% key and placeholder parity across all 14 locales in `framework/site_assets/i18n/` + RTL safety.

## Acceptance

- Explicit `/slash` commands execute at `$0` deterministically (even when an LLM provider is configured with `local_slash_fast_path: true`) and never bypass Approve gates or claimed-card locks.
- Natural-language messages with an LLM enabled receive `candidate_intent` + grounded pre-extracted context in `_build_relevant_context()`.
- Offline/no-LLM regression tests verify zero false-positive proposals on questions & negations (`"Is S1-02 on hold?"`, `"What is the priority of S1-02?"`, `"Should we pause all swarms?"`, `"Don't stop the agents"`), polite-prefix matches (`"Please add an idea: ..."`), and explicit card lookup precedence over generic topic blurbs.
- Settings modal clearly distinguishes **Built-In Commands Only ($0, No AI)** from **Local LLM ($0 Ollama/LM Studio)** and **Cloud LLM**, with 100% 14-locale i18n parity (`tests/test_i18n_v110.py` passes) and `tests/test_eos_assistant.py` passing.

## Key facts

- Owner requested squeezing this cleanly into active **`EPIC_030_V19` (`v1.9.0`)** before Wave 3 verification (`S3-03`/`S3-04`/`S3-05`), since `S3-02` has not started yet and already owns `framework/eos_control.py`, `framework/site_assets/`, and all 14 `i18n/*.json` locales.
- Companion macOS-only idea (built-in macOS Apple Foundation Models `$0` offline provider) is tracked separately in `IDE-22` for post-`v1.9.0` so `v1.9.0` stays 100% pure-stdlib cross-platform.

## History

- 2026-12-09 20:04 ET — created per owner request and dispatched to live `EPIC_030_V19` coordinator via `.eos-board/` directive (`IDE-21` -> candidate `S3-02b` or `S3-02` addendum before Wave 3 verification).
- 2026-12-09 20:09 ET — promoted and folded cleanly into `EPIC_030_V19/S3-02` (`D-20261209-05`) before Wave 3 execution.

## Remaining

None (moved to `EPIC_030_V19/S3-02`).
