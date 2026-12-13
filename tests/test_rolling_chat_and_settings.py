"""Tests for v0.4.0 Rolling Phased Chat Archive, Multi-Provider Settings, and --with-starter installer."""

from __future__ import annotations

import http.client
import http.server
import json
import re
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for p in (str(FRAMEWORK), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import cns_chat_store
import cns_control
import cns_site
import epic
import install as installer


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "rolling_repo"
    repo.mkdir()
    (repo / ".git").mkdir()
    ep_dir = repo / "specs" / "EPIC_001_ROL"
    epic.init_epic(ep_dir, "EPIC_001_ROL", "Rolling Chat Epic", light=False, scope="Test rolling chat and providers.")
    ep = epic.load_epic(ep_dir)
    epic.new_card(ep, "S1-01", "Claimed worker card", "S1", scope="Locked card.", status="todo")
    epic.set_status(ep, "S1-01", "in_progress", "Worker started", agent="worker-alpha")
    epic.new_card(ep, "S1-02", "Unclaimed billing migration", "S1", scope="Migrate billing schema.", status="todo")
    epic.render_epic(ep)
    return repo


def _http_json(port: int, method: str, path: str, *, body: dict | None = None, headers: dict | None = None) -> tuple[int, dict]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    hdrs = dict(headers or {})
    raw = None
    if body is not None:
        raw = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    conn.request(method, path, body=raw, headers=hdrs)
    resp = conn.getresponse()
    data = json.loads(resp.read().decode("utf-8"))
    conn.close()
    return resp.status, data


def test_settings_never_assume_gemini_and_reject_raw_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(tmp_path / "global_eos_settings.json"))
    # Even if GEMINI_API_KEY is present in shell, default provider stays "local" unless explicitly chosen
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaFakeKeyShouldNotAutoActivate12345")
    monkeypatch.delenv("CNS_CHAT_PROVIDER", raising=False)
    repo = _make_repo(tmp_path)

    cfg = cns_chat_store.load_settings(repo)
    assert cfg["provider"] == "local"
    assert cfg["requires_key"] is False
    assert cfg["api_key_present"] is True

    # Saving OpenRouter globally persists env var name (not secret) and applies across repos
    saved = cns_chat_store.save_settings(
        repo,
        {
            "provider": "openrouter",
            "model": "anthropic/claude-sonnet-4",
            "base_url": "https://openrouter.ai/api/v1",
            "api_key_env": "OPENROUTER_API_KEY",
            "context_budget_tokens": 24000,
            "auto_rollover_ratio": 0.75,
        },
        scope="global",
    )
    assert saved["provider"] == "openrouter"
    assert saved["model"] == "anthropic/claude-sonnet-4"
    assert saved["source"] == "global"
    assert saved["context_budget_tokens"] == 24000

    # Repo override takes precedence over global default, and can be cleared back to global
    repo_saved = cns_chat_store.save_settings(
        repo,
        {"provider": "ollama", "model": "qwen2.5:14b", "base_url": "http://127.0.0.1:11434/v1", "api_key_env": ""},
        scope="repo",
    )
    assert repo_saved["provider"] == "ollama"
    assert repo_saved["source"] == "repo"
    assert repo_saved["has_repo_override"] is True

    cleared = cns_chat_store.save_settings(repo, {"provider": "local"}, scope="clear_repo")
    assert cleared["provider"] == "openrouter"
    assert cleared["source"] == "global"

    # Reject raw API key pasted into api_key_env
    with pytest.raises(ValueError, match="environment variable name"):
        cns_chat_store.save_settings(
            repo,
            {"provider": "openrouter", "api_key_env": "sk-or-v1-raw-secret-key"},
            scope="global",
        )

    # Reject non-loopback SSRF in detect_local_models
    with pytest.raises(ValueError, match="loopback"):
        cns_chat_store.detect_local_models("https://example.com/v1")


def test_rolling_chat_phases_auto_rollover_search_and_mock_openai_compat_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(tmp_path / "global_eos_settings.json"))
    monkeypatch.delenv("CNS_CHAT_PROVIDER", raising=False)
    repo = _make_repo(tmp_path)

    # Start a mock local OpenAI-compatible (Ollama/OpenRouter style) server
    mock_requests: list[dict] = []

    class _MockLLMHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_GET(self):
            if self.path == "/v1/models":
                body = json.dumps({"data": [{"id": "qwen2.5:14b"}, {"id": "llama3.3:70b"}]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.end_headers()

        def do_POST(self):
            if self.path == "/v1/chat/completions":
                n = int(self.headers.get("Content-Length") or "0")
                req_json = json.loads(self.rfile.read(n).decode("utf-8"))
                mock_requests.append(req_json)
                # Intentionally propose mutating CLAIMED card S1-01 AND a safe follow-on after S1-01
                # Server MUST strip the unsafe set_priority on S1-01 while keeping add_follow_on!
                llm_payload = {
                    "reply": "Checked live EOS state and past chat memory. Ready to queue a safe follow-on.",
                    "proposals": [
                        {
                            "action": "set_priority",
                            "label": "Unsafe edit on claimed card",
                            "summary": "Should be stripped by server",
                            "payload": {"epic_id": "EPIC_001_ROL", "card_id": "S1-01", "priority": 1},
                        },
                        {
                            "action": "add_follow_on",
                            "label": "Safe follow-on after S1-01",
                            "summary": "Add QA verification after S1-01",
                            "payload": {"epic_id": "EPIC_001_ROL", "after_card_id": "S1-01", "title": "QA after S1-01"},
                        },
                    ],
                }
                resp_body = json.dumps({
                    "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(llm_payload)}}]
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp_body)))
                self.end_headers()
                self.wfile.write(resp_body)
                return
            self.send_response(404)
            self.end_headers()

    llm_srv = http.server.HTTPServer(("127.0.0.1", 0), _MockLLMHandler)
    llm_port = llm_srv.server_address[1]
    llm_thread = threading.Thread(target=llm_srv.serve_forever, daemon=True)
    llm_thread.start()

    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True)
    port = server.server_address[1]
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()

    try:
        # Extract CSRF token from rendered page
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("GET", "/")
        html_doc = conn.getresponse().read().decode("utf-8")
        conn.close()
        m = re.search(r'"csrf_token":\s*"([^"]+)"', html_doc)
        assert m, "CSRF token missing from live HTML"
        csrf = {"X-SwarmCNS-CSRF": m.group(1), "Origin": f"http://127.0.0.1:{port}"}

        # 1. Detect local models against mock server
        st, det = _http_json(port, "GET", f"/api/settings/detect-models?base_url=http://127.0.0.1:{llm_port}/v1")
        assert st == 200 and det["ok"] is True
        assert "qwen2.5:14b" in det["models"]

        # 2. Save settings via API with small soft context budget (4000 tok, 50% rollover -> 2000 tok)
        st, saved = _http_json(
            port,
            "POST",
            "/api/settings",
            body={
                "provider": "ollama",
                "model": "qwen2.5:14b",
                "base_url": f"http://127.0.0.1:{llm_port}/v1",
                "api_key_env": "",
                "context_budget_tokens": 4000,
                "auto_rollover_ratio": 0.50,
                "scope": "repo",
            },
            headers=csrf,
        )
        assert st == 200 and saved["ok"] is True

        # 3. Send 3 turns (triggering auto-rollover into phase-002 because baseline 1800 + msgs >= 2000)
        st, r1 = _http_json(
            port,
            "POST",
            "/api/chat",
            body={"message": "We decided to prioritize the zebra billing migration after S1-01."},
            headers=csrf,
        )
        assert st == 200
        assert r1["provider"] == "ollama:qwen2.5:14b"
        # Server MUST strip unsafe claimed-card set_priority while preserving add_follow_on!
        assert [p["action"] for p in r1["proposals"]] == ["add_follow_on"]

        st, r2 = _http_json(port, "POST", "/api/chat", body={"message": "Also keep S1-02 scoped tightly."}, headers=csrf)
        assert st == 200
        st, r3 = _http_json(
            port,
            "POST",
            "/api/chat",
            body={"message": "Summarize our zebra billing constraints " + ("detail " * 80)},
            headers=csrf,
        )
        assert st == 200
        assert r3["rolled_over"] is True
        assert r3["previous_phase"] == "phase-001"
        assert r3["active_phase"] == "phase-002"
        assert (repo / ".eos-chat" / "sessions" / "phase-001.summary.md").is_file()

        # 4. Reload chat state -> persists on phase-002 and lists phase-001 as archived
        st, chat_state = _http_json(port, "GET", "/api/chat/state")
        assert st == 200
        assert chat_state["active_phase"] == "phase-002"
        assert len(chat_state["phases"]) == 2
        assert chat_state["phases"][0]["sealed_at"] is not None

        # 5. Cross-phase search finds "zebra" from archived phase-001
        st, search_res = _http_json(port, "GET", "/api/chat/search?q=zebra")
        assert st == 200
        assert any(h["phase_id"] == "phase-001" for h in search_res["hits"])

        # 6. Asking in phase-002 injects archived phase-001 summary + zebra hit into LLM context!
        st, r4 = _http_json(port, "POST", "/api/chat", body={"message": "What did we say about zebra billing?"}, headers=csrf)
        assert st == 200
        assert r4["archive_hits_used"] >= 1
        last_user_prompt = mock_requests[-1]["messages"][-1]["content"]
        assert "prior_chat_phase_summaries" in last_user_prompt
        assert "relevant_past_chat_excerpts" in last_user_prompt
        assert "zebra" in last_user_prompt.lower()

        # 7. Manual new phase seals phase-002 and creates phase-003
        st, np_res = _http_json(port, "POST", "/api/chat/new-phase", body={"reason": "Manual handoff"}, headers=csrf)
        assert st == 200 and np_res["created_new"] is True
        assert np_res["active_phase"] == "phase-003"
    finally:
        server.shutdown()
        server.server_close()
        llm_srv.shutdown()
        llm_srv.server_close()


def test_install_with_starter_creates_valid_onboarding_epic_without_dogfood_leak(tmp_path):
    dest = tmp_path / "fresh_user_repo"
    dest.mkdir()
    installer.install(dest, with_starter=True)

    assert (dest / "eos" / "epic.py").is_file()
    assert (dest / "eos" / "CNS_AGENT_RULES.md").is_file()
    assert (dest / "AGENTS.eos.example.md").is_file()
    assert (dest / "specs" / "CNS_HOME.md").is_file()
    starter_dir = dest / "specs" / "EPIC_000_EOS"
    assert starter_dir.is_dir()

    # EOS's own dogfooded specs (EPIC_001_EOS / EPIC_002_IDE) must NEVER leak into user installs!
    assert not (dest / "specs" / "EPIC_001_EOS").exists()
    assert not (dest / "specs" / "DEFERRED" / "EPIC_002_IDE").exists()

    # Starter epic passes strict validation cleanly
    ep = epic.load_epic(starter_dir)
    report = epic.validate(ep, strict=True)
    assert report.errors == [], f"Starter epic validation errors: {report.errors}"
    cards, _ = epic.load_cards(ep)
    assert sorted(cards.keys()) == ["S1-01", "S1-02", "S2-01", "S2-02"]
    assert [c.id for c in epic.ready_cards(cards)] == ["S1-01"]
