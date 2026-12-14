# SwarmCNS™ Architecture & Operating Limits

This document explains how **SwarmCNS `v2.2.2`** — **the agentic nervous system**, a breakthrough cross-platform coordination layer for AI agents and swarms — structures ownership across files, enforces concurrency and security boundaries, and isolates optional extensions. Core SwarmCNS remains lightweight by default (`epic.py new -> claim -> verify -> release -> checkpoint`) with zero daemons, zero databases, and pure Python 3.10+ stdlib + `PyYAML`; every advanced capability is **100% opt-in**. It is written for engineers, security reviewers, and contributors evaluating what SwarmCNS guarantees — and what it intentionally leaves out of scope.

## Table of Contents

1. [System Overview & Record Ownership](#1-system-overview--record-ownership)
2. [Atomic Persistence, Concurrency & Filesystem Boundaries](#2-atomic-persistence-concurrency--filesystem-boundaries)
3. [Dashboard, Multi-Repo Portfolio & Public Export Boundaries](#3-dashboard-multi-repo-portfolio--public-export-boundaries)
4. [Coordination, MCP, Security & Orchestrator Subsystems](#4-coordination-mcp-security--orchestrator-subsystems)
5. [End-to-End Control Loops, Actor Authority & Multi-Swarm Routing Topology](#5-end-to-end-control-loops-actor-authority--multi-swarm-routing-topology)
6. [Extending SwarmCNS (Optional Modules & Legacy Plugins)](#6-extending-swarmcns-optional-modules--legacy-plugins)

---

## 1. System Overview & Record Ownership

SwarmCNS keeps every piece of project state in plain Git-versioned Markdown and YAML files, separating authoritative human/agent records from mechanically rebuilt views. Each core tool owns a well-defined slice of that state without relying on a database or background daemon.

| Component | Owned Scope & Responsibilities | Key Architectural Limits |
| :--- | :--- | :--- |
| **`epic.py`** | Reads Markdown/YAML work cards, decisions, charter, plan, live handoff, and history; rebuilds derived `LEDGER.md`, `DAG.md`, and context briefs. | `PAP` is a standing artifact ledger excluded from the execution queue; work status, evidence disposition, and publication readiness remain separate dimensions. |
| **`audit_state.py`** | Verifies exact Markdown section hashes, rejects duplicate keys and ambiguous headings, and marks stale claims `NEEDS_REVIEW` without a current verdict. | A dependency edge records a review prerequisite — it does not prove logical implication. |
| **`claim_store.py`** | Preserves a frozen legacy registry and writes immutable claim versions plus manifests with exclusive writer markers and preimage authority checks. | Local POSIX guarantees only — for multi-host coordination, enable opt-in Remote Git CAS Leases (`cns_remote_leases.py`). |
| **`knowledge.py`** | Builds sharded lexical inventories and federates records across local repos without a database, exposing drift via context/accepted fingerprints. | Lexical declarations may include text a language parser rejects; inventory is not compilation, scientific review, or proof checking. Source configs are trusted local inputs, not an untrusted-server API. |
| **`paper_trail.py`** | Optional hardened artifact lifecycle with namespaced IDs and exact-subject receipts binding technical review, manuscript instruction, verification, and publication separately. | Hash-linked history uses local `flock`, checks expected revision, refuses record/receiver deletion, and detects missing history/orphan writes at the committed tip. Recovery is diagnosis-only and never silently adopts or discards a crashed revision. |
| **`integrations/legacy_lifecycle/`** | Compatibility module preserving an older lifecycle API and signed-edition display behavior. | Not loaded by default; uses a different ledger schema without explicit-tip recovery guarantees. Migration requires reviewed field mapping and preservation tests (no automatic converter). |

### `claim_store.py` Local Recovery & Instant-Card Guard Semantics

When `claim_store.py` rotates an authority pointer, it stages the update durably before performing an atomic replacement. If a writer crashes mid-operation, recovery removes only a dead owner's unchanged marker (a live or reused PID requires human review), and rollback verifies the authority digest first. Before/after-switch process termination, overlapping writers, tamper, and rollback are tested against synthetic local files.

At card-creation boundaries, the pure-stdlib cross-IDE `PreToolUse` hook (`plugins/antigravity-swarmcns/hooks/cns_card_guard.py`) blocks raw blind file creation under `_cns/EPIC.md` or `_cns/work/*.md` while allowing targeted edits to existing cards and test/temp fixtures, ensuring new cards enter through `epic.py new` with policy-driven idempotent enrichment (`stream_settings.<stream>.enrichment`) and `$0` `--auto-link` recall relationships.

[↑ Back to Top](#table-of-contents)

---

## 2. Atomic Persistence, Concurrency & Filesystem Boundaries

SwarmCNS prevents single-file corruption and same-host race conditions through POSIX primitives while staying transparent about what requires multi-writer coordination or external infrastructure.

- **Single-file crash safety & non-nested locks:** Individual `epic.py` Markdown, YAML, and HTML writes route through `framework/_atomic.py` (same-directory `mkstemp` + `flush` + `os.fsync` + `os.replace`) so a mid-write crash cannot truncate an existing file to zero bytes. Concurrency relies on local advisory POSIX `flock` with strict non-nested lock ordering (`epic_lock` and `board_lock` never nest).
- **Single-writer multi-file checkpoints:** Multi-file `epic.py checkpoint` updates are coordinated single-writer operations rather than multi-file ACID transactions. Coordinate one writer per epic and maintain Git commits or backups.
- **Cooperative local POSIX filesystems vs. optional Remote Git CAS Leases:** Generated files may be rebuilt, but concurrent manual edits to authoritative Markdown still require coordination. Both journal protocols assume a suitable local POSIX filesystem and cooperative writers — local `flock` has **not** been validated for shared network volumes or Windows locks, and no process-survival runtime is implemented. For multi-machine or cloud-worker fencing, opt into Remote Git CAS Leases (`framework/cns_remote_leases.py`, `epic.py lease`, off by default via `leases.remote_enabled: false`), which publish atomic compare-and-swap JSON leases under `refs/eos/leases/<epic>/<card>` via `git push --force-with-lease` with strictly monotonic `fencing_token` checks and human-only `revoke` (`CnsRemoteCasLease.tla`, Lean `#61`).
- **Git-native coordination locks vs. OS edit sandboxing:** Card claims (`owns_paths`, monotonic `claim_epoch`, local POSIX `flock`, and optional Remote Git CAS Leases) are **cooperative coordination locks** — they prevent conflicting card assignments, catch stale-epoch handoffs (`StaleClaimEpochError`), and gate commits/PRs, rather than erecting an OS kernel write barrier against arbitrary local shells or editor tools. For commit/push-time scope enforcement, install the opt-in claim hook (`cns guard install-claim-hook` / `cns_guard.install_claim_hook()`) or use `/freeze` (`cns guard freeze <path>`); for PR merge-gate enforcement, run `cns check-pr --strict --strict-scope` (or set `pr_proof.strict_scope: true`); and for true **OS-level filesystem and network isolation**, run workers inside `cns sandbox` (`framework/cns_sandbox.py` Linux OCI containers / read-only reviewer sandbox).
- **Local metadata vs. cryptographic authorization:** Receipts, authors, and local approvals are metadata rather than cryptographic signatures, identity verification, role-based authorization, or permission to act externally (except where multi-user Git SSH board signing is explicitly enabled; see [SECURITY.md](../SECURITY.md)).
- **Native linked worktrees & archive-before-reset rewind (`cns_worktree.py`, `cns_rewind.py`):** Linked worktrees resolve `_cns/` and `.cns-board/` onto the primary checkout via `git rev-parse --git-common-dir` (checked for split-brain diffs by `DOC-08`), verify clean/squash-merged state via `evaluate_worktree_release_gate()` (`WorktreeReleaseGateMatrix.lean`), and support archive-before-reset `cns rewind` (`RewindGateMatrix.lean`) with secret-safe Negative Memory without running blind `git clean -fd`. Automated `worktree.enabled` gating remains opt-in (`false` default). The standalone [worktrees helper](../examples/worktrees/README.md) remains preserved as a lightweight example.
- **Narrow legacy conventions:** Certain defaults remain intentionally narrow, including stage/ID formats, an `America/New_York` timestamp convention, and standard Markdown headings. Owner labels are configurable, and scientific subject matter is never hardcoded into the core framework.

[↑ Back to Top](#table-of-contents)

---

## 3. Dashboard, Multi-Repo Portfolio & Public Export Boundaries

The SwarmCNS Dashboard (`epic.py site`) provides a zero-CDN local visualization and optional control plane with strict network and cross-repo isolation.

- **Loopback-only & read-only by default:** `epic.py site build` and `epic.py site serve` are read-only projections of Git-native SwarmCNS files, Markdown tables/notes, and `knowledge.py` inventories. The HTTP server refuses non-loopback bind hosts (accepting only `127.0.0.1`, `localhost`, and `::1`), validates `Host`, `Origin`, and `Sec-Fetch-Site` headers, and returns `405` on mutating HTTP verbs unless `--writable` (or `--writable-repos` in multi-repo `--repos` Portfolio mode) is passed.
- **Multi-repo Portfolio CSRF & trust isolation:** Multi-repo serving locks the repository registry at boot into an immutable `MappingProxyType`, enforces per-repo HMAC-SHA256 `X-SwarmCNS-CSRF` tokens, and runs startup `cns_trust.verify_repo_security()` — automatically downgrading critical-failed or unverified repositories to `untrusted_forced_readonly`.
- **Safe static, privacy & public exports:** Always write static builds to a gitignored path (default `.cns-site/`), pass `--exclude-private` to omit local/private streams before sharing snapshots, or use `epic.py site export-public --with-embed` and `epic.py replay` for allowlist-only zero-PII public status bundles and zero-CDN strict-CSP HTML/SVG build replays (which fail closed on `local_private` and `repo_private` tracked cards/streams — proven in `PublicExportFilterMatrix.lean` `repo_private_streams_always_stripped` — `ops` streams, `.cns-local/`, and Git emails). Live dirty worktree diffs (`GET /api/card/dirty-diff`), Recall queries (`GET /api/recall`), Wake Triggers (`GET /api/wake-triggers`, `POST /api/card/wake`, `POST /api/card/snooze`), Bake-Off previews (`GET /api/bakeoffs`), `#epic` Factory Room posts (`POST /api/board/post`), PR Proof Readiness (`Merge Confidence`) previews, Replay downloads (`GET /api/replay/download`, `POST /api/replay/export`), Privacy Posture/Exception controls (`GET /api/privacy/posture`, `POST /api/privacy/posture`, `POST /api/privacy/exception`, `POST /api/privacy/exception-revoke`), Stream Settings & Governance controls (`GET/POST /api/streams/settings` for `card_id_prefix` and `skeptic_policy`, `POST /api/card/restore` with 10s Trash Undo), Model Router configuration (`GET /api/models/status`, `POST /api/models/config`), External Skill Catalog proposals (`GET /api/skills/external-catalog`, `POST /api/skills/external-propose`, `EXTPROP-*` TOCTOU approval), and safe card moves (`POST /api/card/move-to-private` + `GET /api/privacy/streams`) run strictly on the local loopback server (Host + CSRF + writable gated) and are AST-verified to never leak private state or read `recall_index.sqlite` inside static builds.

[↑ Back to Top](#table-of-contents)

---

## 4. Coordination, MCP, Security & Orchestrator Subsystems

SwarmCNS layers optional coordination, MCP access, zero-trust verification, and outer-loop orchestration cleanly around its core file engine.

| Subsystem | Module | Key Design & Safety Boundaries |
| :--- | :--- | :--- |
| **Master Orchestrator** | `framework/cns_orchestrator.py` | Pure-stdlib outer-loop Watchdog, deterministic conflict adjudicator, and Skeptic QA auditor (`orchestrator.enabled` defaults to `false` in `solo` mode, `true` in `multi_user` mode). Enforces monotonic `min_authority` ceilings (`Master -> Parent -> Project`), cycle/depth termination at the Root Human Owner Inbox, unconditional bypass of non-delegable Root Human Escapes, and strict non-nested locking (`board_lock` never nests with `epic_lock`). |
| **Local MCP & ACP Servers** | `framework/cns_mcp.py`, `cns_mcp_http.py`, `cns_acp.py`, `cns_extensions.py` | Local `stdio` JSON-RPC 2.0 MCP server (`cns-mcp` / `cns mcp serve` defaulting to the compact **`core`** `20`-tool profile via `CORE_PROFILE_TOOLS`) and optional hardened loopback Streamable-HTTP MCP server (`cns mcp serve --transport http`, `127.0.0.1`/`::1`/`localhost` only, `0o600` SHA-256 bearer tokens, `Mcp-Session-Id` + `2025-06-18` protocol, SSE `GET /mcp`, `60 req/min` rate limiter) exposing `6` profiles — `readonly` (`35`), `owner_readonly` (`35`), `inbox_only` (`2`), `core` (`20`, default), `cos` (`71`), and `full` (`73`) — while denying `HUMAN_ONLY_ESCAPE_TOOLS` across all `6` profiles (`McpProfileMatrix.lean`, `30` states), complete MCP `2025-06-18` `ToolAnnotations` (`openWorldHint: false` on `69` offline tools / `true` on `4` outbound tools) + `structuredContent`, typed `effect_class` / `outcome_state`, `16` `--client` presets (incl. `codex`), multi-MCP shadow-config check (`DOC-10`), `8` privacy-filtered `cns://` resources, native ACP adapter (`cns acp serve`), and zero-overhead Core Extension Hook SPI (`cns_extensions.py`). |
| **4-Layer Opt-In Cognitive & Orchestration Stack** | `framework/cns_blueprints.py`, `cns_methodologies.py`, `cns_security.py` | **100% opt-in** layered orchestration above core cards: **(1) `13` Specialist Personas** (`framework/cns_templates/personas/*.yaml`, `epic.py personas`) with read-only containment (`is_safe_non_code_path` + `SEC-01..05` across `claim`/`release`/PR Proof/Autopilot, `persona` in `canonical_card_execution_hash()`); **(2) `5` Named Agent Teams** (`framework/cns_templates/teams/*.yaml`, `epic.py teams`: `core_delivery`, `research_lab`, `product_discovery`, `program_governance`, `design_studio`) with first-class `human` / `human:<handle>` seats; **(3) Hybrid Dialectical Panels & Breakthrough Discovery** (`epic.py panel`, `/cns-panel`, `>= 3` members / default `5`, Moderator chair, `3–10` rounds, 3 seat sources incl. live human `human_role` + `turn_mode`, `breakthrough-discovery` + `breakthrough-spike`, `epic.py methodology list|recommend`, Autopilot `cognitive_methodologies` `recommend_only` default / `Green`-budget non-recursive `auto_spawn`, `awaiting:` human-gate shield); **(4) Composable & Bounded-Recursive Workflows** (`4` starter workflows `research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, `design-to-delivery`, `/cns-flow`, `epic.py workflow`, `include_workflow:` entry/exit DAG wiring, `max_depth <= 6`, `<= 40` cards, `200`-step expansion cap, `loop_contract` + deterministic `epic.py loop evaluate --passed|--stalled` with guarded `on_stall`, fail-closed `PRIV-06`/anti-shadowing/template scan). |
| **Governance, Plan/QA Gates, AI Constitution & Causal Rollback** | `framework/cns_mandates.py`, `cns_plan_gate.py`, `cns_v19_gates.py`, `cns_control_loops.py`, `cns_human_wait.py`, `cns_card_lifecycle.py`, `cns_guard.py` | Strictly opt-in (`is_governance_configured()` Zero-Tax default). Enforces `Layer 0.5` Default SwarmCNS AI Constitution (Articles I–V + Fair-Competition Clause, agent-immutable), 3-Choice Policy Studio (`cns/mandates.yaml`, `9` templates, pure AST predicates, `8` monotonic dials, Shadow mode, `50`-epoch snapshot ring), `L0..L4` envelope, opt-in symmetric `plan_gate` & `qa_gate` (`epic.py plan-gate`, `epic.py qa-gate`, custom QA playbooks, named harnesses, pluggable methodologies incl. `perf_speedup`, `lean_proof_audit`, `safety_eval`, `compliance_eval`, `reuse_and_integration`, `docs_sync`, human-only default `human_review`, exit codes `3/4/5`, Lean `#63`), blocking `DEC-*` gates & Causal Rollback Sagas (Human-Commit Guard, diamond preservation, non-destructive `main` revert), Stream-Scoped Skeptic (`delivery_epics` default) + 3-tier `--override-skeptic`, `IDE-33` budget reclaim, `IDE-34` 3-tier `push_policy` + `RL-10`, `garrytan/gstack` MIT interop + `skills context-bill`, pure-Python destructive-command guard & `/freeze`, `wait-human` budget pauses, optional Gherkin AC, and reversible `archive`/`trash` (`purge` human-only). |
| **Two-Tier Support, Multi-Stream Routing, Outbound Transport & Email-to-CoS** | `framework/cns_remote_transport.py`, `cns_email_cos.py`, `cns_intake.py`, `cns_routing.py`, `cns_service.py` | Public GitHub Front Door (`github_bridge`) + Private `support@swarmcns.ai` Back Office (`support_public_quarantined`) + Cloudflare Turnstile Web Contact Form (`web_turnstile`) + offline declarative multi-address/multi-stream routing (`cns_routing.py`, `cns_routing.yaml`, `$0` Reflex + opt-in LLM Router `surface="inbox_triage"` + multi-address Cloudflare Email Worker generator + 96-state `IntakeRoutingGateMatrix.lean` `#64`), `PRIV-05` tracked PII/policy blocks, Ship-to-Notify zero-PII `promoted_from` linkage, `$0` recall draft replies with TOCTOU `--toctou-hash` human-only send walls (`OutboundReplyGateMatrix.lean`), allowlisted HTTPS-only SSRF-guarded transport (`api.github.com`, `api.cloudflare.com`, `api.resend.com`), physical rate fuses, authenticated Owner Email-to-CoS, and opt-in cross-platform non-root `cns service` watchers (`launchd` / `systemd --user` / Windows Task Scheduler). |
| **Autopilot v2 Safety Kernel, Reflexes & Admitted Skills** | `framework/cns_autopilot_kernel.py`, `cns_reflex.py`, `cns_skills.py` | Layer-1 immutable safety kernel (`basic`/`engineer` profiles clamped by `master_policy.yaml`, Green/Amber/Orange/Red budget pacing, `0o600` `ResultsLedger`, out-of-process stdio JSON-RPC SPI plugins), 4-phase crash-reconciled journal + `$0.50` budget reservations + `3A–3D` self-heal oscillation/monotonic/diff-size breakers + guarded Draft Auto-PR (`CnsAutopilotSelfHealLoop.tla`), Persona/Model/Methodology routing + bounded `--kind consult`, `$0` local reactive reflex tree, SHA-256-pinned admitted skills & opt-in SHA-pinned external skill catalogs (`skills.trusted_catalogs`, `allow_mandated_agent_constrained: false`, OSI license gate, companion-file scan, Lean `#60`), and `<= 5s` `os.killpg` global kill-switch (`CnsAutopilotKillSwitch.tla`, `DOC-17`). |
| **Optional Multi-Provider Model Router** | `framework/cns_llm_router.py` | Strictly opt-in per-task LLM routing across `7` active task surfaces (`local` + OpenRouter + `10` provider presets = `12` total, env-var-only secrets in `0o600` `.cns-local/models.json`), ordered `5`-hop fallback chains, per-provider circuit breakers, monotonic anti-escalation guard, SSRF-hardened redirect blocking + `4 MiB` response cap, `finish_reason: MAX_TOKENS` fail-loud parsing, and FinOps hard caps (Lean `#59`). |
| **Hybrid Recall (`O(N)` GraphRAG), Cross-Repo & Deps Hygiene** | `framework/cns_recall.py`, `cns_cross_repo.py`, `cns_deps.py`, `cns_triggers.py` | Local-only `.cns-local/recall_index.sqlite` (`SCHEMA_VERSION = 2`, `0o600`, `O_NOFOLLOW`) with `O(N)` path-bucket edge index, partitioned `fts_public`/`doc_chunks` vs. `fts_private`/`doc_chunks_private`, pre-redirection `is_private = 0` stripping, weighted bounded PPR, `ResultsLedger` tombstone salience, `--graph-weight`, opt-in loopback embeddings, cycle/privacy-checked Cross-Repo Links + `related_repos` catalogs (`~/.cns/repos.yaml`, `.cns-local/related_repos.yaml`), offline-first Dependency & OSV Security Checker (`epic.py deps check`), and strictly read-only `wake_on:` trigger evaluation (`DOC-16`). |
| **Remote CAS Leases, Approved-Base PR Proof, Fork Mode & Provenance** | `framework/cns_remote_leases.py`, `cns_proof.py`, `cns_init.py`, `cns_replay.py`, `cns_clients.py`, `cns_security.py` | Optional Remote Git CAS Leases (`epic.py lease`, `refs/eos/leases/<epic>/<card>`, monotonic `fencing_token`, `CnsRemoteCasLease.tla`, Lean `#61`); offline-deterministic blast-radius merge gate (`epic.py check-pr --strict`) with **Approved-Base Monotonic PR Proof** (`approved_base_commit` via `merge-base`) and SLSA signed build provenance (`actions/attest-build-provenance`); `epic.py gh work-issue` + Outside-Contributor Fork Mode (`cns-fork-coordinator.yml`, Lean `#62`); read-only Holdout Scenarios (`holdout.paths`, `verify --holdout`); Typed Personas (`can_edit_code: false`); reversible X-Ray onboarding (`cns init`); and zero-CDN strict-CSP HTML/SVG build replays (`cns replay`). |
| **Zero-Trust, Reviewer Sandbox & Community** | `framework/cns_trust.py`, `cns_sandbox.py`, `cns_community.py` | Enforces out-of-repo trusted execution (`~/.cns/trusted/`), repository supply-chain and Lakefile trap scanning, asymmetric OCI container sandboxing for non-leader multi-user joiners, read-only network-denied **Reviewer Sandbox** (`epic.py sandbox reviewer`, `auto`/`oci`/`macos`), rolling 24h usage quotas, and SSH proof-of-possession community applications. |
| **Sentinels, Wake-on-Release & Rule Linter** | `framework/cns_sentinel.py`, `cns_board.py`, `cns_rules_lint.py` | Stores crash-safe Swarm Chaining Sentinels in gitignored `.cns-board/sentinels/` (automatically emitting canonical per-epic `<epic_id_lower>.json` sentinels on every `claim`, `release`, and `checkpoint`), emits `$0` metadata-only `card_freed`/`card_unblocked` events in `.cns-board/events.jsonl` (`epic.py wait-card` / `--wake-on-release` exit `14`), and runs read-only 4-layer rule-conflict linting (`RL-01..RL-10`). |
| **Posture Privacy, Audit, Hygiene, Bulk Ops, Shipped GC, Self-Housekeeping & Digest** | `framework/cns_privacy.py`, `cns_secret_patterns.py`, `cns_publish_audit.py`, `cns_hygiene.py`, `cns_bulk.py`, `cns_gc.py`, `cns_housekeep.py`, `cns_digest.py`, `cns_yaml_fallback.py`, `cns_diff.py`, `cns_backlog.py` | Zero-network pure-stdlib+PyYAML guardrails: **4 Repo Postures** × **4 Storage Tiers** × **4 Policy Layers** with out-of-band human pins, TOCTOU-bound human exceptions (`VisibilityExceptionGateMatrix.lean`), `.cns-local/cns_local_streams.yaml`, `PRIV-06` one-way `Private -> Public` split, offline 5-plane `epic.py audit-public`, `$0` offline Backlog Hygiene (`epic.py backlog hygiene --strict`, `PRIV-06` disjoint partitions), dry-run-by-default Bulk Ops (`epic.py bulk`, `--apply` required, `done`/`moved` refused), non-destructive Shipped-Card Closeout & GC (`framework/cns_gc.py`, `cns gc --shipped`, `DOC-21`, zero file deletions), opt-in `$0` Self-Housekeeping (`framework/cns_housekeep.py`, `cns housekeep`, `HousekeepActionGateMatrix.lean` `576` states, Tier 1 auto-do / Tier 2 deduped auto-card / Tier 3 owner escalate, zero deletions, `.cns-local/housekeep.lock`), `$0` Weekly Digest (`epic.py digest`), canonical `cns_secret_patterns.py`, pure-stdlib `cns_yaml_fallback.py` + `< 3s` `new --private --auto-id --auto-link`, bounded secret-redacted diffs, and atomic cross-epic `promote` + `DOC-12`. |
| **Signed Outbound Webhooks** | `framework/cns_webhooks.py` | Local-only (`.cns-local/webhooks.yaml` or `~/.cns/webhooks.yaml`, `0600`) stdlib HTTPS webhook engine with Lean 4–verified SSRF URL policy (`WebhookSsrfMatrix.lean`), HMAC-SHA256 signing (`X-SwarmCNS-Signature-256`), URL redaction, and zero outbound network calls when unconfigured. |

See [SECURITY.md](../SECURITY.md) for the complete threat model and [docs/VERIFICATION.md](VERIFICATION.md) for the `65` Lean 4 modules (`569` public / `480` `decide` / `165` private = `734` total theorems, `0 sorry`, `0 axiom`, `v4.14.0`), `11` TLA+ models (`22` configs, `2,992,474` Fixed states), AST ratchets, `3,000+` tests, and 6-process simulator results backing these subsystems.

[↑ Back to Top](#table-of-contents)

---

## 5. End-to-End Control Loops, Actor Authority & Multi-Swarm Routing Topology

When human operators, Chief of Staff assistants, `$0` reflexes, opt-in Autopilot, and multiple concurrent coding swarms share one repository, `framework/cns_control_loops.py` (`ControlLoopAuthorityGateMatrix.lean`) and `framework/cns_intake.py` (`InboxQuarantineGateMatrix.lean`) enforce single-owner dispatch authority and prevent double-dispatch wars, dropped directives, or cyclic deadlocks.

```mermaid
flowchart TD
    Ext["External Sources (GitHub / support@swarmcns.ai / Turnstile Form / Email)"] -->|"intake add (untrusted_external)"| Inb1["Stream #1 Inbox (INB-*, auto_dispatch: false)"]
    Owner["Human Owner (CLI / Dashboard / Authenticated Email-to-CoS)"] -->|"inbox add / Dashboard / Owner Email"| OInbox["_cns/OWNER_INBOX.md (OI-*)"]
    Owner -->|"MCP HTTP owner_readonly (35 tools)"| HttpMcp["Loopback Streamable-HTTP MCP (127.0.0.1, Bearer SHA-256)"]
    Inb1 -->|"Human Triage: promote --confirm / route / drop"| ReadyQ["Ready Queue & Topology Gate (cns_control_loops.py)"]
    OInbox -->|"Ack & Precedence Check"| ReadyQ
    HttpMcp -.->|"Read-Only Inspection"| ReadyQ

    ReadyQ -->|"Solo / Manual"| Solo["Solo Human + Coding Agent (Zero-Tax)"]
    ReadyQ -->|"CoS (71-tool MCP)"| CoS["Chief of Staff Coordinator (board post --to-epic)"]
    ReadyQ -->|"Autopilot + $0 Reflex"| Auto["modules/autopilot + cns_reflex (3A-3D + Kill-Switch)"]
    ReadyQ -->|"Multi-Swarm (--role program-lead)"| Multi["Concurrent / Sentinel-Chained Swarms (Auto-Sentinels)"]

    Solo --> Exec["Claim + Worktree + Policy-Sandboxed Skills + eos guard (/freeze)"]
    CoS --> Exec
    Auto --> Exec
    Multi --> Exec

    Exec -->|"Needs Human Key / Login"| WaitH["wait-human (Budget Clock Paused, Exempt from Reclaim)"]
    WaitH -->|"resume-human (Human-Only CLI / Dashboard)"| Exec
    Exec -->|"verify + check-pr + checkpoint"| Done["Done + Auto-Sentinel READY (ci_verified_green: false until CI)"]
```

### Routing & Authority Invariants

| Topology / Signal | Authoritative Owner | Preventing Collisions & Dropped Items |
| :--- | :--- | :--- |
| **`Solo` (no active coordinator/autopilot)** | Local human + active coding session | Zero-Tax defaults; unacked `OWNER_INBOX.md` directives surface on `ready`/`claim`. |
| **`CoS` (`--profile cos` / Owner Email-to-CoS)** | Chief of Staff assistant (`71` MCP tools) | Steers running swarms via `board post --to-epic` or `OWNER_INBOX.md`; never steals `execution_claim` locks (`cns_claim` stays `full`-only). |
| **`Autopilot + $0 Reflex`** | Opt-in `modules/autopilot/` clamped by `Layer 0.5` & `master_policy.yaml` | `evaluate_control_loop_authority_gate()` (`1,600` states in `ControlLoopAuthorityGateMatrix.lean`, plus `CnsSwarmAutopilotBridge.tla`) prevents simultaneous Autopilot dispatch against epics already held by live IDE coordinators or unsupervised manual `/swarm` sessions while allowing Autopilot-supervised `antigravity-swarm` waves; `$0` reflex wakes strictly on `addressed`/`failed` under hop & budget caps. |
| **`Multi-Swarm` & Hybrid CoS + Running Swarms** | Designated `--role program-lead` or per-epic `@coordinator` | Every `claim`/`release`/`checkpoint` updates canonical `.cns-board/sentinels/<epic_id_lower>.json`; mid-run directives route directly via `--to-epic` rather than duplicating cards. |
| **External Drops (`#1 Inbox`) vs. `wait-human` / `awaiting:`** | Human triage / human-only `resume-human` | External `INB-*` items stay quarantined behind `auto_dispatch: false` until promoted; `wait-human` and `awaiting:` human-gate shields pause card budget clocks and block `ready`/`claim`/Autopilot until human completion. |
| **Skill Sandbox & Shell Guard** | `cns_methodologies.py` + `cns_guard.py` | Local skills (`gstack`, `.agents/skills/`) run inside `evaluate_skill_policy_sandbox_gate()` (`L0..L4`), while `cns guard` + `/freeze` block destructive shell commands and out-of-scope edits (`DestructiveGuardGateMatrix.lean`). |

[↑ Back to Top](#table-of-contents)

---

## 6. Extending SwarmCNS (Optional Modules & Legacy Plugins)

SwarmCNS supports two extension mechanisms: modern composable domain modules (`modules/`) and legacy repository-local audit/lifecycle adapters.

### Composable Optional Modules (`modules/` & `cns_config.KNOWN_MODULES`)

Core SwarmCNS stays strictly independent of optional domain modules. Static checks (`scripts/check_cns_invariants.py`) enforce zero `framework/ -> modules/` imports and zero cross-module `modules/A -> modules/B` imports:

- **Dormant by default:** Eight official modules ship under `modules/` (`theory`, `lean`, `experiments`, `releases`, `ops`, `github_bridge`, `trackers`, `autopilot`) — all off by default until enabled via `scripts/install.py --with-module <name>` ([modules/README.md](../modules/README.md)).
- **Isolated hook caching & trusted loading:** Module hooks (`CARD_SCHEMA`, `EXTRA_STAGES`, `validate`, `register_cli`, `card_kg_edges`, `site_snapshot`) are cached by `(resolved_module_dir, name)` for multi-repo isolation. When `CNS_TRUSTED_RUNTIME=1` is set, modules load exclusively from `0444` `~/.cns/trusted/modules/` after SHA-256 verification.
- **Templates, workflows, panels & highlight decks:** `framework/cns_blueprints.py` and `framework/cns_showcase.py` provide `28` pure-YAML card templates, `19` atomic multi-card loop blueprints (incl. `product-onramp`, `breakthrough-discovery`, and `dialectical-panel`), `4` composable starter workflows (`research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, `design-to-delivery`), `13` opt-in specialist personas, `5` named agent teams, and optional zero-CDN UI Highlight Decks. See [All 46 Handbooks](handbooks/README.md) (`#44` `WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md`, `#45` `QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md`, `#46` `EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md`) for setup details.

### Core Extension Hook SPI (`framework/cns_extensions.py`)

External Python packages that depend on `swarmcns` (`pip install swarmcns`) can extend SwarmCNS without modifying core files via the `EXTENSION_API_VERSION = "1.0"` Service Provider Interface (`importlib.metadata.entry_points(group="cns_extensions")`):

- **Zero overhead when unused:** Discovery returns in `O(1)` with zero extension imports when no extensions are registered.
- **Six typed hooks:** `register_cli(subparsers, context)`, `register_mcp_tools(server)`, `register_dashboard_tabs()`, `register_dashboard_routes()`, `on_intake_route(payload, decision)`, and `on_governance_check(context)`.
- **Non-bypassable security boundary:** `evaluate_extension_trust()` rejects in-repo code, untrusted packages, unsandboxed multi-user non-leader contexts, and unallowlisted extensions under `public` posture. Extensions can never register `HUMAN_ONLY_ESCAPE_TOOLS`, declare `human_only_escape`, shadow core CLI/MCP/Dashboard surfaces, or weaken quarantine and governance denials.

### Legacy Audit & Lifecycle Plugins

Older adapter plugins expose `run`, `generated_files`, and `brief_section` hooks:

- **Explicit activation only:** The default optional audit adapter activates only when an `_cns/audit/` directory is installed (and an incomplete installed registry fails validation); the lifecycle adapter activates only when its committed tip exists.
- **Inspect before enabling:** Plugins execute with the user's filesystem permissions, so always audit plugin code first. Keep project-specific inventories and reconciliation logic in the consuming project rather than in the reusable framework.

[↑ Back to Top](#table-of-contents)
