"""Tests for EOS v1.6.0 FinOps Parsers v2: OTLP JSONL + Loopback Receiver, OpenCode RO-SQLite, and Devin ACUs."""

from __future__ import annotations

import http.client
import itertools
import json
import os
import sqlite3
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eos_config  # noqa: E402
import eos_device  # noqa: E402
import eos_finops  # noqa: E402
import eos_finops_parsers  # noqa: E402
import install as install_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(tmp_path: Path, name: str = "otlp_proj") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init eos repo")
    return repo, repo / "specs" / "EPIC_000_EOS"


def _sample_otlp_traces_payload(
    *,
    session_id: str = "raw-secret-conv-123",
    model: str = "gemini-2.5-pro",
    input_tokens: int = 1200,
    output_tokens: int = 350,
    cache_read_tokens: int = 400,
    cache_write_tokens: int = 50,
    acus: float | None = None,
    num_spans: int = 1,
) -> dict[str, Any]:
    spans = []
    for idx in range(num_spans):
        attrs: list[dict[str, Any]] = [
            {"key": "gen_ai.usage.input_tokens", "value": {"intValue": str(input_tokens)}},
            {"key": "gen_ai.usage.output_tokens", "value": {"intValue": output_tokens}},
            {"key": "gen_ai.usage.cache_read_input_tokens", "value": {"intValue": str(cache_read_tokens)}},
            {"key": "gen_ai.usage.cache_creation_input_tokens", "value": {"intValue": cache_write_tokens}},
            {"key": "gen_ai.request.model", "value": {"stringValue": model}},
            {"key": "gen_ai.system", "value": {"stringValue": "antigravity"}},
            {"key": "gen_ai.conversation.id", "value": {"stringValue": session_id}},
            # Sensitive PII/prompt attributes that MUST be dropped in-memory
            {"key": "gen_ai.prompt", "value": {"stringValue": "SECRET USER PROMPT DO NOT PERSIST"}},
            {"key": "gen_ai.completion", "value": {"stringValue": "SECRET MODEL COMPLETION"}},
            {"key": "tool.arguments", "value": {"stringValue": "{\"secret\": \"arg\"}"}},
            {"key": "http.url", "value": {"stringValue": "https://internal.corp/secret?token=abc"}},
            {"key": "user.email", "value": {"stringValue": "private-user@example.com"}},
            {"key": "process.command_line", "value": {"stringValue": "antigravity --api-key=sk-secret"}},
            {"key": "custom.arbitrary.raw", "value": {"stringValue": "LEAKED_ARBITRARY_ATTR"}},
        ]
        if acus is not None:
            attrs.append({"key": "gen_ai.usage.acus", "value": {"doubleValue": float(acus)}})
        spans.append({
            "traceId": f"trace-{idx:04d}",
            "spanId": f"span-{idx:04d}",
            "startTimeUnixNano": "1765281600000000000",
            "endTimeUnixNano": "1765281601500000000",
            "attributes": attrs,
        })
    return {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": "antigravity"}},
                        {"key": "user.email", "value": {"stringValue": "resource-email@example.com"}},
                    ]
                },
                "scopeSpans": [{"spans": spans}],
            }
        ]
    }


def _http_post(
    host: str,
    port: int,
    path: str,
    body: bytes,
    headers: dict[str, str],
) -> tuple[int, dict[str, Any]]:
    conn = http.client.HTTPConnection(host, port, timeout=5.0)
    try:
        try:
            conn.request("POST", path, body=body, headers=headers)
        except (BrokenPipeError, ConnectionResetError):
            # Server may intentionally reply 413/415/401/403 and close early
            # without draining an oversized request body; still read its status.
            pass
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8")
        return resp.status, json.loads(raw) if raw else {}
    finally:
        conn.close()


def test_evaluate_otlp_receiver_gate_exhaustive_64_states() -> None:
    observed: set[str] = set()
    count = 0
    for (
        bind_is_loopback,
        bearer_token_valid,
        content_type_json,
        payload_within_limit,
        spans_within_limit,
        rate_ok,
    ) in itertools.product((False, True), repeat=6):
        count += 1
        decision = eos_finops_parsers.evaluate_otlp_receiver_gate(
            bind_is_loopback=bind_is_loopback,
            bearer_token_valid=bearer_token_valid,
            content_type_json=content_type_json,
            payload_within_limit=payload_within_limit,
            spans_within_limit=spans_within_limit,
            rate_ok=rate_ok,
        )
        assert decision in eos_finops_parsers.OTLP_RECEIVER_GATE_DECISIONS
        observed.add(decision)

        if not bind_is_loopback:
            assert decision == "deny_non_loopback_bind"
        elif not bearer_token_valid:
            assert decision == "deny_invalid_bearer_token"
        elif not content_type_json:
            assert decision == "deny_unsupported_media_type"
        elif not payload_within_limit:
            assert decision == "deny_payload_too_large"
        elif not spans_within_limit:
            assert decision == "deny_span_limit_exceeded"
        elif not rate_ok:
            assert decision == "deny_rate_limited"
        else:
            assert decision == "allow_ingest_metrics"

    assert count == 64
    assert observed == set(eos_finops_parsers.OTLP_RECEIVER_GATE_DECISIONS)


def test_tool_constants_and_binary_sqlite_protection(tmp_path: Path) -> None:
    assert "antigravity" in eos_finops_parsers.SUPPORTED_INGEST_TOOLS
    assert "opencode" in eos_finops_parsers.SUPPORTED_INGEST_TOOLS
    assert "devin" in eos_finops_parsers.EXPLICIT_ONLY_TOOLS
    for suffix in (".sqlite", ".sqlite3", ".db", ".pb"):
        assert suffix in eos_finops_parsers.BINARY_LOG_SUFFIXES

    # JSONL scanners must still refuse .sqlite / .db / .pb files
    db_file = tmp_path / "opencode.sqlite"
    db_file.write_bytes(b"SQLite format 3\x00binary")
    res_otlp = eos_finops_parsers.parse_otlp_jsonl(db_file)
    assert res_otlp["events"] == []
    assert any(w["code"] == "binary_file_skipped" for w in res_otlp["parse_warnings"])


def test_project_otlp_metric_record_allowlist_and_pii_stripping() -> None:
    payload = _sample_otlp_traces_payload(session_id="sensitive-conv-xyz", acus=1.25)
    span = payload["resourceSpans"][0]["scopeSpans"][0]["spans"][0]
    res_attrs = payload["resourceSpans"][0]["resource"]["attributes"]

    proj = eos_finops_parsers.project_otlp_metric_record(span, resource_attributes=res_attrs)
    assert set(proj.keys()) == set(eos_finops_parsers.ALLOWLISTED_OTLP_FIELDS)
    assert proj["input_tokens"] == 1200
    assert proj["output_tokens"] == 350
    assert proj["cache_read_tokens"] == 400
    assert proj["cache_write_tokens"] == 50
    assert proj["duration_ms"] == 1500.0
    assert proj["model"] == "gemini-2.5-pro"
    assert proj["tool_name"] == "antigravity"
    assert proj["acus"] == 1.25
    assert proj["timestamp_utc"].endswith("Z")
    assert len(proj["session_id"]) == 16
    assert proj["session_id"] != "sensitive-conv-xyz"

    serialized = json.dumps(proj)
    for forbidden in (
        "SECRET USER PROMPT",
        "SECRET MODEL COMPLETION",
        "secret",
        "internal.corp",
        "private-user@example.com",
        "resource-email@example.com",
        "sk-secret",
        "LEAKED_ARBITRARY_ATTR",
        "sensitive-conv-xyz",
    ):
        assert forbidden not in serialized

    for bad_acus in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="acus"):
            eos_finops_parsers.project_otlp_metric_record({"acus": bad_acus})


def test_ingest_otlp_jsonl_line_cap_before_json_loads_and_symlink_rejection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, _ep = _init_repo(tmp_path)
    otlp_dir = tmp_path / "otlp_logs"
    otlp_dir.mkdir()

    # Line 1: valid OTLP JSON with PII that must be stripped
    valid_line = json.dumps(_sample_otlp_traces_payload(session_id="conv-line-1"))
    # Line 2: oversized line > MAX_JSONL_LINE_BYTES (256 KiB)
    huge_payload = json.dumps({
        "gen_ai.usage.input_tokens": 999999,
        "gen_ai.prompt": "A" * (eos_finops_parsers.MAX_JSONL_LINE_BYTES + 4096),
    })
    assert len(huge_payload.encode("utf-8")) > eos_finops_parsers.MAX_JSONL_LINE_BYTES
    # Line 3: valid OTLP metric record after oversized line
    metric_line = json.dumps({
        "resourceMetrics": [
            {
                "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "antigravity"}}]},
                "scopeMetrics": [
                    {
                        "metrics": [
                            {
                                "name": "gen_ai.client.token.usage",
                                "sum": {
                                    "dataPoints": [
                                        {
                                            "asInt": "777",
                                            "timeUnixNano": "1765281700000000000",
                                            "attributes": [
                                                {"key": "gen_ai.token.type", "value": {"stringValue": "output"}},
                                                {"key": "gen_ai.request.model", "value": {"stringValue": "gemini-2.5-flash"}},
                                                {"key": "user.email", "value": {"stringValue": "metric-pii@example.com"}},
                                            ],
                                        }
                                    ]
                                },
                            }
                        ]
                    }
                ],
            }
        ]
    })

    log_file = otlp_dir / "antigravity_otlp.jsonl"
    log_file.write_text(f"{valid_line}\n{huge_payload}\n{metric_line}\n", encoding="utf-8")

    seen_load_lengths: list[int] = []
    orig_loads = json.loads

    def _spy_loads(s: str | bytes, *args: Any, **kwargs: Any) -> Any:
        seen_load_lengths.append(len(s))
        return orig_loads(s, *args, **kwargs)

    monkeypatch.setattr(json, "loads", _spy_loads)

    res = eos_finops_parsers.ingest_otlp_jsonl(
        repo,
        [log_file],
        allowed_root=otlp_dir,
        roll_into_ledger=True,
    )
    assert res["ingested_events"] == 2
    assert res["rejected_lines"] == 1
    assert any(w["code"] == "line_too_large" for w in res["warnings"])
    # json.loads MUST NEVER be invoked on the >256 KiB line
    assert all(n <= eos_finops_parsers.MAX_JSONL_LINE_BYTES for n in seen_load_lengths)

    sink = eos_finops_parsers.otlp_ingest_path(repo)
    assert sink.is_file()
    assert stat.S_IMODE(sink.stat().st_mode) == 0o600
    sink_text = sink.read_text(encoding="utf-8")
    assert "SECRET USER PROMPT" not in sink_text
    assert "metric-pii@example.com" not in sink_text
    assert "private-user@example.com" not in sink_text
    assert "conv-line-1" not in sink_text

    # Re-ingest same file: idempotent zero new records
    res_again = eos_finops_parsers.ingest_otlp_jsonl(repo, [log_file], allowed_root=otlp_dir)
    assert res_again["ingested_events"] == 0

    # Escaping symlink must be rejected
    outside = tmp_path / "outside_otlp.jsonl"
    outside.write_text(valid_line + "\n", encoding="utf-8")
    evil_link = otlp_dir / "escape.jsonl"
    os.symlink(outside, evil_link)
    res_sym = eos_finops_parsers.ingest_otlp_jsonl(repo, [evil_link], allowed_root=otlp_dir)
    assert res_sym["ingested_events"] == 0
    assert any(w["code"] == "symlink_rejected" for w in res_sym["warnings"])


def test_otlp_loopback_receiver_security_gates_and_ingest(tmp_path: Path) -> None:
    repo, _ep = _init_repo(tmp_path)

    # Non-loopback bind MUST fail closed
    for bad_host in ("0.0.0.0", "::", "192.168.1.50", "example.com"):
        with pytest.raises(ValueError, match="deny_non_loopback_bind"):
            eos_finops_parsers.OtlpLoopbackServer(repo, host=bad_host, port=0)

    assert eos_finops_parsers.OTLP_RATE_LIMIT_PER_SEC == 60
    with eos_finops_parsers.start_otlp_receiver(
        repo,
        host="127.0.0.1",
        port=0,
        roll_into_ledger=True,
        rate_limit_per_sec=5,
    ) as srv:
        assert stat.S_IMODE(srv.token_path.stat().st_mode) == 0o600
        assert srv.token_path.read_text(encoding="utf-8").strip() == srv.token
        snippet = eos_finops_parsers.format_otlp_env_snippet("127.0.0.1", srv.port, srv.token)
        assert f"http://127.0.0.1:{srv.port}" in snippet
        assert f"Authorization=Bearer {srv.token}" in snippet

        v6_snippet = eos_finops_parsers.format_otlp_env_snippet("::1", 4318, "tok")
        assert "http://[::1]:4318" in v6_snippet

        body = json.dumps(_sample_otlp_traces_payload(session_id="http-conv-secret")).encode("utf-8")
        auth_headers = {
            "Host": f"127.0.0.1:{srv.port}",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {srv.token}",
        }

        # 401 on missing / invalid bearer token
        s_noauth, _ = _http_post("127.0.0.1", srv.port, "/v1/traces", body, {"Content-Type": "application/json"})
        assert s_noauth == 401
        s_badauth, _ = _http_post(
            "127.0.0.1",
            srv.port,
            "/v1/traces",
            body,
            {**auth_headers, "Authorization": "Bearer wrong-token"},
        )
        assert s_badauth == 401

        # 403 on bad Host / Origin / Sec-Fetch-Site
        s_badhost, _ = _http_post(
            "127.0.0.1",
            srv.port,
            "/v1/traces",
            body,
            {**auth_headers, "Host": "evil.attacker.com:4318"},
        )
        assert s_badhost == 403
        s_badorigin, _ = _http_post(
            "127.0.0.1",
            srv.port,
            "/v1/traces",
            body,
            {**auth_headers, "Origin": "https://evil.attacker.com"},
        )
        assert s_badorigin == 403
        s_crosssite, _ = _http_post(
            "127.0.0.1",
            srv.port,
            "/v1/traces",
            body,
            {**auth_headers, "Sec-Fetch-Site": "cross-site"},
        )
        assert s_crosssite == 403

        # 415 on protobuf / non-JSON Content-Type
        s_proto, _ = _http_post(
            "127.0.0.1",
            srv.port,
            "/v1/traces",
            b"\x0a\x02\x08\x01",
            {**auth_headers, "Content-Type": "application/x-protobuf"},
        )
        assert s_proto == 415

        # 413 on > 512 KiB payload
        huge_body = b'{"gen_ai.prompt":"' + (b"x" * (eos_finops_parsers.OTLP_MAX_PAYLOAD_BYTES + 128)) + b'"}'
        s_413, _ = _http_post("127.0.0.1", srv.port, "/v1/traces", huge_body, auth_headers)
        assert s_413 == 413

        # 422 on > 500 spans in one request (compact payload < 512 KiB)
        too_many_spans = json.dumps({
            "resourceSpans": [{
                "scopeSpans": [{
                    "spans": [
                        {"attributes": [{"key": "gen_ai.usage.input_tokens", "value": {"intValue": 1}}]}
                        for _ in range(501)
                    ]
                }]
            }]
        }).encode("utf-8")
        assert len(too_many_spans) <= eos_finops_parsers.OTLP_MAX_PAYLOAD_BYTES
        s_422, _ = _http_post("127.0.0.1", srv.port, "/v1/traces", too_many_spans, auth_headers)
        assert s_422 == 422

        # 200 on valid POST /v1/traces and POST /v1/metrics
        s_ok1, d_ok1 = _http_post("127.0.0.1", srv.port, "/v1/traces", body, auth_headers)
        assert s_ok1 == 200 and d_ok1["ingested"] == 1

        metrics_body = json.dumps({
            "resourceMetrics": [
                {
                    "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "antigravity"}}]},
                    "scopeMetrics": [
                        {
                            "metrics": [
                                {
                                    "name": "gen_ai.client.token.usage",
                                    "sum": {
                                        "dataPoints": [
                                            {
                                                "asInt": 500,
                                                "attributes": [
                                                    {"key": "gen_ai.token.type", "value": {"stringValue": "input"}},
                                                    {"key": "gen_ai.request.model", "value": {"stringValue": "gemini-2.5-pro"}},
                                                ],
                                            }
                                        ]
                                    },
                                }
                            ]
                        }
                    ],
                }
            ]
        }).encode("utf-8")
        s_ok2, d_ok2 = _http_post("127.0.0.1", srv.port, "/v1/metrics", metrics_body, auth_headers)
        assert s_ok2 == 200 and d_ok2["ingested"] == 1

        # 405 on GET, 404 on unsupported path
        conn_get = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=5.0)
        try:
            conn_get.request("GET", "/v1/traces", headers={"Host": f"127.0.0.1:{srv.port}"})
            assert conn_get.getresponse().status == 405
        finally:
            conn_get.close()

        s_404, _ = _http_post("127.0.0.1", srv.port, "/v1/logs", body, auth_headers)
        assert s_404 == 404

        # 429 on exceeding 5 req/s sliding window (2 valid requests already consumed above)
        saw_429 = False
        for _ in range(10):
            st_code, _ = _http_post("127.0.0.1", srv.port, "/v1/traces", body, auth_headers)
            if st_code == 429:
                saw_429 = True
                break
        assert saw_429 is True

    # run_otlp_receiver(..., serve=False) produces startup info + copy-ready env snippet
    info = eos_finops_parsers.run_otlp_receiver(repo, host="127.0.0.1", port=0, serve=False)
    assert info["ok"] is True
    assert "OTEL_EXPORTER_OTLP_HEADERS" in info["env_snippet"]

    # Symlinked token file must fail closed
    tok_path = eos_finops_parsers.otlp_token_path(repo)
    tok_path.unlink()
    os.symlink(tmp_path / "outside_tok", tok_path)
    with pytest.raises(ValueError, match="symlinked"):
        eos_finops_parsers.OtlpLoopbackServer(repo, host="127.0.0.1", port=0)
    tok_path.unlink()

    sink = eos_finops_parsers.otlp_ingest_path(repo)
    assert sink.is_file()
    assert stat.S_IMODE(sink.stat().st_mode) == 0o600
    lines = [json.loads(ln) for ln in sink.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) >= 2
    for rec in lines:
        assert set(rec.keys()) == set(eos_finops_parsers.ALLOWLISTED_OTLP_FIELDS)
    raw_sink = sink.read_text(encoding="utf-8")
    assert "SECRET USER PROMPT" not in raw_sink
    assert "http-conv-secret" not in raw_sink
    assert "private-user@example.com" not in raw_sink

    ledger_events = eos_device.load_usage_ledger(repo)["events"]
    assert len(ledger_events) >= 2


def test_ingest_opencode_sqlite_isolated_ro_and_zero_prompt_leak(tmp_path: Path) -> None:
    repo, _ep = _init_repo(tmp_path)
    oc_dir = tmp_path / "opencode_data"
    oc_dir.mkdir()
    db_path = oc_dir / "opencode.sqlite"

    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE message (
            id TEXT PRIMARY KEY,
            session_id TEXT,
            model_id TEXT,
            provider_id TEXT,
            input_tokens INTEGER,
            output_tokens INTEGER,
            cache_read_tokens INTEGER,
            cache_write_tokens INTEGER,
            duration_ms REAL,
            created_at TEXT,
            prompt TEXT,
            completion TEXT,
            tool_arguments TEXT,
            user_email TEXT
        )
        """
    )
    conn.execute(
        """
        INSERT INTO message VALUES (
            'msg-1', 'oc-secret-session', 'claude-sonnet-4-5', 'anthropic',
            1500, 300, 200, 50, 820.5, '2026-12-09T10:00:00Z',
            'TOP_SECRET_PROMPT_TEXT', 'TOP_SECRET_COMPLETION', '{"token":"xyz"}', 'oc@example.com'
        )
        """
    )
    conn.commit()
    conn.close()

    res = eos_finops_parsers.ingest_opencode_sqlite(
        db_path,
        repo_root=repo,
        allowed_root=oc_dir,
        limit=100,
    )
    assert res["ingested_events"] == 1
    assert len(res["events"]) == 1
    ev = res["events"][0]
    assert ev["tool"] == "opencode"
    assert ev["model"] == "anthropic/claude-sonnet-4-5"
    assert ev["input_tokens"] == 1500
    assert ev["output_tokens"] == 300
    assert ev["cache_read_tokens"] == 200
    assert ev["cache_write_tokens"] == 50
    assert len(ev["session_id"]) == 16
    assert ev["session_id"] != "oc-secret-session"

    serialized = json.dumps(res)
    for forbidden in ("TOP_SECRET_PROMPT_TEXT", "TOP_SECRET_COMPLETION", "oc@example.com", "oc-secret-session"):
        assert forbidden not in serialized

    ledger_text = eos_device.usage_ledger_path(repo).read_text(encoding="utf-8")
    assert "TOP_SECRET_PROMPT_TEXT" not in ledger_text
    assert "oc-secret-session" not in ledger_text

    # Idempotent re-run skips duplicate
    res2 = eos_finops_parsers.ingest_opencode_sqlite(db_path, repo_root=repo, allowed_root=oc_dir)
    assert res2["ingested_events"] == 0
    assert res2["skipped_duplicates"] == 1

    # Bounded LIMIT enforcement
    multi_db = oc_dir / "multi.sqlite"
    mconn = sqlite3.connect(str(multi_db))
    mconn.execute("CREATE TABLE message (id TEXT PRIMARY KEY, input_tokens INTEGER, output_tokens INTEGER)")
    for i in range(5):
        mconn.execute("INSERT INTO message VALUES (?, ?, ?)", (f"m-{i}", 100 + i, 20))
    mconn.commit()
    mconn.close()
    res_lim = eos_finops_parsers.ingest_opencode_sqlite(multi_db, repo_root=repo, allowed_root=oc_dir, limit=2, dry_run=True)
    assert len(res_lim["events"]) == 2

    # Symlink rejection
    outside_db = tmp_path / "outside.sqlite"
    outside_db.write_bytes(db_path.read_bytes())
    sym_db = oc_dir / "escape.sqlite"
    os.symlink(outside_db, sym_db)
    res_sym = eos_finops_parsers.ingest_opencode_sqlite(sym_db, repo_root=repo, allowed_root=oc_dir)
    assert res_sym["events"] == []
    assert any(w["code"] == "symlink_rejected" for w in res_sym["warnings"])

    # Corrupt / poisoned SQLite file returns structured sqlite_error warning instead of crashing
    bad_db = oc_dir / "corrupt.sqlite"
    bad_db.write_bytes(b"SQLite format 3\x00poison")
    res_bad = eos_finops_parsers.ingest_opencode_sqlite(bad_db, repo_root=repo, allowed_root=oc_dir)
    assert res_bad["events"] == []
    assert any(w["code"] == "sqlite_error" for w in res_bad["warnings"])

    # Opt-in ingest_local_sessions with antigravity + opencode (skipping .pb)
    ag_dir = tmp_path / "ag_optin"
    ag_dir.mkdir()
    (ag_dir / "conv.pb").write_bytes(b"\x08\x96\x01binary-pb")
    (ag_dir / "telemetry.jsonl").write_text(
        json.dumps(_sample_otlp_traces_payload(session_id="optin-ag")) + "\n",
        encoding="utf-8",
    )
    repo2, _ep2 = _init_repo(tmp_path, name="optin_repo")
    res_opt = eos_finops_parsers.ingest_local_sessions(
        repo2,
        tools=("opencode", "antigravity"),
        search_roots={"opencode": oc_dir, "antigravity": ag_dir},
    )
    assert res_opt["by_tool"]["opencode"]["supported"] is True
    assert res_opt["by_tool"]["opencode"]["deferred"] is False
    assert res_opt["by_tool"]["antigravity"]["supported"] is True
    assert res_opt["by_tool"]["antigravity"]["deferred"] is False
    # 1 from opencode.sqlite + 5 from multi.sqlite + 1 from telemetry.jsonl = 7
    assert res_opt["ingested_events"] == 7


def test_devin_acus_validation_pricing_override_and_rollup(tmp_path: Path) -> None:
    repo, _ep = _init_repo(tmp_path)

    # Reject NaN, inf, negative, bool acus
    for bad_acus in (-0.5, float("nan"), float("inf"), float("-inf"), True):
        with pytest.raises(ValueError, match="acus"):
            eos_finops.record_explicit_usage(repo, tool="devin", acus=bad_acus)
        with pytest.raises(ValueError, match="acus"):
            eos_finops.estimate_event_cost(repo, tool="devin", acus=bad_acus)

    # Default fallback rate ($2.25/ACU)
    tbl_default = eos_finops.load_pricing_table(repo)
    assert tbl_default["devin_acu_usd"] == pytest.approx(2.25)
    assert tbl_default["default_acu_usd"] == pytest.approx(2.25)
    assert tbl_default["models"]["devin"]["acu_usd"] == pytest.approx(2.25)

    # Override via .eos-local/pricing.json using models.devin.acu_usd
    local_p = eos_finops.local_pricing_path(repo)
    local_p.parent.mkdir(parents=True, exist_ok=True)
    local_p.write_text(
        json.dumps({
            "effective_date": "2026-12-09",
            "models": {"devin": {"acu_usd": 3.5, "billing_mode": "api"}},
        }),
        encoding="utf-8",
    )
    tbl_override = eos_finops.load_pricing_table(repo)
    assert tbl_override["devin_acu_usd"] == pytest.approx(3.5)

    now_ep = 1_800_000_000.0
    old_ep = now_ep - (10 * 86400.0)
    out = eos_finops.record_explicit_usage(
        repo,
        card_uid="EPIC_000_EOS/S1-01",
        tool="devin",
        acus=2.5,
        source_fingerprint="devin-acu-fp-1",
        now_epoch=old_ep,
    )
    assert out["cost_source"] == "user_pricing_table"
    assert out["event"]["cost_usd"] == pytest.approx(8.75)
    assert out["event"]["acus"] == pytest.approx(2.5)

    # Trigger >7-day prune to verify rollup preserves total_acus
    eos_finops.record_explicit_usage(
        repo,
        card_uid="EPIC_000_EOS/S1-02",
        tool="devin",
        acus=1.0,
        source_fingerprint="devin-acu-fp-2",
        now_epoch=now_ep,
    )
    rollup = eos_finops.load_finops_rollup(repo)
    assert rollup["summary"]["total_acus"] == pytest.approx(2.5)

    lb = eos_finops.compute_finops_leaderboard(repo)
    assert lb["summary"]["total_acus"] == pytest.approx(3.5)
    devin_row = next(r for r in lb["rows"] if r["tool"] == "devin")
    assert devin_row["total_acus"] == pytest.approx(3.5)
