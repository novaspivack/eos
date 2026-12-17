"""Tests for EOS v1.9.0 SSRF-guarded remote transport (framework/cns_remote_transport.py)."""

from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
import urllib.error
import urllib.request

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_remote_transport as ert


def _init_git_repo(repo_root: Path) -> None:
    subprocess.run(["git", "-C", str(repo_root), "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(repo_root), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo_root), "config", "user.name", "Test User"], check=True)


def _mock_dns(monkeypatch: pytest.MonkeyPatch, ip: str = "140.82.112.6") -> None:
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET

    def _fake_getaddrinfo(host, port, *args, **kwargs):
        return [(family, socket.SOCK_STREAM, 6, "", (ip, int(port or 443)))]

    monkeypatch.setattr(ert.socket, "getaddrinfo", _fake_getaddrinfo)


class _DummyResponse:
    def __init__(
        self,
        *,
        status: int = 200,
        body: bytes = b"{}",
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status = status
        self._body = body
        self.headers = headers or {"Content-Type": "application/json"}

    def getcode(self) -> int:
        return self.status

    def read(self, n: int = -1) -> bytes:
        return self._body if n < 0 else self._body[:n]

    def __enter__(self) -> "_DummyResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False


# ---------------------------------------------------------------------------
# 1. SSRF Guard, Host Allowlist, Redirects & Token Scrubbing
# ---------------------------------------------------------------------------


def test_allowed_remote_hosts_constant() -> None:
    assert ert.ALLOWED_REMOTE_HOSTS == frozenset(
        {"api.github.com", "api.cloudflare.com", "api.resend.com"}
    )


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://api.github.com/user",
        "file:///etc/passwd",
        "ftp://api.github.com/file",
        "https://user:secret@api.github.com/user",
        "https://token@api.github.com/user",
        "https://127.0.0.1/repos",
        "https://10.0.0.1/repos",
        "https://172.16.5.4/repos",
        "https://192.168.1.10/repos",
        "https://169.254.169.254/latest/meta-data/",
        "https://[::1]/repos",
        "https://[fc00::1]/repos",
        "https://[fe80::1]/repos",
        "https://[::ffff:127.0.0.1]/repos",
        "https://[::ffff:169.254.169.254]/latest/meta-data/",
        "https://localhost/repos",
        "https://metadata.google.internal/computeMetadata/v1/",
        "https://evil.com/steal",
        "https://api.github.com.evil.com/repos",
        "https://api.github.com/repos\n",
        "https://api.github.com/repos\r\nX-Injected: 1",
        "https://api.github.com/repos with space",
        "",
    ],
)
def test_validate_outbound_url_rejects_ssrf_and_non_allowlisted(
    bad_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_dns(monkeypatch, "140.82.112.6")
    with pytest.raises(ert.RemoteTransportValidationError):
        ert.validate_outbound_url(bad_url)


@pytest.mark.parametrize(
    "private_ip",
    [
        "127.0.0.1",
        "10.1.2.3",
        "172.16.0.9",
        "192.168.0.5",
        "169.254.169.254",
        "::1",
        "fc00::1",
        "fe80::1",
        "::ffff:127.0.0.1",
    ],
)
def test_validate_outbound_url_rejects_private_dns_resolution(
    private_ip: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_dns(monkeypatch, private_ip)
    with pytest.raises(ert.RemoteTransportSSRFError):
        ert.validate_outbound_url("https://api.github.com/repos/org/repo")


def test_validate_outbound_url_allows_allowlisted_public_hosts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_dns(monkeypatch, "140.82.112.6")
    for host in ("api.github.com", "api.cloudflare.com", "api.resend.com"):
        url = f"https://{host}/v1/test"
        assert ert.validate_outbound_url(url) == url


def test_optional_smtp_host_requires_0600_and_no_symlinks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_dns(monkeypatch, "93.184.216.34")
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)
    cfg = repo / ".eos-local" / "remote_transport.yaml"
    cfg.parent.mkdir(parents=True)
    cfg.write_text("smtp_host: smtp.resend.com\n", encoding="utf-8")

    # Loose permissions (e.g. 0o644) must fail closed
    os.chmod(cfg, 0o644)
    with pytest.raises(ert.RemoteTransportConfigError, match="0o600"):
        ert.load_optional_smtp_host(repo)

    # 0o600 succeeds and extends effective allowlist
    os.chmod(cfg, 0o600)
    assert ert.load_optional_smtp_host(repo) == "smtp.resend.com"
    assert "smtp.resend.com" in ert.effective_allowed_hosts(repo)
    assert ert.validate_outbound_url("https://smtp.resend.com/health", repo_root=repo)

    # Symlinked config fails closed
    sym = repo / ".eos-local" / "remote_transport_link.yaml"
    sym.symlink_to(cfg)
    with pytest.raises(ert.RemoteTransportConfigError, match="symlink"):
        ert.load_optional_smtp_host(repo, config_path=sym)


def test_ssrf_redirect_handler_blocks_evil_and_private_redirects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_dns(monkeypatch, "140.82.112.6")
    opener = ert._build_ssrf_safe_opener()
    handler = next(h for h in opener.handlers if isinstance(h, ert._SSRFGuardedRedirectHandler))
    req = urllib.request.Request(
        "https://api.github.com/repos/org/repo",
        headers={"Authorization": "Bearer secret-tok"},
    )

    for bad_target in (
        "https://evil.com/leak",
        "http://api.github.com/downgrade",
        "https://169.254.169.254/latest/meta-data/",
        "https://127.0.0.1/admin",
    ):
        fp = io.BytesIO(b"")
        with pytest.raises(ert.RemoteTransportSSRFError):
            handler.redirect_request(req, fp, 302, "Found", {}, bad_target)
        assert fp.closed

    # Cross-allowlisted-host redirect strips Authorization header
    fp_ok = io.BytesIO(b"")
    next_req = handler.redirect_request(
        req, fp_ok, 302, "Found", {}, "https://api.cloudflare.com/client/v4/user"
    )
    assert next_req is not None
    assert "Authorization" not in next_req.headers


def test_http_request_304_not_modified_and_token_scrubbing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_dns(monkeypatch, "140.82.112.6")
    secret_tok = "ghp_SuperSecretTokenValue1234567890"
    monkeypatch.setenv("TEST_GH_TOKEN", secret_tok)

    class _Opener304:
        def open(self, req, timeout=10.0):
            assert req.get_header("If-none-match") == '"etag-1"'
            assert req.get_header("Authorization") == f"Bearer {secret_tok}"
            raise urllib.error.HTTPError(
                req.full_url,
                304,
                "Not Modified",
                {"ETag": '"etag-1"', "Last-Modified": "Wed, 09 Dec 2026 00:00:00 GMT"},
                io.BytesIO(b""),
            )

    res = ert.http_request(
        "https://api.github.com/repos/org/repo/issues",
        etag='"etag-1"',
        token_env="TEST_GH_TOKEN",
        opener=_Opener304(),
    )
    assert res["ok"] is True
    assert res["status"] == 304
    assert res["not_modified"] is True
    assert res["etag"] == '"etag-1"'
    assert res["json"] is None

    # HTTP 401 error scrubs env token from exception message & body
    class _Opener401:
        def open(self, req, timeout=10.0):
            raise urllib.error.HTTPError(
                req.full_url,
                401,
                "Unauthorized",
                {},
                io.BytesIO(f"bad token {secret_tok}".encode("utf-8")),
            )

    with pytest.raises(ert.RemoteTransportHTTPError) as exc_info:
        ert.http_request(
            "https://api.github.com/repos/org/repo/issues",
            token_env="TEST_GH_TOKEN",
            opener=_Opener401(),
        )
    assert secret_tok not in str(exc_info.value)
    assert secret_tok not in exc_info.value.body
    assert exc_info.value.status == 401


def test_http_request_success_parses_json_and_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_dns(monkeypatch, "140.82.112.6")

    class _Opener200:
        def open(self, req, timeout=10.0):
            return _DummyResponse(
                status=200,
                body=b'[{"id": 42}]',
                headers={"Content-Type": "application/json", "ETag": '"v42"'},
            )

    res = ert.http_request(
        "https://api.github.com/repos/org/repo/issues",
        opener=_Opener200(),
    )
    assert res["ok"] is True
    assert res["status"] == 200
    assert res["not_modified"] is False
    assert res["etag"] == '"v42"'
    assert res["json"] == [{"id": 42}]


# ---------------------------------------------------------------------------
# 2. Conditional Cursors (.eos-local/remote_cursors.json)
# ---------------------------------------------------------------------------


def test_remote_cursors_atomic_0600_and_symlink_rejection(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    assert ert.load_remote_cursor(repo, "gh:issues") is None

    saved = ert.save_remote_cursor(
        repo,
        "gh:issues",
        etag='"abc123"',
        last_modified="Wed, 09 Dec 2026 12:00:00 GMT",
        url="https://api.github.com/repos/org/repo/issues?token=secret",
        last_status=200,
    )
    assert saved["etag"] == '"abc123"'
    assert "secret" not in (saved["url"] or "")

    cpath = ert.remote_cursors_path(repo)
    assert stat.S_IMODE(cpath.stat().st_mode) == 0o600
    loaded = ert.load_remote_cursor(repo, "gh:issues")
    assert loaded is not None
    assert loaded["etag"] == '"abc123"'

    # Symlink refusal
    cpath.unlink()
    evil = tmp_path / "evil.json"
    evil.write_text("{}", encoding="utf-8")
    cpath.symlink_to(evil)
    with pytest.raises(ert.RemoteTransportConfigError, match="symlink"):
        ert.load_remote_cursor(repo, "gh:issues")


# ---------------------------------------------------------------------------
# 3. Physical Outbound Rate-Limit & Idempotency Fuse
# ---------------------------------------------------------------------------


def test_outbound_fuse_caps_idempotency_and_window_expiry(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    t0 = 1_800_000_000.0

    # 1. Duplicate (target_ref, body_hash) idempotency dedup
    r1 = ert.check_and_record_outbound_fuse(
        repo, kind="github_reply", target_ref="org/repo#1", body="hello world", thread_id="t-1", now_ts=t0
    )
    assert r1["allowed"] is True
    assert r1["recorded"] is True

    r_dup = ert.check_and_record_outbound_fuse(
        repo, kind="github_reply", target_ref="org/repo#1", body="hello world", thread_id="t-1", now_ts=t0 + 10
    )
    assert r_dup["allowed"] is False
    assert r_dup["code"] == "duplicate_idempotency_key"

    # 2. Per-thread daily cap (DEFAULT_MAX_REPLIES_PER_THREAD_PER_DAY = 2)
    r2 = ert.check_and_record_outbound_fuse(
        repo, kind="github_reply", target_ref="org/repo#1", body="second reply", thread_id="t-1", now_ts=t0 + 20
    )
    assert r2["allowed"] is True

    r3 = ert.check_and_record_outbound_fuse(
        repo, kind="github_reply", target_ref="org/repo#1", body="third reply", thread_id="t-1", now_ts=t0 + 30
    )
    assert r3["allowed"] is False
    assert r3["code"] == "thread_daily_cap_exceeded"

    # 24h + 1s later, thread daily cap resets
    r3_later = ert.check_and_record_outbound_fuse(
        repo,
        kind="github_reply",
        target_ref="org/repo#1",
        body="third reply",
        thread_id="t-1",
        now_ts=t0 + 86401.0,
    )
    assert r3_later["allowed"] is True

    # 3. Hourly PR cap = 3
    for i in range(3):
        pr_res = ert.check_and_record_outbound_fuse(
            repo, kind="pr", target_ref=f"org/repo:pr-{i}", body=f"pr body {i}", now_ts=t0 + i
        )
        assert pr_res["allowed"] is True
    pr_4 = ert.check_and_record_outbound_fuse(
        repo, kind="pr", target_ref="org/repo:pr-3", body="pr body 3", now_ts=t0 + 10
    )
    assert pr_4["allowed"] is False
    assert pr_4["code"] == "rate_limit_exceeded"

    # 4. Hourly Email cap = 5 (using dry_run first leaves state untouched)
    dry_email = ert.check_and_record_outbound_fuse(
        repo, kind="email", target_ref="user@example.com", body="hi", now_ts=t0, dry_run=True
    )
    assert dry_email["allowed"] is True
    assert dry_email["recorded"] is False

    for i in range(5):
        em = ert.check_and_record_outbound_fuse(
            repo, kind="email", target_ref=f"user{i}@example.com", body=f"msg {i}", now_ts=t0 + i
        )
        assert em["allowed"] is True
    em_6 = ert.check_and_record_outbound_fuse(
        repo, kind="email", target_ref="user5@example.com", body="msg 5", now_ts=t0 + 10
    )
    assert em_6["allowed"] is False
    assert em_6["code"] == "rate_limit_exceeded"

    fpath = ert.remote_fuse_path(repo)
    assert stat.S_IMODE(fpath.stat().st_mode) == 0o600


# ---------------------------------------------------------------------------
# 4. External Side-Effects Ledger
# ---------------------------------------------------------------------------


def test_external_effects_ledger_record_and_query(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()

    e1 = ert.record_external_effect(
        repo,
        card_uid="CARD-001",
        decision_ids=["DEC-10", "DEC-11"],
        kind="autopilot_draft_pr",
        target_ref="org/repo#7",
        url_or_msg_id="https://github.com/org/repo/pull/7",
        reversibility_class=ert.REVERSIBILITY_DRAFT_PR,
        metadata={"note": "token=ghp_1234567890abcdef1234567890"},
    )
    e2 = ert.record_external_effect(
        repo,
        card_uid="CARD-002",
        decision_ids=["DEC-20"],
        kind="github_reply",
        target_ref="org/repo#99",
        url_or_msg_id="comment-999",
        reversibility_class=ert.REVERSIBILITY_IRREVERSIBLE,
    )

    assert e1["reversible"] is True
    assert e2["reversible"] is False
    assert "ghp_" not in json.dumps(e1)
    assert stat.S_IMODE(ert.external_effects_ledger_path(repo).stat().st_mode) == 0o600

    by_card = ert.query_external_effects(repo, card_uids=["CARD-001"])
    assert len(by_card) == 1
    assert by_card[0]["effect_id"] == e1["effect_id"]

    by_dec = ert.query_external_effects(repo, decision_ids=["DEC-20"])
    assert len(by_dec) == 1
    assert by_dec[0]["effect_id"] == e2["effect_id"]

    either = ert.query_external_effects(
        repo, card_uids=["CARD-001"], decision_ids=["DEC-20"], match_any=True
    )
    assert len(either) == 2


# ---------------------------------------------------------------------------
# 5. Guarded Auto-PR Push, Draft PR Open & Rollback Quarantine
# ---------------------------------------------------------------------------


def _setup_repo_with_bare_remote(tmp_path: Path, branch: str = "eos/autopilot/fix-1") -> tuple[Path, Path]:
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)
    repo = tmp_path / "work"
    repo.mkdir()
    _init_git_repo(repo)
    subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", str(bare)], check=True)
    (repo / "README.md").write_text("hello\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "README.md"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)
    subprocess.run(["git", "-C", str(repo), "push", "-q", "origin", "main"], check=True)

    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", branch], check=True)
    (repo / "feature.py").write_text("def ok():\n    return 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "feature.py"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "add feature"], check=True)
    return repo, bare


def test_push_autopilot_branch_enforces_all_guards_and_pushes_cleanly(tmp_path: Path) -> None:
    repo, bare = _setup_repo_with_bare_remote(tmp_path)

    # Disabled opt-in
    with pytest.raises(ert.RemoteTransportPushError) as exc1:
        ert.push_autopilot_branch(
            repo, branch="eos/autopilot/fix-1", auto_pr_enabled=False, verify_passed=True, verifier_passed=True
        )
    assert exc1.value.code == "auto_pr_disabled"

    # no_push policy
    with pytest.raises(ert.RemoteTransportPushError) as exc2:
        ert.push_autopilot_branch(
            repo,
            branch="eos/autopilot/fix-1",
            push_policy="no_push",
            auto_pr_enabled=True,
            verify_passed=True,
            verifier_passed=True,
        )
    assert exc2.value.code == "push_policy_denied"

    # Non-autopilot branch
    with pytest.raises(ert.RemoteTransportPushError) as exc3:
        ert.push_autopilot_branch(
            repo,
            branch="main",
            push_policy="allow",
            auto_pr_enabled=True,
            verify_passed=True,
            verifier_passed=True,
        )
    assert exc3.value.code == "invalid_autopilot_branch"

    # Missing verify / verifier
    with pytest.raises(ert.RemoteTransportPushError) as exc4:
        ert.push_autopilot_branch(
            repo,
            branch="eos/autopilot/fix-1",
            push_policy="allow",
            auto_pr_enabled=True,
            verify_passed=False,
            verifier_passed=True,
        )
    assert exc4.value.code == "verify_not_passed"

    with pytest.raises(ert.RemoteTransportPushError) as exc5:
        ert.push_autopilot_branch(
            repo,
            branch="eos/autopilot/fix-1",
            push_policy="allow",
            auto_pr_enabled=True,
            verify_passed=True,
            verifier_passed=False,
        )
    assert exc5.value.code == "verifier_not_passed"

    # Dry-run succeeds
    dry = ert.push_autopilot_branch(
        repo,
        branch="eos/autopilot/fix-1",
        push_policy="allow",
        auto_pr_enabled=True,
        verify_passed=True,
        verifier_passed=True,
        dry_run=True,
    )
    assert dry["ok"] is True
    assert dry["pushed"] is False
    assert "--force" not in dry["command"]
    assert "--no-verify" not in dry["command"]

    # Real push to bare remote succeeds
    pushed = ert.push_autopilot_branch(
        repo,
        branch="eos/autopilot/fix-1",
        push_policy="allow",
        auto_pr_enabled=True,
        verify_passed=True,
        verifier_passed=True,
    )
    assert pushed["ok"] is True
    assert pushed["pushed"] is True
    ls_heads = subprocess.run(
        ["git", "--git-dir", str(bare), "show-ref", "--heads"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "refs/heads/eos/autopilot/fix-1" in ls_heads.stdout


def test_push_autopilot_branch_refuses_secrets_and_rate_limit(tmp_path: Path) -> None:
    repo, _ = _setup_repo_with_bare_remote(tmp_path, branch="eos/autopilot/leaky")
    (repo / "leaky.py").write_text('API_KEY = "sk-1234567890abcdefghijklmnop"\n', encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "leaky.py"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "leak"], check=True)

    with pytest.raises(ert.RemoteTransportPushError) as exc_sec:
        ert.push_autopilot_branch(
            repo,
            branch="eos/autopilot/leaky",
            push_policy="allow",
            auto_pr_enabled=True,
            verify_passed=True,
            verifier_passed=True,
            base_ref="main",
        )
    assert exc_sec.value.code == "secret_hygiene_failed"

    # Clean branch still blocked if PR hourly fuse already saturated
    repo2, _ = _setup_repo_with_bare_remote(tmp_path / "r2", branch="eos/autopilot/clean-2")
    t0 = 1_800_000_000.0
    for i in range(ert.DEFAULT_MAX_PRS_PER_HOUR):
        ert.check_and_record_outbound_fuse(
            repo2, kind="pr", target_ref=f"org/repo:b-{i}", body=f"pr {i}", now_ts=t0 + i
        )
    with pytest.raises(ert.RemoteTransportPushError) as exc_rl:
        ert.push_autopilot_branch(
            repo2,
            branch="eos/autopilot/clean-2",
            push_policy="allow",
            auto_pr_enabled=True,
            verify_passed=True,
            verifier_passed=True,
            now_ts=t0 + 10,
        )
    assert exc_rl.value.code == "rate_limit_exceeded"


def test_open_autopilot_pr_always_draft_and_quarantine_on_rollback(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    calls: list[dict[str, object]] = []

    def _fake_transport(**kwargs):
        calls.append(kwargs)
        if kwargs["method"] == "POST" and kwargs["url"].endswith("/pulls"):
            return {
                "status": 201,
                "json": {
                    "number": 88,
                    "html_url": "https://github.com/org/repo/pull/88",
                    "draft": True,
                },
            }
        return {"status": 200, "json": {"ok": True}}

    # Non-autopilot branch rejected
    with pytest.raises(ert.RemoteTransportValidationError):
        ert.open_autopilot_pr(
            repo,
            owner_repo="org/repo",
            branch="feature/bad",
            base_branch="main",
            title="Fix bug",
            body="Details",
            card_uid="CARD-88",
            transport_fn=_fake_transport,
        )

    pr_res = ert.open_autopilot_pr(
        repo,
        owner_repo="org/repo",
        branch="eos/autopilot/card-88",
        base_branch="main",
        title="Autopilot fix",
        body="Automated fix",
        card_uid="CARD-88",
        decision_ids=["DEC-88"],
        transport_fn=_fake_transport,
    )
    assert pr_res["draft"] is True
    assert pr_res["pr_number"] == 88
    assert calls[0]["json_body"]["draft"] is True

    effects = ert.query_external_effects(repo, decision_ids=["DEC-88"])
    assert len(effects) == 1
    assert effects[0]["reversibility_class"] == ert.REVERSIBILITY_DRAFT_PR
    assert effects[0]["reversible"] is True
    assert effects[0]["quarantined"] is False

    # Quarantine on causal rollback
    q_res = ert.quarantine_rolled_back_pr(
        repo,
        owner_repo="org/repo",
        pr_number=88,
        decision_id="DEC-88",
        reason="Policy rule overturned",
        branch="eos/autopilot/card-88",
        transport_fn=_fake_transport,
    )
    assert q_res["commented"] is True
    assert q_res["closed"] is True
    assert q_res["ledger_updated"] == 1
    assert calls[1]["method"] == "POST"
    assert calls[1]["url"].endswith("/issues/88/comments")
    assert calls[2]["method"] == "PATCH"
    assert calls[2]["url"].endswith("/pulls/88")
    assert calls[2]["json_body"] == {"state": "closed"}

    effects_after = ert.query_external_effects(repo, decision_ids=["DEC-88"])
    assert effects_after[0]["quarantined"] is True
    assert effects_after[0]["quarantined_by_decision"] == "DEC-88"


# ---------------------------------------------------------------------------
# 6. Cloudflare Setup Helpers
# ---------------------------------------------------------------------------


def test_cloudflare_setup_helpers() -> None:
    summary = ert.build_cloudflare_worker_setup_summary(
        domain="swarmcns.ai",
        repo_slug="eos",
        support_address="support@swarmcns.ai",
    )
    assert summary["ok"] is True
    assert summary["primary_alias"] == "intake+cns-inbox@swarmcns.ai"
    assert summary["repo_alias"] == "intake+cns-inbox-eos@swarmcns.ai"
    assert summary["worker_name"] == "eos-email-to-inbox-bridge"
    assert "CNS_INTAKE_HMAC_SECRET" in summary["required_secrets"]
    assert "wrangler deploy" in summary["summary_markdown"]

    def _cf_transport(**kwargs):
        assert kwargs["url"] == "https://api.cloudflare.com/client/v4/zones/abcd1234efgh5678/email/routing"
        assert kwargs["method"] == "GET"
        return {
            "status": 200,
            "json": {
                "success": True,
                "result": {"enabled": True, "status": "ready", "tag": "zone-tag"},
            },
        }

    status = ert.verify_cloudflare_email_routing_status(
        "abcd1234efgh5678",
        transport_fn=_cf_transport,
    )
    assert status["ok"] is True
    assert status["enabled"] is True
    assert status["status"] == "ready"
    assert status["tag"] == "zone-tag"


def test_push_autopilot_branch_refuses_sensitive_file_path(tmp_path: Path) -> None:
    repo, _ = _setup_repo_with_bare_remote(tmp_path, branch="eos/autopilot/env-leak")
    (repo / ".env").write_text("LOCAL_VAR=harmless_value\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", ".env"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "add env"], check=True)

    with pytest.raises(ert.RemoteTransportPushError) as exc_env:
        ert.push_autopilot_branch(
            repo,
            branch="eos/autopilot/env-leak",
            push_policy="allow",
            auto_pr_enabled=True,
            verify_passed=True,
            verifier_passed=True,
            base_ref="main",
        )
    assert exc_env.value.code == "secret_hygiene_failed"


def test_open_autopilot_pr_enforces_pr_fuse_and_quarantine_rejects_non_autopilot(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    t0 = 1_800_000_000.0
    counter = {"n": 0}

    def _fake_transport(**kwargs):
        counter["n"] += 1
        return {
            "status": 201,
            "json": {
                "number": counter["n"],
                "html_url": f"https://github.com/org/repo/pull/{counter['n']}",
                "draft": True,
            },
        }

    for i in range(ert.DEFAULT_MAX_PRS_PER_HOUR):
        res = ert.open_autopilot_pr(
            repo,
            owner_repo="org/repo",
            branch=f"eos/autopilot/item-{i}",
            base_branch="main",
            title=f"PR {i}",
            body=f"Body {i}",
            card_uid=f"CARD-{i}",
            transport_fn=_fake_transport,
            now_ts=t0 + i,
        )
        assert res["draft"] is True

    with pytest.raises(ert.RemoteTransportRateLimitError) as exc_rl:
        ert.open_autopilot_pr(
            repo,
            owner_repo="org/repo",
            branch="eos/autopilot/item-extra",
            base_branch="main",
            title="PR extra",
            body="Body extra",
            card_uid="CARD-EXTRA",
            transport_fn=_fake_transport,
            now_ts=t0 + 10,
        )
    assert exc_rl.value.code == "rate_limit_exceeded"

    with pytest.raises(ert.RemoteTransportValidationError):
        ert.quarantine_rolled_back_pr(
            repo,
            owner_repo="org/repo",
            pr_number=1,
            decision_id="DEC-1",
            reason="Rollback",
            branch="main",
            transport_fn=_fake_transport,
        )


def test_remote_transport_ssrf_opener_pins_resolved_ip_against_dns_rebind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_build_ssrf_safe_opener pins validated IPs into _PinnedSSRFHTTPSHandler across initial & redirect hops."""
    dns_calls = {"n": 0}

    def fake_getaddrinfo(host: str, port: Any, *args: Any, **kwargs: Any):
        dns_calls["n"] += 1
        if host == "api.github.com":
            # First lookup returns public IP; any unpinned second lookup would rebind to loopback
            ip = "140.82.112.6" if dns_calls["n"] == 1 else "127.0.0.1"
            return [(2, 1, 6, "", (ip, 443))]
        if host == "api.cloudflare.com":
            return [(2, 1, 6, "", ("104.16.132.229", 443))]
        return [(2, 1, 6, "", ("127.0.0.1", 443))]

    monkeypatch.setattr(ert.socket, "getaddrinfo", fake_getaddrinfo)

    cleaned, ips = ert.resolve_and_validate_outbound_url(
        "https://api.github.com/repos/org/repo",
        resolve_dns=True,
    )
    assert cleaned == "https://api.github.com/repos/org/repo"
    assert ips == ["140.82.112.6"]

    opener = ert._build_ssrf_safe_opener(pinned_ips={"api.github.com": tuple(ips)})
    https_handlers = [h for h in opener.handlers if isinstance(h, ert._PinnedSSRFHTTPSHandler)]
    assert len(https_handlers) == 1
    https_handler = https_handlers[0]
    assert https_handler._pinned_ips["api.github.com"] == ("140.82.112.6",)

    # Verify connect() dials the pinned public IP while preserving SNI hostname
    connected_to: list[tuple[str, int]] = []
    wrapped_sni: list[str] = []

    class _FakeSock:
        pass

    class _FakeCtx:
        verify_mode = ert.ssl.CERT_REQUIRED
        check_hostname = True

        def wrap_socket(self, sock: Any, *, server_hostname: str) -> Any:
            wrapped_sni.append(server_hostname)
            return sock

    def _fake_create_conn(addr: tuple[str, int], timeout: Any = None, source_address: Any = None) -> Any:
        connected_to.append(addr)
        return _FakeSock()

    monkeypatch.setattr(ert.socket, "create_connection", _fake_create_conn)
    conn = ert._PinnedHTTPSConnection(
        "api.github.com",
        443,
        context=_FakeCtx(),  # type: ignore[arg-type]
        pinned_ips=https_handler._pinned_ips["api.github.com"],
    )
    conn.connect()
    assert connected_to == [("140.82.112.6", 443)]
    assert wrapped_sni == ["api.github.com"]

    # Redirect to another allowlisted host shares & updates pinned_ips map
    redir_handler = next(h for h in opener.handlers if isinstance(h, ert._SSRFGuardedRedirectHandler))
    req = urllib.request.Request("https://api.github.com/repos/org/repo")
    next_req = redir_handler.redirect_request(
        req,
        io.BytesIO(b""),
        302,
        "Found",
        {},
        "https://api.cloudflare.com/client/v4/user",
    )
    assert next_req is not None
    assert https_handler._pinned_ips["api.cloudflare.com"] == ("104.16.132.229",)
