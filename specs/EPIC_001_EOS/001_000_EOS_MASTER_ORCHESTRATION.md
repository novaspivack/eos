# EPIC_001_EOS — EOS Core Roadmap & Open-Source Release Prep

> **Dogfooded roadmap:** This epic lives in the EOS source repository's `specs/` directory to track EOS's own development. `scripts/install.py` copies only `framework/` and `instructions/`, so these cards never pollute target project installations.

## Architecture Pillars

1. **Zero-Database, Git-Native State (`framework/epic.py`, `_atomic.py`):** Crash-safe atomic single-file writes, strict schema/cycle/hash validation, and append-only decisions.
2. **Multi-Stream Visual Dashboard (`streams.py`, `eos_site.py`):** Self-contained zero-CDN HTML site covering Epics, Specs, Kanban, Interactive DAG, Knowledge Graph, Ideas, Watchlists, and optional local-only CRM.
3. **Safe Human Control Plane (`eos_control.py`):** Opt-in `--writable` loopback server with Claimed-Card Immutability (`409` lock), `_eos/OWNER_INBOX.md`, priority/hold steering, and live session transcript peek.
4. **Model-Agnostic Rolling Chat (`eos_chat_store.py`):** Zero API keys by default (`local`), configurable Settings for Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, and Gemini, plus rolling phased archives that never run out of context.
