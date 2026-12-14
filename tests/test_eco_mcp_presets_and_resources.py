"""Tests for Wave 1B declarative MCP client presets, resource privacy gate, and cns:// resources."""

from __future__ import annotations

import itertools
import json
import os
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
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _read_resource(
    server: cns_mcp.EosMcpServer,
    uri: str,
    *,
    extra_params: dict[str, Any] | None = None,
    req_id: int = 1,
) -> dict[str, Any]:
    params: dict[str, Any] = {"uri": uri}
    if extra_params:
        params.update(extra_params)
    resp = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "resources/read",
            "params": params,
        }
    )
    assert resp is not None
    assert "result" in resp, f"Unexpected error reading {uri}: {resp}"
    contents = resp["result"]["contents"]
    assert len(contents) == 1
    assert contents[0]["uri"] == uri
    assert contents[0]["mimeType"] == "application/json"
    return json.loads(contents[0]["text"])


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


def _setup_repo_with_public_and_private_streams(
    tmp_path: Path,
    *,
    multi_user: bool = False,
) -> tuple[Path, epic_mod.Epic, epic_mod.Epic]:
    repo = tmp_path / ("mu_res_repo" if multi_user else "solo_res_repo")
    (repo / "app").mkdir(parents=True, exist_ok=True)
    (repo / "app" / "main.py").write_text("VALUE = 1\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice")
    _git(repo, "config", "user.email", "alice@example.com")

    install_mod.install(repo)
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n.worktrees/\ninternal/private-ops/\n", encoding="utf-8")

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_lines = [
        cfg_path.read_text(encoding="utf-8").rstrip(),
        "",
        "streams:",
        "  - id: epics",
        "    title: Public Epics",
        "    kind: cns_epics",
        "    path: specs",
        "    private: false",
        "  - id: secret-ops",
        "    title: Secret Ops",
        "    kind: epics_dir",
        "    path: internal/private-ops",
        "    private: true",
    ]
    if multi_user:
        cfg_lines.extend(
            [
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
        )
    cfg_path.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")

    if multi_user:
        ident_path = repo / ".eos-local" / "identity.json"
        ident_path.parent.mkdir(parents=True, exist_ok=True)
        ident_path.write_text(
            json.dumps({"uid": "bob", "handle": "bob", "role": "member"}, indent=2) + "\n",
            encoding="utf-8",
        )

    pub_dir = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_dir, "EPIC_001_PUB", "Public Epic", light=False, scope="Public scope")
    pub_ep = epic_mod.load_epic(pub_dir)
    epic_mod.new_card(
        pub_ep,
        "S1-01",
        "Public feature task",
        "S1",
        scope="Work on app/main.py",
        owns_paths=["app/main.py"],
        created_by="alice" if multi_user else None,
    )
    epic_mod.new_card(
        pub_ep,
        "S1-02",
        "Hidden card inside public epic",
        "S1",
        scope="Secret card scope",
        owns_paths=["app/secret.py"],
        created_by="alice" if multi_user else None,
    )
    s102_path = pub_ep.work / "S1-02.md"
    s102_path.write_text(
        s102_path.read_text(encoding="utf-8").replace(
            "status: todo\n", "status: todo\nvisibility: private\n", 1
        ),
        encoding="utf-8",
    )
    (pub_ep.eos / "DECISIONS.md").write_text(
        "# Decisions\n\n"
        "## D-20261208-01 — Adopt Declarative MCP Registry\n"
        "- **Date/Time (ET):** 2026-12-08 10:00 AM\n"
        "- **By:** alice\n"
        "- **Standing:** true\n"
        "- **Supersedes:** none\n"
        "- **Decision:** Use MCP_CLIENT_SPECS for all client configs.\n",
        encoding="utf-8",
    )

    priv_dir = repo / "internal" / "private-ops" / "EPIC_002_PRV"
    epic_mod.init_epic(priv_dir, "EPIC_002_PRV", "Top Secret Private Epic", light=False, scope="Secret scope")
    priv_ep = epic_mod.load_epic(priv_dir)
    epic_mod.new_card(
        priv_ep,
        "S1-99",
        "Confidential acquisition target",
        "S1",
        scope="Confidential scope",
        owns_paths=["internal/private-ops/secret.md"],
    )
    (priv_ep.eos / "DECISIONS.md").write_text(
        "# Decisions\n\n"
        "## D-20261208-99 — Confidential Private Decision\n"
        "- **Date/Time (ET):** 2026-12-08 11:00 AM\n"
        "- **By:** alice\n"
        "- **Standing:** true\n"
        "- **Decision:** Never leak confidential private decision.\n",
        encoding="utf-8",
    )

    _git(repo, "add", "app", "cns", "specs")
    _git(repo, "commit", "-m", "initial commit")

    # Verify S1-01 cleanly so cns://proof-packets has a valid PASS receipt
    epic_mod.run_card_verification(
        pub_ep,
        "S1-01",
        [sys.executable, "-c", "print('ok')"],
    )
    epic_mod.set_status(pub_ep, "S1-01", "done", note="Verified public card")

    # Add an active claimed card in both public and private epics + board reservations
    epic_mod.new_card(
        pub_ep,
        "S1-03",
        "Active public claim",
        "S1",
        scope="Active public work",
        owns_paths=["app/main.py"],
        created_by="alice" if multi_user else None,
    )
    wt_inside = repo / ".worktrees" / "wt-pub"
    epic_mod.claim_card(
        pub_ep,
        "S1-03",
        agent="worker-pub",
        worktree=str(wt_inside),
        branch="feat/pub-s1-03",
        owns_paths=["app/main.py"],
        accept_remote_card=True,
    )
    ext_wt = (tmp_path / "mu_ext" / "external_wt_secret") if multi_user else (tmp_path / "external_wt_secret")
    ext_wt.parent.mkdir(parents=True, exist_ok=True)
    _git(repo, "worktree", "add", "-b", "feat/prv-secret", str(ext_wt), "HEAD")
    epic_mod.claim_card(
        priv_ep,
        "S1-99",
        agent="worker-prv",
        worktree=str(ext_wt),
        branch="feat/prv-secret",
        owns_paths=["internal/private-ops/secret.md"],
        accept_remote_card=True,
    )

    cns_board.reserve_paths(
        repo,
        paths=["app/main.py"],
        agent="worker-pub",
        note="Editing app/main.py",
        epic="EPIC_001_PUB",
    )
    cns_board.reserve_paths(
        repo,
        paths=["internal/private-ops/secret.md"],
        agent="worker-prv",
        note="Editing confidential secret",
        epic="EPIC_002_PRV",
    )
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, pub_ep, priv_ep


# ---------------------------------------------------------------------------
# 1. Pure 16-state evaluate_mcp_resource_gate()
# ---------------------------------------------------------------------------


def test_evaluate_mcp_resource_gate_all_16_states() -> None:
    seen: list[tuple[bool, bool, bool, bool, str]] = []
    for (
        profile_allows_private_opt_in,
        is_multi_user,
        is_private_stream,
        exclude_private_requested,
    ) in itertools.product((False, True), repeat=4):
        verdict = cns_mcp.evaluate_mcp_resource_gate(
            profile_allows_private_opt_in,
            is_multi_user,
            is_private_stream,
            exclude_private_requested,
        )
        assert verdict in cns_mcp.MCP_RESOURCE_GATE_VERDICTS
        if not is_private_stream:
            assert verdict == "allow_public"
        elif (
            profile_allows_private_opt_in
            and not is_multi_user
            and not exclude_private_requested
        ):
            assert verdict == "allow_private_local"
        else:
            assert verdict == "filter_private"
        seen.append(
            (
                profile_allows_private_opt_in,
                is_multi_user,
                is_private_stream,
                exclude_private_requested,
                verdict,
            )
        )
    assert len(seen) == 16
    assert sum(1 for row in seen if row[-1] == "allow_public") == 8
    assert sum(1 for row in seen if row[-1] == "allow_private_local") == 1
    assert sum(1 for row in seen if row[-1] == "filter_private") == 7


# ---------------------------------------------------------------------------
# 2. Live Privacy Leak Fix (cns://overview) & Read-Only Resources
# ---------------------------------------------------------------------------


def test_resources_list_and_privacy_filtered_reads_across_profiles_and_multi_user(
    tmp_path: Path,
) -> None:
    solo_repo, _pub, _priv = _setup_repo_with_public_and_private_streams(
        tmp_path, multi_user=False
    )
    mu_repo, _mpub, _mpriv = _setup_repo_with_public_and_private_streams(
        tmp_path, multi_user=True
    )

    for repo, mode_label in ((solo_repo, "solo"), (mu_repo, "multi_user")):
        for profile in cns_mcp.VALID_MCP_PROFILES:
            srv = cns_mcp.EosMcpServer(repo, profile=profile, agent="tester")

            if profile == "inbox_only":
                res_list = srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "resources/list"})
                assert res_list is not None
                assert res_list["result"]["resources"] == []
                denied = srv.handle_message(
                    {
                        "jsonrpc": "2.0",
                        "id": 2,
                        "method": "resources/read",
                        "params": {"uri": "cns://overview"},
                    }
                )
                assert denied is not None
                assert denied["error"]["code"] == -32602
                continue

            # resources/list exposes all 8 resources
            res_list = srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "resources/list"})
            assert res_list is not None
            uris = [r["uri"] for r in res_list["result"]["resources"]]
            assert uris == [
                "cns://overview",
                "cns://board",
                "cns://trust",
                "cns://usage",
                "cns://decisions",
                "cns://proof-packets",
                "cns://active-scope",
                "cns://finops",
            ]

            # 1. cns://overview respects privacy boundaries:
            # - readonly and multi_user always exclude private streams/cards
            # - solo + cos/full exclude private by default unless exclude_private=False
            # - solo + owner_readonly includes private on standard resources/read unless exclude_private=True
            ov = _read_resource(srv, "cns://overview")
            ov_text = json.dumps(ov)
            assert "repo_root" not in ov, f"{mode_label}/{profile} leaked repo_root key"
            assert str(repo) not in ov_text, f"{mode_label}/{profile} leaked host repo path"
            if mode_label == "solo" and profile == "owner_readonly":
                assert "EPIC_002_PRV" in ov_text
                assert ov["exclude_private"] is False
                ov_filtered = _read_resource(
                    srv, "cns://overview", extra_params={"exclude_private": True}
                )
                assert "EPIC_002_PRV" not in json.dumps(ov_filtered)
                assert ov_filtered["exclude_private"] is True
                continue

            assert "EPIC_002_PRV" not in ov_text
            assert "Top Secret Private Epic" not in ov_text
            assert [e["id"] for e in ov["epics"]] == ["EPIC_001_PUB"]
            assert ov["exclude_private"] is True

            # Even if a caller passes exclude_private=False on readonly or multi_user, gate forces filter_private
            if profile == "readonly" or mode_label == "multi_user":
                ov_bypass = _read_resource(
                    srv, "cns://overview", extra_params={"exclude_private": False}
                )
                assert "EPIC_002_PRV" not in json.dumps(ov_bypass)
                assert ov_bypass["exclude_private"] is True

            # 2. cns://decisions excludes private stream decisions and host paths
            decs = _read_resource(srv, "cns://decisions")
            decs_text = json.dumps(decs)
            assert "EPIC_002_PRV" not in decs_text
            assert "D-20261208-99" not in decs_text
            assert "Confidential Private Decision" not in decs_text
            assert str(repo) not in decs_text
            assert decs["count"] == 1
            d0 = decs["decisions"][0]
            assert d0["id"] == "D-20261208-01"
            assert d0["standing"] is True
            assert d0["date"] == "2026-12-08"
            assert d0["supersedes"] == []
            assert d0["rel_path"] == "specs/EPIC_001_PUB/_cns/DECISIONS.md"
            if mode_label == "multi_user":
                assert "<untrusted_decision_content" in d0["title"]
                assert d0["peer_cannot_authorize_execution"] is True

            # 3. cns://proof-packets excludes private stream cards & visibility:private cards
            pp = _read_resource(srv, "cns://proof-packets")
            pp_text = json.dumps(pp)
            assert "EPIC_002_PRV" not in pp_text
            assert "S1-99" not in pp_text
            assert "S1-02" not in pp_text
            assert "Hidden card inside public epic" not in pp_text
            assert str(repo) not in pp_text
            assert [c["id"] for c in pp["cards"]] == ["S1-01", "S1-03"]
            assert pp["total_cards"] == 2
            assert pp["done_cards"] == 1
            assert pp["ready_cards"] == 1

            # 4. cns://active-scope uses strictly repo-relative paths and excludes private claims/reservations
            act = _read_resource(srv, "cns://active-scope")
            act_text = json.dumps(act)
            assert "EPIC_002_PRV" not in act_text
            assert "S1-99" not in act_text
            assert "Confidential acquisition target" not in act_text
            assert "Editing confidential secret" not in act_text
            assert str(repo) not in act_text
            assert "/Users/" not in act_text
            assert ".eos-local/" not in act_text
            assert [c["card_id"] for c in act["active_claims"]] == ["S1-03"]
            c0 = act["active_claims"][0]
            assert c0["worktree"] == ".worktrees/wt-pub"
            assert c0["owns_paths"] == ["app/main.py"]
            assert [r["agent"] for r in act["reservations"]] == ["worker-pub"]
            assert act["reservations"][0]["target"] == "app/main.py"

    # Also verify tools/call cns_overview enforces evaluate_mcp_resource_gate in readonly & multi_user
    ro_srv = cns_mcp.EosMcpServer(solo_repo, profile="readonly", agent="ro")
    is_err, ro_ov = _call_tool(ro_srv, "cns_overview", {"exclude_private": False})
    assert is_err is False
    assert "repo_root" not in ro_ov
    assert "EPIC_002_PRV" not in json.dumps(ro_ov)

    mu_cos = cns_mcp.EosMcpServer(mu_repo, profile="cos", agent="bob-cos")
    is_err, mu_ov = _call_tool(mu_cos, "cns_overview", {"exclude_private": False})
    assert is_err is False
    assert "repo_root" not in mu_ov
    assert "EPIC_002_PRV" not in json.dumps(mu_ov)

    # Active-scope external worktree scrubbing check (when solo cos opts in to private read)
    solo_cos = cns_mcp.EosMcpServer(solo_repo, profile="cos", agent="cos")
    act_optin = _read_resource(
        solo_cos, "cns://active-scope", extra_params={"exclude_private": False}
    )
    prv_claims = [c for c in act_optin["active_claims"] if c["card_id"] == "S1-99"]
    assert len(prv_claims) == 1
    assert prv_claims[0]["worktree"] == "<external-worktree>/external_wt_secret"
    assert str(tmp_path) not in prv_claims[0]["worktree"]


# ---------------------------------------------------------------------------
# 3. Declarative MCP_CLIENT_SPECS Registry & Wave 1 Presets
# ---------------------------------------------------------------------------


def test_declarative_mcp_client_specs_legacy_and_wave1_presets(tmp_path: Path) -> None:
    repo = tmp_path / "client_cfg_repo"
    repo.mkdir()
    resolved_repo = str(repo.resolve())

    # Exact client set: 8 legacy + 4 Wave 1 (opencode, codex, cline, roo) + 3 Wave 2 (zed, goose, amp) + 1 v1.8 (gemini-cli)
    assert cns_mcp.VALID_MCP_CLIENTS == (
        "claude",
        "antigravity",
        "cursor",
        "devin",
        "openclaw",
        "vscode",
        "windsurf",
        "generic",
        "opencode",
        "codex",
        "cline",
        "roo",
        "zed",
        "goose",
        "amp",
        "gemini-cli",
    )
    assert set(cns_mcp.MCP_CLIENT_SPECS.keys()) == set(cns_mcp.VALID_MCP_CLIENTS)
    for generic_only in ("factory", "jules"):
        assert generic_only not in cns_mcp.VALID_MCP_CLIENTS
        with pytest.raises(ValueError, match="Invalid MCP client"):
            cns_mcp.build_mcp_client_config(repo, client=generic_only)

    expected_serve_tail = ["--repo", resolved_repo, "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]

    # Standard mcpServers.swarmcns clients (5 legacy + cline + roo)
    for client in ("claude", "antigravity", "cursor", "windsurf", "generic", "cline", "roo"):
        cfg = cns_mcp.build_mcp_client_config(repo, profile="cos", client=client)
        assert list(cfg.keys()) == ["mcpServers"]
        entry = cfg["mcpServers"]["swarmcns"]
        assert entry["command"] == "python3"
        assert Path(entry["args"][0]).name == "epic.py"
        assert entry["args"][1:] == expected_serve_tail

    # Devin
    devin_cfg = cns_mcp.build_mcp_client_config(repo, profile="cos", client="devin")
    assert devin_cfg["mcpServers"]["swarmcns"]["type"] == "stdio"
    assert devin_cfg["mcpServers"]["swarmcns"]["args"][1:] == expected_serve_tail

    # OpenClaw
    oc_cfg = cns_mcp.build_mcp_client_config(repo, profile="cos", client="openclaw")
    assert oc_cfg["mcp"]["servers"]["swarmcns"]["transport"] == "stdio"
    assert oc_cfg["mcp"]["servers"]["swarmcns"]["disabled"] is False
    assert oc_cfg["mcp"]["servers"]["swarmcns"]["args"][1:] == expected_serve_tail

    # VS Code
    vs_cfg = cns_mcp.build_mcp_client_config(repo, profile="cos", client="vscode")
    assert vs_cfg["servers"]["swarmcns"]["type"] == "stdio"
    assert vs_cfg["servers"]["swarmcns"]["args"][1:] == expected_serve_tail

    # Wave 1: OpenCode -> mcp.swarmcns with type="local" and command=[cmd, *args]
    opencode_cfg = cns_mcp.build_mcp_client_config(repo, profile="readonly", client="opencode", agent="oc-1")
    assert list(opencode_cfg.keys()) == ["mcp"]
    oc_entry = opencode_cfg["mcp"]["swarmcns"]
    assert oc_entry["type"] == "local"
    assert oc_entry["enabled"] is True
    assert isinstance(oc_entry["command"], list)
    assert oc_entry["command"][0] == "python3"
    assert Path(oc_entry["command"][1]).name == "epic.py"
    assert oc_entry["command"][2:] == [
        "--repo",
        resolved_repo,
        "mcp",
        "serve",
        "--profile",
        "readonly",
        "--agent",
        "oc-1",
    ]

    # When ~/.eos/bin/eos exists, opencode uses [global_bin, *serve_args]
    global_bin = cns_trust.global_eos_home() / "bin" / "eos"
    global_bin.parent.mkdir(parents=True, exist_ok=True)
    global_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    opencode_global = cns_mcp.build_mcp_client_config(repo, profile="cos", client="opencode")
    assert [
        str(global_bin),
        "--repo",
        resolved_repo,
        "mcp",
        "serve",
        "--profile",
        "cos",
        "--agent",
        "cos-agent",
    ] == opencode_global["mcp"]["swarmcns"]["command"]
    assert not (repo / ".mcp.json").exists()


def test_nested_eos_local_private_epic_filtered_across_mcp_resources_and_overview(tmp_path: Path) -> None:
    repo, pub_ep, _ = _setup_repo_with_public_and_private_streams(tmp_path, multi_user=False)

    # Add .eos-local/private (kind: epics_dir) with multiple nested private epics (EPIC_098_BOT, EPIC_099_SEC)
    priv_root = repo / ".eos-local" / "private"
    sec_ep_dir = priv_root / "EPIC_099_SEC"
    bot_ep_dir = priv_root / "EPIC_098_BOT"
    epic_mod.init_epic(bot_ep_dir, "EPIC_098_BOT", "Nested Bot Private Epic", light=False, scope="Bot secret scope")
    epic_mod.init_epic(sec_ep_dir, "EPIC_099_SEC", "Nested Security Private Epic", light=False, scope="Nested secret scope")
    sec_ep = epic_mod.load_epic(sec_ep_dir)
    epic_mod.new_card(
        sec_ep,
        "S1-77",
        "SECRET_NESTED_EOS_LOCAL_CARD_TITLE",
        "S1",
        scope="Secret nested scope",
        owns_paths=["src/nested_secret.py"],
    )
    epic_mod.claim_card(sec_ep, "S1-77", agent="sec-worker", owns_paths=["src/nested_secret.py"])
    (sec_ep.eos / "DECISIONS.md").write_text(
        "# Decisions\n\n"
        "## D-20261208-77 — Nested Secret Decision\n"
        "- **Date/Time (ET):** 2026-12-08 12:00 PM\n"
        "- **By:** alice\n"
        "- **Standing:** true\n"
        "- **Decision:** SECRET_NESTED_DECISION_BODY.\n",
        encoding="utf-8",
    )

    local_streams = repo / ".eos-local" / "cns_local_streams.yaml"
    local_streams.write_text(
        "streams:\n"
        "  - id: local-priv-dir\n"
        "    title: Local Private Epics Dir\n"
        "    kind: epics_dir\n"
        "    path: .eos-local/private\n"
        "    private: true\n",
        encoding="utf-8",
    )

    # Board reservation referencing nested private epic name & path (including path without .eos-local)
    cns_board.reserve_paths(
        repo,
        paths=["src/nested_secret.py"],
        agent="sec-worker",
        epic="EPIC_099_SEC",
        note="Working on .eos-local/private/EPIC_099_SEC",
    )
    cns_board.reserve_paths(
        repo,
        paths=[".eos-local/private/EPIC_098_BOT/file.py"],
        agent="bot-worker",
        epic="EPIC_098_BOT",
        note="Bot work",
    )

    # Owner inbox item referencing EPIC_099_SEC
    (repo / "OWNER_INBOX.md").write_text(
        "# Owner Inbox\n\n"
        "- [ ] **EPIC_099_SEC / S1-77** — Approve SECRET_INBOX_NESTED_ITEM?\n"
        "- [ ] **EPIC_001_PUB / S1-01** — Public inbox item.\n",
        encoding="utf-8",
    )

    for prof in ("readonly", "cos", "full"):
        srv = cns_mcp.EosMcpServer(repo, profile=prof, agent="auditor")
        for uri in ("cns://active-scope", "cns://decisions", "cns://proof-packets", "cns://overview"):
            payload = _read_resource(srv, uri)
            dumped = json.dumps(payload)
            assert "EPIC_099_SEC" not in dumped, f"{uri} leaked EPIC_099_SEC in {prof}"
            assert "EPIC_098_BOT" not in dumped, f"{uri} leaked EPIC_098_BOT in {prof}"
            assert "SECRET_NESTED_EOS_LOCAL_CARD_TITLE" not in dumped, f"{uri} leaked card title in {prof}"
            assert "SECRET_NESTED_DECISION_BODY" not in dumped, f"{uri} leaked decision in {prof}"
            assert "SECRET_INBOX_NESTED_ITEM" not in dumped, f"{uri} leaked inbox in {prof}"
            assert ".eos-local/" not in dumped, f"{uri} leaked .eos-local path in {prof}"
            assert "src/nested_secret.py" not in dumped, f"{uri} leaked private reservation in {prof}"

        is_err, ov_tool = _call_tool(srv, "cns_overview", {"exclude_private": True})
        assert is_err is False
        ov_dump = json.dumps(ov_tool)
        assert "EPIC_099_SEC" not in ov_dump
        assert "SECRET_INBOX_NESTED_ITEM" not in ov_dump

    # Solo cos opt-in (exclude_private=False) still sees nested private claims in active-scope
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos", agent="cos")
    act_full = _read_resource(cos_srv, "cns://active-scope", extra_params={"exclude_private": False})
    assert any(c["epic"] == "EPIC_099_SEC" and c["card_id"] == "S1-77" for c in act_full["active_claims"])
    assert pub_ep.name == "EPIC_001_PUB"
