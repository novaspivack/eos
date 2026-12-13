"""Regression tests for Cold @verifier Round 2 findings in EOS v1.7.0."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(ROOT), str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_autopilot_kernel as kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_device  # noqa: E402
import cns_doctor  # noqa: E402
import cns_mcp  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402
from modules.autopilot import autopilot  # noqa: E402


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
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _subprocess_env(fake_home: Path) -> dict[str, str]:
    env = dict(os.environ)
    yaml_site = str(Path(yaml.__file__).resolve().parent.parent)
    existing_pp = env.get("PYTHONPATH", "")
    pp_parts = [str(FRAMEWORK), str(ROOT), yaml_site]
    if existing_pp:
        pp_parts.append(existing_pp)
    env["HOME"] = str(fake_home)
    env["CNS_GLOBAL_HOME"] = str(fake_home / ".eos")
    env["PYTHONPATH"] = os.pathsep.join(pp_parts)
    return env


def _create_repo(
    tmp_path: Path,
    name: str = "r2_repo",
    *,
    extra_config_yaml: str = "",
    num_cards: int = 2,
) -> tuple[Path, Path]:
    repo = tmp_path / name
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "main.py").write_text("VALUE = 1\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "EOS Test")
    _git(repo, "config", "user.email", "eos-test@example.com")
    _git(repo, "config", "commit.gpgsign", "false")

    install_mod.install(repo)
    (repo / ".gitignore").write_text(
        "\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n",
        encoding="utf-8",
    )

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_lines = [cfg_path.read_text(encoding="utf-8").rstrip()]
    if extra_config_yaml.strip():
        cfg_lines.append(extra_config_yaml.rstrip())
    cfg_path.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")

    epic_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(epic_dir, "EPIC_001_TST", "Round 2 Test Epic", light=False, scope="Test scope.")
    ep = epic_mod.load_epic(epic_dir)
    for idx in range(1, num_cards + 1):
        cid = f"S1-0{idx}"
        fpath = repo / "src" / f"part_{idx}.txt"
        fpath.write_text(f"init-{idx}\n", encoding="utf-8")
        epic_mod.new_card(
            ep,
            cid,
            f"Card {cid}",
            "S1",
            lane="core",
            owns_paths=[f"src/part_{idx}.txt"],
            scope=f"Implement {cid}.",
            acceptance=f"{cid} passes.",
        )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial test repo")
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, epic_dir


def _write_local_runner(repo: Path, name: str, script_code: str, *, timeout_seconds: float = 15.0) -> None:
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = local_dir / "autopilot_runners.json"
    existing: dict[str, Any] = {}
    if cfg_path.is_file():
        existing = json.loads(cfg_path.read_text(encoding="utf-8"))
    runners_map = dict(existing.get("runners") or {})
    runners_map[name] = {
        "command": [sys.executable, "-c", script_code],
        "prompt_mode": "stdin",
        "timeout_seconds": timeout_seconds,
        "description": f"Test runner {name}",
    }
    cfg_path.write_text(json.dumps({"runners": runners_map}, indent=2), encoding="utf-8")
    os.chmod(cfg_path, 0o600)


# ---------------------------------------------------------------------------
# 1. [P1 #1] Lowest-unused worker slot & unique per-worker session_id
# ---------------------------------------------------------------------------


def test_r2_p1_1_dispatch_allocates_lowest_unused_slot_and_unique_session_id(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, epic_dir = _create_repo(
        tmp_path,
        name="slot_repo",
        extra_config_yaml="modules: [autopilot]\nautopilot:\n  enabled: true\n  max_workers: 4\n",
        num_cards=3,
    )
    _write_local_runner(
        repo,
        "ok-runner",
        "import sys; sys.stdin.read(); print('ok')",
    )

    # Pre-register active autopilot-worker-1 and autopilot-worker-3 (slot 2 is free, slot 4 is free)
    cns_board.record_presence(
        repo,
        agent="autopilot-worker-1",
        status="active",
        role="worker",
        session_id="external-slot-1",
        pid=os.getpid(),
        pgid=os.getpgid(0),
        managed_by_autopilot=True,
    )
    cns_board.record_presence(
        repo,
        agent="autopilot-worker-3",
        status="active",
        role="worker",
        session_id="external-slot-3",
        pid=os.getpid(),
        pgid=os.getpgid(0),
        managed_by_autopilot=True,
    )

    recorded_calls: list[dict[str, Any]] = []
    orig_record_presence = cns_board.record_presence

    def _spy_record_presence(*args: Any, **kwargs: Any) -> dict[str, Any]:
        recorded_calls.append({"agent": kwargs.get("agent"), "status": kwargs.get("status"), "session_id": kwargs.get("session_id"), "card": kwargs.get("card")})
        return orig_record_presence(*args, **kwargs)

    monkeypatch.setattr(cns_board, "record_presence", _spy_record_presence)

    mp = {
        "autopilot": {
            "enabled": True,
            "max_workers": 4,
            "allow": ["read_repo", "invoke_local_runner", "spawn_worktree", "run_tests", "edit_owned_paths", "commit_worktree", "record_verify_receipt"],
        }
    }
    prof_dir = repo / ".eos-local" / "autopilot_profiles"
    kernel.save_capability_profile(
        prof_dir,
        "eng4",
        {
            "allow": [
                "read_repo",
                "run_tests",
                "edit_owned_paths",
                "spawn_worktree",
                "commit_worktree",
                "record_verify_receipt",
                "invoke_local_runner",
            ],
            "deny": [],
            "max_workers": 4,
            "require_worktree_isolation": True,
            "allow_spi_plugins": True,
        },
    )
    res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        max_workers=4,
        profile_name="eng4",
        runner_name="ok-runner",
        master_policy=mp,
    )
    assert res["ok"] is True, res
    assert len(res["dispatched"]) == 2  # 4 max - 2 active_managed = 2 available slots

    ap_calls = [c for c in recorded_calls if str(c["agent"]).startswith("autopilot-worker-")]
    agents_allocated = sorted({str(c["agent"]) for c in ap_calls})
    assert agents_allocated == ["autopilot-worker-2", "autopilot-worker-4"]

    # Every worker has a unique non-empty session_id passed consistently to BOTH active and released calls
    by_agent: dict[str, list[dict[str, Any]]] = {}
    for c in ap_calls:
        by_agent.setdefault(str(c["agent"]), []).append(c)
    sids_seen: set[str] = set()
    for ag, calls in by_agent.items():
        statuses = {c["status"] for c in calls}
        assert statuses == {"active", "released"}, f"{ag} missing lifecycle status: {calls}"
        ag_sids = {c["session_id"] for c in calls}
        assert len(ag_sids) == 1
        sid = next(iter(ag_sids))
        assert isinstance(sid, str) and sid.startswith("autopilot-")
        assert sid not in sids_seen
        sids_seen.add(sid)

    # Pre-existing external slot-1 and slot-3 records must remain intact and active
    active_now = {r["agent"]: r for r in cns_board.list_presence(repo, include_inactive=False)}
    assert active_now["autopilot-worker-1"]["session_id"] == "external-slot-1"
    assert active_now["autopilot-worker-3"]["session_id"] == "external-slot-3"


def test_r2_p1_1_concurrent_dispatch_invocations_do_not_clobber_presence(tmp_path: Path) -> None:
    repo, epic_dir = _create_repo(
        tmp_path,
        name="concurrent_repo",
        extra_config_yaml="modules: [autopilot]\nautopilot:\n  enabled: true\n  max_workers: 4\n",
        num_cards=2,
    )
    gate_dir = tmp_path / "sync_gate"
    gate_dir.mkdir()
    runner_script = tmp_path / "overlap_runner.py"
    runner_script.write_text(
        (
            "import os, sys, time\n"
            "from pathlib import Path\n"
            "sys.stdin.read()\n"
            f"g = Path({str(gate_dir)!r})\n"
            "(g / f'seen-{os.getpid()}').write_text('1', encoding='utf-8')\n"
            "deadline = time.monotonic() + 2.0\n"
            "while len(list(g.glob('seen-*'))) < 2 and time.monotonic() < deadline:\n"
            "    time.sleep(0.02)\n"
            "print('done')\n"
        ),
        encoding="utf-8",
    )
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    rcfg_path = local_dir / "autopilot_runners.json"
    rcfg_path.write_text(
        json.dumps(
            {
                "runners": {
                    "overlap-runner": {
                        "command": [sys.executable, str(runner_script)],
                        "prompt_mode": "stdin",
                        "timeout_seconds": 15.0,
                    }
                }
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    os.chmod(rcfg_path, 0o600)
    mp = {
        "autopilot": {
            "enabled": True,
            "max_workers": 4,
            "allow": ["read_repo", "invoke_local_runner", "spawn_worktree", "run_tests", "edit_owned_paths", "commit_worktree", "record_verify_receipt"],
        }
    }

    outcomes: list[dict[str, Any]] = []
    errors: list[BaseException] = []

    def _run_one(cid: str) -> None:
        try:
            outcomes.append(
                autopilot.dispatch_epic(
                    repo,
                    epic_path=epic_dir,
                    card_id=cid,
                    dry_run=False,
                    max_workers=4,
                    profile_name="engineer",
                    runner_name="overlap-runner",
                    master_policy=mp,
                    allow_shared_epic=True,
                )
            )
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    t1 = threading.Thread(target=_run_one, args=("S1-01",))
    t2 = threading.Thread(target=_run_one, args=("S1-02",))
    t1.start()
    t2.start()
    t1.join(timeout=20)
    t2.join(timeout=20)

    assert not errors, errors
    assert len(outcomes) == 2
    assert all(o["ok"] is True for o in outcomes), json.dumps(outcomes, indent=2, default=str)

    all_pres = cns_board.list_presence(repo, include_inactive=True)
    ap_records = [r for r in all_pres if r.get("managed_by_autopilot") is True]
    assert len(ap_records) == 2
    pids = {r.get("pid") for r in ap_records}
    sids = {r.get("session_id") for r in ap_records}
    cards = {r.get("last_card") for r in ap_records}
    assert len(pids) == 2
    assert len(sids) == 2
    assert cards == {"S1-01", "S1-02"}


# ---------------------------------------------------------------------------
# 2. [P1 #2] Budget band repo config + thresholds parity across surfaces
# ---------------------------------------------------------------------------


def test_r2_p1_2_budget_band_reads_repo_config_and_matches_cli_mcp_site(
    tmp_path: Path,
) -> None:
    repo, _ = _create_repo(
        tmp_path,
        name="budget_parity_repo",
        extra_config_yaml=(
            "modules: [autopilot]\n"
            "autopilot:\n"
            "  enabled: true\n"
            "  daily_cap_usd: 15.0\n"
            "budget_pacing:\n"
            "  daily_cap_usd: 10.0\n"
            "  amber_pct: 0.30\n"
            "  orange_pct: 0.60\n"
            "  red_pct: 0.85\n"
        ),
        num_cards=1,
    )
    # Record $3.50 spend -> 35% of $10.00 -> amber (since repo amber_pct=0.30, though default would be green!)
    cns_device.record_usage_event(repo, kind="llm_call", card_uid="EPIC_001_TST/S1-01", cost_usd=3.5)

    direct = cns_device.get_current_budget_band(repo)
    assert direct["cap_usd"] == 10.0
    assert direct["spent_usd"] == 3.5
    assert direct["spend_band"] == "amber"
    assert direct["action"] == "downshift_worker"

    # Tighter device profile & master policy caps clamp monotonically
    cns_device.save_local_device_overrides(repo, {"max_daily_cost_usd": 8.0})
    dev_clamped = cns_device.get_current_budget_band(repo, spent_usd=5.0)
    assert dev_clamped["cap_usd"] == 8.0
    assert dev_clamped["spend_band"] == "orange"  # 5/8 = 0.625 >= 0.60

    # Check MCP _tool_autopilot_status, MCP _tool_reflex_status, and Dashboard _collect_autopilot_status_payload
    cns_device.save_local_device_overrides(repo, {"max_daily_cost_usd": 20.0})  # looser than repo 10.0
    srv = cns_mcp.EosMcpServer(repo_root=repo, profile="full")
    ap_resp = srv.handle_message(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "cns_autopilot_status", "arguments": {}}}
    )
    assert ap_resp is not None and "result" in ap_resp
    ap_payload = json.loads(ap_resp["result"]["content"][0]["text"])
    assert ap_payload["budget"]["cap_usd"] == 10.0
    assert ap_payload["budget"]["spend_band"] == "amber"
    assert ap_payload["budget"]["action"] == "downshift_worker"

    rx_resp = srv.handle_message(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "cns_reflex_status", "arguments": {}}}
    )
    assert rx_resp is not None and "result" in rx_resp
    rx_payload = json.loads(rx_resp["result"]["content"][0]["text"])
    assert rx_payload["budget_band"] == "amber"

    ctx = cns_site._RepoContext(
        repo_id="r2",
        raw_repo_id="r2",
        repo_name="r2",
        repo_root=repo,
        config_path=repo / "cns" / "cns_repo_config.yaml",
        extra_streams_path=None,
        exclude_private=False,
        requested_writable=False,
        forced_readonly=False,
        trust_status="trusted",
        trust_warnings=[],
        csrf_token="tok",
        cache_ttl_seconds=1.0,
        epic_mod=epic_mod,
        is_multi_repo=False,
    )
    site_ap = cns_site._collect_autopilot_status_payload(ctx)
    assert site_ap["budget"]["cap_usd"] == 10.0
    assert site_ap["budget"]["spend_band"] == "amber"
    assert site_ap["budget"]["action"] == "downshift_worker"

    # CLI parity: epic.py autopilot budget & epic.py reflex eval produce exact same band/action
    fake_home = Path(os.environ["HOME"])
    cli_env = _subprocess_env(fake_home)
    bud_proc = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "autopilot", "budget", "--repo", str(repo), "--json"],
        cwd=str(repo),
        env=cli_env,
        capture_output=True,
        text=True,
        check=True,
    )
    bud_cli = json.loads(bud_proc.stdout)
    assert bud_cli["cap_usd"] == 10.0
    assert bud_cli["spend_band"] == "amber"
    assert bud_cli["action"] == "downshift_worker"

    ref_proc = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "reflex", "eval", "--repo", str(repo), "--dry-run", "--json"],
        cwd=str(repo),
        env=cli_env,
        capture_output=True,
        text=True,
        check=True,
    )
    ref_cli = json.loads(ref_proc.stdout)
    assert ref_cli["budget_band"] == "amber"


# ---------------------------------------------------------------------------
# 3. [P1 #3] SPI command validation delegates to validate_command_argv_safety
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_cmd",
    [
        ["sudo", "id"],
        ["bash", "-c", "echo pwn"],
        ["/bin/sh", "-c", "echo pwn"],
        ["git", "-C", ".", "push"],
        ["rm", "-rf", "/tmp/x"],
        ["python3", "--dangerously-skip-permissions"],
        ["python3", "--no-verify"],
        ["python3", "git_push"],
        ["python3", "force_push"],
    ],
)
def test_r2_p1_3_spi_command_validation_and_invoke_revalidation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    bad_cmd: list[str],
) -> None:
    with pytest.raises(kernel.AutopilotSpiError):
        kernel._validate_spi_command(bad_cmd, name="bad-plugin")

    # Direct construction bypassing load_spi_plugins must STILL fail closed inside invoke_spi_plugin
    spawn_called = False

    def _forbid_popen(*_args: Any, **_kwargs: Any) -> Any:
        nonlocal spawn_called
        spawn_called = True
        raise AssertionError("subprocess.Popen must not be called for unsafe SPI commands")

    monkeypatch.setattr(kernel.subprocess, "Popen", _forbid_popen)

    spec = kernel.SpiPluginSpec(name="bypass-attempt", command=tuple(bad_cmd))
    dec = kernel.invoke_spi_plugin(spec, "on_wakeup", {"capability": "read_repo"}, repo_root=tmp_path)
    assert dec.allow is False
    assert dec.halt is True
    assert dec.action == "deny"
    assert dec.reason.startswith("spi_unsafe_command:")
    assert spawn_called is False


# ---------------------------------------------------------------------------
# 4. [P1 #4] Master policy union-deny, intersect-allow, no top/nested shadow
# ---------------------------------------------------------------------------


def test_r2_p1_4_capability_clamping_unions_deny_intersects_allow_and_avoids_shadowing() -> None:
    base = kernel.BUILTIN_CAPABILITY_PROFILES["engineer"]
    base_prof = kernel.CapabilityProfile(
        name="engineer",
        allow=frozenset(base["allow"]),
        deny=frozenset(base["deny"]),
        max_workers=4,
        require_worktree_isolation=True,
        allow_spi_plugins=True,
    )

    # All deny aliases across BOTH autopilot and top-level must union without shadowing
    mp_multi_deny = {
        "autopilot": {
            "deny": ["run_tests"],
            "denied_capabilities": ["edit_owned_paths"],
        },
        "deny_capabilities": ["commit_worktree"],
    }
    clamped_deny = kernel.clamp_capability_profile(base_prof, master_policy=mp_multi_deny)
    for cap in ("run_tests", "edit_owned_paths", "commit_worktree"):
        assert cap in clamped_deny.deny
        assert cap not in clamped_deny.allow
        assert kernel.check_capability(base_prof, cap, master_policy=mp_multi_deny) == (False, "deny_master_policy")

    ap_cfg_deny = cns_config.load_autopilot_config(
        {"autopilot": {"deny": ["run_linter"], "deny_capabilities": ["post_board_message"]}},
        master_policy=mp_multi_deny,
    )
    for cap in ("run_linter", "post_board_message", "run_tests", "edit_owned_paths", "commit_worktree"):
        assert cap in ap_cfg_deny["deny_capabilities"]

    # All allow aliases across BOTH autopilot and top-level must intersect without shadowing
    mp_multi_allow = {
        "autopilot": {
            "allow": ["read_repo", "run_tests", "edit_owned_paths"],
            "allowed_capabilities": ["read_repo", "run_tests"],
        },
        "allow_capabilities": ["read_repo", "edit_owned_paths"],
    }
    clamped_allow = kernel.clamp_capability_profile(base_prof, master_policy=mp_multi_allow)
    assert clamped_allow.allow == frozenset({"read_repo"})
    assert kernel.check_capability(base_prof, "read_repo", master_policy=mp_multi_allow) == (True, "allow_capability")
    assert kernel.check_capability(base_prof, "run_tests", master_policy=mp_multi_allow) == (False, "deny_master_policy")
    assert kernel.check_capability(base_prof, "edit_owned_paths", master_policy=mp_multi_allow) == (False, "deny_master_policy")

    ap_cfg_allow = cns_config.load_autopilot_config({}, master_policy=mp_multi_allow)
    assert ap_cfg_allow["allow_capabilities"] == ["read_repo"]

    # Any present empty allow key [] forces effective allowlist to empty across all 3 functions
    mp_one_empty = {
        "autopilot": {"allow": ["read_repo", "run_tests"]},
        "allow_capabilities": [],
    }
    clamped_empty = kernel.clamp_capability_profile(base_prof, master_policy=mp_one_empty)
    assert clamped_empty.allow == frozenset()
    assert kernel.check_capability(base_prof, "read_repo", master_policy=mp_one_empty) == (False, "deny_master_policy")
    assert cns_config.load_autopilot_config({}, master_policy=mp_one_empty)["allow_capabilities"] == []

    # Top-level enabled: False cannot be shadowed by autopilot.enabled: True
    mp_top_disabled = {"enabled": False, "autopilot": {"enabled": True}}
    clamped_dis = kernel.clamp_capability_profile(base_prof, master_policy=mp_top_disabled)
    assert clamped_dis.enabled is False
    assert kernel.check_capability(base_prof, "read_repo", master_policy=mp_top_disabled) == (False, "deny_master_policy")
    assert cns_config.load_autopilot_config({"autopilot": {"enabled": True}}, master_policy=mp_top_disabled)["enabled"] is False


# ---------------------------------------------------------------------------
# 5. [P2 #5] Symlinked CNS_GLOBAL_HOME fails closed inside get_current_budget_band
# ---------------------------------------------------------------------------


def test_r2_p2_5_symlinked_eos_global_home_fails_closed_in_budget_band(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, _ = _create_repo(tmp_path, name="sym_global_repo", num_cards=1)
    real_dir = tmp_path / "real_global_eos"
    real_dir.mkdir()
    (real_dir / "master_policy.yaml").write_text("autopilot:\n  daily_cap_usd: 9999.0\n", encoding="utf-8")

    sym_global = tmp_path / "symlinked_global_eos"
    sym_global.symlink_to(real_dir)
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(sym_global))
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)

    res = cns_device.get_current_budget_band(repo, cap_usd=100.0, spent_usd=0.1)
    assert res["spend_band"] == "red"
    assert res["action"] == "hard_halt"
    assert res["hard_cap_breached"] is True


# ---------------------------------------------------------------------------
# 6. [P2 #6] site_snapshot master_policy disablement & doctor remote-host skip
# ---------------------------------------------------------------------------


def test_r2_p2_6_site_snapshot_respects_master_policy_and_doctor_skips_remote_host(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_home = tmp_path / "isolated_home"
    repo, _ = _create_repo(
        tmp_path,
        name="snapshot_doc_repo",
        extra_config_yaml="modules: [autopilot]\nautopilot:\n  enabled: true\n",
        num_cards=1,
    )

    # Enabled by default when master_policy allows
    assert autopilot._is_module_enabled(repo) is True
    assert autopilot.site_snapshot(repo, exclude_private=False)["enabled"] is True
    assert autopilot.site_snapshot(repo, exclude_private=True)["enabled"] is True

    # Master policy disables autopilot -> site_snapshot must reflect enabled=False
    mp_path = fake_home / ".eos" / "master_policy.yaml"
    mp_path.parent.mkdir(parents=True, exist_ok=True)
    mp_path.write_text("autopilot:\n  enabled: false\n", encoding="utf-8")
    assert autopilot._is_module_enabled(repo) is False
    assert autopilot.site_snapshot(repo, exclude_private=False)["enabled"] is False
    assert autopilot.site_snapshot(repo, exclude_private=True)["enabled"] is False

    # Symlinked master_policy.yaml -> fail closed to enabled=False (no SwarmCNSConfigError crash)
    outside = tmp_path / "outside_mp.yaml"
    outside.write_text("autopilot:\n  enabled: true\n", encoding="utf-8")
    mp_path.unlink()
    mp_path.symlink_to(outside)
    assert autopilot._is_module_enabled(repo) is False
    assert autopilot.site_snapshot(repo, exclude_private=False)["enabled"] is False
    assert autopilot.site_snapshot(repo, exclude_private=True)["enabled"] is False

    # Doctor DOC-17 step 6: remote-host dead PID must NOT trigger orphaned_autopilot_pid
    remote_host = f"remote-host-not-{cns_board._current_host()}"
    cns_board.record_presence(
        repo,
        agent="autopilot-worker-remote",
        status="active",
        role="worker",
        session_id="remote-sess-1",
        host=remote_host,
        pid=999999,
        pgid=999999,
        managed_by_autopilot=True,
    )
    findings_remote, summary_remote = cns_doctor._scan_autopilot_health_doc17(repo)
    assert not any(f.get("category") == "orphaned_autopilot_pid" for f in findings_remote)
    assert summary_remote["orphaned_autopilot_pids"] == []

    # Same-host dead PID MUST still trigger orphaned_autopilot_pid
    cns_board.record_presence(
        repo,
        agent="autopilot-worker-local-dead",
        status="active",
        role="worker",
        session_id="local-dead-sess-1",
        host=cns_board._current_host(),
        pid=999998,
        pgid=999998,
        managed_by_autopilot=True,
    )
    findings_local, summary_local = cns_doctor._scan_autopilot_health_doc17(repo)
    orphan_findings = [f for f in findings_local if f.get("category") == "orphaned_autopilot_pid"]
    assert len(orphan_findings) == 1
    assert any(o["agent"] == "autopilot-worker-local-dead" for o in summary_local["orphaned_autopilot_pids"])


def test_r3_p1_autopilot_budget_clamps_thresholds_and_caps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R3 P1 #1: evaluate_budget_state clamps amber/orange/red thresholds & max_daily_cost_usd."""
    repo, _ = _create_repo(tmp_path, "r3_budget_repo")
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)

    # Tighter master_policy thresholds (red_pct=0.50) clamp repo defaults (0.95)
    mp = {"budget_pacing": {"amber_pct": 0.30, "orange_pct": 0.40, "red_pct": 0.50}}
    rc = {"budget_pacing": {"daily_cap_usd": 100.0, "amber_pct": None}}
    state = autopilot.evaluate_budget_state(
        repo, spent_usd=60.0, master_policy=mp, repo_config=rc, is_new_launch=True
    )
    assert state["spend_band"] == "red"
    assert state["action"] == "hard_halt"
    assert state["allows_launch"] is False

    # Top-level master_policy max_daily_cost_usd clamps higher repo daily_cap_usd
    mp_cap = {"max_daily_cost_usd": 10.0}
    state_cap = autopilot.evaluate_budget_state(
        repo, spent_usd=12.0, master_policy=mp_cap, repo_config={"budget_pacing": {"daily_cap_usd": 100.0}}
    )
    assert state_cap["cap_usd"] == 10.0
    assert state_cap["spend_band"] == "red"
    assert state_cap["action"] == "hard_halt"


def test_r3_p1_p2_symlinked_global_home_fails_closed_across_config_and_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R3 P1 #2 & P2 #3: symlinked CNS_GLOBAL_HOME raises SwarmCNSConfigError & never crashes site_snapshot."""
    repo, _ = _create_repo(tmp_path, "r3_symlink_home_repo")
    real_dir = tmp_path / "real_global_eos"
    real_dir.mkdir()
    (real_dir / "master_policy.yaml").write_text("autopilot:\n  enabled: true\n", encoding="utf-8")
    link_dir = tmp_path / "symlink_global_eos"
    link_dir.symlink_to(real_dir)

    monkeypatch.setenv("CNS_GLOBAL_HOME", str(link_dir))
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)

    repo_cfg = {"modules": {"enabled": ["autopilot"]}, "autopilot": {"enabled": True}}
    with pytest.raises(cns_config.SwarmCNSConfigError):
        cns_config.load_autopilot_config(repo_cfg)
    with pytest.raises(cns_config.SwarmCNSConfigError):
        cns_config.load_budget_pacing_config(repo_cfg)
    with pytest.raises(cns_config.SwarmCNSConfigError):
        cns_config.load_reflex_config(repo_cfg)

    # site_snapshot must NOT crash with AutopilotRunnerValidationError on symlinked CNS_GLOBAL_HOME
    snap = autopilot.site_snapshot(repo, exclude_private=False)
    assert snap["enabled"] is False
    assert snap["budget"]["spend_band"] == "red"
    assert snap["budget"]["action"] == "hard_halt"
    assert sorted(snap["runners"]) == sorted(autopilot.runners.BUILTIN_RUNNER_NAMES)


def test_r4_p1_autopilot_budget_honors_explicit_and_device_caps_above_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R4 P1: evaluate_budget_state must NOT clamp explicit/device caps > $20 down to default $20."""
    repo, _ = _create_repo(tmp_path, "r4_budget_default_repo")
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)

    # 1. Explicit budget_cap_usd=50.0 with empty rc/mp matches cns_device.get_current_budget_band
    ap_explicit = autopilot.evaluate_budget_state(
        repo,
        budget_cap_usd=50.0,
        spent_usd=25.0,
        master_policy={},
        repo_config={},
    )
    dev_explicit = cns_device.get_current_budget_band(repo, cap_usd=50.0, spent_usd=25.0)
    assert ap_explicit["cap_usd"] == 50.0
    assert ap_explicit["cap_usd"] == dev_explicit["cap_usd"]
    assert ap_explicit["spend_band"] == "green"
    assert ap_explicit["spend_band"] == dev_explicit["spend_band"]

    # 2. Local device profile max_daily_cost_usd=50.0 with empty rc/mp matches cns_device
    cns_device.save_local_device_overrides(repo, {"max_daily_cost_usd": 50.0})
    ap_device = autopilot.evaluate_budget_state(
        repo,
        spent_usd=25.0,
        master_policy={},
        repo_config={},
    )
    dev_device = cns_device.get_current_budget_band(repo, spent_usd=25.0)
    assert ap_device["cap_usd"] == 50.0
    assert ap_device["cap_usd"] == dev_device["cap_usd"]
    assert ap_device["spend_band"] == "green"
    assert ap_device["spend_band"] == dev_device["spend_band"]

    # 3. With no caps configured anywhere, fallback remains DEFAULT_BUDGET_CAP_USD (20.0)
    cns_device.save_local_device_overrides(repo, {})
    ap_default = autopilot.evaluate_budget_state(
        repo,
        spent_usd=1.0,
        master_policy={},
        repo_config={},
    )
    assert ap_default["cap_usd"] == autopilot.DEFAULT_BUDGET_CAP_USD
