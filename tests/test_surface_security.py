"""Unit tests for EPIC_002_SEC Wave 1 surface security and atomic write mode safety."""

from __future__ import annotations

import ast
import http.client
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import _atomic
import eos_control
import eos_site
import epic
import streams


def _make_minimal_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "sec_repo"
    repo.mkdir()
    (repo / ".git").mkdir()

    eos_dir = repo / "eos"
    eos_dir.mkdir()
    cfg_path = eos_dir / "eos_repo_config.yaml"
    cfg_path.write_text(
        "repo_id: sec-repo\n"
        "approval_authority: Owner\n"
        "push_policy: no_push\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs/IN-PROCESS\n"
        "  - id: watchlist\n"
        "    title: Watchlist\n"
        "    kind: markdown_table\n"
        "    category: watchlist\n"
        "    path: notes/WATCHLIST.md\n",
        encoding="utf-8",
    )

    ep_dir = repo / "specs" / "IN-PROCESS" / "EPIC_001_SEC"
    epic.init_epic(ep_dir, "EPIC_001_SEC", "Security Epic", light=False, scope="Test scope.")
    notes_dir = repo / "notes"
    notes_dir.mkdir()
    (notes_dir / "WATCHLIST.md").write_text(
        "# Watchlist\n\n"
        "| Item | Category | URL | Verdict | Notes |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| **Existing** | Tool | https://example.com | Watch | Initial |\n",
        encoding="utf-8",
    )
    return repo, cfg_path


# ---------------------------------------------------------------------------
# 1. _atomic.py: explicit mode before os.replace & no runtime os.umask
# ---------------------------------------------------------------------------


def test_atomic_write_mode_applied_before_replace_across_writers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[tuple[str, str, int | None]] = []
    real_chmod = os.chmod
    real_replace = os.replace

    def spy_chmod(path: Path | str, mode: int, *args: object, **kwargs: object) -> None:
        events.append(("chmod", Path(path).name, stat.S_IMODE(mode)))
        real_chmod(path, mode, *args, **kwargs)

    def spy_replace(src: Path | str, dst: Path | str) -> None:
        events.append(("replace", Path(dst).name, None))
        real_replace(src, dst)

    monkeypatch.setattr(os, "chmod", spy_chmod)
    monkeypatch.setattr(os, "replace", spy_replace)

    secret_txt = tmp_path / "secret.txt"
    _atomic.atomic_write_text(secret_txt, "token=abc\n", mode=0o600)
    assert stat.S_IMODE(secret_txt.stat().st_mode) == 0o600

    # Verify chmod(temp_path, 0o600) occurred strictly before os.replace(temp_path, target)
    txt_events = [e for e in events if e[1].startswith(".eos-atomic.") or e[1] == "secret.txt"]
    chmod_idx = next(i for i, e in enumerate(txt_events) if e[0] == "chmod" and e[2] == 0o600)
    replace_idx = next(i for i, e in enumerate(txt_events) if e[0] == "replace" and e[1] == "secret.txt")
    assert chmod_idx < replace_idx

    # Explicit mode tightens permissions even when target already exists with looser mode
    secret_txt.chmod(0o644)
    _atomic.atomic_write_text(secret_txt, "token=rotated\n", mode=0o600)
    assert stat.S_IMODE(secret_txt.stat().st_mode) == 0o600

    secret_bin = tmp_path / "secret.bin"
    _atomic.atomic_write_bytes(secret_bin, b"\x00\x01\x02", mode=0o600)
    assert stat.S_IMODE(secret_bin.stat().st_mode) == 0o600
    assert secret_bin.read_bytes() == b"\x00\x01\x02"

    secret_json = tmp_path / "policy.json"
    _atomic.atomic_write_json(secret_json, {"allow": []}, mode=0o600)
    assert stat.S_IMODE(secret_json.stat().st_mode) == 0o600
    assert json.loads(secret_json.read_text(encoding="utf-8")) == {"allow": []}

    secret_yaml = tmp_path / "secret.yaml"
    _atomic.atomic_write_yaml(secret_yaml, {"key": "val"}, mode=0o640)
    assert stat.S_IMODE(secret_yaml.stat().st_mode) == 0o640


def test_atomic_write_no_runtime_umask_calls_ast_and_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src = (FRAMEWORK / "_atomic.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    write_fn_names = {"_atomic_write", "atomic_write_text", "atomic_write_bytes", "atomic_write_json", "atomic_write_yaml"}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in write_fn_names:
            for inner in ast.walk(node):
                if isinstance(inner, ast.Attribute) and inner.attr == "umask":
                    pytest.fail(f"Runtime os.umask call forbidden inside write function {node.name}")

    def fail_umask(_mask: int) -> int:
        raise AssertionError("os.umask must not be called during atomic writes")

    monkeypatch.setattr(os, "umask", fail_umask)
    target = tmp_path / "new_file.txt"
    _atomic.atomic_write_text(target, "hello\n")
    assert target.read_text(encoding="utf-8") == "hello\n"


# ---------------------------------------------------------------------------
# 2. eos_control.add_watchlist_row: strict repo_root containment
# ---------------------------------------------------------------------------


def test_add_watchlist_row_rejects_traversal_absolute_and_symlink_escapes(tmp_path: Path) -> None:
    repo, cfg_path = _make_minimal_repo(tmp_path)
    outside_file = tmp_path / "outside_secret.md"
    outside_content = (
        "# Outside\n\n"
        "| Item | Category | URL | Verdict | Notes |\n"
        "| --- | --- | --- | --- | --- |\n"
    )
    outside_file.write_text(outside_content, encoding="utf-8")

    # 1. Valid in-repo watchlist succeeds
    snap = streams.collect_repo_snapshot(repo, config_path=cfg_path, epic_mod=epic)
    res = eos_control.execute_action(
        repo,
        snap,
        "add_watchlist_row",
        {"stream_id": "watchlist", "item": "SafeTool", "url": "https://example.org"},
        epic_mod=epic,
    )
    assert res["ok"] is True
    assert "SafeTool" in (repo / "notes" / "WATCHLIST.md").read_text(encoding="utf-8")

    # 2. '..' traversal escape rejected
    traversal_snap = {
        "streams": [{"id": "watchlist", "title": "Watchlist", "kind": "markdown_table", "path": "../outside_secret.md"}]
    }
    with pytest.raises(eos_control.ControlError) as exc_trav:
        eos_control.execute_action(
            repo,
            traversal_snap,
            "add_watchlist_row",
            {"stream_id": "watchlist", "item": "Evil"},
            epic_mod=epic,
        )
    assert exc_trav.value.code == "path_escape"
    assert exc_trav.value.status == 400
    assert outside_file.read_text(encoding="utf-8") == outside_content

    # 3. Absolute path escape rejected
    abs_snap = {
        "streams": [{"id": "watchlist", "title": "Watchlist", "kind": "markdown_table", "path": str(outside_file)}]
    }
    with pytest.raises(eos_control.ControlError) as exc_abs:
        eos_control.execute_action(
            repo,
            abs_snap,
            "add_watchlist_row",
            {"stream_id": "watchlist", "item": "Evil"},
            epic_mod=epic,
        )
    assert exc_abs.value.code == "path_escape"
    assert exc_abs.value.status == 400
    assert outside_file.read_text(encoding="utf-8") == outside_content

    # 4. Symlink file escape rejected
    symlink_file = repo / "notes" / "symlink_watch.md"
    symlink_file.symlink_to(outside_file)
    sym_snap = {
        "streams": [{"id": "watchlist", "title": "Watchlist", "kind": "markdown_table", "path": "notes/symlink_watch.md"}]
    }
    with pytest.raises(eos_control.ControlError) as exc_sym:
        eos_control.execute_action(
            repo,
            sym_snap,
            "add_watchlist_row",
            {"stream_id": "watchlist", "item": "Evil"},
            epic_mod=epic,
        )
    assert exc_sym.value.code == "path_escape"
    assert exc_sym.value.status == 400
    assert outside_file.read_text(encoding="utf-8") == outside_content

    # 5. Symlink directory escape rejected
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    outside_dir_file = outside_dir / "WATCH.md"
    outside_dir_file.write_text(outside_content, encoding="utf-8")
    (repo / "notes" / "escaped_dir").symlink_to(outside_dir)
    sym_dir_snap = {
        "streams": [{"id": "watchlist", "title": "Watchlist", "kind": "markdown_table", "path": "notes/escaped_dir/WATCH.md"}]
    }
    with pytest.raises(eos_control.ControlError) as exc_sdir:
        eos_control.execute_action(
            repo,
            sym_dir_snap,
            "add_watchlist_row",
            {"stream_id": "watchlist", "item": "Evil"},
            epic_mod=epic,
        )
    assert exc_sdir.value.code == "path_escape"
    assert outside_dir_file.read_text(encoding="utf-8") == outside_content


# ---------------------------------------------------------------------------
# 3. eos_site.py: is_allowed_loopback_host, Host 403 defense, and CSP header
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("host_hdr", "expected"),
    [
        ("127.0.0.1", True),
        ("127.0.0.1:8765", True),
        ("localhost", True),
        ("LOCALHOST:8080", True),
        ("::1", True),
        ("[::1]", True),
        ("[::1]:8765", True),
        ("", False),
        ("   ", False),
        ("evil.com", False),
        ("evil.com:8765", False),
        ("localhost.evil.com", False),
        ("127.0.0.1.nip.io:8765", False),
        ("user@localhost", False),
        ("localhost:abc", False),
        ("localhost:0", False),
        ("localhost:70000", False),
        ("::1:8765", False),
        ("[127.0.0.1]", False),
        ("[::1]extra", False),
        ("0.0.0.0:8765", False),
        ("localhost/foo", False),
        ("localhost\r\nX-Inject: 1", False),
    ],
)
def test_is_allowed_loopback_host(host_hdr: str, expected: bool) -> None:
    assert eos_site.is_allowed_loopback_host(host_hdr) is expected


class _InMemorySocket:
    """Minimal socket adapter so BaseHTTPRequestHandler can be exercised without TCP connect."""

    def __init__(self, raw_request: bytes) -> None:
        self._rfile = io.BytesIO(raw_request)
        self._wfile = io.BytesIO()

    def makefile(self, mode: str, *_args, **_kwargs):
        return self._rfile if "r" in mode else self._wfile

    def sendall(self, data: bytes) -> None:
        self._wfile.write(data)

    def close(self) -> None:
        pass


def _run_in_memory_http(server, raw_request: bytes) -> tuple[int, dict[str, str], bytes]:
    sock = _InMemorySocket(raw_request)
    server.RequestHandlerClass(sock, ("127.0.0.1", 55555), server)
    raw_resp = sock._wfile.getvalue()
    head, _, body = raw_resp.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    status = int(lines[0].split(" ", 2)[1])
    headers: dict[str, str] = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()
    return status, headers, body


def test_eos_site_handler_csp_and_host_rebinding_defense(tmp_path: Path) -> None:
    repo, cfg_path = _make_minimal_repo(tmp_path)
    server = eos_site.create_live_server(repo, host="127.0.0.1", port=0, config_path=cfg_path, writable=True, epic_mod=epic)
    try:
        expected_csp = "default-src 'self' 'unsafe-inline' data: blob:; connect-src 'self'; frame-ancestors 'none'"

        # Valid loopback Host -> 200 + strict zero-CDN CSP
        status, headers, _ = _run_in_memory_http(
            server,
            b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1:8765\r\nConnection: close\r\n\r\n",
        )
        assert status == 200
        assert headers.get("content-security-policy") == expected_csp

        # Valid IPv6 bracketed Host -> 200 + CSP
        status_v6, headers_v6, _ = _run_in_memory_http(
            server,
            b"GET / HTTP/1.1\r\nHost: [::1]:8765\r\nConnection: close\r\n\r\n",
        )
        assert status_v6 == 200
        assert headers_v6.get("content-security-policy") == expected_csp

        # DNS rebinding Host header -> 403 invalid_host across GET, HEAD, POST, PUT, DELETE
        for method in ("GET", "HEAD", "POST", "PUT", "DELETE"):
            req = f"{method} /api/health HTTP/1.1\r\nHost: rebind.attacker.example:8765\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".encode()
            st, hdrs, body = _run_in_memory_http(server, req)
            assert st == 403
            assert hdrs.get("content-security-policy") == expected_csp
            if method != "HEAD":
                assert json.loads(body.decode("utf-8"))["error"] == "invalid_host"

        # Missing Host header -> 403 invalid_host
        st_empty, _, body_empty = _run_in_memory_http(
            server,
            b"GET /api/health HTTP/1.1\r\nConnection: close\r\n\r\n",
        )
        assert st_empty == 403
        assert json.loads(body_empty.decode("utf-8"))["error"] == "invalid_host"
    finally:
        server.server_close()


def test_live_server_host_rebinding_and_csp(tmp_path: Path) -> None:
    repo, cfg_path = _make_minimal_repo(tmp_path)
    server = eos_site.create_live_server(repo, host="127.0.0.1", port=0, config_path=cfg_path, epic_mod=epic)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/api/health")
        resp = conn.getresponse()
        resp.read()
        assert resp.status == 200
        assert resp.getheader("Content-Security-Policy") == (
            "default-src 'self' 'unsafe-inline' data: blob:; connect-src 'self'; frame-ancestors 'none'"
        )

        conn.request("GET", "/api/health", headers={"Host": "evil.rebind.test:8765"})
        bad_resp = conn.getresponse()
        bad_body = json.loads(bad_resp.read().decode("utf-8"))
        assert bad_resp.status == 403
        assert bad_body["error"] == "invalid_host"
        conn.close()
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------------------
# 4. app.js: zero-CDN, syntax check, safeUrl file: stripping, cursor://file gating
# ---------------------------------------------------------------------------


def test_app_js_safe_url_and_cursor_trust_gating_with_node() -> None:
    app_js = FRAMEWORK / "site_assets" / "app.js"
    node_bin = shutil.which("node")
    assert node_bin is not None, "node is required to verify app.js"

    syntax = subprocess.run([node_bin, "--check", str(app_js)], capture_output=True, text=True)
    assert syntax.returncode == 0, syntax.stdout + syntax.stderr

    # Verify zero external CDN URLs in site_assets
    index_html = (FRAMEWORK / "site_assets" / "index.html").read_text(encoding="utf-8")
    app_text = app_js.read_text(encoding="utf-8")
    for cdn_marker in ("cdn.", "unpkg.com", "jsdelivr.net", "cdnjs.cloudflare.com", "fonts.googleapis.com"):
        assert cdn_marker not in index_html
        assert cdn_marker not in app_text

    script = f"""
const assert = require("assert");
const app = require({json.dumps(str(app_js))});

// 1. Default absent trust_tier resolves to local_self
assert.strictEqual(app.resolveTrustTier(undefined), "local_self");
assert.strictEqual(app.resolveTrustTier({{}}), "local_self");
assert.strictEqual(app.resolveTrustTier({{ trust_tier: "verified_peer" }}), "verified_peer");
assert.strictEqual(app.resolveTrustTier({{ trust_tier: "unverified_peer" }}), "unverified_peer");

// 2. safeUrl allows https/http/mailto/# and blocks javascript:/data:/cursor:
assert.strictEqual(app.safeUrl("https://example.com/a"), "https://example.com/a");
assert.strictEqual(app.safeUrl("mailto:test@example.com"), "mailto:test@example.com");
assert.strictEqual(app.safeUrl("#anchor"), "#anchor");
assert.strictEqual(app.safeUrl("javascript:alert(1)"), "");
assert.strictEqual(app.safeUrl("data:text/html,<script>alert(1)</script>"), "");
assert.strictEqual(app.safeUrl("cursor://file/etc/passwd"), "");

// 3. file: URLs allowed for local_self (including solo absent trust_tier), rejected for peers
assert.strictEqual(app.safeUrl("file:///repo/README.md"), "file:///repo/README.md");
assert.strictEqual(app.safeUrl("file:///repo/README.md", {{ trust_tier: "local_self" }}), "file:///repo/README.md");
assert.strictEqual(app.safeUrl("file:///etc/passwd", {{ trust_tier: "verified_peer" }}), "");
assert.strictEqual(app.safeUrl("file:///etc/passwd", {{ trust_tier: "unverified_peer" }}), "");
assert.strictEqual(app.safeUrl("FILE:///etc/passwd", "unverified_peer"), "");
assert.strictEqual(app.safeUrl("fi\\nle:///etc/passwd", {{ trust_tier: "verified_peer" }}), "");

// Markdown rendering strips file: links for peer cards/messages while keeping local_self
const peerMd = app.inlineMd("[secret](file:///etc/passwd) and [docs](https://example.com)", {{ trust_tier: "unverified_peer" }});
assert(!peerMd.includes("file:///etc/passwd"), "peer markdown must not render file: href");
assert(peerMd.includes("secret"), "label should remain as plain text");
assert(peerMd.includes('href="https://example.com"'), "https links remain allowed");

const localMd = app.inlineMd("[local](file:///repo/docs.md)", {{ trust_tier: "local_self" }});
assert(localMd.includes('href="file:///repo/docs.md"'));

// 4. cursor://file gating on trust_tier === "local_self" AND repo_root containment
const repoRoot = "/Users/dev/myrepo";
assert.strictEqual(
  app.safeCursorFileUri({{ path: "/Users/dev/myrepo/specs/S1-01.md" }}, repoRoot),
  "cursor://file/Users/dev/myrepo/specs/S1-01.md"
);
assert.strictEqual(
  app.safeCursorFileUri({{ path: "/Users/dev/myrepo/specs/S1-01.md", trust_tier: "local_self" }}, repoRoot),
  "cursor://file/Users/dev/myrepo/specs/S1-01.md"
);
assert.strictEqual(
  app.safeCursorFileUri({{ path: "specs/S1-01.md" }}, repoRoot),
  "cursor://file/Users/dev/myrepo/specs/S1-01.md"
);

// Peer trust tiers blocked even for valid in-repo paths
assert.strictEqual(
  app.safeCursorFileUri({{ path: "/Users/dev/myrepo/specs/S1-01.md", trust_tier: "verified_peer" }}, repoRoot),
  ""
);
assert.strictEqual(
  app.safeCursorFileUri({{ path: "/Users/dev/myrepo/specs/S1-01.md", trust_tier: "unverified_peer" }}, repoRoot),
  ""
);

// Path containment rejections: outside repo_root, prefix trick, .. traversal, encoded traversal
assert.strictEqual(app.safeCursorFileUri({{ path: "/etc/passwd" }}, repoRoot), "");
assert.strictEqual(app.safeCursorFileUri({{ path: "/Users/dev/myrepo-evil/secret.md" }}, repoRoot), "");
assert.strictEqual(app.safeCursorFileUri({{ path: "/Users/dev/myrepo/../etc/passwd" }}, repoRoot), "");
assert.strictEqual(app.safeCursorFileUri({{ path: "specs/../../etc/passwd" }}, repoRoot), "");
assert.strictEqual(app.safeCursorFileUri({{ path: "specs/../../etc/passwd" }}, ""), "");
assert.strictEqual(app.safeCursorFileUri({{ path: "/Users/dev/myrepo/specs/%2e%2e/secret" }}, repoRoot), "");
"""
    proc = subprocess.run([node_bin, "-e", script], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
