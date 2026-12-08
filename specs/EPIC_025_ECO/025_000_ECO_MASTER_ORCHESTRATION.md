# 025_000_ECO — Master Orchestration: Universal Coding-Agent Ecosystem Expansion Pack

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md` (never duplicate live checkboxes here).
> **Origin & Backlog Note:** Designed from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-19.md`. Per schema invariants (`framework/eos_backlog.py`), `IDE-19` remains `status: deferred` until Project Owner promotes it (`epic.py promote`), so `EPIC_025_ECO` cards intentionally omit `promoted_from:` frontmatter until that promotion occurs.

## Goal

Make **EOS (Epic Operating System)** the neutral, zero-dependency coordination, bug-intake, and execution-memory layer across **every major open-source and cloud coding-agent ecosystem**:

1. **Wave 1 High-Momentum Terminal, Editor & Cloud Ecosystems (`OpenCode`, `OpenHands`, `Cline/Roo`):** Declarative `--client` MCP presets, non-clobbering plugin/rule targets (`<!-- eos:start --> ... <!-- eos:end -->` & `.roo/rules/eos.md`), `openhands-cloud` container hint, and `DOC-10` plugin staleness tracking.
2. **Zero-Network Production Observability & CI Failure -> Quarantined `BUG-*` Cards (`sentry`, `datadog`, `ci-log`):** Pure-stdlib offline adapters in `modules/trackers/` with aggressive stack-trace/header/DSN secret scrubbing, `<untrusted_external>` fencing, scrubbed `eos snapshot` SHA-256 pinning, and auto-populated reproduction test acceptance criteria.
3. **Privacy-Filtered Read-Only MCP Resources & Code-Graph Interop (`eos://decisions`, `eos://proof-packets`, `eos://active-scope`):** Standard MCP `resources/read` endpoints enforcing `evaluate_mcp_resource_gate()` (zero `private: true` leaks), plus lightweight bridges for `Repomix`, `DeepWiki`, `Agent Beacon`, and `LangGraph`.
4. **Wave 2 Long-Tail Ecosystems & Transcript Parity (`Factory`, `Jules`, `Amp`, `Goose`, `Zed`):** Declarative YAML/JSON client presets, `factory-cloud` / `jules-cloud` sandbox hints, and verified `detect_transcript_retry_loop()` compatibility across OpenCode, OpenHands, Cline, Roo, and Goose logs.

---

## 5-Pillar Executive Synthesis

| Pillar | Synthesis (See [`025_001_ECO_CRUCIBLE_AND_SPEC.md`](025_001_ECO_CRUCIBLE_AND_SPEC.md) for Full Crucible) |
| :--- | :--- |
| **1. What We Already Have** | 6 existing plugin manifests/installers (`Antigravity`, `Claude Code`, `Cursor/Grok Build`, `Codex`, `Nous Hermes`, Official MCP Registry `server.json`), 8 `VALID_MCP_CLIENTS` (`framework/eos_mcp.py:107-116`) including `devin`, 8 `_CLOUD_AGENT_ENV_HINTS` (`framework/eos_sandbox.py:61-74`) guarded by kernel containment (`framework/eos_trust.py:387-421`), 6 zero-network tracker providers (`modules/trackers/bridge.py:45-52`), `pin_external_snapshot()` (`framework/epic.py:594-711`), `DOC-10` staleness (`framework/eos_doctor.py:1038-1071`), and JSONL retry-loop parser (`framework/epic.py:5822-5916`). **Key Gaps:** hardcoded `if/elif` client builder missing `opencode`/`cline`/`roo`/`amp`/`goose`/`zed`, `install_plugin.py` & `DOC-10` limited to 4 targets, missing `openhands-cloud`/`factory-cloud`/`jules-cloud` hints, missing `sentry`/`datadog`/`ci-log` parsers + header/DSN secret scrubbers, and missing `eos://decisions`, `eos://proof-packets`, `eos://active-scope` resources (plus `eos://overview` private-stream alignment). |
| **2. What It Would Take to Build It** | **Effort: `M` (Medium — 7 scoped cards across 3 waves, ~4–6 days for a 2–3 worker swarm).** Pure Python 3.10+ stdlib + `PyYAML` (zero new runtime deps, zero network imports, zero new `KNOWN_MODULES`). Requires declarative `MCP_CLIENT_SPECS`, non-clobbering Wave 1/2 plugin/rule targets, `modules/trackers/observability.py`, `evaluate_mcp_resource_gate()` exported to Lean 4 `McpResourcePrivacyMatrix.lean` (`0 sorry`, `0 axiom`), generalized cloud anti-spoofing + secret-scrubbing AST ratchets in `scripts/check_eos_invariants.py`, seeded chaos fuzzing, and integration/code-graph recipes + 8-language docs sync. |
| **3. How We'd Make It Work** | Replace per-client boilerplate with declarative `MCP_CLIENT_SPECS` (JSON + Goose YAML + Zed `context_servers`); wrap `.clinerules` / `AGENTS.md` strictly inside reversible `<!-- eos:start --> ... <!-- eos:end -->` markers passing `check-rules --strict`; keep `_CLOUD_AGENT_ENV_HINTS` strictly informational inside verified containers; scrub headers/cookies/DSN credentials/DB URLs before card rendering or `eos snapshot` pinning in `modules/trackers/`; enforce `evaluate_mcp_resource_gate()` across `eos://overview`, `eos://decisions`, `eos://proof-packets`, and `eos://active-scope`. |
| **4. How We'd Release It** | Ships via PyPI (`epic-operating-system`), `scripts/install_plugin.py --target ... --upgrade`, `eos doctor` (`DOC-10`), and OSS ecosystem registries (OpenCode, Cline/Roo, Zed, Goose, Official MCP Registry, Hermes). **Target Release Track:** `EPIC_020_GRD` ships separately (`v1.3.2`); `EPIC_025_ECO` strictly targets a **future post-`EPIC_020_GRD` release** (version TBD, never bundled into `EPIC_020_GRD`). **AGPL-3.0 vs. Commercial Edition (`IDE-08`) boundary remains UNDECIDED** (options documented in `025_001_ECO_CRUCIBLE_AND_SPEC.md` Pillar 4). |
| **5. How We Get People to Use It** | Lead with broad OSS developer virality (Devin secondary): 30-second MCP/plugin setups in OpenCode, OpenHands, Cline/Roo, Zed, and Goose communities; a 1-command `gh run view --log-failed \| eos sync import --provider ci-log` (and Sentry JSON) workflow turning failures into quarantined `BUG-*` cards with pinned snapshots; and `eos://` MCP resources letting `Repomix`, `DeepWiki`, `Agent Beacon`, and `LangGraph` treat EOS as live execution-memory ground truth. |

---

## Wave & Parallelism Plan

| Wave | Cards | Parallelism | Disjoint File Ownership | Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Wave 1 (Declarative MCP + Resources, Wave 1 Plugins/Sandbox/Lint, Sentry/CI Intake)** | `S1-01`, `S1-02`, `S1-03` | 3 parallel workers | `S1-01`: `framework/eos_mcp.py`, `tests/test_eco_mcp_presets_and_resources.py` · `S1-02`: `scripts/install_plugin.py`, `framework/{eos_sandbox,eos_trust,eos_rules_lint,eos_doctor}.py`, `tests/test_eco_plugins_and_sandbox.py` · `S1-03`: `modules/trackers/{observability.py,bridge.py,__init__.py,TRACKERS_RULES.md}`, `tests/test_eco_observability_intake.py` | `G1` |
| **Wave 2 (Wave 2 Clients + Transcript Parity, Lean 4 Matrix + AST/Chaos Ratchets)** | `S2-01`, `S2-02` | 2 parallel workers | `S2-01`: `framework/eos_mcp.py`, `framework/epic.py`, `scripts/install_plugin.py`, `tests/test_eco_wave2_clients_and_transcripts.py` · `S2-02`: `scripts/{export_eos_tables_to_lean,check_eos_invariants}.py`, `formal/lean/EOSFormal/McpResourcePrivacyMatrix.lean`, `formal/lean/EOSFormal.lean`, `tests/test_eco_chaos_fuzz.py` | `G2` |
| **Wave 3 (Integration Recipes, Code-Graph Bridges, Docs -> 8-Language `docs/i18n/` & Cold `@verifier`)** | `S3-01` -> `S3-02` | Sequential (`S3-02` may fan out doc translations) | `S3-01`: `examples/integrations/`, `examples/ci/`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `instructions/`, `docs/`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, `tests/test_readme_and_quickstart.py` · `S3-02`: `docs/i18n/`, `docs/VERIFICATION.md` | `G3` |

---

## Cross-Epic Seam Map (`EPIC_020_GRD` through `EPIC_026_AUT`)

| Neighbor Epic | Interface Contract with `EPIC_025_ECO` |
| :--- | :--- |
| **`EPIC_020_GRD`** (`v1.3.2`, separate prior track) | Reuses `eos_privacy` private-stream guards for MCP resource filtering, `eos_diff` secret/sensitive matchers in observability scrubbing, `eos_trust.detect_sandbox_environment()` kernel anti-spoofing, and `devin-eos-integration.md` doc conventions. |
| **`EPIC_021_PRF`** (`IDE-15`, Proof Packets) | `eos://proof-packets` exposes PR proof readiness & `verify-*.log` / `evidence_hashes` digests; `sentry`/`ci-log` `BUG-*` cards record `owns_paths` and reproduction test receipts consumable by `epic.py gh check-pr`. |
| **`EPIC_022_ONB`** (`IDE-16`, `eos init` & `eos replay`) | `eos init` consumes `CLIENT_TARGET_SPECS` and reversible `<!-- eos:start --> ... <!-- eos:end -->` marker helpers from `scripts/install_plugin.py` so IDE detection and non-clobbering rule patching never drift. |
| **`EPIC_023_TOP`** (`IDE-17`, `eos top` & FinOps) | `--client` / `--session-tool` labels (`opencode`, `openhands`, `cline`, `roo`, `amp`, `goose`, `zed`, `factory`, `jules`) align with `presence.json` and `usage_ledger.json`; `detect_transcript_retry_loop()` surfaces stall health across those agents in `eos top`. |
| **`EPIC_024_WKT`** (`IDE-18`, Native Worktrees & `eos rewind`) | `eos://active-scope` exposes active `worktree`, `branch`, and `owns_paths` locks using strictly repo-relative paths. |
| **`EPIC_026_AUT`** (`IDE-20`, Autopilot) | Wave 1/2 MCP presets, cloud container hints, and OpenCode/OpenHands/Cline/Roo/Goose transcript retry-loop parity give `modules/autopilot/` uniform multi-harness observability and dispatch primitives. |

---

## Standing Invariants

1. **Zero network imports & zero new runtime dependencies:** Strictly Python 3.10+ stdlib + `PyYAML` across `framework/`, `scripts/install_plugin.py`, and `modules/trackers/` (`check_v130_trackers_invariants()` remains enforced).
2. **Never auto-mutate user global configs & preserve non-clobbering markers:** `eos mcp config` emits read-only snippets on stdout; `install_plugin.py` writes isolated EOS files or reversible `<!-- eos:start --> ... <!-- eos:end -->` blocks passing `check-rules --strict`.
3. **Fail-closed observability secret scrubbing & `<untrusted_external>` fencing:** `sentry`, `datadog`, and `ci-log` payloads scrub HTTP headers, cookies, DSN credentials, DB URLs, and user emails/IPs *before* card rendering or `eos snapshot` pinning, obey `MAX_THIN_CARD_CHARS = 4096`, and remain `created_by: external-sync` quarantined.
4. **Zero `private: true` leaks over `eos://` MCP resources:** `evaluate_mcp_resource_gate()` filters out private streams in `readonly` / `multi_user` / default resource reads and is formally verified in Lean 4 (`McpResourcePrivacyMatrix.lean`, `0 sorry`, `0 axiom`).
5. **Cloud-agent env hints are strictly informational:** `OPENHANDS_*`, `FACTORY_*`, and `JULES_*` never bypass `SandboxRequiredError` (`check_cloud_anti_spoof_ratchet`).

---

## Open Project Owner Decisions (Before Execution Kickoff)

1. **Promote `IDE-19` & Assign Post-`EPIC_020_GRD` Release Track / Bundling:** Decide when to run `epic.py promote IDE-19` into `EPIC_025_ECO` and whether to ship Wave 1 bundled with `EPIC_022_ONB` (`eos init` IDE auto-detection) + `EPIC_021_PRF` first and Wave 2 (`Factory`, `Jules`, `Amp`, `Goose`, `Zed`) in a follow-on patch, or bundle all of `EPIC_025_ECO` together. *(Recommendation: promote `IDE-19` when Wave 1 kicks off; bundle Wave 1 with `EPIC_022_ONB` for unified `eos init` auto-detection, or ship full `EPIC_025_ECO` together if capacity allows.)*
2. **Open-Core (AGPL-3.0) vs. Commercial Edition (`IDE-08`) Boundary (Currently UNDECIDED):** Choose among Option A (100% of local CLI `--client` presets, `install_plugin.py`, offline `sentry`/`datadog`/`ci-log` parsers, and local `stdio` `eos://` MCP resources in AGPL-3.0 open source; hosted webhook intake, managed OAuth connectors, and org-scoped remote HTTP/SSE MCP Gateway in Commercial `IDE-08`), Option B (IDE presets OSS, observability/code-graph packs commercial), or Option C (all single-repo local adapters OSS, strictly hosted multi-repo SaaS & OEM rights commercial). *(Recommendation: Option A — maximizes developer virality across every OSS agent community while preserving `IDE-08`'s high-value enterprise gateway.)*
3. **Wave 1 vs. Wave 2 Priority Confirmation:** Confirm Wave 1 targets (`OpenCode`, `OpenHands`, `Cline/Roo`, `Sentry`/`Datadog`/`ci-log`, `eos://decisions`/`eos://proof-packets`/`eos://active-scope`) vs. Wave 2 targets (`Factory`, `Jules`, `Amp`, `Goose`, `Zed`), or elevate `Zed` / `Goose` into Wave 1 if desired. *(Recommendation: keep the Wave 1 / Wave 2 split as designed so Wave 1 ships high-impact adapters and CI bug intake fast.)*
