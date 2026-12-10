---
id: 030_000_V19
title: "EOS v1.9.0 — Master Orchestration (Autonomous Lifecycle, Policy Studio, Default AI Constitution & Causal Rollback)"
epic: EPIC_030_V19
status: active
created: "2026-12-09"
---

# EOS `v1.9.0` (`EPIC_030_V19`) — Master Orchestration

**Catchphrase:** *A formally verified, human-in-the-loop software factory control plane & optional Autopilot that builds, maintains, interacts with the community, and evolves a project — 100% local-first, free, zero-tax unless opted in, governed by a Default EOS AI Constitution (`Layer 0.5`), and causally reversible at every boundary.*

## Wave Architecture (19 Strictly Disjoint Cards across 5 Waves: `1 -> 2A -> 2B -> 2C -> 3`)

### Wave 1 (`G1` — Transport + Rate Fuse, Formal Gates + TLA+, Cross-Repo, Coalescing Cron, Single-Source Config/Trust/Preserved Files & Templates/Constitution) — 6 Disjoint Cards
- **`S1-01`**: SSRF-Guarded Pure-Stdlib Remote Transport (`framework/eos_remote_transport.py`), Physical Outbound Rate Fuse (`remote_fuse.json`), `external_effects_ledger.json`, Guarded `push_autopilot_branch()` / `open_autopilot_pr()` / `quarantine_rolled_back_pr()` & Cloudflare Setup Helpers.
- **`S1-02`**: 8 Formal Lean 4 `decide` Gate Matrices (`41 -> 49`, `0 sorry`, `0 axiom`, incl. Rollback Gate in `DecisionBlockGateMatrix`) + 2 Orthogonal TLA+ Models (`7 -> 9`, `18` configs: `EOSAutopilotSelfHealLoop.tla` + `EOSPolicyEpochDecisionBlock.tla`).
- **`S1-03`**: Lock-Free Multi-Repo Cross-Link Validator (`framework/eos_cross_repo.py`), Bounded DFS Cycle Detector, `cross_repo_opaque_stall_hours` Escalation & `eos_top.py` Surface.
- **`S1-04`**: Pure-Stdlib Coalescing UTC 5-Field `schedule:` Cron Evaluator (`framework/eos_triggers.py`, `min >= 60s`, zero laptop-wake backfill).
- **`S1-05`**: Single-Source `CORE_STAGES` (`KFL` + `DEC`) & `V19_CARD_OPTIONAL_KEYS` (`eos_config.py`), Factory Passthrough (`eos_factory.py`), Core Manifests & `"mandates.yaml"` / `"constitution.yaml"` / `"constitution.md"` Preserved Registry (`eos_trust.py`, `eos_init.py`, `scripts/install.py`, `scripts/install_global.py`), `eos_security.py` Execution-Hash Hardening.
- **`S1-06`**: 9 Composable Department/Team Governance Templates (`framework/eos_templates/mandates/*.yaml`), Default EOS AI Constitution (`framework/eos_templates/constitution/EOS_AI_CONSTITUTION.md` + `eos_ai_constitution.yaml`, Articles I–V grounded in `PD1–PD5` + Constitutional AI + Fair-Competition Clause) & Blueprint Loader (`framework/eos_blueprints.py`).

### Wave 2A (`G2A` — Unified Governance/Decision-Ledger/Rollback Engine, `O(N)` Large-Graph GraphRAG, Offline `github_bridge` & Knowledge Factory) — 4 Disjoint Cards
- **`S2-01a`**: Unified Governance Engine (`framework/eos_mandates.py` + `framework/eos_orchestrator.py`): `load_effective_governance()`, `CONSTITUTIONAL_HUMAN_ONLY_WALLS`, Default EOS AI Constitution (`Layer 0.5` loader + Policy Studio Critic, Dispute Evidence Pack & Self-Improvement alignment hook), 4-Layer Monotonic Precedence, Declarative Predicate AST, 8 Dials (unified `daily_cap_usd`), Side-Effect-Free Shadow Mode + Coverage Gate, `mandate_epoch` Hot-Reload + Monotonic Policy Snapshot Ring, Narrowing TTL Steering, Co-Located `decision_ledger.json` + `resolve_blocking_decisions()` + `decision_lineage.json` + `plan_decision_rollback()` / `restore_policy_epoch()`, Policy Studio `lint`/`simulate`, 4-Stage Disputes + `Decide & Save as Rule`, `L0..L4` Self-Improvement Envelope, Safe Mode Freeze, Consecutive-Rollback Auto-Cooloff, Wave-1 Canary Gate, `arbiter_cascade_limit`.
- **`S2-01c`**: `O(N)` Large-Graph Weighted Semantic GraphRAG (`framework/eos_recall.py`: `SCHEMA_VERSION = 2` / `RECALL_SCHEMA_VERSION`, `O(N)` path-bucket index, `doc_chunks`, SQL edge indexes, card-level frontmatter relations, pre-redirection `is_private = 0` filter, weighted bounded PPR + `ResultsLedger` positive/negative/rollback-tombstone salience + `--graph-weight`, live `supersedes` terminal head, zero `framework -> modules` imports).
- **`S2-02`**: Offline-Deterministic GitHub Community Watcher, Quarantined Ingestion, Reply & Auto-PR Payload Bridge (`modules/github_bridge/`).
- **`S2-05`**: Git-Native Knowledge Factory & Semantic Graph Reasoning (`modules/theory/relations.py`, `hooks.py`, `THEORY_RULES.md`, `framework/eos_skills.py` Layer-1 immutability incl. constitution + 4 new core modules + skill bridge, `knowledge-card.yaml`, `knowledge-flag.yaml`, `decision-gate.yaml`, `knowledge-curator-loop.yaml`).

### Wave 2B (`G2B` — Two-Tier Firewall + Git-Base Proof Guards, Hardened Autopilot v2 & Partitioned Watch-and-Act Reflexes) — 3 Disjoint Cards
- **`S2-01b`**: Two-Tier Firewall (`PRIV-05`), Zero-False-Positive Built-In Privacy Defaults (`ops`/`support`/`crisis` scoped to department/stream/email, `pre-commit`/`pre-push` hooks), `support_public_quarantined` + Cloudflare Worker HMAC update (`examples/integrations/cloudflare-email-to-eos-inbox/`), Zero-PII `promoted_from` Ship-to-Notify, `$0` Recall Draft Reply & `eos_proof.py` Unconditional `CONSTITUTIONAL_IMMUTABLE_PATHS`/`TIER_LOCKED_PATHS` + Unforgeable Git-Base `acceptance_sha256` Guard.
- **`S2-03`**: Hardened Autopilot v2 (`3A` Self-Heal + Oscillation/Monotonic-Progress/Diff-Size Breakers, `3B` Multi-Wave + Cross-Model Verifier `max_rounds=2`, `3C` Reflex Bridge, `3D` Auto-PR via `eos_remote_transport` + CI Feedback; fixes `$0.00` budget illusion via `autopilot_dispatch.lock` + `budget_reservations.json` + hourly invocation/wall caps, kills Exit-0 phantom win via 4-phase `autopilot_journal.json`, `clear_worktree=True` + crash reconciler, fail-closed `_on_spawn` + `60s` heartbeat + live `mandate_epoch` poll + `EOS_RUN_TOKEN` sweep, `ResultsLedger` rollback tombstones).
- **`S2-06`**: Partitioned Watch-and-Act Reflex Engine (`framework/eos_reflex.py`: isolated durable `card_hops` namespace fixing FIFO eviction, canonical `card:<eid>/<cid>` hop keys, global wakes/min token bucket, `cron_tick`/`github_*`/`email_intake_drop`/`decision_pending`/`decision_resolved` triggers wired to `load_effective_governance()` & `resolve_blocking_decisions()`).

### Wave 2C (`G2C` — Core `epic.py` `DEC-*` Blocking, Causal Rollback Saga, CLI, Worktree/Rewind/Board/Hook, Streams & Doctor `DOC-18`/`DOC-19`) — 1 Integrating Card
- **`S2-04`**: Core `framework/epic.py`, `framework/eos_rewind.py`, `framework/eos_worktree.py`, `framework/eos_board.py`, `framework/streams.py`, `framework/eos_doctor.py`, `plugins/antigravity-eos/hooks/eos_board_poll.py`, `tests/test_epic_cli_doctor_v190.py`, `tests/test_doctor_doc18.py`.

### Wave 3 (`G3` — MCP `43->52`, Zero-Tax 14-Language RTL Dashboard + Flight Recorder + Rollback UI, AST/Chaos/Zero-Tax E2E, `/eos-govern` + Handbooks/Docs/Count-Locks & Release Gate) — 5 Cards
- **`S3-01`**: MCP `v1.9.0` Tools (`43 -> 52`; exact `readonly: 25, inbox_only: 1, cos: 50, full: 52`) & `human_only_escape` Locks.
- **`S3-02`**: Zero-Tax 14-Language RTL Dashboard UX (`eos_control.py`, `eos_site.py`, `site_assets/*`), fixing 2 live zero-tax leaks, 3-Choice Guided Setup + collapsed Advanced 8 Dials & Default EOS AI Constitution viewer, Flight Recorder, Signal-Only Desktop Alerts, 2-Step `[Disagree & Roll Back]` Preview Modal, `Policy Studio` Chat, Unified `Attention`, Two-Tier Inbox, Stall Remediation & Standing-Stream Filter, full 14-locale RTL `i18n` sync.
- **`S3-03`**: 8 New `check_v190_*` AST Ratchets + Extended `check_lock_ordering` + Never-Tracked / Static-Export Lists (`scripts/check_eos_invariants.py`), Comprehensive Seeded Chaos Fuzz Suite (`tests/test_v190_chaos_fuzz.py`) & Zero-Tax Non-Autopilot + Full Stranger Subprocess E2E (`tests/test_v190_e2e_stranger.py`).
- **`S3-04`**: `v1.9.0` Manifests, `/eos-govern` IDE Skill across ALL 4 Mirrors (`antigravity-eos`, `agent-plugin`, `claude-eos`, `.agents`), `.github/workflows/release.yml` non-fatal `updateDiscussion` fix, Standing Architecture/Comparison/Handbook/Knowledge Sync Rule in `AGENTS.md` & `docs/RELEASE_PLAYBOOK.md`, Flagship Handbooks `#38–#40`, Full `EOS_ASSISTANT_KNOWLEDGE.md` + `$0` Assistant Audit, Canonical Docs, 14 `docs/i18n/` SHA-256 Sync & ALL Remaining Count-Lock Tests.
- **`S3-05`**: Cold Cross-Model `@verifier` (`0 P0/0 P1/0 P2 PASS` on final `HEAD` per `D-20261209-03`), Gate 3 Live Chrome `@2x` Visual QA Deck (BOTH Non-Autopilot Zero-Tax AND Active Autopilot Flight Recorder + 3-Choice Studio + `[Disagree & Roll Back]` Preview Modal + Proposal Cards across Desktop `1440x900` EN + `ar`/`he` RTL + Mobile `390x844`), Gate 5 Full Local Verification Suite, and Gate 6 Multi-Channel Release (`v1.9.0` Tag, GitHub Release, floating `v1`, PyPI, Official MCP Registry, Discussion `#5`, local `~/.eos` upgrade).

## Standing Invariants
- **100% Free / AGPL-3.0 OSS**; pure Python 3.9+ stdlib + PyYAML only (zero paid SDKs, zero mandatory API keys, zero dynamic `importlib`, zero new `KNOWN_MODULES` beyond `8`).
- **Strict Non-Autopilot Zero-Tax Default:** Normal EOS users who do not opt in see zero Autopilot pills, zero Autopilot menus, familiar `Audit & Rules` default tab, single-mode Repo Assistant chat, and zero CLI/Doctor/hook mandate noise.
- **Default EOS AI Constitution (`Layer 0.5`):** Loaded by default (`Articles I–V`), human-extensible via `eos/constitution.yaml` (preserved on upgrade), and unconditionally immutable to agents (`CONSTITUTIONAL_IMMUTABLE_PATHS` + `LAYER1_IMMUTABLE_PATH_PATTERNS`).
- **Strictly Private `internal/`:** `git ls-files internal/` MUST stay empty before every commit and push.
- **Follow `docs/RELEASE_PLAYBOOK.md` Gates 0–6 strictly in order**, enforcing Post-Verification Drift Invalidation on final `HEAD`.
