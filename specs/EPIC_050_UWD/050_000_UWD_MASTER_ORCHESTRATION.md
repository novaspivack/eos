# 050_000_UWD — Opt-In 3-Layer Upstream Ecosystem Drift Radar & Graduated Auto-Maintenance (`v2.5.0`)

**Theme:** Give any repository (and SwarmCNS maintainers themselves) a `$0`, strictly opt-in, zero-noise radar for moving-target external CLIs, protocols, REST APIs, and zero-dependency SDK connectors — with graduated maintenance modes (`report_only` | `approve_pr` | `autopilot_patch`) that complement Dependabot/Renovate without ever patching SwarmCNS core inside consuming user repos.

## Standing Design Decisions & Non-Negotiable Boundaries (Locked by Crucible `D-20261216-01`)

1. **Strictly Opt-In (`upstream_watch.enabled: false` by default):**
   - SwarmCNS makes **zero** outbound network requests and **zero** background polls unless a repo owner explicitly opts in (`cns upstream init --write` + setting `upstream_watch.enabled: true`).
   - `master_policy.yaml` / `cns_repo_config.yaml` `upstream_watch.enabled: false` monotonically clamps the feature OFF.
   - `cns init`, `cns doctor`, `cns next`, MCP `cns_upstream_status`, `cns upstream init|status|ack`, and `cns upstream check` when disabled or `--offline` make **0** DNS/socket calls.
2. **Zero-Noise Actionability Filter (`checked_clean` Silent Recording):**
   - Dependabot and Renovate already own manifest-pinned package version bumps (`requirements.txt`, `package.json`).
   - `cns upstream` targets non-manifest CLIs, IDE harnesses, MCP/ACP specs, REST APIs, and zero-dependency SDK adapters.
   - When `latest <= last_audited_version`, or when a bump is patch-only with **no** breaking/deprecated/removed/renamed/incompatible/yanked/CVE signal and **no** failing canary, `cns_upstream.py` silently records `checked_clean` in gitignored `0o600` `.cns-local/upstream_state.json` (zero cards, zero user noise).
   - Actionable drift (`major`/`minor`/CalVer bump per `filter_mode`, yanked/deprecated, breaking-keyword hit, or canary failure) escalates with `(upstream_id, target_version)` deduplication (`P1` for major/breaking/yanked/canary-fail, `P2` for minor).
3. **Consuming-Repo Core-Protection Boundary (Hard Mechanical Guard):**
   - In a consuming developer's repo, `cns/upstream_watch.yaml` watches **that repo's own external dependencies, APIs, CLIs, and adapters** — **NEVER** SwarmCNS's own installed `cns/`, `eos/`, or `framework/` runtime files.
   - `is_swarmcns_source_repo(repo_root)` is strictly fail-closed (`False` unless non-symlink `pyproject.toml` has `project.name == "swarmcns"`, core source files exist as regular files, and vendored `cns/epic.py` / `eos/epic.py` are absent).
   - `owned_adapters` mechanically rejects symlinks, traversal (`..`), absolute paths, broad wildcards, `DEFAULT_PROTECTED_PATHS`, `UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS`, `_cns/**`, `_eos/**`, `formal/**`, `cns/upstream_watch.yaml`, `eos/upstream_watch.yaml`, `holdout.paths`, and (in consuming repos) `cns/**`, `eos/**`, `framework/**`.
   - `install.py`, `cns init`, `install_global.py`, and wheel builds **NEVER** copy SwarmCNS's own `cns/upstream_watch.yaml` into consuming repos; `upstream_watch.yaml` is registered in `PRESERVED_UNHASHED_EOS_FILES` and L0 constitutional immutable paths (`cns_mandates.py`, `cns_guard.py`).
4. **Network, XML & Prompt-Injection Hardening:**
   - Reuses `cns_webhooks.resolve_and_validate_webhook_url(..., allow_private=False)` + `_PinnedSSRFHTTPSHandler` + `_SSRFGuardedRedirectHandler` (`OpenerDirector()` without `ProxyHandler`), blocks `.internal`/`.arpa`/`.home`/`.corp`, sends `Accept-Encoding: identity`, clamps timeouts `[1.0, 15.0]s`, and caps responses at `2 MiB`.
   - Atom feeds are parsed via pure-stdlib `xml.parsers.expat` with DOCTYPE/ENTITY handlers rejecting fail-closed (blocking XXE & Billion Laughs), max depth `32`, max elements `10,000`.
   - External release notes are scrubbed (`sanitize_untrusted_text` + `redact_secrets` + `scrub_tokens`, `<= 2000` chars) and unconditionally wrapped via `cns_security.fence_untrusted(..., kind="upstream", trust_tier="unverified_peer")` even in solo mode; suspicious content triggers `hold_for_human`.
5. **Graduated Periodic Maintenance Sweeper (`remediation_mode`):**
   - `report_only` (default): writes `.cns-local/upstream_state.json`; `--card` files deduplicated `#1 Inbox` cards (`auto_dispatch: false`, `owns_paths: <owned_adapters>`). Zero code edits, worktrees, or pushes.
   - `approve_pr`: files deduplicated card + invokes `cns_human_wait.request_human_wait(..., awaiting_kind="permission")`; only after explicit human approval can an isolated `cns_worktree` plan scoped to `owns_paths` open a **Draft PR**.
   - `autopilot_patch` (strictly opt-in): monotonically clamped by `cns/mandates.yaml`, `master_policy.yaml`, Layer 0.5 Constitution (`is_autopilot_frozen()`, `dials.auto_pr == "draft"`, `check_capability`), isolated worktree, `owns_paths`, `verify`, and cross-model `@verifier` — opening **Draft PR only**, NEVER direct push to `main`, auto-merge, or unapproved release.

## Architecture (5 Deliverables)

- **Layer 1 (`S1-01`):** `framework/cns_upstream.py`, `cns/upstream_watch.yaml` schema, `.cns-local/upstream_state.json` (`0o600`), SSRF/Expat/boundary guards, manifest/L0/AST ratchets, and **Lean 4 `#78` (`UpstreamDriftGateMatrix.lean`, 8 bools / 256 states / 9 decisions / 9 `decide` theorems, `0 sorry`)**.
- **Layer 2 (`S1-02`):** CLI `cns upstream init|check|ack|status|sweep`, read-only MCP tool `cns_upstream_status` (preserving `core == 20`, totals `43/43/2/20/84/86`), deduplicated `#1 Inbox` carding, `cns next` (`cns_next_batch`) non-breaking `upstream_drift` summary surfacing, and graduated remediation wiring.
- **Layer 3 (`S1-03`):** Reusable Apache-2.0 SHA-pinned weekly Live-SDK Canary template (`examples/ci/upstream-canary.yml`) + SwarmCNS dogfood `.github/workflows/upstream-canary.yml` & `cns/upstream_watch.yaml` (`enabled: true`, `remediation_mode: approve_pr`) watching IDE/CLI harnesses, MCP/ACP specs, and LangGraph/CrewAI/Google ADK/OpenAI Agents SDK.
- **Layer 4 (`S1-04`):** 14-locale Dashboard UI (Settings Upstream Drift Radar section + compact Overview card, RTL-safe, CSRF/Host/writable POST routes), new Handbook `docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md` (`47` total), full Gate 4 docs/manifests/Assistant Knowledge/14 `docs/i18n/` sync for **`v2.5.0`**.
- **Reliability (`BUG-01`):** Fix two Ubuntu CI runner timing/cleanup flakes in `tests/test_housekeep_v221.py:369` (`cns_housekeep.py` double config parse + median ceiling) and `examples/advanced-test-lab/scale_sim.py:648` (transient sibling git retry + stale lock cleanup before decoy symlink).

*(Live task status, owners, and dependency graphs live exclusively in `_cns/work/`, `_cns/STATE.md`, and `_cns/generated/DAG.md`.)*
