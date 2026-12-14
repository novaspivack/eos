"""End-to-end integration tests for EOS v1.9.0 operational add-ons (card S3-02g wiring).

Covers:
1. Core manifests & immutability (cns_trust, install, cns_skills, cns_mandates)
2. Core CLI commands (wait-human, resume-human, decide register, archive/unarchive/trash/restore/purge,
   site export-snapshot, intake init-local/watch-email, service install-launchd, brief methodologies,
   human-wait liveness exemption, mcp serve --transport http dispatch)
3. MCP profiles & privacy isolation (owner_readonly vs readonly, cns_request_human_permission,
   cns_trash_purge denied across all 5 profiles, cns_card_read brief methodology pointers)
4. Autopilot, Orchestrator, ACP, Reflex & Webhooks wiring
5. 14-locale Dashboard HTTP routes (resume-human, lifecycle, archive, unarchive, trash, restore, purge)
   with Host, CSRF, writable, human-only, confirm_purge, and privacy boundary guards.
"""

from __future__ import annotations

import io
import json
import os
import re
import site
import subprocess
import sys
import time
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

import cns_acp  # noqa: E402
import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_card_lifecycle  # noqa: E402
import cns_config  # noqa: E402
import cns_human_wait  # noqa: E402
import cns_mandates  # noqa: E402
import cns_mcp  # noqa: E402
import cns_orchestrator  # noqa: E402
import cns_privacy  # noqa: E402
import cns_reflex  # noqa: E402
import cns_site  # noqa: E402
import cns_skills  # noqa: E402
import cns_trust  # noqa: E402
import cns_webhooks  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)

SIX_NEW_MODULES = (
    "cns_control_loops.py",
    "cns_methodologies.py",
    "cns_human_wait.py",
    "cns_mcp_http.py",
    "cns_card_lifecycle.py",
    "cns_email_cos.py",
)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    merged_pp = os.pathsep.join([*extra_paths, *([orig_pp] if orig_pp else [])])
    monkeypatch.setenv("PYTHONPATH", merged_pp)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_mandates.clear_governance_cache()
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _init_repo(
    tmp_path: Path,
    name: str = "v190_addons_repo",
    *,
    with_private_stream: bool = False,
) -> tuple[Path, epic_mod.Epic]:
    repo = tmp_path / name
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n.eos-site/\nprivate-epics/\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice Leader")
    _git(repo, "config", "user.email", "alice@example.com")
    _git(repo, "config", "commit.gpgsign", "false")

    install_mod.install(repo)

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg_data["repo_id"] = name
    cfg_data["orchestrator"] = {"enabled": True, "mode": "metaswarm"}
    streams_cfg = [
        {"id": "specs-epics", "title": "Specs Epics", "kind": "epics_dir", "path": "specs", "private": False},
    ]
    if with_private_stream:
        streams_cfg.append(
            {
                "id": "priv-inbox",
                "title": "Private Inbox",
                "kind": "epic_stream",
                "path": "private-epics/EPIC_099_PRV",
                "private": True,
            }
        )
    cfg_data["streams"] = streams_cfg
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    cns_config._CONFIG = None
    streams.clear_caches()

    ep_dir = repo / "specs" / "EPIC_001_ADD"
    epic_mod.init_epic(ep_dir, "EPIC_001_ADD", "Addons Test Epic", light=False, scope="Validate operational addons.")
    (ep_dir / "SPEC_001_01_ADD.md").write_text("# Spec 001\n\nPublic spec.\n", encoding="utf-8")
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Public ready card",
        "S1",
        owns_paths=["src/app.py"],
        scope="Validate S1-01.",
        acceptance="Works cleanly.",
    )
    epic_mod.new_card(
        ep,
        "S1-02",
        "Second public card",
        "S1",
        owns_paths=["src/"],
        scope="Validate S1-02.",
        acceptance="Works cleanly.",
    )

    if with_private_stream:
        priv_ep_dir = repo / "private-epics" / "EPIC_099_PRV"
        epic_mod.init_epic(priv_ep_dir, "EPIC_099_PRV", "Private Stream", light=False, scope="Private vault.")
        priv_ep = epic_mod.load_epic(priv_ep_dir)
        epic_mod.new_card(
            priv_ep,
            "S1-99",
            "Private secret card",
            "S1",
            owns_paths=["src/secret.py"],
            scope="Private secret scope.",
            acceptance="Stays isolated.",
            visibility="private",
        )

    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init repo for v1.9.0 operational addons")

    epic_mod.render_epic(ep)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return repo, ep


def _http_call(
    server: Any,
    method: str,
    path: str,
    *,
    headers: dict[str, str] | None = None,
    body_json: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    port = server.server_address[1]
    req_hdrs = {"Host": f"127.0.0.1:{port}"}
    body_bytes = b""
    if body_json is not None:
        body_bytes = json.dumps(body_json).encode("utf-8")
        req_hdrs["Content-Type"] = "application/json"
        req_hdrs["Content-Length"] = str(len(body_bytes))
    if headers:
        req_hdrs.update(headers)

    class _FakeSocket:
        def __init__(self, req_bytes: bytes) -> None:
            self._in = io.BytesIO(req_bytes)
            self._out = io.BytesIO()

        def makefile(self, mode: str, *args: Any, **kwargs: Any) -> io.BytesIO:
            return self._in if "r" in mode else self._out

        def sendall(self, data: bytes) -> None:
            self._out.write(data)

        def close(self) -> None:
            return None

    req_lines = [f"{method} {path} HTTP/1.1"]
    for k, v in req_hdrs.items():
        req_lines.append(f"{k}: {v}")
    req_lines.append("")
    req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8") + body_bytes

    fake_sock = _FakeSocket(req_bytes)
    server.RequestHandlerClass(fake_sock, ("127.0.0.1", 55555), server)
    resp_raw = fake_sock._out.getvalue()
    head, _, body = resp_raw.partition(b"\r\n\r\n")
    status_code = int(head.splitlines()[0].decode("ascii").split()[1])
    text = body.decode("utf-8", errors="replace")
    try:
        return status_code, json.loads(text)
    except json.JSONDecodeError:
        return status_code, text


def _run_cli(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> tuple[int, str]:
    monkeypatch.chdir(repo)
    rc = epic_mod.main(argv)
    captured = capsys.readouterr()
    return rc, captured.out + captured.err


# ---------------------------------------------------------------------------
# 1. Manifests & Constitutional Walls
# ---------------------------------------------------------------------------


def test_manifests_and_immutability_register_all_six_modules() -> None:
    for mod_name in SIX_NEW_MODULES:
        assert mod_name in cns_trust.CORE_REQUIRED_EOS_FILES
        assert mod_name in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS
        assert f"framework/{mod_name}" in cns_mandates.CONSTITUTIONAL_IMMUTABLE_PATHS
        assert f"framework/{mod_name}" in cns_mandates.TIER_LOCKED_PATHS["L0"]
        assert any(mod_name in pat for pat in cns_skills.LAYER1_IMMUTABLE_PATH_PATTERNS)
    assert "permanent_purge_trash" in cns_mandates.CONSTITUTIONAL_HUMAN_ONLY_WALLS


# ---------------------------------------------------------------------------
# 2. Core CLI (wait-human, resume-human, decide register, lifecycle, export, intake, service, brief, http)
# ---------------------------------------------------------------------------


def test_cli_wait_human_resume_and_liveness_exemption(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, ep = _init_repo(tmp_path)

    # Claim S1-01 with a dead PID first so stale reclaim would normally fire without human-wait exemption
    assert _run_cli(repo, monkeypatch, capsys, ["claim", "S1-01", "--epic", str(ep.root), "--agent", "worker-1"])[0] == 0

    rc, out = _run_cli(
        repo,
        monkeypatch,
        capsys,
        [
            "wait-human",
            "S1-01",
            "--epic",
            str(ep.root),
            "--kind",
            "permission",
            "--reason",
            "Need GitHub token permission",
        ],
    )
    assert rc == 0, out
    card = epic_mod.parse_card(ep.work / "S1-01.md")
    assert card.meta["status"] == "blocked"
    assert card.meta["awaiting"] == "owner"
    assert card.meta["awaiting_kind"] == "permission"
    assert card.meta["human_wait_paused"] is True
    assert "Need GitHub token permission" in (ep.root / "_cns" / "OWNER_INBOX.md").read_text(encoding="utf-8")

    # Exempt from stale-claim reclaim while awaiting human permission
    from datetime import timedelta
    liveness = epic_mod.assess_card_liveness(ep, card, now=epic_mod.now_et() + timedelta(days=1))
    assert liveness["status"] == "waiting_for_human"
    assert liveness["stalled"] is False

    # Non-human actor cannot resume
    rc_bad, _ = _run_cli(
        repo,
        monkeypatch,
        capsys,
        ["resume-human", "S1-01", "--epic", str(ep.root), "--actor", "agent"],
    )
    assert rc_bad != 0

    rc_ok, out_ok = _run_cli(
        repo,
        monkeypatch,
        capsys,
        ["resume-human", "S1-01", "--epic", str(ep.root), "--actor", "human", "--note", "Granted token"],
    )
    assert rc_ok == 0, out_ok
    resumed = epic_mod.parse_card(ep.work / "S1-01.md")
    assert resumed.meta["status"] == "in_progress"
    assert resumed.meta.get("human_wait_paused") is False


def test_cli_decide_register_and_card_lifecycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, ep = _init_repo(tmp_path)

    rc, out = _run_cli(
        repo,
        monkeypatch,
        capsys,
        [
            "decide",
            "register",
            "DEC-901",
            "--epic",
            ep.name,
            "--title",
            "Approve billing gateway",
            "--blocked-cards",
            "S1-01",
            "--target-paths",
            "src/billing.py",
        ],
    )
    assert rc == 0, out
    listed_decs = cns_mandates.list_decisions(repo)
    assert any(d.get("id") == "DEC-901" and d.get("title") == "Approve billing gateway" for d in listed_decs)

    # Archive -> unarchive -> trash -> restore -> trash -> purge requires --confirm-purge
    assert _run_cli(repo, monkeypatch, capsys, ["archive", "S1-02", "--epic", str(ep.root), "--reason", "defer"])[0] == 0
    assert (ep.root / "_cns" / "archive" / "S1-02.md").is_file()
    assert not (ep.work / "S1-02.md").exists()

    assert _run_cli(repo, monkeypatch, capsys, ["unarchive", "S1-02", "--epic", str(ep.root)])[0] == 0
    assert (ep.work / "S1-02.md").is_file()

    assert _run_cli(repo, monkeypatch, capsys, ["trash", "S1-02", "--epic", str(ep.root), "--reason", "obsolete"])[0] == 0
    assert (ep.root / "_cns" / "trash" / "S1-02.md").is_file()

    assert _run_cli(repo, monkeypatch, capsys, ["restore", "S1-02", "--epic", str(ep.root)])[0] == 0
    assert (ep.work / "S1-02.md").is_file()

    assert _run_cli(repo, monkeypatch, capsys, ["trash", "S1-02", "--epic", str(ep.root)])[0] == 0
    rc_no_conf, _ = _run_cli(repo, monkeypatch, capsys, ["purge", "S1-02", "--epic", str(ep.root)])
    assert rc_no_conf != 0
    assert (ep.root / "_cns" / "trash" / "S1-02.md").is_file()

    rc_purge, _ = _run_cli(repo, monkeypatch, capsys, ["purge", "S1-02", "--epic", str(ep.root), "--confirm-purge"])
    assert rc_purge == 0
    assert not (ep.root / "_cns" / "trash" / "S1-02.md").exists()


def test_cli_export_snapshot_intake_launchd_brief_and_http_dispatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, ep = _init_repo(tmp_path, with_private_stream=True)

    # Default export excludes private stream; --include-private opts in explicitly
    pub_out = tmp_path / "pub_snapshot.json"
    priv_out = tmp_path / "priv_snapshot.json"
    assert _run_cli(repo, monkeypatch, capsys, ["site", "export-snapshot", "--out", str(pub_out)])[0] == 0
    assert _run_cli(repo, monkeypatch, capsys, ["site", "export-snapshot", "--include-private", "--out", str(priv_out)])[0] == 0

    pub_data = json.loads(pub_out.read_text(encoding="utf-8"))
    priv_data = json.loads(priv_out.read_text(encoding="utf-8"))
    pub_ids = {it.get("id") for it in (pub_data.get("items") or []) if it.get("item_kind") == "card"}
    priv_ids = {it.get("id") for it in (priv_data.get("items") or []) if it.get("item_kind") == "card"}
    assert "S1-01" in pub_ids
    assert "S1-99" not in pub_ids
    assert "S1-99" in priv_ids

    # Email intake local setup & watch dry-run & launchd plist dry-run
    assert _run_cli(
        repo,
        monkeypatch,
        capsys,
        ["intake", "init-local", "--owner-email", "owner@example.com", "--inbox-address", "eos@example.com"],
    )[0] == 0
    assert _run_cli(repo, monkeypatch, capsys, ["intake", "watch-email", "--dry-run"])[0] == 0

    la_dir = tmp_path / "LaunchAgents"
    rc_la, out_la = _run_cli(
        repo,
        monkeypatch,
        capsys,
        ["service", "install-launchd", "--dry-run", "--launch-agents-dir", str(la_dir)],
    )
    assert rc_la == 0, out_la

    # brief methodology pointers (<= 3)
    skill_dir = repo / ".agents" / "skills" / "api-testing"
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: api-testing\ndescription: Validate public API endpoints and card S1-01.\n---\n\n# API Testing\n",
        encoding="utf-8",
    )
    brief = epic_mod.build_brief(ep, "S1-01")
    assert isinstance(brief, str) and len(brief) > 0
    assert "## Recommended Methodologies & Sandboxed Skills ($0)" in brief

    # mcp serve --transport http routes cleanly to cns_mcp_http.serve_mcp_http
    import cns_mcp_http

    called: dict[str, Any] = {}

    def _fake_serve_mcp_http(repo_root: Path, **kwargs: Any) -> int:
        called["repo_root"] = Path(repo_root)
        called.update(kwargs)
        return 0

    monkeypatch.setattr(cns_mcp_http, "serve_mcp_http", _fake_serve_mcp_http)
    rc_http, _ = _run_cli(
        repo,
        monkeypatch,
        capsys,
        [
            "mcp",
            "serve",
            "--transport",
            "http",
            "--host",
            "127.0.0.1",
            "--port",
            "8799",
            "--profile",
            "owner_readonly",
            "--rate-limit",
            "45",
        ],
    )
    assert rc_http == 0
    assert called["profile"] == "owner_readonly"
    assert called["port"] == 8799
    assert called["rate_limit_per_min"] == 45


# ---------------------------------------------------------------------------
# 3. MCP Profiles, Counts, Privacy Isolation & Escape Locks
# ---------------------------------------------------------------------------


def test_mcp_owner_readonly_counts_human_wait_tool_and_purge_lock(tmp_path: Path) -> None:
    repo, ep = _init_repo(tmp_path, with_private_stream=True)

    def _list_tools(srv: cns_mcp.EosMcpServer) -> list[str]:
        resp = srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        return [t["name"] for t in ((resp or {}).get("result") or {}).get("tools") or []]

    def _call_tool(srv: cns_mcp.EosMcpServer, name: str, arguments: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        resp = srv.handle_message(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        )
        res = (resp or {}).get("result") or {}
        is_err = bool(res.get("isError")) or ("error" in (resp or {}))
        text = ((res.get("content") or [{}])[0] or {}).get("text") or "{}"
        try:
            payload = json.loads(text)
        except Exception:
            payload = {"raw": text}
        return (not is_err and bool(payload.get("ok", True))), payload

    counts = {p: len(_list_tools(cns_mcp.EosMcpServer(repo, profile=p))) for p in cns_mcp.VALID_MCP_PROFILES}
    assert counts == {
        "readonly": 37,
        "owner_readonly": 37,
        "inbox_only": 2,
        "core": len(cns_mcp.CORE_PROFILE_TOOLS),
        "cos": 75,
        "full": 77,
    }
    assert "cns_trash_purge" in cns_mcp.HUMAN_ONLY_ESCAPE_TOOLS
    assert "cns_request_human_permission" in _list_tools(cns_mcp.EosMcpServer(repo, profile="cos"))

    for prof in cns_mcp.VALID_MCP_PROFILES:
        assert cns_mcp.evaluate_mcp_tool_gate(prof, "human_only_escape") == "deny_human_only"

    # Privacy isolation: readonly hides private stream, owner_readonly sees it read-only
    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly")
    oro_srv = cns_mcp.EosMcpServer(repo, profile="owner_readonly")

    ok_ro_priv, _ = _call_tool(ro_srv, "cns_card_read", {"epic": "private-epics/EPIC_099_PRV", "card_id": "S1-99"})
    ok_oro_priv, oro_priv = _call_tool(oro_srv, "cns_card_read", {"epic": "private-epics/EPIC_099_PRV", "card_id": "S1-99"})
    assert ok_ro_priv is False
    assert ok_oro_priv is True and oro_priv.get("card_id") == "S1-99"

    # owner_readonly denies write tools
    ok_denied, _ = _call_tool(
        oro_srv,
        "cns_request_human_permission",
        {"epic": ep.name, "card_id": "S1-01", "awaiting_kind": "login", "reason": "Need SSO"},
    )
    assert ok_denied is False

    # cos allows cns_request_human_permission and transitions card cleanly
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos")
    ok_req, req_res = _call_tool(
        cos_srv,
        "cns_request_human_permission",
        {"epic": ep.name, "card_id": "S1-01", "awaiting_kind": "login", "reason": "Need SSO"},
    )
    assert ok_req is True and req_res.get("ok") is True
    assert epic_mod.parse_card(ep.work / "S1-01.md").meta["awaiting_kind"] == "login"

    # cns_card_read(..., include_brief=True) attaches compact methodology_recommendations (<=3)
    ok_read, card_read = _call_tool(oro_srv, "cns_card_read", {"epic": ep.name, "card_id": "S1-01", "include_brief": True})
    assert ok_read is True and card_read.get("card_id") == "S1-01"
    brief_recs = card_read.get("methodology_recommendations") or []
    assert isinstance(brief_recs, list) and len(brief_recs) <= 3


# ---------------------------------------------------------------------------
# 4. Autopilot, Orchestrator, ACP, Reflex & Webhooks
# ---------------------------------------------------------------------------


def test_autopilot_orchestrator_acp_reflex_and_webhooks_wiring(tmp_path: Path) -> None:
    repo, ep = _init_repo(tmp_path)

    # Webhook event registration
    assert "human_permission_required" in cns_webhooks.SUPPORTED_EVENTS

    # Autopilot StartupContextMiddleware attaches methodology_recommendations (<=3)
    ctx_mw = cns_autopilot_kernel.StartupContextMiddleware(repo)
    startup_ctx = ctx_mw.build_context(
        active_card={"epic_id": ep.name, "id": "S1-01", "title": "Public ready card"},
        active_epic={"id": ep.name},
    )
    assert isinstance(startup_ctx.get("methodology_recommendations"), list)
    assert len(startup_ctx["methodology_recommendations"]) <= 3

    # Control-loop authority gate blocks unauthorized topology/agent self-resume and cyclic loops
    allowed_ok, dec_ok = cns_autopilot_kernel.evaluate_autopilot_dispatch_gate(
        True, False, False, True, True, True, True, True,
        topology="autopilot_reflex", actor="autopilot",
    )
    assert allowed_ok is True and dec_ok == "allow_dispatch"

    blocked_loop, dec_loop = cns_autopilot_kernel.evaluate_autopilot_dispatch_gate(
        True, False, False, True, True, True, True, True,
        cyclic_loop_detected=True,
    )
    assert blocked_loop is False and "cyclic" in dec_loop

    # Human wait wall-clock pause subtraction
    epic_mod.wait_human_card(ep, "S1-01", awaiting_kind="manual_action", reason="Approve DNS")
    eff_min_while_paused = cns_autopilot_kernel.compute_effective_wall_minutes_for_card(
        repo, ep.name, "S1-01", total_elapsed_seconds=3600.0, now_ts=time.time() + 3600.0
    )
    assert eff_min_while_paused < 1.0

    # Reflex emits single deduplicated $0 human-wait reminder after threshold, and evaluates cyclic guard
    first_rx = cns_reflex.evaluate_reflexes(repo, dry_run=False, now=time.time() + 4000.0)
    assert len(first_rx.get("human_wait_reminders") or []) == 1
    assert "cyclic_deadlocks_detected" in first_rx
    second_rx = cns_reflex.evaluate_reflexes(repo, dry_run=False, now=time.time() + 4100.0)
    assert len(second_rx.get("human_wait_reminders") or []) == 0

    # Orchestrator & ACP status surface methodology_recommendations + control_loop_routing
    orch = cns_orchestrator.orchestrator_tick(repo, epic=ep.name)
    assert orch.get("ok") is True
    assert isinstance(orch.get("methodology_recommendations"), list)
    assert "control_loop_routing" in orch

    acp_srv = cns_acp.AcpServer(repo, mode="readonly")
    new_sess = acp_srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "session/new", "params": {"mode": "readonly"}})
    sid = (new_sess or {}).get("result", {}).get("sessionId")
    assert sid
    acp_status = acp_srv.handle_message(
        {"jsonrpc": "2.0", "id": 2, "method": "session/prompt", "params": {"sessionId": sid, "action": "status", "epic_id": ep.name}}
    )
    res_obj = ((acp_status or {}).get("result") or {}).get("data") or {}
    assert isinstance(res_obj.get("methodology_recommendations"), list)
    assert "control_loop_routing" in res_obj


# ---------------------------------------------------------------------------
# 5. Dashboard Live Routes & Security Guards (Host, CSRF, Writable, Human-Only, Confirm, Privacy)
# ---------------------------------------------------------------------------


def test_dashboard_human_wait_and_card_lifecycle_routes_and_guards(tmp_path: Path) -> None:
    repo, ep = _init_repo(tmp_path, with_private_stream=True)

    # Confirm rendered HTML includes new API endpoints in __EOS_RUNTIME__
    snap = cns_site.site_snapshot(repo, exclude_private=False, epic_mod=epic_mod)
    html_doc = cns_site.render_site_html(snap, live_api_url="/api/snapshot.json", writable=True, csrf_token="tok")
    rt_match = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_doc)
    assert rt_match is not None
    rt = json.loads(rt_match.group(1))
    for key in (
        "cards_resume_human_api",
        "cards_lifecycle_api",
        "cards_archive_api",
        "cards_unarchive_api",
        "cards_trash_api",
        "cards_restore_api",
        "cards_purge_api",
    ):
        assert rt[key]

    # Put S1-01 into human-wait
    epic_mod.wait_human_card(ep, "S1-01", awaiting_kind="permission", reason="Grant AWS OIDC")

    # Read-only server rejects POSTs with 405
    ro_srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic_mod)
    st_ro, _ = _http_call(
        ro_srv,
        "POST",
        "/api/cards/resume-human",
        headers={"X-SwarmCNS-CSRF": ro_srv.cns_csrf_token},
        body_json={"epic_id": ep.name, "card_id": "S1-01"},
    )
    assert st_ro == 405

    # Writable server with exclude_private=True enforces Host, CSRF, actor wall, confirm_purge, privacy
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, exclude_private=True, writable=True, epic_mod=epic_mod)
    csrf_hdr = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}

    # Bad Host -> 403
    st_host, _ = _http_call(
        srv,
        "POST",
        "/api/cards/resume-human",
        headers={"Host": "evil.example:8765", **csrf_hdr},
        body_json={"epic_id": ep.name, "card_id": "S1-01"},
    )
    assert st_host == 403

    # Missing CSRF -> 403
    st_csrf, _ = _http_call(
        srv,
        "POST",
        "/api/cards/resume-human",
        body_json={"epic_id": ep.name, "card_id": "S1-01"},
    )
    assert st_csrf == 403

    # Non-human actor -> 403
    st_agent, data_agent = _http_call(
        srv,
        "POST",
        "/api/cards/resume-human",
        headers=csrf_hdr,
        body_json={"epic_id": ep.name, "card_id": "S1-01", "actor": "agent"},
    )
    assert st_agent == 403
    assert data_agent["error"]

    # Valid human resume -> 200
    st_res, data_res = _http_call(
        srv,
        "POST",
        "/api/cards/resume-human",
        headers=csrf_hdr,
        body_json={"epic_id": ep.name, "card_id": "S1-01", "note": "Approved"},
    )
    assert st_res == 200
    assert data_res["ok"] is True
    assert epic_mod.parse_card(ep.work / "S1-01.md").meta["status"] == "todo"

    # Privacy boundary: private card blocked -> 403
    st_priv, _ = _http_call(
        srv,
        "POST",
        "/api/cards/archive",
        headers=csrf_hdr,
        body_json={"epic_id": "EPIC_099_PRV", "card_id": "S1-99"},
    )
    assert st_priv == 403

    # Archive -> GET lifecycle -> Unarchive -> Trash -> Restore -> Trash -> Purge guards
    st_arc, _ = _http_call(srv, "POST", "/api/cards/archive", headers=csrf_hdr, body_json={"epic_id": ep.name, "card_id": "S1-02"})
    assert st_arc == 200
    st_lc1, lc1 = _http_call(srv, "GET", "/api/cards/lifecycle")
    assert st_lc1 == 200
    assert lc1["archived_count"] == 1
    assert all(r["epic_id"] != "EPIC_099_PRV" for r in lc1["archived"])

    assert _http_call(srv, "POST", "/api/cards/unarchive", headers=csrf_hdr, body_json={"epic_id": ep.name, "card_id": "S1-02"})[0] == 200
    assert _http_call(srv, "POST", "/api/cards/trash", headers=csrf_hdr, body_json={"epic_id": ep.name, "card_id": "S1-02"})[0] == 200
    assert _http_call(srv, "POST", "/api/cards/restore", headers=csrf_hdr, body_json={"epic_id": ep.name, "card_id": "S1-02"})[0] == 200
    assert _http_call(srv, "POST", "/api/cards/trash", headers=csrf_hdr, body_json={"epic_id": ep.name, "card_id": "S1-02"})[0] == 200

    # Purge requires confirm_purge=true (400) and human actor (403)
    st_noconf, _ = _http_call(
        srv,
        "POST",
        "/api/cards/purge",
        headers=csrf_hdr,
        body_json={"epic_id": ep.name, "card_id": "S1-02", "confirm_purge": False},
    )
    assert st_noconf == 400

    st_p_agent, _ = _http_call(
        srv,
        "POST",
        "/api/cards/purge",
        headers=csrf_hdr,
        body_json={"epic_id": ep.name, "card_id": "S1-02", "actor": "agent", "confirm_purge": True},
    )
    assert st_p_agent == 403

    st_purge, purge_res = _http_call(
        srv,
        "POST",
        "/api/cards/purge",
        headers=csrf_hdr,
        body_json={"items": [{"epic_id": ep.name, "card_id": "S1-02"}], "confirm_purge": True},
    )
    assert st_purge == 200
    assert purge_res["count"] == 1
    assert not (ep.root / "_cns" / "trash" / "S1-02.md").exists()
