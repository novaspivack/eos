# SwarmCNS™ Upstream Drift Radar & Graduated Auto-Maintenance Handbook

Monitor external CLIs, protocols, REST APIs, and zero-dependency framework adapters for breaking upstream changes without adding dependency bloat or Dependabot noise — strictly **opt-in** (`enabled: false` by default), `$0` on clean checks, and bounded by formal core-boundary and human-approval gates.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete Worked Example: Tracking an External CLI & SDK Spec](#3-concrete-worked-example-tracking-an-external-cli--sdk-spec)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### Why It Exists (Beyond Dependabot & Renovate)

Dependabot and Renovate already do a great job bumping version pins in `package.json`, `pyproject.toml`, or `Cargo.toml`. However, modern AI-assisted repositories rely heavily on **zero-dependency integrations** that package lockfiles never see:

- **External IDE and CLI contracts** (hooks, transcript schemas, MCP config formats, CLI flags).
- **Open protocol specifications** (Model Context Protocol, Agent Client Protocol, OpenAPI schemas).
- **Remote APIs and changelogs** where deprecation notices or breaking field renames land without touching your lockfile.
- **Isolated adapter recipes** where your main repository keeps zero third-party SDK dependencies, yet example integrations or CI canaries depend on external packages.

SwarmCNS™ **Upstream Drift Radar** (`framework/cns_upstream.py`) fills that exact gap cleanly without duplicating lockfile tools.

### Non-Destructive, Opt-In Posture

- **Strictly OFF by default (`enabled: false`):** Fresh installations make **zero** outbound network or DNS calls. Nothing runs unless you explicitly enable `upstream_watch.enabled: true` in `cns/upstream_watch.yaml` and invoke a check or sweep.
- **Monotonic OFF clamp:** Either `~/.cns/master_policy.yaml` or `cns/cns_repo_config.yaml` can clamp `upstream_watch.enabled: false` (or cap `remediation_mode`) and cannot be overridden by the watch manifest.
- **Zero-noise actionability filter:** Routine patch releases match `checked_clean` silently unless they carry breaking keywords, a `yanked` / `deprecated` flag, or a failing canary signal.
- **Hard core-boundary guard:** Consuming repositories can only map `owned_adapters` to their own repo-relative adapter files — never `cns/`, `eos/`, `.cns-local/`, `.github/`, `formal/`, `holdout.paths`, constitutional files, or `framework/**`.
- **Quarantined, deduplicated intake:** Actionable drift files at most one deduplicated `INB-*` card in `#1 Inbox` (never auto-dispatched) and surfaces directly in `cns next` and the 14-locale Dashboard.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Scenario | What You Watch | Filter & Mode | Outcome |
| :--- | :--- | :--- | :--- |
| **Protocol & API Spec Tracking** | MCP / ACP GitHub Releases Atom feeds (`calver`) or `https_json` / `https_changelog` endpoints | `filter_mode: major_minor`, `remediation_mode: report_only` | Patch fixes stay silent (`checked_clean`); new protocol revisions file one `INB-*` card with fenced release notes. |
| **IDE Hook & CLI Adapter Maintenance** | External AI coding tools (`claude-code`, `codex`, `gemini-cli`, `opencode`) | `filter_mode: major_minor`, `remediation_mode: approve_pr` | Surfaces drift in `cns next` and Dashboard Settings; requires explicit `cns resume-human` permission before planning an isolated Draft PR. |
| **Zero-Dep SDK Interop Adapters** | Python/JS SDKs tested via isolated CI venvs (`langgraph`, `crewai`, `google-adk`, `openai-agents`) | Weekly `upstream-canary.yml` + `pypi_json` / `npm_registry` watch | Weekly read-only GitHub Actions canary tests real SDK imports in isolated venvs without adding SDKs to your core dependencies. |
| **Quiet Local Background Radar** | Any opt-in set of watches on a maintainer workstation | `$0` `upstream-radar-sidecar.sh` | Consumes `0` LLM tokens on clean ticks (exit `0`) and wakes an agent only on actionable drift (exit `2`). |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete Worked Example: Tracking an External CLI & SDK Spec

Suppose your repository maintains a small adapter script (`adapters/mcp_bridge.py`) and an integration guide (`docs/MCP_INTEGRATION.md`) for an upstream tool, and you want SwarmCNS to alert you only on minor/major releases or breaking notices.

1. **Scaffold an opt-in-disabled manifest (`cns/upstream_watch.yaml`):** Preview first, then write the safe `enabled: false` starter manifest.
2. **Add your watch and enable it intentionally:** Specify `source_type`, `url`, `last_audited_version`, and `owned_adapters: [adapters/mcp_bridge.py, docs/MCP_INTEGRATION.md]`, and flip `enabled: true`.
3. **Run a dry-run check, then card actionable drift:** When the upstream bumps from `1.2.0` to `1.3.0`, SwarmCNS creates one quarantined `INB-*` card tagged `upstream:mcp-bridge:1.3.0`, surfaced by `cns next` and Dashboard **Settings → Upstream Drift Radar**.
4. **Update your adapter and acknowledge:** Once your adapter tests pass, run `cns upstream ack mcp-bridge --version 1.3.0` (or click **Acknowledge** in the writable Dashboard) to mark the watch `checked_clean`.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Preview and Write the Starter Manifest

`cns upstream init` scans your project's own dependency manifests (`pyproject.toml`, `requirements.txt`, `package.json`, OpenAPI specs) read-only for suggestions and writes `cns/upstream_watch.yaml` with `enabled: false`:

```sh
# 1. Preview detected candidates without writing files
cns upstream init --dry-run

# 2. Write the opt-in-disabled manifest (cns/upstream_watch.yaml)
cns upstream init --write
```

### Step 2: Configure Watches and `owned_adapters`

Edit `cns/upstream_watch.yaml`, add your watches, set `enabled: true` when ready, and keep `remediation_mode: report_only` until you want human-gated Draft PR planning:

```yaml
schema_version: 1
upstream_watch:
  enabled: true
  remediation_mode: report_only
  check_interval_hours: 24
  include_prereleases: false
  card_severity_default: P2
  watches:
    - id: external-cli
      display_name: "External CLI"
      source_type: github_releases_atom
      url: "https://github.com/example/external-cli/releases.atom"
      last_audited_version: "1.4.0"
      version_scheme: semver
      filter_mode: major_minor
      severity: P2
      owned_adapters:
        - adapters/external_cli.py
        - docs/EXTERNAL_CLI.md
```

### Step 3: Run Checks, Sweep, or Inspect Offline Status

```sh
# Dry-run check (evaluates feeds without writing state or Inbox cards)
cns upstream check --dry-run

# Record local 0o600 state and file deduplicated #1 Inbox cards on actionable drift
cns upstream check --card

# Offline read-only status (0 network calls, 0 disk writes; PRIV-06 safe with --exclude-private)
cns upstream status --exclude-private --json

# Run the graduated sweeper (dry-run by default; pass --apply to enforce configured mode)
cns upstream sweep --mode report_only --card
```

### Step 4: Acknowledge an Audited Upstream Version

After verifying your adapter against the new release (or confirming no adapter change is needed), mark the version audited in both `cns/upstream_watch.yaml` and `.cns-local/upstream_state.json`:

```sh
# Acknowledge and return status to checked_clean (0 network calls)
cns upstream ack external-cli --version 1.5.0 --by human --note "Verified adapter tests"
```

### Step 5: Wire Optional `$0` Sidecar, Weekly Canary CI & Dashboard

- **Dashboard UI:** Open **Overview** (for the compact **Upstream Drift Radar** card) or **Settings** (for the full **Upstream Drift Radar** section with **Refresh Status**, **Run Dry-Run Check**, and per-item **Acknowledge** across all 14 UI locales and RTL).
- **`$0` Local Wake-on-Alert Sidecar:** Copy and run `examples/integrations/upstream-radar-sidecar.sh` with `CNS_UPSTREAM_SIDECAR_OPT_IN=1` or `--opt-in` (exits `0` when disabled or `checked_clean`, exits `2` only on actionable drift).
- **Weekly Isolated Live-SDK Canary CI:** Copy [`examples/ci/upstream-canary.yml`](../../examples/ci/upstream-canary.yml) to `.github/workflows/upstream-canary.yml` for a weekly read-only (`contents: read`) Monday `07:00 UTC` check plus isolated per-SDK virtualenvs (`langgraph`, `crewai`, `google-adk`, `openai-agents`) with zero core dependency bloat.

```sh
# Run the $0 local sidecar explicitly opted in
CNS_UPSTREAM_SIDECAR_OPT_IN=1 ./examples/integrations/upstream-radar-sidecar.sh .

# Copy the weekly isolated canary workflow into your repository
mkdir -p .github/workflows
cp /path/to/swarmcns/examples/ci/upstream-canary.yml .github/workflows/upstream-canary.yml
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### CLI Reference (`cns upstream`)

| Subcommand | Purpose & Default Behavior | Key Options |
| :--- | :--- | :--- |
| **`cns upstream init`** | Scans project manifests read-only; previews or writes `cns/upstream_watch.yaml` (`enabled: false`) | `--dry-run` (default), `--write`, `--repo PATH`, `--json` |
| **`cns upstream check`** | Evaluates enabled watches (zero calls when disabled or `--offline`) | `--dry-run` (default), `--card`, `--id ID ...`, `--offline`, `--strict` (exit `2` on drift), `--exclude-private`, `--repo PATH`, `--json` |
| **`cns upstream ack`** | Marks an upstream watch `checked_clean` at `--version` (zero network calls) | `<entry_id>`, `--version VER` *(required)*, `--by ACTOR`, `--note TEXT`, `--repo PATH`, `--json` |
| **`cns upstream status`** | Offline read-only summary of manifest + `.cns-local/upstream_state.json` | `--exclude-private` (`PRIV-06` redaction), `--repo PATH`, `--json` |
| **`cns upstream sweep`** | Graduated maintenance sweeper (`report_only \| approve_pr \| autopilot_patch`) | `--mode MODE` (clamped by policy), `--apply`, `--card`, `--offline`, `--strict` (exit `3` held / `2` drift), `--exclude-private`, `--repo PATH`, `--json` |

### Supported `source_type` & `filter_mode` Options

| Field | Supported Values | Behavior |
| :--- | :--- | :--- |
| **`source_type`** | `github_releases_atom`, `pypi_json`, `npm_registry`, `https_json`, `https_changelog` | `https://` only; Atom parsed via Expat (`DOCTYPE`/`ENTITY` rejected, depth `<= 32`, elements `<= 10,000`, `2 MiB` cap) |
| **`version_scheme`** | `auto` (default), `semver`, `calver` | Parses SemVer (`1.2.3`, `v1.2.3`, `pkg@1.2.3`) and CalVer (`2025-06-18`) |
| **`filter_mode`** | `major_minor` (default), `major_only`, `breaking_only`, `all` | `major_minor` suppresses patch bumps unless `yanked`, `deprecated`, `breaking_keywords`, or `canary_status == "failed"` triggers `P1` |
| **`remediation_mode`** | `report_only` (default), `approve_pr`, `autopilot_patch` | Monotonically clamped by `cns_repo_config.yaml` and `~/.cns/master_policy.yaml` |

### Graduated Remediation Modes & Formal Gate (`Lean 4 #78`)

Every check and sweep evaluates the pure 8-boolean, 256-state decision matrix `evaluate_upstream_drift_gate()`, exported and machine-checked in [`formal/lean/CnsFormal/UpstreamDriftGateMatrix.lean`](../../formal/lean/CnsFormal/UpstreamDriftGateMatrix.lean) (`9` decisions, `9` `decide` theorems, `0 sorry`, `0 axiom`):

| Mode | Behavior on Actionable Drift | Mandatory Safety Gates |
| :--- | :--- | :--- |
| **`report_only`** *(default)* | Evaluates drift and (with `--card` / `--apply`) creates one deduplicated `INB-*` card (`allow_card_only`). | Never spawns worktrees, branches, or PR plans. |
| **`approve_pr`** | Files the deduplicated `INB-*` card and records a `wait-human` (`awaiting_kind: permission`) gate (`hold_remediation_gate`) until a human runs `cns resume-human`. | Requires explicit human permission before generating an isolated `upstream/<id>/<ver>` Draft PR plan (`draft_pr_only: true`, `auto_merge: false`, `direct_push_main: false`). |
| **`autopilot_patch`** | Evaluates all automated safety gates for the repo's own `owned_adapters` before allowing an isolated Draft PR plan (`allow_isolated_draft_pr`). | Opt-in for any repo's own `owned_adapters` (consuming repos never target `cns/`/`eos/`/`framework/`); bounded by `mandates.yaml` (`dials.auto_pr == "draft"`), Layer 0.5, Autopilot v2 capability profile (`edit_owned_paths`/`spawn_worktree`), suspicious-notes checks (`hold_for_human`), isolated worktree, and Draft PR only — failing closed (`hold_remediation_gate`) on any violation. |

### Security, Privacy & Core-Boundary Guarantees

- **SSRF & Redirect Defense:** Reuses `cns_webhooks` pinned-IP HTTPS opener without `ProxyHandler`, rejects HTTP, embedded credentials, loopback/RFC1918/link-local/metadata IPs, and `.localhost`/`.local`/`.internal`/`.arpa`/`.home`/`.corp` suffixes across redirects, and honors `ETag` / `Last-Modified` `304 Not Modified` caching.
- **Prompt-Injection Fencing & `0o600` State:** Release notes are sanitized, secret/token-scrubbed, truncated to `<= 2,000` chars, and unconditionally fenced as `trust_tier="unverified_peer"`. Raw payloads are never persisted in `.cns-local/upstream_state.json` (`0o600`, `O_NOFOLLOW`, non-nested `.cns-local/upstream_watch.lock`).
- **Consuming-Repo Core Protection:** `is_swarmcns_source_repo()` fails closed to `False` if any required source-repo file is missing, symlinked, or if vendored `cns/epic.py` / `eos/epic.py` exists. In consuming repos, `validate_owned_adapters()` rejects `framework/**`, `cns/**`, `eos/**`, `.cns-local/**`, `.github/**`, `formal/**`, `holdout.paths`, constitutional paths, symlinks, `..` traversal, and broad wildcards. Both `cns/upstream_watch.yaml` and `eos/upstream_watch.yaml` are protected in `L0` constitutional immutability lists (`cns_mandates.py`, `cns_guard.py`).
- **MCP & Dashboard Integration:** Exposes read-only MCP tool `cns_upstream_status` (`read` tier, `openWorldHint: false`, `PRIV-06` `exclude_private` redaction; keeping `core=20`, total `86` tools across `43/43/2/20/84/86`) and loopback Dashboard endpoints (`GET /api/upstream/status`, CSRF + `--writable`-gated `POST /api/upstream/check` and `POST /api/upstream/ack`) localized across all `14` UI languages (`2,712` keys).

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Handbooks Index](README.md)** — All `47` SwarmCNS operational handbooks.
- **[CLI Reference](../CLI_REFERENCE.md)** — Full `cns` command and MCP profile catalog.
- **[Platform Architecture Map](../PLATFORM_ARCHITECTURE_MAP.md)** — Hierarchical map of all SwarmCNS subsystems.
- **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)** — How Lean 4 decision matrices, TLA+, chaos fuzzing, and AST ratchets protect SwarmCNS gates.
- **[Inbox Triage & Email Bridge Handbook](INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)** — How `#1 Inbox` (`INB-*`) quarantines untrusted external items until human promotion.
- **[FAQ #111 & #112](../FAQ.md)** — Quick answers on Upstream Drift Radar vs. Dependabot and graduated remediation safety.

[↑ Back to Top](#table-of-contents)
