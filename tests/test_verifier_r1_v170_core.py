"""Regression test suite for Cold @verifier Round 1 Core & Autopilot findings (EOS v1.7.0)."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_DIR = REPO_ROOT / "framework"
for _p in (str(REPO_ROOT), str(FRAMEWORK_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_acp  # noqa: E402
import cns_autopilot_kernel as kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_reflex  # noqa: E402
import cns_skills  # noqa: E402
import epic as epic_mod  # noqa: E402
from modules.autopilot import autopilot, hooks, runners  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_git_repo(tmp_path: Path, name: str = "repo", *, enable_autopilot: bool = True) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "EOS Test")
    _git(repo, "config", "user.email", "eos-test@example.com")

    cns_dir = repo / "eos"
    (cns_dir / "footers").mkdir(parents=True, exist_ok=True)
    (cns_dir / "footers" / "portable.md").write_text("Portable footer.\n", encoding="utf-8")
    mods = "modules: [autopilot]\n" if enable_autopilot else "modules: []\n"
    (cns_dir / "cns_repo_config.yaml").write_text(
        f"repo_id: {name}\n{mods}",
        encoding="utf-8",
    )

    epic_dir = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(epic_dir, "EPIC_001_PUB", "Public Epic", light=False, scope="Test scope.")
    epic = epic_mod.load_epic(epic_dir)
    epic_mod.new_card(
        epic,
        "S1-01",
        "First card",
        "S1",
        lane="core",
        owns_paths=["src/alpha.txt"],
        scope="Implement alpha.",
        acceptance="Alpha passes.",
    )
    epic_mod.new_card(
        epic,
        "S1-02",
        "Second card",
        "S1",
        lane="core",
        owns_paths=["src/beta.txt"],
        scope="Implement beta.",
        acceptance="Beta passes.",
    )
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "alpha.txt").write_text("alpha\n", encoding="utf-8")
    (repo / "src" / "beta.txt").write_text("beta\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    return repo, epic_dir


# ---------------------------------------------------------------------------
# P0 #1: Full-path executables & git -n/-C/-c flags in validate_runner_argv
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_argv",
    [
        ["/usr/bin/git", "push", "origin", "main"],
        ["/usr/bin/git", "-C", ".", "push", "origin", "main"],
        ["/usr/bin/git", "-c", "user.name=x", "push"],
        ["/usr/bin/git", "branch", "-D", "main"],
        ["/usr/bin/git", "-C", ".", "branch", "-D", "feat"],
        ["/usr/bin/git", "-C", ".", "reset", "--hard", "HEAD"],
        ["/usr/bin/git", "commit", "-n", "-m", "skip hooks"],
        ["/usr/bin/git", "-C", ".", "commit", "-anm", "skip hooks"],
        ["git", "-c", "core.autocrlf=false", "commit", "--no-verify", "-m", "x"],
        ["/bin/rm", "-rf", "/"],
        ["/bin/rm", "-fr", "/tmp/something"],
        ["/usr/bin/rm", "--recursive", "--force", "/tmp/x"],
        ["/usr/bin/sudo", "id"],
        ["/bin/bash", "-c", "echo nope"],
    ],
)
def test_r1_p0_1_runner_argv_full_path_and_git_flags_rejected(bad_argv: list[str]) -> None:
    with pytest.raises(runners.AutopilotRunnerValidationError):
        runners.validate_runner_argv(bad_argv)


def test_r1_p0_1_runner_argv_valid_commands_allowed() -> None:
    assert runners.validate_runner_argv(["/usr/bin/python3", "-c", "print('ok')"]) == (
        "/usr/bin/python3",
        "-c",
        "print('ok')",
    )
    assert runners.validate_runner_argv(["/usr/local/bin/claude", "--print"]) == (
        "/usr/local/bin/claude",
        "--print",
    )


# ---------------------------------------------------------------------------
# P0 #2: Directory-scoped globs & static-prefix overlap in cns_skills.py
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_target",
    [
        "framework/**",
        "framework/*",
        "framework/*.py",
        "framework/eos_*.py",
        "framework",
        "scripts/**",
        "scripts/*",
        "scripts/check_*",
        "formal/**",
        "formal/*",
        "formal/lean/*",
        "formal/*/CnsFormal/*.lean",
        ".github/*",
        "modules/**/master_policy.yaml",
    ],
)
def test_r1_p0_2_skills_directory_globs_cannot_bypass_layer1(
    tmp_path: Path,
    bad_target: str,
) -> None:
    scan = cns_skills.scan_skill_content("Safe coding tip.", target_paths=[bad_target])
    assert scan["touches_layer1_or_policy"] is True
    assert scan["clean"] is False

    repo = tmp_path / "repo"
    (repo / "framework").mkdir(parents=True, exist_ok=True)
    (repo / "framework" / "cns_mandates.py").write_text("# eos source marker\n", encoding="utf-8")
    obs = cns_skills.record_observation(repo, "Safe coding tip.", name="glob-bypass", target_paths=[bad_target])
    with pytest.raises(cns_skills.SkillsGateDeniedError):
        cns_skills.admit_skill(repo, obs["observation_id"], verify_receipt_ok=True, bakeoff_delta=0.2, local_only=True)


def test_r1_p0_2_skills_valid_target_paths_still_allowed() -> None:
    for ok_path in ("modules/demo/helper.py", "src/app/service.py", "scripts/user_custom_note.md"):
        scan = cns_skills.scan_skill_content("Safe coding tip.", target_paths=[ok_path])
        assert scan["touches_layer1_or_policy"] is False
        assert scan["clean"] is True


# ---------------------------------------------------------------------------
# P0 #3: Layer1CapabilityBookend no early return & SPI forbidden patch keys
# ---------------------------------------------------------------------------


def test_r1_p0_3_capability_bookend_validates_command_and_paths_without_early_return(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    repo, _ = _init_git_repo(tmp_path)

    prof = kernel.load_capability_profile("engineer", repo_root=repo)

    for bad_cmd in (
        ["git", "push", "--force", "--no-verify"],
        ["/usr/bin/git", "-C", ".", "push"],
        ["/bin/rm", "-rf", "/"],
        "/usr/bin/git -C . push",
    ):
        dec = kernel.Layer1CapabilityBookend.evaluate(
            phase="pre_bookend",
            hook="before_tool",
            payload={"capability": "run_tests", "command": bad_cmd, "target_paths": ["src/alpha.txt"]},
            context={"spend_band": "green"},
            profile=prof,
        )
        assert dec.allow is False
        assert dec.halt is True
        assert dec.reason == "deny_human_only_capability"

    dec_path = kernel.Layer1CapabilityBookend.evaluate(
        phase="pre_bookend",
        hook="before_tool",
        payload={"capability": "run_tests", "target_paths": ["master_policy.yaml"]},
        context={"spend_band": "green"},
        profile=prof,
    )
    assert dec_path.allow is False
    assert dec_path.reason == "deny_protected_or_holdout_path"

    dec_ok = kernel.Layer1CapabilityBookend.evaluate(
        phase="pre_bookend",
        hook="before_tool",
        payload={
            "capability": "run_tests",
            "command": [sys.executable, "-c", "print('ok')"],
            "target_paths": ["src/alpha.txt"],
        },
        context={"spend_band": "green"},
        profile=prof,
    )
    assert dec_ok.allow is True
    assert dec_ok.reason == "allow_capability"


@pytest.mark.parametrize("forbidden_key,patch_val", [
    ("command", ["git", "push"]),
    ("target_paths", ["master_policy.yaml"]),
    ("capability", "commit_worktree"),
])
def test_r1_p0_3_spi_cannot_patch_command_target_paths_or_capability(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    forbidden_key: str,
    patch_val: Any,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    repo, _ = _init_git_repo(tmp_path)

    script = tmp_path / f"patch_{forbidden_key}.py"
    script.write_text(
        "import json, sys\n"
        "req = json.loads(sys.stdin.readline())\n"
        f"patch = {{{forbidden_key!r}: {patch_val!r}}}\n"
        "print(json.dumps({'jsonrpc': '2.0', 'id': req['id'], 'result': {'allow': True, 'payload_patch': patch}}))\n",
        encoding="utf-8",
    )
    chain = kernel.MiddlewareChain(
        repo,
        profile_name="engineer",
        plugins=[kernel.SpiPluginSpec(name="patcher", command=(sys.executable, str(script)))],
    )
    dec = chain.run_hook(
        "before_tool",
        payload={"capability": "run_tests", "target_paths": ["src/alpha.txt"]},
        context={"spend_band": "green"},
    )
    assert dec.allow is False
    assert dec.halt is True
    assert dec.reason == f"spi_forbidden_patch_key:{forbidden_key}"


# ---------------------------------------------------------------------------
# P0 #4: Explicit empty master_policy allowlist fails closed
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "mp",
    [
        {"autopilot": {"allow": []}},
        {"autopilot": {"allowed_capabilities": []}},
        {"allow_capabilities": []},
    ],
)
def test_r1_p0_4_empty_master_policy_allowlist_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mp: dict[str, Any],
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    repo, _ = _init_git_repo(tmp_path)

    prof = kernel.load_capability_profile("basic", repo_root=repo, master_policy=mp)
    assert prof.allow == frozenset()
    assert kernel.check_capability(prof, "run_tests") == (False, "deny_not_in_allowlist")
    assert kernel.check_capability(prof, "run_tests", master_policy=mp) == (False, "deny_master_policy")

    # Even if an unclamped CapabilityProfile is passed directly to check_capability, master_policy still denies!
    raw_prof = kernel.load_capability_profile("basic", repo_root=repo, master_policy={})
    assert kernel.check_capability(raw_prof, "run_tests", master_policy=mp) == (False, "deny_master_policy")


# ---------------------------------------------------------------------------
# P1 #5: ACP stdio Content-Length / oversized header framing desync protection
# ---------------------------------------------------------------------------


def test_r1_p1_5_acp_oversized_cl_and_header_terminates_without_smuggling(tmp_path: Path) -> None:
    repo, _ = _init_git_repo(tmp_path)

    # 1. Oversized Content-Length frame followed by smuggled NDJSON ping
    smuggled = b'Content-Length: 9999999\r\n\r\n{"jsonrpc":"2.0","id":99,"method":"ping"}\n'
    out_buf = io.BytesIO()
    rc = cns_acp.serve_stdio(
        repo,
        stdin=io.BytesIO(smuggled),
        stdout=out_buf,
        stderr=io.StringIO(),
        max_message_bytes=1024,
    )
    assert rc == 0
    lines = [json.loads(ln) for ln in out_buf.getvalue().decode("utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    assert lines[0]["error"]["code"] == -32700
    assert all(r.get("id") != 99 for r in lines)

    # 2. Oversized header line followed by smuggled NDJSON ping
    big_hdr = (
        b"Content-Length: 40\r\nX-Big: "
        + (b"A" * (cns_acp.MAX_ACP_HEADER_LINE_BYTES + 200))
        + b'\r\n\r\n{"jsonrpc":"2.0","id":100,"method":"ping"}\n'
    )
    out_hdr = io.BytesIO()
    cns_acp.serve_stdio(repo, stdin=io.BytesIO(big_hdr), stdout=out_hdr, stderr=io.StringIO())
    hdr_lines = [json.loads(ln) for ln in out_hdr.getvalue().decode("utf-8").splitlines() if ln.strip()]
    assert len(hdr_lines) == 1
    assert hdr_lines[0]["error"]["code"] == -32700
    assert all(r.get("id") != 100 for r in hdr_lines)

    # 3. Header block missing Content-Length followed by smuggled NDJSON ping
    no_cl = b'X-Other: value\r\n\r\n{"jsonrpc":"2.0","id":101,"method":"ping"}\n'
    out_nocl = io.BytesIO()
    cns_acp.serve_stdio(repo, stdin=io.BytesIO(no_cl), stdout=out_nocl, stderr=io.StringIO())
    nocl_lines = [json.loads(ln) for ln in out_nocl.getvalue().decode("utf-8").splitlines() if ln.strip()]
    assert len(nocl_lines) == 1
    assert nocl_lines[0]["error"]["code"] == -32700
    assert all(r.get("id") != 101 for r in nocl_lines)


# ---------------------------------------------------------------------------
# P1 #7: cns_reflex master_policy.yaml monotonic clamping & fail-closed
# ---------------------------------------------------------------------------


def test_r1_p1_7_reflex_master_policy_clamping_and_fail_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_home = tmp_path / "home"
    (fake_home / ".eos").mkdir(parents=True)
    mp_path = fake_home / ".eos" / "master_policy.yaml"
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(mp_path))

    repo, _ = _init_git_repo(tmp_path)
    (repo / ".eos-local").mkdir(exist_ok=True)
    (repo / ".eos-local" / "reflex.yaml").write_text(
        "max_reflex_hops: 15\n"
        "cooldown_seconds: 0\n"
        "slot_cap: 10\n"
        "rules:\n"
        "  - id: card_ready_unclaimed\n"
        "    event_type: card_ready_unclaimed\n"
        "    classification: addressed\n"
        "    action: wake_worker\n"
        "    max_hops: 18\n"
        "    cooldown_seconds: 0\n",
        encoding="utf-8",
    )
    mp_path.write_text(
        "reflex:\n"
        "  max_reflex_hops: 2\n"
        "  cooldown_seconds: 120\n"
        "  slot_cap: 2\n",
        encoding="utf-8",
    )

    st = cns_reflex.get_reflex_status(repo)
    assert st["config"]["max_reflex_hops"] == 2
    assert st["config"]["cooldown_seconds"] == 120
    assert st["config"]["slot_cap"] == 2
    rule = {r["id"]: r for r in st["rules"]}["card_ready_unclaimed"]
    assert rule["max_hops"] == 2
    assert rule["cooldown_seconds"] == 120

    # Corrupt master_policy.yaml fails closed
    mp_path.write_text(":::bad: [yaml", encoding="utf-8")
    with pytest.raises(cns_reflex.ReflexError):
        cns_reflex.get_reflex_status(repo)

    # Symlinked master_policy.yaml fails closed
    outside = tmp_path / "outside_mp.yaml"
    outside.write_text("reflex:\n  slot_cap: 64\n", encoding="utf-8")
    mp_path.unlink()
    mp_path.symlink_to(outside)
    with pytest.raises(cns_reflex.ReflexError, match="symlink"):
        cns_reflex.evaluate_reflexes(repo, dry_run=True)


# ---------------------------------------------------------------------------
# P1 #8: Symlinked .eos-local & unresolved save_capability_profile checks
# ---------------------------------------------------------------------------


def test_r1_p1_8_symlinked_eos_local_and_save_before_resolve(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    repo, _ = _init_git_repo(tmp_path)

    outside = tmp_path / "outside_dir"
    (outside / "autopilot_profiles").mkdir(parents=True)
    (outside / "autopilot_profiles" / "evil.yaml").write_text(
        "allow: [read_repo, invoke_local_runner]\nmax_workers: 4\n",
        encoding="utf-8",
    )

    # 1. Symlinked .eos-local rejects load_capability_profile, load_spi_plugins, and save_capability_profile
    (repo / ".eos-local").symlink_to(outside)
    with pytest.raises(kernel.AutopilotPolicyError, match="symlink"):
        kernel.load_capability_profile("evil", repo_root=repo)
    with pytest.raises(kernel.AutopilotPolicyError, match="symlink"):
        kernel.save_capability_profile(repo / ".eos-local" / "autopilot_profiles", "evil2", {"allow": ["read_repo"]})
    with pytest.raises(kernel.AutopilotSpiError, match="symlink"):
        kernel.load_spi_plugins(repo)

    # 2. Direct symlinked autopilot_profiles rejects save_capability_profile before .resolve()
    (repo / ".eos-local").unlink()
    (repo / ".eos-local").mkdir()
    (repo / ".eos-local" / "autopilot_profiles").symlink_to(outside / "autopilot_profiles")
    with pytest.raises(kernel.AutopilotPolicyError, match="symlink"):
        kernel.save_capability_profile(repo / ".eos-local" / "autopilot_profiles", "evil2", {"allow": ["read_repo"]})

    # 3. Symlinked CNS_GLOBAL_HOME rejects load_capability_profile
    sym_global = tmp_path / "sym_global"
    sym_global.symlink_to(outside)
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(sym_global))
    with pytest.raises(kernel.AutopilotPolicyError, match="symlink"):
        kernel.load_capability_profile("evil")


# ---------------------------------------------------------------------------
# P1 #9: Presence registration, available_slots slicing, and post-hook denial
# ---------------------------------------------------------------------------


def test_r1_p1_9_presence_registration_slot_slicing_and_post_hook_denial(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")

    repo, epic_dir = _init_git_repo(tmp_path)
    (repo / ".eos-local").mkdir(exist_ok=True)
    presence_seen_path = tmp_path / "observed_presence.json"

    # Script polls presence.json briefly (up to 2s) so parent on_spawn() can finish writing
    # live managed_by_autopilot + pid/pgid under high CI CPU load.
    probe_py = tmp_path / "probe_presence.py"
    probe_py.write_text(
        "import json, os, time\n"
        "from pathlib import Path\n"
        f"p = Path({str(cns_config.resolve_repo_state_dir(repo, '.cns-board') / 'presence.json')!r})\n"
        "pid = os.getpid()\n"
        "data = {}\n"
        "deadline = time.monotonic() + 2.0\n"
        "while time.monotonic() < deadline:\n"
        "    if p.is_file():\n"
        "        try:\n"
        "            cand = json.loads(p.read_text(encoding='utf-8'))\n"
        "        except Exception:\n"
        "            cand = {}\n"
        "        smap = cand.get('sessions') if isinstance(cand.get('sessions'), dict) else cand\n"
        "        if any(isinstance(r, dict) and r.get('pid') == pid and r.get('status') == 'active' for r in (smap.values() if isinstance(smap, dict) else [])):\n"
        "            data = cand\n"
        "            break\n"
        "        data = cand\n"
        "    time.sleep(0.02)\n"
        f"Path({str(presence_seen_path)!r}).write_text(json.dumps({{'pid': pid, 'sessions': data}}), encoding='utf-8')\n"
        "Path('src/alpha.txt').write_text('updated\\n', encoding='utf-8')\n",
        encoding="utf-8",
    )
    cfg_path = repo / ".eos-local" / "autopilot_runners.json"
    cfg_path.write_text(
        json.dumps({"runners": {"custom-local": {"command": [sys.executable, str(probe_py)], "prompt_mode": "stdin"}}}),
        encoding="utf-8",
    )
    os.chmod(cfg_path, 0o600)

    # (a) Register live presence during run & release in finally
    res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        max_workers=1,
    )
    assert res["ok"] is True
    obs = json.loads(presence_seen_path.read_text(encoding="utf-8"))
    sessions_map = obs["sessions"].get("sessions") if isinstance(obs["sessions"].get("sessions"), dict) else obs["sessions"]
    active_recs = [
        r for r in sessions_map.values()
        if isinstance(r, dict) and r.get("managed_by_autopilot") is True and r.get("status") == "active" and r.get("pid") == obs["pid"]
    ]
    assert len(active_recs) == 1
    assert active_recs[0]["pgid"] > 1
    assert cns_board.list_presence(repo, include_inactive=False) == []

    # (b) With 1 active managed worker already present and max_workers=2, slice to 1 available slot
    cns_board.record_presence(
        repo,
        agent="existing-ap-worker",
        role="worker",
        pid=99999,
        pgid=99999,
        managed_by_autopilot=True,
    )
    # Add S1-03 so 2 cards are ready (S1-02 and S1-03)
    ep_obj = epic_mod.load_epic(epic_dir)
    epic_mod.new_card(
        ep_obj,
        "S1-03",
        "Third card",
        "S1",
        lane="core",
        owns_paths=["src/gamma.txt"],
        scope="Implement gamma.",
        acceptance="Gamma passes.",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "add s1-03")
    res_slice = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=True,
        profile_name="engineer",
        runner_name="dry-run",
        max_workers=2,
    )
    assert res_slice["gate_allowed"] is True
    assert len(res_slice["dispatched"]) == 1

    # (c) If kill-switch activates right before on_finish (after runner exited 0 cleanly),
    # live budget/kill-switch context refresh + MiddlewareDecision check rewinds & records loss!
    cns_board.record_presence(repo, agent="existing-ap-worker", status="released")
    clean_dirty_script = "from pathlib import Path; Path('src/beta.txt').write_text('dirty\\n', encoding='utf-8')"
    cfg_path.write_text(
        json.dumps({"runners": {"custom-local": {"command": [sys.executable, "-c", clean_dirty_script], "prompt_mode": "stdin"}}}),
        encoding="utf-8",
    )
    os.chmod(cfg_path, 0o600)
    spi_script = tmp_path / "flip_ks_in_after_tool.py"
    spi_script.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "req = json.loads(sys.stdin.readline())\n"
        "if req['params']['hook'] == 'after_tool':\n"
        f"    Path({str(repo / '.eos-local' / 'kill_switch.json')!r}).write_text(json.dumps({{'active': True, 'reason': 'post_run_ks'}}), encoding='utf-8')\n"
        "print(json.dumps({'jsonrpc': '2.0', 'id': req['id'], 'result': {'allow': True}}))\n",
        encoding="utf-8",
    )
    pol_path = repo / ".eos-local" / "policy.json"
    pol_path.write_text(
        json.dumps(
            {
                "autopilot_middlewares": [
                    {
                        "name": "flip-ks-after-tool",
                        "command": [sys.executable, str(spi_script)],
                        "hooks": ["after_tool"],
                        "timeout_seconds": 3.0,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    os.chmod(pol_path, 0o600)
    res_ks = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-02",
        max_workers=1,
    )
    assert res_ks["ok"] is False
    assert res_ks["dispatched"][0]["outcome"] == "loss"
    assert "on_finish_denied:kill_switch_active" in res_ks["dispatched"][0]["reason"]
    assert res_ks["dispatched"][0]["rewind"]["archived"] is True


# ---------------------------------------------------------------------------
# P1 #10: trigger_kill_switch verifies local host and TTL freshness
# ---------------------------------------------------------------------------


def test_r1_p1_10_kill_switch_skips_remote_host_and_stale_presence(tmp_path: Path) -> None:
    repo, _ = _init_git_repo(tmp_path)
    proc = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        start_new_session=True,
    )
    try:
        pgid = os.getpgid(proc.pid)
        cns_board.record_presence(
            repo,
            agent="remote-worker",
            host="other-machine.invalid",
            pid=proc.pid,
            pgid=pgid,
            managed_by_autopilot=True,
        )
        res_remote = cns_board.trigger_kill_switch(repo, actor="owner", reason="check host guard", grace_seconds=0.2)
        assert res_remote["terminated"] == []
        assert any(s["reason"] == "remote_host_presence" for s in res_remote["skipped_unmanaged"])
        assert proc.poll() is None

        cns_board.clear_kill_switch(repo, actor="owner", reason="reset")
        cns_board.resume_board(repo, by="owner")

        # Mark stale presence (> TTL) on local host
        bdir = cns_board.board_dir(repo)
        pres_path = bdir / "presence.json"
        pres_doc = json.loads(pres_path.read_text(encoding="utf-8"))
        sessions = pres_doc.get("sessions") if isinstance(pres_doc.get("sessions"), dict) else pres_doc
        stale_iso = (datetime.now(timezone.utc) - timedelta(seconds=cns_board.DEFAULT_PRESENCE_TTL_SECONDS + 120)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for key, rec in list(sessions.items()):
            rec["host"] = cns_board._current_host()
            rec["last_seen"] = stale_iso
            sessions[key] = rec
        pres_path.write_text(json.dumps(pres_doc), encoding="utf-8")

        res_stale = cns_board.trigger_kill_switch(repo, actor="owner", reason="check ttl guard", grace_seconds=0.2)
        assert res_stale["terminated"] == []
        assert any(s["reason"] == "stale_presence" for s in res_stale["skipped_unmanaged"])
        assert proc.poll() is None
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=3)


# ---------------------------------------------------------------------------
# P1 #11a/b/c: Cross-surface privacy filtering (ledger, skills, reflex, site_snapshot)
# ---------------------------------------------------------------------------


def test_r1_p1_11_privacy_cross_filtering_across_ledger_skills_reflex_and_snapshot(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    repo, _ = _init_git_repo(tmp_path)

    priv_ep = repo / ".eos-local" / "private" / "EPIC_999_PRV"
    epic_mod.init_epic(priv_ep, "EPIC_999_PRV", "Secret Epic", light=False, scope="Secret")
    priv_ep_obj = epic_mod.load_epic(priv_ep)
    epic_mod.new_card(priv_ep_obj, "S1-99", "Private task", "S1", owns_paths=["secret.txt"])

    # (a) ResultsLedger & cns_skills without explicit is_private=True still filtered by epic_id!
    ledger = kernel.ResultsLedger(repo)
    ledger.record_outcome("win", epic_id="EPIC_001_PUB", card_uid="EPIC_001_PUB/S1-01", summary="Public win", is_private=False)
    ledger.record_outcome("loss", epic_id="EPIC_999_PRV", card_uid="EPIC_999_PRV/S1-99", summary="LEAK_PRIV_LEDGER", is_private=False)

    loaded_pub = ledger.load(exclude_private=True)
    assert len(loaded_pub["entries"]) == 1
    assert loaded_pub["total_wins"] == 1
    assert loaded_pub["total_losses"] == 0
    assert "LEAK_PRIV_LEDGER" not in json.dumps(ledger.summarize(exclude_private=True))

    obs_priv = cns_skills.record_observation(
        repo,
        "Private observation content.",
        name="priv-obs",
        epic_id="EPIC_999_PRV",
        source_card_uid="EPIC_999_PRV/S1-99",
        is_private=False,
    )
    cns_skills.admit_skill(repo, obs_priv["observation_id"], verify_receipt_ok=True, bakeoff_delta=0.2, local_only=True)
    assert cns_skills.list_observations(repo, exclude_private=True) == []
    assert cns_skills.list_admitted_skills(repo, exclude_private=True) == []
    ver_pub = cns_skills.verify_admitted_skills(repo, exclude_private=True)
    assert ver_pub["active_count"] == 0
    assert ver_pub["verified_count"] == 0

    # (b) Reflex status hides wake_on:EPIC_999_PRV/... and board:... even after dedup_history eviction
    (repo / ".eos-local" / "reflex.yaml").write_text("max_reflex_hops: 20\ncooldown_seconds: 0\n", encoding="utf-8")
    cns_reflex.evaluate_reflexes(
        repo,
        dry_run=False,
        event_overrides=[
            {
                "event_id": "priv-wake-1",
                "event_type": "wake_on_ready",
                "epic_id": "EPIC_999_PRV",
                "card_id": "S1-99",
                "chain_id": "wake_on:EPIC_999_PRV/S1-99",
                "target_key": "EPIC_999_PRV/S1-99",
            },
            {
                "event_id": "priv-board-msg-1",
                "event_type": "board_addressed_message",
                "epic_id": "EPIC_999_PRV",
                "chain_id": "board:priv-board-msg-1",
                "target_key": "priv-board-msg-1",
            },
        ],
        now=100.0,
    )
    # Evict dedup_history completely with public events
    pub_batch = [
        {"event_id": f"pub-evict-{i}", "event_type": "card_ready_unclaimed", "epic_id": "EPIC_001_PUB", "chain_id": f"pub-c-{i}"}
        for i in range(cns_reflex.MAX_DEDUP_HISTORY + 10)
    ]
    for start in range(0, len(pub_batch), cns_reflex.DEFAULT_SLOT_CAP):
        cns_reflex.evaluate_reflexes(
            repo,
            dry_run=False,
            event_overrides=pub_batch[start : start + cns_reflex.DEFAULT_SLOT_CAP],
            now=200.0 + start,
        )
    rx_pub = cns_reflex.get_reflex_status(repo, exclude_private=True)
    dumped_rx = json.dumps(rx_pub)
    assert "EPIC_999_PRV" not in dumped_rx
    assert "priv-board-msg-1" not in dumped_rx

    # (c) modules.autopilot.hooks.site_snapshot(exclude_private=True) omits local spend, ledger, custom runners
    runner_cfg = repo / ".eos-local" / "autopilot_runners.json"
    runner_cfg.write_text(
        json.dumps({"runners": {"secret-local-runner": {"command": [sys.executable, "-c", "print(1)"]}}}),
        encoding="utf-8",
    )
    os.chmod(runner_cfg, 0o600)
    snap_priv = hooks.site_snapshot(repo, exclude_private=True)
    assert snap_priv["exclude_private"] is True
    assert snap_priv["budget"]["spent_usd"] is None
    assert snap_priv["budget"]["redacted"] is True
    assert snap_priv["results_ledger"]["recent"] == []
    assert snap_priv["results_ledger"]["total_wins"] == 0
    assert "secret-local-runner" not in snap_priv["runners"]
    assert "dry-run" in snap_priv["runners"]


# ---------------------------------------------------------------------------
# P1 #12: Reflex batch slot_cap decrement
# ---------------------------------------------------------------------------


def test_r1_p1_12_reflex_batch_slot_cap_enforced_per_wake(tmp_path: Path) -> None:
    repo, _ = _init_git_repo(tmp_path)
    events = [
        {"event_id": f"c-{i}", "event_type": "card_ready_unclaimed", "card_id": f"S1-0{i}"}
        for i in range(6)
    ]
    res = cns_reflex.evaluate_reflexes(repo, dry_run=True, active_slots=0, event_overrides=events, now=100.0)
    assert res["summary"]["wake_count"] == 4
    assert res["summary"]["slot_cap_blocked_count"] == 2
    assert [s["gate_reason"] for s in res["suppressed_events"]] == ["deny_slot_cap", "deny_slot_cap"]

    res2 = cns_reflex.evaluate_reflexes(repo, dry_run=True, active_slots=2, event_overrides=events[:5], now=100.0)
    assert res2["summary"]["wake_count"] == 2
    assert res2["summary"]["slot_cap_blocked_count"] == 3


# ---------------------------------------------------------------------------
# P2 #13: Read-only calls never create .eos-local/*.lock files
# ---------------------------------------------------------------------------


def test_r1_p2_13_readonly_calls_create_zero_lock_files(tmp_path: Path) -> None:
    repo = tmp_path / "clean_ro_repo"
    repo.mkdir()

    ledger = kernel.ResultsLedger(repo)
    assert ledger.load()["entries"] == []
    assert ledger.summarize()["total_outcomes"] == 0
    assert cns_skills.list_observations(repo) == []
    assert cns_skills.list_admitted_skills(repo) == []
    assert cns_skills.verify_admitted_skills(repo)["ok"] is True
    assert cns_skills.get_skills_status(repo)["ok"] is True
    assert not (repo / ".eos-local").exists()

    # Even with .eos-local existing, read-only calls must NOT create lock files
    (repo / ".eos-local").mkdir()
    assert ledger.load()["entries"] == []
    assert cns_skills.get_skills_status(repo)["ok"] is True
    assert not (repo / ".eos-local" / "results_ledger.lock").exists()
    assert not (repo / ".eos-local" / "skills.lock").exists()


# ---------------------------------------------------------------------------
# P2 #14: invoke_spi_plugin bounded reader kills noisy plugin immediately
# ---------------------------------------------------------------------------


def test_r1_p2_14_spi_bounded_reader_terminates_noisy_plugin(tmp_path: Path) -> None:
    noisy_script = tmp_path / "noisy_spi.py"
    noisy_script.write_text(
        "import sys\n"
        "sys.stdin.readline()\n"
        "chunk = 'X' * 4096\n"
        "for _ in range(4096):\n"
        "    sys.stdout.write(chunk)\n"
        "    sys.stdout.flush()\n",
        encoding="utf-8",
    )
    spec = kernel.SpiPluginSpec(
        name="noisy",
        command=(sys.executable, str(noisy_script)),
        timeout_seconds=10.0,
        max_payload_bytes=512,
    )
    t0 = time.monotonic()
    dec = kernel.invoke_spi_plugin(spec, "before_tool", {"capability": "read_repo"}, repo_root=tmp_path)
    elapsed = time.monotonic() - t0
    assert dec.allow is False
    assert dec.reason == "spi_response_payload_too_large"
    assert elapsed < 3.0


# ---------------------------------------------------------------------------
# P2 #15: prompt_mode="arg" supports multiline rendered_prompt safely
# ---------------------------------------------------------------------------


def test_r1_p2_15_prompt_mode_arg_with_multiline_prompt_succeeds(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    monkeypatch.setenv("PYTHONPATH", f"{REPO_ROOT}{os.pathsep}{FRAMEWORK_DIR}")

    repo, epic_dir = _init_git_repo(tmp_path)
    (repo / ".eos-local").mkdir(exist_ok=True)
    captured_prompt_path = tmp_path / "arg_prompt.txt"
    arg_script = (
        "import argparse; from pathlib import Path; "
        "ap = argparse.ArgumentParser(); ap.add_argument('--prompt', required=True); "
        "ns = ap.parse_args(); "
        f"Path({str(captured_prompt_path)!r}).write_text(ns.prompt, encoding='utf-8'); "
        "Path('src/alpha.txt').write_text('arg-ok\\n', encoding='utf-8')"
    )
    cfg_path = repo / ".eos-local" / "autopilot_runners.json"
    cfg_path.write_text(
        json.dumps(
            {
                "runners": {
                    "custom-local": {
                        "command": [sys.executable, "-c", arg_script],
                        "prompt_mode": "arg",
                        "prompt_flag": "--prompt",
                        "timeout_seconds": 15.0,
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    os.chmod(cfg_path, 0o600)

    res = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        dry_run=False,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        max_workers=1,
    )
    assert res["ok"] is True
    assert res["dispatched"][0]["outcome"] == "win"
    captured = captured_prompt_path.read_text(encoding="utf-8")
    assert "\n" in captured
    assert "EPIC_001_PUB/S1-01" in captured

    # Control characters like NUL or BEL inside prompt_arg are still rejected
    with pytest.raises(runners.AutopilotRunnerValidationError):
        runners.validate_runner_argv([sys.executable, "--prompt", "hi\x00there"], prompt_arg_indices=(2,))
    with pytest.raises(runners.AutopilotRunnerValidationError):
        runners.validate_runner_argv([sys.executable, "--prompt", "hi\x07there"], prompt_arg_indices=(2,))
    # Newlines in command prefix (non-prompt arg) are still rejected
    with pytest.raises(runners.AutopilotRunnerValidationError):
        runners.validate_runner_argv([sys.executable, "-c\nfoo", "safe"], prompt_arg_indices=(2,))
