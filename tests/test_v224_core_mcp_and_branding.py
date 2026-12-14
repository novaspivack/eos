"""Tests for SwarmCNS v2.2.4 core MCP profile card status/archive and mcp config branding."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_mcp  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _setup_repo(tmp_path: Path, *, name: str = "v224_mcp_repo", skeptic_auto: bool = False) -> tuple[Path, epic_mod.Epic]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")

    (repo / "eos").mkdir()
    skeptic_yaml = "skeptic:\n  auto_on_done: true\n" if skeptic_auto else ""
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        f"repo_id: {name}\n{skeptic_yaml}",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "INCOMPLETE" / "IN-PROCESS" / "EPIC_001_COR"
    epic_mod.init_epic(ep_dir, "EPIC_001_COR", "Core MCP Status & Branding Test Epic", light=False)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "First task",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        [],
        "Test blocking and reopening via core MCP.",
        acceptance=["- [x] Ready for test"],
    )
    epic_mod.new_card(
        ep,
        "S1-02",
        "Second task",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        [],
        "Test archiving via core MCP.",
        acceptance=["- [ ] Unchecked criterion"],
    )
    _git(repo, "add", "eos", "specs")
    _git(repo, "commit", "-m", "seed repo")
    return repo, ep


def _call_tool(
    server: cns_mcp.EosMcpServer,
    name: str,
    arguments: dict[str, Any] | None = None,
    *,
    req_id: int = 1,
) -> tuple[bool, dict[str, Any]]:
    resp = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        }
    )
    assert resp is not None
    res = resp["result"]
    payload = json.loads(res["content"][0]["text"])
    return bool(res.get("isError")), payload


def test_core_profile_exposes_20_tools_with_card_status_and_archive() -> None:
    assert len(cns_mcp.TOOL_REGISTRY) == 78
    assert len(cns_mcp.CORE_PROFILE_TOOLS) == 20
    assert "cns_card_status" in cns_mcp.CORE_PROFILE_TOOLS
    assert "cns_card_archive" in cns_mcp.CORE_PROFILE_TOOLS
    assert "cns_trust_status" not in cns_mcp.CORE_PROFILE_TOOLS
    assert "cns_check_pr_proof" not in cns_mcp.CORE_PROFILE_TOOLS

    spec = cns_mcp.TOOL_REGISTRY["cns_card_status"]
    assert spec.tier == "cos_write"
    assert spec.effect_class == "change"
    assert spec.input_schema["additionalProperties"] is False


def test_profile_tool_counts_and_core_status_archive_workflow(tmp_path: Path) -> None:
    repo, ep = _setup_repo(tmp_path)

    expected_counts = {
        "readonly": 37,
        "owner_readonly": 37,
        "inbox_only": 2,
        "core": 20,
        "cos": 76,
        "full": 78,
    }
    for prof, expected in expected_counts.items():
        srv = cns_mcp.EosMcpServer(repo, profile=prof)
        listed = srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        names = {t["name"] for t in listed}
        assert len(listed) == expected, f"{prof}: expected {expected}, got {len(listed)}"
        if prof in ("readonly", "owner_readonly", "cos", "full"):
            assert "cns_trust_status" in names
            assert "cns_check_pr_proof" in names

    core_srv = cns_mcp.EosMcpServer(repo, profile="core", agent="core-worker")
    core_tools = {t["name"] for t in core_srv.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]}
    assert core_tools == cns_mcp.CORE_PROFILE_TOOLS
    assert len(core_tools) == 20
    assert "cns_card_status" in core_tools
    assert "cns_card_archive" in core_tools

    # 1. Mark S1-01 blocked WITHOUT claiming (agent remains None)
    is_err, blk = _call_tool(
        core_srv,
        "cns_card_status",
        {
            "card_id": "S1-01",
            "status": "blocked",
            "note": "Blocked on external schema",
            "awaiting": "owner",
            "question": "Approve schema?",
        },
        req_id=3,
    )
    assert is_err is False, blk
    assert blk["status"] == "blocked"
    assert blk.get("agent") is None
    assert blk["awaiting"] == "owner"
    assert blk["question"] == "Approve schema?"
    parsed_blk = epic_mod.parse_card(ep.work / "S1-01.md")
    assert parsed_blk.status == "blocked"
    assert parsed_blk.opt("agent") is None

    # 2. Reopen blocked card back to todo (and clear awaiting)
    is_err, reopen_blk = _call_tool(
        core_srv,
        "cns_card_status",
        {
            "card_id": "S1-01",
            "status": "todo",
            "note": "Owner approved schema; reopening to todo",
            "clear_awaiting": True,
        },
        req_id=4,
    )
    assert is_err is False, reopen_blk
    assert reopen_blk["status"] == "todo"
    assert reopen_blk.get("awaiting") is None

    # 3. Mark done, then reopen done card back to todo
    is_err, done_res = _call_tool(
        core_srv,
        "cns_card_status",
        {"card_id": "S1-01", "status": "done", "note": "Completed verification"},
        req_id=5,
    )
    assert is_err is False, done_res
    assert done_res["status"] == "done"

    is_err, reopen_done = _call_tool(
        core_srv,
        "cns_card_status",
        {"card_id": "S1-01", "status": "todo", "note": "Regression found; reopening"},
        req_id=6,
    )
    assert is_err is False, reopen_done
    assert reopen_done["status"] == "todo"

    # 4. Archive S1-02 cleanly from core profile
    is_err, arch_res = _call_tool(
        core_srv,
        "cns_card_archive",
        {"card_id": "S1-02", "reason": "Superseded during core triage"},
        req_id=7,
    )
    assert is_err is False, arch_res
    assert not (ep.work / "S1-02.md").exists()
    assert (ep.eos / "archive" / "S1-02.md").is_file()

    # 5. Rejects empty note and unknown status via schema/handler
    is_err, empty_note_err = _call_tool(
        core_srv,
        "cns_card_status",
        {"card_id": "S1-01", "status": "blocked", "note": "   "},
        req_id=8,
    )
    assert is_err is True

    is_err, bad_status_err = _call_tool(
        core_srv,
        "cns_card_status",
        {"card_id": "S1-01", "status": "moved", "note": "Not allowed here"},
        req_id=9,
    )
    assert is_err is True
    assert bad_status_err["error_type"] == "InvalidArgumentsError"

    # 6. Moved card honors --reopen invariant and clear_agent clears active agent
    epic_mod.set_status(ep, "S1-01", "in_progress", note="Assign agent", agent="worker-a")
    is_err, clr_res = _call_tool(
        core_srv,
        "cns_card_status",
        {"card_id": "S1-01", "status": "todo", "note": "Hand off", "clear_agent": True},
        req_id=10,
    )
    assert is_err is False, clr_res
    assert clr_res.get("agent") is None

    epic_mod.set_status(ep, "S1-01", "moved", note="Moved away", moved_to="EPIC_002_OTH/S1-01")
    is_err, no_reopen = _call_tool(
        core_srv,
        "cns_card_status",
        {"card_id": "S1-01", "status": "todo", "note": "Try without reopen"},
        req_id=11,
    )
    assert is_err is True
    assert "--reopen" in no_reopen["message"]

    is_err, with_reopen = _call_tool(
        core_srv,
        "cns_card_status",
        {"card_id": "S1-01", "status": "todo", "note": "Reopen back to this epic", "reopen": True},
        req_id=12,
    )
    assert is_err is False, with_reopen
    assert with_reopen["status"] == "todo"


def test_cns_card_status_honors_skeptic_qa_and_denied_in_readonly_profiles(tmp_path: Path) -> None:
    repo, _ep = _setup_repo(tmp_path, name="skeptic_mcp_repo", skeptic_auto=True)

    # Denied in readonly, owner_readonly, and inbox_only
    for prof in ("readonly", "owner_readonly", "inbox_only"):
        srv = cns_mcp.EosMcpServer(repo, profile=prof)
        is_err, denied = _call_tool(
            srv,
            "cns_card_status",
            {"card_id": "S1-02", "status": "blocked", "note": "Must be denied"},
        )
        assert is_err is True
        assert denied["error_type"] == "ProfileDeniedError"
        assert denied["gate_decision"] == "deny_profile"
        assert denied["outcome_state"] == "refused"

    # Enforces Skeptic QA on done transition in core profile (S1-02 has unchecked acceptance item)
    core_srv = cns_mcp.EosMcpServer(repo, profile="core")
    is_err, sk_err = _call_tool(
        core_srv,
        "cns_card_status",
        {"card_id": "S1-02", "status": "done", "note": "Try premature done"},
    )
    assert is_err is True
    assert sk_err["error_type"] == "SkepticQaError"


def test_mcp_config_uses_swarmcns_server_key_across_all_clients(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, _ep = _setup_repo(tmp_path, name="mcp_branding_repo")

    rc = epic_mod.main(["mcp", "config", "--repo", str(repo), "--client", "generic"])
    assert rc == 0
    generic_cfg = json.loads(capsys.readouterr().out)
    assert "swarmcns" in generic_cfg["mcpServers"]
    assert "eos" not in generic_cfg["mcpServers"]

    for client in cns_mcp.VALID_MCP_CLIENTS:
        spec = cns_mcp.MCP_CLIENT_SPECS[client]
        assert spec.wrapper_path[-1] == "swarmcns", f"{client} wrapper_path still uses {spec.wrapper_path!r}"
        cfg = cns_mcp.build_mcp_client_config(repo, client=client)
        node: Any = cfg
        for key in spec.wrapper_path[:-1]:
            node = node[key]
        assert "swarmcns" in node
        assert "eos" not in node

    codex_toml = cns_mcp.format_mcp_client_config(repo, client="codex")
    assert "[mcp_servers.swarmcns]" in codex_toml
    assert "[mcp_servers.eos]" not in codex_toml

    goose_yaml = yaml.safe_load(cns_mcp.format_mcp_client_config(repo, client="goose"))
    assert goose_yaml["extensions"]["swarmcns"]["name"] == "swarmcns"
    assert "eos" not in goose_yaml["extensions"]
