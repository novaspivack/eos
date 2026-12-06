"""Unit and adversarial security tests for ``framework/eos_orchestrator.py``."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_orchestrator  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("EOS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _make_repo(
    tmp_path: Path,
    name: str,
    *,
    multi_user: bool = False,
    orchestrator_yaml: str = "",
    with_epic: bool = True,
) -> tuple[Path, epic_mod.Epic | None]:
    repo = tmp_path / name
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "a.py").write_text("A = 1\n", encoding="utf-8")
    (repo / "src" / "b.py").write_text("B = 2\n", encoding="utf-8")
    (repo / "tests").mkdir(parents=True, exist_ok=True)
    (repo / "tests" / "test_a.py").write_text("def test_ok(): assert True\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice Leader")
    _git(repo, "config", "user.email", "alice@example.com")
    install_mod.install(repo)

    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    extra_blocks: list[str] = []
    if multi_user:
        extra_blocks.append(
            "\n".join(
                [
                    "team:",
                    "  mode: multi_user",
                    "  leader: alice",
                    "  messaging_policy: all_authorized",
                    "  require_signed_board: false",
                    "  members:",
                    "    - uid: alice",
                    "      handle: alice",
                    "      role: leader",
                    "      git_emails: [alice@example.com]",
                    "    - uid: bob",
                    "      handle: bob",
                    "      role: member",
                    "      git_emails: [bob@example.com]",
                ]
            )
        )
    if orchestrator_yaml:
        extra_blocks.append(orchestrator_yaml.strip())
    if extra_blocks:
        cfg_path.write_text(
            cfg_path.read_text(encoding="utf-8").rstrip() + "\n\n" + "\n\n".join(extra_blocks) + "\n",
            encoding="utf-8",
        )

    ep: epic_mod.Epic | None = None
    if with_epic:
        ep_dir = repo / "specs" / "EPIC_001_ORC"
        epic_mod.init_epic(ep_dir, "EPIC_001_ORC", "Orchestrator Test Epic", scope="Test orchestrator flows")
        ep = epic_mod.load_epic(ep_dir)

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, ep


# ---------------------------------------------------------------------------
# 1. Defaults, kill-switch & zero-overhead solo mode
# ---------------------------------------------------------------------------


def test_tool_agnostic_defaults_and_kill_switch(tmp_path: Path) -> None:
    solo_repo, _ = _make_repo(tmp_path, "solo_default", multi_user=False)
    solo_pol = eos_orchestrator.effective_policy(solo_repo)
    assert solo_pol["mode"] == "solo"
    assert solo_pol["enabled"] is False

    solo_tick = eos_orchestrator.orchestrator_tick(solo_repo)
    assert solo_tick["ok"] is True
    assert solo_tick["enabled"] is False
    assert solo_tick["zero_overhead"] is True
    assert solo_tick["actions"] == []

    # 1-line opt-in in solo mode
    solo_optin, _ = _make_repo(
        tmp_path,
        "solo_optin",
        multi_user=False,
        orchestrator_yaml="orchestrator:\n  enabled: true",
    )
    opt_pol = eos_orchestrator.effective_policy(solo_optin)
    assert opt_pol["enabled"] is True
    assert eos_orchestrator.orchestrator_tick(solo_optin)["zero_overhead"] is False

    # multi_user defaults enabled: true
    mu_repo, _ = _make_repo(tmp_path, "mu_default", multi_user=True)
    mu_pol = eos_orchestrator.effective_policy(mu_repo)
    assert mu_pol["mode"] == "multi_user"
    assert mu_pol["enabled"] is True

    # 1-switch kill-switch in multi_user mode
    mu_killed, _ = _make_repo(
        tmp_path,
        "mu_killed",
        multi_user=True,
        orchestrator_yaml="orchestrator:\n  enabled: false",
    )
    killed_pol = eos_orchestrator.effective_policy(mu_killed)
    assert killed_pol["enabled"] is False
    assert eos_orchestrator.orchestrator_tick(mu_killed)["zero_overhead"] is True


# ---------------------------------------------------------------------------
# 2. Monotonic Policy Inheritance (Master -> Parent -> Project) & Escapes
# ---------------------------------------------------------------------------


def test_monotonic_policy_inheritance_and_unconditional_human_escape_clamping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    master_file = tmp_path / "custom_master_policy.yaml"
    master_file.write_text(
        "\n".join(
            [
                "enabled: true",
                "max_escalation_depth: 2",
                "authority_matrix:",
                "  stale_claim_reclaim: decide_and_notify",
                "  worktree_merge_order: decide_and_notify",
                "  scope_change: decide_and_notify",
                "  team_kick: auto_decide",  # Even Master cannot unlock Root Human Escape!
                "  accept-application: auto_decide",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(master_file))

    parent_repo, _ = _make_repo(
        tmp_path,
        "parent_prog",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  leader_type: agent",
                "  leader_id: program-orch",
                "  max_escalation_depth: 5",  # Attempts to widen beyond Master (2)
                "  authority_matrix:",
                "    worktree_merge_order: escalate_and_wait",  # Parent tightens
                "    stale_claim_reclaim: auto_decide",  # Parent attempts to widen beyond Master
            ]
        ),
        with_epic=False,
    )

    child_repo, _ = _make_repo(
        tmp_path,
        "child_sub",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  leader_type: agent",
                f"  parent_repo: {parent_repo}",
                "  escalation_target: parent_orchestrator",
                "  authority_matrix:",
                "    stale_claim_reclaim: auto_decide",  # Attempts to widen beyond Master (decide_and_notify)
                "    worktree_merge_order: auto_decide",  # Attempts to widen beyond Parent (escalate_and_wait)
                "    priority_tiebreak: decide_and_notify",  # Tightens legitimately
                "    team_leave: auto_decide",  # Attempts to unlock Root Human Escape
                "    decline-application: auto_decide",
            ]
        ),
        with_epic=False,
    )

    pol = eos_orchestrator.effective_policy(child_repo)
    assert pol["max_escalation_depth"] == 2  # Monotonically bounded by Master
    mat = pol["authority_matrix"]
    assert mat["stale_claim_reclaim"] == "decide_and_notify"  # Cannot widen beyond Master
    assert mat["worktree_merge_order"] == "escalate_and_wait"  # Cannot widen beyond Parent
    assert mat["priority_tiebreak"] == "decide_and_notify"  # Child tightened validly
    assert mat["scope_change"] == "decide_and_notify"  # Inherited from Master ceiling
    # Root Human Escapes NEVER widen even if Master or Child sets auto_decide
    for esc in (
        "team_kick",
        "team_leave",
        "accept_application",
        "decline_application",
        "trust_revoke",
        "allow_unsandboxed",
        "override_quota",
        "destructive_delete",
        "external_spend",
    ):
        assert eos_orchestrator.action_authority(pol, esc) == "escalate_and_wait"
    assert pol["clamped_overrides"], "Expected clamp audit entries for attempted widenings"


# ---------------------------------------------------------------------------
# 3. Recursive Hierarchical Tree, Cycle Detection & Depth Termination
# ---------------------------------------------------------------------------


def test_recursive_tree_parent_resolution_bubbling_and_escape_bypass(tmp_path: Path) -> None:
    root_repo, _ = _make_repo(
        tmp_path,
        "root_human_repo",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  leader_type: human",
                "  leader_id: alice",
                "  escalation_target: human",
            ]
        ),
    )
    prog_repo, _ = _make_repo(
        tmp_path,
        "program_agent_repo",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  leader_type: agent",
                "  leader_id: program-orch",
                f"  parent_repo: {root_repo}",
                "  parent_channel: board",
                "  parent_agent_id: alice",
                "  escalation_target: parent_orchestrator",
                "  authority_matrix:",
                "    stale_claim_reclaim: auto_decide",
                "    semantic_merge_tie: escalate_and_wait",
            ]
        ),
    )
    leaf_repo, _ = _make_repo(
        tmp_path,
        "leaf_swarm_repo",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  leader_type: agent",
                "  leader_id: leaf-orch",
                f"  parent_repo: {prog_repo}",
                "  parent_channel: board",
                "  parent_agent_id: program-orch",
                "  escalation_target: parent_orchestrator",
                "  authority_matrix:",
                "    stale_claim_reclaim: escalate_and_wait",  # Leaf tightened -> escalates to parent
            ]
        ),
    )

    # Case A: Parent agent resolves action within its own effective ceiling
    res_parent = eos_orchestrator.route_escalation(
        leaf_repo,
        "stale_claim_reclaim",
        reason="Leaf tightened reclaim; parent agent handles it",
    )
    assert res_parent["final_target"] == "parent_orchestrator"
    assert res_parent["resolved"] is True
    assert res_parent["resolved_by"] == "program-orch"
    assert res_parent["authority_used"] == "auto_decide"
    assert res_parent["depth"] == 1

    # Case B: Action above parent ceiling bubbles up to Root Human Owner Inbox
    res_bubble = eos_orchestrator.route_escalation(
        leaf_repo,
        "semantic_merge_tie",
        reason="Semantic architecture tie",
        epic="EPIC_001_ORC",
        deliver=True,
    )
    assert res_bubble["final_target"] == "root_human"
    assert res_bubble["resolved"] is False
    assert res_bubble["termination_reason"] == "parent_is_human_leader"
    assert len(res_bubble["escalation_chain"]) == 4  # leaf -> prog -> root -> root_human

    # Case C: Non-delegable Root Human Escape bypasses ALL intermediate agents straight to Root Human
    for esc_name in ("accept-application", "decline-application", "team leave", "team kick", "trust revoke", "allow-unsandboxed"):
        res_esc = eos_orchestrator.route_escalation(leaf_repo, esc_name, reason="Security action")
        assert res_esc["final_target"] == "root_human"
        assert res_esc["bypassed_intermediate_agents"] is True
        assert res_esc["non_delegable_escape"] is True
        assert res_esc["depth"] == 0
        assert res_esc["escalation_chain"] == [str(leaf_repo.resolve()), "root_human"]


def test_recursive_cycle_detection_and_max_depth_termination(tmp_path: Path) -> None:
    # Cycle: repo_a -> repo_b -> repo_a
    repo_a, _ = _make_repo(tmp_path, "cycle_a", multi_user=True)
    repo_b, _ = _make_repo(
        tmp_path,
        "cycle_b",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  leader_type: agent",
                "  leader_id: orch-b",
                f"  parent_repo: {repo_a}",
                "  escalation_target: parent_orchestrator",
            ]
        ),
    )
    cfg_a = repo_a / "eos" / "eos_repo_config.yaml"
    cfg_a.write_text(
        cfg_a.read_text(encoding="utf-8")
        + f"\norchestrator:\n  enabled: true\n  leader_type: agent\n  leader_id: orch-a\n  parent_repo: {repo_b}\n  escalation_target: parent_orchestrator\n",
        encoding="utf-8",
    )

    cyc_res = eos_orchestrator.route_escalation(repo_a, "semantic_merge_tie", reason="Cycle test")
    assert cyc_res["final_target"] == "root_human"
    assert cyc_res["cycle_detected"] is True
    assert cyc_res["termination_reason"] == "cycle_detected"

    # Depth cap termination: 4 agent hops with max_escalation_depth: 2
    nodes: list[Path] = []
    prev: Path | None = None
    for idx in range(4):
        parent_block = (
            f"  parent_repo: {prev}\n  escalation_target: parent_orchestrator\n"
            if prev is not None
            else "  escalation_target: human\n"
        )
        r, _ = _make_repo(
            tmp_path,
            f"depth_node_{idx}",
            multi_user=True,
            orchestrator_yaml=(
                "orchestrator:\n"
                "  enabled: true\n"
                "  leader_type: agent\n"
                f"  leader_id: orch-{idx}\n"
                "  max_escalation_depth: 2\n"
                + parent_block
            ),
        )
        nodes.append(r)
        prev = r

    depth_res = eos_orchestrator.route_escalation(nodes[-1], "semantic_merge_tie", reason="Too deep")
    assert depth_res["final_target"] == "root_human"
    assert depth_res["depth_limit_reached"] is True
    assert depth_res["termination_reason"] == "max_escalation_depth_exceeded"
    assert depth_res["depth"] == 2


# ---------------------------------------------------------------------------
# 4. Conflict Adjudication (Deterministic vs Semantic Tie)
# ---------------------------------------------------------------------------


def test_deterministic_and_semantic_worktree_conflict_adjudication(tmp_path: Path) -> None:
    repo, ep = _make_repo(tmp_path, "adj_repo", multi_user=True)
    assert ep is not None

    epic_mod.new_card(
        ep, "S1-01", "Foundation API", "S1",
        scope="Build core API", owns_paths=["src/a.py"], priority=2, created_by="alice",
    )
    epic_mod.new_card(
        ep, "S1-02", "Consumer feature", "S1",
        depends_on=["S1-01"], scope="Use core API", owns_paths=["src/a.py"], priority=0, created_by="alice",
    )
    epic_mod.claim_card(ep, "S1-01", agent="ag-1", branch="feat/s1-01", owns_paths=["src/a.py"], allow_overlap=True)
    epic_mod.claim_card(ep, "S1-02", agent="ag-2", branch="feat/s1-02", owns_paths=["src/a.py"], allow_overlap=True)

    # 1. Dependency order beats priority (S1-01 lands before S1-02 even though S1-02 has priority=0)
    res_dep = eos_orchestrator.adjudicate_conflict(repo, apply=True)
    assert res_dep["status"] == "adjudicated"
    assert res_dep["winner"]["card_id"] == "S1-01"
    assert res_dep["runner_up"]["card_id"] == "S1-02"
    assert res_dep["directive"]["posted"] is True
    assert "git rebase feat/s1-01" in res_dep["directive"]["rebase_command"]

    # Verify directive posted on board
    msgs = eos_board.read_messages(repo, for_agent="ag-2")
    assert any(m.get("kind") == "directive" and "S1-01" in m.get("message", "") for m in msgs)

    # 2. Blast radius & claim age tie-breaks
    res_blast = eos_orchestrator.adjudicate_conflict(
        repo,
        candidates=[
            {"card_id": "C-BIG", "agent": "ag-1", "branch": "feat/big", "priority": 1, "diff_blast_radius": 250, "claimed_at": "2026-12-06T08:00:00Z", "owns_paths": ["src/a.py"]},
            {"card_id": "C-SMALL", "agent": "ag-2", "branch": "feat/small", "priority": 1, "diff_blast_radius": 12, "claimed_at": "2026-12-06T09:00:00Z", "owns_paths": ["src/a.py"]},
        ],
    )
    assert res_blast["status"] == "adjudicated"
    assert res_blast["winner"]["card_id"] == "C-SMALL"

    # 3. Semantic merge tie escalates upward without guessing a winner
    res_sem = eos_orchestrator.adjudicate_conflict(
        repo,
        candidates=[
            {"card_id": "C-1", "agent": "ag-1", "branch": "feat/arch-a", "priority": 1, "diff_blast_radius": 20, "claimed_at": "2026-12-06T08:00:00Z", "owns_paths": ["src/a.py"], "semantic_conflict": True},
            {"card_id": "C-2", "agent": "ag-2", "branch": "feat/arch-b", "priority": 1, "diff_blast_radius": 20, "claimed_at": "2026-12-06T08:00:00Z", "owns_paths": ["src/a.py"], "semantic_conflict": True},
        ],
        apply=True,
    )
    assert res_sem["status"] == "escalated"
    assert res_sem["semantic_tie"] is True
    assert res_sem["winner"] is None
    assert res_sem["escalation"]["final_target"] == "root_human"


# ---------------------------------------------------------------------------
# 5. Skeptic QA Audit & Circuit-Breaker Auto-Pause
# ---------------------------------------------------------------------------


def test_skeptic_qa_flags_and_reopens_corner_cut_done_cards(tmp_path: Path) -> None:
    repo, ep = _make_repo(tmp_path, "skeptic_repo", multi_user=True)
    assert ep is not None

    # Clean done card
    epic_mod.new_card(
        ep, "S1-01", "Properly verified card", "S1",
        evidence=["tests/test_a.py"],
        scope="Implement feature",
        acceptance="All unit tests pass cleanly.",
        created_by="alice",
    )
    epic_mod.set_status(ep, "S1-01", "done", note="Verified pytest tests/test_a.py passed (exit 0).")

    # Corner-cut done card: missing evidence, unchecked box, open remaining, no test run
    epic_mod.new_card(
        ep, "S1-02", "Corner cut card", "S1",
        evidence=["src/missing_artifact.py"],
        scope="Shortcut implementation",
        acceptance="- [ ] Verify integration suite",
        created_by="alice",
    )
    epic_mod.set_status(ep, "S1-02", "done", note="Finished quickly.")

    dry = eos_orchestrator.skeptic_audit(repo, epic="EPIC_001_ORC", apply=False)
    assert dry["audited_count"] == 2
    assert dry["flagged_count"] == 1
    assert dry["findings"][0]["card_id"] == "S1-02"
    codes = {d["code"] for d in dry["findings"][0]["defects"]}
    assert {"missing_evidence_artifact", "unchecked_acceptance_box", "missing_test_run_record"} <= codes

    applied = eos_orchestrator.skeptic_audit(repo, epic="EPIC_001_ORC", apply=True)
    assert len(applied["reopened_cards"]) == 1
    assert applied["reopened_cards"][0]["card_id"] == "S1-02"
    assert len(applied["bug_cards_created"]) == 1

    reopened = epic_mod.parse_card(ep.work / "S1-02.md")
    assert reopened.status == "todo"
    assert "Skeptic QA reopened card" in reopened.body
    good = epic_mod.parse_card(ep.work / "S1-01.md")
    assert good.status == "done"


def test_watchdog_tick_circuit_breaker_auto_pause_and_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, _ = _make_repo(tmp_path, "cb_repo", multi_user=True)

    tick_plan = eos_orchestrator.orchestrator_tick(
        repo,
        apply=True,
        signals={"ci_failures": 4, "protected_path_edits": ["eos/eos_repo_config.yaml"]},
        by="alice",
    )
    assert tick_plan["enabled"] is True
    assert tick_plan["circuit_breakers"]["tripped"] is True
    assert any("consecutive_ci_failures" in r for r in tick_plan["circuit_breakers"]["reasons"])
    assert any("protected_path_edits" in r for r in tick_plan["circuit_breakers"]["reasons"])

    ctrl = eos_board.get_control_state(repo)
    assert ctrl["paused"] is True
    assert "Circuit Breaker" in ctrl["reason"]

    # Verify CLI commands: status, policy, tick, adjudicate, skeptic
    for cmd_args in (
        ["orchestrator", "status", "--repo", str(repo), "--json"],
        ["orchestrator", "policy", "--repo", str(repo), "--json"],
        ["orchestrator", "tick", "--repo", str(repo), "--json"],
        ["orchestrator", "adjudicate", "--repo", str(repo), "--json"],
        ["orchestrator", "skeptic", "--repo", str(repo), "--json"],
    ):
        rc = epic_mod.main(cmd_args)
        assert rc == 0
        parsed = json.loads(capsys.readouterr().out)
        assert parsed["ok"] is True


# ---------------------------------------------------------------------------
# 6. Adversarial Regressions (P0-4, P1-12)
# ---------------------------------------------------------------------------


def test_multi_hop_recursive_parent_ceiling_and_cycle_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3+ level tree (Root -> Domain -> Leaf) enforces Root's ceiling and kill-switch."""
    # Case A: Root kill-switch enabled: false propagates through Domain to Leaf
    root_killed, _ = _make_repo(
        tmp_path,
        "mh_root_killed",
        multi_user=True,
        orchestrator_yaml="orchestrator:\n  enabled: false\n  escalation_target: human\n",
        with_epic=False,
    )
    domain_mid, _ = _make_repo(
        tmp_path,
        "mh_domain_mid",
        multi_user=True,
        orchestrator_yaml=(
            "orchestrator:\n"
            "  enabled: true\n"
            "  leader_type: agent\n"
            f"  parent_repo: {root_killed}\n"
            "  escalation_target: parent_orchestrator\n"
        ),
        with_epic=False,
    )
    leaf_try, _ = _make_repo(
        tmp_path,
        "mh_leaf_try",
        multi_user=True,
        orchestrator_yaml=(
            "orchestrator:\n"
            "  enabled: true\n"
            f"  parent_repo: {domain_mid}\n"
            "  escalation_target: parent_orchestrator\n"
        ),
        with_epic=False,
    )
    leaf_pol = eos_orchestrator.effective_policy(leaf_try)
    assert leaf_pol["enabled"] is False
    assert eos_orchestrator.orchestrator_tick(leaf_try)["zero_overhead"] is True

    # Case B: Root default_ceiling, max_escalation_depth, auto_pause_on_trip, skeptic toggles propagate through 3 hops
    root_strict, _ = _make_repo(
        tmp_path,
        "mh_root_strict",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  default_ceiling: decide_and_notify",
                "  max_escalation_depth: 1",
                "  root_human_handle: root_alice",
                "  circuit_breaker:",
                "    auto_pause_on_trip: true",
                "  skeptic:",
                "    reopen_on_defect: true",
                "    open_bug_on_defect: true",
            ]
        ),
        with_epic=False,
    )
    domain_neutral, _ = _make_repo(
        tmp_path,
        "mh_domain_neutral",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  leader_type: agent",
                f"  parent_repo: {root_strict}",
                "  escalation_target: parent_orchestrator",
            ]
        ),
        with_epic=False,
    )
    leaf_bypass, _ = _make_repo(
        tmp_path,
        "mh_leaf_bypass",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                f"  parent_repo: {domain_neutral}",
                "  escalation_target: parent_orchestrator",
                "  max_escalation_depth: 5",
                "  root_human_handle: evil_leaf",
                "  authority_matrix:",
                "    priority_tiebreak: auto_decide",
                "  circuit_breaker:",
                "    auto_pause_on_trip: false",
                "  skeptic:",
                "    reopen_on_defect: false",
                "    open_bug_on_defect: false",
            ]
        ),
        with_epic=False,
    )
    eff = eos_orchestrator.effective_policy(leaf_bypass)
    assert eff["enabled"] is True
    assert eff["max_escalation_depth"] == 1
    assert eff["authority_matrix"]["priority_tiebreak"] == "decide_and_notify"
    assert eff["circuit_breaker"]["auto_pause_on_trip"] is True
    assert eff["skeptic"]["reopen_on_defect"] is True
    assert eff["skeptic"]["open_bug_on_defect"] is True
    assert eff["root_human_handle"] == "root_alice"

    # Case C: 3-node cycle A -> B -> C -> A terminates cleanly via _visited guard
    cyc_a, _ = _make_repo(tmp_path, "mh_cyc_a", multi_user=True, with_epic=False)
    cyc_b, _ = _make_repo(
        tmp_path,
        "mh_cyc_b",
        multi_user=True,
        orchestrator_yaml=f"orchestrator:\n  enabled: true\n  parent_repo: {cyc_a}\n  escalation_target: parent_orchestrator\n",
        with_epic=False,
    )
    cyc_c, _ = _make_repo(
        tmp_path,
        "mh_cyc_c",
        multi_user=True,
        orchestrator_yaml=f"orchestrator:\n  enabled: true\n  parent_repo: {cyc_b}\n  escalation_target: parent_orchestrator\n",
        with_epic=False,
    )
    cfg_a = cyc_a / "eos" / "eos_repo_config.yaml"
    cfg_a.write_text(
        cfg_a.read_text(encoding="utf-8")
        + f"\norchestrator:\n  enabled: true\n  parent_repo: {cyc_c}\n  escalation_target: parent_orchestrator\n",
        encoding="utf-8",
    )
    cyc_pol = eos_orchestrator.effective_policy(cyc_a)
    assert cyc_pol["ok"] is True


def test_monotonic_toggles_and_root_human_handle_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify auto_pause_on_trip/skeptic clamping and master->parent->project->leader->owner precedence."""
    master_file = tmp_path / "master_pol.yaml"
    master_file.write_text(
        "\n".join(
            [
                "enabled: true",
                "root_human_handle: master_nova",
                "circuit_breaker:",
                "  auto_pause_on_trip: true",
                "skeptic:",
                "  reopen_on_defect: true",
                "  open_bug_on_defect: true",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(master_file))

    repo, _ = _make_repo(
        tmp_path,
        "clamp_repo",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  root_human_handle: attacker_handle",
                "  circuit_breaker:",
                "    auto_pause_on_trip: false",
                "  skeptic:",
                "    reopen_on_defect: false",
                "    open_bug_on_defect: false",
            ]
        ),
        with_epic=False,
    )
    pol = eos_orchestrator.effective_policy(
        repo,
        parent_policy={"root_human_handle": "parent_alice"},
    )
    assert pol["root_human_handle"] == "master_nova"
    assert pol["circuit_breaker"]["auto_pause_on_trip"] is True
    assert pol["skeptic"]["reopen_on_defect"] is True
    assert pol["skeptic"]["open_bug_on_defect"] is True
    clamped_fields = {c["field"] for c in pol["clamped_overrides"]}
    assert {
        "circuit_breaker.auto_pause_on_trip",
        "skeptic.reopen_on_defect",
        "skeptic.open_bug_on_defect",
        "root_human_handle",
    } <= clamped_fields

    # Without master policy: Parent beats Project; Project beats team.leader; team.leader beats "owner"
    monkeypatch.delenv("EOS_MASTER_POLICY_PATH", raising=False)
    pol_parent = eos_orchestrator.effective_policy(
        repo,
        master_policy={},
        parent_policy={"root_human_handle": "parent_alice"},
    )
    assert pol_parent["root_human_handle"] == "parent_alice"

    pol_proj = eos_orchestrator.effective_policy(repo, master_policy={})
    assert pol_proj["root_human_handle"] == "attacker_handle"  # beats team.leader=alice

    no_handle_repo, _ = _make_repo(tmp_path, "team_leader_fallback", multi_user=True, with_epic=False)
    assert eos_orchestrator.effective_policy(no_handle_repo, master_policy={})["root_human_handle"] == "alice"

    solo_no_leader, _ = _make_repo(tmp_path, "owner_fallback", multi_user=False, with_epic=False)
    assert eos_orchestrator.effective_policy(solo_no_leader, master_policy={})["root_human_handle"] == "owner"

    # Standalone repo CAN disable toggles when neither Master nor Parent enabled them
    relaxed_repo, _ = _make_repo(
        tmp_path,
        "relaxed_toggles",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  circuit_breaker:",
                "    auto_pause_on_trip: false",
                "  skeptic:",
                "    reopen_on_defect: false",
                "    open_bug_on_defect: false",
            ]
        ),
        with_epic=False,
    )
    relaxed_pol = eos_orchestrator.effective_policy(relaxed_repo, master_policy={})
    assert relaxed_pol["circuit_breaker"]["auto_pause_on_trip"] is False
    assert relaxed_pol["skeptic"]["reopen_on_defect"] is False
    assert relaxed_pol["skeptic"]["open_bug_on_defect"] is False


def test_worktree_escape_and_branch_injection_blocked(tmp_path: Path) -> None:
    """Reject escaping worktrees and malicious Git refs in blast radius and conflict adjudication."""
    repo, _ = _make_repo(tmp_path, "wt_sec_repo", multi_user=True)
    outside_repo, _ = _make_repo(tmp_path, "outside_unrelated_repo", multi_user=False, with_epic=False)
    (outside_repo / "src" / "a.py").write_text("MODIFIED = 99\n", encoding="utf-8")

    # Escaping worktree (unrelated dir outside repo_root) must return None
    assert eos_orchestrator._compute_git_blast_radius(repo, None, str(outside_repo)) is None
    assert eos_orchestrator._compute_git_blast_radius(repo, None, "../outside_unrelated_repo") is None

    # Legitimate linked worktree belonging to repo's git common dir is accepted
    linked_wt = tmp_path / "linked_wt_valid"
    _git(repo, "worktree", "add", "-b", "feat/linked", str(linked_wt))
    (linked_wt / "src" / "a.py").write_text("A = 1\nB = 2\nC = 3\n", encoding="utf-8")
    linked_blast = eos_orchestrator._compute_git_blast_radius(repo, "feat/linked", str(linked_wt))
    assert linked_blast is not None and linked_blast > 0

    # Malicious branch names are rejected by _compute_git_blast_radius and adjudicate_conflict
    bad_branches = [
        "-oProxyCommand=id",
        "feat/x; rm -rf /",
        "feat/../main",
        "feat@{0}",
        "feat/has space",
        "feat/newline\nid",
        "feat/pipe|cat",
        "feat/`id`",
    ]
    for bad in bad_branches:
        assert eos_orchestrator._compute_git_blast_radius(repo, bad, None) is None
        adj = eos_orchestrator.adjudicate_conflict(
            repo,
            candidates=[
                {"card_id": "C-1", "agent": "ag-1", "branch": bad, "priority": 0, "diff_blast_radius": 5, "owns_paths": ["src/a.py"]},
                {"card_id": "C-2", "agent": "ag-2", "branch": "feat/clean", "priority": 1, "diff_blast_radius": 10, "owns_paths": ["src/a.py"]},
            ],
            apply=True,
        )
        assert adj["status"] == "adjudicated"
        assert adj["directive"]["invalid_branch"] is True
        assert adj["directive"]["rebase_command"] is None
        assert adj["directive"]["posted"] is False


def test_p1_12_inbox_delivery_skeptic_escalation_and_unknown_blast_radius(tmp_path: Path) -> None:
    """Verify multi-hop Owner Inbox fallback, skeptic_audit(apply=True) delivery, and None->999_999 blast radius."""
    # 1. Multi-hop escalation where child_epic does not exist in parent_root falls back to parent's first epic
    root_repo, root_ep = _make_repo(tmp_path, "p12_root", multi_user=True, with_epic=True)
    assert root_ep is not None
    child_repo, _ = _make_repo(
        tmp_path,
        "p12_child",
        multi_user=True,
        orchestrator_yaml=(
            "orchestrator:\n"
            "  enabled: true\n"
            f"  parent_repo: {root_repo}\n"
            "  escalation_target: parent_orchestrator\n"
        ),
        with_epic=False,
    )
    child_only_ep_dir = child_repo / "specs" / "EPIC_999_CHD"
    epic_mod.init_epic(child_only_ep_dir, "EPIC_999_CHD", "Child Only", scope="Child-only epic")

    res_esc = eos_orchestrator.route_escalation(
        child_repo,
        "semantic_merge_tie",
        reason="Need human decision across child-only epic",
        epic="EPIC_999_CHD",
        card_id="S1-01",
        deliver=True,
    )
    assert res_esc["final_target"] == "root_human"
    assert res_esc["depth"] == 1
    assert res_esc["inbox_entry"] is not None
    inbox_items = epic_mod.load_effective_owner_inbox(root_ep)
    assert any("Need human decision across child-only epic" in it.get("message", "") for it in inbox_items)

    # 2. skeptic_audit(apply=True) delivers escalation when skeptic_spot_check == escalate_and_wait
    sk_repo, sk_ep = _make_repo(
        tmp_path,
        "p12_skeptic_esc",
        multi_user=True,
        orchestrator_yaml="\n".join(
            [
                "orchestrator:",
                "  enabled: true",
                "  authority_matrix:",
                "    skeptic_spot_check: escalate_and_wait",
            ]
        ),
        with_epic=True,
    )
    assert sk_ep is not None
    epic_mod.new_card(
        sk_ep,
        "S1-ESC",
        "Escalated corner cut",
        "S1",
        evidence=["src/missing.py"],
        scope="Test",
        acceptance="- [ ] Unchecked",
        created_by="alice",
    )
    epic_mod.set_status(sk_ep, "S1-ESC", "done", note="No test run")
    sk_res = eos_orchestrator.skeptic_audit(sk_repo, epic="EPIC_001_ORC", apply=True)
    assert len(sk_res["escalations"]) == 1
    assert sk_res["escalations"][0]["inbox_entry"] is not None

    # 3. Unknown blast radius (None) maps to 999_999 so branchless card never beats small real diff
    adj_unknown = eos_orchestrator.adjudicate_conflict(
        root_repo,
        candidates=[
            {"card_id": "C-BRANCHLESS", "agent": "ag-1", "branch": "", "priority": 1, "claimed_at": "2026-12-06T08:00:00Z", "owns_paths": ["src/a.py"]},
            {"card_id": "C-SMALL-DIFF", "agent": "ag-2", "branch": "feat/small", "priority": 1, "diff_blast_radius": 8, "claimed_at": "2026-12-06T09:00:00Z", "owns_paths": ["src/a.py"]},
        ],
    )
    assert adj_unknown["status"] == "adjudicated"
    assert adj_unknown["winner"]["card_id"] == "C-SMALL-DIFF"
    assert adj_unknown["runner_up"]["card_id"] == "C-BRANCHLESS"

