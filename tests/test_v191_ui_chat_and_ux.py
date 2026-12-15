"""Comprehensive unit, negative-path, and Node DOM tests for S2-03 (EOS v1.9.1 UX, Chat, Policy Studio, i18n/RTL & LLM HTTP)."""
from __future__ import annotations

import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
ASSETS_DIR = FRAMEWORK / "site_assets"
I18N_DIR = ASSETS_DIR / "i18n"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import epic as epic_mod  # noqa: E402
import cns_control  # noqa: E402
import cns_human_wait  # noqa: E402
import cns_site  # noqa: E402
import cns_top  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _init_git_repo(tmp_path: Path, name: str = "ux-repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / "eos").mkdir(exist_ok=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        f"repo_id: {name}\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init")
    return repo


def _create_epic_with_cards(repo: Path, epic_id: str = "EPIC_001_UXT") -> Any:
    ep_dir = repo / "specs" / epic_id
    epic_mod.init_epic(ep_dir, epic_id, "UX Hardening Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)
    for cid, title in (("S1-01", "First UX task"), ("S1-02", "Second lifecycle task")):
        card_path = ep.work / f"{cid}.md"
        card_path.write_text(
            f"---\nid: {cid}\ntitle: {title}\nstage: S1\nstatus: todo\nowns_paths:\n  - framework/site_assets/app.js\n---\n\n"
            f"## Scope\nImplement {cid}.\n\n## Acceptance\n- Verified.\n",
            encoding="utf-8",
        )
    return ep


def _http_call(
    srv: Any,
    method: str,
    path: str,
    *,
    headers: dict[str, str] | None = None,
    body_bytes: bytes | None = None,
    body_json: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    host, port = srv.server_address[:2]
    conn = http.client.HTTPConnection(host, port, timeout=5)
    hdrs = dict(headers or {})
    raw: bytes | None = body_bytes
    if body_json is not None:
        raw = json.dumps(body_json).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    if raw is not None:
        hdrs.setdefault("Content-Length", str(len(raw)))
    try:
        try:
            conn.request(method, path, body=raw, headers=hdrs)
        except (ConnectionResetError, BrokenPipeError):
            # Server may legitimately reject oversized Content-Length with 413 and close before sendall finishes.
            pass
        resp = conn.getresponse()
        data = resp.read().decode("utf-8", errors="replace")
        try:
            return resp.status, json.loads(data)
        except json.JSONDecodeError:
            return resp.status, data
    finally:
        conn.close()


class _FakeResp:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> "_FakeResp":
        return self

    def __exit__(self, *args: Any) -> bool:
        return False


# ---------------------------------------------------------------------------
# 1. cns_control.py LLM HTTP Client & $0 Local Assistant Counts
# ---------------------------------------------------------------------------


def test_cns_control_openai_compat_headers_reasoning_and_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[dict[str, Any]] = []

    class _FakeOpener:
        def open(self, req: Any, timeout: int = 0) -> _FakeResp:
            captured.append({
                "url": req.full_url,
                "headers": {k.lower(): v for k, v in req.header_items()},
                "body": json.loads(req.data.decode("utf-8")),
                "timeout": timeout,
            })
            return _FakeResp({"choices": [{"finish_reason": "stop", "message": {"content": '{"reply":"ok","proposals":[]}'}}]})

    monkeypatch.setenv("GROQ_API_KEY", "test-groq-token")
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-token")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-deepseek-token")
    monkeypatch.setenv("XAI_API_KEY", "test-xai-token")
    monkeypatch.setenv("MISTRAL_API_KEY", "test-mistral-token")

    with patch("urllib.request.build_opener", return_value=_FakeOpener()):
        for prov, expected_url in (
            ("groq", "https://api.groq.com/openai/v1/chat/completions"),
            ("xai", "https://api.x.ai/v1/chat/completions"),
            ("deepseek", "https://api.deepseek.com/v1/chat/completions"),
            ("mistral", "https://api.mistral.ai/v1/chat/completions"),
        ):
            txt, err = cns_control._call_openai_compat_provider({"provider": prov}, "{}", "hello", [])
            assert err == "" and txt is not None
            last = captured[-1]
            assert last["url"] == expected_url
            assert last["headers"].get("user-agent", "").startswith("EOS/")
            assert last["timeout"] >= 60

        # Reasoning model (o3-mini, gpt-5) uses max_completion_tokens and omits temperature
        txt_r, err_r = cns_control._call_openai_compat_provider(
            {"provider": "openai", "model": "o3-mini", "base_url": "https://api.openai.com/v1", "api_key_env": "OPENAI_API_KEY", "requires_key": True},
            "{}",
            "analyze",
            [],
        )
        assert err_r == "" and txt_r is not None
        r_body = captured[-1]["body"]
        assert "max_completion_tokens" in r_body and "max_tokens" not in r_body
        assert "temperature" not in r_body
        assert "response_format" not in r_body


def test_cns_control_gemini_quoting_thinking_budget_and_http_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[dict[str, Any]] = []

    def _fake_urlopen(req: Any, timeout: int = 0) -> _FakeResp:
        captured.append({
            "url": req.full_url,
            "headers": {k.lower(): v for k, v in req.header_items()},
            "body": json.loads(req.data.decode("utf-8")),
            "timeout": timeout,
        })
        return _FakeResp({
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"reply":"ok","proposals":[]}'}]}}]
        })

    monkeypatch.setenv("GEMINI_API_KEY", "test-gem-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-ant-key")

    with patch("urllib.request.urlopen", side_effect=_fake_urlopen):
        txt, err = cns_control._call_gemini_provider(
            {"provider": "gemini", "model": "models/gemini-2.5-flash"},
            "{}",
            "status?",
            [{"role": "assistant", "text": "stale"}, {"role": "user", "text": "q1"}, {"role": "user", "text": "q2"}],
        )
        assert err == "" and txt is not None
        req_rec = captured[-1]
        assert "models%2Fgemini-2.5-flash:generateContent" in req_rec["url"]
        assert req_rec["headers"].get("user-agent", "").startswith("EOS/")
        gen_cfg = req_rec["body"]["generationConfig"]
        assert gen_cfg["maxOutputTokens"] >= 16384
        assert gen_cfg.get("thinkingConfig", {}).get("thinkingBudget") == 2048
        # Role alternation merges consecutive user turns while preserving fenced prior assistant turn
        roles = [c["role"] for c in req_rec["body"]["contents"]]
        assert roles == ["model", "user"]

    # HTTPError 429 & 5xx & MAX_TOKENS truncation surface details clearly (never masked)
    http_429 = urllib.error.HTTPError(
        "https://api.openai.com/v1/chat/completions",
        429,
        "Too Many Requests",
        {},  # type: ignore[arg-type]
        io.BytesIO(json.dumps({"error": {"message": "Rate limit exceeded for tokens"}}).encode("utf-8")),
    )
    with patch("urllib.request.urlopen", side_effect=http_429):
        txt_err, err_msg = cns_control._call_gemini_provider({"provider": "gemini", "model": "gemini-2.5-flash"}, "{}", "hi", [])
        assert txt_err is None
        assert "HTTP 429" in err_msg and "Rate limit exceeded" in err_msg

    http_502 = urllib.error.HTTPError(
        "https://api.anthropic.com/v1/messages",
        502,
        "Bad Gateway",
        {},  # type: ignore[arg-type]
        io.BytesIO(b"upstream overloaded"),
    )
    with patch("urllib.request.urlopen", side_effect=http_502):
        txt_a, err_a = cns_control._call_anthropic_provider({"provider": "anthropic"}, "{}", "hi", [])
        assert txt_a is None
        assert "HTTP 502" in err_a and "upstream overloaded" in err_a

    with patch("urllib.request.urlopen", return_value=_FakeResp({"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": '{"rep'}]}}]})):
        txt_t, err_t = cns_control._call_gemini_provider({"provider": "gemini", "model": "gemini-2.5-flash"}, "{}", "hi", [])
        assert txt_t is None and "MAX_TOKENS" in err_t


def test_cns_control_assistant_counts_refreshed(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    _create_epic_with_cards(repo)
    snap = cns_site.site_snapshot(repo, exclude_private=False, epic_mod=epic_mod)
    res_new = cns_control.handle_chat_message(repo, snap, "What's new in EOS?", writable=False)
    assert "28 templates" in res_new["reply"]
    assert "24 blueprints" in res_new["reply"]
    assert "46 operational handbooks" in res_new["reply"]

    res_des = cns_control.handle_chat_message(repo, snap, "Tell me about /cns-design", writable=False)
    assert "28 templates" in res_des["reply"]
    assert "24 blueprints" in res_des["reply"]
    assert "46 operational handbooks" in res_des["reply"]


# ---------------------------------------------------------------------------
# 2. cns_site.py HTTP Policy Studio, Settings, Security & Lifecycle Endpoints
# ---------------------------------------------------------------------------


def test_cns_site_policy_studio_prompt_settings_env_and_security_guards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_git_repo(tmp_path)
    ep = _create_epic_with_cards(repo)
    cns_human_wait.request_human_wait(
        repo,
        ep.name,
        "S1-01",
        awaiting_kind="permission",
        reason="Grant GitHub token",
        actor="agent-a",
    )

    monkeypatch.setenv("OPENAI_API_KEY", "sk-dummy-test-value-not-real")
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}
    try:
        # 1. Policy Studio wizard honors prompt (daily cap, mode, tier, preset, /help)
        st, wiz = _http_call(
            srv,
            "POST",
            "/api/governance/policy-studio",
            headers=hdrs,
            body_json={
                "mode": "wizard",
                "answers": {"team": "solo-builder", "safety_mode": "shadow", "self_improvement_tier": "L1"},
                "daily_cap_usd": 25,
                "prompt": "Lower daily cap to $10 and switch to enforced L2",
            },
        )
        assert st == 200 and wiz["ok"] is True
        assert wiz["source"] == "deterministic_zero_cost"
        assert wiz["policy"]["daily_cap_usd"] == 10.0
        assert wiz["policy"]["enforcement_mode"] == "enforced"
        assert wiz["policy"]["self_improvement_tier"] == "L2"
        assert "daily_cap_usd -> $10" in wiz["explanation"]

        st_help, wiz_help = _http_call(
            srv,
            "POST",
            "/api/governance/policy-studio",
            headers=hdrs,
            body_json={"mode": "wizard", "prompt": "/help"},
        )
        assert st_help == 200 and "Supported Policy Studio commands" in wiz_help["explanation"]

        # 2. Simulate returns simulation.results
        st_sim, sim = _http_call(srv, "POST", "/api/governance/policy-studio", headers=hdrs, body_json={"mode": "simulate"})
        assert st_sim == 200 and len(sim["simulation"]["results"]) >= 3

        # 3. GET /api/settings returns env_presence without leaking raw key
        st_set, settings = _http_call(srv, "GET", "/api/settings")
        assert st_set == 200
        assert settings["env_presence"]["OPENAI_API_KEY"] is True
        assert "sk-dummy-test-value-not-real" not in json.dumps(settings)

        # 4. Negative paths: 413 oversized body, 400 malformed JSON, 403 bad Host, 403 bad CSRF
        st_400, err_400 = _http_call(srv, "POST", "/api/card/resume-human", headers=hdrs, body_bytes=b"{bad json")
        assert st_400 == 400 and err_400["error"]

        st_403_host, _ = _http_call(
            srv,
            "POST",
            "/api/card/resume-human",
            headers={"Host": "evil.example:8765", **hdrs},
            body_json={"epic_id": ep.name, "card_id": "S1-01"},
        )
        assert st_403_host == 403

        st_403_csrf, _ = _http_call(
            srv,
            "POST",
            "/api/card/resume-human",
            headers={"X-SwarmCNS-CSRF": "wrong"},
            body_json={"epic_id": ep.name, "card_id": "S1-01"},
        )
        assert st_403_csrf == 403

        # Oversized body (> MAX_POST_BYTES) -> 413
        oversized = b'{"x":"' + (b"a" * (cns_site.MAX_POST_BYTES + 32)) + b'"}'
        st_413, err_413 = _http_call(
            srv,
            "POST",
            "/api/card/resume-human",
            headers=hdrs,
            body_bytes=oversized,
        )
        assert st_413 == 413 and err_413["error"] == "payload_too_large"

        # 5. Singular /api/card/resume-human alias works & resumes card cleanly
        st_res, res_data = _http_call(
            srv,
            "POST",
            "/api/card/resume-human",
            headers=hdrs,
            body_json={"epic_id": ep.name, "card_id": "S1-01", "note": "Granted via test"},
        )
        assert st_res == 200 and res_data["ok"] is True

        # 6. Archive / Trash / Restore / Purge lifecycle roundtrip
        assert _http_call(srv, "POST", "/api/cards/archive", headers=hdrs, body_json={"epic_id": ep.name, "card_id": "S1-02"})[0] == 200
        assert _http_call(srv, "POST", "/api/cards/unarchive", headers=hdrs, body_json={"epic_id": ep.name, "card_id": "S1-02"})[0] == 200
        assert _http_call(srv, "POST", "/api/cards/trash", headers=hdrs, body_json={"epic_id": ep.name, "card_id": "S1-02"})[0] == 200
        assert _http_call(srv, "POST", "/api/cards/purge", headers=hdrs, body_json={"epic_id": ep.name, "card_id": "S1-02", "confirm_purge": False})[0] == 400
        assert _http_call(srv, "POST", "/api/cards/purge", headers=hdrs, body_json={"epic_id": ep.name, "card_id": "S1-02", "confirm_purge": True})[0] == 200
    finally:
        srv.shutdown()
        srv.server_close()


def test_cns_site_rejects_non_loopback_bind(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    with pytest.raises(ValueError, match="loopback"):
        cns_site.create_live_server(repo, host="0.0.0.0", port=0, writable=False, epic_mod=epic_mod)


# ---------------------------------------------------------------------------
# 3. cns_top.py Empty-Repo Onboarding Banner
# ---------------------------------------------------------------------------


def test_cns_top_empty_repo_shows_onboarding_hint(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    snap = cns_top.collect_top_snapshot(repo, force=True)
    rendered = cns_top.render_plain_snapshot(snap, width=100, no_color=True)
    assert "Onboarding: No EOS epics found" in rendered
    assert "eos init" in rendered


# ---------------------------------------------------------------------------
# 4. CSS RTL / Mobile & Frontend Node VM Checks (Policy Studio, Settings, Onboarding)
# ---------------------------------------------------------------------------


def test_styles_css_zero_text_align_left_and_mobile_breakpoints() -> None:
    css = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    for sel in (
        ".path-chip",
        ".proof-cmd-row",
        ".wt-sha-code",
        ".finops-model-name",
        ".finops-cli-snippet",
        ".finops-share-preview",
        ".recall-bridge-line",
    ):
        m = re.search(rf"{re.escape(sel)}\s*\{{[^}}]*\}}", css)
        assert m is not None, f"Missing CSS block for {sel}"
        assert "text-align: left" not in m.group(0), f"Unflipped physical text-align: left in {sel}"
    assert "@media (max-width: 720px)" in css
    assert "max-width: 92vw !important" in css
    assert ".chat-drawer" in css


def test_frontend_node_vm_policy_studio_sim_settings_badge_and_onboarding() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary not installed")
    script = f"""
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");
const en = JSON.parse(fs.readFileSync({json.dumps(str(I18N_DIR / "en.json"))}, "utf8"));
const code = fs.readFileSync({json.dumps(str(ASSETS_DIR / "app.js"))}, "utf8");
const ctx = {{
  window: {{
    __EOS_SNAPSHOT__: {{
      meta: {{ repo_id: "ux", repo_name: "ux", counts: {{ epics: 1, done: 0 }}, enabled_modules: [], autopilot_enabled: false, governance_configured: false }},
      epics: [{{ id: "EPIC_001_UXT", title: "Starter", health: "active" }}],
      streams: [], items: [], decisions: [],
    }},
    __EOS_RUNTIME__: {{
      writable: true,
      governance_configured: false,
      autopilot_enabled: false,
      governance_setup_api: "/api/governance/setup",
      governance_policy_studio_api: "/api/governance/policy-studio",
      settings_api: "/api/settings",
    }},
    __EOS_I18N_EN__: en,
  }},
  module: {{ exports: {{}} }},
}};
ctx.global = ctx;
vm.runInNewContext(code, ctx);
const api = ctx.module.exports;

// 1. Policy Studio renders state.policyStudioSim and replaces govSaveGuidelinesBtn with govSaveDialsBtn
api.state.governanceData = {{
  mandate_epoch: 3,
  templates: [{{ id: "solo-builder", name: "Solo Builder", description: "Solo guardrails", dials: {{ daily_cap_usd: 25 }} }}],
  effective_governance: {{ preset: "solo-builder", enforcement_mode: "shadow", self_improvement_tier: "L1", dials: {{ daily_cap_usd: 25 }} }},
  proposals: [],
  decisions: [],
  constitution: {{ yaml: {{ articles: [{{ id: "I", title: "Human Ownership" }}] }} }},
}};
api.state.govAdvancedOpen = true;
api.state.policyStudioSim = {{
  ok: true,
  results: [
    {{ id: "constitution-edit", verdict: "allow", gate_decision: "deny_constitutional_or_layer0_wall", constitutional_wall: true, matched_rule_ids: ["R-CONST"] }},
    {{ id: "read-only-status", verdict: "allow", gate_decision: "execute_allowed", constitutional_wall: false, matched_rule_ids: [] }},
  ],
}};
const govHtml = api.renderGovernanceStudioHtml();
assert(govHtml.includes("govSimResultsPanel"), "policyStudioSim panel must render");
assert(govHtml.includes("constitution-edit") && govHtml.includes("R-CONST"), "sim results rows must render");
assert(govHtml.includes('<span class="pill pill-danger">deny</span>'), "constitutional wall deny must render red deny pill even when L2 rule verdict is allow");
assert(govHtml.includes("govSaveDialsBtn"), "govSaveDialsBtn must be present");
assert(!govHtml.includes("govSaveGuidelinesBtn"), "redundant govSaveGuidelinesBtn must be removed");
assert(govHtml.includes('<details id="govAdvancedDetails"') && govHtml.includes('open'), "govAdvancedOpen preserved");

// 2. Plain-English en.json jargon softened
assert(!en["recall.group_rejected_negative_memory"].includes("Negative Memory"));
assert(!en["recall.no_decay_label"].includes("--no-decay"));
assert(!en["worktree.split_brain_badge"].includes("Split-Brain"));
console.log(JSON.stringify({{ ok: true }}));
"""
    proc = subprocess.run([node, "-"], input=script, cwd=str(ROOT), capture_output=True, text=True, check=True)
    assert json.loads(proc.stdout.strip())["ok"] is True


def test_frontend_node_dom_settings_badge_onboarding_and_zerotax() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary not installed")
    script = f"""
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");
const en = JSON.parse(fs.readFileSync({json.dumps(str(I18N_DIR / "en.json"))}, "utf8"));
const localesMeta = JSON.parse(fs.readFileSync({json.dumps(str(I18N_DIR / "locales.json"))}, "utf8"));
const code = fs.readFileSync({json.dumps(str(ASSETS_DIR / "app.js"))}, "utf8");
const byId = new Map();
function makeEl(tag, id) {{
  let html = "";
  const listeners = {{}};
  const el = {{
    tagName: tag.toUpperCase(),
    id: id || "",
    value: "",
    textContent: "",
    hidden: false,
    open: false,
    children: [],
    attrs: {{}},
    dataset: {{}},
    style: {{}},
    classList: {{ add() {{}}, remove() {{}}, toggle() {{}}, contains() {{ return false; }} }},
    get innerHTML() {{ return html; }},
    set innerHTML(v) {{
      html = String(v || "");
      for (const m of html.matchAll(/\\bid="([^"]+)"/g)) {{
        if (!byId.has(m[1])) makeEl("div", m[1]);
      }}
    }},
    setAttribute(k, v) {{ this.attrs[k] = String(v); }},
    getAttribute(k) {{ return this.attrs[k] || null; }},
    appendChild(c) {{ this.children.push(c); if (c.id) byId.set(c.id, c); return c; }},
    removeChild(c) {{ this.children = this.children.filter((x) => x !== c); }},
    addEventListener(ev, fn) {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    dispatchEvent(ev) {{ for (const fn of (listeners[ev.type] || [])) fn(ev); }},
    closest() {{ return null; }},
    querySelector(sel) {{ return typeof sel === "string" && sel.startsWith("#") ? (byId.get(sel.slice(1)) || null) : null; }},
    querySelectorAll() {{ return []; }},
    showModal() {{ this.open = true; }},
    close() {{ this.open = false; }},
  }};
  if (id) byId.set(id, el);
  return el;
}}
for (const id of [
  "repoTitle", "repoMeta", "count-kanban", "count-epics", "count-graphs", "count-audit", "count-chronology",
  "globalSearch", "globalSearchClear", "globalSearchKbd", "refreshBtn", "autoRefreshWrap", "autoRefreshChk",
  "quickAddBtn", "alertsToggleBtn", "settingsBtn", "chatToggleBtn", "chatCloseBtn", "chatForm", "chatInput",
  "chatFabWrap", "chatFabBtn", "chatFabHideBtn", "inspectorDialog", "inspectorTitle", "inspectorBadges",
  "inspectorBody", "cmdPalette", "cmdPaletteInput", "cmdPaletteList", "cmdPaletteBtn", "exportMenuWrap",
  "exportMenuBtn", "exportDropdown", "toastStack", "topInboxBtn", "topInboxUnreadBadge",
  "portfolioControlsWrap", "portfolioRepoSelect", "portfolioDrawerBtn", "portfolioCountBadge",
  "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner", "readonlyModeBanner",
  "panel-overview", "panel-kanban", "panel-epics", "panel-graphs", "panel-audit", "panel-chronology",
  "recallBody", "recallSummary"
]) makeEl("div", id);

const ctx = {{
  document: {{
    documentElement: {{ setAttribute() {{}}, lang: "en", dir: "ltr" }},
    body: makeEl("body", ""),
    getElementById(id) {{ return byId.get(id) || null; }},
    querySelector() {{ return null; }},
    querySelectorAll() {{ return []; }},
    createElement(tag) {{ return makeEl(tag, ""); }},
    createTextNode(t) {{ return {{ textContent: String(t) }}; }},
    addEventListener() {{}},
  }},
  window: {{
    innerWidth: 1280,
    location: {{ hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/", port: "8765" }},
    history: {{ replaceState() {{}} }},
    localStorage: {{ getItem: () => null, setItem() {{}}, removeItem() {{}} }},
    sessionStorage: {{ getItem: () => null, setItem() {{}}, removeItem() {{}} }},
    matchMedia: () => ({{ matches: false, addEventListener() {{}} }}),
    addEventListener() {{}},
    __EOS_SNAPSHOT__: {{
      meta: {{ repo_id: "ux", repo_name: "ux", counts: {{ epics: 1, done: 0 }}, enabled_modules: [], autopilot_enabled: false, governance_configured: false }},
      epics: [{{ id: "EPIC_001_UXT", title: "Starter", health: "active" }}],
      streams: [], items: [], decisions: [],
    }},
    __EOS_LIVE_API__: "/api/snapshot.json",
    __EOS_RUNTIME__: {{
      live_api: "/api/snapshot.json",
      writable: false,
      governance_configured: false,
      autopilot_enabled: false,
      settings_api: "/api/settings",
    }},
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: en,
  }},
  navigator: {{ languages: ["en-US"] }},
  HTMLDialogElement: {{ prototype: {{ closedBy: true }} }},
  setInterval() {{ return 1; }},
  clearInterval() {{}},
  setTimeout(fn) {{ return 1; }},
  clearTimeout() {{}},
  fetch: async () => ({{
    ok: true,
    json: async () => ({{
      provider: "local",
      model: "eos-local",
      base_url: "",
      api_key_env: "",
      requires_key: false,
      api_key_present: false,
      source: "local",
      env_presence: {{ OPENAI_API_KEY: true, ANTHROPIC_API_KEY: false }},
      providers: [
        {{ id: "local", label: "Local", requires_key: false, default_model: "eos-local", default_base_url: "", default_api_key_env: "" }},
        {{ id: "openai", label: "OpenAI", requires_key: true, default_model: "gpt-4.1-mini", default_base_url: "https://api.openai.com/v1", default_api_key_env: "OPENAI_API_KEY" }},
        {{ id: "anthropic", label: "Anthropic", requires_key: true, default_model: "claude-sonnet-4-20250514", default_base_url: "https://api.anthropic.com/v1", default_api_key_env: "ANTHROPIC_API_KEY" }},
      ],
    }}),
  }}),
  module: {{ exports: {{}} }},
}};
ctx.global = ctx;
vm.runInNewContext(code, ctx);
const api = ctx.module.exports;

(async () => {{
  // 1. Read-only banner shows when LIVE_API && !writable
  api.renderReadonlyModeBanner();
  const roBanner = byId.get("readonlyModeBanner");
  assert(roBanner.hidden === false, "readonlyModeBanner should be visible in read-only live mode");

  // 2. Overview starter onboarding card renders
  api.renderOverview();
  assert(byId.get("panel-overview").innerHTML.includes("overviewOnboardingCard"), "starter onboarding card must render");

  // 3. Zero-Tax preview card on Autopilot & Policy (Off)
  api.state.auditSubView = "governance";
  api.renderAudit();
  assert(byId.get("panel-audit").innerHTML.includes("govZeroTaxOptInCard"), "Zero-Tax opt-in preview must render before opt-in");
  assert(!byId.get("panel-audit").innerHTML.includes("govActivateSetupBtn"), "4-panel studio must stay hidden before opt-in");

  // 4. Settings #settingsKeyBadge updates live on provider change + raw-key warning
  await api.openSettingsModal();
  const provSel = byId.get("settingsProviderSelect");
  const keyInput = byId.get("settingsKeyEnvInput");
  const keyBadge = byId.get("settingsKeyBadge");
  assert(keyBadge.innerHTML.includes(en["settings.no_key_required"]), "initial badge should be no_key_required");

  provSel.value = "openai";
  provSel.dispatchEvent({{ type: "change" }});
  assert(!keyBadge.innerHTML.includes(en["settings.no_key_required"]), "badge must not stay stuck on no_key_required");
  assert(keyBadge.innerHTML.includes("OPENAI_API_KEY"), "badge must update to OPENAI_API_KEY status");

  provSel.value = "anthropic";
  provSel.dispatchEvent({{ type: "change" }});
  assert(keyBadge.innerHTML.includes("ANTHROPIC_API_KEY") && keyBadge.innerHTML.includes("pill-held"), "missing env var badge must show pill-held");

  keyInput.value = "sk-live-secret-12345";
  keyInput.dispatchEvent({{ type: "input" }});
  assert(keyBadge.innerHTML.includes("pill-danger"), "pasting raw sk- secret must trigger danger warning");

  console.log(JSON.stringify({{ ok: true }}));
}})();
"""
    proc = subprocess.run([node, "-"], input=script, cwd=str(ROOT), capture_output=True, text=True, check=True)
    assert json.loads(proc.stdout.strip())["ok"] is True

