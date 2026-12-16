"""Regression tests for Round-1 Cold Verifier core findings (P1-3, P1-4, P2-3, P2-5, P2-6, P1-1 dry-run & AST ratchets)."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
MODULES_RELEASES = ROOT / "modules" / "releases"

for _p in (FRAMEWORK, SCRIPTS, MODULES_RELEASES):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_cns_invariants  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_doctor  # noqa: E402
import cns_factory  # noqa: E402
import cns_intake  # noqa: E402
import cns_proof  # noqa: E402
import cns_security  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402
import releases as rel_mod  # noqa: E402


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _run_py(
    repo: Path,
    *args: str,
    ok: bool = True,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("PORTABLE_EOS_CONFIG", "EXAMPLE_EOS_CONFIG", "CNS_TRUSTED_RUNTIME")
    }
    if extra_env:
        env.update(extra_env)
    res = subprocess.run([sys.executable, *args], cwd=repo, capture_output=True, text=True, env=env)
    if ok:
        assert res.returncode == 0, res.stdout + res.stderr
    return res


def _init_git_releases_repo(tmp_path: Path, name: str) -> tuple[Path, str]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text("__pycache__/\n*.py[cod]\n", encoding="utf-8")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("def version():\n    return '1.0.0'\n", encoding="utf-8")
    (repo / "src" / "other.py").write_text("def helper():\n    return 1\n", encoding="utf-8")
    installer.install(repo, modules=("releases",))
    ep_rel = "specs/EPIC_001_REL"
    _run_py(repo, "cns/epic.py", "init", "--epic", ep_rel, "--id", "EPIC_001_REL", "--title", "Release Epic")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init releases repo")
    return repo, ep_rel


def _create_verified_rel_card(
    repo: Path,
    ep_rel: str,
    card_id: str = "REL-01",
    *,
    rollback_plan: str | None = "Revert tag v1.0.0 to v0.9.0",
    writer_family: str = "claude",
    auditor_family: str = "gemini",
    agent: str = "claude-dev",
    skeptic_by: str = "gemini-verifier",
    commit: bool = True,
) -> Path:
    ep = epic_mod.load_epic(repo / ep_rel)
    extra_meta: dict[str, object] = {
        "release_tag": "v1.0.0",
        "previous_tag": "v0.9.0",
        "release_gates": ["ci_green", "formal_qa"],
        "writer_model_family": writer_family,
    }
    if rollback_plan is not None:
        extra_meta["rollback_plan"] = rollback_plan

    cpath = epic_mod.new_card(
        ep,
        card_id,
        "Release v1.0.0",
        "REL",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified release",
        extra_meta=extra_meta,
    )
    epic_mod.claim_card(ep, card_id, agent=agent)
    epic_mod.run_card_verification(ep, card_id, [sys.executable, "-c", "print('release_qa_ok')"], agent=agent)
    epic_mod.release_card(
        ep,
        card_id,
        status="done",
        agent=agent,
        note="Verified and ready for release",
        skeptic_by=skeptic_by,
        auditor_model_family=auditor_family,
    )
    if commit:
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", f"verify and commit {card_id}")
    return cpath


# ---------------------------------------------------------------------------
# 1. [P1-3] strict_head=True in check_receipt_head_freshness & rel gate-check
# ---------------------------------------------------------------------------


def test_p1_3_strict_head_catches_non_owned_code_drift_and_allows_clean_one_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cns_config.clear_module_hook_cache()
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(tmp_path / "absent_mp.yaml"))
    repo, ep_rel = _init_git_releases_repo(tmp_path, "p1_3_strict_head")

    _run_py(repo, "cns/epic.py", "rel", "init-playbook", "--profile", "high-assurance", "--write")
    _git(repo, "add", "cns/cns_repo_config.yaml")
    _git(repo, "commit", "-qm", "enable high-assurance release_playbook")

    rel_card = _create_verified_rel_card(repo, ep_rel, "REL-01", commit=True)

    # Clean 1-commit flow passes strict_head=True and run_release_gate_check.
    fresh_ok = cns_proof.check_receipt_head_freshness(
        repo, rel_card, require_cross_model=True, strict_head=True
    )
    assert fresh_ok["head_matches"] is True
    assert fresh_ok["ok"] is True

    gate_ok = rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-01")
    assert gate_ok["ready"] is True
    assert gate_ok["gate_decision"] == "allow_release"

    # An _cns/-only commit after verification still passes strict_head=True.
    ep = epic_mod.load_epic(repo / ep_rel)
    epic_mod.new_card(ep, "S1-99", "Done note", "S1", status="done", acceptance="- [x] ok")
    _git(repo, "add", f"{ep_rel}/_cns/work/S1-99.md")
    _git(repo, "commit", "-qm", "eos-only metadata commit")
    assert cns_proof.check_receipt_head_freshness(
        repo, rel_card, require_cross_model=True, strict_head=True
    )["head_matches"] is True

    # Late commit modifying a NON-owned code file (src/other.py) outside REL-01's owns_paths!
    (repo / "src" / "other.py").write_text("def helper():\n    return 999\n", encoding="utf-8")
    _git(repo, "add", "src/other.py")
    _git(repo, "commit", "-qm", "late commit outside owns_paths")

    # Default PR-scoped mode (strict_head=False) ignores non-owned file, whereas strict_head=True catches it!
    non_strict = cns_proof.check_receipt_head_freshness(
        repo, rel_card, require_cross_model=True, strict_head=False
    )
    assert non_strict["head_matches"] is True

    strict_res = cns_proof.check_receipt_head_freshness(
        repo, rel_card, require_cross_model=True, strict_head=True
    )
    assert strict_res["head_matches"] is False
    assert strict_res["ok"] is False
    assert any("non-_cns/" in r or "non-_eos/" in r for r in strict_res["reasons"])

    gate_fail = rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-01")
    assert gate_fail["ready"] is False
    assert gate_fail["gate_decision"] == "deny_post_verification_head_drift"


def test_p1_3_strict_head_catches_non_owned_file_bundled_in_receipt_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cns_config.clear_module_hook_cache()
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(tmp_path / "absent_mp.yaml"))
    repo, ep_rel = _init_git_releases_repo(tmp_path, "p1_3_bundled")
    _run_py(repo, "cns/epic.py", "rel", "init-playbook", "--profile", "standard", "--write")
    _git(repo, "add", "cns/cns_repo_config.yaml")
    _git(repo, "commit", "-qm", "enable standard playbook")

    rel_card = _create_verified_rel_card(repo, ep_rel, "REL-01", commit=False)
    # Sneak an unverified change to src/other.py into the same commit as the receipt!
    (repo / "src" / "other.py").write_text("def helper():\n    return 'unverified'\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "bundle receipt with unverified non-owned edit")

    strict_res = cns_proof.check_receipt_head_freshness(repo, rel_card, strict_head=True)
    assert strict_res["head_matches"] is False

    gate_fail = rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-01")
    assert gate_fail["ready"] is False
    assert gate_fail["gate_decision"] == "deny_post_verification_head_drift"


# ---------------------------------------------------------------------------
# 2. [P1-4] releases.py master_policy symlink/YAML propagation & profile floor
# ---------------------------------------------------------------------------


def test_p1_4_releases_propagates_symlinked_and_malformed_master_policy_and_clamps_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cns_config.clear_module_hook_cache()
    repo, ep_rel = _init_git_releases_repo(tmp_path, "p1_4_mp")

    # Configure repo with weakest minimal profile + formal_qa disabled.
    _run_py(repo, "cns/epic.py", "rel", "init-playbook", "--profile", "minimal", "--write")
    _git(repo, "add", "cns/cns_repo_config.yaml")
    _git(repo, "commit", "-qm", "set minimal release_playbook")

    # Same-model writer/auditor REL-01 card (normally passes minimal/standard).
    _create_verified_rel_card(
        repo,
        ep_rel,
        "REL-01",
        writer_family="claude",
        auditor_family="claude",
        agent="claude-dev",
        skeptic_by="claude-auditor",
    )

    # 1. Symlinked master_policy.yaml must raise SwarmCNSConfigError (never swallowed).
    outside = tmp_path / "outside_mp.yaml"
    outside.write_text("release_playbook:\n  profile: minimal\n", encoding="utf-8")
    g_home = tmp_path / "global_home_sym"
    g_home.mkdir()
    sym_mp = g_home / "master_policy.yaml"
    sym_mp.symlink_to(outside)
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(g_home))
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)

    with pytest.raises(cns_config.SwarmCNSConfigError, match="symlink"):
        rel_mod.load_release_playbook_config(repo)
    with pytest.raises(cns_config.SwarmCNSConfigError, match="symlink"):
        rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-01")

    # 2. Symlinked CNS_GLOBAL_HOME directory must raise SwarmCNSConfigError.
    real_home = tmp_path / "real_global_home"
    real_home.mkdir()
    (real_home / "master_policy.yaml").write_text("release_playbook:\n  profile: standard\n", encoding="utf-8")
    sym_dir = tmp_path / "sym_global_home"
    sym_dir.symlink_to(real_home)
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(sym_dir))

    with pytest.raises(cns_config.SwarmCNSConfigError, match="symlink"):
        rel_mod.load_release_playbook_config(repo)

    # 3. Malformed YAML in master_policy.yaml must raise SwarmCNSConfigError (never swallowed).
    bad_home = tmp_path / "bad_yaml_home"
    bad_home.mkdir()
    (bad_home / "master_policy.yaml").write_text("release_playbook: [\nbad yaml\n", encoding="utf-8")
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(bad_home))

    with pytest.raises(cns_config.SwarmCNSConfigError):
        rel_mod.load_release_playbook_config(repo)

    # 4. master_policy release_playbook.profile: high_assurance clamps profile & raises implied flags.
    ha_home = tmp_path / "ha_home"
    ha_home.mkdir()
    (ha_home / "master_policy.yaml").write_text(
        yaml.safe_dump({"release_playbook": {"profile": "high_assurance"}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(ha_home))

    pb = rel_mod.load_release_playbook_config(repo)
    assert pb["profile"] == "high_assurance"
    assert pb["formal_qa"]["enabled"] is True
    assert pb["formal_qa"]["tier"] == "high_assurance"
    assert pb["formal_qa"]["require_cross_model_verifier"] is True
    assert pb["visual_qa"]["enabled"] is True
    assert "release_playbook.profile" in pb["master_locked_fields"]

    # Same-model REL-01 now fails closed under master_policy high_assurance floor!
    gate_fail = rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-01")
    assert gate_fail["ready"] is False
    assert gate_fail["gate_decision"] == "deny_missing_cross_model_signoff"

    # Cross-model REL-02 passes under the same master_policy.
    _create_verified_rel_card(
        repo,
        ep_rel,
        "REL-02",
        writer_family="claude",
        auditor_family="gemini",
        agent="claude-dev",
        skeptic_by="gemini-verifier",
    )
    gate_pass = rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-02")
    assert gate_pass["ready"] is True
    assert gate_pass["gate_decision"] == "allow_release"


# ---------------------------------------------------------------------------
# 3. [P2-3] cns_factory.py omitted release_playbook & security.protected_paths
# ---------------------------------------------------------------------------


def _minimal_factory(**overrides: object) -> dict:
    doc: dict = {
        "schema_version": 1,
        "repo_id": "demo",
        "approval_authority": "Project Owner",
        "push_policy": "no_push",
        "inbox": {"enabled": True, "quarantine": True, "auto_dispatch": False},
        "autopilot": {"enabled": False, "profile": "basic", "max_workers": 1},
        "lifecycle_packs": [],
    }
    doc.update(overrides)
    return doc


def test_p2_3_factory_clamps_omitted_release_playbook_and_enforces_security_protected_paths(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "factory_p2_3"
    (repo / "eos").mkdir(parents=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text("repo_id: demo\n", encoding="utf-8")

    mp = {
        "release_playbook": {"profile": "high_assurance"},
        "security": {"protected_paths": ["secrets/**", "vault/*.key"]},
    }

    # 1. Omitted release_playbook AND omitted protected_paths: compiled output is monotonically clamped!
    (repo / "cns_factory.yaml").write_text(yaml.safe_dump(_minimal_factory(), sort_keys=False), encoding="utf-8")
    plan = cns_factory.plan_factory_apply(repo, master_policy=mp)
    assert plan["allowed"] is True
    compiled = plan["compiled_config"]
    assert compiled is not None
    assert compiled["release_playbook"]["profile"] == "high_assurance"
    assert compiled["release_playbook"]["formal_qa"]["enabled"] is True
    assert compiled["release_playbook"]["formal_qa"]["tier"] == "high_assurance"
    assert compiled["release_playbook"]["formal_qa"]["require_cross_model_verifier"] is True
    assert compiled["release_playbook"]["visual_qa"]["enabled"] is True
    assert "secrets/**" in compiled["security"]["protected_paths"]
    assert "vault/*.key" in compiled["security"]["protected_paths"]

    # 2. Explicitly disabling formal_qa under high_assurance master_policy is denied.
    (repo / "cns_factory.yaml").write_text(
        yaml.safe_dump(_minimal_factory(release_playbook={"formal_qa": {"enabled": False}}), sort_keys=False),
        encoding="utf-8",
    )
    denied_rp = cns_factory.plan_factory_apply(repo, master_policy=mp)
    assert denied_rp["allowed"] is False
    assert denied_rp["decision"] == "deny_exceeds_master_policy"

    # 3. Declaring security.protected_paths without master_policy patterns (even when top-level protected_paths omits or includes them) is denied!
    (repo / "cns_factory.yaml").write_text(
        yaml.safe_dump(
            _minimal_factory(security={"protected_paths": list(cns_security.DEFAULT_PROTECTED_PATHS)}),
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    denied_pp = cns_factory.plan_factory_apply(repo, master_policy=mp)
    assert denied_pp["allowed"] is False
    assert denied_pp["decision"] == "deny_exceeds_master_policy"
    assert any("security.protected_paths" in v for v in denied_pp["violations"])

    # 4. Including master_policy patterns in both declared lists passes cleanly.
    full_pp = [*cns_security.DEFAULT_PROTECTED_PATHS, "secrets/**", "vault/*.key"]
    (repo / "cns_factory.yaml").write_text(
        yaml.safe_dump(
            _minimal_factory(protected_paths=full_pp, security={"protected_paths": full_pp}),
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    ok_pp = cns_factory.plan_factory_apply(repo, master_policy=mp)
    assert ok_pp["allowed"] is True
    assert ok_pp["decision"] == "allow_factory_apply"


# ---------------------------------------------------------------------------
# 4. [P2-5] DOC-18 FileNotFoundError & OSError race handling on os.unlink
# ---------------------------------------------------------------------------


def _init_doc18_repo_with_stale_lock(tmp_path: Path, name: str) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "README.md").write_text("demo\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-qm", "init")
    lock_path = repo / ".git" / "index.lock"
    lock_path.write_text("stale\n", encoding="utf-8")
    stale_time = time.time() - 600
    os.utime(lock_path, (stale_time, stale_time))
    return repo, lock_path


def test_p2_5_doc18_handles_unlink_file_not_found_race_and_oserror_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Isolate from concurrent pytest-xdist git processes on macOS (non-Linux fails closed on any active git pid)
    monkeypatch.setattr(
        cns_doctor,
        "_probe_no_active_git_writer_doc18",
        lambda *_a, **_kw: (True, "no_active_writer"),
    )
    # 1. FileNotFoundError race between lstat_3 and os.unlink -> clean benign return, no crash!
    repo_fnf, lock_fnf = _init_doc18_repo_with_stale_lock(tmp_path, "doc18_fnf")
    real_unlink = os.unlink

    def _race_unlink(p: os.PathLike[str] | str) -> None:
        if Path(p) == lock_fnf:
            if Path(p).exists():
                real_unlink(p)
            raise FileNotFoundError(2, "No such file or directory", str(p))
        real_unlink(p)

    monkeypatch.setattr(cns_doctor.os, "unlink", _race_unlink)
    rep_fnf = cns_doctor.run_doctor(repo_fnf, include_global=False, check_epics=False, fix_stale_locks=True)
    assert rep_fnf["workspace_friction_summary"]["locks_removed"] == 0
    assert rep_fnf["workspace_friction_summary"]["locks_refused"] == 0

    # 2. OSError (e.g. PermissionError) on os.unlink -> recorded as refused DOC-18 finding, no crash!
    repo_perm, lock_perm = _init_doc18_repo_with_stale_lock(tmp_path, "doc18_perm")

    def _perm_unlink(p: os.PathLike[str] | str) -> None:
        if Path(p) == lock_perm:
            raise PermissionError(13, "Permission denied", str(p))
        real_unlink(p)

    monkeypatch.setattr(cns_doctor.os, "unlink", _perm_unlink)
    rep_perm = cns_doctor.run_doctor(repo_perm, include_global=False, check_epics=False, fix_stale_locks=True)
    assert rep_perm["workspace_friction_summary"]["locks_removed"] == 0
    assert rep_perm["workspace_friction_summary"]["locks_refused"] == 1
    doc18_findings = [f for f in rep_perm["findings"] if f.get("code") == "DOC-18"]
    assert any((f.get("details") or {}).get("gate_decision") == "deny_unlink_oserror" for f in doc18_findings)


# ---------------------------------------------------------------------------
# 5. [P2-6] watch_board(..., watch_inbox=True, wake_on_message=False)
# ---------------------------------------------------------------------------


def test_p2_6_watch_board_watch_inbox_auto_enables_wake_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "watch_inbox_repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "README.md").write_text("hi\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    installer.install(repo)

    # Empty agent still fails loudly.
    with pytest.raises(ValueError, match="agent is required"):
        cns_board.watch_board(repo, agent="", watch_inbox=True, wake_on_message=False)

    # Ensure triage_inbox exists before watching.
    cns_intake.create_intake_drop(
        repo,
        title="Baseline drop",
        body="baseline",
        source_channel="cli",
        notify_board=False,
    )

    monkeypatch.setattr(cns_board, "MIN_INBOX_POLL_INTERVAL_SECONDS", 0.02)

    def _delayed_drop() -> None:
        time.sleep(0.08)
        cns_intake.create_intake_drop(
            repo,
            title="New Drop While Watching",
            body="hello",
            source_channel="cli",
            notify_board=False,
        )

    t = threading.Thread(target=_delayed_drop, daemon=True)
    t.start()
    rc, payload = cns_board.watch_board(
        repo,
        agent="coord",
        timeout_seconds=2.0,
        poll_interval=0.02,
        wake_on_message=False,
        watch_inbox=True,
        inbox_poll_interval=0.02,
    )
    t.join(timeout=2.0)
    assert rc == cns_board.EXIT_NEW_INBOX_DROP
    assert payload["event"] == "NEW_INBOX_DROP"
    assert payload["count"] == 1

    # CLI `board watch --watch-inbox` without `--wake-on-message` enters wake mode (returns TIMEOUT, not RESUMED).
    cli_res = _run_py(
        repo,
        "cns/epic.py",
        "board",
        "watch",
        "--agent",
        "coord",
        "--watch-inbox",
        "--timeout",
        "0.05",
        "--interval",
        "0.02",
        "--json",
    )
    cli_data = json.loads(cli_res.stdout)
    assert cli_data["event"] == "TIMEOUT"


# ---------------------------------------------------------------------------
# 6. [P1-1 dry-run] _dry_run_sync_email_inbox HMAC & signed payload parity
# ---------------------------------------------------------------------------


def _sign_cf_envelope(payload_obj: dict, secret: str, ts: int, nonce: str) -> dict:
    payload_str = json.dumps(payload_obj, separators=(",", ":"))
    sig = "sha256=" + hmac.new(
        secret.encode("utf-8"),
        f"{ts}.{nonce}.{payload_str}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return {
        "payload": payload_str,
        "signature": sig,
        "timestamp": ts,
        "nonce": nonce,
    }


def test_p1_1_dry_run_sync_email_inbox_requires_hmac_and_ignores_unsigned_outer_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "dry_run_hmac"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".eos-local/\n", encoding="utf-8")
    (repo / "README.md").write_text("demo\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    installer.install(repo)

    secret = "dry-run-hmac-secret-xyz"
    monkeypatch.setenv("TEST_DRY_HMAC", secret)
    cfg_path = repo / ".eos-local" / "inbox_bridge.yaml"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "expected_recipient_alias": "nova+cns-inbox-eos@example.com",
                "sender_allowlist": ["trusted@example.com"],
                "hmac_secret_env": "TEST_DRY_HMAC",
                "max_body_bytes": 32768,
                "replay_window_seconds": 300,
            }
        ),
        encoding="utf-8",
    )
    os.chmod(cfg_path, 0o600)

    now_ts = int(time.time())
    signed_valid = {
        "source_channel": "email_cloudflare",
        "sender": "trusted@example.com",
        "recipient": "nova+cns-inbox-eos@example.com",
        "subject": "Signed Subject",
        "message_id": "<signed-1@example.com>",
        "authentication_results": "dkim=pass; dmarc=pass",
        "body": "Signed body",
    }
    signed_evil_sender = {
        "source_channel": "email_cloudflare",
        "sender": "attacker@evil.example",
        "recipient": "nova+cns-inbox-eos@example.com",
        "subject": "Evil Signed Subject",
        "message_id": "<signed-2@example.com>",
        "authentication_results": "dkim=pass; dmarc=pass",
        "body": "Evil body",
    }

    records = [
        # 0. Missing hmac_envelope on email_cloudflare when hmac_secret_env is configured -> fail closed!
        {
            "source_channel": "email_cloudflare",
            "sender": "trusted@example.com",
            "recipient": "nova+cns-inbox-eos@example.com",
            "subject": "Missing Envelope",
            "message_id": "<no-env@example.com>",
            "authentication_results": "dkim=pass; dmarc=pass",
            "body": "No envelope",
        },
        # 1. Valid hmac_envelope, but outer JSON spoofs failing auth & fake subject -> signed payload wins!
        {
            "source_channel": "email_cloudflare",
            "sender": "attacker@evil.example",
            "recipient": "wrong@example.com",
            "subject": "Unsigned Spoofed Subject",
            "message_id": "<outer-spoof@example.com>",
            "authentication_results": "dkim=fail",
            "body": "Unsigned outer body",
            "hmac_envelope": _sign_cf_envelope(signed_valid, secret, now_ts, "nonce-a"),
        },
        # 2. Valid hmac_envelope, outer JSON pretends to be trusted@example.com, signed payload is attacker -> rejected!
        {
            "source_channel": "email_cloudflare",
            "sender": "trusted@example.com",
            "recipient": "nova+cns-inbox-eos@example.com",
            "subject": "Outer Looks Allowlisted",
            "message_id": "<outer-trusted@example.com>",
            "authentication_results": "dkim=pass; dmarc=pass",
            "body": "Outer body",
            "hmac_envelope": _sign_cf_envelope(signed_evil_sender, secret, now_ts, "nonce-b"),
        },
        # 3. Tampered signature on otherwise valid record -> rejected!
        {
            "source_channel": "email_cloudflare",
            "sender": "trusted@example.com",
            "recipient": "nova+cns-inbox-eos@example.com",
            "subject": "Bad Sig",
            "message_id": "<bad-sig@example.com>",
            "authentication_results": "dkim=pass; dmarc=pass",
            "body": "Bad sig",
            "hmac_envelope": {
                "payload": json.dumps(signed_valid, separators=(",", ":")),
                "signature": "sha256=" + ("0" * 64),
                "timestamp": now_ts,
                "nonce": "nonce-c",
            },
        },
    ]

    in_json = tmp_path / "cf_dry_run.json"
    in_json.write_text(json.dumps(records), encoding="utf-8")

    res = epic_mod._dry_run_sync_email_inbox(repo, from_json=in_json, now_ts=float(now_ts))
    assert res["dry_run"] is True
    assert res["counts"] == {"total": 4, "ingested": 0, "would_ingest": 1, "rejected": 3}
    assert len(res["would_ingest"]) == 1
    assert res["would_ingest"][0]["index"] == 1
    assert res["would_ingest"][0]["sender"] == "trusted@example.com"
    assert res["would_ingest"][0]["subject"] == "Signed Subject"
    assert [r["decision"] for r in res["rejected"]] == [
        "deny_auth_failed",
        "deny_sender_not_allowlisted",
        "deny_auth_failed",
    ]
    assert res["rejected"][1]["subject"] == "Evil Signed Subject"

    # Verify CLI `--dry-run --json` end-to-end as well.
    cli = _run_py(
        repo,
        "cns/epic.py",
        "intake",
        "sync-email",
        "--from-json",
        str(in_json),
        "--dry-run",
        "--json",
    )
    cli_payload = json.loads(cli.stdout)
    assert cli_payload["counts"]["would_ingest"] == 1
    assert cli_payload["would_ingest"][0]["subject"] == "Signed Subject"

    # P2-1 Round-2 parity: unknown source_channel must normalize to email_cloudflare (requiring HMAC)
    # and whitespace-padded nonce must hash identically to stripped nonce in dedup_set.
    dedup_path = repo / ".eos-local" / "inbox_dedup.json"
    dedup_path.write_text(
        json.dumps({"ids": [f"nonce:{hashlib.sha256(b'nonce-ws').hexdigest()}"]}),
        encoding="utf-8",
    )
    parity_records = [
        {
            "source_channel": "custom_unrecognized_channel",
            "sender": "trusted@example.com",
            "recipient": "nova+cns-inbox-eos@example.com",
            "subject": "Unknown Channel Missing HMAC",
            "message_id": "<unknown-chan@example.com>",
            "authentication_results": "dkim=pass; dmarc=pass",
            "body": "Should fail closed without hmac_envelope",
        },
        {
            "source_channel": "email_cloudflare",
            "sender": "ignored@example.com",
            "recipient": "nova+cns-inbox-eos@example.com",
            "subject": "Padded Nonce Replay",
            "message_id": "<padded-nonce@example.com>",
            "authentication_results": "dkim=pass; dmarc=pass",
            "body": "Should hit nonce dedup after strip()",
            "hmac_envelope": {
                **_sign_cf_envelope(signed_valid, secret, now_ts, "nonce-ws"),
                "nonce": "  nonce-ws  ",
            },
        },
    ]
    parity_json = tmp_path / "cf_dry_run_parity.json"
    parity_json.write_text(json.dumps(parity_records), encoding="utf-8")
    parity_res = epic_mod._dry_run_sync_email_inbox(repo, from_json=parity_json, now_ts=float(now_ts))
    assert parity_res["counts"]["would_ingest"] == 0
    assert parity_res["counts"]["rejected"] == 2
    assert parity_res["rejected"][0]["decision"] == "deny_auth_failed"
    assert parity_res["rejected"][1]["decision"] == "deny_replayed"


def test_verifier_r1_ast_ratchets_pass() -> None:
    errs: list[str] = []
    check_cns_invariants.check_v180_verifier_r1_core_ratchets(errs)
    assert errs == []


def test_module_hook_import_never_writes_pycache_and_starter_epic_validates_in_both_modes(
    tmp_path: Path,
) -> None:
    """In-process module loading must not pollute consumer repos with __pycache__, and starter epic must pass both in-process and CLI validation."""
    cns_config.clear_module_hook_cache()
    repo = tmp_path / "consumer_no_pyc"
    repo.mkdir()
    installer.install(repo, modules=("releases",), with_starter=True)

    prev_dw = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = False
        hooks = cns_config.module_hooks_by_name(repo_root=repo)
        assert [name for name, _mod in hooks] == ["releases"]
    finally:
        sys.dont_write_bytecode = prev_dw

    # Zero __pycache__ / *.pyc files inside installed cns/modules/
    pyc_files = list((repo / "cns").rglob("*.pyc"))
    assert pyc_files == [], f"Unexpected bytecode files written into consumer repo: {pyc_files}"

    # Starter epic passes strict validation BOTH in-process (framework/epic.py) and via vendored CLI (cns/epic.py)
    starter_dir = repo / "specs" / "EPIC_000_CNS"
    readme_txt = (starter_dir / "_cns" / "README.md").read_text(encoding="utf-8")
    assert "cns/epic.py checkpoint" in readme_txt
    assert "framework/epic.py" not in readme_txt
    log_files = list((starter_dir / "_cns" / "LOG").glob("*.md"))
    assert log_files and all("cns/epic.py init" in lf.read_text(encoding="utf-8") for lf in log_files)
    assert all("framework/epic.py" not in lf.read_text(encoding="utf-8") for lf in log_files)
    ep = epic_mod.load_epic(starter_dir)
    rep = epic_mod.validate(ep, strict=True)
    assert rep.errors == [], f"In-process starter validation failed: {rep.errors}"
    cli_res = _run_py(repo, "cns/epic.py", "validate", "--epic", "specs/EPIC_000_CNS", "--strict", ok=False)
    assert cli_res.returncode == 0, cli_res.stdout + cli_res.stderr
