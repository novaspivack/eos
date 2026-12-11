---
id: IDE-31
title: "Autopilot Token-Burn Advisory & Local/Cost-Optimized Model Routing Recommendations"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_033_GOV/S1-04"
owner: null
depends_on: [IDE-29-B]
decisions: []
spec: []
evidence: []
tags: [idea, autopilot, finops, token-burn, local-models, model-routing, ux, docs, v1.10.0]
created: "2026-12-10"
created_by: owner
updated: "2026-12-10"
---

# IDE-31 — Autopilot Token-Burn Advisory & Local / Cost-Optimized Model Routing Guidance

## Why This Matters

Optional **EOS Autopilot** can run unattended for hours across multi-card waves. While EOS enforces hard FinOps spend caps and `$0` deterministic Reflex guards, users turning on continuous autonomous loops should be clearly advised upfront that sustained autonomous runs can consume significant tokens — and encouraged to consider routing long-running background Autopilot loops to **locally hosted models** (Ollama, LM Studio, vLLM) or **cost-optimized hosted models** (e.g., DeepSeek, OpenRouter Flash) rather than expensive frontier commercial models, while keeping full user choice.

## Scope

1. **Handbook & Onboarding Guidance (also surfaced in Pre-`v1.10.0` Editorial Pass):**
   - Add a clear, non-alarmist **Token Budget & Model Choice Advisory** in `docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md`, `README.md` (Autopilot section), and `QUICKSTART.md`.
   - Explain the recommended cost-tiered pattern: `$0` deterministic Reflex first -> local or low-cost hosted models for continuous autonomous background workers -> frontier models reserved for high-leverage architecture, complex fixes, and cross-model `@verifier`.
2. **Product Surface Integration (`v1.10.0`, paired with `IDE-29-B` Model Router):**
   - Surface a concise 1-line cost/model-routing tip in `eos init` / Dashboard Autopilot & Policy Studio setup when enabling autonomous workers.
   - Pair with `IDE-29-B` (`framework/eos_llm_router.py`) so users can easily bind `headless_worker` / `autopilot_reflex` to a local or low-cost model profile while binding `cross_model_verifier` to a distinct strong model.

## Acceptance

- Clear Token Budget & Local/Cost-Optimized Model Advisory present in Autopilot documentation, onboarding, and Dashboard Autopilot UI.
- Integrated cleanly with `IDE-29-B` per-task model profiles in `v1.10.0`.

## Key facts

- Queued explicitly by Project Owner (`2026-12-10`): docs/advisory guidance starts in the Editorial Pass, with full router/UI integration in `v1.10.0` alongside `IDE-29-B`.

## History

- 2026-12-10 11:51 ET — created (deferred, slated for Editorial Pass docs + `v1.10.0` integration alongside `IDE-29-B`) per Project Owner request.
- 2026-12-10 13:45 ET — Docs & advisory half (**Smart 3-Tier Model Routing Advisory**) shipped in `v1.9.2` across `README.md`, `QUICKSTART.md`, `docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md`, `CHANGELOG.md`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, and `framework/eos_control.py`.
- 2026-12-10 22:36 ET — status deferred → moved. Promoted into EOS v1.9.4 (EPIC_033_GOV/S1-04, S3-02 per D-20261210-04)

## Remaining

- Wire interactive router/UI defaults and `eos init` / Policy Studio setup hints in `v1.10.0` alongside `IDE-29-B` (`framework/eos_llm_router.py`).
