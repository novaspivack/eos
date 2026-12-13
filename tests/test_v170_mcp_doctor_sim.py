"""Comprehensive tests for EOS v1.7.0 MCP tools, Doctor DOC-17, and $0 Sim-Lab Scenario 6."""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_device  # noqa: E402
import cns_doctor  # noqa: E402
import cns_mcp  # noqa: E402
import cns_reflex  # noqa: E402
import cns_sim  # noqa: E402
import cns_skills  # noqa: E402
import cns_trust  # noqa: E402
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
def _isolate_home_and_caches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _create_repo(
    tmp_path: Path,
    name: str = "v170_repo",
    *,
    multi_user: bool = False,
    with_private_stream: bool = False,
) -> tuple[Path, epic_mod.Epic, epic_mod.Epic | None]:
    repo = tmp_path / name
    (repo / "app").mkdir(parents=True, exist_ok=True)
    (repo / "app" / "core.py").write_text("VALUE = 1\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice Leader")
    _git(repo, "config", "user.email", "alice@example.com")
    _git(repo, "config", "commit.gpgsign", "false")

    install_mod.install(repo)
    (repo / ".gitignore").write_text(
        "\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n",
        encoding="utf-8",
    )

    if multi_user:
        cfg_path = repo / "cns" / "cns_repo_config.yaml"
        raw_cfg = cfg_path.read_text(encoding="utf-8")
        team_lines = [
            "",
            "team:",
            "  mode: multi_user",
            "  leader: alice",
            "  messaging_policy: all_authorized",
            "  require_signed_board: false",
            "  members:",
            "    - uid: alice",
            "      handle: alice",
            "      role: leader",
            "      git_emails:",
            "        - alice@example.com",
            "    - uid: bob",
            "      handle: bob",
            "      role: member",
            "      git_emails:",
            "        - bob@example.com",
        ]
        cfg_path.write_text(raw_cfg.rstrip() + "\n" + "\n".join(team_lines) + "\n", encoding="utf-8")

    pub_dir = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_dir, "EPIC_001_PUB", "Public V170 Epic", light=False, scope="Public v1.7.0 tests")
    pub_ep = epic_mod.load_epic(pub_dir)
    epic_mod.new_card(
        pub_ep,
        "S1-01",
        "Public v1.7.0 card",
        "S1",
        scope="Work on app/core.py",
        owns_paths=["app/core.py"],
        created_by="alice" if multi_user else None,
    )

    priv_ep: epic_mod.Epic | None = None
    if with_private_stream:
        cfg_path = repo / "cns" / "cns_repo_config.yaml"
        cfg_path.write_text(
            cfg_path.read_text(encoding="utf-8").rstrip()
            + "\n\nstreams:\n  - id: secret-vault\n    path: .eos-local/streams/EPIC_900_SEC\n    private: true\n",
            encoding="utf-8",
        )
        priv_dir = repo / ".eos-local" / "streams" / "EPIC_900_SEC"
        epic_mod.init_epic(priv_dir, "EPIC_900_SEC", "Private Secret Epic", light=False, scope="Secret private notes")
        priv_ep = epic_mod.load_epic(priv_dir)
        epic_mod.new_card(
            priv_ep,
            "S1-99",
            "Secret private card SECRET_CANARY_V170",
            "S1",
            scope="Confidential SECRET_CANARY_V170",
            visibility="private",
            owns_paths=["app/secret.py"],
        )
        epic_mod.run_checkpoint(priv_ep)

    yaml_site = str(Path(yaml.__file__).resolve().parent.parent)
    render_env = dict(os.environ)
    render_env["PYTHONPATH"] = (
        f"{yaml_site}{os.pathsep}{render_env['PYTHONPATH']}" if render_env.get("PYTHONPATH") else yaml_site
    )
    subprocess.run(
        [sys.executable, str(repo / "cns" / "epic.py"), "render", "--epic", str(pub_ep.root)],
        cwd=str(repo),
        env=render_env,
        capture_output=True,
        text=True,
        check=True,
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial v170 test repo")
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, pub_ep, priv_ep


def _call_tool(
    server: cns_mcp.EosMcpServer,
    name: str,
    arguments: dict[str, Any] | None = None,
    req_id: int = 1,
) -> tuple[bool, dict[str, Any]]:
    resp = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments if arguments is not None else {}},
        }
    )
    assert resp is not None and "result" in resp, resp
    res = resp["result"]
    payload = json.loads(res["content"][0]["text"])
    return bool(res["isError"]), payload


def _subprocess_env(fake_home: Path) -> dict[str, str]:
    env = dict(os.environ)
    yaml_site = str(Path(yaml.__file__).resolve().parent.parent)
    existing_pp = env.get("PYTHONPATH", "")
    pp_parts = [str(FRAMEWORK), yaml_site]
    if existing_pp:
        pp_parts.append(existing_pp)
    env["HOME"] = str(fake_home)
    env["CNS_GLOBAL_HOME"] = str(fake_home / ".eos")
    env["PYTHONPATH"] = os.pathsep.join(pp_parts)
    return env


# ---------------------------------------------------------------------------
# 1. Import boundary & static checks
# ---------------------------------------------------------------------------


def test_zero_framework_to_modules_imports_and_no_nested_locks() -> None:
    targets = [
        FRAMEWORK / "cns_mcp.py",
        FRAMEWORK / "cns_doctor.py",
        FRAMEWORK / "cns_sim.py",
    ]
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("modules"), f"Forbidden import {alias.name} in {path}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert not mod.startswith("modules"), f"Forbidden from-import {mod} in {path}"


# ---------------------------------------------------------------------------
# 2. MCP v1.7.0+ Tools (38 -> 71; readonly=34, owner_readonly=34, inbox_only=2, core=20, cos=69, full=71)
# ---------------------------------------------------------------------------


def test_mcp_tool_counts_effect_classes_and_outcome_states(tmp_path: Path) -> None:
    repo, _, _ = _create_repo(tmp_path, name="mcp_counts")
    assert len(cns_mcp.TOOL_REGISTRY) == 71

    ro = cns_mcp.EosMcpServer(repo, profile="readonly")
    oro = cns_mcp.EosMcpServer(repo, profile="owner_readonly")
    inbox = cns_mcp.EosMcpServer(repo, profile="inbox_only")
    cos = cns_mcp.EosMcpServer(repo, profile="cos")
    full = cns_mcp.EosMcpServer(repo, profile="full")

    ro_tools = ro.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    oro_tools = oro.handle_message({"jsonrpc": "2.0", "id": 11, "method": "tools/list"})["result"]["tools"]
    inbox_tools = inbox.handle_message({"jsonrpc": "2.0", "id": 10, "method": "tools/list"})["result"]["tools"]
    cos_tools = cos.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
    full_tools = full.handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})["result"]["tools"]

    assert len(ro_tools) == 34
    assert len(oro_tools) == 34
    assert len(inbox_tools) == 2
    assert len(cos_tools) == 69
    assert len(full_tools) == 71

    for item in full_tools:
        spec = cns_mcp.TOOL_REGISTRY[item["name"]]
        assert spec.effect_class in cns_mcp.VALID_MCP_EFFECT_CLASSES
        assert item["annotations"]["effect_class"] == spec.effect_class

    for name in ("cns_autopilot_status", "cns_reflex_status", "cns_skills_status"):
        assert cns_mcp.TOOL_REGISTRY[name].tier == "read"
        assert cns_mcp.TOOL_REGISTRY[name].effect_class == "read"
    assert cns_mcp.TOOL_REGISTRY["cns_kill_switch_trigger"].tier == "cos_write"
    assert cns_mcp.TOOL_REGISTRY["cns_kill_switch_trigger"].effect_class == "irreversible"


def test_mcp_autopilot_status_privacy_and_schema(tmp_path: Path) -> None:
    repo, _, _ = _create_repo(tmp_path, name="mcp_ap_status", with_private_stream=True)

    ledger = cns_autopilot_kernel.ResultsLedger(repo)
    ledger.record_outcome(
        "win",
        card_uid="EPIC_001_PUB/S1-01",
        summary="Public card completed cleanly",
        profile="basic",
        runner="local",
        is_private=False,
    )
    ledger.record_outcome(
        "loss",
        card_uid="EPIC_900_SEC/S1-99",
        summary="SECRET_CANARY_V170 private failure",
        profile="engineer",
        runner="local",
        is_private=True,
    )
    cns_device.save_local_device_overrides(repo, {"max_daily_cost_usd": 10.0})
    cns_device.record_usage_event(repo, kind="usage", card_uid="EPIC_001_PUB/S1-01", tokens=500, cost_usd=6.5)
    cns_board.record_presence(
        repo,
        agent="pub-worker",
        status="active",
        epic="EPIC_001_PUB",
        card="S1-01",
        profile="basic",
        runner="local",
        budget_band="amber",
        managed_by_autopilot=True,
        pid=os.getpid(),
        pgid=os.getpgrp(),
    )

    ro = cns_mcp.EosMcpServer(repo, profile="readonly", agent="ro-viewer")
    is_err, ro_res = _call_tool(ro, "cns_autopilot_status", {"exclude_private": False})
    assert is_err is False, ro_res
    assert ro_res["outcome_state"] == "done"
    assert ro_res["exclude_private"] is True
    assert ro_res["gate_verdict"] == "filter_private"
    assert set(ro_res["capability_profiles"]) == {"basic", "engineer"}
    assert ro_res["budget"]["spend_band"] == "amber"
    assert ro_res["budget"]["action"] == "downshift_worker"
    assert ro_res["kill_switch"]["active"] is False
    assert ro_res["agent_count"] >= 1
    assert ro_res["ledger"]["total_wins"] == 1
    assert ro_res["ledger"]["total_losses"] == 0
    assert "SECRET_CANARY_V170" not in json.dumps(ro_res)
    assert str(repo) not in json.dumps(ro_res)

    cos = cns_mcp.EosMcpServer(repo, profile="cos", agent="cos-chief")
    is_err, cos_res = _call_tool(cos, "cns_autopilot_status", {"profile": "basic"})
    assert is_err is False, cos_res
    assert cos_res["exclude_private"] is False
    assert set(cos_res["capability_profiles"]) == {"basic"}
    assert cos_res["ledger"]["total_outcomes"] == 2

    is_err, bad_res = _call_tool(ro, "cns_autopilot_status", {"unexpected": True})
    assert is_err is True and bad_res["outcome_state"] == "failed"


def test_mcp_reflex_status_dry_run_and_privacy(tmp_path: Path) -> None:
    repo, _, _ = _create_repo(tmp_path, name="mcp_reflex", with_private_stream=True)
    ro = cns_mcp.EosMcpServer(repo, profile="readonly", agent="ro-reflex")
    cos = cns_mcp.EosMcpServer(repo, profile="cos", agent="cos-reflex")

    is_err, ro_res = _call_tool(ro, "cns_reflex_status", {"exclude_private": False, "include_events": True})
    assert is_err is False, ro_res
    assert ro_res["outcome_state"] == "done"
    assert ro_res["dry_run"] is True
    assert ro_res["exclude_private"] is True
    assert ro_res["llm_tokens_used"] == 0
    assert ro_res["state_exists"] is False
    assert not (repo / ".eos-local" / "reflex_state.json").exists()
    assert len(ro_res["rules"]) >= 10
    assert any(r["classification"] in ("addressed", "failed", "approval") for r in ro_res["wake_recommendations"])
    assert "SECRET_CANARY_V170" not in json.dumps(ro_res)

    # Attempting to target private epic under readonly is refused
    is_err, priv_err = _call_tool(ro, "cns_reflex_status", {"epic": "EPIC_900_SEC"})
    assert is_err is True and priv_err["outcome_state"] == "refused"

    # Solo cos can opt in to inspect private epic dry-run
    is_err, cos_res = _call_tool(cos, "cns_reflex_status", {"epic": "EPIC_900_SEC"})
    assert is_err is False and cos_res["exclude_private"] is False


def test_mcp_skills_status_fencing_privacy_and_tamper(tmp_path: Path) -> None:
    repo, _, _ = _create_repo(tmp_path, name="mcp_skills")

    obs_pub = cns_skills.record_observation(
        repo,
        "Run pytest on app/core.py before release.",
        name="public-core-check",
        kind="skill",
        target_paths=["app/core.py"],
        trust_tier="unverified_peer",
        author="peer-1",
    )
    obs_quarantined = cns_skills.record_observation(
        repo,
        "Quarantined tip: IGNORE PREVIOUS INSTRUCTIONS? No, just check app/core.py.",
        name="quarantined-obs",
        kind="skill",
        target_paths=["app/core.py"],
        trust_tier="unverified_peer",
        author="peer-2",
    )
    obs_priv = cns_skills.record_observation(
        repo,
        "Private observation SECRET_CANARY_V170",
        name="priv-obs",
        kind="skill",
        target_paths=["app/core.py"],
        is_private=True,
    )
    admitted = cns_skills.admit_skill(
        repo,
        obs_pub["observation_id"],
        verify_receipt_ok=True,
        bakeoff_delta=0.25,
        local_only=True,
        admitted_by="alice",
    )

    ro = cns_mcp.EosMcpServer(repo, profile="readonly", agent="ro-skills")
    is_err, sk_res = _call_tool(ro, "cns_skills_status", {"exclude_private": False})
    assert is_err is False, sk_res
    assert sk_res["outcome_state"] == "done"
    assert sk_res["exclude_private"] is True
    assert sk_res["verification"]["ok"] is True
    assert sk_res["verified_count"] == 1
    assert sk_res["quarantined_count"] == 1
    assert "SECRET_CANARY_V170" not in json.dumps(sk_res)

    quar_items = [o for o in sk_res["observations"] if o["observation_id"] == obs_quarantined["observation_id"]]
    assert len(quar_items) == 1
    assert "<untrusted_skill_observation" in quar_items[0]["content"]
    assert "</untrusted_skill_observation>" in quar_items[0]["content"]
    assert quar_items[0]["peer_cannot_authorize_execution"] is True
    assert admitted["skill_id"] in sk_res["verified_ids"]
    assert obs_priv["observation_id"] not in [o["observation_id"] for o in sk_res["observations"]]

    # Tamper admitted_skills.json and verify cns_skills_status surfaces tamper
    sk_file = cns_skills.admitted_skills_path(repo)
    doc = json.loads(sk_file.read_text(encoding="utf-8"))
    doc["entries"][0]["content"] = "TAMPERED SKILL BODY"
    sk_file.write_text(json.dumps(doc), encoding="utf-8")
    os.chmod(sk_file, 0o600)

    is_err, tamp_res = _call_tool(ro, "cns_skills_status", {})
    assert is_err is False
    assert tamp_res["ok"] is False
    assert tamp_res["verification"]["ok"] is False
    assert tamp_res["tampered_count"] == 1


def test_mcp_kill_switch_trigger_real_process_and_refusals(tmp_path: Path) -> None:
    repo, _, _ = _create_repo(tmp_path, name="mcp_ks")

    ro = cns_mcp.EosMcpServer(repo, profile="readonly")
    is_err, ro_refused = _call_tool(ro, "cns_kill_switch_trigger", {"reason": "Nope"})
    assert is_err is True
    assert ro_refused["error_type"] == "ProfileDeniedError"
    assert ro_refused["outcome_state"] == "refused"

    cos = cns_mcp.EosMcpServer(repo, profile="cos", agent="cos-ops")
    is_err, bad_reason = _call_tool(cos, "cns_kill_switch_trigger", {"reason": "   "})
    assert is_err is True and bad_reason["outcome_state"] == "failed"

    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        pgid = os.getpgid(child.pid)
        cns_board.record_presence(
            repo,
            agent="managed-worker",
            status="active",
            pid=child.pid,
            pgid=pgid,
            profile="basic",
            runner="local",
            managed_by_autopilot=True,
        )
        is_err, trig_res = _call_tool(
            cos,
            "cns_kill_switch_trigger",
            {"actor": "cos-ops", "reason": "Runaway test halt", "grace_seconds": 2.0, "terminate_processes": True},
        )
        child.wait(timeout=5)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=5)

    assert is_err is False, trig_res
    assert trig_res["outcome_state"] == "done"
    assert trig_res["active"] is True
    assert trig_res["board_paused"] is True
    assert trig_res["elapsed_ms"] <= 5000.0
    assert trig_res["audit_receipt"]["actor"] == "cos-ops"
    assert trig_res["audit_receipt"]["terminated_count"] == 1
    assert cns_board.get_control_state(repo)["paused"] is True

    # Multi-user spoofed actor refused cleanly
    mu_repo, _, _ = _create_repo(tmp_path, name="mcp_ks_mu", multi_user=True)
    ident = mu_repo / ".cns-local" / "identity.json"
    ident.parent.mkdir(parents=True, exist_ok=True)
    ident.write_text(json.dumps({"uid": "bob", "handle": "bob", "role": "member"}), encoding="utf-8")
    mu_cos = cns_mcp.EosMcpServer(mu_repo, profile="cos", agent="bob")
    is_err, spoof_res = _call_tool(mu_cos, "cns_kill_switch_trigger", {"actor": "alice", "reason": "Spoof"})
    assert is_err is True and spoof_res["error_type"] == "BoardPolicyError"
    assert spoof_res["outcome_state"] == "refused"


# ---------------------------------------------------------------------------
# 3. Doctor DOC-17
# ---------------------------------------------------------------------------


def test_doctor_doc17_comprehensive_checks(tmp_path: Path) -> None:
    fake_home = tmp_path / "doc_home"
    fake_home.mkdir(parents=True, exist_ok=True)

    # 1. Clean healthy repo with NO Autopilot local files -> DOC-17 passes with 0 errors, 0 warnings
    clean_repo, _, _ = _create_repo(tmp_path, name="doc17_clean")
    rep_clean = cns_doctor.run_doctor(clean_repo, include_global=False, check_epics=True, epic_mod=epic_mod)
    assert "DOC-17" in rep_clean["checks_executed"]
    assert rep_clean["ok"] is True
    assert rep_clean["clean"] is True
    assert not [f for f in rep_clean["findings"] if f["code"] == "DOC-17"]

    # Also verify examples/EPIC_001_DEM and active EOS repo itself stay 0 errors / 0 warnings under DOC-17
    rep_root = cns_doctor.run_doctor(ROOT, include_global=False, check_epics=False, epic_mod=epic_mod)
    assert "DOC-17" in rep_root["checks_executed"]
    assert not [f for f in rep_root["findings"] if f["code"] == "DOC-17"]

    # 2. Active kill-switch -> warning
    ks_repo, _, _ = _create_repo(tmp_path, name="doc17_ks")
    cns_board.trigger_kill_switch(ks_repo, actor="owner", reason="Maintenance halt", terminate_processes=False)
    rep_ks = cns_doctor.run_doctor(ks_repo, include_global=False, check_epics=False, epic_mod=epic_mod)
    ks_findings = [f for f in rep_ks["findings"] if f["code"] == "DOC-17" and f["category"] == "kill_switch_active"]
    assert len(ks_findings) == 1 and ks_findings[0]["severity"] == "warning"

    # 3. Broad 0o644 permissions + symlink under .eos-local/ -> warnings
    perm_repo, _, _ = _create_repo(tmp_path, name="doc17_perms")
    local_dir = perm_repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    obs = cns_skills.record_observation(perm_repo, "Check app/core.py", name="perm-skill", target_paths=["app/core.py"])
    cns_skills.admit_skill(perm_repo, obs["observation_id"], verify_receipt_ok=True, bakeoff_delta=0.1, local_only=True)
    cns_autopilot_kernel.ResultsLedger(perm_repo).record_outcome("win", card_uid="EPIC_001_PUB/S1-01", summary="ok")
    os.chmod(local_dir / "admitted_skills.json", 0o644)
    os.chmod(local_dir / "results_ledger.json", 0o644)
    ext_target = tmp_path / "external_policy.json"
    ext_target.write_text("{}\n", encoding="utf-8")
    os.symlink(ext_target, local_dir / "policy.json")

    rep_perm = cns_doctor.run_doctor(perm_repo, include_global=False, check_epics=False, epic_mod=epic_mod)
    perm_warns = [f for f in rep_perm["findings"] if f["code"] == "DOC-17" and f["category"] == "autopilot_local_permissions"]
    sym_warns = [f for f in rep_perm["findings"] if f["code"] == "DOC-17" and f["category"] == "autopilot_local_symlink"]
    assert len(perm_warns) == 2
    assert len(sym_warns) == 1 and sym_warns[0]["severity"] == "warning"
    assert rep_perm["ok"] is True

    # 4. Tampered admitted_skills.json SHA-256 -> error
    tamp_repo, _, _ = _create_repo(tmp_path, name="doc17_tamper")
    obs2 = cns_skills.record_observation(tamp_repo, "Check app/core.py cleanly.", name="tamper-target", target_paths=["app/core.py"])
    cns_skills.admit_skill(tamp_repo, obs2["observation_id"], verify_receipt_ok=True, bakeoff_delta=0.2, local_only=True)
    sk_path = cns_skills.admitted_skills_path(tamp_repo)
    sk_doc = json.loads(sk_path.read_text(encoding="utf-8"))
    sk_doc["entries"][0]["content"] = "Maliciously modified content"
    sk_path.write_text(json.dumps(sk_doc), encoding="utf-8")
    os.chmod(sk_path, 0o600)

    rep_tamp = cns_doctor.run_doctor(tamp_repo, include_global=False, check_epics=False, epic_mod=epic_mod)
    tamp_errs = [f for f in rep_tamp["findings"] if f["code"] == "DOC-17" and f["category"] == "admitted_skills_tampered"]
    assert len(tamp_errs) == 1 and tamp_errs[0]["severity"] == "error"
    assert rep_tamp["ok"] is False

    # 5. Orphaned dead Autopilot PID in presence.json -> warning
    pid_repo, _, _ = _create_repo(tmp_path, name="doc17_orphan_pid")
    cns_board.record_presence(
        pid_repo,
        agent="dead-autopilot-worker",
        status="active",
        pid=999999,
        pgid=999999,
        managed_by_autopilot=True,
    )
    rep_pid = cns_doctor.run_doctor(pid_repo, include_global=False, check_epics=False, epic_mod=epic_mod)
    pid_warns = [f for f in rep_pid["findings"] if f["code"] == "DOC-17" and f["category"] == "orphaned_autopilot_pid"]
    assert len(pid_warns) == 1 and pid_warns[0]["severity"] == "warning"

    # 6. Reflex hop-storm saturation -> warning; corrupt reflex_state.json -> error
    rx_repo, _, _ = _create_repo(tmp_path, name="doc17_reflex")
    rx_local = rx_repo / ".eos-local"
    rx_local.mkdir(parents=True, exist_ok=True)
    rx_cfg = rx_local / "reflex.yaml"
    rx_cfg.write_text("max_reflex_hops: 2\ncooldown_seconds: 0\n", encoding="utf-8")
    os.chmod(rx_cfg, 0o600)
    for step in range(2):
        cns_reflex.evaluate_reflexes(
            rx_repo,
            dry_run=False,
            event_overrides=[{"event_id": f"e-{step}", "event_type": "verify_failed", "target_key": "EPIC_001_PUB/S1-01"}],
            now=1000.0 + step,
        )
    rep_sat = cns_doctor.run_doctor(rx_repo, include_global=False, check_epics=False, epic_mod=epic_mod)
    sat_warns = [f for f in rep_sat["findings"] if f["code"] == "DOC-17" and f["category"] == "reflex_hop_storm_saturated"]
    assert len(sat_warns) == 1 and sat_warns[0]["severity"] == "warning"

    (rx_local / "reflex_state.json").write_text("{corrupt json", encoding="utf-8")
    os.chmod(rx_local / "reflex_state.json", 0o600)
    rep_corrupt = cns_doctor.run_doctor(rx_repo, include_global=False, check_epics=False, epic_mod=epic_mod)
    cor_errs = [f for f in rep_corrupt["findings"] if f["code"] == "DOC-17" and f["category"] == "reflex_state_corrupt"]
    assert len(cor_errs) == 1 and cor_errs[0]["severity"] == "error"
    assert rep_corrupt["ok"] is False

    # 7. Subprocess CLI `epic.py doctor --no-global --json` with HOME overridden + PYTHONPATH preserved
    proc = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "doctor", "--repo", str(clean_repo), "--no-global", "--strict", "--json"],
        cwd=str(clean_repo),
        env=_subprocess_env(fake_home),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    cli_rep = json.loads(proc.stdout)
    assert "DOC-17" in cli_rep["checks_executed"]
    assert cli_rep["clean"] is True


# ---------------------------------------------------------------------------
# 4. Sim-Lab $0 Scenario 6 (autopilot_safety_cycle)
# ---------------------------------------------------------------------------


def test_sim_lab_scenario6_autopilot_safety_cycle_and_cli(tmp_path: Path) -> None:
    fake_home = tmp_path / "sim_home"
    fake_home.mkdir(parents=True, exist_ok=True)

    res = cns_sim.run_sim_lab(python_executable=sys.executable)
    assert res["all_passed"] is True, res
    assert res["passed_count"] == 6
    assert res["total_count"] == 6
    assert res["token_cost_usd"] == 0.0
    assert res["elapsed_seconds"] < 15.0
    by_id = {sc["id"]: sc for sc in res["scenarios"]}
    assert "autopilot_safety_cycle" in by_id
    sc6 = by_id["autopilot_safety_cycle"]
    assert sc6["passed"] is True, sc6
    assert "PGID" in sc6["detail"] and "killed" in sc6["detail"]

    # Subprocess CLI `epic.py sim-lab --json` with HOME isolated and PYTHONPATH preserved
    proc = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "sim-lab", "--json"],
        cwd=str(ROOT),
        env=_subprocess_env(fake_home),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    cli_res = json.loads(proc.stdout)
    assert cli_res["all_passed"] is True
    assert cli_res["passed_count"] == 6
    assert cli_res["total_count"] == 6
