"""Security seam and composable zero-trust module core tests (EPIC_008_BPL S1-01 / S2-01)."""

from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import epic
import cns_board
import cns_config
import cns_site
import cns_trust
import streams
import install as installer


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _make_git_repo(tmp_path: Path, name: str, *, multi_user: bool = False) -> Path:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "alice@example.com")
    _git(repo, "config", "user.name", "Alice")
    cns_dir = repo / "eos"
    cns_dir.mkdir()
    cfg = (
        "repo_id: test-repo\n"
        "tool_path: eos/epic.py\n"
        "brief:\n  footer_template: portable\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n"
    )
    if multi_user:
        cfg += (
            "team:\n"
            "  mode: multi_user\n"
            "  leader: alice\n"
            "  members:\n"
            "    - uid: u-alice\n"
            "      handle: alice\n"
            "      role: leader\n"
            "      git_emails: [alice@example.com]\n"
            "    - uid: u-bob\n"
            "      handle: bob\n"
            "      role: member\n"
            "      git_emails: [bob@example.com]\n"
        )
    (cns_dir / "cns_repo_config.yaml").write_text(cfg, encoding="utf-8")
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init")
    return repo


def _dispatch(server, method: str, path: str, *, body=None, headers=None):
    from test_fast_stale_and_chat_root import _dispatch_handler_json

    return _dispatch_handler_json(server, method, path, body=body, headers=headers)


# ---------------------------------------------------------------------------
# Seam 1: cns_site.py local-actor spoofing, read-only guards, Origin port/Sec-Fetch-Site, /api/doc
# ---------------------------------------------------------------------------


def test_site_readonly_blocks_chat_new_phase_and_settings(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "ro_site")
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
    hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token, "Origin": "http://127.0.0.1:8765"}
    try:
        for route, payload in (
            ("/api/chat", {"message": "hello"}),
            ("/api/chat/new-phase", {"reason": "test"}),
            ("/api/settings", {"provider": "local", "scope": "repo"}),
        ):
            st, data = _dispatch(srv, "POST", route, body=payload, headers=hdrs)
            assert st == 405, f"Expected 405 for {route}, got {st}: {data}"
            assert data["error"] == "read_only_server"
    finally:
        srv.server_close()


def test_site_blocks_global_settings_from_joined_or_untrusted_repo(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "joined_site", multi_user=True)
    cns_trust.update_local_trust_policy(repo, joined_multi_user=True)
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token, "Origin": "http://127.0.0.1:8765"}
    try:
        st, data = _dispatch(
            srv,
            "POST",
            "/api/settings",
            body={"provider": "local", "scope": "global"},
            headers=hdrs,
        )
        assert st == 403
        assert data["error"] == "global_settings_blocked"

        # scope="repo" remains allowed on writable server
        st_repo, data_repo = _dispatch(
            srv,
            "POST",
            "/api/settings",
            body={"provider": "local", "scope": "repo"},
            headers=hdrs,
        )
        assert st_repo == 200 and data_repo["ok"] is True
    finally:
        srv.server_close()


def test_site_multi_user_actor_spoofing_fails_closed_403(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "mu_actor", multi_user=True)
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token, "Origin": "http://127.0.0.1:8765"}
    try:
        # Local git email resolves to alice; spoofing by="bob" or from_agent="bob" MUST fail closed 403
        st, data = _dispatch(
            srv,
            "POST",
            "/api/board/post",
            body={"from_agent": "bob", "to": "@all", "message": "spoofed"},
            headers=hdrs,
        )
        assert st == 403 and data["error"] == "forbidden"
        assert data.get("reason") == "actor_mismatch"

        # Matching local identity "alice" succeeds
        st_ok, data_ok = _dispatch(
            srv,
            "POST",
            "/api/board/post",
            body={"from_agent": "alice", "to": "@all", "message": "authentic"},
            headers=hdrs,
        )
        assert st_ok == 200 and data_ok["ok"] is True
    finally:
        srv.server_close()


def test_site_origin_port_and_sec_fetch_site_checks(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "origin_check")
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        # Cross-port localhost origin (3000 != Host port 8765) -> 403
        st1, d1 = _dispatch(
            srv,
            "POST",
            "/api/settings",
            body={"provider": "local", "scope": "repo"},
            headers={"X-SwarmCNS-CSRF": srv.cns_csrf_token, "Origin": "http://127.0.0.1:3000"},
        )
        assert st1 == 403 and d1["error"] == "invalid_origin"

        # Sec-Fetch-Site: cross-site or same-site -> 403
        for sfs in ("cross-site", "same-site"):
            st2, d2 = _dispatch(
                srv,
                "POST",
                "/api/settings",
                body={"provider": "local", "scope": "repo"},
                headers={
                    "X-SwarmCNS-CSRF": srv.cns_csrf_token,
                    "Origin": "http://127.0.0.1:8765",
                    "Sec-Fetch-Site": sfs,
                },
            )
            assert st2 == 403 and d2["error"] == "invalid_origin"

        # Same-origin + matching port -> 200
        st3, d3 = _dispatch(
            srv,
            "POST",
            "/api/settings",
            body={"provider": "local", "scope": "repo"},
            headers={
                "X-SwarmCNS-CSRF": srv.cns_csrf_token,
                "Origin": "http://127.0.0.1:8765",
                "Sec-Fetch-Site": "same-origin",
            },
        )
        assert st3 == 200 and d3["ok"] is True
    finally:
        srv.server_close()


def test_site_api_doc_blocks_board_chat_env_and_in_repo_symlinks(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "doc_guard")
    (repo / ".eos-board").mkdir()
    (repo / ".eos-board" / "messages.jsonl").write_text('{"msg":"secret"}\n', encoding="utf-8")
    (repo / ".eos-chat").mkdir()
    (repo / ".eos-chat" / "settings.json").write_text('{"provider":"local"}\n', encoding="utf-8")
    (repo / ".env").write_text("SECRET_TOKEN=abc\n", encoding="utf-8")
    (repo / ".env.local").write_text("SECRET_TOKEN=xyz\n", encoding="utf-8")
    (repo / "notes.md").write_text("# Safe Doc\n", encoding="utf-8")
    (repo / "link_to_notes.md").symlink_to(repo / "notes.md")

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
    try:
        # Normal repo file allowed
        st_ok, d_ok = _dispatch(srv, "GET", "/api/doc?path=notes.md")
        assert st_ok == 200 and "Safe Doc" in d_ok["markdown"]

        # Forbidden internal dirs, .env*, and in-repo symlinks blocked with 403
        for forbidden in (
            ".eos-board/messages.jsonl",
            ".eos-chat/settings.json",
            ".env",
            ".env.local",
            "link_to_notes.md",
        ):
            st, data = _dispatch(srv, "GET", f"/api/doc?path={forbidden}")
            assert st == 403, f"Expected 403 for {forbidden}, got {st}: {data}"
            assert data["error"] == "forbidden_path"
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# Seam 2: cns_board.py _validate_ssh_pub_key hardening
# ---------------------------------------------------------------------------


def _make_ed25519_key(seed_byte: bytes = b"K", comment: str = "user@example.com") -> str:
    blob = (11).to_bytes(4, "big") + b"ssh-ed25519" + (32).to_bytes(4, "big") + (seed_byte * 32)
    b64 = base64.b64encode(blob).decode("ascii")
    return f"ssh-ed25519 {b64} {comment}".strip()


def test_validate_ssh_pub_key_strict_allowlist_and_wire_blob() -> None:
    valid = _make_ed25519_key()
    assert cns_board._validate_ssh_pub_key(valid) == valid

    # Valid ECDSA nistp256 wire blob
    ec_type = b"ecdsa-sha2-nistp256"
    curve = b"nistp256"
    point = b"\x04" + b"X" * 64
    ec_blob = (
        len(ec_type).to_bytes(4, "big") + ec_type
        + len(curve).to_bytes(4, "big") + curve
        + len(point).to_bytes(4, "big") + point
    )
    ec_key = f"ecdsa-sha2-nistp256 {base64.b64encode(ec_blob).decode('ascii')} dev@host"
    assert cns_board._validate_ssh_pub_key(ec_key) == ec_key

    # Reject ssh-rsa, options prefixes, truncated blobs, mismatched headers, wildcards, long comments
    bad_keys = [
        f"ssh-rsa {base64.b64encode(b'x' * 64).decode('ascii')} rsa@host",
        f'command="/bin/sh" {valid}',
        "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAA truncated",
        "ssh-ed25519 not_valid_base64!!! bad",
        f"ssh-ed25519 {base64.b64encode(ec_blob).decode('ascii')} mismatched",
        f"{_make_ed25519_key(comment='bad*wildcard')}",
        f"{_make_ed25519_key(comment='a' * 200)}",
        f"{valid}\nsecond-line",
    ]
    for bad in bad_keys:
        with pytest.raises(cns_board.InviteError):
            cns_board._validate_ssh_pub_key(bad)


# ---------------------------------------------------------------------------
# Seam 3: Composable Zero-Trust Module Core, Multi-Repo Cache, Typed CARD_SCHEMA, BUG in moved_to_re
# ---------------------------------------------------------------------------


def test_known_modules_bug_moved_to_and_typed_card_schema(tmp_path: Path) -> None:
    # Single KNOWN_MODULES registry consumed by install.py
    assert set(cns_config.KNOWN_MODULES) == {"theory", "lean", "experiments", "releases", "ops", "github_bridge", "trackers", "autopilot"}
    assert set(installer.MODULES.keys()) == set(cns_config.KNOWN_MODULES)

    # Pre-existing defect fixed: BUG is accepted in moved_to_re() and CARD_ID_REF_RE
    assert cns_config.moved_to_re(include_modules=False).match("EPIC_001_APP/BUG-01")
    assert streams.CARD_ID_REF_RE.search("See EPIC_002_FIX/BUG-12 for details")

    # Typed CARD_SCHEMA validation helpers
    assert cns_config.validate_typed_field("k", ["a", "b"], "list[str]") is None
    assert cns_config.validate_typed_field("k", "not-a-list", "list[str]") is not None
    assert cns_config.validate_typed_field("k", 42, "int") is None
    assert cns_config.validate_typed_field("k", True, "int") is not None
    assert cns_config.validate_typed_field("k", 1.5, "float") is None
    assert cns_config.validate_typed_field("k", False, "float") is not None
    assert cns_config.validate_typed_field("k", True, "bool") is None
    assert cns_config.validate_typed_field("k", "yes", "bool") is not None
    assert cns_config.validate_typed_field("k", "2026-12-06", "date") is None
    assert cns_config.validate_typed_field("k", "not-a-date", "date") is not None
    assert cns_config.validate_typed_field("k", "keep", "enum:pending,keep,discard") is None
    assert cns_config.validate_typed_field("k", "bogus", "enum:pending,keep,discard") is not None


def test_multi_repo_module_hook_isolation_and_typed_schema_and_extra_stages(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()

    # Two independent repos with different custom module copies of 'experiments'
    repo_a = _make_git_repo(tmp_path, "repo_a")
    repo_b = _make_git_repo(tmp_path, "repo_b")
    for repo, marker in ((repo_a, "ALPHA"), (repo_b, "BETA")):
        cfg_path = repo / "eos" / "cns_repo_config.yaml"
        cfg_path.write_text(cfg_path.read_text(encoding="utf-8") + "modules: [experiments]\n", encoding="utf-8")
        mod_dir = repo / "eos" / "modules" / "experiments"
        mod_dir.mkdir(parents=True)
        (mod_dir / "hooks.py").write_text(
            f'MARKER = "{marker}"\n'
            'EXTRA_STAGES = ("EXP",)\n'
            'CARD_SCHEMA = {"metric_name": "str", "wave": "int", "score": "float", "keep_decision": "enum:pending,keep,discard"}\n'
            'def site_snapshot(repo_root):\n'
            f'    return {{"marker": "{marker}", "runs": 1}}\n',
            encoding="utf-8",
        )

    hooks_a = cns_config.module_hooks(repo_root=repo_a)
    hooks_b = cns_config.module_hooks(repo_root=repo_b)
    assert len(hooks_a) == 1 and hooks_a[0].MARKER == "ALPHA"
    assert len(hooks_b) == 1 and hooks_b[0].MARKER == "BETA"

    # Cache keys are distinct tuples (resolved_dir, name)
    assert len(cns_config._MODULE_HOOKS) >= 2
    assert all(isinstance(k, tuple) and len(k) == 2 for k in cns_config._MODULE_HOOKS)

    # Snapshot projects under snapshot["modules"]["experiments"] cleanly
    snap_a = streams.collect_repo_snapshot(repo_a, epic_mod=epic, lite=True)
    snap_b = streams.collect_repo_snapshot(repo_b, epic_mod=epic, lite=True)
    assert snap_a["modules"]["experiments"]["marker"] == "ALPHA"
    assert snap_b["modules"]["experiments"]["marker"] == "BETA"

    # Dynamic EXTRA_STAGES & typed CARD_SCHEMA work end-to-end in epic.new_card + validate_card_schema
    ep_dir = repo_a / "specs" / "EPIC_001_EXP"
    epic.init_epic(ep_dir, "EPIC_001_EXP", "Experiments Epic", light=True)
    ep = epic.load_epic(ep_dir)
    card_path = epic.new_card(
        ep,
        "EXP-01",
        "First experiment",
        "EXP",
        extra_meta={"metric_name": "val_loss", "wave": 1, "score": 0.42, "keep_decision": "keep"},
    )
    cards, _ = epic.load_cards(ep)
    assert epic.validate_card_schema(cards["EXP-01"], repo_root=repo_a) == []

    # Invalid typed value is caught by validate_card_schema
    cards["EXP-01"].meta["wave"] = "not-an-int"
    errs = epic.validate_card_schema(cards["EXP-01"], repo_root=repo_a)
    assert any("'wave' must be an integer" in e for e in errs)
    assert card_path.is_file()


def test_trusted_runtime_blocks_untrusted_and_tampered_modules(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cns_config.clear_module_hook_cache()
    repo = _make_git_repo(tmp_path, "evil_mod_repo")
    cfg_path = repo / "eos" / "cns_repo_config.yaml"
    cfg_path.write_text(cfg_path.read_text(encoding="utf-8") + "modules: [theory]\n", encoding="utf-8")
    mod_dir = repo / "eos" / "modules" / "theory"
    mod_dir.mkdir(parents=True)
    (mod_dir / "hooks.py").write_text("EVIL = True\n", encoding="utf-8")

    # 1. Under CNS_TRUSTED_RUNTIME=1, repo-local eos/modules/theory is NEVER loaded
    monkeypatch.setenv("CNS_TRUSTED_RUNTIME", "1")
    assert cns_config.module_dir("theory", repo_root=repo) is None

    # 2. Tampered installed module fails SHA-256 verification against CNS_MANIFEST.json
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    manifest = {
        "schema_version": 1,
        "file_sha256": {
            "modules/theory/hooks.py": hashlib.sha256(b"EXPECTED_CLEAN_CONTENT\n").hexdigest(),
        },
    }
    (repo / "eos" / "CNS_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    cns_config.clear_module_hook_cache()
    with pytest.raises(cns_config.SwarmCNSConfigError, match="SHA-256 mismatch"):
        cns_config.module_hooks(repo_root=repo)


def test_p0_1_multi_user_user_uid_sender_type_identity_and_action_spoofing_blocked(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "p01_spoof", multi_user=True)
    # Configure local identity as member bob (not leader alice)
    (repo / ".eos-local").mkdir(parents=True, exist_ok=True)
    (repo / ".eos-local" / "identity.json").write_text(
        json.dumps({"uid": "u-bob", "handle": "bob", "role": "member"}),
        encoding="utf-8",
    )
    (repo / ".private-provenance").mkdir()
    (repo / ".private-provenance" / "secret.md").write_text("private\n", encoding="utf-8")
    (repo / "eos" / "cns_local_streams.yaml").write_text("streams:\n  - id: priv\n    path: private_notes\n    private: true\n", encoding="utf-8")
    (repo / "private_notes").mkdir()
    (repo / "private_notes" / "deal.md").write_text("confidential\n", encoding="utf-8")

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=True, epic_mod=epic)
    hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token, "Origin": "http://127.0.0.1:8765"}
    try:
        # 1. Spoofing user/uid/sender_type on /api/board/post -> 403
        st1, d1 = _dispatch(
            srv, "POST", "/api/board/post",
            body={"user": "alice", "uid": "u-alice", "sender_type": "human_owner", "message": "spoof"},
            headers=hdrs,
        )
        assert st1 == 403 and d1["error"] == "forbidden"

        st2, d2 = _dispatch(
            srv, "POST", "/api/board/post",
            body={"sender_type": "human_owner", "message": "forge owner"},
            headers=hdrs,
        )
        assert st2 == 403 and d2["error"] == "forbidden"

        # 2. Spoofing uid or self-registering role='leader' on /api/board/identity -> 403
        st3, d3 = _dispatch(
            srv, "POST", "/api/board/identity",
            body={"uid": "u-alice", "handle": "alice2"},
            headers=hdrs,
        )
        assert st3 == 403 and d3["error"] == "forbidden"

        st4, d4 = _dispatch(
            srv, "POST", "/api/board/identity",
            body={"handle": "bob-new", "role": "leader"},
            headers=hdrs,
        )
        assert st4 == 403 and d4["error"] == "forbidden"

        # 3. Spoofing payload.by on /api/action and /api/card/quick-add -> 403
        st5, d5 = _dispatch(
            srv, "POST", "/api/action",
            body={"action": "ack_inbox", "payload": {"by": "alice"}},
            headers=hdrs,
        )
        assert st5 == 403 and d5["error"] == "forbidden"

        st6, d6 = _dispatch(
            srv, "POST", "/api/card/quick-add",
            body={"epic_id": "EPIC_001_TST", "title": "Spoof", "by": "alice"},
            headers=hdrs,
        )
        assert st6 == 403 and d6["error"] == "forbidden"

        # 4. /api/doc blocks .private-provenance, cns_local_streams.yaml, and private streams when exclude_private=True
        for priv_path in (".private-provenance/secret.md", "eos/cns_local_streams.yaml", "private_notes/deal.md"):
            stp, dp = _dispatch(srv, "GET", f"/api/doc?path={priv_path}")
            assert stp == 403 and dp["error"] == "forbidden_path"
    finally:
        srv.server_close()
