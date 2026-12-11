# EOS Architecture & Operating Limits

This document explains how **EOS (Epic Operating System)** — **the agentic nervous system**, a breakthrough cross-platform coordination layer for AI agents and swarms — structures ownership across files, enforces concurrency and security boundaries, and isolates optional extensions. It is written for engineers, security reviewers, and contributors evaluating what EOS guarantees — and what it intentionally leaves out of scope.

## Table of Contents

1. [System Overview & Record Ownership](#1-system-overview--record-ownership)
2. [Atomic Persistence, Concurrency & Filesystem Boundaries](#2-atomic-persistence-concurrency--filesystem-boundaries)
3. [Dashboard, Multi-Repo Portfolio & Public Export Boundaries](#3-dashboard-multi-repo-portfolio--public-export-boundaries)
4. [Coordination, MCP, Security & Orchestrator Subsystems](#4-coordination-mcp-security--orchestrator-subsystems)
5. [End-to-End Control Loops, Actor Authority & Multi-Swarm Routing Topology](#5-end-to-end-control-loops-actor-authority--multi-swarm-routing-topology)
6. [Extending EOS (Optional Modules & Legacy Plugins)](#6-extending-eos-optional-modules--legacy-plugins)

---

## 1. System Overview & Record Ownership

EOS keeps every piece of project state in plain Git-versioned Markdown and YAML files, separating authoritative human/agent records from mechanically rebuilt views. Each core tool owns a well-defined slice of that state without relying on a database or background daemon.

| Component | Owned Scope & Responsibilities | Key Architectural Limits |
| :--- | :--- | :--- |
| **`epic.py`** | Reads Markdown/YAML work cards, decisions, charter, plan, live handoff, and history; rebuilds derived `LEDGER.md`, `DAG.md`, and context briefs. | `PAP` is a standing artifact ledger excluded from the execution queue; work status, evidence disposition, and publication readiness remain separate dimensions. |
| **`audit_state.py`** | Verifies exact Markdown section hashes, rejects duplicate keys and ambiguous headings, and marks stale claims `NEEDS_REVIEW` without a current verdict. | A dependency edge records a review prerequisite — it does not prove logical implication. |
| **`claim_store.py`** | Preserves a frozen legacy registry and writes immutable claim versions plus manifests with exclusive writer markers and preimage authority checks. | Local POSIX guarantees only — not multi-host leases or distributed fencing. |
| **`knowledge.py`** | Builds sharded lexical inventories and federates records across local repos without a database, exposing drift via context/accepted fingerprints. | Lexical declarations may include text a language parser rejects; inventory is not compilation, scientific review, or proof checking. Source configs are trusted local inputs, not an untrusted-server API. |
| **`paper_trail.py`** | Optional hardened artifact lifecycle with namespaced IDs and exact-subject receipts binding technical review, manuscript instruction, verification, and publication separately. | Hash-linked history uses local `flock`, checks expected revision, refuses record/receiver deletion, and detects missing history/orphan writes at the committed tip. Recovery is diagnosis-only and never silently adopts or discards a crashed revision. |
| **`integrations/legacy_lifecycle/`** | Compatibility module preserving an older lifecycle API and signed-edition display behavior. | Not loaded by default; uses a different ledger schema without explicit-tip recovery guarantees. Migration requires reviewed field mapping and preservation tests (no automatic converter). |

### `claim_store.py` Local Recovery Semantics

When `claim_store.py` rotates an authority pointer, it stages the update durably before performing an atomic replacement. If a writer crashes mid-operation, recovery removes only a dead owner's unchanged marker (a live or reused PID requires human review), and rollback verifies the authority digest first. Before/after-switch process termination, overlapping writers, tamper, and rollback are tested against synthetic local files.

[↑ Back to Top](#table-of-contents)

---

## 2. Atomic Persistence, Concurrency & Filesystem Boundaries

EOS prevents single-file corruption and same-host race conditions through POSIX primitives while staying transparent about what requires multi-writer coordination or external infrastructure.

- **Single-file crash safety & non-nested locks:** Individual `epic.py` Markdown, YAML, and HTML writes route through `framework/_atomic.py` (same-directory `mkstemp` + `flush` + `os.fsync` + `os.replace`) so a mid-write crash cannot truncate an existing file to zero bytes. Concurrency relies on local advisory POSIX `flock` with strict non-nested lock ordering (`epic_lock` and `board_lock` never nest).
- **Single-writer multi-file checkpoints:** Multi-file `epic.py checkpoint` updates are coordinated single-writer operations rather than multi-file ACID transactions. Coordinate one writer per epic and maintain Git commits or backups.
- **Cooperative local POSIX filesystems only:** Generated files may be rebuilt, but concurrent manual edits to authoritative Markdown still require coordination. Both journal protocols assume a suitable local POSIX filesystem and cooperative writers — they have **not** been validated for shared network volumes, Windows, distributed locks, or malicious concurrent modification, and no process-survival or pod-replacement runtime is implemented.
- **Local metadata vs. cryptographic authorization:** Receipts, authors, and local approvals are metadata rather than cryptographic signatures, identity verification, role-based authorization, or permission to act externally (except where multi-user Git SSH board signing is explicitly enabled; see [SECURITY.md](../SECURITY.md)).
- **Native linked worktrees & archive-before-reset rewind (`eos_worktree.py`, `eos_rewind.py`):** Linked worktrees resolve `_eos/` and `.eos-board/` onto the primary checkout via `git rev-parse --git-common-dir` (checked for split-brain diffs by `DOC-08`), verify clean/squash-merged state via `evaluate_worktree_release_gate()` (`WorktreeReleaseGateMatrix.lean`), and support archive-before-reset `eos rewind` (`RewindGateMatrix.lean`) with secret-safe Negative Memory without running blind `git clean -fd`. Automated `worktree.enabled` gating remains opt-in (`false` default). The standalone [worktrees helper](../examples/worktrees/README.md) remains preserved as a lightweight example.
- **Narrow legacy conventions:** Certain defaults remain intentionally narrow, including stage/ID formats, an `America/New_York` timestamp convention, and standard Markdown headings. Owner labels are configurable, and scientific subject matter is never hardcoded into the core framework.

[↑ Back to Top](#table-of-contents)

---

## 3. Dashboard, Multi-Repo Portfolio & Public Export Boundaries

The EOS Dashboard (`epic.py site`) provides a zero-CDN local visualization and optional control plane with strict network and cross-repo isolation.

- **Loopback-only & read-only by default:** `epic.py site build` and `epic.py site serve` are read-only projections of Git-native EOS files, Markdown tables/notes, and `knowledge.py` inventories. The HTTP server refuses non-loopback bind hosts (accepting only `127.0.0.1`, `localhost`, and `::1`), validates `Host`, `Origin`, and `Sec-Fetch-Site` headers, and returns `405` on mutating HTTP verbs unless `--writable` (or `--writable-repos` in multi-repo `--repos` Portfolio mode) is passed.
- **Multi-repo Portfolio CSRF & trust isolation:** Multi-repo serving locks the repository registry at boot into an immutable `MappingProxyType`, enforces per-repo HMAC-SHA256 `X-EOS-CSRF` tokens, and runs startup `eos_trust.verify_repo_security()` — automatically downgrading critical-failed or unverified repositories to `untrusted_forced_readonly`.
- **Safe static, privacy & public exports:** Always write static builds to a gitignored path (default `.eos-site/`), pass `--exclude-private` to omit local/private streams before sharing snapshots, or use `epic.py site export-public --with-embed` and `epic.py replay` for allowlist-only zero-PII public status bundles and zero-CDN strict-CSP HTML/SVG build replays (which fail closed on `local_private` and `repo_private` tracked cards/streams — proven in `PublicExportFilterMatrix.lean` `repo_private_streams_always_stripped` — `ops` streams, `.eos-local/`, and Git emails). Live dirty worktree diffs (`GET /api/card/dirty-diff`), Recall queries (`GET /api/recall`), Wake Triggers (`GET /api/wake-triggers`, `POST /api/card/wake`, `POST /api/card/snooze`), Bake-Off previews (`GET /api/bakeoffs`), `#epic` Factory Room posts (`POST /api/board/post`), PR Proof Readiness previews, Replay downloads (`GET /api/replay/download`, `POST /api/replay/export`), Privacy Posture/Exception controls (`GET /api/privacy/posture`, `POST /api/privacy/posture`, `POST /api/privacy/exception`, `POST /api/privacy/exception-revoke`), Stream Settings & Governance controls (`GET/POST /api/streams/settings`, `POST /api/card/restore` with 10s Trash Undo), Model Router configuration (`GET /api/models/status`, `POST /api/models/config`), External Skill Catalog proposals (`GET /api/skills/external-catalog`, `POST /api/skills/external-propose`), and safe card moves (`POST /api/card/move-to-private` + `GET /api/privacy/streams`) run strictly on the local loopback server (Host + CSRF + writable gated) and are AST-verified to never leak private state or read `recall_index.sqlite` inside static builds.

[↑ Back to Top](#table-of-contents)

---

## 4. Coordination, MCP, Security & Orchestrator Subsystems

EOS layers optional coordination, MCP access, zero-trust verification, and outer-loop orchestration cleanly around its core file engine.

| Subsystem | Module | Key Design & Safety Boundaries |
| :--- | :--- | :--- |
| **Master Orchestrator** | `framework/eos_orchestrator.py` | Pure-stdlib outer-loop Watchdog, deterministic conflict adjudicator, and Skeptic QA auditor (`orchestrator.enabled` defaults to `false` in `solo` mode, `true` in `multi_user` mode). Enforces monotonic `min_authority` ceilings (`Master -> Parent -> Project`), cycle/depth termination at the Root Human Owner Inbox, unconditional bypass of non-delegable Root Human Escapes, and strict non-nested locking (`board_lock` never nests with `epic_lock`). |
| **Local MCP & ACP Servers** | `framework/eos_mcp.py`, `eos_mcp_http.py`, `eos_acp.py` | Local `stdio` JSON-RPC 2.0 MCP server and optional hardened loopback Streamable-HTTP MCP server (`eos mcp serve --transport http`, `127.0.0.1`/`::1`/`localhost` only, `0o600` SHA-256 bearer tokens, `Mcp-Session-Id` + `2025-06-18` protocol, SSE `GET /mcp`, `60 req/min` rate limiter) exposing `readonly` (`27`), `owner_readonly` (`27`), `inbox_only` (`1`), `cos` (`61`), and `full` (`63`) profiles while denying `HUMAN_ONLY_ESCAPE_TOOLS` across all 5 profiles, complete MCP `2025-06-18` `ToolAnnotations` (`openWorldHint: false` on `59` offline tools / `true` on `4` outbound tools) + `structuredContent`, typed `effect_class` / `outcome_state`, `16` `--client` presets (incl. `codex`), multi-MCP shadow-config check (`DOC-10`), and `8` privacy-filtered `eos://` resources, plus native ACP adapter (`eos acp serve`). |
| **Governance, AI Constitution & Causal Rollback** | `framework/eos_mandates.py`, `eos_v19_gates.py`, `eos_control_loops.py`, `eos_methodologies.py`, `eos_human_wait.py`, `eos_card_lifecycle.py`, `eos_guard.py` | Strictly opt-in (`is_governance_configured()` Zero-Tax default). Enforces `Layer 0.5` Default EOS AI Constitution (Articles I–V + Fair-Competition Clause, agent-immutable), 3-Choice Policy Studio (`eos/mandates.yaml`, `9` templates, pure AST predicates, `8` monotonic dials, Shadow mode, `50`-epoch snapshot ring, TTL steering), `L0..L4` envelope, blocking `DEC-*` gates & Causal Rollback Sagas (Human-Commit Guard, diamond preservation, non-destructive `main` revert), closed-loop single-owner control authority, policy-sandboxed methodologies (`garrytan/gstack` MIT interop + `skills context-bill`), pure-Python destructive-command guard & `/freeze` (`DestructiveGuardGateMatrix.lean`), `wait-human` budget-clock pauses, and reversible `archive`/`trash` (`purge` human-only). |
| **Two-Tier Support, Outbound Transport & Email-to-CoS** | `framework/eos_remote_transport.py`, `eos_email_cos.py`, `eos_intake.py`, `eos_service.py` | Public GitHub Front Door (`github_bridge`) + Private `support@epicos.dev` Back Office (`support_public_quarantined`) + Cloudflare Turnstile Web Contact Form (`web_turnstile`), `PRIV-05` tracked PII/policy blocks, Ship-to-Notify zero-PII `promoted_from` linkage, `$0` recall draft replies with TOCTOU `--toctou-hash` human-only send walls (`OutboundReplyGateMatrix.lean`), allowlisted HTTPS-only SSRF-guarded transport (`api.github.com`, `api.cloudflare.com`, `api.resend.com`), physical rate fuses, authenticated Owner Email-to-CoS, and opt-in cross-platform non-root `eos service` watchers (`launchd` / `systemd --user` / Windows Task Scheduler). |
| **Autopilot v2 Safety Kernel, Reflexes & Admitted Skills** | `framework/eos_autopilot_kernel.py`, `eos_reflex.py`, `eos_skills.py` | Layer-1 immutable safety kernel (`basic`/`engineer` profiles clamped by `master_policy.yaml`, Green/Amber/Orange/Red budget pacing, `0o600` `ResultsLedger`, out-of-process stdio JSON-RPC SPI plugins), 4-phase crash-reconciled journal + `$0.50` budget reservations + `3A–3D` self-heal oscillation/monotonic/diff-size breakers + guarded Draft Auto-PR (`EOSAutopilotSelfHealLoop.tla`), `$0` local reactive reflex tree, SHA-256-pinned admitted skills & opt-in SHA-pinned external skill catalogs (`skills.trusted_catalogs`, OSI license gate, `ExternalSkillAdmissionGateMatrix.lean`), and `<= 5s` `os.killpg` global kill-switch (`EOSAutopilotKillSwitch.tla`, `DOC-17`). |
| **Optional Multi-Provider Model Router** | `framework/eos_llm_router.py` | Strictly opt-in per-task LLM routing across `7` active task surfaces (`local` + OpenRouter + `10` provider presets, env-var-only secrets in `0o600` `.eos-local/models.json`), ordered `5`-hop fallback chains, per-provider circuit breakers, monotonic anti-escalation guard, SSRF-hardened redirect blocking + `4 MiB` response cap, `finish_reason: MAX_TOKENS` fail-loud parsing, and FinOps hard caps (`ModelRoutingBudgetGateMatrix.lean`). |
| **Hybrid Recall (`O(N)` GraphRAG), Cross-Repo Links & Triggers** | `framework/eos_recall.py`, `eos_cross_repo.py`, `eos_triggers.py` | Local-only `.eos-local/recall_index.sqlite` (`SCHEMA_VERSION = 2`, `0o600`, `O_NOFOLLOW`) with `O(N)` path-bucket edge index, partitioned `fts_public`/`doc_chunks` vs. `fts_private`/`doc_chunks_private`, pre-redirection `is_private = 0` stripping, weighted bounded PPR, `ResultsLedger` tombstone salience, `--graph-weight`, opt-in loopback embeddings, cycle/privacy-checked Cross-Repo Dependency Links (`~/.eos/repos.yaml`), and strictly read-only `wake_on:` trigger evaluation (`DOC-16`). |
| **Bake-Offs & `$0` Sim-Lab** | `framework/eos_bakeoff.py`, `eos_sim.py` | Isolated 2-stack worktree comparison & sequential execution (`BakeoffDispatchGateMatrix.lean`) with scrubbed runner env and privacy-scrubbed `1200x630` SVG scorecards in `.eos-local/bakeoffs/` (`0600`), plus wheel-packaged `$0` Digital-Twin Sim-Lab (`epic.py sim-lab`, `6` core scenarios and `12` with `--suite extended`). |
| **Native Worktrees & Rewind** | `framework/eos_worktree.py`, `eos_rewind.py` | Pure-stdlib linked worktree auto-discovery (`antigravity`/`claude-code`/`cursor`/`devin`), primary `--git-common-dir` `_eos/` routing, squash-merge release gate, non-destructive `worktree gc` (`--dry-run` default), pre-claim `refs/eos/pre-claim/...` snapshots, archive-before-reset `.eos-local/attempts/` (`0600`), and secret-safe Negative Memory (`WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`, `EOSWorktreeRewind.tla`). |
| **Terminal Control Room & FinOps** | `framework/eos_top.py`, `eos_finops.py`, `eos_finops_parsers.py` | Zero-dependency `curses`/VT100/`--once --json`/`--portfolio` TUI with mandatory `sanitize_terminal_text()` ANSI/OSC-52 stripping and `evaluate_top_action_gate()`, plus `0600` `.eos-local/usage_ledger.json` empirical FinOps attribution, opt-in loopback OTLP receiver (`OtlpReceiverGateMatrix.lean`), OpenCode RO-SQLite ingestion, and Devin `--acus` (`TopControlGateMatrix.lean`, `FinopsAttributionGateMatrix.lean`, `DOC-15`). |
| **PR Proof, Holdouts & Personas** | `framework/eos_proof.py`, `eos_init.py`, `eos_replay.py`, `eos_clients.py`, `eos_security.py` | Offline-deterministic blast-radius merge gate (`epic.py check-pr --strict`), read-only Holdout Scenarios (`holdout.paths`, `verify --holdout`), Typed Personas (`can_edit_code: false`), reversible read-only X-Ray onboarding (`eos init` / `uvx epic-operating-system init`, `--scan-todos` opt-in, strict `[y/N]` background service consent), and zero-CDN strict-CSP HTML/SVG build replays (`eos replay`). |
| **Zero-Trust & Community** | `framework/eos_trust.py`, `eos_sandbox.py`, `eos_community.py` | Enforces out-of-repo trusted execution (`~/.eos/trusted/`), repository supply-chain and Lakefile trap scanning, asymmetric OCI container sandboxing for non-leader multi-user joiners, rolling 24h usage quotas, and SSH proof-of-possession community applications. |
| **Sentinels & Rule Linter** | `framework/eos_sentinel.py`, `eos_rules_lint.py` | Stores crash-safe Swarm Chaining Sentinels in gitignored `.eos-board/sentinels/` (automatically emitting canonical per-epic `<epic_id_lower>.json` sentinels on every `claim`, `release`, and `checkpoint`) and runs read-only 4-layer rule-conflict linting across repo and global rules. |
| **Posture-Aware Privacy, Audit, Dirty Diff, Fast-Path & Backlog** | `framework/eos_privacy.py`, `eos_secret_patterns.py`, `eos_publish_audit.py`, `eos_yaml_fallback.py`, `eos_diff.py`, `eos_backlog.py` | Zero-network pure-stdlib+PyYAML guardrails: **4 Repo Postures** (`public`, `private_may_publish`, `private_team`, `local_only`) × **4 Storage Tiers** (`public_tracked`, `repo_private_tracked`, `local_private_gitignored`, `hard_never_commit`) × **4 Policy Layers** with out-of-band human pins (`~/.eos/repo_privacy_ledger.json` `0o600`), TOCTOU-bound human exceptions (`~/.eos/privacy_exceptions.json` `0o600`, `VisibilityExceptionGateMatrix.lean` `384` states), `.eos-local/eos_local_streams.yaml` (`L0`-locked local stream overrides, custom `card_id_prefix`, per-stream `skeptic_policy`), `PRIV-06` one-way `Private -> Public` split, offline 5-plane `epic.py audit-public` (`0o600` `.eos-local/publish_audit_<ts>.md`), canonical `eos_secret_patterns.py`, pure-stdlib `eos_yaml_fallback.py` + `< 3s` 1-call `new --private --auto-id` / `--batch-json`, `DOC-11`/`DOC-19`, bounded secret-redacted diffs in `.eos-local/reclaim-diffs/` (`0600`), and atomic cross-epic `promote` + `stale --check-backlog` (`DOC-12`). |
| **Signed Outbound Webhooks** | `framework/eos_webhooks.py` | Local-only (`.eos-local/webhooks.yaml` or `~/.eos/webhooks.yaml`, `0600`) stdlib HTTPS webhook engine with Lean 4–verified SSRF URL policy (`WebhookSsrfMatrix.lean`), HMAC-SHA256 signing (`X-EOS-Signature-256`), URL redaction, and zero outbound network calls when unconfigured. |

See [SECURITY.md](../SECURITY.md) for the complete threat model and [docs/VERIFICATION.md](VERIFICATION.md) for the TLA+, Lean 4, AST ratchet, and 6-process simulator results backing these subsystems.

[↑ Back to Top](#table-of-contents)

---

## 5. End-to-End Control Loops, Actor Authority & Multi-Swarm Routing Topology

When human operators, Chief of Staff assistants, `$0` reflexes, opt-in Autopilot, and multiple concurrent coding swarms share one repository, `framework/eos_control_loops.py` (`ControlLoopAuthorityGateMatrix.lean`) and `framework/eos_intake.py` (`InboxQuarantineGateMatrix.lean`) enforce single-owner dispatch authority and prevent double-dispatch wars, dropped directives, or cyclic deadlocks.

```mermaid
flowchart TD
    Ext["External Sources (GitHub / support@epicos.dev / Turnstile Form / Email)"] -->|"intake add (untrusted_external)"| Inb1["Stream #1 Inbox (INB-*, auto_dispatch: false)"]
    Owner["Human Owner (CLI / Dashboard / Authenticated Email-to-CoS)"] -->|"inbox add / Dashboard / Owner Email"| OInbox["_eos/OWNER_INBOX.md (OI-*)"]
    Owner -->|"MCP HTTP owner_readonly (27 tools)"| HttpMcp["Loopback Streamable-HTTP MCP (127.0.0.1, Bearer SHA-256)"]
    Inb1 -->|"Human Triage: promote --confirm / route / drop"| ReadyQ["Ready Queue & Topology Gate (eos_control_loops.py)"]
    OInbox -->|"Ack & Precedence Check"| ReadyQ
    HttpMcp -.->|"Read-Only Inspection"| ReadyQ

    ReadyQ -->|"Solo / Manual"| Solo["Solo Human + Coding Agent (Zero-Tax)"]
    ReadyQ -->|"CoS (61-tool MCP)"| CoS["Chief of Staff Coordinator (board post --to-epic)"]
    ReadyQ -->|"Autopilot + $0 Reflex"| Auto["modules/autopilot + eos_reflex (3A-3D + Kill-Switch)"]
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
| **`CoS` (`--profile cos` / Owner Email-to-CoS)** | Chief of Staff assistant (`61` MCP tools) | Steers running swarms via `board post --to-epic` or `OWNER_INBOX.md`; never steals `execution_claim` locks (`eos_claim` stays `full`-only). |
| **`Autopilot + $0 Reflex`** | Opt-in `modules/autopilot/` clamped by `Layer 0.5` & `master_policy.yaml` | `evaluate_control_loop_authority_gate()` prevents simultaneous Autopilot dispatch against epics already held by live IDE coordinators; `$0` reflex wakes strictly on `addressed`/`failed` under hop & budget caps. |
| **`Multi-Swarm` & Hybrid CoS + Running Swarms** | Designated `--role program-lead` or per-epic `@coordinator` | Every `claim`/`release`/`checkpoint` updates canonical `.eos-board/sentinels/<epic_id_lower>.json`; mid-run directives route directly via `--to-epic` rather than duplicating cards. |
| **External Drops (`#1 Inbox`) vs. `wait-human`** | Human triage / human-only `resume-human` | External `INB-*` items stay quarantined behind `auto_dispatch: false` until promoted; `wait-human` pauses card budget clocks and exempts from stale reclaim until human completion. |
| **Skill Sandbox & Shell Guard** | `eos_methodologies.py` + `eos_guard.py` | Local skills (`gstack`, `.agents/skills/`) run inside `evaluate_skill_policy_sandbox_gate()` (`L0..L4`), while `eos guard` + `/freeze` block destructive shell commands and out-of-scope edits (`DestructiveGuardGateMatrix.lean`). |

[↑ Back to Top](#table-of-contents)

---

## 6. Extending EOS (Optional Modules & Legacy Plugins)

EOS supports two extension mechanisms: modern composable domain modules (`modules/`) and legacy repository-local audit/lifecycle adapters.

### Composable Optional Modules (`modules/` & `eos_config.KNOWN_MODULES`)

Core EOS stays strictly independent of optional domain modules. Static checks (`scripts/check_eos_invariants.py`) enforce zero `framework/ -> modules/` imports and zero cross-module `modules/A -> modules/B` imports:

- **Dormant by default:** Eight official modules ship under `modules/` (`theory`, `lean`, `experiments`, `releases`, `ops`, `github_bridge`, `trackers`, `autopilot`) — all off by default until enabled via `scripts/install.py --with-module <name>` ([modules/README.md](../modules/README.md)).
- **Isolated hook caching & trusted loading:** Module hooks (`CARD_SCHEMA`, `EXTRA_STAGES`, `validate`, `register_cli`, `card_kg_edges`, `site_snapshot`) are cached by `(resolved_module_dir, name)` for multi-repo isolation. When `EOS_TRUSTED_RUNTIME=1` is set, modules load exclusively from `0444` `~/.eos/trusted/modules/` after SHA-256 verification.
- **Templates, blueprints & highlight decks:** `framework/eos_blueprints.py` and `framework/eos_showcase.py` provide pure-YAML card templates, atomic multi-card loop blueprints, and optional zero-CDN UI Highlight Decks.

### Legacy Audit & Lifecycle Plugins

Older adapter plugins expose `run`, `generated_files`, and `brief_section` hooks:

- **Explicit activation only:** The default optional audit adapter activates only when an `_eos/audit/` directory is installed (and an incomplete installed registry fails validation); the lifecycle adapter activates only when its committed tip exists.
- **Inspect before enabling:** Plugins execute with the user's filesystem permissions, so always audit plugin code first. Keep project-specific inventories and reconciliation logic in the consuming project rather than in the reusable framework.

[↑ Back to Top](#table-of-contents)
