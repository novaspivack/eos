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
5. **Independent Cross-Model Carbon Audit & Final Release (`S2-01`, `S2-02`):**
   - Read-only Gemini 4 Carbon (`@verifier-v10`) audit across `EPIC_008_BPL`..`EPIC_014_ORC`; resolve all P0–P2 findings with regression tests and confirm Carbon re-audit `PASS`.
   - Full Python 3.12 `pytest -q`, `lake build`, `run_tlc.py`, `check_eos_invariants.py`, `check-rules --strict`, `validate --strict` (`EPIC_001_DEM` + `EPIC_008`..`EPIC_014`), `stale --strict`, record exact results & untested limits in `docs/VERIFICATION.md`, close all 7 epics, push `origin/main`, and confirm GitHub Actions CI green across all matrix jobs.
