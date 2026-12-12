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

import eos_control  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams as streams_mod  # noqa: E402
from eos_version import EOS_VERSION  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def test_assistant_knowledge_contains_v130_surfaces() -> None:
    """EOS_ASSISTANT_KNOWLEDGE.md stays synchronized with EOS_VERSION and v1.10.4 capabilities."""
    assert EOS_VERSION == "1.10.4"
    knowledge = (FRAMEWORK / "EOS_ASSISTANT_KNOWLEDGE.md").read_text(encoding="utf-8")
    for needle in (
        f"**EOS Version:** `{EOS_VERSION}`",
        "epic-operating-system",
        "plugins/agent-plugin/",
        "modules/trackers/",
        "modules/autopilot/",
        "epic.py sync",
        "epic.py dispatch",
        "epic.py acp serve",
        "epic.py intake",
        "ForkedSessionError",
        "reclaim.retry_loop_threshold",
        "63 Lean 4 modules with `550` public theorems",
        "RemoteCasLeaseGateMatrix.lean",
        "ForkContributorClaimGateMatrix.lean",
        "PlanAndQaGateMatrix.lean",
        "EOSRemoteCasLease.tla",
        "framework/eos_remote_leases.py",
        "framework/eos_plan_gate.py",
        "framework/eos_digest.py",
        "framework/eos_deps.py",
        "epic.py plan-gate",
        "epic.py qa-gate",
        "epic.py deps check",
        "epic.py lease",
        "related_repos",
        "VisibilityExceptionGateMatrix.lean",
        "ModelRoutingBudgetGateMatrix.lean",
        "ExternalSkillAdmissionGateMatrix.lean",
        "repo_private_streams_always_stripped",
        "framework/eos_llm_router.py",
        "framework/eos_secret_patterns.py",
        "framework/eos_publish_audit.py",
        "framework/eos_yaml_fallback.py",
        "epic.py audit-public",
        "epic.py wait-card",
        "PRIV-06",
        "private_may_publish",
        "private_team",
        "2,388",
        "epic.py find",
        "GET /api/doctor/notice",
        "repo_scan_scope",
        "fast_filed",
        "unclaimed_watchdog_anchor",
        "102` Q&A",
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
        "eos_card_guard.py",
        "docs_sync",
        "ac-format gherkin",
        "--kind consult",
        "docs/REPO_MAP.md",
        "28` card templates",
        "19` loop blueprints",
        "4` composable & bounded-recursive starter workflows",
        "5` named agent teams",
        "13` optional specialist personas",
        "evaluator-optimizer",
        "eos_models_status",
        "eos_skills_catalog_search",
        "eos_skills_propose_external",
        "openWorldHint",
        "structuredContent",
        "RL-01`..`RL-10",
        "DestructiveGuardGateMatrix.lean",
        "framework/eos_guard.py",
        "framework/eos_service.py",
        "framework/eos_rollback.py",
        "BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md",
        "eos_card_archive",
        "eos_email_process_owner",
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
        "EOSWorktreeRewind.tla",
        "EOSAutopilotKillSwitch.tla",
        "EOSStaleLockRace.tla",
        "framework/eos_privacy.py",
        "framework/eos_diff.py",
        "framework/eos_backlog.py",
        "framework/eos_proof.py",
        "framework/eos_init.py",
        "framework/eos_replay.py",
        "framework/eos_clients.py",
        "framework/eos_worktree.py",
        "framework/eos_rewind.py",
        "framework/eos_finops.py",
        "framework/eos_finops_parsers.py",
        "framework/eos_top.py",
        "framework/eos_autopilot_kernel.py",
        "framework/eos_reflex.py",
        "framework/eos_skills.py",
        "framework/eos_acp.py",
        "framework/eos_intake.py",
        "framework/eos_factory.py",
        "framework/eos_mandates.py",
        "framework/eos_remote_transport.py",
        "framework/eos_v19_gates.py",
        "framework/eos_cross_repo.py",
        "framework/eos_control_loops.py",
        "framework/eos_methodologies.py",
        "framework/eos_human_wait.py",
        "framework/eos_mcp_http.py",
        "framework/eos_card_lifecycle.py",
        "framework/eos_email_cos.py",
        "modules/trackers/observability.py",
        "examples/integrations/devin-eos-integration.md",
        "examples/integrations/superplane-verified-by-eos.md",
        "examples/collision-lab/devin_cross_agent_demo.py",
        "DOC-01`..`DOC-19",
        "eos_get_card_dirty_diff",
        "eos_promote_card",
        "eos_check_pr_proof",
        "eos_list_worktrees",
        "eos_worktree_status",
        "eos_finops_leaderboard",
        "eos_recall_related",
        "eos_autopilot_status",
        "eos_reflex_status",
        "eos_skills_status",
        "eos_kill_switch_trigger",
        "eos_intake_add",
        "inbox_only",
        "eos_worktree_gc",
        "eos_rewind_card",
        "eos://proof-packets",
        "eos://decisions",
        "eos://active-scope",
        "eos://finops",
        "--client devin",
        "--client opencode",
        "--client zed",
        "--client gemini-cli",
        "Default (Recommended)",
        "check_dashboard_i18n_parity()",
        "45` step-by-step operational handbooks",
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
        assert needle in knowledge, f"EOS_ASSISTANT_KNOWLEDGE.md missing {needle!r}"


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
    res_ver = eos_control.handle_chat_message(repo, snap, "What's new in EOS v1.8.0?", writable=False)
    for needle in (
        EOS_VERSION,
        "Autopilot & Safety Kernel",
        "ResultsLedger",
        "Security Audit & Cross-Seam Privacy Hardening",
        "Universal `Verified by EOS` Badges",
        "GITHUB_STEP_SUMMARY",
        "eos_worktree",
        "eos_rewind",
        "eos_top",
        "eos_finops",
        "check-privacy",
        "eos_get_card_dirty_diff",
        "devin-cloud",
        "eos_promote_card",
        "eos_check_pr_proof",
        "eos init",
        "eos replay",
        "eos://proof-packets",
        "eos://finops",
        "sentry",
        "epic.py promote",
        "DOC-01`..`DOC-19",
        "`33` readonly / `33` owner_readonly / `1` inbox_only / `67` cos / `69` full",
        "63 Lean 4",
        "550",
        "10 TLA+",
        "16` `--client` presets",
        "8` `eos://` resources",
        "eos_recall_related",
        "eos_intake_add",
        "epic-operating-system",
        "plugins/agent-plugin/",
        "modules/trackers/",
        "epic.py sync",
        "ForkedSessionError",
        "reclaim.retry_loop_threshold",
        "45 operational handbooks",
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
        "eos_yaml_fallback.py",
        "2,393",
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
        "102 FAQs",
        "19` blueprints",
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
    res_trk = eos_control.handle_chat_message(
        repo,
        snap,
        "How do Jira, Linear, Trello, Notion, and Salesforce tracker sync and PII guardrails work?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_trk["reply"]
    assert "trackers" in res_trk["reply"].lower()
    assert "pii" in res_trk["reply"].lower()

    # 3. Conversation Forking Safety
    res_fork = eos_control.handle_chat_message(
        repo,
        snap,
        "How does Conversation Forking Safety and ForkedSessionError protect /fork sessions?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_fork["reply"]
    assert "ForkedSessionError" in res_fork["reply"]

    # 4. Transcript Retry-Loop Stall Detection
    res_retry = eos_control.handle_chat_message(
        repo,
        snap,
        "How does transcript retry-loop stall detection and reclaim.retry_loop_threshold work?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_retry["reply"]
    assert "retry_loop_threshold" in res_retry["reply"]

    # 5. Privacy Leak-Prevention Guardrails
    res_priv = eos_control.handle_chat_message(
        repo,
        snap,
        "How do check-privacy, privacy move, and private streams prevent leaks?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_priv["reply"]
    assert "privacy" in res_priv["reply"].lower()

    # 6. Reclaimed Dirty Worktree Diff Viewer
    res_diff = eos_control.handle_chat_message(
        repo,
        snap,
        "How do epic.py diff and eos_get_card_dirty_diff show reclaimed dirty worktree diffs?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_diff["reply"]
    assert "diff" in res_diff["reply"].lower()

    # 7. Cognition Devin Integration
    res_devin = eos_control.handle_chat_message(
        repo,
        snap,
        "How do Cognition Devin, devin-cloud hints, and --client devin work with EOS?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_devin["reply"]
    assert "devin" in res_devin["reply"].lower()

    # 8. Atomic Card Promotion & Backlog Reconciliation
    res_promote = eos_control.handle_chat_message(
        repo,
        snap,
        "How do epic.py promote and stale --check-backlog handle backlog promotion?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_promote["reply"]
    assert "promote" in res_promote["reply"].lower()

    # 9. Native /eos Slash Command Pack
    res_slash = eos_control.handle_chat_message(
        repo,
        snap,
        "What slash commands are in the /eos pack like /eos-ship and /eos-rewind?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_slash["reply"]
    assert "/eos-ship" in res_slash["reply"]
    assert "/eos-rewind" in res_slash["reply"]

    # 10. PR Proof Packets & Cross-Model Verification Handbooks
    res_proof = eos_control.handle_chat_message(
        repo,
        snap,
        "How do PR Proof Packets and check-pr work?",
        writable=False,
    )
    assert "PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md" in res_proof["reply"]

    res_cm = eos_control.handle_chat_message(
        repo,
        snap,
        "How does Cross-Model Verification writer != auditor work?",
        writable=False,
    )
    assert "CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md" in res_cm["reply"]

    # 11. v1.9.3 Posture-Aware Privacy, audit-public & Fast-Path Carding
    res_posture = eos_control.handle_chat_message(
        repo,
        snap,
        "How do repo_posture, private_team, PRIV-06, and eos audit-public work?",
        writable=False,
    )
    assert "private_may_publish" in res_posture["reply"]
    assert "VisibilityExceptionGateMatrix.lean" in res_posture["reply"]
    assert "audit-public" in res_posture["reply"]

    res_fp = eos_control.handle_chat_message(
        repo,
        snap,
        "How do --private --auto-id fast-path carding and eos_yaml_fallback work?",
        writable=False,
    )
    assert "eos_yaml_fallback.py" in res_fp["reply"]
    assert "Fast Plumbing, Smart Thinking" in res_fp["reply"]

    # 12. v1.9.4 Model Router, External Skill Catalogs & Stream/Skeptic/Push Policy
    res_mr = eos_control.handle_chat_message(
        repo,
        snap,
        "How do eos models, OpenRouter, fallback chains, and daily USD caps work?",
        writable=False,
    )
    assert "MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md" in res_mr["reply"]
    assert "ModelRoutingBudgetGateMatrix.lean" in res_mr["reply"]

    res_ext = eos_control.handle_chat_message(
        repo,
        snap,
        "How do skills.trusted_catalogs, EXTPROP external skills, and eos personas import work?",
        writable=False,
    )
    assert "ExternalSkillAdmissionGateMatrix.lean" in res_ext["reply"]
    assert "personas import" in res_ext["reply"]

    res_sp = eos_control.handle_chat_message(
        repo,
        snap,
        "How do card_id_prefix, skeptic_policy, --override-skeptic, wait-card, and push_policy work?",
        writable=False,
    )
    assert "eos_local_streams.yaml" in res_sp["reply"]
    assert "wait-card" in res_sp["reply"]
    assert "no_push" in res_sp["reply"]

    res_opt_c = eos_control.handle_chat_message(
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
        ("How do workflow plan, loop evaluate, methodology recommend, and /eos-flow work?", ["research-to-spec", "loop evaluate", "methodology", "/eos-flow"]),
        ("How do epic.py backlog hygiene and epic.py bulk work?", ["backlog hygiene", "eos_bulk.py", "PRIV-06"]),
        ("How do breakthrough-discovery and dialectical-panel work?", ["breakthrough-discovery", "dialectical-panel", "BREAKTHROUGH_DISCOVERY_HANDBOOK.md", "/eos-panel", "human_role"]),
        ("Tell me about recent releases v1.9.1 to v1.9.3", ["v1.9.3", "v1.9.2", "v1.9.1", "eos guard"]),
    ):
        r_v110 = eos_control.handle_chat_message(repo, snap, prompt, writable=False)
        assert "EOS_ASSISTANT_KNOWLEDGE.md" in r_v110["reply"]
        for tok in expected_tokens:
            assert tok.lower() in r_v110["reply"].lower(), f"Missing {tok!r} for {prompt!r}: {r_v110['reply']}"
