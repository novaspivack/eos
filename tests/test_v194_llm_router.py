"""Comprehensive tests for EPIC_033_GOV S1-04: Unified Per-Task Model Router & IDE-31 Advisory."""

from __future__ import annotations

import ast
import io
import itertools
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
import urllib.error
import urllib.request
from typing import Any
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for p in (FRAMEWORK, SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import eos_autopilot_kernel  # noqa: E402
import eos_chat_store  # noqa: E402
import eos_control  # noqa: E402
import eos_device  # noqa: E402
import eos_email_cos  # noqa: E402
import eos_finops  # noqa: E402
import eos_init  # noqa: E402
import eos_llm_router  # noqa: E402
import eos_mandates  # noqa: E402
import eos_mcp  # noqa: E402
import eos_orchestrator  # noqa: E402
import eos_privacy  # noqa: E402
import eos_reflex  # noqa: E402
import eos_remote_transport  # noqa: E402
import eos_secret_patterns  # noqa: E402
import eos_trust  # noqa: E402
import epic  # noqa: E402
import install as install_mod  # noqa: E402


def _init_git_repo(repo_root: Path) -> Path:
    repo = repo_root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test User"], check=True)
    install_mod.install(repo, with_starter=True)
    return repo


class _FakeHttpResp:
    def __init__(self, payload: dict[str, Any] | bytes, *, status: int = 200) -> None:
        self._raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self, amt: int = -1) -> bytes:
        return self._raw if amt < 0 else self._raw[:amt]

    def __enter__(self) -> "_FakeHttpResp":
        return self

    def __exit__(self, *args: Any) -> bool:
        return False


def _mock_public_dns(monkeypatch: pytest.MonkeyPatch, ip: str = "93.184.216.34") -> None:
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET

    def _fake_getaddrinfo(host: str, port: Any, *args: Any, **kwargs: Any) -> list[Any]:
        return [(family, socket.SOCK_STREAM, 6, "", (ip, int(port or 443)))]

    monkeypatch.setattr(eos_llm_router.socket, "getaddrinfo", _fake_getaddrinfo)


# ---------------------------------------------------------------------------
# 1. Provider Catalog Sync, Config Layering, Worktree Resolution & Zero-Key Echo
# ---------------------------------------------------------------------------


def test_12_providers_synced_and_eos_control_deduplicated() -> None:
    assert len(eos_llm_router.PROVIDER_CATALOG) == 12
    assert eos_llm_router.PROVIDER_CATALOG is eos_chat_store.PROVIDER_CATALOG
    assert eos_llm_router.PROVIDER_MAP["mistral"]["default_model"] == "mistral-small-latest"
    assert not hasattr(eos_control, "_OPENAI_COMPAT_PROVIDER_DEFAULTS")

    ctrl_src = (FRAMEWORK / "eos_control.py").read_text(encoding="utf-8")
    tree = ast.parse(ctrl_src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name != "urllib.request"


def test_config_layering_legacy_compat_worktree_and_zero_key_echo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EOS_GLOBAL_SETTINGS_PATH", str(tmp_path / "global_settings.json"))
    monkeypatch.delenv("EOS_CHAT_PROVIDER", raising=False)
    monkeypatch.delenv("EOS_ROUTER_PROFILE", raising=False)

    repo = _init_git_repo(tmp_path)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "README.md"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)

    wt = tmp_path / "wt_branch"
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "-b", "feat/router", str(wt)], check=True)

    # Default is $0 built-in local
    cfg0 = eos_llm_router.load_effective_models_config(wt)
    assert cfg0["selected_profile"] == "local_default"
    assert cfg0["selected_profile_config"]["provider"] == "local"
    assert cfg0["selected_profile_config"]["cost_tier"] == "zero"

    # Legacy global ~/.eos/settings.json flat keys layer into dashboard_chat
    (tmp_path / "global_settings.json").write_text(
        json.dumps(
            {
                "provider": "openrouter",
                "model": "openai/gpt-4.1-mini",
                "api_key_env": "OPENROUTER_API_KEY",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-supersecret1234567890abcdef")
    cfg_global = eos_llm_router.load_effective_models_config(wt)
    assert cfg_global["selected_profile"] == "legacy_default"
    assert cfg_global["selected_profile_config"]["provider"] == "openrouter"
    assert cfg_global["selected_profile_config"]["api_key_present"] is True

    # Saving models.json from worktree writes 0o600 under primary repo root .eos-local/models.json
    saved = eos_llm_router.save_models_config(
        wt,
        {
            "profiles": {
                "fast_or": {
                    "provider": "openrouter",
                    "model": "anthropic/claude-sonnet-4",
                    "api_key_env": "OPENROUTER_API_KEY",
                    "data_collection": "deny",
                }
            },
            "surfaces": {"email_cos": {"profile": "fast_or", "fallbacks": ["local_default"]}},
        },
    )
    models_file = repo / ".eos-local" / "models.json"
    assert models_file.is_file()
    assert not (wt / ".eos-local" / "models.json").exists()
    assert stat.S_IMODE(models_file.stat().st_mode) == 0o600
    raw_text = models_file.read_text(encoding="utf-8")
    assert "sk-or-v1-supersecret" not in raw_text
    assert "sk-or-v1-supersecret" not in json.dumps(saved)
    assert "sk-or-v1-supersecret" not in json.dumps(eos_llm_router.summarize_models_status(wt))

    # Raw secrets in api_key_env or api_key field are rejected
    with pytest.raises(eos_llm_router.LlmRouterConfigError):
        eos_llm_router.save_models_config(
            repo,
            {"profiles": {"bad": {"provider": "groq", "api_key_env": "gsk_rawsecretkey123456789012"}}},
        )
    with pytest.raises(eos_llm_router.LlmRouterConfigError):
        eos_llm_router.save_models_config(
            repo,
            {"profiles": {"bad2": {"provider": "openai", "api_key": "sk-proj-rawsecret1234567890"}}},
        )


# ---------------------------------------------------------------------------
# 2. 256-State Gate, OpenRouter Headers/Cost, Fallback Chains & Anti-Escalation
# ---------------------------------------------------------------------------


def test_evaluate_model_routing_budget_gate_all_256_states() -> None:
    seen_decisions: set[str] = set()
    for (
        provider_configured,
        is_paid_provider,
        within_budget_caps,
        card_override_allowed,
        verifier_family_ok,
        fallback_tier_allowed,
        circuit_breaker_closed,
        not_truncated_max_tokens,
    ) in itertools.product((False, True), repeat=8):
        dec = eos_llm_router.evaluate_model_routing_budget_gate(
            provider_configured=provider_configured,
            is_paid_provider=is_paid_provider,
            within_budget_caps=within_budget_caps,
            card_override_allowed=card_override_allowed,
            verifier_family_ok=verifier_family_ok,
            fallback_tier_allowed=fallback_tier_allowed,
            circuit_breaker_closed=circuit_breaker_closed,
            not_truncated_max_tokens=not_truncated_max_tokens,
        )
        assert dec in eos_llm_router.MODEL_ROUTING_BUDGET_GATE_DECISIONS
        seen_decisions.add(dec)

        if not provider_configured:
            assert dec != "allow_paid_call"
        if is_paid_provider and not within_budget_caps:
            assert dec != "allow_paid_call"
        if not verifier_family_ok:
            assert dec not in ("allow_paid_call", "allow_zero_cost_call")
        if not fallback_tier_allowed:
            assert dec not in ("allow_paid_call", "allow_zero_cost_call")
        if not not_truncated_max_tokens:
            assert dec not in ("allow_paid_call", "allow_zero_cost_call")
        if not card_override_allowed:
            assert dec == "deny_untrusted_card_override"

        expected_allow_paid = all(
            (
                provider_configured,
                is_paid_provider,
                within_budget_caps,
                card_override_allowed,
                verifier_family_ok,
                fallback_tier_allowed,
                circuit_breaker_closed,
                not_truncated_max_tokens,
            )
        )
        assert (dec == "allow_paid_call") is expected_allow_paid

    assert seen_decisions == set(eos_llm_router.MODEL_ROUTING_BUDGET_GATE_DECISIONS)


def test_openrouter_headers_explicit_cost_and_finops_recording(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    eos_llm_router.reset_circuit_breakers()
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-testkey1234567890abcdef")
    repo = _init_git_repo(tmp_path)

    eos_llm_router.save_models_config(
        repo,
        {
            "profiles": {
                "or_claude": {
                    "provider": "openrouter",
                    "model": "anthropic/claude-sonnet-4",
                    "api_key_env": "OPENROUTER_API_KEY",
                    "data_collection": "deny",
                }
            },
            "surfaces": {"dashboard_chat": {"profile": "or_claude", "fallbacks": []}},
        },
    )

    captured: list[dict[str, Any]] = []

    class _FakeOpener:
        def open(self, req: Any, timeout: int = 0) -> _FakeHttpResp:
            captured.append(
                {
                    "url": req.full_url,
                    "headers": {k.lower(): v for k, v in req.header_items()},
                    "body": json.loads(req.data.decode("utf-8")),
                }
            )
            return _FakeHttpResp(
                {
                    "choices": [{"finish_reason": "stop", "message": {"content": "Router reply OK"}}],
                    "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150, "cost": 0.0042},
                }
            )

    with patch("urllib.request.build_opener", return_value=_FakeOpener()):
        res = eos_llm_router.route_llm_call(
            repo,
            surface="dashboard_chat",
            prompt="Summarize readiness",
            card_uid="EPIC_001/S1-01",
        )

    assert res.ok is True
    assert res.text == "Router reply OK"
    assert res.cost_usd == pytest.approx(0.0042)
    assert res.cost_source == "explicit"
    assert res.model_family == "anthropic_claude"
    assert res.usage_recorded is True
    assert captured[-1]["headers"].get("http-referer") == "http://127.0.0.1"
    assert captured[-1]["headers"].get("x-title") == "EOS"
    assert captured[-1]["body"].get("provider") == {"data_collection": "deny"}

    usage_24h = eos_device.summarize_rolling_24h_usage(repo)
    assert usage_24h["tokens_24h"] == 150
    assert usage_24h["cost_usd_24h"] == pytest.approx(0.0042)


def test_ordered_fallback_circuit_breaker_and_anti_escalation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    eos_llm_router.reset_circuit_breakers()
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_testkey1234567890abcdef")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek1234567890abcdef")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-testkey1234567890abcdef")
    repo = _init_git_repo(tmp_path)

    eos_llm_router.save_models_config(
        repo,
        {
            "allow_fallback_cost_escalation": False,
            "profiles": {
                "p_low": {"provider": "groq", "model": "llama-3.3-70b-versatile", "cost_tier": "low"},
                "p_frontier": {"provider": "anthropic", "model": "claude-opus-4-5", "cost_tier": "frontier"},
                "p_low_2": {"provider": "deepseek", "model": "deepseek-chat", "cost_tier": "low"},
            },
            "surfaces": {
                "summarizer_and_digest": {
                    "profile": "p_low",
                    "fallbacks": ["p_frontier", "p_low_2"],
                }
            },
        },
    )

    calls: list[str] = []

    class _FakeOpener:
        def open(self, req: Any, timeout: int = 0) -> _FakeHttpResp:
            calls.append(req.full_url)
            if "api.groq.com" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 503, "Service Unavailable", {}, io.BytesIO(b"busy"))
            if "api.anthropic.com" in req.full_url:
                return _FakeHttpResp(
                    {
                        "stop_reason": "end_turn",
                        "content": [{"type": "text", "text": "Fallback frontier ok"}],
                        "usage": {"input_tokens": 50, "output_tokens": 10},
                    }
                )
            return _FakeHttpResp(
                {
                    "choices": [{"finish_reason": "stop", "message": {"content": "Fallback digest ok"}}],
                    "usage": {"prompt_tokens": 50, "completion_tokens": 10, "total_tokens": 60},
                }
            )

    with patch("urllib.request.build_opener", return_value=_FakeOpener()):
        # Call 1..3: p_low fails 503 -> p_frontier DENIED (anti-escalation) -> p_low_2 succeeds!
        for _ in range(3):
            res = eos_llm_router.route_llm_call(repo, surface="summarizer_and_digest", prompt="Digest")
            assert res.ok is True
            assert res.profile == "p_low_2"
            assert any(h.get("status") == "deny_unapproved_fallback_escalation" for h in res.hops_attempted)
            assert all("api.anthropic.com" not in u for u in calls)

        # Call 4 (immediately after 3rd failure): p_low circuit is OPEN -> skipped without hitting groq!
        calls.clear()
        res4 = eos_llm_router.route_llm_call(repo, surface="summarizer_and_digest", prompt="Digest")
        assert res4.ok is True
        assert res4.profile == "p_low_2"
        assert res4.hops_attempted[0]["status"] == "deny_circuit_open"
        assert all("api.groq.com" not in u for u in calls)

    # Now explicitly approve escalation -> p_frontier IS allowed when p_low circuit is open
    eos_llm_router.save_models_config(repo, {"allow_fallback_cost_escalation": True})
    with patch("urllib.request.build_opener", return_value=_FakeOpener()):
        res5 = eos_llm_router.route_llm_call(repo, surface="summarizer_and_digest", prompt="Digest")
        assert res5.ok is True
        assert res5.profile == "p_frontier"


def test_max_tokens_fail_loud_across_all_wire_formats(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    eos_llm_router.reset_circuit_breakers()
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai1234567890abcdef")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-1234567890abcdef")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaFakeKeyForRouterTest123456789012")
    repo = _init_git_repo(tmp_path)

    eos_llm_router.save_models_config(
        repo,
        {
            "profiles": {
                "oai": {"provider": "openai", "model": "gpt-4.1-mini"},
                "ant": {"provider": "anthropic", "model": "claude-sonnet-4-20250514"},
                "gem": {"provider": "gemini", "model": "gemini-2.5-flash"},
            }
        },
    )

    class _TruncOpenAI:
        def open(self, req: Any, timeout: int = 0) -> _FakeHttpResp:
            return _FakeHttpResp(
                {"choices": [{"finish_reason": "length", "message": {"content": '{"partial":'}}], "usage": {"total_tokens": 100}}
            )

    with patch("urllib.request.build_opener", return_value=_TruncOpenAI()):
        r1 = eos_llm_router.route_llm_call(repo, surface="dashboard_chat", profile_override="oai", prompt="hi")
        assert r1.ok is False and r1.truncated is True and r1.status == "truncated_max_tokens"
        assert r1.gate_decision == "fail_truncated_max_tokens"

    class _TruncAnthropic:
        def open(self, req: Any, timeout: int = 0) -> _FakeHttpResp:
            return _FakeHttpResp(
                {"stop_reason": "max_tokens", "content": [{"type": "text", "text": '{"cut'}], "usage": {"input_tokens": 10, "output_tokens": 50}}
            )

    with patch("urllib.request.build_opener", return_value=_TruncAnthropic()):
        r2 = eos_llm_router.route_llm_call(repo, surface="dashboard_chat", profile_override="ant", prompt="hi")
        assert r2.ok is False and r2.truncated is True and r2.status == "truncated_max_tokens"

    class _TruncGemini:
        def open(self, req: Any, timeout: int = 0) -> _FakeHttpResp:
            return _FakeHttpResp(
                {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": '{"cut'}]}}]}
            )

    with patch("urllib.request.build_opener", return_value=_TruncGemini()):
        r3 = eos_llm_router.route_llm_call(repo, surface="dashboard_chat", profile_override="gem", prompt="hi")
        assert r3.ok is False and r3.truncated is True and r3.status == "truncated_max_tokens"


# ---------------------------------------------------------------------------
# 3. FinOps Caps ($0 Downgrade + Dedup Alert), Starter Pricing, Verifier & Cards
# ---------------------------------------------------------------------------


def test_finops_caps_downgrade_to_zero_cost_with_dedup_inbox_alert_and_starter_rates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    eos_llm_router.reset_circuit_breakers()
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai1234567890abcdef")
    repo = _init_git_repo(tmp_path)
    ep_dir = repo / "specs" / "INCOMPLETE" / "IN-PROCESS" / "EPIC_001_TST"
    if not ep_dir.exists():
        ep_dir = repo / "specs" / "IN-PROCESS" / "EPIC_001_TST"
    if not (ep_dir / "_eos").exists():
        epic.init_epic(ep_dir, "EPIC_001_TST", "Test Epic", light=False)

    # Starter pricing rates for DeepSeek, xAI, Groq, Mistral, GPT-4.1
    for m_name in ("deepseek-chat", "grok-3-mini", "llama-3.3-70b-versatile", "mistral-small-latest", "gpt-4.1"):
        est = eos_finops.estimate_event_cost(repo, model=m_name, input_tokens=1_000_000, output_tokens=100_000)
        assert est["cost_usd"] > 0.0
        assert est["cost_source"] == "estimated_fallback"

    # Configure paid primary + $0.55 daily cap, then simulate $0.06 spent + $0.50 autopilot reservation = $0.56 >= $0.55!
    eos_llm_router.save_models_config(
        repo,
        {
            "profiles": {"std_oai": {"provider": "openai", "model": "gpt-4.1-mini"}},
            "surfaces": {"dashboard_chat": {"profile": "std_oai", "fallbacks": []}},
            "caps": {"max_usd_per_day": 0.55, "max_usd_per_card": 1.00, "max_tokens_per_call": 4096},
        },
    )
    eos_device.record_usage_event(repo, kind="llm_call", tokens=1000, cost_usd=0.06, model="gpt-4.1-mini")
    res_slot = eos_autopilot_kernel.reserve_dispatch_slots(
        repo,
        candidates=[{"card_uid": "EPIC_001_TST/S1-01", "epic_id": "EPIC_001_TST", "card_id": "S1-01", "runner": "codex"}],
        cap_usd=1.00,
        base_spent_usd=0.06,
        reservation_usd=0.50,
    )
    assert res_slot["allowed"] is True

    called_http = False

    class _NoHttpOpener:
        def open(self, req: Any, timeout: int = 0) -> _FakeHttpResp:
            nonlocal called_http
            called_http = True
            return _FakeHttpResp({})

    with patch("urllib.request.build_opener", return_value=_NoHttpOpener()):
        res1 = eos_llm_router.route_llm_call(repo, surface="dashboard_chat", prompt="Check status")
        res2 = eos_llm_router.route_llm_call(repo, surface="dashboard_chat", prompt="Check status again")

    assert called_http is False
    assert res1.ok is False and res1.downgraded_to_zero_cost is True
    assert res1.gate_decision == "downgrade_zero_cost_cap_breach"
    assert res2.downgraded_to_zero_cost is True

    ep = epic.load_epic(ep_dir)
    # Deterministic sorted board discovery (Linux ext4 & macOS APFS parity)
    discovered = [str(e.root) for e in epic._iter_repo_epics_for_board(repo)]
    assert discovered == sorted(discovered)
    alerts = [e for e in epic.load_effective_owner_inbox(ep, repo_root=repo) if "[Model Router Cap Breach]" in e.get("message", "")]
    assert len(alerts) == 1  # Deduplicated!


def test_openrouter_cross_model_verifier_family_enforcement_every_hop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    eos_llm_router.reset_circuit_breakers()
    _mock_public_dns(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-testkey1234567890abcdef")
    repo = _init_git_repo(tmp_path)

    # Unified family resolution across router, orchestrator, finops
    for fn in (
        eos_llm_router.resolve_model_family,
        eos_orchestrator.normalize_model_family,
        eos_finops.resolve_model_family,
    ):
        assert fn("openrouter:anthropic/claude-sonnet-4") == "anthropic_claude"
        assert fn("openrouter/openai/gpt-4.1-mini:free") == "openai"
        assert fn("openrouter:x-ai/grok-3") == "xai_grok"
        assert fn("openrouter/auto") == "unknown"
        assert fn("openrouter:openrouter/auto") == "unknown"

    eos_llm_router.save_models_config(
        repo,
        {
            "profiles": {
                "or_auto": {"provider": "openrouter", "model": "openrouter/auto", "cost_tier": "low"},
                "or_claude": {"provider": "openrouter", "model": "anthropic/claude-sonnet-4", "cost_tier": "low"},
                "or_gemini": {"provider": "openrouter", "model": "google/gemini-2.5-flash", "cost_tier": "low"},
            },
            "surfaces": {
                "cross_model_verifier": {
                    "profile": "or_auto",
                    "fallbacks": ["or_claude", "or_gemini"],
                }
            },
        },
    )

    called_models: list[str] = []

    class _FakeOpener:
        def open(self, req: Any, timeout: int = 0) -> _FakeHttpResp:
            body = json.loads(req.data.decode("utf-8"))
            called_models.append(body["model"])
            return _FakeHttpResp({"choices": [{"finish_reason": "stop", "message": {"content": "PASS"}}]})

    with patch("urllib.request.build_opener", return_value=_FakeOpener()):
        res = eos_llm_router.route_llm_call(
            repo,
            surface="cross_model_verifier",
            prompt="Audit diff",
            writer_model="claude-sonnet-4-5",
        )

    assert res.ok is True
    assert res.profile == "or_gemini"
    assert called_models == ["google/gemini-2.5-flash"]
    assert res.hops_attempted[0]["status"] == "deny_verifier_same_family"  # openrouter/auto fail-closed
    assert res.hops_attempted[1]["status"] == "deny_verifier_same_family"  # or_claude same family as writer


def test_untrusted_card_model_profile_override_and_frontier_default(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    eos_llm_router.save_models_config(
        repo,
        {
            "profiles": {
                "low_or": {"provider": "openrouter", "model": "openai/gpt-4.1-mini", "cost_tier": "low"},
                "frontier_opus": {"provider": "anthropic", "model": "claude-opus-4-5"},
            }
        },
    )
    cfg = eos_llm_router.load_effective_models_config(repo)
    assert cfg["profiles"]["low_or"]["allow_card_override"] is True
    assert cfg["profiles"]["frontier_opus"]["cost_tier"] == "frontier"
    assert cfg["profiles"]["frontier_opus"]["allow_card_override"] is False

    # Quarantined/inbox card cannot override model_profile
    res_q = eos_llm_router.route_llm_call(
        repo,
        surface="inbox_triage",
        prompt="triage",
        card_meta={"id": "INB-01", "stream": "inbox", "model_profile": "low_or"},
        is_quarantined=True,
    )
    assert res_q.ok is False
    assert res_q.gate_decision == "deny_untrusted_card_override"

    # Trusted card requesting frontier profile without explicit allow_card_override is also denied
    res_f = eos_llm_router.route_llm_call(
        repo,
        surface="headless_worker",
        prompt="work",
        card_meta={"id": "S1-01", "model_profile": "frontier_opus"},
        is_quarantined=False,
    )
    assert res_f.ok is False
    assert res_f.gate_decision == "deny_untrusted_card_override"


# ---------------------------------------------------------------------------
# 4. SSRF, Redirects, Secret Patterns, Privacy, L0/L4 & Packaging Hardening
# ---------------------------------------------------------------------------


def test_ssrf_loopback_dns_redirect_and_4mib_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    # Loopback HTTP allowed for ollama/lmstudio
    assert eos_llm_router.validate_outbound_llm_url("http://127.0.0.1:11434/v1", provider="ollama") == "http://127.0.0.1:11434/v1"
    assert eos_llm_router.validate_outbound_llm_url("http://localhost:1234/v1", provider="lmstudio") == "http://localhost:1234/v1"

    # Non-loopback rejected for ollama/lmstudio; HTTP rejected for remote; metadata/private IPs rejected
    with pytest.raises(eos_llm_router.LlmRouterSSRFError):
        eos_llm_router.validate_outbound_llm_url("https://api.openai.com/v1", provider="ollama")
    with pytest.raises(eos_llm_router.LlmRouterSSRFError):
        eos_llm_router.validate_outbound_llm_url("http://api.openai.com/v1", provider="openai")
    with pytest.raises(eos_llm_router.LlmRouterSSRFError):
        eos_llm_router.validate_outbound_llm_url("https://169.254.169.254/latest/meta-data/", provider="openai_compat")
    with pytest.raises(eos_llm_router.LlmRouterSSRFError):
        eos_llm_router.validate_outbound_llm_url("https://metadata.google.internal/v1", provider="openai_compat")

    # DNS resolving to private/metadata IP blocked
    _mock_public_dns(monkeypatch, ip="169.254.169.254")
    with pytest.raises(eos_llm_router.LlmRouterSSRFError, match="link-local/metadata"):
        eos_llm_router.validate_outbound_llm_url("https://evil.example.com/v1", provider="openai_compat")

    # _NoRedirectHandler blocks POST redirects
    handler = eos_llm_router._NoRedirectHandler()
    req = urllib.request.Request("https://api.openai.com/v1/chat/completions", method="POST")
    with pytest.raises(eos_llm_router.LlmRouterSSRFError, match="redirect"):
        handler.redirect_request(req, None, 302, "Found", {}, "https://evil.example.com/steal")

    # 4 MiB response cap fails loud
    oversize_resp = _FakeHttpResp(b"x" * (eos_llm_router.MAX_RESPONSE_BYTES + 1))
    with pytest.raises(eos_llm_router.LlmRouterError, match="4 MiB"):
        eos_llm_router._read_bounded_response(oversize_resp)


def test_remote_transport_strips_x_goog_api_key_on_redirect(monkeypatch: pytest.MonkeyPatch) -> None:
    def _fake_dns(host: str, port: Any, *args: Any, **kwargs: Any) -> list[Any]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("140.82.112.6", 443))]

    monkeypatch.setattr(eos_remote_transport.socket, "getaddrinfo", _fake_dns)
    rh = eos_remote_transport._SSRFGuardedRedirectHandler(
        allowed_hosts=frozenset({"api.github.com", "api.resend.com"}),
        resolve_dns=True,
    )
    req = urllib.request.Request(
        "https://api.github.com/repos",
        headers={
            "Authorization": "Bearer secret",
            "x-api-key": "ant-secret",
            "x-goog-api-key": "AIzaSecretGoogleKey123456789012345678",
        },
        method="GET",
    )
    next_req = rh.redirect_request(req, None, 302, "Found", {}, "https://api.resend.com/new")
    assert next_req is not None
    lowered = {k.lower() for k in next_req.headers.keys()}
    assert "authorization" not in lowered
    assert "x-api-key" not in lowered
    assert "x-goog-api-key" not in lowered


def test_secret_patterns_privacy_mandates_and_packaging() -> None:
    groq_tok = "gsk_" + "A1b2C3d4E5f6G7h8I9j0K1l2"
    xai_tok = "xai-" + "A1b2C3d4E5f6G7h8I9j0K1l2"
    or_tok = "sk-or-v1-" + "a1b2c3d4e5f6a1b2c3d4e5f6"
    sample = f"groq={groq_tok} xai={xai_tok} or={or_tok}"
    kinds = {f["kind"] for f in eos_secret_patterns.scan_secrets(sample)}
    assert {"groq_api_key", "xai_api_key", "openrouter_api_key"}.issubset(kinds)
    redacted = eos_secret_patterns.redact_secrets(sample)
    assert groq_tok not in redacted and xai_tok not in redacted and or_tok not in redacted

    assert ".eos-local/models.json" in eos_privacy._PRIVATE_META_FILES
    assert ".eos-chat/settings.json" in eos_privacy._PRIVATE_META_FILES

    assert "framework/eos_llm_router.py" in eos_mandates.CONSTITUTIONAL_IMMUTABLE_PATHS
    assert "framework/eos_llm_router.py" in eos_mandates.UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS
    assert "framework/eos_llm_router.py" in eos_mandates.TIER_LOCKED_PATHS["L0"]
    assert ".eos-local/models.json" in eos_mandates.TIER_LOCKED_PATHS["L4"]
    assert eos_mandates.classify_artifact_path(".eos-local/models.json") == "L4"
    assert eos_mandates.is_constitutional_immutable_path(".eos-local/models.json") is True
    assert eos_mandates.is_constitutional_immutable_path("framework/eos_llm_router.py") is True

    assert "eos_llm_router.py" in eos_trust.CORE_REQUIRED_EOS_FILES
    assert "eos_llm_router.py" in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS


# ---------------------------------------------------------------------------
# 5. CLI (`eos models`), Card Schema, MCP Tool, Hooks & IDE-31 Advisory
# ---------------------------------------------------------------------------


def test_cli_eos_models_card_schema_mcp_and_zero_net_hooks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _init_git_repo(tmp_path)

    # Zero direct network imports in eos_email_cos, eos_init, eos_reflex, eos_autopilot_kernel
    banned_net = {"urllib.request", "urllib.error", "http", "socket", "ssl", "smtplib", "requests"}
    for mod_name in ("eos_email_cos.py", "eos_init.py", "eos_reflex.py", "eos_autopilot_kernel.py"):
        tree = ast.parse((FRAMEWORK / mod_name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name not in banned_net, f"{mod_name} imports {alias.name}"
                    assert not alias.name.startswith("http.")
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module not in banned_net, f"{mod_name} imports from {node.module}"
                assert not node.module.startswith("http.")

    # eos models profile / set / status / test CLI
    rc = epic.main(
        [
            "models",
            "profile",
            "local_dev",
            "--provider",
            "local",
            "--model",
            "eos-local",
            "--repo",
            str(repo),
            "--json",
        ]
    )
    assert rc == 0
    capsys.readouterr()

    rc_set = epic.main(
        [
            "models",
            "set",
            "--surface",
            "dashboard_chat",
            "--profile",
            "local_dev",
            "--max-usd-per-day",
            "2.50",
            "--repo",
            str(repo),
            "--json",
        ]
    )
    assert rc_set == 0
    capsys.readouterr()

    rc_st = epic.main(["models", "status", "--repo", str(repo), "--json"])
    assert rc_st == 0
    st_out = json.loads(capsys.readouterr().out)
    assert st_out["surfaces"]["dashboard_chat"]["profile"] == "local_dev"
    assert st_out["caps"]["max_usd_per_day"] == 2.5

    rc_tst = epic.main(["models", "test", "--profile", "local_dev", "--repo", str(repo), "--json"])
    assert rc_tst == 0
    tst_out = json.loads(capsys.readouterr().out)
    assert tst_out["ok"] is True and tst_out["provider"] == "local"

    # Card schema accepts valid model_profile and rejects invalid ones
    ep_dir = repo / "specs" / "EPIC_001_MDL"
    epic.init_epic(ep_dir, "EPIC_001_MDL", "Models Test", light=False)
    ep = epic.load_epic(ep_dir)
    epic.new_card(ep, "S1-01", "Router card", "S1", None, None, None, None, [], [], [], [], "Test.")
    card_path = ep.work / "S1-01.md"
    raw_card = card_path.read_text(encoding="utf-8").replace("budget: null\n", "budget: null\nmodel_profile: local_dev\n")
    card_path.write_text(raw_card, encoding="utf-8")
    assert epic.validate_card_schema(epic.parse_card(card_path)) == []

    # MCP read-only eos_models_status tool works in readonly profile
    srv = eos_mcp.EosMcpServer(repo, profile="readonly")
    tools = {t["name"] for t in srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
    assert "eos_models_status" in tools
    mcp_resp = srv.handle_message(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "eos_models_status", "arguments": {}}}
    )
    assert mcp_resp is not None and mcp_resp["result"]["isError"] is False
    mcp_payload = json.loads(mcp_resp["result"]["content"][0]["text"])
    assert mcp_payload["surfaces"]["dashboard_chat"]["profile"] == "local_dev"

    # Autopilot reflex, headless_worker & email_cos hooks default cleanly to $0 local
    rx_hook = eos_reflex.evaluate_reflex_llm_hook(repo, prompt="status")
    assert rx_hook["ok"] is True and rx_hook["status"] == "local_deterministic"
    ap_hook = eos_autopilot_kernel.resolve_headless_worker_model_route(repo)
    assert ap_hook["selected_profile"] == "local_default"
    inb_hook = eos_email_cos.triage_inbox_item_with_router(repo, title="Hello", body="Support inquiry")
    assert inb_hook["ok"] is True and inb_hook["status"] == "local_deterministic"

    # IDE-31 1-line zero-network advisory in eos_init
    fresh_dir = tmp_path / "fresh_init"
    fresh_dir.mkdir()
    init_res = eos_init.run_repo_init(fresh_dir, dry_run=True)
    assert "autopilot_advisory" in init_res and "eos models" in init_res["autopilot_advisory"]
    summary_txt = eos_init.format_init_summary(init_res)
    assert "eos models" in summary_txt


def test_loopback_ssrf_blocked_for_cloud_providers_legacy_non_clobber_and_gemini_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import urllib.request

    # 1. sanitize_profile rejects loopback URLs for remote cloud providers (openai, anthropic, gemini, openrouter)
    for prov in ("openai", "anthropic", "gemini", "openrouter"):
        with pytest.raises(eos_llm_router.LlmRouterSSRFError) as exc_ssrf:
            eos_llm_router.sanitize_profile(
                f"evil_{prov}",
                {"provider": prov, "base_url": "http://127.0.0.1:8765/v1", "api_key_env": "OPENAI_API_KEY"},
            )
        assert exc_ssrf.value.code == "ssrf_loopback_denied"

    # Local providers remain allowed on loopback, and loopback opener registers HTTPSHandler too
    ok_oll = eos_llm_router.sanitize_profile("ok_oll", {"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1"})
    assert ok_oll["base_url"] == "http://127.0.0.1:11434/v1"
    lb_opener = eos_llm_router._build_llm_opener(is_loopback=True)
    assert any(isinstance(h, urllib.request.HTTPSHandler) for h in lb_opener.handlers)

    # _send_http_json rejects loopback URL for cloud providers before sending
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-1234567890")
    data, status, err_code, _ = eos_llm_router._send_http_json(
        "http://127.0.0.1:9999/v1/messages",
        {"model": "claude-sonnet-4"},
        {"x-api-key": "sk-ant-test-1234567890"},
        provider="anthropic",
    )
    assert data is None and err_code == "ssrf_loopback_denied"

    # 2. Legacy flat settings in ~/.eos/settings.json do NOT clobber global_raw['models'], and
    #    .eos-chat/settings.json does NOT clobber global or repo dashboard_chat
    gpath = tmp_path / "global_settings.json"
    monkeypatch.setenv("EOS_GLOBAL_SETTINGS_PATH", str(gpath))
    repo = _init_git_repo(tmp_path)
    gpath.write_text(
        json.dumps(
            {
                "provider": "openai",
                "model": "gpt-4.1",
                "api_key_env": "OPENAI_API_KEY",
                "models": eos_llm_router.apply_preset_config("local_only"),
            }
        ),
        encoding="utf-8",
    )
    chat_dir = repo / ".eos-chat"
    chat_dir.mkdir(parents=True, exist_ok=True)
    (chat_dir / "settings.json").write_text(
        json.dumps({"provider": "openai", "model": "gpt-4.1", "api_key_env": "OPENAI_API_KEY"}),
        encoding="utf-8",
    )
    cfg = eos_llm_router.load_effective_models_config(repo, surface="dashboard_chat")
    assert cfg["selected_profile"] == "local_default"
    assert cfg["selected_profile_config"]["provider"] == "local"

    # 3. Gemini response_format_json=True respects tighter max_tokens_per_call directly (not bumped to 16384)
    captured_payloads: list[dict[str, Any]] = []

    class _FakeResp:
        def __init__(self, body: bytes) -> None:
            self._body = body

        def read(self, n: int = -1) -> bytes:
            return self._body

        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *args: Any) -> None:
            pass

    def _fake_urlopen(req: Any, timeout: int = 30) -> _FakeResp:
        captured_payloads.append(json.loads(req.data.decode("utf-8")))
        return _FakeResp(
            json.dumps(
                {
                    "candidates": [{"content": {"parts": [{"text": '{"ok":true}'}]}, "finishReason": "STOP"}],
                    "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 5, "totalTokenCount": 10},
                }
            ).encode("utf-8")
        )

    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyTestFakeKey1234567890")
    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    prof_gem = eos_llm_router.sanitize_profile(
        "gem",
        {"provider": "gemini", "model": "gemini-2.5-flash", "api_key_env": "GEMINI_API_KEY", "max_tokens": 512},
    )
    res_gem = eos_llm_router._dispatch_provider_http(
        prof_gem,
        system_prompt="Return JSON.",
        turns=[{"role": "user", "content": "hi"}],
        max_tokens=512,
        temperature=0.0,
        response_format_json=True,
        resolve_dns=False,
    )
    assert res_gem["ok"] is True
    assert captured_payloads[-1]["generationConfig"]["maxOutputTokens"] == 512
