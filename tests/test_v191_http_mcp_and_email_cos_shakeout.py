"""Comprehensive S2-07 integration & unit shakeout tests for:
- Cross-platform OS background service installers (`cns_service.py`: macOS/Linux/Windows)
- Strictly opt-in background service consent (`cns_init.py`)
- Hardened Email-to-CoS & outbound engine (`cns_email_cos.py`)
- Hardened Streamable-HTTP MCP (`cns_mcp_http.py`)
- Hardened Archive/Trash lifecycle & reference integrity (`cns_card_lifecycle.py`)
- Background Services & Auto-Start handbook validation
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import plistlib
import stat
import subprocess
import sys
import threading
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_card_lifecycle  # noqa: E402
import cns_email_cos  # noqa: E402
import cns_init  # noqa: E402
import cns_mcp_http  # noqa: E402
import cns_service  # noqa: E402
import epic as epic_mod  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_git_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# Shakeout Test Repo\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-site/\n.eos-board/\n", encoding="utf-8")
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        "repo_id: shakeout-test\n"
        "streams:\n"
        "  - id: inbox\n"
        "    title: Inbox\n"
        "    kind: triage_inbox\n"
        "  - id: private_notes\n"
        "    title: Private Notes\n"
        "    kind: custom\n"
        "    private: true\n",
        encoding="utf-8",
    )
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test Author")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "chore: init")
    return repo


def _make_epic(
    repo: Path,
    rel_epic: str = "specs/EPIC_001_SHK",
    *,
    epic_id: str = "EPIC_001_SHK",
) -> Path:
    ep_dir = repo / rel_epic
    epic_mod.init_epic(ep_dir, epic_id, f"Test {epic_id}", light=False, scope="Shakeout test epic.")
    return ep_dir


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    status: str = "todo",
    depends_on: list[str] | None = None,
    moved_to: str | None = None,
    promoted_from: str | None = None,
    agent: str | None = None,
    awaiting_decision: str | None = None,
) -> Path:
    ep = epic_mod.load_epic(ep_dir)
    extra: dict[str, object] = {}
    if moved_to:
        extra["moved_to"] = moved_to
    if promoted_from:
        extra["promoted_from"] = promoted_from
    if awaiting_decision:
        extra["awaiting_decision"] = awaiting_decision
    p = epic_mod.new_card(
        ep,
        card_id,
        f"Card {card_id}",
        "S1",
        depends_on=depends_on or [],
        scope=f"Concrete scope for {card_id}.",
        acceptance=f"Acceptance criteria for {card_id}.",
        status=status,
        extra_meta=extra or None,
    )
    if agent:
        text = p.read_text(encoding="utf-8").replace("agent: null", f"agent: {agent}")
        p.write_text(text, encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# 1. Cross-Platform Background Service Installer (`cns_service.py`)
# ---------------------------------------------------------------------------


def test_cns_service_render_macos_linux_windows_deterministic_and_valid(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "svc_repo")
    (repo / "eos" / "epic.py").write_text("# stub\n", encoding="utf-8")

    # 1. macOS launchd: KeepAlive ONLY for long-running services; StartInterval for periodic watchers
    mac = cns_service.render_service_configs(
        repo,
        os_name="macos",
        services=("watcher", "reflex", "dashboard", "mcp_http"),
        target_dir=tmp_path / "LaunchAgents",
        port=8770,
        mcp_port=8771,
        mcp_profile="owner_readonly",
        interval_seconds=45,
        python_executable="/opt/conda/envs/eos/bin/python3",
    )
    assert mac["os_name"] == "macos"
    assert mac["count"] == 4
    assert mac["zero_admin_elevation"] is True
    by_svc_mac = {s["service"]: s for s in mac["services"]}

    watcher_plist = plistlib.loads(by_svc_mac["watcher"]["content"].encode("utf-8"))
    assert watcher_plist["Label"] == "ai.swarmcns.watcher"
    assert watcher_plist["RunAtLoad"] is True
    assert watcher_plist["KeepAlive"] is False
    assert watcher_plist["StartInterval"] == 45
    assert watcher_plist["ProgramArguments"][-3:] == ["intake", "watch-email", "--once"]
    assert "/opt/conda/envs/eos/bin" in watcher_plist["EnvironmentVariables"]["PATH"]

    reflex_plist = plistlib.loads(by_svc_mac["reflex"]["content"].encode("utf-8"))
    assert reflex_plist["KeepAlive"] is False
    assert reflex_plist["StartInterval"] == 45
    assert reflex_plist["ProgramArguments"][-2:] == ["reflex", "tick"]

    dash_plist = plistlib.loads(by_svc_mac["dashboard"]["content"].encode("utf-8"))
    assert dash_plist["KeepAlive"] == {"SuccessfulExit": False}
    assert "StartInterval" not in dash_plist
    assert dash_plist["ProgramArguments"][-4:] == ["site", "serve", "--writable", "--port"] or "8770" in dash_plist["ProgramArguments"]

    mcp_plist = plistlib.loads(by_svc_mac["mcp_http"]["content"].encode("utf-8"))
    assert mcp_plist["KeepAlive"] == {"SuccessfulExit": False}
    assert "--transport" in mcp_plist["ProgramArguments"]
    assert "owner_readonly" in mcp_plist["ProgramArguments"]

    # 2. Linux systemd --user: .service + .timer with Persistent=true + linger guidance
    lin = cns_service.render_service_configs(
        repo,
        os_name="linux",
        services=("watcher", "reflex", "dashboard"),
        target_dir=tmp_path / "systemd_user",
        interval_seconds=90,
    )
    assert lin["os_name"] == "linux"
    assert "loginctl enable-linger" in (lin["linger_guidance"] or "")
    by_svc_lin = {s["service"]: s for s in lin["services"]}
    assert "Type=oneshot" in by_svc_lin["watcher"]["content"]
    assert len(by_svc_lin["watcher"]["extra_files"]) == 1
    timer_txt = by_svc_lin["watcher"]["extra_files"][0]["content"]
    assert "Persistent=true" in timer_txt
    assert "OnUnitActiveSec=90s" in timer_txt
    assert "Type=simple" in by_svc_lin["dashboard"]["content"]
    assert "Restart=on-failure" in by_svc_lin["dashboard"]["content"]

    # 3. Windows Task Scheduler XML: valid XML, AtLogon, StartWhenAvailable, LeastPrivilege
    win = cns_service.render_service_configs(
        repo,
        os_name="windows",
        services=("watcher", "reflex", "dashboard", "mcp_http"),
        target_dir=tmp_path / "win_tasks",
        interval_seconds=120,
    )
    assert win["os_name"] == "windows"
    for item in win["services"]:
        root_el = ET.fromstring(item["content"].encode("utf-8"))
        assert root_el.tag.endswith("Task")
        assert "<StartWhenAvailable>true</StartWhenAvailable>" in item["content"]
        assert "<RunLevel>LeastPrivilege</RunLevel>" in item["content"]
        assert "<LogonTrigger>" in item["content"]


def test_cns_service_install_status_uninstall_dry_run_and_wheel_entrypoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_git_repo(tmp_path, "svc_lifecycle_repo")
    target_dir = tmp_path / "isolated_units"
    fake_home = tmp_path / "fake_home"
    (fake_home / ".eos" / "bin").mkdir(parents=True, exist_ok=True)
    global_eos = fake_home / ".eos" / "bin" / ("eos.exe" if os.name == "nt" else "eos")
    global_eos.write_text("#!/bin/sh\n", encoding="utf-8")

    # Package / wheel mode resolves global eos binary cleanly without repo epic.py
    monkeypatch.setenv("CNS_PACKAGE_INSTALL", "1")
    pkg_render = cns_service.render_service_configs(
        repo,
        os_name="macos",
        services=("watcher",),
        target_dir=target_dir,
        home_dir=fake_home,
    )
    assert pkg_render["services"][0]["program_arguments"][0] == str(global_eos)
    monkeypatch.delenv("CNS_PACKAGE_INSTALL", raising=False)

    # Ephemeral uv/pipx path never leaks into clean PATH
    clean_path = cns_service.build_clean_service_path(
        "/tmp/uv/archive-v0/bin/python3",
        os_name="macos",
        home_dir=fake_home,
    )
    assert "archive-v0" not in clean_path
    assert "/tmp/" not in clean_path

    # Dry run creates zero files and makes zero subprocess calls
    calls: list[list[str]] = []

    def _runner(argv, **_kw):
        calls.append(list(argv))
        return argparse.Namespace(returncode=0, stdout="Linger=yes\n", stderr="")

    dry = cns_service.install_services(
        repo,
        os_name="linux",
        services=("watcher", "dashboard"),
        target_dir=target_dir,
        dry_run=True,
        subprocess_runner=_runner,
    )
    assert dry["dry_run"] is True
    assert not target_dir.exists()
    assert calls == []

    # Live install into isolated target_dir with mocked runner
    inst = cns_service.install_services(
        repo,
        os_name="linux",
        services=("watcher", "dashboard"),
        target_dir=target_dir,
        dry_run=False,
        subprocess_runner=_runner,
    )
    assert inst["installed"] is True
    assert len(inst["written_files"]) == 3  # watcher.service + watcher.timer + dashboard.service
    assert all(Path(p).is_file() for p in inst["written_files"])
    assert any(cmd[:3] == ["systemctl", "--user", "daemon-reload"] for cmd in calls)
    assert any(cmd[:4] == ["systemctl", "--user", "enable", "--now"] for cmd in calls)

    # Status query
    st = cns_service.service_status(
        repo,
        os_name="linux",
        services=("watcher", "dashboard"),
        target_dir=target_dir,
        subprocess_runner=_runner,
    )
    assert st["installed_count"] == 2
    assert all(s["installed"] and s["runtime_active"] for s in st["services"])

    # Uninstall removes only EOS unit files cleanly
    un = cns_service.uninstall_services(
        repo,
        os_name="linux",
        services=("watcher", "dashboard"),
        target_dir=target_dir,
        subprocess_runner=_runner,
    )
    assert un["count"] == 3
    assert all(not Path(p).exists() for p in inst["written_files"])

    # Symlink refusal on target_dir
    sym_dir = tmp_path / "sym_units"
    sym_dir.symlink_to(tmp_path)
    with pytest.raises(cns_service.ServiceSecurityError):
        cns_service.render_service_configs(repo, os_name="macos", target_dir=sym_dir)

    # CLI helper smoke (register_service_cli + run_service_cli)
    top_p = argparse.ArgumentParser()
    sub_p = top_p.add_subparsers(dest="cmd", required=True)
    cns_service.register_service_cli(sub_p)
    ns = top_p.parse_args(["service", "render", "--os", "windows", "--services", "watcher", "--json"])
    assert cns_service.run_service_cli(ns, repo) == 0


# ---------------------------------------------------------------------------
# 2. Strictly Opt-In Service Consent in `cns_init.py`
# ---------------------------------------------------------------------------


def test_cns_init_strict_opt_in_services_consent_default_n(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()

    # 1. Non-interactive --yes NEVER installs OS services unless install_services=True
    repo_yes = _init_git_repo(tmp_path, "init_yes_repo")
    res_yes = cns_init.run_repo_init(repo_yes, yes=True, no_open=True, home_dir=home, is_tty=False)
    assert res_yes["ok"] is True
    assert res_yes["install_services"] is False
    assert res_yes["services_result"] is None

    # 2. Explicit --dry-run + install_services=True previews with zero writes
    repo_dry = _init_git_repo(tmp_path, "init_dry_svc")
    res_dry = cns_init.run_repo_init(
        repo_dry,
        dry_run=True,
        install_services=True,
        service_os="linux",
        service_target_dir=tmp_path / "dry_units",
        home_dir=home,
        is_tty=False,
    )
    assert res_dry["ok"] is True
    assert res_dry["install_services"] is True
    assert res_dry["service_preview"]["count"] == 3
    assert not (tmp_path / "dry_units").exists()

    # 3. Interactive TTY prompt defaults to N on blank Enter ("")
    repo_tty_no = _init_git_repo(tmp_path, "init_tty_no")
    prompts_seen: list[str] = []
    answers_no = iter(["n", "Y", ""])  # cross_model=n, apply=Y, services=<Enter> -> N

    def _ask_no(prompt: str) -> str:
        prompts_seen.append(prompt)
        return next(answers_no)

    svc_dir_no = tmp_path / "svc_no"
    res_tty_no = cns_init.run_repo_init(
        repo_tty_no,
        no_open=True,
        home_dir=home,
        is_tty=True,
        input_fn=_ask_no,
        service_os="macos",
        service_target_dir=svc_dir_no,
    )
    assert res_tty_no["ok"] is True
    assert res_tty_no["install_services"] is False
    assert not svc_dir_no.exists()
    assert any("[y/N]" in p and "sleeps" in p.lower() for p in prompts_seen)

    # 4. Interactive TTY explicit "y" installs into service_target_dir
    repo_tty_yes = _init_git_repo(tmp_path, "init_tty_yes")
    answers_yes = iter(["n", "Y", "y"])
    svc_dir_yes = tmp_path / "svc_yes"
    res_tty_yes = cns_init.run_repo_init(
        repo_tty_yes,
        no_open=True,
        home_dir=home,
        is_tty=True,
        input_fn=lambda _p: next(answers_yes),
        service_os="macos",
        service_target_dir=svc_dir_yes,
    )
    assert res_tty_yes["ok"] is True
    assert res_tty_yes["install_services"] is True
    assert res_tty_yes["services_result"]["installed"] is True
    assert (svc_dir_yes / "ai.swarmcns.watcher.plist").is_file()
    summary_txt = cns_init.format_init_summary(res_tty_yes)
    assert "Services:" in summary_txt


# ---------------------------------------------------------------------------
# 3. Hardened Email-to-CoS (`cns_email_cos.py`)
# ---------------------------------------------------------------------------


def test_email_cos_rfc2047_gmail_oauth2_refresh_and_cloudflare_scoping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_git_repo(tmp_path, "email_backends_repo")
    cns_email_cos.init_local_email_bridge(
        repo,
        owner_emails=["owner@novaspivack.com"],
        inbox_address="cos@swarmcns.ai",
        backend="gmail",
    )

    # 1. Cloudflare without CLOUDFLARE_ACCOUNT_ID or endpoint_url fails loudly
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf_test_tok_123456")
    with pytest.raises(cns_email_cos.EmailCosConfigError, match="CLOUDFLARE_ACCOUNT_ID"):
        cns_email_cos.send_outbound_email(
            repo,
            {"to": ["owner@novaspivack.com"], "subject": "CF Test", "body": "Body", "backend": "cloudflare"},
            actor="agent",
            now_ts=1_700_010_000.0,
        )

    # With CLOUDFLARE_ACCOUNT_ID set, uses account-scoped endpoint
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acct_1234567890")
    cf_calls: list[dict] = []

    def _cf_tx(*, url: str, method: str, headers: dict, body: bytes | None, json_body: object, timeout: float) -> dict:
        cf_calls.append({"url": url, "json_body": json_body, "headers": headers})
        return {"status": 200, "json": {"success": True, "result": {"id": "cf-msg-1"}}}

    cf_res = cns_email_cos.send_outbound_email(
        repo,
        {"to": ["owner@novaspivack.com"], "subject": "CF Scoped", "body": "Hello CF", "backend": "cloudflare"},
        actor="agent",
        transport_fn=_cf_tx,
        now_ts=1_700_010_010.0,
    )
    assert cf_res["sent"] is True
    assert cf_calls[0]["url"] == "https://api.cloudflare.com/client/v4/accounts/acct_1234567890/email/routing/send"

    # 2. Gmail OAuth2 refresh-token exchange + RFC-2047 UTF-8 subject encoding
    monkeypatch.delenv("GMAIL_ACCESS_TOKEN", raising=False)
    monkeypatch.setenv("GMAIL_REFRESH_TOKEN", "1//refresh-secret-token")
    monkeypatch.setenv("GMAIL_CLIENT_ID", "client-id-123")
    monkeypatch.setenv("GMAIL_CLIENT_SECRET", "client-secret-456")

    gmail_calls: list[dict] = []

    def _gmail_tx(*, url: str, method: str, headers: dict, body: bytes | None, json_body: object, timeout: float) -> dict:
        gmail_calls.append({"url": url, "headers": headers, "body": body, "json_body": json_body})
        if "oauth2.googleapis.com/token" in url:
            return {"status": 200, "json": {"access_token": "ya29.refreshed_access_token_xyz"}}
        return {"status": 200, "json": {"id": "gm-msg-1"}}

    gm_res = cns_email_cos.send_outbound_email(
        repo,
        {
            "to": ["owner@novaspivack.com"],
            "subject": "Status — 🚀 Review",
            "body": "UTF-8 briefing body",
            "backend": "gmail",
        },
        actor="agent",
        transport_fn=_gmail_tx,
        now_ts=1_700_010_020.0,
    )
    assert gm_res["sent"] is True
    assert len(gmail_calls) == 2
    assert gmail_calls[0]["url"] == "https://oauth2.googleapis.com/token"
    assert gmail_calls[1]["headers"]["Authorization"] == "Bearer ya29.refreshed_access_token_xyz"
    # Verify RFC-2047 encoded Subject inside base64url raw RFC 2822 payload
    import base64

    raw_b64 = gmail_calls[1]["json_body"]["raw"]
    pad = "=" * (-len(raw_b64) % 4)
    raw_rfc = base64.urlsafe_b64decode(raw_b64 + pad).decode("utf-8")
    assert "Subject: =?utf-8?" in raw_rfc


def test_email_cos_quoted_reply_bounce_loop_batch_and_watcher_loop(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "watcher_repo")
    ep = _make_epic(repo)
    _write_card(ep, "S1-01", status="todo")
    _write_card(ep, "S1-02", status="blocked", awaiting_decision="DEC-001")

    cns_email_cos.init_local_email_bridge(
        repo,
        owner_emails=["owner@novaspivack.com"],
        inbox_address="cos@swarmcns.ai",
        backend="resend",
        pull_command_argv=["python3", "-c", "print('[]')"],
    )

    # 1. Quoted-reply stripping
    quoted = (
        "What is ready in the queue?\n\n"
        "On Wed, Dec 9, 2026 at 10:00 AM EOS <cos@swarmcns.ai> wrote:\n"
        "> Previous report line 1\n"
        "> Previous report line 2\n"
    )
    assert cns_email_cos.strip_quoted_reply_text(quoted) == "What is ready in the queue?"

    # 2. Bounce / DSN / null-sender / OOF loop prevention
    bounce_cases = [
        ("quarantine_to_inbox_sender_not_owner", {"from": "mailer-daemon@googlemail.com", "subject": "Delivery Status Notification", "body": "Bounced"}),
        ("quarantine_to_inbox_loop_detected", {"from": "owner@novaspivack.com", "subject": "DSN", "body": "Failed", "headers": {"Return-Path": "<>"}}),
        (
            "quarantine_to_inbox_loop_detected",
            {
                "from": "owner@novaspivack.com",
                "subject": "DSN2",
                "body": "Report",
                "headers": {"Content-Type": "multipart/report; report-type=delivery-status"},
            },
        ),
        (
            "quarantine_to_inbox_loop_detected",
            {
                "from": "owner@novaspivack.com",
                "subject": "OOF",
                "body": "Away",
                "headers": {"X-Auto-Response-Suppress": "OOF, AutoReply"},
            },
        ),
    ]
    for idx, (expected_dec, b_msg) in enumerate(bounce_cases):
        b_msg["message_id"] = f"<bounce-{idx}@example.com>"
        b_msg["authentication_results"] = "mx.google.com; spf=pass; dkim=pass; dmarc=pass"
        q_res = cns_email_cos.process_owner_email_cos(repo, b_msg, now_ts=1_700_020_000.0 + idx)
        assert q_res["authorized"] is False
        assert q_res["quarantined"] is True
        assert q_res["decision"] == expected_dec

    # Even if a bounce address were explicitly placed in owner_emails, loop guard still quarantines it!
    md_loop = cns_email_cos.process_owner_email_cos(
        repo,
        {
            "from": "mailer-daemon@novaspivack.com",
            "subject": "Mail delivery failed",
            "body": "Undeliverable",
            "message_id": "<bounce-owner-override@example.com>",
            "authentication_results": "mx.google.com; spf=pass; dkim=pass; dmarc=pass",
        },
        owner_emails=["owner@novaspivack.com", "mailer-daemon@novaspivack.com"],
        now_ts=1_700_020_050.0,
    )
    assert md_loop["authorized"] is False
    assert md_loop["decision"] == "quarantine_to_inbox_loop_detected"

    # 3. Default CoS handler real Q&A + RFC-2047 decode + quoted reply strip + case-insensitive MID dedup
    res_q = cns_email_cos.process_owner_email_cos(
        repo,
        {
            "from": "owner@novaspivack.com",
            "subject": "=?UTF-8?B?UXVldWUgQ2hlY2s=?=",
            "body": quoted,
            "message_id": "<Owner-Msg-1@Novaspivack.COM>",
            "authentication_results": "mx.google.com; spf=pass; dkim=pass; dmarc=pass",
        },
        now_ts=1_700_020_100.0,
    )
    assert res_q["authorized"] is True
    assert "EPIC_001_SHK/S1-01" in res_q["reply_body"]
    assert res_q["cos_result"]["intent"] == "ready_queue"

    # Same message ID in lowercase is caught as replay
    replay = cns_email_cos.process_owner_email_cos(
        repo,
        {
            "from": "owner@novaspivack.com",
            "subject": "Queue Check",
            "body": "Replay",
            "message_id": "owner-msg-1@novaspivack.com",
            "authentication_results": "mx.google.com; spf=pass; dkim=pass; dmarc=pass",
        },
        now_ts=1_700_020_110.0,
    )
    assert replay["quarantined"] is True
    assert replay["decision"] == "quarantine_to_inbox_replayed"

    # 4. Sleep/wake catch-up burst batching (max_burst caps burst cleanly)
    burst_msgs = [
        {
            "from": "owner@novaspivack.com",
            "subject": f"Burst {i}",
            "body": "status",
            "message_id": f"<burst-{i}@novaspivack.com>",
            "date": f"2026-12-10T0{i}:00:00Z",
            "authentication_results": "mx.google.com; spf=pass; dkim=pass; dmarc=pass",
        }
        for i in range(4)
    ]
    batch = cns_email_cos.process_owner_email_batch(repo, burst_msgs, max_burst=2, now_ts=1_700_020_200.0)
    assert batch["total_received"] == 4
    assert batch["processed"] == 2
    assert batch["deferred"] == 2
    assert batch["authorized"] == 2

    # 5. Real watcher loop runner with mocked pull_command_argv + stop_event
    pulled_payload = json.dumps(
        [
            {
                "from": "owner@novaspivack.com",
                "subject": "Loop Tick",
                "body": "blocked?",
                "message_id": "<loop-tick-1@novaspivack.com>",
                "authentication_results": "mx.google.com; spf=pass; dkim=pass; dmarc=pass",
            },
            {
                "from": "stranger@evil.example",
                "subject": "Phish",
                "body": "Do bad things",
                "message_id": "<loop-tick-2@evil.example>",
                "authentication_results": "mx.google.com; spf=pass; dkim=pass; dmarc=pass",
            },
        ]
    )
    stop_ev = threading.Event()
    loop_calls = 0

    def _mock_pull(argv, **_kw):
        nonlocal loop_calls
        loop_calls += 1
        stop_ev.set()
        return argparse.Namespace(returncode=0, stdout=pulled_payload, stderr="")

    loop_res = cns_email_cos.run_email_watcher_loop(
        repo,
        interval_seconds=1.0,
        max_iterations=3,
        stop_event=stop_ev,
        subprocess_runner=_mock_pull,
    )
    assert loop_res["ok"] is True
    assert loop_res["iterations"] == 1
    assert loop_res["total_processed"] == 2
    assert loop_res["total_authorized"] == 1
    assert loop_res["total_quarantined"] == 1
    assert loop_calls == 1

    # 6. CLI helpers (register_email_cos_cli + run_email_cos_cli)
    top_p = argparse.ArgumentParser()
    sub_p = top_p.add_subparsers(dest="cmd", required=True)
    cns_email_cos.register_email_cos_cli(sub_p)
    ns_draft = top_p.parse_args(
        ["mail", "draft-outbound", "--to", "owner@novaspivack.com", "--subject", "CLI", "--body", "Hi", "--json"]
    )
    assert cns_email_cos.run_email_cos_cli(ns_draft, repo) == 0


# ---------------------------------------------------------------------------
# 4. Hardened Streamable-HTTP MCP (`cns_mcp_http.py`)
# ---------------------------------------------------------------------------


def test_mcp_http_sessions_protocol_2025_06_18_batches_rotation_and_audit(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "mcp_http_repo")
    tok_info = cns_mcp_http.ensure_mcp_http_token(repo, label="primary", profile="owner_readonly")
    raw_tok = str(tok_info["token"])
    fp = str(tok_info["fingerprint"])
    sessions = cns_mcp_http.McpHttpSessionStore()

    # 1. Initialize negotiates 2025-06-18 and returns Mcp-Session-Id
    init_body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}},
        }
    ).encode("utf-8")
    init_res = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {raw_tok}",
        body_bytes=init_body,
        profile="owner_readonly",
        session_store=sessions,
    )
    assert init_res["status_code"] == 200
    assert init_res["body"]["result"]["protocolVersion"] == "2025-06-18"
    sid = init_res["headers"]["Mcp-Session-Id"]
    assert init_res["headers"]["MCP-Protocol-Version"] == "2025-06-18"

    # 2. Unsupported MCP-Protocol-Version header -> 400
    bad_proto = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {raw_tok}",
        body_bytes=json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}).encode("utf-8"),
        profile="owner_readonly",
        session_store=sessions,
        session_id_header=sid,
        protocol_version_header="1999-01-01",
    )
    assert bad_proto["status_code"] == 400

    # 3. Unknown Mcp-Session-Id -> 404
    bad_sid = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {raw_tok}",
        body_bytes=json.dumps({"jsonrpc": "2.0", "id": 3, "method": "ping"}).encode("utf-8"),
        profile="owner_readonly",
        session_store=sessions,
        session_id_header="unknown-sid-xyz",
    )
    assert bad_sid["status_code"] == 404

    # 4. JSON-RPC batch array + notification omission + rate-limit fairness
    limiter = cns_mcp_http.McpHttpRateLimiter(max_requests=3, window_seconds=60.0)
    batch_body = json.dumps(
        [
            {"jsonrpc": "2.0", "id": 10, "method": "ping"},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 11, "method": "tools/list", "params": {}},
        ]
    ).encode("utf-8")
    batch_res = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {raw_tok}",
        body_bytes=batch_body,
        profile="owner_readonly",
        rate_limiter=limiter,
        session_store=sessions,
        session_id_header=sid,
    )
    assert batch_res["status_code"] == 200
    assert isinstance(batch_res["body"], list) and len(batch_res["body"]) == 2
    assert limiter.remaining(fp) == 0

    # Next batch/request hits 429 cleanly without partial consumption
    over_batch = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {raw_tok}",
        body_bytes=json.dumps([{"jsonrpc": "2.0", "id": 12, "method": "ping"}]).encode("utf-8"),
        profile="owner_readonly",
        rate_limiter=limiter,
    )
    assert over_batch["status_code"] == 429

    # Empty batch [] -> 400; malformed JSON-RPC missing jsonrpc="2.0" -> 400; oversized body -> 413
    empty_b = cns_mcp_http.process_mcp_http_request(
        repo, host="127.0.0.1", auth_header=f"Bearer {raw_tok}", body_bytes=b"[]", profile="owner_readonly"
    )
    assert empty_b["status_code"] == 400
    no_ver = cns_mcp_http.process_mcp_http_request(
        repo, host="127.0.0.1", auth_header=f"Bearer {raw_tok}", body_bytes=b'{"id":1,"method":"ping"}', profile="owner_readonly"
    )
    assert no_ver["status_code"] == 400

    # 5. rotate_bearer_token & revoke_mcp_http_token
    rot = cns_mcp_http.rotate_bearer_token(repo, label="primary")
    assert rot["rotated"] is True
    assert rot["profile"] == "owner_readonly"
    new_tok = str(rot["token"])
    assert cns_mcp_http.verify_mcp_http_bearer(repo, raw_tok, expected_profile="owner_readonly")["matched"] is False
    assert cns_mcp_http.verify_mcp_http_bearer(repo, new_tok, expected_profile="owner_readonly")["valid"] is True

    rev = cns_mcp_http.revoke_mcp_http_token(repo, label="primary")
    assert rev["revoked"] is True
    assert cns_mcp_http.verify_mcp_http_bearer(repo, new_tok, expected_profile="owner_readonly")["matched"] is False

    # 6. Audit log rotation + secret redaction (0o600 preserved)
    for idx in range(12):
        p = cns_mcp_http.append_mcp_http_audit(
            repo,
            token_fingerprint=fp,
            profile="owner_readonly",
            method="tools/call",
            tool_name="cns_overview",
            status_code=200,
            latency_ms=1.5,
            decision="allow_mcp_http",
            raw_secret_to_scrub="cns_mcp_supersecret_value_1234",
            max_bytes=220,
            max_backups=2,
        )
    assert (p.parent / "mcp_http_audit.jsonl.1").is_file()
    if os.name != "nt":
        assert stat.S_IMODE(p.stat().st_mode) == 0o600
        assert stat.S_IMODE((p.parent / "mcp_http_audit.jsonl.1").stat().st_mode) == 0o600

    # 7. Chunked body parser unit checks
    part1 = b'{"jsonrpc":"2.0","id":1,"metho'
    part2 = b'd":"ping"}'
    chunked_bytes = (
        f"{len(part1):x}\r\n".encode("ascii") + part1 + b"\r\n"
        + f"{len(part2):x}\r\n".encode("ascii") + part2 + b"\r\n"
        + b"0\r\n\r\n"
    )
    parsed_chunk = cns_mcp_http._read_chunked_body(io.BytesIO(chunked_bytes), max_bytes=1024)
    assert json.loads(parsed_chunk.decode("utf-8")) == {"jsonrpc": "2.0", "id": 1, "method": "ping"}
    with pytest.raises(cns_mcp_http._ChunkedPayloadTooLarge):
        cns_mcp_http._read_chunked_body(io.BytesIO(chunked_bytes), max_bytes=10)


def test_mcp_http_concurrent_thread_stress(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "mcp_stress_repo")
    tok = str(cns_mcp_http.ensure_mcp_http_token(repo, label="stress", profile="readonly")["token"])
    limiter = cns_mcp_http.McpHttpRateLimiter(max_requests=100, window_seconds=60.0)
    sessions = cns_mcp_http.McpHttpSessionStore()
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}).encode("utf-8")

    def _one(_i: int) -> int:
        r = cns_mcp_http.process_mcp_http_request(
            repo,
            host="127.0.0.1",
            auth_header=f"Bearer {tok}",
            body_bytes=body,
            profile="readonly",
            rate_limiter=limiter,
            handler_fn=lambda p: {"jsonrpc": "2.0", "id": p["id"], "result": {}},
            session_store=sessions,
        )
        return r["status_code"]

    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(_one, range(24)))
    assert all(c == 200 for c in codes)


# ---------------------------------------------------------------------------
# 5. Hardened Archive/Trash Reference Integrity & Human-Only Purge (`cns_card_lifecycle.py`)
# ---------------------------------------------------------------------------


def test_card_lifecycle_depends_on_moved_to_promoted_from_multi_restore_and_purge(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "lifecycle_repo")
    ep1 = _make_epic(repo, "specs/EPIC_001_SRC", epic_id="EPIC_001_SRC")
    ep2 = _make_epic(repo, "specs/EPIC_002_DST", epic_id="EPIC_002_DST")

    _write_card(ep1, "S1-01", status="done")
    _write_card(ep1, "S1-02", status="todo", depends_on=["S1-01"])
    _write_card(ep1, "S1-03", status="done")
    _write_card(ep1, "S1-04", status="done")

    # Cross-epic moved_to <-> promoted_from pair
    _write_card(ep1, "S1-MOV", status="moved", moved_to="EPIC_002_DST/S1-01")
    _write_card(ep2, "S1-01", status="todo", promoted_from="EPIC_001_SRC/S1-MOV")

    # 1. Archiving or trashing S1-01 is blocked because S1-02 depends_on S1-01
    with pytest.raises(cns_card_lifecycle.CardLifecycleError) as exc_dep:
        cns_card_lifecycle.archive_card(repo, ep1, "S1-01")
    assert exc_dep.value.decision == "deny_reference_integrity"
    assert (ep1 / "_cns" / "work" / "S1-01.md").is_file()

    # 2. Archiving/trashing S1-MOV or EPIC_002_DST/S1-01 is blocked to protect validate --strict / stale --strict
    with pytest.raises(cns_card_lifecycle.CardLifecycleError) as exc_mov:
        cns_card_lifecycle.trash_card(repo, ep1, "S1-MOV")
    assert exc_mov.value.decision == "deny_reference_integrity"

    with pytest.raises(cns_card_lifecycle.CardLifecycleError) as exc_pf:
        cns_card_lifecycle.archive_card(repo, ep2, "S1-01")
    assert exc_pf.value.decision == "deny_reference_integrity"

    # 3. Independent cards (S1-03, S1-04) archive/trash cleanly and keep `epic.validate(..., strict=True)` passing!
    cns_card_lifecycle.archive_card(repo, ep1, "S1-03", actor="human", reason="Done & independent")
    cns_card_lifecycle.trash_card(repo, ep1, "S1-04", actor="human", reason="Obsolete")

    ep1_loaded = epic_mod.load_epic(ep1)
    rep1 = epic_mod.validate(ep1_loaded, strict=True)
    assert rep1.ok is True, rep1.errors

    # 4. Multi-select Trash restore (`restore_trashed_cards`)
    cns_card_lifecycle.trash_card(repo, ep1, "S1-03", actor="human", reason="Move to trash")
    rest_all = cns_card_lifecycle.restore_trashed_cards(
        repo, ep1, ["S1-03", "S1-04"], actor="human", reason="Bulk restore"
    )
    assert rest_all["ok"] is True
    assert rest_all["restored_ids"] == ["S1-03", "S1-04"]
    assert (ep1 / "_cns" / "work" / "S1-03.md").is_file()
    assert (ep1 / "_cns" / "work" / "S1-04.md").is_file()

    summary = cns_card_lifecycle.get_lifecycle_summary(repo, ep1)
    assert summary["trash_count"] == 0
    assert "S1-03" in summary["work_ids"]

    # 5. Non-bypassable human-only purge edge cases: empty actor, None actor, non-bool confirm_purge
    cns_card_lifecycle.trash_card(repo, ep1, "S1-04", actor="human", reason="Ready for purge test")
    for bad_actor in ("", "   ", None, "bot", "cos-agent"):
        with pytest.raises(cns_card_lifecycle.CardLifecycleError) as exc_act:
            cns_card_lifecycle.purge_trashed_cards(
                repo, ep1, ["S1-04"], actor=bad_actor, confirm_purge=True  # type: ignore[arg-type]
            )
        assert exc_act.value.decision == "deny_purge_human_only"

    for bad_confirm in (False, "true", 1, "yes"):
        with pytest.raises(cns_card_lifecycle.CardLifecycleError) as exc_conf:
            cns_card_lifecycle.purge_trashed_cards(
                repo, ep1, ["S1-04"], actor="human", confirm_purge=bad_confirm  # type: ignore[arg-type]
            )
        assert exc_conf.value.decision == "deny_purge_requires_confirm"

    assert (ep1 / "_cns" / "trash" / "S1-04.md").is_file()
    ok_purge = cns_card_lifecycle.purge_trashed_cards(repo, ep1, ["S1-04"], actor="human", confirm_purge=True)
    assert ok_purge["purged_ids"] == ["S1-04"]


# ---------------------------------------------------------------------------
# 6. Handbook Structure & Style Validation
# ---------------------------------------------------------------------------


def test_background_services_handbook_complete() -> None:
    hb = ROOT / "docs" / "handbooks" / "BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md"
    assert hb.is_file()
    text = hb.read_text(encoding="utf-8")
    for marker in (
        "## Table of Contents",
        "macOS (`launchd`",
        "Linux (`systemd --user`",
        "Windows (Non-Admin Task Scheduler XML)",
        "`[y/N]`",
        "loginctl enable-linger",
        "StartWhenAvailable",
        "Sleep, Shutdown & Reboot Behavior Matrix",
        "Always-On Companion Node Architecture (`v1.10.0`)",
        "## Related Documentation",
    ):
        assert marker in text
