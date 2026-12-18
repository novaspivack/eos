"""Regression tests for EOS v1.10.3: fast 1-command upgrade, repo-scoped Claude/Codex FinOps,
1-click POST /api/finops/ingest Dashboard endpoint, and RFC-compliant 304 Not Modified responses."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_device  # noqa: E402
import cns_finops  # noqa: E402
import cns_finops_parsers  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


def _recent_ts(offset_s: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=2) + timedelta(seconds=offset_s)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _init_git_repo(tmp_path: Path, name: str = "proj_a") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init eos repo")
    return repo


# ---------------------------------------------------------------------------
# S1-02: Repo-scoped Claude Code & Codex ingestion + claude-haiku-5-5 pricing
# ---------------------------------------------------------------------------


def test_claude_and_codex_repo_scoping_and_all_repos_opt_out(tmp_path: Path) -> None:
    repo_a = tmp_path / "alpha_repo"
    repo_b = tmp_path / "beta_repo"
    (repo_a / "specs").mkdir(parents=True)
    (repo_b / "specs").mkdir(parents=True)

    # Claude Code encoded project directories + ancestor dir
    claude_root = tmp_path / "claude_projects"
    slug_a = cns_finops_parsers._encode_claude_project_slug(str(repo_a.resolve()))
    slug_b = cns_finops_parsers._encode_claude_project_slug(str(repo_b.resolve()))
    slug_parent = cns_finops_parsers._encode_claude_project_slug(str(tmp_path.resolve()))

    (claude_root / slug_a).mkdir(parents=True)
    (claude_root / slug_b).mkdir(parents=True)
    (claude_root / slug_parent).mkdir(parents=True)

    def _claude_line(sid: str, cwd: str, in_tok: int) -> str:
        return json.dumps(
            {
                "type": "assistant",
                "timestamp": _recent_ts(0),
                "sessionId": sid,
                "cwd": cwd,
                "message": {
                    "model": "claude-haiku-5-5",
                    "usage": {"input_tokens": in_tok, "output_tokens": 100},
                },
            }
        ) + "\n"

    (claude_root / slug_a / "s_a.jsonl").write_text(_claude_line("cl-a", str(repo_a.resolve()), 1000), encoding="utf-8")
    (claude_root / slug_b / "s_b.jsonl").write_text(_claude_line("cl-b", str(repo_b.resolve()), 9000), encoding="utf-8")
    # Ancestor dir with a session belonging to repo_b (must be skipped for repo_a)
    (claude_root / slug_parent / "s_parent_b.jsonl").write_text(
        _claude_line("cl-pb", str(repo_b.resolve()), 8000), encoding="utf-8"
    )
    # Ancestor dir with a session belonging to repo_a (must be included for repo_a)
    (claude_root / slug_parent / "s_parent_a.jsonl").write_text(
        _claude_line("cl-pa", str(repo_a.resolve()), 500), encoding="utf-8"
    )

    # Codex sessions with session_meta.payload.cwd
    codex_root = tmp_path / "codex_sessions"
    codex_root.mkdir()

    def _codex_lines(sid: str, cwd: str, in_tok: int) -> str:
        return "\n".join(
            [
                json.dumps({"type": "session_meta", "timestamp": _recent_ts(0), "payload": {"id": sid, "cwd": cwd, "model": "gpt-6.2-preview"}}),
                json.dumps({"type": "event_msg", "timestamp": _recent_ts(5), "payload": {"type": "token_count", "info": {"last_token_usage": {"input_tokens": in_tok, "output_tokens": 50}}}}),
            ]
        ) + "\n"

    (codex_root / "cx_a.jsonl").write_text(_codex_lines("cx-a", str(repo_a.resolve()), 2000), encoding="utf-8")
    # Large >20KB session_meta line (matching real Codex base_instructions headers) must still scope out repo_b!
    big_meta = json.dumps(
        {
            "type": "session_meta",
            "timestamp": _recent_ts(0),
            "payload": {
                "id": "cx-b",
                "cwd": str(repo_b.resolve()),
                "model": "gpt-6.2-preview",
                "base_instructions": {"text": "x" * 24000},
            },
        }
    )
    big_ev = json.dumps(
        {
            "type": "event_msg",
            "timestamp": _recent_ts(5),
            "payload": {"type": "token_count", "info": {"last_token_usage": {"input_tokens": 7000, "output_tokens": 50}}},
        }
    )
    (codex_root / "cx_b.jsonl").write_text(big_meta + "\n" + big_ev + "\n", encoding="utf-8")

    # Default repo_scoped=True ingests ONLY repo_a sessions (2 Claude + 1 Codex)
    res_scoped = cns_finops_parsers.ingest_local_sessions(
        repo_a,
        tools=("claude", "codex"),
        search_roots={"claude": [claude_root], "codex": [codex_root]},
        dry_run=False,
    )
    assert res_scoped["by_tool"]["claude"]["ingested_events"] == 2
    assert res_scoped["by_tool"]["claude"]["skipped_out_of_scope"] == 2
    assert res_scoped["by_tool"]["claude"]["cost_usd"] > 0.0  # claude-haiku-5-5 priced!
    assert res_scoped["by_tool"]["codex"]["ingested_events"] == 1
    assert res_scoped["by_tool"]["codex"]["skipped_out_of_scope"] == 1
    assert res_scoped["ingested_events"] == 3

    # Second run hits cached scope_ok: False and ingests 0 duplicates
    res_repeat = cns_finops_parsers.ingest_local_sessions(
        repo_a,
        tools=("claude", "codex"),
        search_roots={"claude": [claude_root], "codex": [codex_root]},
        dry_run=False,
    )
    assert res_repeat["ingested_events"] == 0
    assert res_repeat["by_tool"]["claude"]["skipped_out_of_scope"] == 2
    assert res_repeat["by_tool"]["codex"]["skipped_out_of_scope"] == 1

    # Opt-out repo_scoped=False (--all-repos) picks up the remaining 3 repo_b sessions too
    res_all = cns_finops_parsers.ingest_local_sessions(
        repo_a,
        tools=("claude", "codex"),
        search_roots={"claude": [claude_root], "codex": [codex_root]},
        dry_run=False,
        repo_scoped=False,
    )
    assert res_all["ingested_events"] == 3


def test_claude_haiku_55_fallback_pricing(tmp_path: Path) -> None:
    est = cns_finops.estimate_event_cost(
        tmp_path,
        model="claude-haiku-5-5-high",
        tool="claude",
        input_tokens=1_000_000,
        output_tokens=100_000,
    )
    assert est["cost_source"] == "estimated_fallback"
    assert est["matched_model"] == "claude-haiku-5-5"
    assert est["cost_usd"] == pytest.approx(1.50)


# ---------------------------------------------------------------------------
# S1-01: Fast single-command install.py --upgrade with --no-epics & auto-ingest
# ---------------------------------------------------------------------------


def test_install_upgrade_fast_no_epics_and_auto_ingest_flag(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "upgrade_proj")

    # Seed a hermetic fake HOME with a Codex session scoped to this repo
    fake_home = tmp_path / "fake_home"
    cx_dir = fake_home / ".codex" / "sessions"
    cx_dir.mkdir(parents=True)
    (cx_dir / "sess.jsonl").write_text(
        "\n".join(
            [
                json.dumps({"type": "session_meta", "timestamp": _recent_ts(0), "payload": {"id": "up-cx-1", "cwd": str(repo.resolve()), "model": "gpt-6.2-preview"}}),
                json.dumps({"type": "event_msg", "timestamp": _recent_ts(5), "payload": {"type": "token_count", "info": {"last_token_usage": {"input_tokens": 5000, "output_tokens": 500}}}}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    env = dict(os.environ)
    env["HOME"] = str(fake_home)
    env.pop("CNS_SKIP_UPGRADE_INGEST", None)

    # 1. --upgrade --no-ingest skips FinOps ingestion (0 events in usage_ledger)
    proc_no_ing = subprocess.run(
        [sys.executable, str(SCRIPTS / "install.py"), "--destination", str(repo), "--upgrade", "--no-ingest"],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    assert proc_no_ing.returncode == 0, f"stdout={proc_no_ing.stdout}\nstderr={proc_no_ing.stderr}"
    assert "Running quick post-upgrade check..." in proc_no_ing.stdout
    assert "FinOps telemetry:" not in proc_no_ing.stdout
    assert len(cns_device.load_usage_ledger(repo)["events"]) == 0

    # 2. Default --upgrade runs quick post-upgrade doctor AND auto-ingests repo-scoped FinOps usage
    t0 = time.monotonic()
    proc_ing = subprocess.run(
        [sys.executable, str(SCRIPTS / "install.py"), "--destination", str(repo), "--upgrade"],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    elapsed = time.monotonic() - t0
    assert proc_ing.returncode == 0, f"stdout={proc_ing.stdout}\nstderr={proc_ing.stderr}"
    assert "Refreshing repo-scoped FinOps usage telemetry..." in proc_ing.stdout
    assert "ingested 1 new event(s)" in proc_ing.stdout
    assert elapsed < 15.0
    assert len(cns_device.load_usage_ledger(repo)["events"]) == 1


# ---------------------------------------------------------------------------
# S1-03: POST /api/finops/ingest, 304 Not Modified header fix & 14 UI locales
# ---------------------------------------------------------------------------


def _http_req(
    port: int,
    method: str,
    path: str,
    *,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10.0)
    try:
        req_headers = {"Host": f"127.0.0.1:{port}"}
        if headers:
            req_headers.update(headers)
        conn.request(method, path, body=body, headers=req_headers)
        resp = conn.getresponse()
        raw = resp.read()
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, resp_headers, raw
    finally:
        conn.close()


def test_dashboard_finops_ingest_endpoint_and_304_no_content_length(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_git_repo(tmp_path, "dash_proj")
    fake_home = tmp_path / "dash_home"
    cx_dir = fake_home / ".codex" / "sessions"
    cx_dir.mkdir(parents=True)
    (cx_dir / "dash_cx.jsonl").write_text(
        "\n".join(
            [
                json.dumps({"type": "session_meta", "timestamp": _recent_ts(0), "payload": {"id": "dash-1", "cwd": str(repo.resolve()), "model": "gpt-5.3"}}),
                json.dumps({"type": "event_msg", "timestamp": _recent_ts(5), "payload": {"type": "token_count", "info": {"last_token_usage": {"input_tokens": 4000, "output_tokens": 400}}}}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HOME", str(fake_home))

    # Read-only server must reject POST /api/finops/ingest with 405
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic_mod)
    port_ro = srv_ro.server_address[1]
    th_ro = threading.Thread(target=srv_ro.serve_forever, daemon=True)
    th_ro.start()
    try:
        st, _hdrs, _raw = _http_req(port_ro, "POST", "/api/finops/ingest", body=b"{}", headers={"Content-Type": "application/json"})
        assert st == 405
    finally:
        srv_ro.shutdown()
        srv_ro.server_close()

    # Writable server enforces CSRF, returns fresh leaderboard on POST /api/finops/ingest,
    # and omits Content-Length on 304 Not Modified responses.
    srv_w = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    port_w = srv_w.server_address[1]
    csrf = srv_w.cns_csrf_token
    th_w = threading.Thread(target=srv_w.serve_forever, daemon=True)
    th_w.start()
    try:
        # Missing CSRF -> 403
        st_no_csrf, _, _ = _http_req(port_w, "POST", "/api/finops/ingest", body=b"{}", headers={"Content-Type": "application/json"})
        assert st_no_csrf == 403

        # Invalid since_hours -> 400
        st_bad, _, _ = _http_req(
            port_w,
            "POST",
            "/api/finops/ingest",
            body=json.dumps({"since_hours": -5}).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-SwarmCNS-CSRF": csrf},
        )
        assert st_bad == 400

        # Valid POST /api/finops/ingest -> 200 + ingested event + fresh leaderboard
        st_ok, _, raw_ok = _http_req(
            port_w,
            "POST",
            "/api/finops/ingest",
            body=b"{}",
            headers={"Content-Type": "application/json", "X-SwarmCNS-CSRF": csrf},
        )
        assert st_ok == 200
        payload = json.loads(raw_ok.decode("utf-8"))
        assert payload["ok"] is True
        assert payload["ingested_events"] == 1
        assert isinstance(payload["leaderboard"], dict)
        assert payload["leaderboard"]["summary"]["has_cost_telemetry"] is True

        # Conditional GET /api/board -> 200 with ETag, then 304 WITHOUT Content-Length
        st_b1, hdrs_b1, _ = _http_req(port_w, "GET", "/api/board")
        assert st_b1 == 200
        etag = hdrs_b1.get("etag")
        assert etag
        st_b2, hdrs_b2, raw_b2 = _http_req(port_w, "GET", "/api/board", headers={"If-None-Match": etag})
        assert st_b2 == 304
        assert raw_b2 == b""
        assert "content-length" not in hdrs_b2
        assert hdrs_b2.get("cache-control") == "no-cache"

        # Query-param ?if_none_match=<etag> returns compact 200 {"unchanged": true} (0 Chromium ERR_ABORTED)
        import urllib.parse

        q_inm = urllib.parse.quote(etag, safe="")
        st_b3, _hdrs_b3, raw_b3 = _http_req(port_w, "GET", f"/api/board?if_none_match={q_inm}")
        assert st_b3 == 200
        assert json.loads(raw_b3.decode("utf-8")) == {"unchanged": True, "etag": etag}

        st_s1, hdrs_s1, _ = _http_req(port_w, "GET", "/api/snapshot.json")
        assert st_s1 == 200
        s_etag = hdrs_s1.get("etag")
        assert s_etag
        sq_inm = urllib.parse.quote(s_etag, safe="")
        st_s2, _hdrs_s2, raw_s2 = _http_req(port_w, "GET", f"/api/snapshot.json?if_none_match={sq_inm}")
        assert st_s2 == 200
        assert json.loads(raw_s2.decode("utf-8")) == {"unchanged": True, "etag": s_etag}
    finally:
        srv_w.shutdown()
        srv_w.server_close()


def test_finops_ingest_i18n_keys_present_across_all_14_locales() -> None:
    i18n_dir = FRAMEWORK / "site_assets" / "i18n"
    locales = json.loads((i18n_dir / "locales.json").read_text(encoding="utf-8"))
    assert len(locales) >= 14
    required = {
        "finops.ingest_btn",
        "finops.ingest_running",
        "finops.ingest_done",
        "finops.ingest_none",
        "finops.ingest_failed",
    }
    for loc in locales:
        code = loc["code"]
        catalog = json.loads((i18n_dir / f"{code}.json").read_text(encoding="utf-8"))
        missing = required - set(catalog.keys())
        assert not missing, f"Locale {code} missing keys: {missing}"


def test_claude_scoping_blocks_sibling_prefix_collision_nested_subagents_and_relative_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo_eos = tmp_path / "eos"
    repo_eos_docs = tmp_path / "eos-docs"
    repo_other = tmp_path / "other_proj"
    for r in (repo_eos, repo_eos_docs, repo_other):
        (r / "specs").mkdir(parents=True)

    claude_root = tmp_path / "claude_projects"
    slug_docs = cns_finops_parsers._encode_claude_project_slug(str(repo_eos_docs.resolve()))
    slug_other = cns_finops_parsers._encode_claude_project_slug(str(repo_other.resolve()))

    # 1. Sibling prefix collision: eos-docs slug starts with eos slug + "-", MUST be rejected via cwd!
    (claude_root / slug_docs).mkdir(parents=True)
    (claude_root / slug_docs / "docs_sess.jsonl").write_text(
        json.dumps(
            {
                "type": "assistant",
                "timestamp": _recent_ts(0),
                "sessionId": "docs-1",
                "cwd": str(repo_eos_docs.resolve()),
                "message": {"model": "claude-haiku-5-5", "usage": {"input_tokens": 500, "output_tokens": 50}},
            }
        )
        + "\n",
        encoding="utf-8",
    )

    # 2. Nested Claude subagent log under unrelated repo without cwd -> MUST be rejected via ancestor project slug!
    sub_dir = claude_root / slug_other / "sess-xyz" / "subagents"
    sub_dir.mkdir(parents=True)
    (sub_dir / "agent-1.jsonl").write_text(
        json.dumps(
            {
                "type": "assistant",
                "timestamp": _recent_ts(0),
                "sessionId": "sub-1",
                "message": {"model": "claude-haiku-5-5", "usage": {"input_tokens": 700, "output_tokens": 70}},
            }
        )
        + "\n",
        encoding="utf-8",
    )

    # 3. Relative cwd must NOT resolve against process cwd (even when os.getcwd() == repo_eos!)
    monkeypatch.chdir(repo_eos)
    assert cns_finops_parsers._path_within_scope_roots(".", [repo_eos]) is False
    assert cns_finops_parsers._path_within_scope_roots("specs", [repo_eos]) is False
    assert cns_finops_parsers._path_within_scope_roots(str(repo_eos / "specs"), [repo_eos]) is True

    res = cns_finops_parsers.ingest_local_sessions(
        repo_eos,
        tools=("claude",),
        search_roots={"claude": [claude_root]},
        dry_run=True,
    )
    assert res["ingested_events"] == 0
    assert res["by_tool"]["claude"]["skipped_out_of_scope"] == 2

