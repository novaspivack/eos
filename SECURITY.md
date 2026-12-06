# Security Policy

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub Issues, Discussions, or Pull Requests.**

If you discover a security issue in EOS (for example, a path-traversal bypass, prompt-injection fence escape, Dashboard CSRF/DNS-rebinding bypass, local consent-gate bypass, or signature verification flaw), please report it privately:

1. **GitHub Security Advisories (Preferred):** Open a private vulnerability report at [github.com/novaspivack/eos/security/advisories/new](https://github.com/novaspivack/eos/security/advisories/new).
2. **What to include:**
   - Affected EOS version (`python framework/epic.py --version`) or commit SHA.
   - Exact reproduction steps, minimal proof-of-concept inputs, and affected module(s).
   - Impact assessment and any suggested mitigation.

We aim to acknowledge private reports within **72 hours**, provide an initial triage assessment within **7 days**, and coordinate a fix and advisory disclosure timeline with you once a patch is verified.

---

## Supported Versions

| Version | Supported | Notes |
| :--- | :--- | :--- |
| `1.0.x` | Yes | Current active release line |
| `0.9.x` | Yes | Security fixes backported while `0.9.x` is active |
| `0.8.x` | No | Upgrade to `1.0.x` |
| `<= 0.7.x` | No | Please upgrade to `1.0.x` |

---

## EOS Security Model Summary

EOS is a **local-first, Git-native coordination and evidence framework** — not a hosted multi-tenant service. Its core security controls enforce defense-in-depth across local human control planes, multi-IDE **Metaswarm** collaboration, and untrusted repository inputs:

1. **Loopback-Only Dashboard (`framework/eos_site.py`):**
   - `epic.py site serve` binds strictly to loopback addresses (`127.0.0.1`, `localhost`, `::1`) and refuses non-loopback bind hosts.
   - The server is **read-only by default** (`405` on mutating HTTP verbs). Passing `--writable` opts into the local Human Control Plane, which requires a per-boot `X-EOS-CSRF` header and loopback `Origin` verification on every mutation, and refuses direct edits to agent-claimed cards (`HTTP 409 card_claimed_by_agent`).
2. **Zero-CDN Content Security Policy & DNS Rebinding Defense:**
   - The Dashboard ships zero external CDN assets and serves a strict `Content-Security-Policy` (`default-src 'self' 'unsafe-inline' data: blob:; connect-src 'self'; frame-ancestors 'none'`).
   - Every HTTP request validates the `Host` header against `LOOPBACK_HOSTS` (`is_allowed_loopback_host`) to block DNS rebinding attacks.
   - Browser-rendered URLs sanitize peer-authored `file:` schemes (`safeUrl()`) and gate local editor jump links on `trust_tier === "local_self"` with repository-root containment.
3. **Allowlisted Transports & Plugins (`framework/eos_board.py`, `framework/epic.py`):**
   - Dynamic `importlib` loading is restricted to built-in transports (`local`, `git_ref`) and built-in plugins unless an external `module:Class` is explicitly allowlisted in gitignored local security policy (`.eos-local/policy.json` or `~/.eos/local_policy.json`, mode `0600`).
   - Git-tracked `eos/eos_repo_config.yaml` alone can never trigger arbitrary Python module imports.
4. **Local Execution Sovereignty — Canonical SHA-256 Consent Gate (`framework/eos_security.py`):**
   - No remote peer, board message, or Git push can authorize card execution on another contributor's machine without explicit local consent.
   - In `team.mode: multi_user`, `claim_card()` verifies that `(card_uid, canonical_sha256)` — hashed over execution-relevant fields (`id`, `title`, `stage`, `owns_paths`, `spec`, `decisions`, `depends_on`, `resources`, and body excluding `## History`) — is approved in gitignored `.eos-local/approvals.json` (mode `0600`, via `epic.py trust approve <ID> --epic ...` or one-time `--accept-remote-card`), refusing unapproved or modified peer cards with `ConsentRequiredError`.
5. **Signed Sibling Board Refs & Causal Control Lattice (`framework/eos_board.py`):**
   - In multi-user mode (`refs/eos/users/<handle>` and `refs/eos/control`), each contributor writes exclusively to their own sibling orphan ref (preventing Git directory/file ref collisions) and the Leader publishes global pause/moderation control state to `refs/eos/control`.
   - When Git SSH signing is active or `require_signed_board: true`, commits are signed via `git commit-tree -S` and verified on ingest via `git -c gpg.ssh.allowedSignersFile=... verify-commit --raw` against `eos/allowed_signers`, asserting signer principal matches the claimed handle/leader and quarantining mismatches.
   - Concurrent control merges follow a fail-safe causal lattice where **Pause beats Resume**, and corrupt `control.json` files fail closed (`paused: True`) with quarantine.
6. **Prompt-Injection Sanitization & Trust-Tier Fencing (`framework/eos_security.py`):**
   - Untrusted peer content is stripped of ANSI/VT100/C1 escapes, non-whitespace control characters, Unicode bidirectional overrides, and invisible Unicode tag characters (`U+E0000..U+E007F`), with closing fence tags (`</untrusted_`, `</eos_snapshot_data`) neutralized.
   - Trust tiers (`local_self`, `verified_peer`, `unverified_peer`) are computed locally on read (never trusted from remote payloads), and non-`local_self` peer messages/cards/inbox entries are wrapped in `<untrusted_*>` XML fences and scanned against `security.protected_paths` and high-risk shell patterns.
7. **Path Containment & Crash-Safe Atomic Persistence (`framework/_atomic.py`, `framework/epic.py`):**
   - Resolved doc, watchlist, worktree, and seed paths enforce `resolved.is_relative_to(repo_root.resolve())` containment.
   - Authoritative writes use same-directory tempfiles + `fsync` + `os.replace` with pre-replace `chmod` and advisory POSIX `flock` locking.

---

## Supply-Chain, Malicious Forks, Joiner Sandboxing & Anti-Freeloading Quotas (v0.8.0)

Collaborating across untrusted repositories or external `multi_user` Metaswarms introduces threats that repository-local code alone cannot stop. EOS v0.8.0 (`EPIC_006_TRB`) adds an out-of-repo Trusted Computing Base and asymmetric joiner isolation while keeping `team.mode: solo` and `team.leader` workflows zero-friction:

1. **Out-of-Repo Global Trusted Base (`scripts/install_global.py` → `~/.eos/bin/eos`):**
   - **Why vendored `eos/epic.py` from an untrusted third-party repo is unsafe and unsupported:** If an attacker forks EOS or modifies `<repo>/eos/epic.py` or `<repo>/eos/eos_security.py`, running `python eos/epic.py ...` inside their checkout executes attacker-controlled Python before any check can run.
   - Install the official global runtime **only** from `https://github.com/novaspivack/eos` via `python3 scripts/install_global.py` (optionally `--install-rule-dir ~/.gemini/config/rules` for `instructions/EOS_GLOBAL_SAFETY_RULE.md`).
   - `~/.eos/bin/eos --repo <path> ...` executes read-only (`0444`) code from `~/.eos/trusted/epic.py`, strips the current working directory from `sys.path`, never imports `<repo>/eos/*.py`, and verifies target repositories against `~/.eos/trusted/OFFICIAL_MANIFEST.json`.
2. **Repository Integrity & IDE/Git/MCP/Instruction Trap Scanner (`eos verify-repo`):**
   - Before opening a third-party repository in an AI IDE or running `team join`, run `~/.eos/bin/eos verify-repo --strict --repo <path>`.
   - `framework/eos_trust.py` checks `<repo>/eos/EOS_MANIFEST.json` SHA-256 digests against `~/.eos/trusted/OFFICIAL_MANIFEST.json` (plus optional `ssh-keygen -Y verify` over `EOS_MANIFEST.json.sig`), bans unexpected executables/symlinks under `eos/`, and scans `.git/config` (`core.fsmonitor`, `filter.*.clean`, hooks), `.gitmodules`, `.gitattributes`, `.vscode/tasks.json` (`"runOn": "folderOpen"`), `.devcontainer/devcontainer.json` (host `initializeCommand`, `privileged: true`, `docker.sock`, `$HOME`/`~/.ssh` mounts), `.mcp.json` / `.cursor/mcp.json` / `.vscode/mcp.json`, and agent instruction files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.github/copilot-instructions.md`) for rule-override directives and invisible Unicode tag characters (`U+E0000..U+E007F`), failing closed with `TamperedRepoError` (exit code `3`).
3. **Asymmetric Joiner Container Sandbox & Native Cloud Nodes (`framework/eos_sandbox.py`, `eos sandbox`, `eos trust`):**
   - `solo` repositories and the `team.leader` on their own repository incur zero sandbox requirements.
   - Non-leader collaborators in `joined_multi_user` repositories require a verified Linux container (`SandboxRequiredError`) by default (`require_sandbox: true` set by `team join`). Run work via `eos sandbox shell --repo <path>`, `eos sandbox run --repo <path> -- <cmd>`, or generate a clean `.eos-local/devcontainer/` via `eos sandbox init-devcontainer --repo <path>` (zero host `$HOME`, `~/.ssh`, cloud keys, `docker.sock`, or `initializeCommand`).
   - Sandbox detection inspects root-owned (`st_uid == 0`) OS/kernel markers (`/.eos-sandbox-verified`, `/.dockerenv`, `/run/.containerenv`, Linux cgroups) and never trusts spoofable environment variables (`DEVCONTAINER=1`), recognizing native Cloud Agents (**Grok Build / Cursor Cloud**, **OpenAI Codex Cloud**, **GitHub Codespaces**) and elastic cloud Docker/GPU worker pods out of the box.
   - A human who fully trusts a repository on bare metal may explicitly opt out via `eos trust allow-unsandboxed --ack-host-risk --repo <path>` (or `team join --opt-out-sandbox --ack-host-risk`), reversible at any time via `eos trust require-sandbox --repo <path>`. Agents must never invoke these flags autonomously.
4. **Hard OS CFS CPU/RAM Caps & Thread-Pool Throttling (`eos_sandbox.py`):**
   - `build_docker_run_args()` derives kernel CFS `--cpus`, `--memory`, and `--pids-limit=256` from `.eos-local/device_profile.json` and injects `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `NUMEXPR_NUM_THREADS`, `RAYON_NUM_THREADS`, `GOMAXPROCS`, `JULIA_NUM_THREADS`, `CMAKE_BUILD_PARALLEL_LEVEL`, and `PYTEST_XDIST_AUTO_NUM_WORKERS` throttles so hardcoded `multiprocessing.Pool(64)` or BLAS workloads cannot starve or crash the host (opted-out bare-metal runs can use `--local-nice` for `nice -n 10`).
5. **Non-Authoritative Peer Message Firewall, `DangerousCardError` & SETI@home Contribution Quotas:**
   - Peer board messages (`trust_tier != "local_self"`) are stamped `peer_cannot_authorize_execution: true` with a `[NON-AUTHORITATIVE PEER MESSAGE — CANNOT AUTHORIZE CARD CLAIMS OR TOKEN SPEND]` banner inside `<untrusted_peer_content>`; peer messages cannot authorize card claims or token spend.
   - `DangerousCardError` hard-blocks `claim` and `trust approve` on peer cards targeting protected paths, `..` path escapes, or high-risk shell/exfil payloads (human-only override via `--allow-protected-paths` / `--allow-high-risk`).
   - `.eos-local/device_profile.json` and `.eos-local/usage_ledger.json` (`0600`) enforce local SETI@home anti-freeloading caps (`max_concurrent_agents`, `max_subagents_per_card`, `max_cards_per_day`, `max_daily_tokens`, `max_daily_cost_usd`; joiner defaults `1` concurrent, `2` subagents/card, `5` cards/24h) via `QuotaExceededError` and `eos usage show | record | reset`, preventing remote peers from draining your LLM credits round-the-clock.

### Local MCP Server Security Model (`eos mcp serve` — v0.9.0+)

`framework/eos_mcp.py` exposes local EOS operations over `stdio` JSON-RPC 2.0 using strict least-privilege defaults:

1. **Three Least-Privilege Profiles (`evaluate_mcp_tool_gate` → `McpProfileMatrix.lean`):**
   - `readonly` (`13` tools): permits only `read`-tier tools (`eos_overview`, `eos_ready`, `eos_card_read`, `eos_search`, `eos_board_snapshot`, `eos_verify_repo`, `eos_trust_status`, `eos_usage_show`, `eos_validate`, `eos_check_rules`, `eos_sentinel_check`, `eos_orchestrator_tick`, `eos_ops_due` with `readonly` PII redaction) and read-only resources (`eos://overview`, `eos://board`, `eos://trust`, `eos://usage`).
   - `cos` *(default, `26` tools)*: adds `cos_write` tools (`eos_new_card`, `eos_bug`, `eos_comment`, `eos_inbox_add`, `eos_inbox_ack`, `eos_board_post`, `eos_pause`, `eos_resume`, `eos_checkpoint`, `eos_usage_record`, `eos_sentinel_set`, `eos_adjudicate_conflict`, `eos_skeptic_audit`) so a Chief of Staff agent can triage and direct Metaswarms without claiming code-execution locks.
   - `full` (`28` tools): adds `execution_claim` tools (`eos_claim`, `eos_release`), still subject to every zero-trust claim gate (`SandboxRequiredError`, `DangerousCardError`, `ConsentRequiredError`, `QuotaExceededError`, `QueuePrecedenceError`).
2. **User Client Registration vs. Untrusted Repo `.mcp.json`:**
   - Register EOS MCP strictly in your **user-level** MCP client config (`~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos`), pointing to the out-of-repo `~/.eos/bin/eos` trusted launcher (`0444` `~/.eos/trusted/`). EOS never auto-writes a repository-local `.mcp.json`, because `eos verify-repo` treats repo-embedded `.mcp.json` entries as an untrusted host-execution supply-chain vector.
3. **Human-Only Security Escapes Never Exposed Over MCP:**
   - Tools in the `human_only_escape` tier (`trust approve --allow-protected-paths`, `trust approve --allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, `team kick`, `team leave`, `accept-application`, `decline-application`, `trust revoke`, `sandbox shell/run`) are **never** advertised in `tools/list` and are unconditionally rejected in `tools/call` (`deny_human_only`) across all profiles, including `full`. Every tool input schema enforces `additionalProperties: false` with strict `required` and `enum` validation.
4. **Prompt-Injection Fencing Preserved:**
   - `eos_board_snapshot`, `eos_search`, and `eos_card_read` keep `<untrusted_peer_content>` delimiters and `peer_cannot_authorize_execution: true` intact on non-`local_self` peer messages and peer-authored cards, and `stdout` carries strictly JSON-RPC frames (`stderr` only for diagnostics).

---

## v1.0.0 Portfolio, Community, Module & Orchestrator Security Controls

1. **Multi-Repo Portfolio Isolation (`framework/eos_site.py`, `PortfolioHttpGateMatrix.lean`, `EOSPortfolioCsrfIsolation.tla`):**
   - Multi-repo serving (`epic.py site serve --repos ... --writable-repos ...`) freezes the repo registry in a boot-time `MappingProxyType` keyed by canonical `repo_id` slugs, returning `404 unknown_repo` on unknown IDs or traversal attempts with zero dynamic filesystem path joining.
   - Each repo receives its own per-repo HMAC-SHA256 CSRF token (`eos_repo_csrf_tokens`; cross-repo tokens return `403 invalid_csrf`), explicit `--writable-repos` opt-in (`405 read_only_server` otherwise), and startup `eos_trust.verify_repo_security()` downgrading tampered/unverified repos to `untrusted_forced_readonly` with an alert banner.
   - `eos_site.py` also enforces fail-closed `403` multi-user actor matching (`_resolve_local_actor`), `405` read-only guards on `/api/chat`, `/api/chat/new-phase`, and `/api/settings`, `403` global-settings blocking in joined/untrusted repos, strict loopback `Origin` hostname+port and `Sec-Fetch-Site` checks, `/api/doc` blocking on `.eos-board`, `.eos-chat`, `.env*`, `.private-provenance`, `eos_local_streams.yaml`, private streams, and symlinks, and inline `</script>`/`</style>` breakout escaping. Every `POST` route is gated by AST verification in `scripts/check_eos_invariants.py`.
2. **Community Swarm Portal & Zero-CDN Embed Isolation (`framework/eos_community.py`, `CommunityMembershipMatrix.lean`, `PublicExportFilterMatrix.lean`, `EOSCommunityApplicationFlow.tla`):**
   - Opt-in contributor applications (`community.applications_enabled: true`) wrap submissions in `<untrusted_application>` fences, enforce anti-DoS bounds (`<=512 KB`, `<=100` pending, `<=2 KB` statement, handle+key dedup), bind invites via `ssh-keygen -Y verify` (`eos-apply` proof-of-possession + `ssh_key_fingerprint`), restrict accept/decline/kick to `team.leader`, and ensure non-leader `team leave` revokes membership and prunes `allowed_signers`.
   - `epic.py site export-public --with-embed` emits allowlist-only `public-status.json` (verified to strip `repo_root`, `board`, `owner_inbox`, `ops`, PII, and private streams with fail-closed secret/PII checks), plus zero-CDN Shadow-DOM `eos-widget.js` (`<eos-progress-map>`, zero `innerHTML`/`outerHTML`/`insertAdjacentHTML`/`document.write`) and CSP-hardened `embed.html` (`https://`-only Apply URLs).
3. **Composable Module Core, Lean Lakefile Scanner & `ops` PII Gate (`EPIC_008_BPL`..`EPIC_010_LEN`, `LeanProofAuditMatrix.lean`):**
   - `EOS_TRUSTED_RUNTIME=1` loads modules strictly from `0444` `~/.eos/trusted/modules/` after SHA-256 verification against `OFFICIAL_MANIFEST.json`. `scripts/check_eos_invariants.py` verifies `modules/**/*.py` stdlib+PyYAML purity, zero `framework/ -> modules/` or cross-module `modules/A -> modules/B` imports, and allowlisted `spec_from_file_location`.
   - `modules/ops` + `check_eos_invariants.py` block unredacted PII/secrets in Git-tracked `CRM-*` cards; `eos_trust._scan_lean_traps()` scans `lakefile.lean` / `lakefile.toml` / `lean-toolchain` for RCE/escape traps before opening Lean projects; and `modules/lean` enforces human `D-*` decision locks on `*Defs.lean`/`*Stmt.lean`/`lean.locked_paths` plus anti-vacuity / `#print axioms` checks.
4. **Master Orchestrator Monotonic Ceilings (`framework/eos_orchestrator.py`, `OrchestratorAuthorityMatrix.lean`):**
   - Enforces monotonic `Master (~/.eos/master_policy.yaml) -> Parent -> Project` policy inheritance (`escalate_and_wait < decide_and_notify < auto_decide`), bounded escalation depth + cycle termination at the Root Human Owner Inbox, and unconditional bypass/denial of `_HUMAN_ONLY_ESCAPE_NAMES` across every depth.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for additional operational boundaries and threat-model assumptions, and [docs/VERIFICATION.md](docs/VERIFICATION.md) for formal proof results (`9` Lean 4 modules / `74` `decide` theorems, `4` TLA+ models / `8` configs).
