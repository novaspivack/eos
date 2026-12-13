"""Regression tests for all 11 findings (7 P1 + 4 P2) from Cold Cross-Model @verifier Round 1."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_card_lifecycle  # noqa: E402
import cns_config  # noqa: E402
import cns_email_cos  # noqa: E402
import cns_human_wait  # noqa: E402
import cns_mandates  # noqa: E402
import cns_mcp  # noqa: E402
import cns_mcp_http  # noqa: E402
import cns_proof  # noqa: E402
import cns_site  # noqa: E402


def _load_epic_mod() -> Any:
    import epic  # noqa: E402

    return epic


def _load_installer() -> Any:
    spec = importlib.util.spec_from_file_location(
        "cns_install_for_verifier_r1",
        REPO_ROOT / "scripts" / "install.py",
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cns_install_for_verifier_r1"] = mod
    spec.loader.exec_module(mod)
    return mod


epic_mod = _load_epic_mod()
installer = _load_installer()


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr or proc.stdout}")
    return proc


def _init_git_repo(repo: Path, *, install_eos: bool = True) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        ".cns-local/\n.cns-board/\n.cns-site/\n**/.cns.lock\n"
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    if install_eos:
        installer.install(repo)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial commit")
    return repo


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body_json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    handler_cls = server.RequestHandlerClass

    class _FakeSocket:
        def close(self) -> None:
            return None

    h = handler_cls.__new__(handler_cls)
    h.server = server
    h.client_address = ("127.0.0.1", 51234)
    h.request_version = "HTTP/1.1"
    h.command = method
    h.path = path
    h.request = _FakeSocket()
    raw_bytes = json.dumps(body_json).encode("utf-8") if body_json is not None else b""
    hdr_map = {
        "Host": f"127.0.0.1:{server.server_port}",
        "Content-Length": str(len(raw_bytes)),
        "Content-Type": "application/json",
    }
    if headers:
        hdr_map.update(headers)
    h.headers = hdr_map
    h.rfile = io.BytesIO(raw_bytes)
    h.wfile = io.BytesIO()
    status_holder = {"code": 200}

    def _send_response(code: int, message: str | None = None) -> None:
        _ = message
        status_holder["code"] = int(code)

    h.send_response = _send_response
    h.send_header = lambda _k, _v: None
    h.end_headers = lambda: None

    if method == "GET":
        h.do_GET()
    elif method == "POST":
        h.do_POST()
    else:
        raise ValueError(f"Unsupported method {method}")

    raw_out = h.wfile.getvalue().decode("utf-8")
    parsed = json.loads(raw_out) if raw_out.strip() else {}
    return status_holder["code"], parsed


def _call_tool(srv: cns_mcp.EosMcpServer, tool: str, args: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    res = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        }
    )
    assert res is not None and "result" in res, f"Unexpected JSON-RPC response: {res}"
    inner = res["result"]
    is_err = bool(inner.get("isError", False))
    payload = json.loads(inner["content"][0]["text"])
    return is_err, payload


# ---------------------------------------------------------------------------
# 1. [P1] Dashboard named local human actor & rollback_fence cleanup
# ---------------------------------------------------------------------------


def test_p1_dashboard_named_local_actor_governance_and_rollback_fence_safety(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_git_repo(tmp_path / "named_actor_repo")
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Named Actor Test", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(ep, "S1-01", "Task 1", "S1", status="todo", owns_paths=["src/app.py"])

    (repo / "cns_repo_config.yaml").write_text(
        yaml.safe_dump(
            {
                "multi_user": True,
                "local_identity": {"handle": "nova", "name": "Nova"},
            }
        ),
        encoding="utf-8",
    )
    cns_mandates.register_decision(
        repo,
        "DEC-101",
        epic="EPIC_001_TST",
        title="Sample decision",
        summary="Sample",
        owner_agent="worker-1",
        blocked_cards=["S1-01"],
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "setup epic and config")

    wr_server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": wr_server.cns_csrf_token}
        st, fr_res = _dispatch(
            wr_server,
            "POST",
            "/api/governance/freeze",
            headers=hdrs,
            body_json={"action": "freeze", "reason": "Manual pause", "actor": "nova"},
        )
        assert st == 200 and fr_res["state"]["freeze"]["frozen"] is True
        assert "nova" in fr_res["freeze"]["reason"]

        st, un_res = _dispatch(
            wr_server,
            "POST",
            "/api/governance/freeze",
            headers=hdrs,
            body_json={"action": "unfreeze", "reason": "All clear", "actor": "nova"},
        )
        assert st == 200 and un_res["state"]["freeze"]["frozen"] is False
        assert "nova" in un_res["freeze"]["reason"]

        st, cu_res = _dispatch(
            wr_server,
            "POST",
            "/api/governance/canary-unlock",
            headers=hdrs,
            body_json={"reason": "Canary verified", "actor": "nova"},
        )
        assert st == 200 and cu_res["ok"] is True
        assert "nova" in cu_res["canary"]["reason"]

        st, prev = _dispatch(
            wr_server,
            "POST",
            "/api/decisions/rollback-preview",
            headers=hdrs,
            body_json={"decision_id": "DEC-101"},
        )
        assert st == 200

        st_rb, rb_res = _dispatch(
            wr_server,
            "POST",
            "/api/decisions/rollback",
            headers=hdrs,
            body_json={
                "decision_id": "DEC-101",
                "preview_sha256": prev["preview_sha256"],
                "expected_mandate_epoch": prev["mandate_epoch"],
                "reason": "Disagree",
                "actor": "nova",
            },
        )
        assert st_rb == 200, rb_res
        assert rb_res["ok"] is True
        fence = json.loads((repo / ".cns-local" / "rollback_fence.json").read_text(encoding="utf-8"))
        assert fence["active"] is False
    finally:
        wr_server.server_close()

    # Non-human actor rejected UPFRONT before bumping epoch or installing rollback_fence.json
    cns_mandates.register_decision(
        repo,
        "DEC-102",
        epic="EPIC_001_TST",
        title="Second decision",
        summary="Sample 2",
        owner_agent="worker-1",
        blocked_cards=["S1-01"],
    )
    prev2 = epic_mod.execute_decision_rollback(repo, "DEC-102", dry_run=True)
    epoch_before = cns_mandates.get_mandate_epoch(repo)
    with pytest.raises(cns_mandates.MandateError, match="human owner"):
        epic_mod.execute_decision_rollback(
            repo,
            "DEC-102",
            confirm_sha=prev2["preview_sha256"],
            actor="agent-bot",
        )
    assert cns_mandates.get_mandate_epoch(repo) == epoch_before
    fence2 = json.loads((repo / ".cns-local" / "rollback_fence.json").read_text(encoding="utf-8"))
    assert fence2["active"] is False

    # Non-human-auth error during Step 6 must never leave rollback_fence.json wedged active
    def _boom(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise RuntimeError("simulated step6 error")

    monkeypatch.setattr(cns_mandates, "lock_rolled_back_decision", _boom)
    with pytest.raises(RuntimeError, match="simulated step6 error"):
        epic_mod.execute_decision_rollback(
            repo,
            "DEC-102",
            confirm_sha=prev2["preview_sha256"],
            actor="human",
        )
    fence_after_err = json.loads((repo / ".cns-local" / "rollback_fence.json").read_text(encoding="utf-8"))
    assert fence_after_err["active"] is False


# ---------------------------------------------------------------------------
# 2. [P1] execute_decision_rollback(..., narrow_rule=True) valid rule + lint
# ---------------------------------------------------------------------------


def test_p1_rollback_narrow_rule_valid_verdict_and_predicate(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "narrow_rule_repo")
    ep_dir = repo / "specs" / "EPIC_001_NRR"
    epic_mod.init_epic(ep_dir, "EPIC_001_NRR", "Narrow Rule Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(ep, "S1-01", "Timeout work", "S1", status="todo", owns_paths=["src/timeout.py"])
    epic_mod.new_card(ep, "S1-02", "Card-only work", "S1", status="todo", owns_paths=["src/app.py"])

    cns_mandates.activate_policy(
        repo,
        {"schema_version": 1, "enforcement_mode": "enforced", "self_improvement_tier": "L2", "rules": []},
        actor="human",
        toctou_signed=True,
    )
    cns_mandates.register_decision(
        repo,
        "DEC-NR-1",
        epic="EPIC_001_NRR",
        title="Path decision",
        owner_agent="worker-1",
        target_paths=["src/timeout.py"],
        blocked_cards=["S1-01"],
    )
    cns_mandates.register_decision(
        repo,
        "DEC-NR-2",
        epic="EPIC_001_NRR",
        title="Card decision",
        owner_agent="worker-1",
        target_paths=[],
        blocked_cards=["S1-02"],
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "setup narrow rule test")

    p1 = epic_mod.execute_decision_rollback(repo, "DEC-NR-1", dry_run=True)
    r1 = epic_mod.execute_decision_rollback(
        repo, "DEC-NR-1", confirm_sha=p1["preview_sha256"], narrow_rule=True, actor="human"
    )
    assert r1["narrow_rule_applied"] is True
    assert json.loads(Path(r1["saga_path"]).read_text(encoding="utf-8"))["narrow_rule_applied"] is True
    assert not any("narrow-rule" in w for w in r1["warnings"])

    pol1 = yaml.safe_load((repo / "eos" / "mandates.yaml").read_text(encoding="utf-8"))
    assert cns_mandates.lint_policy(pol1, repo_root=repo)["ok"] is True
    ev1 = cns_mandates.evaluate_policy(repo, {"action": "edit", "path": "src/timeout.py"})
    assert ev1["verdict"] == "hold_for_human"

    p2 = epic_mod.execute_decision_rollback(repo, "DEC-NR-2", dry_run=True)
    r2 = epic_mod.execute_decision_rollback(
        repo, "DEC-NR-2", confirm_sha=p2["preview_sha256"], narrow_rule=True, actor="human"
    )
    assert r2["narrow_rule_applied"] is True
    assert not any("narrow-rule" in w for w in r2["warnings"])

    pol2 = yaml.safe_load((repo / "eos" / "mandates.yaml").read_text(encoding="utf-8"))
    assert cns_mandates.lint_policy(pol2, repo_root=repo)["ok"] is True
    ev2 = cns_mandates.evaluate_policy(repo, {"action": "edit", "card_id": "S1-02"})
    assert ev2["verdict"] == "hold_for_human"


# ---------------------------------------------------------------------------
# 3. [P1] Layer-0 constitutional immutable path via paths[1:] & mutating=False
# ---------------------------------------------------------------------------


def test_p1_layer0_immutable_path_checked_across_all_paths_and_mutating_forced(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "layer0_paths_repo")
    cns_mandates.activate_policy(
        repo,
        {"schema_version": 1, "enforcement_mode": "enforced", "self_improvement_tier": "L2", "rules": []},
        actor="human",
        toctou_signed=True,
    )

    ev = cns_mandates.evaluate_policy(
        repo,
        {"action": "edit", "path": "src/ok.py", "paths": ["src/ok.py", "eos/constitution.yaml"]},
    )
    assert ev["constitutional_wall"] is True
    assert ev["gate_decision"] == "deny_constitutional_or_layer0_wall"

    sim = cns_mandates.simulate_policy(
        {"schema_version": 1, "enforcement_mode": "enforced", "rules": []},
        [{"id": "multi", "action": "edit", "path": "src/ok.py", "paths": ["src/ok.py", "eos/constitution.yaml"]}],
        repo_root=repo,
    )
    assert sim["results"][0]["constitutional_wall"] is True
    assert sim["results"][0]["gate_decision"] == "deny_constitutional_or_layer0_wall"

    # MCP cns_mandate_cosign refuses paths[1:] constitutional path AND context={"mutating": False}
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos", agent="arbiter-bot")
    for bad_args in (
        {"action": "edit_files", "initiator": "worker-1", "target_paths": ["src/ok.py", "eos/constitution.yaml"]},
        {"action": "edit_files", "initiator": "worker-1", "target_paths": ["eos/constitution.yaml"], "context": {"mutating": False}},
        {"action": "edit_files", "initiator": "worker-1", "context": {"paths": ["src/ok.py", "eos/constitution.yaml"], "mutating": False}},
    ):
        is_err, err_res = _call_tool(cos_srv, "cns_mandate_cosign", bad_args)
        assert is_err is True, err_res
        assert err_res["error_type"] == "MandateError"

    # Non-constitutional cosign still works cleanly
    is_err, ok_res = _call_tool(
        cos_srv,
        "cns_mandate_cosign",
        {"action": "edit_files", "initiator": "worker-1", "target_paths": ["src/ok.py"]},
    )
    assert is_err is False, ok_res
    assert ok_res["cosigned"] is True


# ---------------------------------------------------------------------------
# 4. [P1] cns_proof Zero-Tax default & allow_unlinked_prs docs-only PRs
# ---------------------------------------------------------------------------


def test_p1_eos_proof_zero_tax_and_unlinked_docs_only_prs(tmp_path: Path) -> None:
    # 4a. Unconfigured Zero-Tax repo: docs-only allow_unlinked_prs passes cleanly
    repo = _init_git_repo(tmp_path / "zerotax_docs_repo")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    (repo / "README.md").write_text("# Updated\n", encoding="utf-8")
    (repo / "QUICKSTART.md").write_text("# Quickstart\n", encoding="utf-8")
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "guide.md").write_text("# Guide\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "docs update")

    res_unlinked = cns_proof.run_pr_proof_check(
        repo,
        base=base_sha,
        head="HEAD",
        allow_unlinked_prs=True,
        strict=False,
    )
    assert res_unlinked["exit_code"] == 0, res_unlinked
    assert res_unlinked["overall_status"] != "fail_tier_locked"
    assert res_unlinked["blast_radius"]["tier_locked_violations"] == []

    # 4b. Unconfigured Zero-Tax repo: verified card explicitly owning README.md / docs/guide.md passes
    ep_dir = repo / "specs" / "EPIC_001_DOC"
    epic_mod.init_epic(ep_dir, "EPIC_001_DOC", "Docs Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Update README and guide",
        "S1",
        status="todo",
        owns_paths=["README.md", "docs/guide.md"],
        acceptance="- [x] Docs accurate",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add docs card")
    card_base = _git(repo, "rev-parse", "HEAD").stdout.strip()

    epic_mod.claim_card(ep, "S1-01", agent="claude-coder")
    (repo / "README.md").write_text("# Updated v2\n", encoding="utf-8")
    (repo / "docs" / "guide.md").write_text("# Guide v2\n", encoding="utf-8")
    ok_script = tmp_path / "ok_doc_verify.py"
    ok_script.write_text("print('ok')\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, str(ok_script)], agent="claude-coder")
    epic_mod.set_status(ep, "S1-01", "done", "Done", agent="claude-coder", skeptic_by="gemini-verifier")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "verified docs change")

    res_card = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=card_base,
        head="HEAD",
        strict=True,
    )
    assert res_card["passed"] is True, res_card
    assert res_card["exit_code"] == 0
    assert res_card["overall_status"] == "pass_verified"

    # 4c. Constitutional immutable paths STILL blocked on unconfigured Zero-Tax repo
    res_const = cns_proof.run_pr_proof_check(
        repo,
        diff_paths=["eos/constitution.yaml"],
        allow_unlinked_prs=True,
        strict=False,
    )
    assert res_const["passed"] is False
    assert res_const["exit_code"] == 1
    assert res_const["overall_status"] == "fail_constitutional_immutable"

    # 4d. Configured L1 repo still allows allow_unlinked_prs=True docs-only PRs, while explicit actor_tier="L1" blocks
    cns_mandates.activate_policy(
        repo,
        {"schema_version": 1, "enforcement_mode": "enforced", "self_improvement_tier": "L1", "rules": []},
        actor="human",
        toctou_signed=True,
    )
    res_l1_docs = cns_proof.run_pr_proof_check(
        repo,
        diff_paths=["README.md", "docs/guide.md"],
        allow_unlinked_prs=True,
        strict=False,
    )
    assert res_l1_docs["exit_code"] == 0, res_l1_docs
    assert res_l1_docs["overall_status"] != "fail_tier_locked"

    res_explicit_l1 = cns_proof.run_pr_proof_check(
        repo,
        diff_paths=["README.md"],
        allow_unlinked_prs=True,
        strict=False,
        actor_tier="L1",
    )
    assert res_explicit_l1["exit_code"] == 1
    assert res_explicit_l1["overall_status"] == "fail_tier_locked"


# ---------------------------------------------------------------------------
# 5. [P1] decide_policy_proposal keeps pending on disk if validation/activate fails
# ---------------------------------------------------------------------------


def test_p1_decide_policy_proposal_atomic_status_transition(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "atomic_prop_repo")
    cns_mandates.activate_policy(
        repo,
        {"schema_version": 1, "enforcement_mode": "enforced", "self_improvement_tier": "L2", "rules": []},
        actor="human",
        toctou_signed=True,
    )

    # Proposal 1: widening proposal submitted by human cannot be approved via approve_ttl
    p_wide = cns_mandates.propose_amendment(
        repo,
        title="Human widening proposal",
        target_layer="L2",
        patch_payload={"dials": {"daily_cap_usd": 500.0}},
        rationale="Higher cap",
        proposer="human",
        actor_tier="human",
        is_widening=True,
    )
    with pytest.raises(cns_mandates.MandateError, match="widening"):
        cns_mandates.decide_policy_proposal(
            repo,
            p_wide["proposal"]["id"],
            action="approve_ttl",
            actor="human",
            expected_sha256=p_wide["proposal_sha256"],
        )
    props_after_ttl_err = {p["id"]: p for p in cns_mandates.list_policy_proposals(repo)}
    assert props_after_ttl_err[p_wide["proposal"]["id"]]["status"] == "pending"

    # Proposal 2: non-dict patch_payload or failing activate_policy leaves status == pending
    p_bad_live = cns_mandates.propose_amendment(
        repo,
        title="Non-dict patch",
        target_layer="L2",
        patch_payload="not-a-dict",
        rationale="Invalid live payload",
        proposer="worker-1",
        actor_tier="L2",
        is_widening=False,
    )
    with pytest.raises(cns_mandates.MandateError, match="patch_payload"):
        cns_mandates.decide_policy_proposal(
            repo,
            p_bad_live["proposal"]["id"],
            action="approve_live",
            actor="human",
            expected_sha256=p_bad_live["proposal_sha256"],
        )
    props_after_live_err = {p["id"]: p for p in cns_mandates.list_policy_proposals(repo)}
    assert props_after_live_err[p_bad_live["proposal"]["id"]]["status"] == "pending"

    # Valid approve_live succeeds and commits approved_live
    p_good = cns_mandates.propose_amendment(
        repo,
        title="Hold SQL",
        target_layer="L2",
        patch_payload={
            "rules": [
                {
                    "id": "hold-sql",
                    "verdict": "hold_for_human",
                    "when": {"field": "path", "op": "endswith_ci", "value": ".sql"},
                }
            ]
        },
        rationale="Protect SQL",
        proposer="worker-1",
        actor_tier="L2",
    )
    dec_ok = cns_mandates.decide_policy_proposal(
        repo,
        p_good["proposal"]["id"],
        action="approve_live",
        actor="human",
        expected_sha256=p_good["proposal_sha256"],
    )
    assert dec_ok["proposal"]["status"] == "approved_live"
    props_after_ok = {p["id"]: p for p in cns_mandates.list_policy_proposals(repo)}
    assert props_after_ok[p_good["proposal"]["id"]]["status"] == "approved_live"


# ---------------------------------------------------------------------------
# 6. [P1] propose_amendment tier ceiling & server-side widening detection
# ---------------------------------------------------------------------------


def test_p1_propose_amendment_tier_ceiling_and_server_side_widening(tmp_path: Path) -> None:
    narrow_patch = {
        "rules": [
            {
                "id": "hold-prod",
                "verdict": "hold_for_human",
                "when": {"field": "path", "op": "startswith_ci", "value": "prod/"},
            }
        ]
    }

    # 6a. L0 frozen repo blocks L2 proposal
    repo_l0 = _init_git_repo(tmp_path / "l0_repo")
    cns_mandates.activate_policy(
        repo_l0,
        {"schema_version": 1, "enforcement_mode": "enforced", "self_improvement_tier": "L0", "rules": []},
        actor="human",
        toctou_signed=True,
    )
    with pytest.raises(cns_mandates.MandateError, match="deny_frozen_tier"):
        cns_mandates.propose_amendment(
            repo_l0,
            title="Blocked in L0",
            target_layer="L2",
            patch_payload=narrow_patch,
            rationale="Test",
            proposer="worker-1",
            actor_tier="L2",
        )

    # 6b. L1 repo blocks L2 proposal (both direct and MCP)
    repo_l1 = _init_git_repo(tmp_path / "l1_repo")
    cns_mandates.activate_policy(
        repo_l1,
        {"schema_version": 1, "enforcement_mode": "enforced", "self_improvement_tier": "L1", "rules": []},
        actor="human",
        toctou_signed=True,
    )
    with pytest.raises(cns_mandates.MandateError, match="deny_exceeds_actor_tier"):
        cns_mandates.propose_amendment(
            repo_l1,
            title="Blocked in L1",
            target_layer="L2",
            patch_payload=narrow_patch,
            rationale="Test",
            proposer="worker-1",
            actor_tier="L2",
        )
    mcp_l1 = cns_mcp.EosMcpServer(repo_l1, profile="cos", agent="arbiter-bot")
    is_err, err_l1 = _call_tool(
        mcp_l1,
        "cns_mandate_propose_amendment",
        {"title": "Blocked", "target_layer": "L2", "patch_payload": narrow_patch, "rationale": "Test"},
    )
    assert is_err is True and "deny_exceeds_actor_tier" in err_l1["message"]

    # 6c. L2 repo rejects disguised widening patches even when caller supplies is_widening=False
    repo_l2 = _init_git_repo(tmp_path / "l2_repo")
    cns_mandates.activate_policy(
        repo_l2,
        {
            "schema_version": 1,
            "enforcement_mode": "enforced",
            "self_improvement_tier": "L2",
            "dials": {"daily_cap_usd": 25.0},
            "rules": [],
        },
        actor="human",
        toctou_signed=True,
    )
    mcp_l2 = cns_mcp.EosMcpServer(repo_l2, profile="cos", agent="arbiter-bot")
    for disguised_patch in (
        {"enforcement_mode": "shadow"},
        {"dials": {"daily_cap_usd": 100.0}},
    ):
        is_err, w_err = _call_tool(
            mcp_l2,
            "cns_mandate_propose_amendment",
            {
                "title": "Disguised widen",
                "target_layer": "L2",
                "patch_payload": disguised_patch,
                "rationale": "Bypass",
                "is_widening": False,
            },
        )
        assert is_err is True
        assert "deny_agent_self_widening" in w_err["message"]

    # Valid narrowing patch in L2 repo succeeds with tightens badge
    is_err, ok_prop = _call_tool(
        mcp_l2,
        "cns_mandate_propose_amendment",
        {
            "title": "Valid narrow",
            "target_layer": "L2",
            "patch_payload": narrow_patch,
            "rationale": "Protect prod",
            "is_widening": False,
        },
    )
    assert is_err is False, ok_prop
    assert ok_prop["proposal"]["is_widening"] is False
    assert ok_prop["proposal"]["effect_badge"] == "tightens"


# ---------------------------------------------------------------------------
# 7. [P1] POST /api/cards/purge with select_all=True & empty allowed_epics
# ---------------------------------------------------------------------------


def test_p1_cards_purge_select_all_empty_epics_enforces_gate(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "empty_purge_repo")
    wr_server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": wr_server.cns_csrf_token}
        st_agent, res_agent = _dispatch(
            wr_server,
            "POST",
            "/api/cards/purge",
            headers=hdrs,
            body_json={"select_all": True, "confirm_purge": True, "actor": "agent"},
        )
        assert st_agent == 403
        assert res_agent["error"] == "deny_purge_human_only"

        st_noconf, res_noconf = _dispatch(
            wr_server,
            "POST",
            "/api/cards/purge",
            headers=hdrs,
            body_json={"select_all": True, "confirm_purge": False},
        )
        assert st_noconf == 400
        assert res_noconf["error"] == "deny_purge_requires_confirm"

        st_ok, res_ok = _dispatch(
            wr_server,
            "POST",
            "/api/cards/purge",
            headers=hdrs,
            body_json={"select_all": True, "confirm_purge": True},
        )
        assert st_ok == 200 and res_ok["ok"] is True and res_ok["count"] == 0
    finally:
        wr_server.server_close()


# ---------------------------------------------------------------------------
# 8. [P2] resolve_blocking_decisions fails CLOSED on corrupt/insecure/symlinked rollback_fence.json
# ---------------------------------------------------------------------------


def test_p2_resolve_blocking_decisions_fails_closed_on_bad_rollback_fence(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "bad_fence_repo")
    ep_dir = repo / "specs" / "EPIC_001_BFF"
    epic_mod.init_epic(ep_dir, "EPIC_001_BFF", "Bad Fence", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(ep, "S1-01", "Work", "S1", status="todo", owns_paths=["src/app.py"])
    cards, _ = epic_mod.load_cards(ep)
    card = cards["S1-01"]

    fence_path = repo / ".cns-local" / "rollback_fence.json"
    fence_path.parent.mkdir(parents=True, exist_ok=True)

    # Corrupt JSON -> fail closed
    fence_path.write_text("{not-valid-json", encoding="utf-8")
    os.chmod(fence_path, 0o600)
    b_corrupt = cns_mandates.resolve_blocking_decisions(repo, ep_dir, card, all_cards=cards)
    assert len(b_corrupt) == 1 and b_corrupt[0]["decision_id"] == "DEC-GOVERNANCE-ERROR"
    assert b_corrupt[0]["status"] == "fail_closed"

    # Insecure permissions -> fail closed
    fence_path.write_text('{"active": false}\n', encoding="utf-8")
    os.chmod(fence_path, 0o644)
    b_perm = cns_mandates.resolve_blocking_decisions(repo, ep_dir, card, all_cards=cards)
    assert len(b_perm) == 1 and b_perm[0]["decision_id"] == "DEC-GOVERNANCE-ERROR"

    # Symlink -> fail closed
    outside = tmp_path / "outside.json"
    outside.write_text('{"active": false}\n', encoding="utf-8")
    os.chmod(outside, 0o600)
    fence_path.unlink()
    os.symlink(outside, fence_path)
    b_sym = cns_mandates.resolve_blocking_decisions(repo, ep_dir, card, all_cards=cards)
    assert len(b_sym) == 1 and b_sym[0]["decision_id"] == "DEC-GOVERNANCE-ERROR"

    # Clean 0o600 inactive fence -> no blockers
    fence_path.unlink()
    fence_path.write_text('{"active": false}\n', encoding="utf-8")
    os.chmod(fence_path, 0o600)
    assert cns_mandates.resolve_blocking_decisions(repo, ep_dir, card, all_cards=cards) == []


# ---------------------------------------------------------------------------
# 9. [P2] cns_mcp_http._read_0600_json_nofollow does not leak FDs
# ---------------------------------------------------------------------------


def test_p2_mcp_http_read_0600_no_fd_leak(tmp_path: Path) -> None:
    bad_file = tmp_path / "tokens.json"
    bad_file.write_text('{"tokens": {}}\n', encoding="utf-8")
    os.chmod(bad_file, 0o644)
    dir_target = tmp_path / "token_dir"
    dir_target.mkdir()

    def _next_fd() -> int:
        probe = os.dup(0)
        os.close(probe)
        return probe

    # Warm up once
    ok1, _, reason1 = cns_mcp_http._read_0600_json_nofollow(bad_file)
    assert ok1 is False and "insecure_mode" in reason1
    ok2, _, reason2 = cns_mcp_http._read_0600_json_nofollow(dir_target)
    assert ok2 is False and reason2 == "token_store_not_regular_file"

    fd_before = _next_fd()
    for _ in range(40):
        ok_a, _, _ = cns_mcp_http._read_0600_json_nofollow(bad_file)
        ok_b, _, _ = cns_mcp_http._read_0600_json_nofollow(dir_target)
        assert ok_a is False and ok_b is False
    fd_after = _next_fd()
    assert fd_after == fd_before


# ---------------------------------------------------------------------------
# 10. [P2] cns_email_cos concurrent replay race atomic check-and-reserve
# ---------------------------------------------------------------------------


def test_p2_email_cos_concurrent_dedup_prevents_double_dispatch(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "cos_dedup_repo")
    handler_calls = 0
    calls_lock = threading.Lock()
    barrier = threading.Barrier(2)

    def _slow_handler(req: dict[str, Any]) -> dict[str, Any]:
        nonlocal handler_calls
        time.sleep(0.05)
        with calls_lock:
            handler_calls += 1
        return {"reply_body": f"Handled {req['subject']}"}

    raw_email = {
        "from": "nova@novaspivack.com",
        "subject": "Status check",
        "body": "Please report status.",
        "message_id": "<msg-concurrent-001@novaspivack.com>",
        "authentication_results": "mx.google.com; spf=pass; dkim=pass; dmarc=pass",
    }

    results: list[dict[str, Any]] = []
    res_lock = threading.Lock()

    def _worker() -> None:
        barrier.wait(timeout=5.0)
        out = cns_email_cos.process_owner_email_cos(
            repo,
            raw_email,
            owner_emails=["nova@novaspivack.com"],
            cos_handler=_slow_handler,
        )
        with res_lock:
            results.append(out)

    t1 = threading.Thread(target=_worker)
    t2 = threading.Thread(target=_worker)
    t1.start()
    t2.start()
    t1.join(timeout=10.0)
    t2.join(timeout=10.0)

    assert len(results) == 2
    assert handler_calls == 1
    authorized = [r for r in results if r["authorized"]]
    replayed = [r for r in results if r["decision"] == "quarantine_to_inbox_replayed"]
    assert len(authorized) == 1 and len(replayed) == 1

    # Failed handler rolls back reservation so retry can succeed
    def _failing_handler(_req: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("transient handler failure")

    retry_email = {**raw_email, "message_id": "<msg-retry-002@novaspivack.com>"}
    with pytest.raises(RuntimeError, match="transient handler failure"):
        cns_email_cos.process_owner_email_cos(
            repo,
            retry_email,
            owner_emails=["nova@novaspivack.com"],
            cos_handler=_failing_handler,
        )
    ok_retry = cns_email_cos.process_owner_email_cos(
        repo,
        retry_email,
        owner_emails=["nova@novaspivack.com"],
        cos_handler=_slow_handler,
    )
    assert ok_retry["authorized"] is True


# ---------------------------------------------------------------------------
# 11. [P2] cns_mcp._tool_request_human_permission preserves reminder_threshold_minutes=0
# ---------------------------------------------------------------------------


def test_p2_mcp_request_human_permission_preserves_zero_threshold(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "zero_thresh_repo")
    ep_dir = repo / "specs" / "EPIC_001_HWW"
    epic_mod.init_epic(ep_dir, "EPIC_001_HWW", "Human Wait Test", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(ep, "S1-01", "Need approval", "S1", status="todo", owns_paths=["src/app.py"])
    epic_mod.new_card(ep, "S1-02", "Default threshold", "S1", status="todo", owns_paths=["src/app.py"])

    srv = cns_mcp.EosMcpServer(repo, profile="full", agent="worker-1")
    is_err, res = _call_tool(
        srv,
        "cns_request_human_permission",
        {
            "epic": "EPIC_001_HWW",
            "card_id": "S1-01",
            "awaiting_kind": "permission",
            "reason": "Immediate check",
            "reminder_threshold_minutes": 0,
        },
    )
    assert is_err is False, res

    is_err2, res2 = _call_tool(
        srv,
        "cns_request_human_permission",
        {
            "epic": "EPIC_001_HWW",
            "card_id": "S1-02",
            "awaiting_kind": "permission",
            "reason": "Default check",
        },
    )
    assert is_err2 is False, res2

    waits = {w["card_id"]: w for w in cns_human_wait.list_active_human_waits(repo)}
    assert waits["S1-01"]["reminder_threshold_minutes"] == 0.0
    assert waits["S1-02"]["reminder_threshold_minutes"] == 15.0


# ---------------------------------------------------------------------------
# 12. [P1-R2] plan_decision_rollback fails closed cleanly on corrupt/insecure external_effects_ledger.json
# ---------------------------------------------------------------------------


def test_p1_plan_decision_rollback_fails_closed_on_corrupt_or_insecure_external_effects(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "ext_ledger_corrupt_repo")
    cns_mandates.register_decision(
        repo,
        "DEC-EXT-01",
        title="External effect decision",
        blocked_cards=["S1-01"],
        target_paths=["src/app.py"],
    )
    cns_mandates.resolve_decision(repo, "DEC-EXT-01", resolution="Proceed", actor="human")

    ext_path = cns_config.resolve_repo_state_dir(repo, ".cns-local", ".eos-local") / "external_effects_ledger.json"
    ext_path.parent.mkdir(parents=True, exist_ok=True)
    # 1. Corrupt JSON must raise MandateError (never NameError or wrong return type)
    ext_path.write_text("{corrupt-json", encoding="utf-8")
    os.chmod(ext_path, 0o600)
    with pytest.raises(cns_mandates.MandateError, match="external effects ledger"):
        cns_mandates.plan_decision_rollback(repo, "DEC-EXT-01")

    # 2. Group/world-readable (0o644) ledger must also fail closed with MandateError
    ext_path.write_text(json.dumps({"effects": []}), encoding="utf-8")
    os.chmod(ext_path, 0o644)
    with pytest.raises(cns_mandates.MandateError, match="external effects ledger"):
        cns_mandates.plan_decision_rollback(repo, "DEC-EXT-01")

    # 3. Restoring valid 0o600 ledger returns normal dict plan
    os.chmod(ext_path, 0o600)
    plan = cns_mandates.plan_decision_rollback(repo, "DEC-EXT-01")
    assert isinstance(plan, dict)
    assert plan["decision_id"] == "DEC-EXT-01"


# ---------------------------------------------------------------------------
# 13. [P1-Delta] enrich_board_payload card_lifecycle_counts & app.js non-looping guard
# ---------------------------------------------------------------------------


def test_p1_delta_enrich_board_payload_card_lifecycle_counts_respects_exclude_private(tmp_path: Path) -> None:
    import cns_card_lifecycle
    import cns_site

    repo = _init_git_repo(tmp_path / "lc_counts_repo")
    pub_ep = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_ep, "EPIC_001_PUB", "Public Epic", light=True)
    ep = epic_mod.load_epic(pub_ep)
    epic_mod.new_card(ep, "S1-01", "Public archived", "S1", status="done", owns_paths=["src/a.py"])
    epic_mod.new_card(ep, "S1-02", "Public trashed", "S1", status="todo", owns_paths=["src/b.py"])

    priv_ep = repo / "internal" / "specs" / "EPIC_099_PRV"
    (repo / ".gitignore").write_text((repo / ".gitignore").read_text(encoding="utf-8") + "\ninternal/\n", encoding="utf-8")
    epic_mod.init_epic(priv_ep, "EPIC_099_PRV", "Private Epic", light=True)
    local_streams = repo / "eos" / "cns_local_streams.yaml"
    local_streams.parent.mkdir(parents=True, exist_ok=True)
    local_streams.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "priv_test",
                        "label": "Private Test",
                        "kind": "ledger",
                        "private": True,
                        "epic_dir": "internal/specs/EPIC_099_PRV",
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    pep = epic_mod.load_epic(priv_ep)
    epic_mod.new_card(pep, "S1-03", "Private trashed", "S1", status="todo", owns_paths=["src/c.py"])

    cns_card_lifecycle.archive_card(repo, pub_ep, "S1-01", actor="human", reason="done")
    cns_card_lifecycle.trash_card(repo, pub_ep, "S1-02", actor="human", reason="dup")
    cns_card_lifecycle.trash_card(repo, priv_ep, "S1-03", actor="human", reason="priv")

    ctx_all = cns_site._RepoContext(
        repo_id="lc_counts",
        raw_repo_id="lc_counts",
        repo_name="lc_counts",
        repo_root=repo,
        config_path=None,
        extra_streams_path=None,
        exclude_private=False,
        requested_writable=True,
        forced_readonly=False,
        trust_status="verified",
        trust_warnings=[],
        csrf_token="tok",
        cache_ttl_seconds=0.0,
        epic_mod=epic_mod,
        is_multi_repo=False,
    )
    enr_all = ctx_all.enrich_board_payload({})
    assert enr_all["card_lifecycle_counts"] == {"archived": 1, "trashed": 2, "total": 3}

    ctx_pub = cns_site._RepoContext(
        repo_id="lc_counts",
        raw_repo_id="lc_counts",
        repo_name="lc_counts",
        repo_root=repo,
        config_path=None,
        extra_streams_path=None,
        exclude_private=True,
        requested_writable=False,
        forced_readonly=False,
        trust_status="verified",
        trust_warnings=[],
        csrf_token="tok",
        cache_ttl_seconds=0.0,
        epic_mod=epic_mod,
        is_multi_repo=False,
    )
    enr_pub = ctx_pub.enrich_board_payload({})
    assert enr_pub["card_lifecycle_counts"] == {"archived": 1, "trashed": 1, "total": 2}


def test_p1_delta_app_js_lifecycle_error_non_looping_and_rollback_suppression() -> None:
    app_js = (REPO_ROOT / "framework" / "site_assets" / "app.js").read_text(encoding="utf-8")
    assert "lifecycleError: false" in app_js
    assert "!state.lifecycleError" in app_js
    assert "if (state.lifecycleLoaded && state.tab === \"kanban\") renderKanban();" in app_js
    assert "unreadMessageCount" in app_js
    assert "rolledBackDecIds" in app_js
    assert "decision_rolled_back" in app_js
