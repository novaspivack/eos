"""Regression tests for EOS Assistant Knowledge parity and local $0 EOS Chat Assistant capabilities."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for p in (FRAMEWORK, SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import cns_control  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams as streams_mod  # noqa: E402
from cns_version import CNS_VERSION  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def test_assistant_knowledge_contains_v130_surfaces() -> None:
    """CNS_ASSISTANT_KNOWLEDGE.md stays synchronized with CNS_VERSION and v2.3.3 capabilities."""
    assert CNS_VERSION == "2.5.2"
    knowledge = (FRAMEWORK / "CNS_ASSISTANT_KNOWLEDGE.md").read_text(encoding="utf-8")
    for needle in (
        f"**SwarmCNS Version:** `{CNS_VERSION}`",
        "Fair Source (`FSL-1.1-Apache-2.0`)",
        "AGPL-3.0-only",
        "check_receipt_integrity()",
        "install-claim-hook",
        "prefix_fallback",
        "reclaim_liveness",
        "cns",
        "plugins/agent-plugin/",
        "modules/trackers/",
        "modules/autopilot/",
        "epic.py sync",
        "epic.py dispatch",
        "epic.py acp serve",
        "epic.py intake",
        "ForkedSessionError",
        "reclaim.retry_loop_threshold",
        "78 Lean 4 modules with `683` public theorems",
        "AmbientConflictGateMatrix.lean",
        "OpenApiCallGateMatrix.lean",
        "HousekeepActionGateMatrix.lean",
        "ChainLaunchGateMatrix.lean",
        "FollowOnTriageGateMatrix.lean",
        "framework/cns_ambient.py",
        "framework/cns_openapi.py",
        "framework/cns_housekeep.py",
        "framework/cns_chain.py",
        "framework/cns_followon.py",
        "cns ambient status",
        "cns openapi list",
        "cns housekeep --dry-run",
        "cns chain status",
        "cns followon list",
        "cns digest --strategy",
        "cns_ambient_status",
        "cns_ambient_conflict_resolve",
        "cns_openapi_list",
        "cns_openapi_call",
        "cns_housekeep_plan",
        "cns_housekeep_run",
        "cns_chain_status",
        "cns_followon_list",
        "cns_followon_add",
        "cns_followon_resolve",
        "cns_strategy_digest",
        "cns_next_batch",
        "43/43/2/20/84/86",
        "cns_upstream_status",
        "framework/cns_upstream.py",
        "UpstreamDriftGateMatrix.lean",
        "cns upstream init",
        "cns next",
        "cns review",
        "framework/cns_review.py",
        "ReviewStatusGateMatrix.lean",
        "NextBatchPolicyGateMatrix.lean",
        "cns_card_status",
        "cns status <ID> todo --epic <E> --reopen",
        "CnsAmbientConflictArbiter.tla",
        "CnsChainFollowOnLifecycle.tla",
        "CnsSwarmAutopilotBridge.tla",
        "cns autopilot unquarantine",
        "antigravity-swarm",
        "--llm-proxy",
        "--allow-shared-epic",
        "IntakeRoutingGateMatrix.lean",
        "framework/cns_routing.py",
        "framework/cns_gc.py",
        "framework/cns_extensions.py",
        "cns gc --shipped",
        "CORE_PROFILE_TOOLS",
        "RemoteCasLeaseGateMatrix.lean",
        "ForkContributorClaimGateMatrix.lean",
        "PlanAndQaGateMatrix.lean",
        "CnsRemoteCasLease.tla",
        "framework/cns_remote_leases.py",
        "framework/cns_plan_gate.py",
        "framework/cns_digest.py",
        "framework/cns_deps.py",
        "epic.py plan-gate",
        "epic.py qa-gate",
        "epic.py deps check",
        "epic.py lease",
        "related_repos",
        "VisibilityExceptionGateMatrix.lean",
        "ModelRoutingBudgetGateMatrix.lean",
        "ExternalSkillAdmissionGateMatrix.lean",
        "repo_private_streams_always_stripped",
        "framework/cns_llm_router.py",
        "framework/cns_secret_patterns.py",
        "framework/cns_publish_audit.py",
        "framework/cns_yaml_fallback.py",
        "epic.py audit-public",
        "epic.py wait-card",
        "PRIV-06",
        "private_may_publish",
        "private_team",
        "2,712",
        "cns_followon_harvest.py",
        "execution_state",
        "release --followon",
        "epic.py find",
        "GET /api/doctor/notice",
        "repo_scan_scope",
        "fast_filed",
        "unclaimed_watchdog_anchor",
        "112` Q&A",
        "MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md",
        "BREAKTHROUGH_DISCOVERY_HANDBOOK.md",
        "WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md",
        "QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md",
        "personas catalog",
        "backlog hygiene",
        "epic.py bulk",
        "dialectical-panel",
        "breakthrough-discovery",
        "product-onramp",
        "cns_card_guard.py",
        "docs_sync",
        "ac-format gherkin",
        "--kind consult",
        "docs/REPO_MAP.md",
        "28` card templates",
        "24` loop blueprints",
        "solo-founder",
        "4` composable & bounded-recursive starter workflows",
        "5` named agent teams",
        "13` optional specialist personas",
        "evaluator-optimizer",
        "cns_models_status",
        "cns_skills_catalog_search",
        "cns_skills_propose_external",
        "openWorldHint",
        "structuredContent",
        "RL-01`..`RL-10",
        "DestructiveGuardGateMatrix.lean",
        "framework/cns_guard.py",
        "framework/cns_service.py",
        "framework/cns_rollback.py",
        "BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md",
        "cns_card_archive",
        "cns_email_process_owner",
        "TrackerImportGateMatrix.lean",
        "ForkedSessionGateMatrix.lean",
        "RetryLoopStallGateMatrix.lean",
        "CardPrivacyGateMatrix.lean",
        "DirtyDiffGateMatrix.lean",
        "BacklogPromotionGateMatrix.lean",
        "CrossModelAuditGateMatrix.lean",
        "PrProofGateMatrix.lean",
        "InitSafetyGateMatrix.lean",
        "ReplayExportFilterMatrix.lean",
        "McpResourcePrivacyMatrix.lean",
        "WorktreeReleaseGateMatrix.lean",
        "RewindGateMatrix.lean",
        "TopControlGateMatrix.lean",
        "FinopsAttributionGateMatrix.lean",
        "RecallPrivacyBridgeMatrix.lean",
        "RecallEmbeddingSsrfMatrix.lean",
        "WakeOnTriggerGateMatrix.lean",
        "BakeoffDispatchGateMatrix.lean",
        "OtlpReceiverGateMatrix.lean",
        "AutopilotCapabilityGateMatrix.lean",
        "BudgetPacingBandGateMatrix.lean",
        "ReflexDispatchGateMatrix.lean",
        "AdmittedSkillPromotionGateMatrix.lean",
        "AutopilotDispatchGateMatrix.lean",
        "InboxQuarantineGateMatrix.lean",
        "EmailIntakeGateMatrix.lean",
        "StaleLockRemediationGateMatrix.lean",
        "ReleaseGateDriftMatrix.lean",
        "FactoryApplyPolicyMatrix.lean",
        "CnsWorktreeRewind.tla",
        "CnsAutopilotKillSwitch.tla",
        "CnsStaleLockRace.tla",
        "framework/cns_privacy.py",
        "framework/cns_diff.py",
        "framework/cns_backlog.py",
        "framework/cns_proof.py",
        "framework/cns_init.py",
        "framework/cns_replay.py",
        "framework/cns_clients.py",
        "framework/cns_worktree.py",
        "framework/cns_rewind.py",
        "framework/cns_finops.py",
        "framework/cns_finops_parsers.py",
        "framework/cns_top.py",
        "framework/cns_autopilot_kernel.py",
        "framework/cns_reflex.py",
        "framework/cns_skills.py",
        "framework/cns_acp.py",
        "framework/cns_intake.py",
        "framework/cns_factory.py",
        "framework/cns_mandates.py",
        "framework/cns_remote_transport.py",
        "framework/cns_v19_gates.py",
        "framework/cns_cross_repo.py",
        "framework/cns_control_loops.py",
        "framework/cns_methodologies.py",
        "framework/cns_human_wait.py",
        "framework/cns_mcp_http.py",
        "framework/cns_card_lifecycle.py",
        "framework/cns_email_cos.py",
        "modules/trackers/observability.py",
        "examples/integrations/devin-cns-integration.md",
        "examples/integrations/superplane-verified-by-cns.md",
        "examples/collision-lab/devin_cross_agent_demo.py",
        "DOC-01`..`DOC-21",
        "cns_get_card_dirty_diff",
        "cns_promote_card",
        "cns_check_pr_proof",
        "cns_list_worktrees",
        "cns_worktree_status",
        "cns_finops_leaderboard",
        "cns_recall_related",
        "cns_autopilot_status",
        "cns_reflex_status",
        "cns_skills_status",
        "cns_kill_switch_trigger",
        "cns_intake_add",
        "inbox_only",
        "cns_worktree_gc",
        "cns_rewind_card",
        "cns://proof-packets",
        "cns://decisions",
        "cns://active-scope",
        "cns://finops",
        "--client devin",
        "--client opencode",
        "--client zed",
        "--client gemini-cli",
        "Default (Recommended)",
        "check_dashboard_i18n_parity()",
        "47` step-by-step operational handbooks",
        "UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md",
        "AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md",
        "COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md",
        "KNOWLEDGE_FACTORY_HANDBOOK.md",
        "WORKTREE_AND_REWIND_HANDBOOK.md",
        "TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md",
        "POWER_WORKFLOWS_HANDBOOK.md",
        "RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md",
        "AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md",
        "INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md",
        "HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md",
        "RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md",
        "SRE_AND_INCIDENT_OPS_HANDBOOK.md",
        "TRACKER_AND_CRM_BRIDGE_HANDBOOK.md",
        "PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md",
        "CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md",
        "build_verified_badge_snippet()",
        "GITHUB_STEP_SUMMARY",
        "is_epic_meta_private()",
        "sanitize_archive_entry_for_private()",
        "Agentic Nervous System Positioning, Editorial & 41-Handbook Overhaul",
        "Standard 5-Part Handbook Architecture",
        "CRM & Business Operations",
        "Smart 3-Tier Model Routing Advisory",
        "Posture-Aware Defensive Privacy, 5-Plane `audit-public`, Fast-Path Carding & Context-Budget Ratchet (`v1.9.3`",
    ):
        assert needle in knowledge, f"CNS_ASSISTANT_KNOWLEDGE.md missing {needle!r}"


def test_local_eos_chat_assistant_answers_v130_version_and_feature_queries(tmp_path: Path) -> None:
    """Local $0 EOS Chat Assistant answers v1.5.1 what's-new, badges, worktree, rewind, top, finops, proof, init, replay, trackers, fork-safety, and retry-loop queries."""
    repo = tmp_path / "assistant_v130_repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    install_mod.install(repo)
    snap = streams_mod.collect_repo_snapshot(repo, epic_mod=epic_mod)

    # 1. Version / What's New
    res_ver = cns_control.handle_chat_message(repo, snap, "What's new in EOS v1.8.0?", writable=False)
    for needle in (
        CNS_VERSION,
        "Autopilot & Safety Kernel",
        "ResultsLedger",
        "Security Audit & Cross-Seam Privacy Hardening",
        "Universal `Verified by SwarmCNS` Badges",
        "GITHUB_STEP_SUMMARY",
        "cns_worktree",
        "cns_rewind",
        "cns_top",
        "cns_finops",
        "check-privacy",
        "cns_get_card_dirty_diff",
        "devin-cloud",
        "cns_promote_card",
        "cns_check_pr_proof",
        "eos init",
        "eos replay",
        "cns://proof-packets",
        "cns://finops",
        "sentry",
        "epic.py promote",
        "DOC-01`..`DOC-21",
        "`43` readonly / `43` owner_readonly / `2` inbox_only / `20` core / `84` cos / `86` full",
        "78 Lean 4",
        "683",
        "UpstreamDriftGateMatrix.lean",
        "cns_upstream_status",
        "PreflightCoherenceGateMatrix.lean",
        "DevcontainerQaGateMatrix.lean",
        "cns_preflight_check",
        "HebbianSignalGateMatrix.lean",
        "Utility-Confirmed Hebbian GraphRAG Traversal Hardening",
        "13 TLA+",
        "cns autopilot unquarantine",
        "antigravity-swarm",
        "16` `--client` presets",
        "8` `cns://` resources",
        "cns_recall_related",
        "cns_intake_add",
        "cns",
        "plugins/agent-plugin/",
        "modules/trackers/",
        "epic.py sync",
        "ForkedSessionError",
        "reclaim.retry_loop_threshold",
        "47 operational handbooks",
        "eos guard",
        "DestructiveGuardGateMatrix.lean",
        "BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md",
        "MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md",
        "BREAKTHROUGH_DISCOVERY_HANDBOOK.md",
        "WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md",
        "QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md",
        "personas catalog",
        "backlog hygiene",
        "epic.py bulk",
        "dialectical-panel",
        "breakthrough-discovery",
        "product-onramp",
        "codex",
        "Agentic Nervous System Positioning",
        "Standard 5-Part Handbook Architecture",
        "CRM & Business Operations",
        "Smart 3-Tier Model Routing",
        "Posture-Aware Defensive Privacy",
        "eos audit-public",
        "cns_yaml_fallback.py",
        "2,712",
        "cns_followon_harvest.py",
        "execution_state",
        "release --followon",
        "v1.10.3",
        "v1.10.4",
        "design-direction-sprint",
        "product_designer",
        "design_studio",
        "POST /api/finops/ingest",
        "v1.10.2",
        "record_usage_events_batch",
        "v1.10.1",
        "epic.py find",
        "112 FAQs",
        "24` blueprints",
        "28` card templates",
        "13` optional specialist personas",
        "5` named teams",
        "4` composable starter workflows",
        "lightweight core by default",
        "wait-card",
        "push_policy",
    ):
        assert needle in res_ver["reply"], f"What's New reply missing {needle!r}: {res_ver['reply']}"

    # 2. Trackers / CRM / PII guardrails
    res_trk = cns_control.handle_chat_message(
        repo,
        snap,
        "How do Jira, Linear, Trello, Notion, and Salesforce tracker sync and PII guardrails work?",
        writable=False,
    )
    assert "CNS_ASSISTANT_KNOWLEDGE.md" in res_trk["reply"]
    assert "trackers" in res_trk["reply"].lower()
    assert "pii" in res_trk["reply"].lower()

    # 3. Conversation Forking Safety
    res_fork = cns_control.handle_chat_message(
        repo,
        snap,
        "How does Conversation Forking Safety and ForkedSessionError protect /fork sessions?",
        writable=False,
    )
    assert "CNS_ASSISTANT_KNOWLEDGE.md" in res_fork["reply"]
    assert "ForkedSessionError" in res_fork["reply"]

    # 4. Transcript Retry-Loop Stall Detection
    res_retry = cns_control.handle_chat_message(
        repo,
        snap,
        "How does transcript retry-loop stall detection and reclaim.retry_loop_threshold work?",
        writable=False,
    )
    assert "CNS_ASSISTANT_KNOWLEDGE.md" in res_retry["reply"]
    assert "retry_loop_threshold" in res_retry["reply"]

    # 5. Privacy Leak-Prevention Guardrails
    res_priv = cns_control.handle_chat_message(
        repo,
        snap,
        "How do check-privacy, privacy move, and private streams prevent leaks?",
        writable=False,
    )
    assert "CNS_ASSISTANT_KNOWLEDGE.md" in res_priv["reply"]
    assert "privacy" in res_priv["reply"].lower()

    # 6. Reclaimed Dirty Worktree Diff Viewer
    res_diff = cns_control.handle_chat_message(
        repo,
        snap,
        "How do epic.py diff and cns_get_card_dirty_diff show reclaimed dirty worktree diffs?",
        writable=False,
    )
    assert "CNS_ASSISTANT_KNOWLEDGE.md" in res_diff["reply"]
    assert "diff" in res_diff["reply"].lower()

    # 7. Cognition Devin Integration
    res_devin = cns_control.handle_chat_message(
        repo,
        snap,
        "How do Cognition Devin, devin-cloud hints, and --client devin work with EOS?",
        writable=False,
    )
    assert "CNS_ASSISTANT_KNOWLEDGE.md" in res_devin["reply"]
    assert "devin" in res_devin["reply"].lower()

    # 8. Atomic Card Promotion & Backlog Reconciliation
    res_promote = cns_control.handle_chat_message(
        repo,
        snap,
        "How do epic.py promote and stale --check-backlog handle backlog promotion?",
        writable=False,
    )
    assert "CNS_ASSISTANT_KNOWLEDGE.md" in res_promote["reply"]
    assert "promote" in res_promote["reply"].lower()

    # 9. Native /eos Slash Command Pack
    res_slash = cns_control.handle_chat_message(
        repo,
        snap,
        "What slash commands are in the /eos pack like /cns-ship and /cns-rewind?",
        writable=False,
    )
    assert "CNS_ASSISTANT_KNOWLEDGE.md" in res_slash["reply"]
    assert "/cns-ship" in res_slash["reply"]
    assert "/cns-rewind" in res_slash["reply"]

    # 10. PR Proof Packets & Cross-Model Verification Handbooks
    res_proof = cns_control.handle_chat_message(
        repo,
        snap,
        "How do PR Proof Packets and check-pr work?",
        writable=False,
    )
    assert "PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md" in res_proof["reply"]

    res_cm = cns_control.handle_chat_message(
        repo,
        snap,
        "How does Cross-Model Verification writer != auditor work?",
        writable=False,
    )
    assert "CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md" in res_cm["reply"]

    # 11. v1.9.3 Posture-Aware Privacy, audit-public & Fast-Path Carding
    res_posture = cns_control.handle_chat_message(
        repo,
        snap,
        "How do repo_posture, private_team, PRIV-06, and eos audit-public work?",
        writable=False,
    )
    assert "private_may_publish" in res_posture["reply"]
    assert "VisibilityExceptionGateMatrix.lean" in res_posture["reply"]
    assert "audit-public" in res_posture["reply"]

    res_fp = cns_control.handle_chat_message(
        repo,
        snap,
        "How do --private --auto-id fast-path carding and cns_yaml_fallback work?",
        writable=False,
    )
    assert "cns_yaml_fallback.py" in res_fp["reply"]
    assert "Fast Plumbing, Smart Thinking" in res_fp["reply"]

    # 12. v1.9.4 Model Router, External Skill Catalogs & Stream/Skeptic/Push Policy
    res_mr = cns_control.handle_chat_message(
        repo,
        snap,
        "How do eos models, OpenRouter, fallback chains, and daily USD caps work?",
        writable=False,
    )
    assert "MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md" in res_mr["reply"]
    assert "ModelRoutingBudgetGateMatrix.lean" in res_mr["reply"]

    res_ext = cns_control.handle_chat_message(
        repo,
        snap,
        "How do skills.trusted_catalogs, EXTPROP external skills, and eos personas import work?",
        writable=False,
    )
    assert "ExternalSkillAdmissionGateMatrix.lean" in res_ext["reply"]
    assert "personas import" in res_ext["reply"]

    res_sp = cns_control.handle_chat_message(
        repo,
        snap,
        "How do card_id_prefix, skeptic_policy, --override-skeptic, wait-card, and push_policy work?",
        writable=False,
    )
    assert "cns_local_streams.yaml" in res_sp["reply"]
    assert "wait-card" in res_sp["reply"]
    assert "no_push" in res_sp["reply"]

    res_opt_c = cns_control.handle_chat_message(
        repo,
        snap,
        "How do plan_gate, qa_gate, deps check, related_repos, and eos lease work?",
        writable=False,
    )
    assert "PlanAndQaGateMatrix.lean" in res_opt_c["reply"]
    assert "deps check" in res_opt_c["reply"]
    assert "related_repos" in res_opt_c["reply"]
    assert "epic.py lease" in res_opt_c["reply"]
    assert "human_review" in res_opt_c["reply"]
    assert "QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md" in res_opt_c["reply"]

    # 13. v1.10.0 Personas, Teams, Composable Workflows, Panels, Backlog Hygiene, Bulk Ops & Breakthrough Discovery
    for prompt, expected_tokens in (
        ("How do personas catalog, personas enable, teams list, and product-onramp work?", ["personas catalog", "product-onramp", "codebase_mapper", "core_delivery", "WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md"]),
        ("How do workflow plan, loop evaluate, methodology recommend, and /cns-flow work?", ["research-to-spec", "loop evaluate", "methodology", "/cns-flow"]),
        ("How do epic.py backlog hygiene and epic.py bulk work?", ["backlog hygiene", "cns_bulk.py", "PRIV-06"]),
        ("How do breakthrough-discovery and dialectical-panel work?", ["breakthrough-discovery", "dialectical-panel", "BREAKTHROUGH_DISCOVERY_HANDBOOK.md", "/cns-panel", "human_role"]),
        ("Tell me about recent releases v1.9.1 to v1.9.3", ["v1.9.3", "v1.9.2", "v1.9.1", "eos guard"]),
    ):
        r_v110 = cns_control.handle_chat_message(repo, snap, prompt, writable=False)
        assert "CNS_ASSISTANT_KNOWLEDGE.md" in r_v110["reply"]
        for tok in expected_tokens:
            assert tok.lower() in r_v110["reply"].lower(), f"Missing {tok!r} for {prompt!r}: {r_v110['reply']}"

    # 14. Multi-stream routing, cns gc --shipped / DOC-21, compact core MCP profile & cns_extensions SPI
    res_route = cns_control.handle_chat_message(
        repo,
        snap,
        "How do multi-stream routing, cns_routing.yaml, cns intake routes, and render-worker work?",
        writable=False,
    )
    for tok in ("cns_routing.py", "cns_routing.yaml", "cns intake routes", "cns intake render-worker", "IntakeRoutingGateMatrix.lean"):
        assert tok.lower() in res_route["reply"].lower(), f"Missing {tok!r}: {res_route['reply']}"

    res_gc = cns_control.handle_chat_message(
        repo,
        snap,
        "How do cns gc --shipped, DOC-21, and cns doctor --fix work?",
        writable=False,
    )
    for tok in ("cns_gc.py", "DOC-21", "cns gc --shipped", "never deletes files", "cns doctor --fix"):
        assert tok.lower() in res_gc["reply"].lower(), f"Missing {tok!r}: {res_gc['reply']}"

    res_core_ext = cns_control.handle_chat_message(
        repo,
        snap,
        "How do the core MCP profile, cns-mcp, and cns_extensions SPI work?",
        writable=False,
    )
    for tok in ("CORE_PROFILE_TOOLS", "20", "43/43/2/20/84/86", "cns_card_status", "cns_extensions", "HUMAN_ONLY_ESCAPE_TOOLS"):
        assert tok.lower() in res_core_ext["reply"].lower(), f"Missing {tok!r}: {res_core_ext['reply']}"

    res_housekeep = cns_control.handle_chat_message(
        repo,
        snap,
        "How does cns housekeep self-housekeeping work?",
        writable=False,
    )
    for tok in (
        "cns_housekeep.py",
        "HousekeepActionGateMatrix.lean",
        "576",
        "cns_housekeep_plan",
        "cns_housekeep_run",
        "43/43/2/20/84/86",
    ):
        assert tok.lower() in res_housekeep["reply"].lower(), f"Missing {tok!r}: {res_housekeep['reply']}"

    res_v223 = cns_control.handle_chat_message(
        repo,
        snap,
        "How do cns ambient conflict resolution and cns openapi governed API calls work in v2.2.3?",
        writable=False,
    )
    for tok in (
        "cns_ambient.py",
        "cns_openapi.py",
        "cns_ambient_status",
        "cns_ambient_conflict_resolve",
        "cns_openapi_list",
        "cns_openapi_call",
        "CnsAmbientConflictArbiter.tla",
        "AmbientConflictGateMatrix.lean",
        "OpenApiCallGateMatrix.lean",
    ):
        assert tok.lower() in res_v223["reply"].lower(), f"Missing {tok!r}: {res_v223['reply']}"

    res_chain = cns_control.handle_chat_message(
        repo,
        snap,
        "How do cns chain background swarm chains work in v2.3.0?",
        writable=False,
    )
    for tok in ("cns_chain.py", "cns chain", "max_concurrent", "chain-sidecar", "cns_chain_status"):
        assert tok.lower() in res_chain["reply"].lower(), f"Missing {tok!r}: {res_chain['reply']}"

    res_followon = cns_control.handle_chat_message(
        repo,
        snap,
        "How does cns followon durable follow-on tracking work?",
        writable=False,
    )
    for tok in ("cns_followon.py", ".cns-board/followons.json", "cns followon", "cns_followon_add", "cns_followon_resolve"):
        assert tok.lower() in res_followon["reply"].lower(), f"Missing {tok!r}: {res_followon['reply']}"

    res_vert = cns_control.handle_chat_message(
        repo,
        snap,
        "What are the 5 non-engineering vertical starter blueprints?",
        writable=False,
    )
    for tok in ("solo-founder", "research-desk", "agency-multi-client", "operations-triage", "growth-and-content", "--apply-streams"):
        assert tok.lower() in res_vert["reply"].lower(), f"Missing {tok!r}: {res_vert['reply']}"

    res_strat = cns_control.handle_chat_message(
        repo,
        snap,
        "How does local-only cns digest --strategy work?",
        writable=False,
    )
    for tok in ("cns digest --strategy", "STRATEGY_BRIEF.md", "cns_strategy_digest", "PRIV-06"):
        assert tok.lower() in res_strat["reply"].lower(), f"Missing {tok!r}: {res_strat['reply']}"

    res_upstream = cns_control.handle_chat_message(
        repo,
        snap,
        "How does cns upstream drift radar work?",
        writable=False,
    )
    for tok in (
        "cns_upstream.py",
        "cns upstream init",
        "enabled: false",
        "checked_clean",
        "validate_owned_adapters()",
        "UpstreamDriftGateMatrix.lean",
        "cns_upstream_status",
        "43/43/2/20/84/86",
        "47 operational handbooks",
    ):
        assert tok.lower() in res_upstream["reply"].lower(), f"Missing {tok!r}: {res_upstream['reply']}"


def test_assistant_knowledge_and_chat_cover_privacy_hook_and_audit_hardening(tmp_path: Path) -> None:
    """KB + local $0 assistant document blob hooks, redaction, PRIV-05 parsing, strict audits and age scrubbing."""
    knowledge = (FRAMEWORK / "CNS_ASSISTANT_KNOWLEDGE.md").read_text(encoding="utf-8")
    for needle in (
        "CARD_RELATION_METADATA_KEYS",
        "--staged-blobs",
        "--pushed-refs-stdin",
        "--pushed-fallback-head",
        "--redact-findings",
        "private-ref:<sha8>",
        "--allow-truncated-history",
        "normalize_visibility_fail_closed",
        "AGE-SECRET-KEY-PQ-1",
        "git lfs pre-push",
        "Helm",
    ):
        assert needle in knowledge, f"CNS_ASSISTANT_KNOWLEDGE.md missing {needle!r}"

    repo = tmp_path / "assistant_privacy_repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    install_mod.install(repo)
    snap = streams_mod.collect_repo_snapshot(repo, epic_mod=epic_mod)
    res = cns_control.handle_chat_message(
        repo,
        snap,
        "How do --staged-blobs, --redact-findings and audit-public --allow-truncated-history work?",
        writable=False,
    )
    reply = res["reply"]
    for tok in (CNS_VERSION, "--pushed-refs-stdin", "git lfs pre-push", "private-ref:<sha8>", "P1", "AGE-SECRET-KEY"):
        assert tok in reply, f"Missing {tok!r}: {reply}"
    assert "EOS v" not in reply
