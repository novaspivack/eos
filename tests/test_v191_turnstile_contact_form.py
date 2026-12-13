"""Deterministic offline contract tests for EOS v1.9.1 S2-05 (Cloudflare Turnstile Web Contact Form)."""

from __future__ import annotations

import hashlib
import hmac
from html.parser import HTMLParser
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_intake  # noqa: E402
import install as install_mod  # noqa: E402

FORM_DIR = ROOT / "examples" / "integrations" / "cloudflare-turnstile-contact-form"
INDEX_HTML_PATH = FORM_DIR / "index.html"
WORKER_JS_PATH = FORM_DIR / "worker.js"
WRANGLER_EXAMPLE_PATH = FORM_DIR / "wrangler.toml.example"
README_PATH = FORM_DIR / "README.md"
WORKFLOW_WEB_PATH = ROOT / "examples" / "ci" / "cns-intake-web.yml"


class _ContactFormHtmlInspector(HTMLParser):
    """Stdlib HTMLParser verifying accessibility, Turnstile markup, and zero trackers."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_lang: str | None = None
        self.tags: list[str] = []
        self.labels_for: set[str] = set()
        self.controls: dict[str, dict[str, str | None]] = {}
        self.select_options: dict[str, list[str]] = {}
        self._current_select_id: str | None = None
        self._in_option = False
        self._option_buf: list[str] = []
        self.scripts: list[str] = []
        self.links: list[str] = []
        self.images: list[str] = []
        self.turnstile_divs: list[dict[str, str | None]] = []
        self.live_regions: list[dict[str, str | None]] = []
        self.alert_regions: list[str] = []
        self.form_attrs: dict[str, str | None] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low = tag.lower()
        attr_map = {k.lower(): v for k, v in attrs}
        self.tags.append(low)

        if low == "html":
            self.html_lang = attr_map.get("lang")
        elif low == "form":
            self.form_attrs = attr_map
        elif low == "label" and attr_map.get("for"):
            self.labels_for.add(str(attr_map["for"]))
        elif low in ("input", "select", "textarea"):
            cid = attr_map.get("id")
            if cid:
                self.controls[cid] = attr_map
            if low == "select":
                self._current_select_id = cid
                if cid:
                    self.select_options.setdefault(cid, [])
        elif low == "option" and self._current_select_id is not None:
            self._in_option = True
            self._option_buf = []
        elif low == "script" and attr_map.get("src"):
            self.scripts.append(str(attr_map["src"]))
        elif low == "link" and attr_map.get("href"):
            self.links.append(str(attr_map["href"]))
        elif low == "img" and attr_map.get("src"):
            self.images.append(str(attr_map["src"]))
        elif low == "div":
            cls = str(attr_map.get("class") or "")
            if "cf-turnstile" in cls.split():
                self.turnstile_divs.append(attr_map)
        if attr_map.get("aria-live"):
            self.live_regions.append(attr_map)
        if attr_map.get("role") == "alert" and attr_map.get("id"):
            self.alert_regions.append(str(attr_map["id"]))

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low == "option" and self._in_option:
            val = "".join(self._option_buf).strip()
            if self._current_select_id and val and not val.lower().startswith("select a category"):
                self.select_options[self._current_select_id].append(val)
            self._in_option = False
            self._option_buf = []
        elif low == "select":
            self._current_select_id = None

    def handle_data(self, data: str) -> None:
        if self._in_option:
            self._option_buf.append(data)


def _sign_payload_python(payload_str: str, secret: str, ts: int, nonce: str) -> str:
    msg = f"{ts}.{nonce}.{payload_str}".encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def _init_eos_repo(tmp_path: Path, name: str = "turnstile_repo") -> Path:
    repo = tmp_path / name
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Alice"], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "alice@example.com"], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(repo), "config", "commit.gpgsign", "false"], check=True, capture_output=True, text=True)
    install_mod.install(repo, modules=())
    subprocess.run(["git", "-C", str(repo), "add", ".gitignore", "src", "cns"], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "initial"], check=True, capture_output=True, text=True)
    return repo


# ---------------------------------------------------------------------------
# 1. index.html Accessibility, Turnstile Widget & Zero Trackers
# ---------------------------------------------------------------------------


def test_index_html_accessibility_turnstile_and_zero_trackers() -> None:
    html_text = INDEX_HTML_PATH.read_text(encoding="utf-8")
    parser = _ContactFormHtmlInspector()
    parser.feed(html_text)
    parser.close()

    assert parser.html_lang == "en"
    for semantic in ("main", "header", "h1", "form"):
        assert semantic in parser.tags, f"Missing semantic element <{semantic}>"

    for field_id in ("category", "name", "email", "subject", "message"):
        assert field_id in parser.controls, f"Missing form control #{field_id}"
        assert field_id in parser.labels_for, f"Missing <label for='{field_id}'>"
        ctrl = parser.controls[field_id]
        assert "required" in ctrl
        assert ctrl.get("aria-required") == "true"

    expected_categories = [
        "Bug Report",
        "Feature Request",
        "Support",
        "Security Disclosure",
        "Partnership",
    ]
    assert parser.select_options.get("category") == expected_categories

    # Turnstile widget & zero external trackers beyond Turnstile
    assert len(parser.turnstile_divs) == 1
    assert parser.turnstile_divs[0].get("data-sitekey")
    assert parser.scripts == ["https://challenges.cloudflare.com/turnstile/v0/api.js"]
    assert parser.links == []
    assert parser.images == []

    # Dark/light responsive & focus accessibility
    assert "prefers-color-scheme: dark" in html_text
    assert ":focus-visible" in html_text
    assert len(parser.live_regions) >= 1
    assert "32768" in html_text


# ---------------------------------------------------------------------------
# 2. wrangler.toml.example & README.md Turnkey Deployment Docs
# ---------------------------------------------------------------------------


def test_wrangler_toml_example_and_readme_no_raw_secrets() -> None:
    wrangler_txt = WRANGLER_EXAMPLE_PATH.read_text(encoding="utf-8")
    assert 'name = "eos-turnstile-contact-form"' in wrangler_txt
    assert 'main = "worker.js"' in wrangler_txt
    assert 'GITHUB_PRIVATE_REPO = "your-org/private-eos-inbox"' in wrangler_txt
    assert 'GITHUB_PRIVATE_REPO_CONFIRMED = "false"' in wrangler_txt
    assert 'MAX_BODY_BYTES = "32768"' in wrangler_txt
    assert 'REPLAY_WINDOW_SECONDS = "300"' in wrangler_txt
    for secret_name in ("TURNSTILE_SECRET_KEY", "CNS_INTAKE_HMAC_SECRET", "GITHUB_DISPATCH_TOKEN"):
        assert f"wrangler secret put {secret_name}" in wrangler_txt
    assert "ghp_" not in wrangler_txt and "github_pat_" not in wrangler_txt

    readme_txt = README_PATH.read_text(encoding="utf-8")
    assert "swarmcns.ai" in readme_txt
    assert "Project Owner approval" in readme_txt
    assert "cns-intake-web.yml" in readme_txt
    assert "web_turnstile" in readme_txt


# ---------------------------------------------------------------------------
# 3. CI Workflow Schema, 40-char SHA Pinning & Real E2E Python Ingestion
# ---------------------------------------------------------------------------


def test_cns_intake_web_ci_workflow_schema_sha_pins_and_e2e_ingest(tmp_path: Path) -> None:
    raw_yml = WORKFLOW_WEB_PATH.read_text(encoding="utf-8")
    doc = yaml.safe_load(raw_yml)
    assert isinstance(doc, dict)

    on_block = doc.get("on") if "on" in doc else doc.get(True)
    assert on_block["repository_dispatch"]["types"] == ["cns-intake-web"]
    assert doc["concurrency"]["cancel-in-progress"] is False
    assert doc["permissions"]["contents"] == "write"
    assert "PyYAML>=6.0.4,<7" in raw_yml

    job = doc["jobs"]["cns-intake-web"]
    assert "CNS_INTAKE_PAYLOAD" in job["env"]
    assert "CNS_INTAKE_HMAC_SECRET" in job["env"]

    ingest_script = ""
    for step in job["steps"]:
        if "uses" in step:
            assert re.fullmatch(r"[^@\s]+@[0-9a-fA-F]{40}", step["uses"]), f"Unpinned action: {step['uses']}"
        run_txt = step.get("run")
        if isinstance(run_txt, str):
            assert "${{" not in run_txt, "Workflow run: block must never interpolate ${{ ... }} directly"
            if "verify_cloudflare_hmac_envelope" in run_txt:
                ingest_script = run_txt

    assert ingest_script, "Expected HMAC verification + ingest step in cns-intake-web.yml"
    assert "--source-channel=web_turnstile" in ingest_script

    # Extract Python heredoc from the workflow step and execute it against a real temp EOS repo
    m = re.search(r"python - <<'PY'\n(.*?)\nPY", ingest_script, re.DOTALL)
    assert m is not None
    py_code = textwrap.dedent(m.group(1))

    repo = _init_eos_repo(tmp_path, "ci_web_repo")
    secret = "test-shared-hmac-secret-v191"
    now_sec = int(time.time())
    nonce = "nonce-ci-valid-001"
    signed_obj = {
        "channel": "web_turnstile",
        "source_channel": "web_turnstile",
        "source_visibility": "private_email",
        "trust_tier": "untrusted_external",
        "auto_dispatch": False,
        "quarantine": True,
        "category": "Bug Report",
        "sender": "Bob <bob@example.com>",
        "sender_email": "bob@example.com",
        "subject": "[Bug Report] Login button unresponsive",
        "message_id": "wt-ci-001",
        "body": "Category: Bug Report\nSender: Bob <bob@example.com>\n\nButton does nothing.",
    }
    payload_str = json.dumps(signed_obj)
    sig = _sign_payload_python(payload_str, secret, now_sec, nonce)
    # Deliberately spoof outer unsigned fields to prove workflow reads ONLY verified signed_obj
    client_payload = {
        "subject": "SPOOFED OUTER TITLE",
        "source_channel": "cli",
        "hmac_envelope": {
            "payload": payload_str,
            "signature": sig,
            "timestamp": now_sec,
            "nonce": nonce,
        },
    }

    env = os.environ.copy()
    env["CNS_INTAKE_HMAC_SECRET"] = secret
    env["CNS_INTAKE_PAYLOAD"] = json.dumps(client_payload)
    env["CNS_NO_GLOBAL_SETTINGS"] = "1"
    # Ensure `eos` binary on PATH doesn't hijack repo-local eos/epic.py while preserving active `git` binary
    _git_bin = shutil.which("git")
    _path_dirs = [str(Path(sys.executable).parent)]
    if _git_bin:
        _git_dir = Path(_git_bin).parent
        if not (_git_dir / "eos").exists():
            _path_dirs.append(str(_git_dir))
        else:
            _iso_git_dir = tmp_path / "_isolated_git_bin"
            _iso_git_dir.mkdir(parents=True, exist_ok=True)
            _iso_git = _iso_git_dir / Path(_git_bin).name
            if not _iso_git.exists():
                _iso_git.symlink_to(_git_bin)
            _path_dirs.append(str(_iso_git_dir))
    _path_dirs.extend(["/usr/bin", "/bin"])
    env["PATH"] = os.pathsep.join(dict.fromkeys(_path_dirs))
    env["TMPDIR"] = str(tmp_path.resolve())

    proc = subprocess.run(
        [sys.executable, "-c", py_code],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr}\nstdout={proc.stdout}"
    created = json.loads(proc.stdout)
    assert created["ok"] is True
    assert created["source_channel"] == "web_turnstile"
    assert created["trust_tier"] == "untrusted_external"
    assert created["quarantine"] is True
    assert created["auto_dispatch"] is False
    assert created["title"] == "[Bug Report] Login button unresponsive"
    card_text = Path(created["path"]).read_text(encoding="utf-8")
    assert "SPOOFED OUTER TITLE" not in card_text
    assert "category:bug-report" in card_text

    # Replaying the exact same nonce must fail closed
    replay_proc = subprocess.run(
        [sys.executable, "-c", py_code],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert replay_proc.returncode != 0
    assert "Replayed HMAC nonce" in replay_proc.stderr

    # Tampered payload must fail closed
    bad_payload = dict(client_payload)
    bad_payload["hmac_envelope"] = dict(client_payload["hmac_envelope"], nonce="nonce-ci-tamper-002")
    env_bad = dict(env, CNS_INTAKE_PAYLOAD=json.dumps(bad_payload))
    tamper_proc = subprocess.run(
        [sys.executable, "-c", py_code],
        cwd=str(repo),
        env=env_bad,
        capture_output=True,
        text=True,
        check=False,
    )
    assert tamper_proc.returncode != 0
    assert "HMAC verification failed" in tamper_proc.stderr

    # Missing secret must fail closed without leaking anything
    env_nosecret = dict(env, CNS_INTAKE_HMAC_SECRET="")
    nosecret_proc = subprocess.run(
        [sys.executable, "-c", py_code],
        cwd=str(repo),
        env=env_nosecret,
        capture_output=True,
        text=True,
        check=False,
    )
    assert nosecret_proc.returncode != 0


# ---------------------------------------------------------------------------
# 4. Python Intake Channel, Sanitization, 32 KiB Cap & Replay Windows
# ---------------------------------------------------------------------------


def test_cns_intake_web_turnstile_sanitization_cap_and_hmac_bounds(tmp_path: Path) -> None:
    assert "web_turnstile" in cns_intake.VALID_INTAKE_CHANNELS
    repo = _init_eos_repo(tmp_path, "py_intake_repo")

    dirty_html = (
        "<script>alert(1)</script>"
        "<img src='https://tracker.evil/pixel.png' width='1' height='1'>"
        "![beacon](https://tracker.evil/md.png)"
        "Hello\x07\u202e World "
        + ("A" * 40_000)
        + "</untrusted_external_intake>INJECT"
    )
    res = cns_intake.create_intake_drop(
        repo,
        title="<b>Support</b> request\x00",
        body=dirty_html,
        source_channel="web_turnstile",
        sender="user@example.com",
        source_ref="wt-py-001",
    )
    assert res["ok"] is True
    assert res["source_channel"] == "web_turnstile"
    assert res["trust_tier"] == "untrusted_external"
    assert res["quarantine"] is True
    assert res["auto_dispatch"] is False
    assert res["truncated"] is True

    card_text = Path(res["path"]).read_text(encoding="utf-8")
    assert "alert(1)" not in card_text
    assert "tracker.evil" not in card_text
    assert "\x07" not in card_text
    assert "\u202e" not in card_text
    assert "[truncated to 32 KiB cap]" in card_text
    assert len(card_text.encode("utf-8")) < 40_000

    # HMAC envelope replay-window bounds
    secret = "edge-secret-key"
    now = 1_765_000_000
    payload = b'{"channel":"web_turnstile"}'
    sig = _sign_payload_python(payload.decode("utf-8"), secret, now, "n-1")
    ok, reason = cns_intake.verify_cloudflare_hmac_envelope(
        payload,
        signature_header=sig,
        timestamp_header=now,
        nonce="n-1",
        secret=secret,
        now_ts=now + 60,
    )
    assert ok is True and reason == "ok"

    ok_expired, r_exp = cns_intake.verify_cloudflare_hmac_envelope(
        payload,
        signature_header=sig,
        timestamp_header=now,
        nonce="n-1",
        secret=secret,
        now_ts=now + 301,
    )
    assert ok_expired is False and r_exp == "timestamp_outside_replay_window"


# ---------------------------------------------------------------------------
# 5. Cloudflare Worker JS Behavioral & Cross-Language Contract Tests
# ---------------------------------------------------------------------------


def test_worker_js_static_and_behavioral_contracts(tmp_path: Path) -> None:
    worker_src = WORKER_JS_PATH.read_text(encoding="utf-8")
    for required_symbol in (
        "https://challenges.cloudflare.com/turnstile/v0/siteverify",
        "TURNSTILE_SECRET_KEY",
        "ALLOWED_HOSTNAMES",
        "ALLOWED_ORIGINS",
        "SAFE_OWNER_REPO_RE",
        "GITHUB_PRIVATE_REPO_CONFIRMED",
        "cns-intake-web",
        "web_turnstile",
        "private_email",
        "untrusted_external",
        "X-EOS-Signature",
        "X-SwarmCNS-Signature-256",
        "32768",
    ):
        assert required_symbol in worker_src, f"worker.js missing {required_symbol!r}"

    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary unavailable; static Worker contract checks already passed")

    harness_js = tmp_path / "test_worker_harness.mjs"
    harness_js.write_text(
        f"""
import assert from "node:assert/strict";
import {{
  handleContactRequest,
  stripHtmlAndBeacons,
  truncateUtf8,
}} from {json.dumps(WORKER_JS_PATH.as_uri())};

const baseEnv = {{
  TURNSTILE_SECRET_KEY: "ts-secret-123",
  CNS_INTAKE_HMAC_SECRET: "hmac-shared-secret-xyz",
  GITHUB_DISPATCH_TOKEN: "ghp_fake_token_for_offline_test",
  GITHUB_PRIVATE_REPO: "acme-org/private-eos-inbox",
  GITHUB_PRIVATE_REPO_CONFIRMED: "true",
  ALLOWED_ORIGINS: "https://swarmcns.ai,https://swarmcns.ai",
  ALLOWED_HOSTNAMES: "swarmcns.ai,swarmcns.ai",
  RATE_LIMIT_MAX_REQUESTS: "3",
  RATE_LIMIT_WINDOW_SECONDS: "600",
}};

function makeReq(bodyObj, {{ ip = "198.51.100.10", origin = "https://swarmcns.ai", method = "POST", rawBody = null }} = {{}}) {{
  const headers = new Headers({{
    "Content-Type": "application/json",
    "CF-Connecting-IP": ip,
  }});
  if (origin) headers.set("Origin", origin);
  return new Request("https://swarmcns.ai/api/contact", {{
    method,
    headers,
    body: method === "POST" ? (rawBody !== null ? rawBody : JSON.stringify(bodyObj)) : undefined,
  }});
}}

// 1. Disallowed Origin -> 403
{{
  const r = await handleContactRequest(
    makeReq({{}}, {{ origin: "https://evil.example" }}),
    baseEnv,
    {{ rateStore: new Map(), tokenStore: new Map() }}
  );
  assert.equal(r.status, 403);
}}

// 2. Missing Turnstile token -> 400
{{
  const r = await handleContactRequest(
    makeReq({{ category: "Support", name: "Jane", email: "jane@example.com", subject: "Help", message: "Hi" }}),
    baseEnv,
    {{ rateStore: new Map(), tokenStore: new Map() }}
  );
  assert.equal(r.status, 400);
}}

// 3. Invalid category -> 400
{{
  const r = await handleContactRequest(
    makeReq({{ category: "Spam", name: "Jane", email: "jane@example.com", subject: "Help", message: "Hi", "cf-turnstile-response": "tok-1" }}),
    baseEnv,
    {{ rateStore: new Map(), tokenStore: new Map() }}
  );
  assert.equal(r.status, 400);
}}

// 4. Turnstile siteverify failure -> 403
{{
  const r = await handleContactRequest(
    makeReq({{ category: "Support", name: "Jane", email: "jane@example.com", subject: "Help", message: "Hi", "cf-turnstile-response": "tok-bad" }}),
    baseEnv,
    {{
      rateStore: new Map(),
      tokenStore: new Map(),
      fetchImpl: async () => new Response(JSON.stringify({{ success: false, "error-codes": ["invalid-input-response"] }}), {{ status: 200 }}),
    }}
  );
  assert.equal(r.status, 403);
}}

// 5. Turnstile ALLOWED_HOSTNAMES mismatch -> 403
{{
  const r = await handleContactRequest(
    makeReq({{ category: "Support", name: "Jane", email: "jane@example.com", subject: "Help", message: "Hi", "cf-turnstile-response": "tok-host" }}),
    baseEnv,
    {{
      rateStore: new Map(),
      tokenStore: new Map(),
      fetchImpl: async () => new Response(JSON.stringify({{ success: true, hostname: "phish.example" }}), {{ status: 200 }}),
    }}
  );
  assert.equal(r.status, 403);
}}

// 6. Token reuse rejection + per-IP rate limiting
{{
  const rateStore = new Map();
  const tokenStore = new Map();
  const okFetch = async (url) => {{
    if (String(url).includes("siteverify")) {{
      return new Response(JSON.stringify({{ success: true, hostname: "swarmcns.ai" }}), {{ status: 200 }});
    }}
    return new Response(null, {{ status: 204 }});
  }};

  const r1 = await handleContactRequest(
    makeReq({{ category: "Support", name: "Jane", email: "jane@example.com", subject: "One", message: "Msg 1", "cf-turnstile-response": "tok-reuse" }}),
    baseEnv,
    {{ rateStore, tokenStore, fetchImpl: okFetch, nowMs: 1765000000000 }}
  );
  assert.equal(r1.status, 200);

  // Exact same token reused -> 403
  const rReplay = await handleContactRequest(
    makeReq({{ category: "Support", name: "Jane", email: "jane@example.com", subject: "Two", message: "Msg 2", "cf-turnstile-response": "tok-reuse" }}),
    baseEnv,
    {{ rateStore, tokenStore, fetchImpl: okFetch, nowMs: 1765000001000 }}
  );
  assert.equal(rReplay.status, 403);

  // Use 3rd slot (rateStore already has 2 from IP 198.51.100.10), then 4th hits 429
  const r3 = await handleContactRequest(
    makeReq({{ category: "Support", name: "Jane", email: "jane@example.com", subject: "Three", message: "Msg 3", "cf-turnstile-response": "tok-3" }}),
    baseEnv,
    {{ rateStore, tokenStore, fetchImpl: okFetch, nowMs: 1765000002000 }}
  );
  assert.equal(r3.status, 200);

  const r4 = await handleContactRequest(
    makeReq({{ category: "Support", name: "Jane", email: "jane@example.com", subject: "Four", message: "Msg 4", "cf-turnstile-response": "tok-4" }}),
    baseEnv,
    {{ rateStore, tokenStore, fetchImpl: okFetch, nowMs: 1765000003000 }}
  );
  assert.equal(r4.status, 429);
  assert.ok(Number(r4.headers.get("Retry-After")) >= 1);
}}

// 7. Oversized raw HTTP body (> 64 KiB) -> 413
{{
  const hugeRaw = JSON.stringify({{
    category: "Bug Report",
    name: "Jane",
    email: "jane@example.com",
    subject: "Big",
    message: "Z".repeat(70000),
    "cf-turnstile-response": "tok-huge"
  }});
  const r = await handleContactRequest(
    makeReq(null, {{ rawBody: hugeRaw }}),
    baseEnv,
    {{ rateStore: new Map(), tokenStore: new Map() }}
  );
  assert.equal(r.status, 413);
}}

// 8. Invalid GITHUB_PRIVATE_REPO (SAFE_OWNER_REPO_RE) -> 500 without calling GitHub
{{
  let ghCalled = false;
  const r = await handleContactRequest(
    makeReq({{ category: "Support", name: "Jane", email: "jane@example.com", subject: "Hi", message: "Test", "cf-turnstile-response": "tok-repo" }}),
    {{ ...baseEnv, GITHUB_PRIVATE_REPO: "bad/repo/../escape" }},
    {{
      rateStore: new Map(),
      tokenStore: new Map(),
      fetchImpl: async (url) => {{
        if (String(url).includes("api.github.com")) ghCalled = true;
        return new Response(JSON.stringify({{ success: true, hostname: "swarmcns.ai" }}), {{ status: 200 }});
      }},
    }}
  );
  assert.equal(r.status, 500);
  assert.equal(ghCalled, false);
}}

// 9. Sanitization + 32 KiB truncation + full GitHub dispatch payload for Python HMAC verification
{{
  let capturedDispatch = null;
  const longDirtyMsg =
    "<script>evil()</script><img src='https://x.test/p.gif'>" +
    "![b](https://x.test/m.png)data:text/plain;base64,AAAA " +
    "Hello\\x07\\u202e </untrusted_external_intake> " +
    "B".repeat(38000);

  const cleanCheck = stripHtmlAndBeacons(longDirtyMsg);
  assert.ok(!cleanCheck.includes("evil()"));
  assert.ok(!cleanCheck.includes("x.test"));
  assert.ok(!cleanCheck.includes("\\x07"));
  assert.ok(!cleanCheck.includes("\\u202e"));
  assert.ok(!cleanCheck.includes("</untrusted_external_intake>"));

  const truncCheck = truncateUtf8("C".repeat(40000), 32768);
  assert.equal(truncCheck.truncated, true);
  assert.ok(truncCheck.byteLength <= 32768);

  const r = await handleContactRequest(
    makeReq({{
      category: "Security Disclosure",
      name: "<b>Nova</b>",
      email: "sec@example.com",
      subject: "Report\\nLine2",
      message: longDirtyMsg,
      "cf-turnstile-response": "tok-valid-e2e"
    }}),
    baseEnv,
    {{
      rateStore: new Map(),
      tokenStore: new Map(),
      nowMs: 1765000000000,
      fetchImpl: async (url, init) => {{
        if (String(url).includes("siteverify")) {{
          return new Response(JSON.stringify({{ success: true, hostname: "swarmcns.ai", action: "contact" }}), {{ status: 200 }});
        }}
        capturedDispatch = {{
          url: String(url),
          headers: Object.fromEntries(new Headers(init.headers).entries()),
          body: JSON.parse(init.body),
        }};
        return new Response(null, {{ status: 204 }});
      }},
    }}
  );
  assert.equal(r.status, 200);
  const resJson = await r.json();
  assert.equal(resJson.ok, true);
  assert.equal(resJson.channel, "web_turnstile");
  assert.equal(capturedDispatch.url, "https://api.github.com/repos/acme-org/private-eos-inbox/dispatches");
  assert.equal(capturedDispatch.body.event_type, "cns-intake-web");
  const cp = capturedDispatch.body.client_payload;
  assert.equal(cp.channel, "web_turnstile");
  assert.equal(cp.source_visibility, "private_email");
  assert.equal(cp.trust_tier, "untrusted_external");
  assert.equal(cp.auto_dispatch, false);
  assert.equal(cp.truncated, true);
  assert.ok(new TextEncoder().encode(cp.body).byteLength <= 32768);
  assert.ok(capturedDispatch.headers["x-eos-signature"].startsWith("sha256="));
  assert.equal(capturedDispatch.headers["x-eos-signature"], capturedDispatch.headers["x-swarmcns-signature-256"]);
  console.log(JSON.stringify(capturedDispatch));
}}
""",
        encoding="utf-8",
    )

    proc = subprocess.run([node_bin, str(harness_js)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"Node worker harness failed:\nstderr={proc.stderr}\nstdout={proc.stdout}"

    dispatched = json.loads(proc.stdout.strip().splitlines()[-1])
    envelope = dispatched["body"]["client_payload"]["hmac_envelope"]
    ok_hmac, reason = cns_intake.verify_cloudflare_hmac_envelope(
        envelope["payload"].encode("utf-8"),
        signature_header=envelope["signature"],
        timestamp_header=envelope["timestamp"],
        nonce=envelope["nonce"],
        secret="hmac-shared-secret-xyz",
        now_ts=1765000010,
    )
    assert ok_hmac is True and reason == "ok"

    # Also verify signed payload feeds cleanly into cns_intake.create_intake_drop
    signed_obj = json.loads(envelope["payload"])
    repo = _init_eos_repo(tmp_path, "js_py_e2e_repo")
    drop = cns_intake.create_intake_drop(
        repo,
        title=signed_obj["subject"],
        body=signed_obj["body"],
        source_channel=signed_obj["source_channel"],
        sender=signed_obj["sender_email"],
        source_visibility=signed_obj["source_visibility"],
        source_ref=signed_obj["message_id"],
    )
    assert drop["ok"] is True
    assert drop["source_channel"] == "web_turnstile"
    assert drop["source_visibility"] == "private_email"
    assert drop["trust_tier"] == "untrusted_external"
    assert drop["auto_dispatch"] is False
