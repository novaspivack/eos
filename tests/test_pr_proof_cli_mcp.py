"""Tests for cns_check_pr_proof read-only MCP tool and cross-model MCP schema attribution."""

from __future__ import annotations

import inspect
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

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_mcp  # noqa: E402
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
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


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
    assert resp is not None and "result" in resp, f"Unexpected JSON-RPC error: {resp}"
    res = resp["result"]
    return bool(res["isError"]), json.loads(res["content"][0]["text"])


def _setup_pr_proof_repo(tmp_path: Path) -> tuple[Path, epic_mod.Epic]:
    repo = tmp_path / "pr_proof_mcp_repo"
    (repo / "app").mkdir(parents=True, exist_ok=True)
    (repo / "app" / "feature.py").write_text("FEATURE = 1\n", encoding="utf-8")
    (repo / "app" / "other.py").write_text("OTHER = 1\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice")
    _git(repo, "config", "user.email", "alice@example.com")

    install_mod.install(repo)

    ep_dir = repo / "specs" / "EPIC_001_PRF"
    epic_mod.init_epic(ep_dir, "EPIC_001_PRF", "Proof Test Epic", light=False, scope="Test PR proof over MCP")
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Implement feature cleanly",
        "S1",
        scope="Implement app/feature.py",
        owns_paths=["app/feature.py"],
    )
    epic_mod.new_card(
        ep,
        "S1-02",
        "Second task for claim/release schema tests",
        "S1",
        scope="Implement app/other.py",
        owns_paths=["app/other.py"],
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")

    epic_mod.run_card_verification(
        ep,
        "S1-01",
        [sys.executable, "-c", "print('verified ok')"],
    )
    epic_mod.set_status(ep, "S1-01", "done", note="Verified S1-01")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "verify S1-01")
    return repo, ep


# ---------------------------------------------------------------------------
# 1. cns_check_pr_proof Read-Only Tier, Schema & Execution
# ---------------------------------------------------------------------------


def test_cns_check_pr_proof_profile_tier_and_verdicts(tmp_path: Path) -> None:
    repo, _ep = _setup_pr_proof_repo(tmp_path)

    # Registered in read tier -> allowed in readonly (27), owner_readonly (27), cos (61), full (63); gate matrix unchanged
    assert cns_mcp.TOOL_REGISTRY["cns_check_pr_proof"].tier == "read"
    assert cns_mcp.TOOL_REGISTRY["cns_check_pr_proof"].input_schema["additionalProperties"] is False
    assert cns_mcp.evaluate_mcp_tool_gate("readonly", "read") == "allow"

    for prof, expected_count in (("readonly", 42), ("owner_readonly", 42), ("cos", 83), ("full", 85)):
        srv = cns_mcp.EosMcpServer(repo, profile=prof)
        listed = srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        assert len(listed) == expected_count
        assert "cns_check_pr_proof" in {t["name"] for t in listed}
    core_srv = cns_mcp.EosMcpServer(repo, profile="core")
    core_listed = core_srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert len(core_listed) == 20
    assert "cns_check_pr_proof" not in {t["name"] for t in core_listed}
    inbox_srv = cns_mcp.EosMcpServer(repo, profile="inbox_only")
    inbox_listed = inbox_srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert [t["name"] for t in inbox_listed] == ["cns_intake_add", "cns_intake_resolve"]

    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly", agent="ro-reviewer")

    # 1. Clean in-scope diff -> pass_verified with digest and markdown
    is_err, pass_res = _call_tool(
        ro_srv,
        "cns_check_pr_proof",
        {"epic": "EPIC_001_PRF", "cards": ["S1-01"], "diff_paths": ["app/feature.py"]},
    )
    assert is_err is False
    assert pass_res["verdict"] == "pass_verified"
    assert pass_res["passed"] is True
    assert pass_res["blast_radius"]["in_scope"] == ["app/feature.py"]
    assert pass_res["blast_radius"]["protected_escapes"] == []
    assert len(pass_res["receipt_digests"]) == 1
    assert pass_res["receipt_digests"][0]["hash_matches"] is True
    assert pass_res["receipt_digests"][0]["sha256"].startswith("sha256:")
    assert pass_res["remediation"] == []
    assert "<!-- eos-pr-summary -->" in pass_res["markdown"]
    assert str(repo) not in json.dumps(pass_res)

    # 2. include_markdown=False omits markdown; repo-contained diff_file works
    df = repo / ".eos-local" / "pr_diff.txt"
    df.parent.mkdir(parents=True, exist_ok=True)
    df.write_text("app/feature.py\n", encoding="utf-8")
    is_err, df_res = _call_tool(
        ro_srv,
        "cns_check_pr_proof",
        {"epic": "EPIC_001_PRF", "cards": ["S1-01"], "diff_file": ".eos-local/pr_diff.txt", "include_markdown": False},
    )
    assert is_err is False
    assert df_res["verdict"] == "pass_verified"
    assert "markdown" not in df_res

    # 3. Protected path escape -> fail_protected_scope_creep + remediation hint
    is_err, prot_res = _call_tool(
        ro_srv,
        "cns_check_pr_proof",
        {
            "epic": "EPIC_001_PRF",
            "cards": ["S1-01"],
            "diff_paths": ["app/feature.py", "AGENTS.md"],
            "strict": True,
        },
    )
    assert is_err is False
    assert prot_res["verdict"] == "fail_protected_scope_creep"
    assert prot_res["passed"] is False
    assert prot_res["exit_code"] == 1
    assert prot_res["blast_radius"]["protected_escapes"] == ["AGENTS.md"]
    assert any("AGENTS.md" in hint for hint in prot_res["remediation"])

    # 4. Non-protected scope creep -> warning vs fail_scope_creep under strict_scope
    is_err, warn_res = _call_tool(
        ro_srv,
        "cns_check_pr_proof",
        {"epic": "EPIC_001_PRF", "cards": ["S1-01"], "diff_paths": ["app/feature.py", "app/other.py"], "strict_scope": False},
    )
    assert is_err is False and warn_res["verdict"] == "pass_with_scope_warning"
    is_err, creep_res = _call_tool(
        ro_srv,
        "cns_check_pr_proof",
        {"epic": "EPIC_001_PRF", "cards": ["S1-01"], "diff_paths": ["app/feature.py", "app/other.py"], "strict_scope": True},
    )
    assert is_err is False and creep_res["verdict"] == "fail_scope_creep"

    # 5. Post-verify Git HEAD drift detection
    (repo / "app" / "feature.py").write_text("FEATURE = 2\n", encoding="utf-8")
    _git(repo, "add", "app/feature.py")
    _git(repo, "commit", "-m", "post-verify edit without re-verify")
    is_err, drift_res = _call_tool(
        ro_srv,
        "cns_check_pr_proof",
        {
            "epic": "EPIC_001_PRF",
            "cards": ["S1-01"],
            "diff_paths": ["app/feature.py"],
            "head": "HEAD",
            "require_head_match": True,
        },
    )
    assert is_err is False
    assert drift_res["verdict"] == "fail_stale_or_invalid_evidence"
    assert drift_res["receipts"]["drifted"] >= 1
    assert drift_res["cards"][0]["head_drifted"] is True
    assert "app/feature.py" in drift_res["cards"][0]["drifted_files"]


def test_cns_check_pr_proof_rejects_path_traversal_and_unknown_args(tmp_path: Path) -> None:
    repo, _ep = _setup_pr_proof_repo(tmp_path)
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("SECRET_OUTSIDE\n", encoding="utf-8")
    escape_link = repo / "escape_link.txt"
    escape_link.symlink_to(outside)

    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly")

    # Unknown args rejected by strict schema
    is_err, bad_schema = _call_tool(ro_srv, "cns_check_pr_proof", {"pr_meta_file": str(outside)})
    assert is_err is True and bad_schema["error_type"] == "InvalidArgumentsError"

    # diff_file traversal / absolute / symlink escape rejected
    for bad_df in (str(outside), "../outside_secret.txt", "escape_link.txt", ".git/HEAD"):
        is_err, df_err = _call_tool(ro_srv, "cns_check_pr_proof", {"diff_file": bad_df})
        assert is_err is True
        assert "SECRET_OUTSIDE" not in json.dumps(df_err)

    # diff_paths traversal / absolute rejected
    for bad_dp in (["../outside_secret.txt"], ["/etc/passwd"]):
        is_err, dp_err = _call_tool(ro_srv, "cns_check_pr_proof", {"diff_paths": bad_dp})
        assert is_err is True

    # cards / epic traversal rejected
    is_err, c_err = _call_tool(ro_srv, "cns_check_pr_proof", {"cards": ["../../outside"]})
    assert is_err is True
    is_err, e_err = _call_tool(ro_srv, "cns_check_pr_proof", {"epic": "../outside"})
    assert is_err is True


# ---------------------------------------------------------------------------
# 2. Cross-Model Attribution on cns_claim & cns_release (and skip denied)
# ---------------------------------------------------------------------------


def test_cns_claim_and_release_cross_model_schema_and_skip_denied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _ep = _setup_pr_proof_repo(tmp_path)
    full_srv = cns_mcp.EosMcpServer(repo, profile="full", agent="gemini-worker")

    # Schema exposes model_family on cns_claim and auditor_model_family / auditor_tool on cns_release
    claim_props = cns_mcp.TOOL_REGISTRY["cns_claim"].input_schema["properties"]
    release_props = cns_mcp.TOOL_REGISTRY["cns_release"].input_schema["properties"]
    assert "model_family" in claim_props
    assert "auditor_model_family" in release_props
    assert "auditor_tool" in release_props
    assert "skip_cross_model" not in claim_props
    assert "skip_cross_model" not in release_props

    # --skip-cross-model / skip_cross_model are strictly denied over MCP
    for tool_name, payload in (
        ("cns_claim", {"card_id": "S1-02", "skip_cross_model": True}),
        ("cns_release", {"card_id": "S1-02", "skip_cross_model": True}),
    ):
        is_err, rej = _call_tool(full_srv, tool_name, payload)
        assert is_err is True and rej["error_type"] == "InvalidArgumentsError"

    for esc in ("cns_skip_cross_model", "skip_cross_model", "skip-cross-model"):
        is_err, esc_res = _call_tool(full_srv, esc, {})
        assert is_err is True
        assert esc_res["error_type"] == "HumanOnlyEscapeDenied"
        assert esc_res["gate_decision"] == "deny_human_only"

    # End-to-end call works cleanly against current epic.py
    is_err, cl_res = _call_tool(
        full_srv,
        "cns_claim",
        {"card_id": "S1-02", "model_family": "google_gemini"},
    )
    assert is_err is False
    assert cl_res["writer_model_family"] == "google_gemini"

    is_err, rel_res = _call_tool(
        full_srv,
        "cns_release",
        {
            "card_id": "S1-02",
            "status": "done",
            "auditor_model_family": "anthropic_claude",
            "auditor_tool": "claude-code",
        },
    )
    assert is_err is False
    assert rel_res["auditor_model_family"] == "anthropic_claude"
    assert rel_res["auditor_tool"] == "claude-code"

    # Also verify inspect.signature forwarding when claim_card / release_card accept the new kwargs
    captured_claim: dict[str, Any] = {}
    captured_release: dict[str, Any] = {}
    orig_claim = epic_mod.claim_card
    orig_release = epic_mod.release_card

    def _spy_claim(epic, card_id, *, model_family=None, **kwargs):  # type: ignore[no-untyped-def]
        captured_claim["model_family"] = model_family
        return orig_claim(epic, card_id, **kwargs)

    def _spy_release(epic, card_id, *, auditor_model_family=None, auditor_tool=None, **kwargs):  # type: ignore[no-untyped-def]
        captured_release["auditor_model_family"] = auditor_model_family
        captured_release["auditor_tool"] = auditor_tool
        return orig_release(epic, card_id, **kwargs)

    monkeypatch.setattr(epic_mod, "claim_card", _spy_claim)
    monkeypatch.setattr(epic_mod, "release_card", _spy_release)

    is_err, _ = _call_tool(
        full_srv,
        "cns_release",
        {"card_id": "S1-02", "status": "todo"},
    )
    assert is_err is False
    is_err, _ = _call_tool(
        full_srv,
        "cns_claim",
        {"card_id": "S1-02", "model_family": "openai"},
    )
    assert is_err is False
    assert captured_claim["model_family"] == "openai"

    is_err, _ = _call_tool(
        full_srv,
        "cns_release",
        {
            "card_id": "S1-02",
            "status": "done",
            "auditor_model_family": "google_gemini",
            "auditor_tool": "antigravity",
        },
    )
    assert is_err is False
    assert captured_release == {
        "auditor_model_family": "google_gemini",
        "auditor_tool": "antigravity",
    }
    assert inspect.signature(epic_mod.claim_card)  # sanity check inspect remained intact


def test_cns_check_pr_proof_redacts_nested_private_epics_cards_pairs_and_markdown(tmp_path: Path) -> None:
    repo, pub_ep = _setup_pr_proof_repo(tmp_path)
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")

    # Private visibility card inside public epic with secret agents, title, owns_paths, and verify receipt
    epic_mod.new_card(
        pub_ep,
        "S1-99",
        "SECRET_VIS_PRIVATE_TITLE",
        "S1",
        scope="Private task inside public epic",
        owns_paths=[".eos-local/priv_card_secret.py"],
    )
    s199_path = pub_ep.work / "S1-99.md"
    s199_txt = s199_path.read_text(encoding="utf-8").replace(
        "status: todo\n",
        "status: done\nvisibility: private\nagent: secret-writer-agent\nskeptic_by: secret-auditor-agent\nwriter_model_family: gemini\nauditor_model_family: claude\n",
        1,
    )
    s199_path.write_text(s199_txt, encoding="utf-8")

    # Private epics_dir under internal/private-ops (discovered by cns_proof) AND nested .eos-local/private/EPIC_097_LOC
    sec_ep_dir = repo / "internal" / "private-ops" / "EPIC_099_SEC"
    epic_mod.init_epic(sec_ep_dir, "EPIC_099_SEC", "Top Secret Nested Epic", light=False, scope="Secret scope")
    sec_ep = epic_mod.load_epic(sec_ep_dir)
    epic_mod.new_card(
        sec_ep,
        "S1-88",
        "SECRET_NESTED_PR_CARD_TITLE",
        "S1",
        scope="Nested secret scope",
        owns_paths=["internal/private-ops/secret_module.py"],
    )
    s188_path = sec_ep.work / "S1-88.md"
    s188_txt = s188_path.read_text(encoding="utf-8").replace(
        "status: todo\n",
        "status: in_progress\nagent: sec-ops-writer\nskeptic_by: sec-ops-auditor\nwriter_model_family: gemini\nauditor_model_family: claude\n",
        1,
    )
    s188_path.write_text(s188_txt, encoding="utf-8")
    epic_mod.run_card_verification(sec_ep, "S1-88", [sys.executable, "-c", "print('sec ok')"])

    loc_ep_dir = repo / ".eos-local" / "private" / "EPIC_097_LOC"
    epic_mod.init_epic(loc_ep_dir, "EPIC_097_LOC", "Local Nested Private Epic", light=False, scope="Local secret scope")
    loc_ep = epic_mod.load_epic(loc_ep_dir)
    epic_mod.new_card(
        loc_ep,
        "S1-66",
        "SECRET_LOCAL_PR_CARD_TITLE",
        "S1",
        scope="Local nested scope",
        owns_paths=[".eos-local/private/local_secret.py"],
    )
    s166_path = loc_ep.work / "S1-66.md"
    s166_txt = s166_path.read_text(encoding="utf-8").replace(
        "status: todo\n",
        "status: in_progress\nagent: loc-ops-writer\nskeptic_by: loc-ops-auditor\nwriter_model_family: gemini\nauditor_model_family: claude\n",
        1,
    )
    s166_path.write_text(s166_txt, encoding="utf-8")
    epic_mod.run_card_verification(loc_ep, "S1-66", [sys.executable, "-c", "print('loc ok')"])

    local_streams = repo / ".eos-local" / "cns_local_streams.yaml"
    local_streams.write_text(
        "streams:\n"
        "  - id: priv-ops-dir\n"
        "    title: Private Ops Epics Dir\n"
        "    kind: epics_dir\n"
        "    path: internal/private-ops\n"
        "    private: true\n"
        "  - id: local-priv-dir\n"
        "    title: Local Private Epics Dir\n"
        "    kind: epics_dir\n"
        "    path: .eos-local/private\n"
        "    private: true\n",
        encoding="utf-8",
    )

    for prof in ("readonly", "cos"):
        srv = cns_mcp.EosMcpServer(repo, profile=prof, agent="reviewer")
        is_err, res = _call_tool(
            srv,
            "cns_check_pr_proof",
            {
                "cards": ["EPIC_001_PRF/S1-01", "EPIC_001_PRF/S1-99", "EPIC_099_SEC/S1-88"],
                "diff_paths": ["app/feature.py"],
                "include_markdown": True,
            },
        )
        assert is_err is False
        dumped = json.dumps(res)
        for forbidden in (
            "EPIC_099_SEC",
            "internal/private-ops",
            ".eos-local/priv_card_secret.py",
            "SECRET_VIS_PRIVATE_TITLE",
            "SECRET_NESTED_PR_CARD_TITLE",
            "secret-writer-agent",
            "secret-auditor-agent",
            "sec-ops-writer",
            "sec-ops-auditor",
        ):
            assert forbidden not in dumped, f"Leaked {forbidden!r} in {prof} cns_check_pr_proof"

        assert "EPIC_099_SEC" not in (res.get("epics") or [])
        assert "EPIC_099_SEC" not in str(res.get("epic") or "")
        assert "[redacted]" in (res.get("epics") or [])

        priv_cards = [c for c in res["cards"] if c.get("is_private")]
        assert len(priv_cards) == 2
        for pc in priv_cards:
            assert pc["title"] == "[REDACTED PRIVATE CARD]"
            assert pc["verify_receipts"] == []
            assert pc["owns_paths"] == []
            assert pc["cross_model"] == {"summary": "[redacted]"}

        priv_pairs = [p for p in res["cross_model"]["pairs"] if p["card_id"] in ("S1-99", "S1-88")]
        assert len(priv_pairs) == 2
        for pair in priv_pairs:
            assert pair["writer_agent"] == "[redacted]"
            assert pair["auditor_agent"] == "[redacted]"
            assert pair["summary"] == "[redacted]"

        # Also check nested .eos-local/private/EPIC_097_LOC direct invocation
        is_err2, res_priv_only = _call_tool(
            srv,
            "cns_check_pr_proof",
            {"epic": ".eos-local/private/EPIC_097_LOC", "cards": ["S1-66"], "diff_paths": ["app/feature.py"]},
        )
        assert is_err2 is False
        assert res_priv_only["epic"] == "[redacted]"
        assert res_priv_only["epics"] == ["[redacted]"]
        dumped2 = json.dumps(res_priv_only)
        for forbidden2 in (
            "EPIC_097_LOC",
            ".eos-local/",
            "SECRET_LOCAL_PR_CARD_TITLE",
            "loc-ops-writer",
            "loc-ops-auditor",
        ):
            assert forbidden2 not in dumped2, f"Leaked {forbidden2!r} in local private cns_check_pr_proof"
