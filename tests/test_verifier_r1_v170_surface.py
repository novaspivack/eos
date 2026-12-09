"""Regression tests for Cold @verifier Round 1 (verifier-v17-r1) Surface findings in EOS v1.7.0."""

from __future__ import annotations

import io
import json
import os
import re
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

import eos_autopilot_kernel  # noqa: E402
import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_device  # noqa: E402
import eos_doctor  # noqa: E402
import eos_mcp  # noqa: E402
import eos_reflex  # noqa: E402
import eos_site  # noqa: E402
import eos_skills  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402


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
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _subprocess_env(fake_home: Path) -> dict[str, str]:
    env = dict(os.environ)
    yaml_site = str(Path(yaml.__file__).resolve().parent.parent)
    existing_pp = env.get("PYTHONPATH", "")
    pp_parts = [str(FRAMEWORK), yaml_site]
    if existing_pp:
        pp_parts.append(existing_pp)
    env["HOME"] = str(fake_home)
    env["EOS_GLOBAL_HOME"] = str(fake_home / ".eos")
    env["PYTHONPATH"] = os.pathsep.join(pp_parts)
    return env


def _create_repo(
    tmp_path: Path,
    name: str = "surf_repo",
    *,
    with_private_stream: bool = False,
    enable_autopilot_module: bool = False,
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
        "\n".join(eos_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n",
        encoding="utf-8",
    )

    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_lines = [cfg_path.read_text(encoding="utf-8").rstrip()]
    if enable_autopilot_module:
        cfg_lines.append("\nmodules:\n  - autopilot")
    if with_private_stream:
        cfg_lines.append(
            "\nstreams:\n  - id: secret-vault\n    path: .eos-local/streams/EPIC_999_PRV\n    private: true"
        )
    cfg_path.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")

    pub_dir = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_dir, "EPIC_001_PUB", "Public Epic", light=False, scope="Public tests")
    pub_ep = epic_mod.load_epic(pub_dir)
    epic_mod.new_card(
        pub_ep,
        "S1-01",
        "Public task card",
        "S1",
        scope="Work on app/core.py",
        owns_paths=["app/core.py"],
    )

    priv_ep: epic_mod.Epic | None = None
    if with_private_stream:
        priv_dir = repo / ".eos-local" / "streams" / "EPIC_999_PRV"
        epic_mod.init_epic(priv_dir, "EPIC_999_PRV", "Private Vault Epic", light=False, scope="Confidential")
        priv_ep = epic_mod.load_epic(priv_dir)
        epic_mod.new_card(
            priv_ep,
            "S1-99",
            "Secret card SECRET_CARD_CANARY",
            "S1",
            scope="Confidential SECRET_CARD_CANARY",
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
        [sys.executable, str(repo / "eos" / "epic.py"), "render", "--epic", str(pub_ep.root)],
        cwd=str(repo),
        env=render_env,
        capture_output=True,
        text=True,
        check=True,
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial test repo")
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, pub_ep, priv_ep


def _call_tool(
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
    assert resp is not None and "result" in resp, resp
    res = resp["result"]
    payload = json.loads(res["content"][0]["text"])
    return bool(res["isError"]), payload


# ---------------------------------------------------------------------------
# 1. [P0 #4] Explicit empty master_policy allowlist fails closed
# ---------------------------------------------------------------------------


def test_master_policy_explicit_empty_allowlist_fails_closed() -> None:
    repo_cfg = {
        "modules": ["autopilot"],
        "autopilot": {
            "enabled": True,
            "allow_capabilities": ["read_repo", "run_tests", "invoke_local_runner"],
        },
    }
    # Explicit allow: [] in master_policy.autopilot must NOT fall back to repo allowlist
    res_empty_ap = eos_config.load_autopilot_config(
        repo_cfg,
        master_policy={"autopilot": {"allow": []}},
    )
    assert res_empty_ap["allow_capabilities"] == []

    # Explicit allowed_capabilities: [] at top level of master_policy also yields []
    res_empty_top = eos_config.load_autopilot_config(
        {},
        master_policy={"allowed_capabilities": []},
    )
    assert res_empty_top["allow_capabilities"] == []

    # Repo explicit allow: [] must NOT be widened by non-empty master_policy allowlist
    res_repo_empty = eos_config.load_autopilot_config(
        {"autopilot": {"allow": []}},
        master_policy={"autopilot": {"allow": ["read_repo", "run_tests"]}},
    )
    assert res_repo_empty["allow_capabilities"] == []

    # Multiple alias keys in master_policy intersect strictly even when one is empty
    res_alias_empty = eos_config.load_autopilot_config(
        repo_cfg,
        master_policy={"autopilot": {"allow": ["read_repo"], "allowed_capabilities": []}},
    )
    assert res_alias_empty["allow_capabilities"] == []


# ---------------------------------------------------------------------------
# 2. [P1 #6] Budget band clamping in eos_device + epic.py reflex eval
# ---------------------------------------------------------------------------


def test_get_current_budget_band_clamps_explicit_cap_against_master_and_device(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "isolated_home"
    mp_path = fake_home / ".eos" / "master_policy.yaml"
    mp_path.parent.mkdir(parents=True, exist_ok=True)
    repo, _, _ = _create_repo(tmp_path, name="budget_clamp_repo")

    # Device profile cap = 8.0; explicit cap_usd = 100.0 must clamp down to 8.0
    eos_device.save_local_device_overrides(repo, {"max_daily_cost_usd": 8.0})
    dev_clamped = eos_device.get_current_budget_band(repo, cap_usd=100.0, spent_usd=6.5)
    assert dev_clamped["cap_usd"] == 8.0
    assert dev_clamped["spend_band"] == "orange"
    assert dev_clamped["action"] == "freeze_new_launches"

    # Master policy cap = 5.0; explicit cap_usd = 100.0 must clamp down to 5.0
    mp_path.write_text("autopilot:\n  daily_cap_usd: 5.0\n", encoding="utf-8")
    mp_clamped = eos_device.get_current_budget_band(repo, cap_usd=100.0, spent_usd=6.0)
    assert mp_clamped["cap_usd"] == 5.0
    assert mp_clamped["spend_band"] == "red"
    assert mp_clamped["action"] == "hard_halt"
    assert mp_clamped["hard_cap_breached"] is True

    # Caller requesting a tighter cap (2.0 < 5.0) is honored
    tighter = eos_device.get_current_budget_band(repo, cap_usd=2.0, spent_usd=1.3)
    assert tighter["cap_usd"] == 2.0
    assert tighter["spend_band"] == "amber"

    # Symlinked master_policy.yaml fails closed even when explicit cap_usd is provided
    outside = tmp_path / "outside_mp.yaml"
    outside.write_text("autopilot:\n  daily_cap_usd: 9999.0\n", encoding="utf-8")
    mp_path.unlink()
    mp_path.symlink_to(outside)
    sym_res = eos_device.get_current_budget_band(repo, cap_usd=100.0, spent_usd=0.1)
    assert sym_res["spend_band"] == "red"
    assert sym_res["action"] == "hard_halt"
    assert sym_res["hard_cap_breached"] is True


def test_reflex_eval_cli_respects_master_policy_cap_clamp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "isolated_home"
    repo, _, _ = _create_repo(tmp_path, name="reflex_clamp_repo")
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8").rstrip()
        + "\nautopilot:\n  enabled: true\n  daily_cap_usd: 100.0\n",
        encoding="utf-8",
    )
    mp_path = fake_home / ".eos" / "master_policy.yaml"
    mp_path.parent.mkdir(parents=True, exist_ok=True)
    mp_path.write_text("autopilot:\n  daily_cap_usd: 5.0\n", encoding="utf-8")

    # Record $6.0 spend: under repo cap ($100) it would be green, under master cap ($5) it is red
    eos_device.record_usage_event(repo, kind="llm_call", card_uid="EPIC_001_PUB/S1-01", cost_usd=6.0)

    proc = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "reflex", "eval", "--repo", str(repo), "--dry-run", "--json"],
        cwd=str(repo),
        env=_subprocess_env(fake_home),
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["budget_band"] == "red"


# ---------------------------------------------------------------------------
# 3. [P1 #11a/c] Private-stream & static-export redaction
# ---------------------------------------------------------------------------


def test_private_epic_cross_filtering_in_mcp_dashboard_and_static_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, pub_ep, _priv_ep = _create_repo(
        tmp_path,
        name="privacy_surface_repo",
        with_private_stream=True,
        enable_autopilot_module=True,
    )

    # Observations & admitted skills where epic_id is a private-stream epic, even with is_private=False
    eos_skills.record_observation(
        repo,
        "Run secret probe on private vault",
        name="SECRET_OBS_CANARY",
        epic_id="EPIC_999_PRV",
        source_card_uid="EPIC_999_PRV/S1-99",
        is_private=False,
    )
    eos_skills.record_observation(
        repo,
        "Run pytest on public module",
        name="PUBLIC_OBS_OK",
        epic_id="EPIC_001_PUB",
        source_card_uid="EPIC_001_PUB/S1-01",
        is_private=False,
    )
    priv_obs = eos_skills.record_observation(
        repo,
        "Admitted secret skill body",
        name="SECRET_SKILL_CANARY",
        epic_id="EPIC_999_PRV",
        is_private=False,
    )
    pub_obs = eos_skills.record_observation(
        repo,
        "Admitted public skill body",
        name="PUBLIC_SKILL_OK",
        epic_id="EPIC_001_PUB",
        is_private=False,
    )
    eos_skills.admit_skill(
        repo,
        priv_obs["observation_id"],
        verify_receipt_ok=True,
        bakeoff_delta=0.1,
        human_approved=True,
        admitted_by="alice",
    )
    eos_skills.admit_skill(
        repo,
        pub_obs["observation_id"],
        verify_receipt_ok=True,
        bakeoff_delta=0.1,
        human_approved=True,
        admitted_by="alice",
    )

    # ResultsLedger entries where epic_id is private-stream epic, with is_private=False
    ledger = eos_autopilot_kernel.ResultsLedger(repo)
    ledger.record_outcome(
        "win",
        epic_id="EPIC_999_PRV",
        card_uid="EPIC_999_PRV/S1-99",
        card_id="S1-99",
        summary="SECRET_LEDGER_CANARY",
        reason="SECRET_LEDGER_REASON",
        is_private=False,
    )
    ledger.record_outcome(
        "loss",
        epic_id="EPIC_001_PUB",
        card_uid="EPIC_001_PUB/S1-01",
        card_id="S1-01",
        summary="PUBLIC_LEDGER_OK",
        reason="PUBLIC_LEDGER_REASON",
        is_private=False,
    )

    # Custom runner + local spend for static export check
    local_dir = repo / ".eos-local"
    local_dir.mkdir(exist_ok=True)
    (local_dir / "autopilot_runners.json").write_text(
        json.dumps({"runners": {"secret-custom-runner": {"command": [sys.executable, "-c", "print('x')"]}}}),
        encoding="utf-8",
    )
    eos_device.record_usage_event(repo, kind="llm_call", card_uid="EPIC_001_PUB/S1-01", cost_usd=3.25)

    # 3a. MCP tools with exclude_private=True
    ro = eos_mcp.EosMcpServer(repo, profile="readonly")
    err_sk, sk_payload = _call_tool(ro, "eos_skills_status", {"exclude_private": True})
    assert not err_sk
    sk_blob = json.dumps(sk_payload)
    assert "SECRET_OBS_CANARY" not in sk_blob
    assert "SECRET_SKILL_CANARY" not in sk_blob
    assert "EPIC_999_PRV" not in sk_blob
    assert "PUBLIC_OBS_OK" in sk_blob
    assert "PUBLIC_SKILL_OK" in sk_blob
    assert sk_payload["observations_count"] == 2
    assert sk_payload["quarantined_count"] == 1
    assert sk_payload["admitted_count"] == 1
    assert sk_payload["verified_count"] == 1

    err_ap, ap_payload = _call_tool(ro, "eos_autopilot_status", {"exclude_private": True})
    assert not err_ap
    ap_blob = json.dumps(ap_payload)
    assert "SECRET_LEDGER_CANARY" not in ap_blob
    assert "EPIC_999_PRV" not in ap_blob
    assert "PUBLIC_LEDGER_OK" in ap_blob
    assert ap_payload["ledger"]["total_wins"] == 0
    assert ap_payload["ledger"]["total_losses"] == 1
    assert ap_payload["ledger"]["retained_count"] == 1

    # 3b. Dashboard GET /api/autopilot/status with exclude_private=True
    srv = eos_site.create_live_server(
        repo,
        host="127.0.0.1",
        port=0,
        writable=False,
        exclude_private=True,
        epic_mod=epic_mod,
    )
    try:
        port = srv.server_address[1]
        req_bytes = f"GET /api/autopilot/status HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n".encode(
            "utf-8"
        )

        class _FakeSocket:
            def __init__(self, payload: bytes) -> None:
                self._in = io.BytesIO(payload)
                self._out = io.BytesIO()

            def makefile(self, mode: str, *_args: Any, **_kwargs: Any) -> Any:
                return self._in if "r" in mode else self._out

            def sendall(self, data: bytes) -> None:
                self._out.write(data)

            def close(self) -> None:
                return None

        sock = _FakeSocket(req_bytes)
        srv.RequestHandlerClass(sock, ("127.0.0.1", 54321), srv)
        raw_resp = sock._out.getvalue().decode("utf-8", errors="replace")
        head, body_txt = raw_resp.split("\r\n\r\n", 1)
        assert "200" in head.splitlines()[0]
        dash_ap = json.loads(body_txt)
    finally:
        srv.server_close()

    dash_blob = json.dumps(dash_ap)
    assert "SECRET_OBS_CANARY" not in dash_blob
    assert "SECRET_SKILL_CANARY" not in dash_blob
    assert "SECRET_LEDGER_CANARY" not in dash_blob
    assert "EPIC_999_PRV" not in dash_blob
    assert "PUBLIC_OBS_OK" in dash_blob
    assert "PUBLIC_SKILL_OK" in dash_blob
    assert "PUBLIC_LEDGER_OK" in dash_blob
    assert dash_ap["skills"]["observations_count"] == 2
    assert dash_ap["skills"]["quarantined_count"] == 1
    assert dash_ap["skills"]["admitted_count"] == 1
    assert dash_ap["ledger"]["total_wins"] == 0
    assert dash_ap["ledger"]["total_losses"] == 1

    # 3c. Static site build & snapshot with exclude_private=True
    out_dir = tmp_path / "site_out"
    built = eos_site.build_site(repo, out_dir, exclude_private=True, epic_mod=epic_mod)
    snap_ap = built["snapshot"]["modules"]["autopilot"]
    assert "budget" not in snap_ap
    assert "results_ledger" not in snap_ap
    assert "ledger" not in snap_ap
    assert "secret-custom-runner" not in (snap_ap.get("runners") or [])
    snap_text = (out_dir / "snapshot.json").read_text(encoding="utf-8")
    html_text = (out_dir / "index.html").read_text(encoding="utf-8")
    for text_out in (snap_text, html_text):
        assert "SECRET_LEDGER_CANARY" not in text_out
        assert "secret-custom-runner" not in text_out
        assert "EPIC_999_PRV" not in text_out

    pub_out = tmp_path / "public_out"
    pub_res = eos_site.export_public_progress(repo, pub_out, epic_mod=epic_mod)
    pub_text = Path(pub_res["status_path"]).read_text(encoding="utf-8")
    assert "SECRET_LEDGER_CANARY" not in pub_text
    assert "secret-custom-runner" not in pub_text
    assert "EPIC_999_PRV" not in pub_text


# ---------------------------------------------------------------------------
# 4. [P2 #16] epic.py reflex reset CLI subcommand
# ---------------------------------------------------------------------------


def test_reflex_reset_cli_subcommand_resets_state(tmp_path: Path) -> None:
    fake_home = tmp_path / "isolated_home"
    repo, _, _ = _create_repo(tmp_path, name="reflex_reset_repo")
    env = _subprocess_env(fake_home)

    # First evaluate to populate counters
    ev = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "reflex", "eval", "--repo", str(repo), "--json"],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(ev.stdout)["ok"] is True

    # Reset via CLI
    rs = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "reflex", "reset", "--repo", str(repo), "--json"],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    rs_data = json.loads(rs.stdout)
    assert rs_data["ok"] is True
    assert rs_data["reset"] is True
    assert rs_data["previous_counters"]["total_evaluations"] >= 1

    # Confirm status counters are zeroed
    st = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "reflex", "status", "--repo", str(repo), "--json"],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    st_data = json.loads(st.stdout)
    assert st_data["counters"]["total_evaluations"] == 0


# ---------------------------------------------------------------------------
# 5. [P2 #17] _tool_autopilot_status respects dict modules, autopilot.enabled, master_policy
# ---------------------------------------------------------------------------


def test_mcp_autopilot_status_respects_dict_modules_and_disablement(
    tmp_path: Path,
) -> None:
    fake_home = tmp_path / "isolated_home"
    repo, _, _ = _create_repo(tmp_path, name="ap_enabled_repo")
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    base_cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))

    # Dict-form modules: {enabled: ["autopilot"]} -> True
    cfg_dict = dict(base_cfg)
    cfg_dict["modules"] = {"enabled": ["autopilot"]}
    cfg_path.write_text(yaml.safe_dump(cfg_dict, sort_keys=False), encoding="utf-8")
    ro = eos_mcp.EosMcpServer(repo, profile="readonly")
    _, res_on = _call_tool(ro, "eos_autopilot_status", {})
    assert res_on["autopilot_module_enabled"] is True

    # Dict-form modules + autopilot.enabled: false -> False
    cfg_dict_off = dict(cfg_dict)
    cfg_dict_off["autopilot"] = {"enabled": False}
    cfg_path.write_text(yaml.safe_dump(cfg_dict_off, sort_keys=False), encoding="utf-8")
    _, res_off = _call_tool(ro, "eos_autopilot_status", {})
    assert res_off["autopilot_module_enabled"] is False

    # Re-enable in repo, then disable via master_policy.yaml -> False
    cfg_dict_off["autopilot"] = {"enabled": True}
    cfg_path.write_text(yaml.safe_dump(cfg_dict_off, sort_keys=False), encoding="utf-8")
    mp_path = fake_home / ".eos" / "master_policy.yaml"
    mp_path.parent.mkdir(parents=True, exist_ok=True)
    mp_path.write_text("autopilot:\n  enabled: false\n", encoding="utf-8")
    _, res_mp_off = _call_tool(ro, "eos_autopilot_status", {})
    assert res_mp_off["autopilot_module_enabled"] is False

    # Symlinked master_policy.yaml fails closed to False without crashing
    outside = tmp_path / "outside_mp.yaml"
    outside.write_text("autopilot:\n  enabled: true\n", encoding="utf-8")
    mp_path.unlink()
    mp_path.symlink_to(outside)
    _, res_sym = _call_tool(ro, "eos_autopilot_status", {})
    assert res_sym["autopilot_module_enabled"] is False


# ---------------------------------------------------------------------------
# 6. [P2 #18] app.js uses obs.name for quarantined observation label
# ---------------------------------------------------------------------------


def test_app_js_renders_observation_name_first() -> None:
    app_js = (FRAMEWORK / "site_assets" / "app.js").read_text(encoding="utf-8")
    assert re.search(r"obs\.name\s*\|\|\s*obs\.title\s*\|\|\s*obs\.summary\s*\|\|\s*oid", app_js)
