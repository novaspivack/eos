# SwarmCNS™ Security Policy & Threat Model

This document explains how to report security vulnerabilities responsibly and details the defense-in-depth controls that protect solo developers, multi-IDE **Metaswarms**, and external collaborators running **SwarmCNS**. It is written for security reviewers, team leaders, and contributors evaluating SwarmCNS's local and multi-user guarantees.

## Table of Contents

1. [Reporting a Vulnerability](#reporting-a-vulnerability)
2. [Supported Versions](#supported-versions)
3. [Core Local & Metaswarm Security Controls](#core-local--metaswarm-security-controls)
4. [Supply-Chain Verification, Joiner Sandboxing & Contribution Quotas](#supply-chain-verification-joiner-sandboxing--contribution-quotas)
5. [Local MCP Server Security Model](#local-mcp-server-security-model)
6. [Portfolio, Community, Module & Orchestrator Controls](#portfolio-community-module--orchestrator-controls)

---

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub Issues, Discussions, or Pull Requests.**

If you discover a security issue in SwarmCNS — such as a path-traversal bypass, prompt-injection fence escape, Dashboard CSRF or DNS-rebinding bypass, local consent-gate bypass, HTTP MCP auth bypass, or signature verification flaw — report it privately through [GitHub Security Advisories](https://github.com/swarmcns/swarmcns/security/advisories/new) or email **[support@swarmcns.ai](mailto:support@swarmcns.ai)** (routed to SwarmCNS's private, gitignored `support_public_quarantined` back office).

First check your installed SwarmCNS version or commit SHA:

```sh
# Print the installed SwarmCNS version
python3 framework/epic.py --version
```

Include these details in your private report so maintainers can triage and verify a fix quickly:

- **Affected version:** Your `epic.py --version` output or Git commit SHA.
- **Reproduction details:** Exact reproduction steps, minimal proof-of-concept inputs, and affected module(s).
- **Impact & mitigation:** An assessment of the security impact and any suggested mitigation.

We aim to acknowledge private reports within **72 hours**, provide an initial triage assessment within **7 days**, and coordinate a fix and advisory disclosure timeline with you once a patch is verified.

[↑ Back to Top](#table-of-contents)

---

## Supported Versions

Only active release lines receive security fixes and manifest updates.

| Version | Supported | Notes |
| :--- | :--- | :--- |
| `1.10.x` | Yes | Current active release line (`v1.10.0`) |
| `1.9.x` | Yes | Security fixes backported while `1.9.x` is active |
| `1.8.x` | Yes | Security fixes backported while `1.8.x` is active |
| `1.7.x` | No | Upgrade to `1.10.x` |
| `<= 1.6.x` | No | Please upgrade to `1.10.x` |

[↑ Back to Top](#table-of-contents)

---

## Core Local & Metaswarm Security Controls

SwarmCNS is a **local-first, Git-native coordination and evidence framework** rather than a hosted multi-tenant service. Its foundational security layer enforces defense-in-depth across local web dashboards, multi-IDE Metaswarms, and untrusted repository inputs.

### 1. Loopback-Only Dashboard & Human Control Plane

The local Dashboard (`framework/cns_site.py`) serves read-only views by default and exposes local mutations only when explicitly requested by the user:

- **Strict loopback binding:** `epic.py site serve` binds only to loopback addresses (`127.0.0.1`, `localhost`, `::1`) and refuses non-loopback bind hosts.
- **Read-only by default:** Mutating HTTP verbs return `405` unless `--writable` (or `--writable-repos` in multi-repo Portfolio mode) is explicitly passed.
- **Per-boot CSRF & claimed-card locks:** Writable sessions require a per-boot `X-SwarmCNS-CSRF` header and loopback `Origin` verification on every mutation, and refuse direct edits to agent-claimed cards (`HTTP 409 card_claimed_by_agent`).

### 2. Zero-CDN CSP & DNS Rebinding Defense

The Dashboard bundles zero external CDN scripts, fonts, or stylesheets so it stays safe offline and immune to third-party script injection:

- **Strict Content Security Policy:** Responses serve `default-src 'self' 'unsafe-inline' data: blob:; connect-src 'self'; frame-ancestors 'none'`.
- **DNS rebinding defense:** Every HTTP request validates the `Host` header against `LOOPBACK_HOSTS` via `is_allowed_loopback_host`.
- **Browser URL & editor-link sanitization:** Peer-authored `file:` schemes are sanitized by `safeUrl()`, and local editor jump links require `trust_tier === "local_self"` with repository-root containment.

### 3. Allowlisted Transports & Plugins

Dynamic `importlib` loading in `framework/cns_board.py` and `framework/epic.py` is restricted to built-in transports (`local`, `git_ref`) and built-in plugins. An external `module:Class` plugin loads only if explicitly allowlisted in gitignored local security policy (`.cns-local/policy.json` or `~/.cns/local_policy.json`, mode `0600`). Git-tracked `cns/cns_repo_config.yaml` alone can never trigger arbitrary Python module imports.

### 4. Local Execution Sovereignty (Canonical SHA-256 Consent Gate)

No remote peer, board message, or Git push can authorize card execution on another contributor's machine without explicit local consent (`framework/cns_security.py`).

In `team.mode: multi_user`, `claim_card()` computes a canonical SHA-256 hash over execution-relevant card fields (`id`, `title`, `stage`, `owns_paths`, `spec`, `decisions`, `depends_on`, `resources`, and body excluding `## History`). It verifies that `(card_uid, canonical_sha256)` is approved in gitignored `.cns-local/approvals.json` (mode `0600`), refusing unapproved or modified peer cards with `ConsentRequiredError`.

```sh
# Locally approve a peer-authored card before claiming it in multi-user mode
~/.cns/bin/cns --repo /path/to/repo trust approve S1-02 --epic specs/EPIC_001_APP
```

*(A local human operator can also pass `--accept-remote-card` once on CLI; automated agents and MCP clients cannot.)*

### 5. Signed Sibling Board Refs & Causal Control Lattice

In multi-user mode, `framework/cns_board.py` isolates participant state into sibling orphan Git refs (`refs/eos/users/<handle>`) to prevent directory/file ref collisions, while the Team Leader publishes global pause and moderation state to `refs/eos/control`:

- **SSH commit signing & verification:** When Git SSH signing is active or `require_signed_board: true` is set, commits are signed with `git commit-tree -S` and verified on ingest against `cns/allowed_signers` via `git verify-commit --raw`. Signer principals must match the claimed handle or leader, with mismatches quarantined.
- **Fail-safe causal control lattice:** Concurrent control merges obey a deterministic lattice where **Pause beats Resume**, and corrupt `control.json` payloads fail closed (`paused: True`) with quarantine.

### 6. Prompt-Injection Sanitization & Trust-Tier Fencing

SwarmCNS strips invisible terminal and Unicode smuggling vectors before returning untrusted peer content to an agent (`framework/cns_security.py`):

- **Character & escape stripping:** Peer content is stripped of ANSI/VT100/C1 escapes, non-whitespace control characters, Unicode bidirectional overrides, and invisible Unicode tag characters (`U+E0000..U+E007F`). Closing XML fence tags (`</untrusted_`, `</cns_snapshot_data`) are neutralized.
- **Local trust-tier computation:** Trust tiers (`local_self`, `verified_peer`, `unverified_peer`) are computed locally on read and never trusted from remote payloads. Non-`local_self` peer messages, cards, and inbox entries are wrapped in `<untrusted_*>` XML fences and scanned against `security.protected_paths` and high-risk shell patterns.

### 7. Path Containment, Coordination Locks vs. OS Edit Sandboxing & Crash-Safe Atomic Persistence

All resolved document, watchlist, worktree, and seed paths enforce `resolved.is_relative_to(repo_root.resolve())` containment (`framework/epic.py`). Authoritative file writes route through `framework/_atomic.py` using same-directory tempfiles, `flush`, `os.fsync`, `os.replace`, pre-replace `chmod`, and non-nested advisory POSIX `flock` locking.

SwarmCNS explicitly separates **Git-native coordination locks** from **OS-level edit sandboxing**:

| Boundary Layer | Mechanism | What It Enforces | What It Does Not Enforce |
| :--- | :--- | :--- | :--- |
| **Coordination Locks (`claim`, `owns_paths`, `claim_epoch`, `flock`)** | `framework/epic.py`, `cns_remote_leases.py` | Prevents simultaneous claims on the same card/paths, rejects stale-epoch `claim`/`release`/`update` mutations (`StaleClaimEpochError`), and records declared `owns_paths`. | Does **not** intercept arbitrary local shell/IDE writes at edit time. |
| **Commit/Push & PR Scope Gates (`install-claim-hook`, `/freeze`, `check-pr --strict --strict-scope`)** | `framework/cns_guard.py`, `cns_proof.py` | Rejects out-of-`owns_paths` or stale-`claim_epoch` staged/pushed changes at Git hook time (`cns guard install-claim-hook`), and fails PRs on unowned or protected edits (`check-pr --strict --strict-scope` / `pr_proof.strict_scope: true`). | Does **not** prevent an unconstrained process from writing uncommitted files before `git commit` or `--no-verify`. |
| **OS Edit & Network Sandboxing (`cns sandbox`)** | `framework/cns_sandbox.py` | Enforces kernel/container isolation (`--network=none`, `--cap-drop=ALL`, read-only mounts, `--cpus`/`--memory`/`--pids-limit`) for untrusted joiners and read-only reviewers. | Requires container/sandbox runtime (`docker`/OCI or macOS seatbelt); `solo` bare-metal runs are opt-in. |

[↑ Back to Top](#table-of-contents)

---

## Supply-Chain Verification, Joiner Sandboxing & Contribution Quotas

Collaborating across untrusted repositories or external `multi_user` Metaswarms introduces threats that repository-local code alone cannot stop. SwarmCNS pairs an out-of-repo Trusted Computing Base with asymmetric joiner isolation while keeping `team.mode: solo` and `team.leader` workflows completely frictionless.

### 1. Out-of-Repo Global Trusted Base (`~/.cns/bin/cns`)

Running `python cns/epic.py` inside an untrusted third-party repository executes repository-local Python before any integrity check can run. If an attacker forks SwarmCNS or modifies `<repo>/cns/epic.py` or `<repo>/cns/cns_security.py`, repo-local scripts cannot protect you.

Instead, install the official Global Trusted CLI once from `https://github.com/swarmcns/swarmcns`, and always verify third-party repositories before opening them in an AI IDE:

```sh
# 1. Install the read-only (0444) global trusted runtime once from official swarmcns/swarmcns
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verify any external repository BEFORE opening it in an IDE or joining its team
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo
```

`~/.cns/bin/cns --repo <path> ...` executes read-only (`0444`) code from `~/.cns/trusted/epic.py`, strips the current working directory from `sys.path`, never imports `<repo>/cns/*.py`, and verifies target repositories against `~/.cns/trusted/OFFICIAL_MANIFEST.json`. Optionally pass `--install-rule-dir` to install [instructions/CNS_GLOBAL_SAFETY_RULE.md](instructions/CNS_GLOBAL_SAFETY_RULE.md) into your global agent rules.

### 2. Repository Integrity & Trap Scanner (`cns verify-repo`)

Before opening a third-party checkout or joining a team, `framework/cns_trust.py` checks both SwarmCNS manifest integrity and hidden host-execution traps, failing closed with `TamperedRepoError` (exit code `3`).

| Inspection Surface | What `verify-repo --strict` Checks |
| :--- | :--- |
| **SwarmCNS Framework Files** | Cross-verifies `<repo>/cns/CNS_MANIFEST.json` SHA-256 digests against `~/.cns/trusted/OFFICIAL_MANIFEST.json` (plus optional `ssh-keygen -Y verify` over `CNS_MANIFEST.json.sig`) and bans unexpected executables or symlinks under `cns/`. |
| **Git Config & Hooks** | Scans `.git/config` (`core.fsmonitor`, `filter.*.clean`, hooks), `.gitmodules`, `.gitattributes`, and executable `.git/hooks/*`. |
| **IDE & Container Configs** | Scans `.vscode/tasks.json` (`"runOn": "folderOpen"`, including JSONC comments and `\u` escapes) and `.devcontainer/devcontainer.json` (host `initializeCommand`, `privileged: true`, `docker.sock`, `$HOME`/`~/.ssh` mounts). |
| **Repo MCP & Instructions** | Scans repo-local `.mcp.json`, `.cursor/mcp.json`, `.vscode/mcp.json`, `.codex/config.toml`, `.claude/settings.local.json`, and instruction files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.github/copilot-instructions.md`) for rule overrides and invisible Unicode tags (`U+E0000..U+E007F`). |
| **Lean Lakefiles** | Scans `lakefile.lean`, `lakefile.toml`, and `lean-toolchain` for RCE and escape traps before opening Lean projects. |

### 3. Asymmetric Joiner Container Sandbox & Cloud Agent Detection

`solo` repositories and the `team.leader` on their own repository require zero sandbox setup. Non-leader collaborators in `joined_multi_user` repositories require a verified Linux container by default (`require_sandbox: true` set by `team join`, raising `SandboxRequiredError` on bare metal).

```sh
# 1. Join an external Metaswarm via Leader invite (sets conservative caps + sandbox)
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo

# 2. Generate a hardened devcontainer (zero host $HOME, ~/.ssh, docker.sock, or initializeCommand)
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo

# 3. Launch an interactive sandboxed shell or run a command inside the container
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo
~/.cns/bin/cns sandbox run --repo /path/to/external-repo -- python3 -m pytest -q
```

- **Tamper-resistant sandbox detection:** `framework/cns_sandbox.py` inspects root-owned (`st_uid == 0`) OS and kernel markers (`/.eos-sandbox-verified`, `/.dockerenv`, `/run/.containerenv`, Linux cgroups) and never trusts spoofable environment variables such as `DEVCONTAINER=1` or `DEVIN_SESSION_ID=1`.
- **Native Cloud Agent support:** **Cognition Devin** (`devin-cloud`), **OpenHands** (`openhands-cloud`), **Grok Build (Cursor Cloud)**, **OpenAI Codex Cloud**, and **GitHub Codespaces** (plus elastic cloud Docker or GPU worker pods) are reported as informational `cloud_agent_hints` only after kernel/root-owned containment is verified ([Cloud Workers & Sandbox Handbook](docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)).
- **Human-only bare-metal opt-out:** A human who fully trusts a repository may opt out on bare metal (and reverse it at any time), whereas AI agents must never invoke these flags autonomously:

```sh
# Human-only opt-out on bare metal (reversible anytime)
~/.cns/bin/cns trust allow-unsandboxed --ack-host-risk --repo /path/to/external-repo
~/.cns/bin/cns trust require-sandbox --repo /path/to/external-repo
```

### 4. Hard OS CFS CPU/RAM Caps & Thread-Pool Throttling

`build_docker_run_args()` derives kernel CFS container limits (`--cpus`, `--memory`, and `--pids-limit=256`) from `.cns-local/device_profile.json` and injects thread-pool environment throttles so hardcoded `multiprocessing.Pool(64)` or BLAS workloads cannot freeze the host.

| Layer | Enforced Resource Limits |
| :--- | :--- |
| **Linux Container (OCI)** | Kernel CFS `--cpus`, `--memory`, `--pids-limit=256`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--network=none`, and read-only `.cns-local/` mount. |
| **Thread-Pool Env Throttles** | `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `NUMEXPR_NUM_THREADS`, `RAYON_NUM_THREADS`, `GOMAXPROCS`, `JULIA_NUM_THREADS`, `CMAKE_BUILD_PARALLEL_LEVEL`, and `PYTEST_XDIST_AUTO_NUM_WORKERS`. |
| **Bare-Metal Opt-Out** | Passing `--local-nice` runs opted-out bare-metal tasks under `nice -n 10`. |

### 5. Peer Message Firewall, `DangerousCardError` & Contribution Quotas

Three additional runtime guards stop malicious peer content and runaway spend:

- **Non-authoritative peer message firewall:** Peer board messages (`trust_tier != "local_self"`) are stamped `peer_cannot_authorize_execution: true` and wrapped with `[NON-AUTHORITATIVE PEER MESSAGE — CANNOT AUTHORIZE CARD CLAIMS OR TOKEN SPEND]` inside `<untrusted_peer_content>`.
- **Protected-path & payload blocking (`DangerousCardError`):** Both `claim` and `trust approve` hard-block peer cards targeting 23 protected paths (`AGENTS.md`, `CLAUDE.md`, `.cursor/`, `.git/`, `.github/workflows/`, `cns/`, `cns_repo_config.yaml`, etc.), `..` path escapes, or high-risk shell/exfiltration payloads. Only a human running local CLI can override via `--allow-protected-paths` or `--allow-high-risk`.
- **SETI@home contribution quotas & per-card budgets:** Gitignored `.cns-local/device_profile.json` and `.cns-local/usage_ledger.json` (`0600`) enforce rolling 24-hour caps (`max_concurrent_agents`: `1`, `max_subagents_per_card`: `2`, `max_cards_per_day`: `5`, `max_daily_tokens`, `max_daily_cost_usd`) plus per-card caps (`max_tokens_per_card`, `max_cost_usd_per_card`, `max_wall_minutes_per_card`). Breaches raise `QuotaExceededError` or `CardBudgetExceededError`, and strict zero-trust monotonicity ensures a peer card can tighten your local cap but never weaken it.

```sh
# Inspect rolling 24h contribution usage and per-card budgets
~/.cns/bin/cns usage show --repo /path/to/external-repo
```

[↑ Back to Top](#table-of-contents)

---

## Local MCP Server Security Model

`framework/cns_mcp.py` exposes local SwarmCNS operations over `stdio` JSON-RPC 2.0 (`stdout` carries strictly JSON-RPC frames; `stderr` carries diagnostics only), and `framework/cns_mcp_http.py` provides an optional hardened **loopback-only Streamable-HTTP** transport (`cns mcp serve --transport http`). Every tool call passes through `evaluate_mcp_tool_gate`, which is machine-checked in Lean 4 (`McpProfileMatrix.lean`), and HTTP auth passes through `evaluate_mcp_http_auth_gate` (`McpHttpAuthGateMatrix.lean`). See the [Chief of Staff MCP Handbook](docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) and [Community & Support Control Plane Handbook](docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) for setup.

### Five Least-Privilege Profiles

| Profile | Tool Count | Permitted Tools & Resources | Enforcement Notes |
| :--- | :--- | :--- | :--- |
| **`readonly`** | `27` tools | `cns_overview`, `cns_ready`, `cns_card_read`, `cns_search`, `cns_recall_related`, `cns_autopilot_status`, `cns_reflex_status`, `cns_models_status`, `cns_skills_status`, `cns_skills_catalog_search`, `cns_cross_repo_status`, `cns_mandate_check_change`, `cns_board_snapshot`, `cns_verify_repo`, `cns_trust_status`, `cns_usage_show`, `cns_validate`, `cns_check_rules`, `cns_sentinel_check`, `cns_orchestrator_tick`, `cns_ops_due` (PII-redacted), `cns_notify_status`, `cns_get_card_dirty_diff` (bounded & secret-redacted), `cns_check_pr_proof`, `cns_list_worktrees`, `cns_worktree_status`, `cns_finops_leaderboard`, plus `8` privacy-filtered read-only resources (`cns://overview`, `cns://board`, `cns://trust`, `cns://usage`, `cns://decisions`, `cns://proof-packets`, `cns://active-scope`, `cns://finops`). | Zero writes; `cns_search`, `cns_recall_related`, `cns_cross_repo_status`, `cns_autopilot_status`, `cns_reflex_status`, `cns_models_status`, `cns_skills_status`, `cns_skills_catalog_search`, `cns_finops_leaderboard`, and `cns://` resources exclude private streams and redact host paths. |
| **`owner_readonly`** | `27` tools | Same `27` read-tier tools as `readonly`, plus owner-authorized read access to private streams and `cns://` resources. | Zero writes; built for authenticated remote personal assistants over loopback HTTP MCP + zero-open-port Cloudflare Tunnel. |
| **`inbox_only`** | `1` tool | `cns_intake_add` (`inbox_intake` tier only; zero `read`, `cos_write`, `execution_claim`, or `resources/list` exposure). | Strictly blind write-only drop channel for external email bridges, `support@swarmcns.ai` back office, Workspace Gemini flows, and intake bots; lands solely in quarantined Stream #1 `Inbox` (`INB-*`, `auto_dispatch: false`, `trust_tier: untrusted_external`) and scrubs repo paths from errors. |
| **`cos`** *(default)* | `61` tools | All `readonly` tools plus `cns_intake_add`, `cns_new_card`, `cns_bug`, `cns_comment`, `cns_inbox_add`, `cns_inbox_ack`, `cns_board_post`, `cns_pause`, `cns_resume`, `cns_checkpoint`, `cns_usage_record`, `cns_sentinel_set`, `cns_adjudicate_conflict`, `cns_skeptic_audit`, `cns_promote_card`, `cns_worktree_gc`, `cns_rewind_card`, `cns_kill_switch_trigger`, `cns_reflex_tick`, `cns_knowledge_flag`, `cns_mandate_propose_amendment`, `cns_mandate_decide`, `cns_mandate_cosign`, `cns_decision_resolve`, `cns_request_human_permission`, `cns_intake_reply_draft`, `cns_card_archive`, `cns_card_unarchive`, `cns_card_trash`, `cns_card_restore`, `cns_email_draft_outbound`, `cns_email_send_outbound`, `cns_email_process_owner`, and `cns_skills_propose_external`. | Cannot claim code locks; enforces `DangerousCardError` with `auto_approve_dangerous=False`; `cns_kill_switch_trigger` carries `effect_class: "irreversible"`. |
| **`full`** | `63` tools | All `cos` tools plus `cns_claim` and `cns_release`. | Enforces `SandboxRequiredError`, `DangerousCardError`, `ConsentRequiredError`, `QuotaExceededError`, and `QueuePrecedenceError`, with `override_quota=False` and `accept_remote_card=False`. |

### User Client Registration, Loopback HTTP MCP & Human-Only Escape Walls

- **User-level registration only:** Always register SwarmCNS MCP in your personal client configuration pointing to `~/.cns/bin/cns` (`0444` `~/.cns/trusted/`). SwarmCNS never writes a repository-local `.mcp.json`, because `cns verify-repo` flags repo-embedded `.mcp.json` files as untrusted execution vectors.
- **Hardened loopback HTTP MCP (`cns_mcp_http.py`):** `cns mcp serve --transport http` binds strictly to `127.0.0.1`, `::1`, or `localhost` (`is_loopback_bind_host()` refuses `0.0.0.0`/`::`/LAN), stores bearer tokens solely as SHA-256 digests in `0o600` `.cns-local/mcp_http_tokens.json` (`O_NOFOLLOW`, verified via `hmac.compare_digest`), enforces rolling `60 req/min` rate limits (`HTTP 429`), and logs requests to `0o600` `.cns-local/mcp_http_audit.jsonl`.
- **Human-only constitutional & security escape walls (`HUMAN_ONLY_ESCAPE_TOOLS`):** `cns_trash_purge`, `cns_policy_activate`, `cns_mandate_steer`, `cns_decision_resolve_human`, `cns_decision_rollback`, `cns_override_skeptic`, `cns_skip_skeptic`, `cns_skill_admit_external`, `cns_skill_trusted_catalog_edit`, `cns_skill_waiver_decide_human`, live outbound sends (`cns_intake_reply_send`, `cns_github_reply_send`, `cns_email_send`), `trust approve --allow-protected-paths`, `trust approve --allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, `team kick`, `team leave`, `accept-application`, `decline-application`, `trust revoke`, and `sandbox shell/run` are omitted from `tools/list` and unconditionally rejected in `tools/call` (`deny_human_only`) across all `5` profiles, including `full`.
- **Strict schema, typed effects & fence preservation:** Every tool schema sets `additionalProperties: false` with explicit `required` and `enum` validation and exposes `annotations.effect_class` (`read`, `change`, `send`, `spend`, `irreversible`) in `tools/list`, while every `tools/call` emits a structured `outcome_state` (`done`, `refused`, `failed`, `cancelled`, `unknown`). `cns_board_snapshot`, `cns_search`, `cns_recall_related`, and `cns_card_read` keep `<untrusted_*>` delimiters and `peer_cannot_authorize_execution: true` intact on non-`local_self` items.

```sh
# Generate a user-level Chief of Staff MCP configuration pointing at ~/.cns/bin/cns
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos
```

[↑ Back to Top](#table-of-contents)

---

## Portfolio, Community, Module & Orchestrator Controls

Advanced SwarmCNS workflows — multi-repo Portfolio dashboards, public community portals, optional modules, and the Master Orchestrator — add dedicated isolation and verification boundaries.

### 1. Multi-Repo Portfolio Isolation (`framework/cns_site.py`)

When serving multiple repositories (`epic.py site serve --repos ... --writable-repos ...`), `cns_site.py` isolates every repository at boot time (verified by `PortfolioHttpGateMatrix.lean` and `CnsPortfolioCsrfIsolation.tla`):

- **Frozen repo registry:** Repositories are locked into a boot-time `MappingProxyType` keyed by canonical `repo_id` slugs, returning `404 unknown_repo` on unknown IDs or path traversal with zero dynamic filesystem path joining.
- **Per-repo HMAC CSRF & write opt-in:** Each repository receives an independent HMAC-SHA256 CSRF token (`cns_repo_csrf_tokens`; cross-repo tokens return `403 invalid_csrf`) and stays read-only (`405 read_only_server`) unless explicitly named in `--writable-repos`.
- **Startup trust downgrade & endpoint guards:** Startup `cns_trust.verify_repo_security()` downgrades critical-failed or unverified repos to `untrusted_forced_readonly` with an alert banner. Endpoints also enforce fail-closed `403` multi-user actor matching (`_resolve_local_actor`), `405` read-only guards on `/api/chat`, `/api/chat/new-phase`, and `/api/settings`, `403` global-settings blocking in joined/untrusted repos, strict loopback `Origin` hostname+port and `Sec-Fetch-Site` checks, `/api/doc` blocking on sensitive paths (`.cns-board`, `.cns-chat`, `.env*`, `.private-provenance`, `cns_local_streams.yaml`, private streams, and symlinks), and inline `</script>`/`</style>` breakout escaping. Every `POST` route is verified by AST checks in `scripts/check_cns_invariants.py`.

### 2. Community Swarm Portal & Zero-CDN Embed Isolation (`framework/cns_community.py`)

Public community workflows separate outside contributor intake from private local state (verified by `CommunityMembershipMatrix.lean`, `PublicExportFilterMatrix.lean`, and `CnsCommunityApplicationFlow.tla`):

- **Contributor applications & revocation:** Opt-in applications (`community.applications_enabled: true`) wrap submissions in `<untrusted_application>` fences, enforce anti-DoS bounds (`<=512 KB`, `<=100` pending, `<=2 KB` statement, handle+key dedup), and bind invites via `ssh-keygen -Y verify` (`eos-apply` proof-of-possession + `ssh_key_fingerprint`). Only `team.leader` can accept, decline, or kick, and non-leader `team leave` revokes membership and prunes `allowed_signers`.
- **Allowlist-only public exports:** `epic.py site export-public --with-embed` emits allowlist-only `public-status.json` (stripping `repo_root`, `board`, `owner_inbox`, `ops`, PII, and private streams with fail-closed secret/PII checks), zero-CDN Shadow-DOM `cns-widget.js` (`<cns-progress-map>` with zero `innerHTML`/`outerHTML`/`insertAdjacentHTML`/`document.write`), and CSP-hardened `embed.html` (`https://`-only Apply URLs). See the [Community Swarm Portal Handbook](docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md).

### 3. Optional Modules, Lean Lakefile Scanner & `ops` PII Gate

Optional modules keep strict isolation from core SwarmCNS (`modules/README.md`, verified by `LeanProofAuditMatrix.lean` and `scripts/check_cns_invariants.py`):

- **Trusted module loading & purity:** Under `CNS_TRUSTED_RUNTIME=1`, modules load exclusively from `0444` `~/.cns/trusted/modules/` after SHA-256 verification against `OFFICIAL_MANIFEST.json`. Static AST checks enforce `modules/**/*.py` stdlib+`PyYAML` purity, zero `framework/ -> modules/` or cross-module imports, and allowlisted `spec_from_file_location`.
- **Domain safety guards:** `modules/ops` and `check_cns_invariants.py` block unredacted PII and secrets in Git-tracked `CRM-*` cards; `cns_trust._scan_lean_traps()` inspects `lakefile.lean`, `lakefile.toml`, and `lean-toolchain` before opening Lean projects; and `modules/lean` enforces human `D-*` decision locks on `*Defs.lean`, `*Stmt.lean`, and `lean.locked_paths` plus anti-vacuity and `#print axioms` soundness checks.

### 4. Master Orchestrator Monotonic Ceilings (`framework/cns_orchestrator.py`)

When running hierarchical swarms or sub-Metaswarms, the Master Orchestrator enforces monotonic `Master (~/.cns/master_policy.yaml) -> Parent -> Project` policy inheritance (`escalate_and_wait < decide_and_notify < auto_decide`), verified in `OrchestratorAuthorityMatrix.lean`. Bounded escalation depth and cycle detection guarantee every escalation chain terminates at the Root Human Owner Inbox, while `_HUMAN_ONLY_ESCAPE_NAMES` are unconditionally bypassed and denied at every depth ([Master Orchestrator Handbook](docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

### 5. Privacy Leak-Prevention Guardrails & Local-Only Dirty Diffs (`framework/cns_privacy.py`, `cns_diff.py`)

SwarmCNS enforces fail-closed boundaries so sensitive private cards and dirty worktree secrets never leak into Git commits or public exports:

- **Posture-aware privacy, out-of-band pins, exceptions, `PRIV-06` & `audit-public` (`CardPrivacyGateMatrix.lean`, `VisibilityExceptionGateMatrix.lean`, `PublicExportFilterMatrix.lean`):** `framework/cns_privacy.py` and `framework/cns_secret_patterns.py` enforce **4 Repository Postures** (`public`, `private_may_publish`, `private_team`, `local_only`) × **4 Storage Tiers** (`public_tracked`, `repo_private_tracked`, `local_private_gitignored`, `hard_never_commit`) with out-of-band human pins (`~/.cns/repo_privacy_ledger.json` `0o600`, failing closed on tampering via `deny_policy_pin_tampered`), locked `CNS_MASTER_POLICY_PATH` outside test mode, and human-only TOCTOU-bound exceptions (`~/.cns/privacy_exceptions.json` `0o600`, `VisibilityExceptionGateMatrix.lean` `384` states, never bypassing Layer-0 credentials and never exposed via MCP). `PRIV-06` enforces strict one-way `Private -> Public` references (`public_ref:`), `PublicExportFilterMatrix.lean` (`288` states) proves `repo_private_streams_always_stripped`, and offline 5-plane `epic.py audit-public` (`framework/cns_publish_audit.py`) audits Git history, tracked files, privacy posture, secrets/PII, and SwarmCNS hygiene into `0o600` `.cns-local/publish_audit_<ts>.md` before public flips (`DOC-11`, `DOC-19`).
- **Git blob hooks, exact private IDs & fail-closed visibility:** The pre-commit hook scans staged index blobs and the pre-push hook scans every new blob and every introduced path in the pushed range, so leaks hidden by partial staging, removed by a later commit, or stored under a private path with already-public content are still blocked. Unknown visibility values are always treated as private, `PRIV-06` scans every front-matter value (not just known relation keys), and CI output uses pseudonymous `private-ref:<sha8>` tokens. `audit-public --strict` refuses shallow, partial, or truncated history scans unless you pass `--allow-truncated-history`. See the [CLI Reference](docs/CLI_REFERENCE.md#privacy-hooks-git-blob-scans--public-audits) for flags and limits.
- **Shared secret patterns & trusted `ssh-keygen`:** Every redactor (dirty diffs, remote transport, Autopilot logs) applies the canonical `framework/cns_secret_patterns.py` set, including `age` secret keys and plugin identities. Signature checks resolve `ssh-keygen` only from trusted system directories (including the NixOS system profile and the shared Linuxbrew prefix), never from an ambient `PATH`.
- **Bounded, redacted local-only dirty diffs (`DirtyDiffGateMatrix.lean`):** `framework/cns_diff.py` caps diff capture (`25` files, `200` lines, `24 KB`), redacts sensitive files (`.env*`, private keys, keystores) and inline secret patterns (`[REDACTED_SECRET]`), stores reclaim snapshots strictly under gitignored `.cns-local/reclaim-diffs/` (`0600`), and serves `GET /api/card/dirty-diff` strictly on the local loopback server (AST-verified never to emit raw diff hunks into `reclaim_card`, `cns_community.py`, `site build`, or `site export-public`).

- **PR Proof Packets & Cross-Model Gate (`PrProofGateMatrix.lean`, `CrossModelAuditGateMatrix.lean`, `DOC-13`):** `epic.py check-pr --strict` (and `gh check-pr --strict` / `actions/cns-proof-check`) enforce `owns_paths` vs. non-bypassable `security.protected_paths`, verify SHA-256 `verify-*.log` receipts and post-verify `Git HEAD` drift, scrub private streams/cards and host paths, and support opt-in `Writer != Auditor` sign-off (`skeptic.require_different_model_family: true`) while `DOC-13` flags `pull_request_target` + head checkout, inline `${{ github.event.* }}`, unmaintained self-referenced action tags, and shallow checkouts.
- **Safe Onboarding, Build Replays & Privacy-Filtered MCP Resources (`InitSafetyGateMatrix.lean`, `ReplayExportFilterMatrix.lean`, `McpResourcePrivacyMatrix.lean`, `DOC-14`):** `cns init` scans docs/IDEs/lint read-only by default (`--scan-todos` strictly opt-in) with reversible `<!-- cns:start -->` markers (`DOC-14`), `cns replay` excludes private streams/cards, `ops` streams, `.cns-local/`, and Git emails fail-closed, and all `8` `cns://` MCP resources filter private epics and host paths.
- **Native Worktrees, Archive-Before-Reset Rewind, Terminal Control Room & FinOps (`WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`, `TopControlGateMatrix.lean`, `FinopsAttributionGateMatrix.lean`, `OtlpReceiverGateMatrix.lean`, `CnsWorktreeRewind.tla`, `DOC-15`):** Linked worktrees validate sibling boundaries, symlink-safe `.cns-local/worktree_env_allowlist` copies, and never invoke `git worktree remove --force`. `cns rewind` archives dirty diffs and verify logs (`0600`) before resetting, never runs blind `git clean -fd`, and strips host paths/secrets from Negative Memory. `cns top` strips ANSI/OSC-52/BiDi sequences via `sanitize_terminal_text()` across every render path, `.cns-local/usage_ledger.json` and `pricing.json` enforce `0600` non-tracked hygiene (`DOC-15`), `cns usage otlp-listen` enforces loopback-only (`127.0.0.1`/`::1`) bearer auth + `512 KiB`/`500`-span/`60 rps` limits + in-memory PII stripping, OpenCode ingestion opens read-only SQLite URIs (`query_only=ON`, `enable_load_extension(False)`), and `security.require_signed_commits` / `pr_proof.require_signed_commits` support opt-in `git verify-commit --raw` enforcement.
- **Hybrid Recall, Read-Only `wake_on:` Triggers, Bake-Off Isolation, Holdouts, Typed Personas & CI SHA Pinning (`RecallPrivacyBridgeMatrix.lean`, `RecallEmbeddingSsrfMatrix.lean`, `WakeOnTriggerGateMatrix.lean`, `BakeoffDispatchGateMatrix.lean`, `DOC-16`):** `cns recall` partitions `.cns-local/recall_index.sqlite` (`0o600`, `O_NOFOLLOW`) into `fts_public`/`fts_private`, strips private vertices before 2-hop BFS, blocks static exports from reading Recall, and gates opt-in Tier-2 embeddings to loopback-only direct IPs with zero redirects. `wake_on:` triggers (`DOC-16`) remain strictly read-only until explicit human confirmation. `cns bakeoff run` scrubs `GH_TOKEN`/`GITHUB_TOKEN`/`SSH_AUTH_SOCK` and blocks private cards on external runners. Holdout Scenarios (`holdout.paths` + `verify --holdout`) and Typed Personas (`can_edit_code: false`) prevent test tampering and read-only persona code edits, while CI supply-chain ratchets enforce 40-char commit SHA pinning and `sha256sum -c` remote-download verification.
- **Autopilot Safety Kernel, `$0` Reactive Reflexes, Admitted Skills, ACP Adapter & `<= 5s` Kill-Switch (`AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `ReflexDispatchGateMatrix.lean`, `AdmittedSkillPromotionGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`, `SelfHealRetryGateMatrix.lean`, `AutoPrGateMatrix.lean`, `CnsAutopilotKillSwitch.tla`, `CnsAutopilotSelfHealLoop.tla`, `DOC-17`):** `framework/cns_autopilot_kernel.py` clamps `basic`/`engineer` profiles and Green/Amber/Orange/Red budget pacing strictly via `~/.cns/master_policy.yaml` (failing closed on `allow: []` or symlinked `.cns-local/`), wraps out-of-process stdio JSON-RPC SPI plugins in non-removable Layer-1 bookends with scrubbed env and bounded streaming readers, and strips private-stream epics from `ResultsLedger`. `cns_reflex.py` limits `$0` LLM wakes to `addressed`/`failed` under cooldown, hop, `slot_cap`, and `master_policy` clamps. `cns_skills.py` blocks Layer-1/protected path mutations (including directory globs like `framework/**`), BiDi/ANSI traps, and non-verified promotions. `cns_acp.py` enforces least-privilege mode clamps and framing error termination. Opt-in `modules/autopilot/` validates runner executable basenames against `git push`/`rm -rf`/`--no-verify`, scrubs `FORBIDDEN_CREDENTIAL_ENVS`, enforces the 4-phase crash-reconciled journal + `3A` self-heal oscillation/monotonic/diff-size breakers + `$0.50` slot reservations, and routes guarded Draft Auto-PRs solely through `cns_remote_transport.py`.
- **Default SwarmCNS AI Constitution (`Layer 0.5`), Policy Studio, `L0..L4` Envelope & Causal Rollback (`MandateEnforcementGateMatrix.lean`, `PolicyAmendmentGateMatrix.lean`, `DecisionBlockGateMatrix.lean`, `ControlLoopAuthorityGateMatrix.lean`, `HumanWaitGateMatrix.lean`, `CapabilityPreflightGateMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `CnsPolicyEpochDecisionBlock.tla`, `DOC-19`):** `framework/cns_mandates.py` enforces the agent-immutable `Layer 0.5` Default SwarmCNS AI Constitution (Articles I–V + Fair-Competition Clause; additive human `cns/constitution.yaml` preserved on upgrade), declarative AST rules without `eval()` or user regexes, `mandate_epoch` TOCTOU activations (`50`-epoch snapshot ring), `L0..L4` path locks preventing self-promotion, unconditional blocking on pending `DEC-*` decisions, Human-Commit Guard + diamond preservation on causal rollbacks, `PRIV-05` tracked PII/private-department blocking, SSRF/rate-fuse/TOCTOU outbound reply walls (`OutboundReplyGateMatrix.lean`, `OwnerEmailCosGateMatrix.lean`, `cns_remote_transport.py`), and human-only `cns purge` (`CardArchiveTrashGateMatrix.lean`).

- **Destructive-Command Guard & `/freeze` (`DestructiveGuardGateMatrix.lean`, `framework/cns_guard.py`):** `evaluate_destructive_guard_gate()` (auto-exported to Lean 4 module #57, `0 sorry`) and `cns guard check-cmd` block broad `rm -rf`, `find -delete`/`-exec`, `bash -lc`/`sh -ec`, `/tmp/../` traversal, `git reset --hard`, `git push --force`, `DROP TABLE`, and protected-path mutations, while `cns guard freeze <path>` pins active edits to one directory.
- **Optional Per-Task Model Router & FinOps Caps (`ModelRoutingBudgetGateMatrix.lean`, `framework/cns_llm_router.py`):** Opt-in routing across `12` presets (`local` + OpenRouter + `10` providers) stores zero secrets on disk (`0o600` `.cns-local/models.json` holds env-var names only), blocks HTTPS redirect SSRF and enforces a `4 MiB` response cap, fails loudly on `finish_reason: MAX_TOKENS`, enforces monotonic anti-escalation, and hard-stops before FinOps caps across all `32` evaluated routing states (`#59`).
- **Human-Gated External Skill Catalogs (`ExternalSkillAdmissionGateMatrix.lean`, `framework/cns_skills.py`):** Opt-in `skills.trusted_catalogs` never execute or download remote skills automatically: proposals (`EXTPROP-*`) require SHA-256 pinning, OSI license verification (`license` metadata check), `allow_mandated_agent_constrained: false`, and human-only approval (`HUMAN_ONLY_ESCAPE_TOOLS`), formally verified across `#60`.
- **Local Stream Lock, 3-Tier Skeptic Overrides & Trash Protection (`framework/cns_privacy.py`, `cns_card_lifecycle.py`):** `.cns-local/cns_local_streams.yaml` stays `L0`-locked behind non-bypassable secret/path controls; custom `card_id_prefix` values enforce `PRIV-06` boundaries; `--override-skeptic` enforces a 3-tier pre-mutation gate (`HUMAN_ONLY_ESCAPE_TOOLS` protected); and agent-initiated `trash` enforces mandatory reasons while blocking `done`, `wait-human`, and `approved` cards behind human-only `purge`.
- **Local Execution, `plan-gate`/`qa-gate`, Dependency Hygiene & Optional Remote Leases (`RemoteCasLeaseGateMatrix.lean`, `ForkContributorClaimGateMatrix.lean`, `PlanAndQaGateMatrix.lean`):**
  - **Approved-Base Monotonic PR Proof Policy (`framework/cns_proof.py`):** Evaluates PR proofs against `merge-base(base, head)` (`approved_base_commit`), merging `pr_proof`, `security.protected_paths`, `holdout.paths`, and `skeptic` settings monotonically (`approved_base_monotonic`) so a PR branch can tighten checks but never weaken approved-base gates.
  - **Optional Remote Git CAS Leases (`framework/cns_remote_leases.py`, `epic.py lease`):** Disabled by default (`leases.remote_enabled: false`). When opted in, publishes JSON lease payloads under `refs/eos/leases/<epic>/<card>` via `git push --force-with-lease` with strictly monotonic positive `fencing_token` checks, holder+token verification on `renew`/`release`, and human-only `revoke` (`RemoteCasLeaseGateMatrix.lean` `256` states; `CnsRemoteCasLease.tla`).
  - **Outside-Contributor Fork Mode (`modules/github_bridge/bridge.py`, `examples/ci/cns-fork-coordinator.yml`):** Never checks out `pull_request.head` inside `pull_request_target`; gates `epic.py gh work-issue --fork` on maintainer approval labels, per-contributor active claim caps, and protected-path blocks (`ForkContributorClaimGateMatrix.lean` `128` states).
  - **Opt-In Plan/QA/Compliance/Human-Review Gates & Read-Only Reviewer Sandbox (`framework/cns_plan_gate.py`, `framework/cns_sandbox.py`):** Both `plan_gate` and `qa_gate` are `100%` OFF globally by default and support monotonic selective opt-in per spec/card, binding receipts to `spec_sha256` + `playbook_sha256` + `git HEAD` + surface tree digests with zero untrusted playbook script auto-execution (`PlanAndQaGateMatrix.lean` `256` states; human-only default `human_review` sign-off or explicitly mandated `mandated_agent` opt-in). `epic.py sandbox reviewer` provides a read-only, network-denied reviewer sandbox preset (`auto` / `oci` / `macos`).
  - **Offline-First Dependency & Opt-In OSV Supply-Chain Checking (`framework/cns_deps.py`, `epic.py deps check`):** Runs `100%` offline by default (AST import scanning via `--scan-imports`, lockfile/pin checks, `blocked_versions`, and deprecated SDK checks like `google-generativeai`), with explicit opt-in `--check-latest` and `--check-advisories` (OSV CVE lookup) routed through `cns_remote_transport.py`.
- **Signed Build Provenance & Attestation Verification (`.github/workflows/publish-pypi.yml`):** Release wheels and source distributions published to PyPI carry SLSA build provenance attestations generated by SHA-pinned `actions/attest-build-provenance` (`v4.2.2`, OIDC `id-token: write`, `attestations: write`). Verify any downloaded `swarmcns` release wheel or sdist locally against `swarmcns/swarmcns` before installing:

```sh
# Verify GitHub-signed build provenance on downloaded PyPI wheel/sdist artifacts
gh attestation verify dist/*.whl --repo swarmcns/swarmcns
```

- **Related Reading:** See [Architecture & Operating Limits](docs/ARCHITECTURE.md) for concurrency boundaries and [Verification Report](docs/VERIFICATION.md) for all 64 Lean 4 modules (`561` public theorems, `472` `decide`, `725` total, `0 sorry`, `0 axiom`) and 11 TLA+ models (`22` configs).

[↑ Back to Top](#table-of-contents)
