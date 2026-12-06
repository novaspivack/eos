# 013_000_V10 — EOS v1.0.0 Formal Verification, Cross-Model Carbon Audit & Release

**Epic:** `specs/EPIC_013_V10`  
**Depends On:** `EPIC_008_BPL`, `EPIC_009_MOD`, `EPIC_010_LEN`, `EPIC_011_COM`, `EPIC_014_ORC`, `EPIC_012_UIV`  
**Target Release:** EOS `v1.0.0`

---

## 1. Goal: Machine-Checked Formal Guarantees & Zero-Defect `v1.0.0` Ship Gate

No `v1.0.0` capability ships without passing all four verification layers plus independent cross-model security/architecture audit and live visual QA:

1. **5 New Zero-`sorry` Lean 4 Finite Decision Matrices (`S1-01`):** Auto-exported directly from live Python code via `scripts/export_eos_tables_to_lean.py --check` and compiled locally with `lake -d formal/lean build` (`0 sorry`, `0 axiom`, zero Mathlib):
   - `CommunityMembershipMatrix.lean` (`ActorRole × AppState × Action × SignedIdentity → Decision`): proves non-leaders never accept/decline/kick and revoked members cannot escalate.
   - `PublicExportFilterMatrix.lean` (`StreamVisibility × FieldClass × ModuleType × RepoVisibility → {include, strip}`): proves private streams, `ops` PII, `repo_root`, `board`, and `owner_inbox` are unconditionally stripped.
   - `PortfolioHttpGateMatrix.lean` (`RepoTrust × RepoWritable × HttpMethod × EndpointClass × CsrfScopeMatch × HostOriginValid → {allow, deny_403, deny_405}`): proves untrusted/read-only repos and cross-repo CSRF tokens always fail closed.
   - `LeanProofAuditMatrix.lean` (`AxiomClass × MetaprogFlag × ProtectedSpecTouched × Sandboxed → {accept, reject_cheat, require_human}`): proves `sorryAx`, `native_decide`, or custom axioms never yield `accept`.
   - `OrchestratorAuthorityMatrix.lean` (`MasterCeiling × ParentCeiling × ProjectPolicy × ActionTier × IsHumanOnlyEscape × LeaderType × DepthExceeded × EnabledFlag → {auto_decide, decide_and_notify, escalate_parent, escalate_root_human, deny_human_only, disabled}`): proves monotonic Master→Parent→Project policy inheritance across recursive swarm trees, proves agent sub-leaders can only resolve escalations inside their monotonic ceiling, proves bounded-depth / cycle termination at Root Human, and proves human-only security escapes are unconditionally denied at every depth regardless of policy.
2. **2 New TLA+ / TLC Concurrency Models (`S1-01`):** Each with both a passing `*_Fixed.cfg` AND a deliberately failing `*_Buggy.cfg` counterexample proving the invariants have real teeth:
   - `EOSCommunityApplicationFlow.tla`: concurrent invite mint / redeem / accept / kick / leave + `refs/eos/control` merge (proving a revoked member can never replay a pending invite).
   - `EOSPortfolioCsrfIsolation.tla`: concurrent multi-repo HTTP mutations + per-repo cache invalidation.
3. **Extended Static AST CI Ratchets (`scripts/check_eos_invariants.py`, `S1-01`):**
   - `modules/**/*.py` stdlib+PyYAML purity, banned APIs, zero `framework/ -> modules/` or cross-module `modules/A -> modules/B` imports, `spec_from_file_location` allowlist, mandatory `_check_host`/`_check_csrf`/`writable` enforcement on every `eos_site.py` `POST` route, zero `innerHTML` / zero CDN in `eos-widget.js` & `embed.html`, and `ops` PII/secret tracked-file gate.
4. **Comprehensive Full-Read Documentation, Runbooks, FAQ, README & Version `1.0.0` Polish Pass (`S1-02`):**
   - Bump `EOS_VERSION = "1.0.0"` strictly synchronized across `framework/eos_version.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, and `CHANGELOG.md`.
   - **Full-content read & holistic audit** (not piecemeal patching!) of `README.md`, `QUICKSTART.md`, `docs/FAQ.md`, `docs/ARCHITECTURE.md`, `SECURITY.md`, `docs/handbooks/README.md`, `modules/README.md`, and every handbook under `docs/handbooks/`:
     - Ensure every `v0.1`–`v1.0.0` capability is accurately covered with zero contradictions, zero stale counts/commands, zero broken anchors/links, and zero CommonMark list formatting errors.
     - Make onboarding dead simple with concise, copy-ready **Quick-Start Runbooks** covering every major workflow (Solo Coding, Local Multi-IDE Swarm, Distributed/Community Team Swarm + Embeddable Portal, Lean 4 Proof Swarm, Generalized AutoResearch / Eval Ratchet, Metaswarm Master Orchestrator / Chief of Staff, and Demo + Collision Lab).
   - **Ship-Ready Repo & Swarm Hygiene Additions:**
     - Add explicit pre-dispatch claim rule in `instructions/EOS_AGENT_RULES.md` (§8 item 7): `/swarm` coordinators (and any multi-subagent orchestrator) MUST run `epic.py claim <ID>` on the primary checkout *before* dispatching isolated worker branches/worktrees (and `release --status done` on merge) so live locks, presence, and Dashboard Subway Map trains reflect active work in real time.
     - Add **Tool-Agnostic Ready-to-Paste Launch Prompt Rule** in `instructions/EOS_AGENT_RULES.md` (§8 item 9) and `instructions/EPIC_DEVELOPMENT_DISCIPLINE.md` (§8.6): whenever planning/epics/cards are locked and ready to execute, the agent MUST proactively output clean, copy-ready fresh-session launch prompt(s) tailored to the user's environment (plain-English launch prompts for Claude Code, Cursor, Codex, Windsurf, Cline, or any IDE/CLI; `/swarm` or `/boost` prefixes when in Antigravity) — structuring 2–3+ Sentinel-chained prompts for large multi-wave roadmaps alongside an effortless 1-chat override.
     - Add **Proactive IDE-Agnostic Automation Recommendation Rule & Read-Only Executive Chain Watcher Methodology** in `instructions/EOS_AGENT_RULES.md` (§8 item 10), `instructions/EPIC_DEVELOPMENT_DISCIPLINE.md` (§8.6), and `docs/handbooks/LOCAL_METASWARM_HANDBOOK.md`: agents proactively suggest high-value recurring automations (including a strictly read-only ~10-minute **Executive Chain Watcher** when running 2–3+ Sentinel-chained chats — skipped for single standalone swarms — that monitors Sentinels, Board status, epic progress, and CI without touching files/git and auto-stops on final green completion, alongside Master Orchestrator `eos orchestrator tick` watchdogs, community PR/Discussion stewards, and morning `ops due` / `cos_daily_briefing` alerts), ask for user approval first, wire them using whatever native scheduling/automation mechanism the user's IDE/CLI supports (Antigravity Automations/`/schedule`, Claude scheduled tasks, OpenClaw cron, GitHub Actions `schedule:`, or local cron/`launchd`), and record them in `_eos/AUTOMATIONS.md`.
     - Add `.github/PULL_REQUEST_TEMPLATE.md` with a concise contributor checklist (zero third-party deps in `framework/`/`modules/`, tests passing, `examples/EPIC_001_DEM` untouched, `AGENTS.md` knowledge/version sync).
5. **Independent Cross-Model Carbon Audit & Final Release (`S2-01`, `S2-02`):**
   - Read-only Gemini 4 Carbon (`@verifier-v10`) audit across `EPIC_008_BPL`..`EPIC_014_ORC`; resolve all P0–P2 findings with regression tests and confirm Carbon re-audit `PASS`.
   - Full Python 3.12 `pytest -q`, `lake build`, `run_tlc.py`, `check_eos_invariants.py`, `check-rules --strict`, `validate --strict` (`EPIC_001_DEM` + `EPIC_008`..`EPIC_014`), `stale --strict`, record exact results & untested limits in `docs/VERIFICATION.md`, close all 7 epics, push `origin/main`, and confirm GitHub Actions CI green across all matrix jobs.
