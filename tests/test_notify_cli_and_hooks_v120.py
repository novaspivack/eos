"""End-to-end tests for EOS v1.2.0 `notify` CLI, webhook hooks, MCP `eos_notify_status`, and `github_bridge` wiring."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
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

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_device  # noqa: E402
import eos_mcp  # noqa: E402
import eos_orchestrator  # noqa: E402
import eos_webhooks  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import install_global as install_global_mod  # noqa: E402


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
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("EOS_AGENT_ID", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.delenv("EOS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.delenv("PORTABLE_EOS_CONFIG", raising=False)
    monkeypatch.delenv("EXAMPLE_EOS_CONFIG", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_config.clear_module_hook_cache()
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _create_repo(
    tmp_path: Path,
    name: str = "notify_repo",
    *,
    with_card: bool = True,
    orchestrator_enabled: bool = False,
) -> tuple[Path, epic_mod.Epic]:
    repo = tmp_path / name
    (repo / "app").mkdir(parents=True, exist_ok=True)
    (repo / "app" / "main.py").write_text("print('ok')\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n.eos-site/\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test Owner")
    _git(repo, "config", "user.email", "owner@example.com")

    install_mod.install(repo)
    if orchestrator_enabled:
        cfg_p = repo / "eos" / "eos_repo_config.yaml"
        cfg_p.write_text(
            cfg_p.read_text(encoding="utf-8").rstrip() + "\norchestrator:\n  enabled: true\n",
            encoding="utf-8",
        )

    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(
        ep_dir,
        "EPIC_001_TST",
        "Notify Wiring Test Epic",
        light=False,
        scope="Test epic for webhook wiring",
    )
    ep = epic_mod.load_epic(ep_dir)
    if with_card:
        epic_mod.new_card(
            ep,
            "S1-01",
            "Sample test card",
            "S1",
            evidence=["app/main.py"],
            scope="Implement sample feature",
            owns_paths=["app/main.py"],
        )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, ep


def _write_local_webhooks(
    repo: Path,
    *,
    secret_env: str = "EOS_TEST_HOOK_SECRET",
    url: str = "https://hooks.example.com/services/T000/B000/SECRET_TOKEN?api_key=RAW_KEY",
    events: list[str] | None = None,
) -> Path:
    cfg_path = repo / ".eos-local" / "webhooks.yaml"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "schema_version": 1,
        "enabled": True,
        "timeout_seconds": 5,
        "allow_private_urls": False,
        "targets": [
            {
                "id": "slack-ops",
                "url": url,
                "format": "slack",
                "events": events or ["custom", "gate_closed", "paused", "resumed"],
                "secret_env": secret_env,
                "enabled": True,
            }
        ],
    }
    cfg_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return cfg_path


def _forbid_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_a: Any, **_kw: Any) -> Any:
        raise AssertionError("Unexpected network call!")

    monkeypatch.setattr(eos_webhooks.socket, "getaddrinfo", _boom)
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", _boom)


def _call_mcp_tool(
    server: eos_mcp.EosMcpServer,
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
    assert resp is not None and "result" in resp
    res = resp["result"]
    return bool(res["isError"]), json.loads(res["content"][0]["text"])


# ---------------------------------------------------------------------------
# 1. `epic.py notify status | test | send` CLI
# ---------------------------------------------------------------------------


def test_notify_cli_status_test_and_send_dry_run_and_redaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, _ep = _create_repo(tmp_path, name="cli_notify")
    _forbid_network(monkeypatch)

    # Unconfigured repo: status + test make zero network calls and exit 0
    rc_st0 = epic_mod.main(["notify", "status", "--repo", str(repo), "--json"])
    assert rc_st0 == 0
    st0 = json.loads(capsys.readouterr().out)
    assert st0["enabled"] is False
    assert st0["source"] == "none"
    assert st0["targets"] == []
    assert st0["deliveries"]["total"] == 0

    rc_t0 = epic_mod.main(["notify", "test", "--repo", str(repo), "--json"])
    assert rc_t0 == 0
    t0 = json.loads(capsys.readouterr().out)
    assert t0["ok"] is True
    assert t0["enabled"] is False
    assert t0["dispatched"] == 0

    # Configure local-only webhook with secret URL token, query string, and secret_env
    monkeypatch.setenv("EOS_TEST_HOOK_SECRET", "super-secret-hmac-value")
    _write_local_webhooks(repo)

    rc_st1 = epic_mod.main(["notify", "status", "--repo", str(repo), "--json"])
    assert rc_st1 == 0
    st1_raw = capsys.readouterr().out
    assert "SECRET_TOKEN" not in st1_raw
    assert "RAW_KEY" not in st1_raw
    assert "super-secret-hmac-value" not in st1_raw
    st1 = json.loads(st1_raw)
    assert st1["enabled"] is True
    assert st1["source"] == "repo_local"
    assert len(st1["targets"]) == 1
    assert st1["targets"][0]["redacted_url"] == "https://hooks.example.com/<redacted>?<redacted>"
    assert st1["targets"][0]["has_secret_env"] is True
    assert st1["targets"][0]["secret_env_set"] is True

    # notify test --dry-run --json
    rc_tdry = epic_mod.main(
        ["notify", "test", "--repo", str(repo), "--target", "slack-ops", "--dry-run", "--json"]
    )
    assert rc_tdry == 0
    tdry_raw = capsys.readouterr().out
    assert "SECRET_TOKEN" not in tdry_raw
    assert "RAW_KEY" not in tdry_raw
    tdry = json.loads(tdry_raw)
    assert tdry["ok"] is True
    assert tdry["dry_run"] is True
    assert tdry["dispatched"] == 1
    assert tdry["results"][0]["status"] == "dry_run"
    assert tdry["results"][0]["signed"] is True
    assert "[EOS]" in tdry["results"][0]["payload"]["text"]

    # notify send --event gate_closed --dry-run --json
    rc_send = epic_mod.main(
        [
            "notify",
            "send",
            "--repo",
            str(repo),
            "--event",
            "gate_closed",
            "--epic",
            str(repo / "specs" / "EPIC_001_TST"),
            "--card",
            "S1-01",
            "--message",
            "Gate G1 passed",
            "--target",
            "slack-ops",
            "--dry-run",
            "--json",
        ]
    )
    assert rc_send == 0
    send_res = json.loads(capsys.readouterr().out)
    assert send_res["ok"] is True
    assert send_res["event"] == "gate_closed"
    assert send_res["dispatched"] == 1
    assert "Gate G1 passed" in send_res["results"][0]["payload"]["text"]
    assert "EPIC_001_TST/S1-01" in send_res["results"][0]["payload"]["text"]

    # Delivery counts reflected in notify status (human + JSON)
    rc_st2 = epic_mod.main(["notify", "status", "--repo", str(repo), "--json"])
    assert rc_st2 == 0
    st2 = json.loads(capsys.readouterr().out)
    assert st2["deliveries"]["total"] == 2
    assert st2["deliveries"]["dry_run"] == 2


# ---------------------------------------------------------------------------
# 2. Non-blocking optional event hooks across CLI + orchestrator
# ---------------------------------------------------------------------------


def test_webhook_hooks_unconfigured_make_zero_network_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep = _create_repo(tmp_path, name="unconfigured_hooks", orchestrator_enabled=True)
    _forbid_network(monkeypatch)

    assert epic_mod.main(["board", "pause", "--repo", str(repo), "--message", "Hold"]) == 0
    assert epic_mod.main(["board", "resume", "--repo", str(repo), "--message", "Go"]) == 0
    assert epic_mod.main(["inbox", "add", "--epic", str(ep.root), "--message", "Check this", "--card", "S1-01"]) == 0
    assert epic_mod.main(["sentinel", "set", "s1", "--status", "READY", "--repo", str(repo)]) == 0
    tick = eos_orchestrator.orchestrator_tick(repo, apply=True, signals={"ci_failures": 5})
    assert tick["circuit_breakers"]["tripped"] is True


def test_webhook_hooks_invoked_on_core_transitions_and_survive_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep = _create_repo(tmp_path, name="hook_events", orchestrator_enabled=True)
    recorded: list[dict[str, Any]] = []

    def _fake_dispatch(
        repo_root: Path | str,
        event: str,
        *,
        epic: str | None = None,
        card: str | None = None,
        actor: str | None = None,
        summary: str = "",
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        recorded.append(
            {
                "repo_root": str(repo_root),
                "event": event,
                "epic": epic,
                "card": card,
                "actor": actor,
                "summary": summary,
                "metadata": metadata or {},
                "raise_on_error": kwargs.get("raise_on_error"),
            }
        )
        return {"ok": True, "enabled": True, "event": event, "dispatched": 1, "results": []}

    monkeypatch.setattr(eos_webhooks, "dispatch_event", _fake_dispatch)

    # 1. board pause & board resume
    assert epic_mod.main(["board", "pause", "--repo", str(repo), "--message", "Pause for triage", "--by", "owner"]) == 0
    assert epic_mod.main(["board", "resume", "--repo", str(repo), "--message", "Resume work", "--by", "owner"]) == 0

    # 2. inbox add
    assert epic_mod.main(["inbox", "add", "--epic", str(ep.root), "--message", "Need signoff", "--card", "S1-01"]) == 0

    # 3. sentinel set (PENDING does not emit sentinel_ready; READY does)
    assert epic_mod.main(["sentinel", "set", "wave-1", "--status", "PENDING", "--repo", str(repo)]) == 0
    assert epic_mod.main(["sentinel", "set", "wave-1", "--status", "READY", "--repo", str(repo), "--notes", "CI green"]) == 0

    # 4. CardBudgetExceededError via claim and via usage record
    budget_card_path = ep.work / "S1-01.md"
    raw_card = budget_card_path.read_text(encoding="utf-8")
    raw_card = raw_card.replace("status: todo\n", "status: todo\nbudget:\n  max_tokens: 100\n  on_exceed: pause_and_escalate\n", 1)
    budget_card_path.write_text(raw_card, encoding="utf-8")
    eos_device.record_usage_event(repo, kind="usage", card_uid="EPIC_001_TST/S1-01", tokens=150, cost_usd=0.01)

    with pytest.raises(eos_device.CardBudgetExceededError):
        epic_mod.claim_card(ep, "S1-01", agent="worker-1")

    assert (
        epic_mod.main(
            ["usage", "record", "--repo", str(repo), "--epic", str(ep.root), "--card", "S1-01", "--tokens", "10"]
        )
        == 1
    )

    # 5. orchestrator_tick: apply=False emits nothing; apply=True emits circuit_breaker_tripped + needs_human_decision
    count_before_readonly = len(recorded)
    ro_tick = eos_orchestrator.orchestrator_tick(repo, apply=False, signals={"ci_failures": 5})
    assert ro_tick["circuit_breakers"]["tripped"] is True
    assert len(recorded) == count_before_readonly

    applied_tick = eos_orchestrator.orchestrator_tick(repo, apply=True, signals={"ci_failures": 5})
    assert applied_tick["circuit_breakers"]["tripped"] is True

    events = [item["event"] for item in recorded]
    assert "paused" in events
    assert "resumed" in events
    assert events.count("needs_human_decision") >= 2  # inbox add + orchestrator escalation
    assert events.count("sentinel_ready") == 1
    assert events.count("budget_exceeded") == 2  # claim_card + usage record
    assert "circuit_breaker_tripped" in events
    assert all(item["raise_on_error"] is False for item in recorded)

    # 6. Fail-safe survival when dispatch_event raises unexpectedly
    def _exploding_dispatch(*_a: Any, **_kw: Any) -> dict[str, Any]:
        raise RuntimeError("Simulated dispatcher crash")

    monkeypatch.setattr(eos_webhooks, "dispatch_event", _exploding_dispatch)
    assert epic_mod.main(["board", "pause", "--repo", str(repo), "--message", "Still works"]) == 0
    assert epic_mod.main(["board", "resume", "--repo", str(repo), "--message", "Still works"]) == 0
    assert epic_mod.main(["inbox", "add", "--epic", str(ep.root), "--message", "Still queues"]) == 0
    assert epic_mod.main(["sentinel", "set", "wave-2", "--status", "READY", "--repo", str(repo)]) == 0
    tick_survive = eos_orchestrator.orchestrator_tick(repo, apply=True, signals={"ci_failures": 5})
    assert tick_survive["ok"] is True


# ---------------------------------------------------------------------------
# 3. MCP `eos_notify_status` across readonly, cos, full profiles
# ---------------------------------------------------------------------------


def test_mcp_eos_notify_status_all_profiles_redacted_and_zero_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _ep = _create_repo(tmp_path, name="mcp_notify")
    _forbid_network(monkeypatch)
    monkeypatch.setenv("EOS_TEST_HOOK_SECRET", "top-secret-hmac-key")
    _write_local_webhooks(repo)

    # Seed one dry-run delivery record without network
    eos_webhooks.dispatch_event(repo, "custom", summary="seed", dry_run=True)

    for prof in ("readonly", "cos", "full"):
        srv = eos_mcp.EosMcpServer(repo, profile=prof, agent=f"agent-{prof}")
        listed = {
            t["name"]
            for t in srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        }
        assert "eos_notify_status" in listed

        is_err, res = _call_mcp_tool(srv, "eos_notify_status", {})
        assert is_err is False
        assert res["ok"] is True
        assert res["enabled"] is True
        assert res["source"] == "repo_local"
        assert res["deliveries"]["total"] == 1
        assert res["deliveries"]["dry_run"] == 1
        assert res["targets"][0]["redacted_url"] == "https://hooks.example.com/<redacted>?<redacted>"
        serialized = json.dumps(res)
        assert "SECRET_TOKEN" not in serialized
        assert "RAW_KEY" not in serialized
        assert "top-secret-hmac-key" not in serialized
        assert "EOS_TEST_HOOK_SECRET" not in serialized

        # Strict additionalProperties=False check
        is_bad, bad_res = _call_mcp_tool(srv, "eos_notify_status", {"unexpected": True})
        assert is_bad is True
        assert bad_res["error_type"] == "InvalidArgumentsError"


# ---------------------------------------------------------------------------
# 4. `install.py --with-module github_bridge` + `epic.py gh` end-to-end
# ---------------------------------------------------------------------------


def test_install_with_github_bridge_and_gh_cli_end_to_end(tmp_path: Path) -> None:
    assert "github_bridge" in eos_config.KNOWN_MODULES
    assert "github_bridge" in install_mod.MODULES

    target_repo = tmp_path / "installed_gh_repo"
    target_repo.mkdir(parents=True, exist_ok=True)
    _git(target_repo, "init", "-b", "main")
    _git(target_repo, "config", "user.name", "Test User")
    _git(target_repo, "config", "user.email", "test@example.com")

    env = dict(os.environ)
    yaml_site = str(Path(yaml.__file__).resolve().parent.parent)
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{yaml_site}{os.pathsep}{existing_pp}" if existing_pp else yaml_site

    inst_proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "install.py"),
            "--destination",
            str(target_repo),
            "--with-module",
            "github_bridge",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert inst_proc.returncode == 0, inst_proc.stdout + inst_proc.stderr

    # Verify packaged files and module enablement
    assert (target_repo / "eos" / "eos_webhooks.py").is_file()
    assert (target_repo / "eos" / "modules" / "github_bridge" / "hooks.py").is_file()
    assert (target_repo / "eos" / "modules" / "github_bridge" / "bridge.py").is_file()
    assert (target_repo / "eos" / "modules" / "github_bridge" / "GITHUB_BRIDGE_RULES.md").is_file()
    cfg_data = yaml.safe_load((target_repo / "eos" / "eos_repo_config.yaml").read_text(encoding="utf-8"))
    assert "github_bridge" in (cfg_data.get("modules") or [])
    assert "github_bridge" in (target_repo / "AGENTS.eos.example.md").read_text(encoding="utf-8")

    # Initialize an epic in target_repo and test `eos/epic.py gh ...` via subprocess
    ep_dir = target_repo / "specs" / "EPIC_001_GHB"
    init_proc = subprocess.run(
        [
            sys.executable,
            str(target_repo / "eos" / "epic.py"),
            "init",
            "--epic",
            str(ep_dir),
            "--id",
            "EPIC_001_GHB",
            "--title",
            "GitHub Bridge Integration",
            "--light",
        ],
        cwd=str(target_repo),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert init_proc.returncode == 0, init_proc.stdout + init_proc.stderr

    issue_file = tmp_path / "issue_42.json"
    issue_payload = {
        "number": 42,
        "title": "Fix webhook timeout edge case",
        "body": "Timeout should clamp cleanly.",
        "html_url": "https://github.com/example/repo/issues/42",
        "state": "open",
        "user": {"login": "octocat"},
        "labels": [{"name": "bug"}, {"name": "P1"}],
    }
    issue_file.write_text(json.dumps(issue_payload), encoding="utf-8")

    imp_proc = subprocess.run(
        [
            sys.executable,
            str(target_repo / "eos" / "epic.py"),
            "gh",
            "import-issue",
            "--epic",
            str(ep_dir),
            "--from-file",
            str(issue_file),
            "--json",
        ],
        cwd=str(target_repo),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert imp_proc.returncode == 0, imp_proc.stdout + imp_proc.stderr
    imp_res = json.loads(imp_proc.stdout)
    assert imp_res["action"] == "created"
    assert imp_res["id"] == "BUG-01"
    assert imp_res["created_by"] == "external-github-issue"

    fmt_proc = subprocess.run(
        [
            sys.executable,
            str(target_repo / "eos" / "epic.py"),
            "gh",
            "format-pr-comment",
            "--epic",
            str(ep_dir),
            "--cards",
            "BUG-01",
            "--json",
        ],
        cwd=str(target_repo),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert fmt_proc.returncode == 0, fmt_proc.stdout + fmt_proc.stderr
    fmt_res = json.loads(fmt_proc.stdout)
    assert fmt_res["card_count"] == 1
    assert "<!-- eos-pr-summary -->" in fmt_res["markdown"]
    assert "BUG-01" in fmt_res["markdown"]

    issues_list_file = tmp_path / "issues.json"
    issues_list_file.write_text(
        json.dumps(
            [
                issue_payload,
                {
                    "number": 43,
                    "title": "Add second integration",
                    "body": "Details",
                    "html_url": "https://github.com/example/repo/issues/43",
                    "state": "open",
                    "user": {"login": "octocat"},
                    "labels": [],
                },
            ]
        ),
        encoding="utf-8",
    )
    sp_proc = subprocess.run(
        [
            sys.executable,
            str(target_repo / "eos" / "epic.py"),
            "gh",
            "sync-plan",
            "--epic",
            str(ep_dir),
            "--from-file",
            str(issues_list_file),
            "--json",
        ],
        cwd=str(target_repo),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert sp_proc.returncode == 0, sp_proc.stdout + sp_proc.stderr
    sp_res = json.loads(sp_proc.stdout)
    assert sp_res["summary"]["already_linked"] == 1
    assert sp_res["summary"]["to_create"] == 1

    # Also verify global installer packages eos_webhooks.py and modules/github_bridge/
    global_res = install_global_mod.install_global_eos(tmp_path / "global_eos")
    trusted = global_res["trusted_dir"]
    assert (trusted / "eos_webhooks.py").is_file()
    assert (trusted / "modules" / "github_bridge" / "hooks.py").is_file()
    assert (trusted / "modules" / "github_bridge" / "bridge.py").is_file()
    manifest = json.loads(global_res["manifest_path"].read_text(encoding="utf-8"))
    assert "eos_webhooks.py" in manifest["file_sha256"]
    assert "modules/github_bridge/bridge.py" in manifest["file_sha256"]


def test_notify_cli_prints_config_error_on_malformed_webhooks_yaml(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, _ep = _create_repo(tmp_path, name="bad_webhooks_cli")
    cfg_dir = repo / ".eos-local"
    cfg_dir.mkdir(exist_ok=True)
    # Invalid YAML structure (targets is not a list) triggers WebhookConfigError with enabled=False
    (cfg_dir / "webhooks.yaml").write_text("schema_version: 1\nenabled: true\ntargets: not-a-list\n", encoding="utf-8")

    rc = epic_mod.main(["notify", "test", "--repo", str(repo)])
    captured = capsys.readouterr()
    assert rc == 1
    assert "ERROR:" in captured.err
    assert "webhooks disabled" not in captured.out
