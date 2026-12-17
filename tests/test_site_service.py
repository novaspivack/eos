"""Tests for opt-in `cns site service` (launchd/systemd/Task Scheduler) and `install_global.py --upgrade` restart hook."""

from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
from contextlib import redirect_stdout

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_service  # noqa: E402
import install_global  # noqa: E402


def _make_repo(tmp_path: Path, name: str = "demo_repo") -> Path:
    repo = tmp_path / name
    (repo / "cns").mkdir(parents=True, exist_ok=True)
    (repo / "cns" / "epic.py").write_text("# stub\n", encoding="utf-8")
    return repo


def _fake_runner_factory(
    *,
    fail_first_kickstart: bool = False,
    fail_all: bool = False,
):
    calls: list[list[str]] = []
    kickstart_seen = {"count": 0}

    def _runner(argv, **_kw):
        cmd = list(argv)
        calls.append(cmd)
        if fail_all:
            return argparse.Namespace(returncode=1, stdout="", stderr="simulated failure")
        if fail_first_kickstart and cmd[:3] == ["launchctl", "kickstart", "-k"] and kickstart_seen["count"] == 0:
            kickstart_seen["count"] += 1
            return argparse.Namespace(returncode=113, stdout="", stderr="Could not find service")
        return argparse.Namespace(returncode=0, stdout="active\n", stderr="")

    return calls, _runner


def test_site_service_loopback_no_open_portfolio_and_readonly_render(tmp_path: Path) -> None:
    repo_a = _make_repo(tmp_path, "repo_a")
    repo_b = _make_repo(tmp_path, "repo_b")

    # Single-repo writable default
    mac_single = cns_service.render_service_configs(
        repo_a,
        os_name="macos",
        services=("dashboard",),
        target_dir=tmp_path / "LaunchAgents",
        port=8775,
        python_executable="/usr/bin/python3",
    )
    plist_single = plistlib.loads(mac_single["services"][0]["content"].encode("utf-8"))
    argv_single = plist_single["ProgramArguments"]
    assert "site" in argv_single and "serve" in argv_single
    assert "--writable" in argv_single
    assert "--host" in argv_single and argv_single[argv_single.index("--host") + 1] == "127.0.0.1"
    assert "--port" in argv_single and argv_single[argv_single.index("--port") + 1] == "8775"
    assert "--no-open" in argv_single
    assert "--repos" not in argv_single

    # Multi-repo portfolio + --readonly mode on Linux systemd --user
    lin_port = cns_service.render_service_configs(
        repo_a,
        os_name="linux",
        services=("dashboard",),
        target_dir=tmp_path / "systemd_user",
        port=8899,
        repos=[repo_a, repo_b],
        writable=False,
        python_executable="/usr/bin/python3",
    )
    svc_item = lin_port["services"][0]
    prog_args = svc_item["program_arguments"]
    assert "--writable" not in prog_args
    assert "--host" in prog_args and prog_args[prog_args.index("--host") + 1] == "127.0.0.1"
    assert "--port" in prog_args and prog_args[prog_args.index("--port") + 1] == "8899"
    assert "--no-open" in prog_args
    repos_idx = prog_args.index("--repos")
    assert prog_args[repos_idx + 1 :] == [str(repo_a.resolve()), str(repo_b.resolve())]
    assert "Type=simple" in svc_item["content"]
    assert "--no-open" in svc_item["content"]
    assert "--writable" not in svc_item["content"]

    # Non-loopback host & out-of-range ports strictly refused
    for bad_host in ("0.0.0.0", "192.168.1.10", "example.com", ""):
        with pytest.raises(cns_service.ServiceValidationError):
            cns_service.render_service_configs(
                repo_a,
                os_name="macos",
                services=("dashboard",),
                host=bad_host,
                target_dir=tmp_path / "LaunchAgents",
            )
    for bad_port in (80, 1023, 65536, True):
        with pytest.raises(cns_service.ServiceValidationError):
            cns_service.render_service_configs(
                repo_a,
                os_name="macos",
                services=("dashboard",),
                port=bad_port,  # type: ignore[arg-type]
                target_dir=tmp_path / "LaunchAgents",
            )


def test_site_service_symlink_and_ephemeral_path_refusal(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "sec_repo")
    sym_repo = tmp_path / "sym_repo"
    sym_repo.symlink_to(repo)
    sym_dir = tmp_path / "sym_dir"
    sym_dir.symlink_to(tmp_path)

    with pytest.raises(cns_service.ServiceSecurityError):
        cns_service.render_service_configs(sym_repo, os_name="macos", services=("dashboard",), target_dir=tmp_path / "la")

    with pytest.raises(cns_service.ServiceSecurityError):
        cns_service.render_service_configs(
            repo, os_name="macos", services=("dashboard",), repos=[repo, sym_repo], target_dir=tmp_path / "la"
        )

    with pytest.raises(cns_service.ServiceSecurityError):
        cns_service.render_service_configs(repo, os_name="macos", services=("dashboard",), target_dir=sym_dir)

    # Symlinked plist destination is refused by restart and treated as not-installed by is_service_installed
    la_dir = tmp_path / "LaunchAgents"
    la_dir.mkdir()
    plist_link = la_dir / "ai.swarmcns.dashboard.plist"
    plist_link.symlink_to(repo / "cns" / "epic.py")
    assert cns_service.is_service_installed("dashboard", os_name="macos", target_dir=la_dir) is False
    with pytest.raises(cns_service.ServiceSecurityError):
        cns_service.restart_services(repo, services=("dashboard",), os_name="macos", target_dir=la_dir)

    # Ephemeral uv / pipx / archive-v0 paths are refused
    for bad_bin in (
        "/tmp/uv/archive-v0/bin/cns",
        "/Users/demo/.cache/uv/archive-v0/bin/python3",
        "/opt/pipx/venvs/swarmcns/bin/cns",
    ):
        with pytest.raises(cns_service.ServiceValidationError):
            cns_service.render_service_configs(
                repo,
                os_name="macos",
                services=("dashboard",),
                target_dir=tmp_path / "la_clean",
                cns_bin=bad_bin,
            )
    with pytest.raises(cns_service.ServiceValidationError):
        cns_service.render_service_configs(
            repo,
            os_name="macos",
            services=("dashboard",),
            target_dir=tmp_path / "la_clean",
            repos=[Path("/tmp/uv/archive-v0/repo")],
        )


def test_site_service_cli_lifecycle_macos_and_linux(tmp_path: Path) -> None:
    repo_a = _make_repo(tmp_path, "cli_repo_a")
    repo_b = _make_repo(tmp_path, "cli_repo_b")

    # Simulate exact 2-line epic.py wiring under `site` subparsers
    root_p = argparse.ArgumentParser()
    top_sub = root_p.add_subparsers(dest="cmd", required=True)
    site_p = top_sub.add_parser("site")
    site_sub = site_p.add_subparsers(dest="site_cmd", required=True)
    cns_service.register_site_service_subparser(site_sub)

    for os_name, expected_file, expected_restart_prefix in (
        ("macos", "ai.swarmcns.dashboard.plist", ["launchctl", "kickstart", "-k"]),
        ("linux", "cns-dashboard.service", ["systemctl", "--user", "restart"]),
    ):
        svc_dir = tmp_path / f"svc_{os_name}"
        calls, runner = _fake_runner_factory()

        # 1. Dry-run install creates zero files and invokes zero OS commands
        ns_dry = root_p.parse_args(
            [
                "site",
                "service",
                "install",
                "--os",
                os_name,
                "--target-dir",
                str(svc_dir),
                "--port",
                "8780",
                "--repos",
                str(repo_a),
                str(repo_b),
                "--readonly",
                "--dry-run",
                "--json",
            ]
        )
        assert getattr(ns_dry, "streams_config", "MISSING") is None
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cns_service.cmd_site_service(ns_dry, repo_root=repo_a, subprocess_runner=runner)
        assert rc == 0
        dry_data = json.loads(buf.getvalue())
        assert dry_data["dry_run"] is True
        assert not svc_dir.exists()
        assert calls == []
        assert cns_service.is_service_installed("dashboard", os_name=os_name, target_dir=svc_dir) is False

        # 2. Restart before install is a clean no-op (never installs a daemon)
        ns_rst_missing = root_p.parse_args(
            ["site", "service", "restart", "--os", os_name, "--target-dir", str(svc_dir), "--json"]
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cns_service.cmd_site_service(ns_rst_missing, repo_root=repo_a, subprocess_runner=runner)
        assert rc == 0
        rst_missing = json.loads(buf.getvalue())
        assert rst_missing["ok"] is True
        assert rst_missing["restarted"] == []
        assert rst_missing["skipped"][0]["reason"] == "not_installed"
        assert not svc_dir.exists()

        # 3. Install
        ns_ins = root_p.parse_args(
            [
                "site",
                "service",
                "install",
                "--os",
                os_name,
                "--target-dir",
                str(svc_dir),
                "--port",
                "8780",
                "--repos",
                str(repo_a),
                str(repo_b),
                "--readonly",
                "--json",
            ]
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cns_service.cmd_site_service(ns_ins, repo_root=repo_a, subprocess_runner=runner)
        assert rc == 0
        ins_data = json.loads(buf.getvalue())
        assert ins_data["installed"] is True
        assert (svc_dir / expected_file).is_file()
        assert cns_service.is_service_installed("dashboard", os_name=os_name, target_dir=svc_dir) is True

        # 4. Status
        ns_st = root_p.parse_args(
            ["site", "service", "status", "--os", os_name, "--target-dir", str(svc_dir), "--json"]
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cns_service.cmd_site_service(ns_st, repo_root=repo_a, subprocess_runner=runner)
        assert rc == 0
        st_data = json.loads(buf.getvalue())
        assert st_data["installed_count"] == 1
        assert st_data["services"][0]["installed"] is True
        assert st_data["services"][0]["runtime_active"] is True

        # 5. Restart
        calls.clear()
        ns_rst = root_p.parse_args(
            ["site", "service", "restart", "--os", os_name, "--target-dir", str(svc_dir), "--json"]
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cns_service.cmd_site_service(ns_rst, repo_root=repo_a, subprocess_runner=runner)
        assert rc == 0
        rst_data = json.loads(buf.getvalue())
        assert rst_data["ok"] is True
        assert len(rst_data["restarted"]) == 1
        assert any(c[: len(expected_restart_prefix)] == expected_restart_prefix for c in calls)

        # 6. Uninstall
        ns_un = root_p.parse_args(
            ["site", "service", "uninstall", "--os", os_name, "--target-dir", str(svc_dir), "--json"]
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cns_service.cmd_site_service(ns_un, repo_root=repo_a, subprocess_runner=runner)
        assert rc == 0
        un_data = json.loads(buf.getvalue())
        assert un_data["count"] == 1
        assert not (svc_dir / expected_file).exists()
        assert cns_service.is_service_installed("dashboard", os_name=os_name, target_dir=svc_dir) is False


def test_restart_services_macos_fallback_and_pytest_host_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_repo(tmp_path, "rst_repo")
    la_dir = tmp_path / "LaunchAgents"
    cns_service.install_services(
        repo,
        os_name="macos",
        services=("dashboard",),
        target_dir=la_dir,
        activate=False,
    )
    assert cns_service.is_service_installed("dashboard", os_name="macos", target_dir=la_dir) is True

    # Under pytest without subprocess_runner or dry_run, host OS tools are never invoked
    def _boom(*_a, **_kw):
        raise AssertionError("Host subprocess.run must never execute under pytest without explicit runner")

    monkeypatch.setattr(subprocess, "run", _boom)
    blocked = cns_service.restart_services(repo, services=("dashboard",), os_name="macos", target_dir=la_dir)
    assert blocked["ok"] is True
    assert blocked["restarted"] == []
    assert blocked["skipped"][0]["reason"] == "host_mutation_blocked_under_pytest"

    # When kickstart returns non-zero (not loaded yet), fallback runs bootout + bootstrap
    calls, runner_fb = _fake_runner_factory(fail_first_kickstart=True)
    res_fb = cns_service.restart_services(
        repo,
        services=("dashboard",),
        os_name="macos",
        target_dir=la_dir,
        subprocess_runner=runner_fb,
    )
    assert res_fb["ok"] is True
    assert res_fb["restarted"][0]["method"] == "bootout+bootstrap"
    assert [c[:2] for c in calls] == [
        ["launchctl", "kickstart"],
        ["launchctl", "bootout"],
        ["launchctl", "bootstrap"],
    ]

    # When both kickstart and bootstrap fail, ok=False and error is recorded
    _calls_err, runner_err = _fake_runner_factory(fail_all=True)
    res_err = cns_service.restart_services(
        repo,
        services=("dashboard",),
        os_name="macos",
        target_dir=la_dir,
        subprocess_runner=runner_err,
    )
    assert res_err["ok"] is False
    assert len(res_err["failed"]) == 1

    # Windows Task Scheduler restart runs schtasks /End + /Run safely
    win_dir = tmp_path / "win_tasks"
    cns_service.install_services(
        repo,
        os_name="windows",
        services=("dashboard",),
        target_dir=win_dir,
        activate=False,
    )
    win_calls, win_runner = _fake_runner_factory()
    res_win = cns_service.restart_services(
        repo,
        services=("dashboard",),
        os_name="windows",
        target_dir=win_dir,
        subprocess_runner=win_runner,
    )
    assert res_win["ok"] is True
    assert res_win["restarted"][0]["method"] == "schtasks-run"
    assert [c[:2] for c in win_calls] == [["schtasks", "/End"], ["schtasks", "/Run"]]


def test_install_global_upgrade_restarts_only_when_dashboard_service_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "fake_home"
    fake_home.mkdir()
    prefix = fake_home / ".cns"
    repo = _make_repo(tmp_path, "up_repo")

    # 1. Default upgrade when NO dashboard service is installed: zero daemons created, restarted=False
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = install_global.main(
            [
                "--prefix",
                str(prefix),
                "--home-dir",
                str(fake_home),
                "--upgrade",
                "--no-global-audit",
                "--json",
            ]
        )
    assert rc == 0
    payload_none = json.loads(buf.getvalue())
    assert payload_none["dashboard_service_restarted"] is False
    assert not (fake_home / "Library" / "LaunchAgents" / "ai.swarmcns.dashboard.plist").exists()
    assert not (fake_home / ".config" / "systemd" / "user" / "cns-dashboard.service").exists()

    # 2. Install dashboard service into isolated fake_home for host OS (or macOS/Linux via helper)
    host_os = cns_service.detect_os_name()
    cns_service.install_services(
        repo,
        os_name=host_os,
        services=("dashboard",),
        home_dir=fake_home,
        activate=False,
    )
    assert cns_service.is_service_installed("dashboard", os_name=host_os, home_dir=fake_home) is True

    # Helper with mock runner gracefully restarts installed service
    calls, runner = _fake_runner_factory()
    hook_res = install_global._maybe_restart_dashboard_service(
        upgrade=True,
        no_restart_service=False,
        dry_run=False,
        home_dir=fake_home,
        os_name=host_os,
        subprocess_runner=runner,
    )
    assert hook_res["installed"] is True
    assert hook_res["dashboard_service_restarted"] is True
    assert len(calls) >= 1

    # 3. CLI `--upgrade` invokes cns_service.restart_services when installed & not --no-restart-service
    seen_calls: list[dict[str, object]] = []

    def _fake_restart(repo_root_arg=None, services=("dashboard",), **kwargs):
        seen_calls.append({"repo_root": repo_root_arg, "services": services, **kwargs})
        return {
            "ok": True,
            "restarted": [{"service": "dashboard", "id": "ai.swarmcns.dashboard", "method": "kickstart"}],
            "skipped": [],
            "failed": [],
        }

    monkeypatch.setattr(cns_service, "restart_services", _fake_restart)
    buf2 = io.StringIO()
    with redirect_stdout(buf2):
        rc2 = install_global.main(
            [
                "--prefix",
                str(prefix),
                "--home-dir",
                str(fake_home),
                "--upgrade",
                "--no-global-audit",
                "--json",
            ]
        )
    assert rc2 == 0
    payload_restarted = json.loads(buf2.getvalue())
    assert payload_restarted["dashboard_service_restarted"] is True
    assert len(seen_calls) == 1
    assert seen_calls[0]["services"] == ("dashboard",)

    # 4. `--no-restart-service` suppresses the restart call completely
    seen_calls.clear()
    buf3 = io.StringIO()
    with redirect_stdout(buf3):
        rc3 = install_global.main(
            [
                "--prefix",
                str(prefix),
                "--home-dir",
                str(fake_home),
                "--upgrade",
                "--no-restart-service",
                "--no-global-audit",
                "--json",
            ]
        )
    assert rc3 == 0
    payload_optout = json.loads(buf3.getvalue())
    assert payload_optout["dashboard_service_restarted"] is False
    assert seen_calls == []

    # 5. Restart failure never breaks the upgrade itself (graceful warning)
    def _failing_restart(*_a, **_kw):
        raise RuntimeError("simulated launchctl hiccup")

    monkeypatch.setattr(cns_service, "restart_services", _failing_restart)
    buf4 = io.StringIO()
    with redirect_stdout(buf4):
        rc4 = install_global.main(
            [
                "--prefix",
                str(prefix),
                "--home-dir",
                str(fake_home),
                "--upgrade",
                "--no-global-audit",
                "--json",
            ]
        )
    assert rc4 == 0
    payload_err = json.loads(buf4.getvalue())
    assert payload_err["dashboard_service_restarted"] is False
    assert "simulated launchctl hiccup" in payload_err["dashboard_service_warning"]


def test_install_global_upgrade_restart_executes_without_runner_when_home_matches_real_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression for P1-2: default home_dir=None must not be treated as isolated_target_dir."""
    fake_home = tmp_path / "real_home_sim"
    la_dir = fake_home / "Library" / "LaunchAgents"
    la_dir.mkdir(parents=True)
    plist_file = la_dir / "ai.swarmcns.dashboard.plist"
    plist_file.write_text("<plist/>", encoding="utf-8")

    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)

    invoked: list[list[str]] = []

    def _fake_subproc_run(argv, **_kw):
        invoked.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(cns_service.subprocess, "run", _fake_subproc_run)

    res = install_global._maybe_restart_dashboard_service(
        upgrade=True,
        no_restart_service=False,
        dry_run=False,
        home_dir=None,
        os_name="macos",
        subprocess_runner=None,
    )
    assert res["installed"] is True
    assert res["dashboard_service_restarted"] is True
    assert any(cmd[:2] == ["launchctl", "kickstart"] for cmd in invoked)
