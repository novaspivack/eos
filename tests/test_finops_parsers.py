"""Unit and integration tests for opt-in FinOps session-log parsers & explicit usage helpers."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eos_board  # noqa: E402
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


def _init_repo(tmp_path: Path, name: str = "parser_proj") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init eos repo")
    ep_dir = repo / "specs" / "EPIC_000_EOS"
    return repo, ep_dir


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    status: str = "in_progress",
    stage: str = "S1",
    session_id: str | None = None,
    claimed_session_id: str | None = None,
    agent: str | None = None,
    claim_epoch: int | None = None,
    evidence: list[str] | None = None,
) -> Path:
    work_dir = ep_dir / "_eos" / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "id": card_id,
        "title": f"Test card {card_id}",
        "stage": stage,
        "status": status,
        "depends_on": [],
        "evidence": evidence or [],
    }
    if session_id is not None:
        meta["session_id"] = session_id
    if claimed_session_id is not None:
        meta["claimed_session_id"] = claimed_session_id
    if agent is not None:
        meta["agent"] = agent
    if claim_epoch is not None:
        meta["claim_epoch"] = claim_epoch

    card_path = work_dir / f"{card_id}.md"
    card_path.write_text(
        f"---\n{yaml.safe_dump(meta, sort_keys=False)}---\n\n# {card_id}\n\n## History\n\n- 2026-12-08 10:00 ET — created.\n",
        encoding="utf-8",
    )
    return card_path


def _write_jsonl(path: Path, entries: list[dict[str, Any] | str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for item in entries:
        lines.append(item if isinstance(item, str) else json.dumps(item))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_parse_claude_jsonl_usage_partial_trailing_and_warnings(tmp_path: Path) -> None:
    log_path = tmp_path / "claude" / "proj-a" / "sess-c1.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    complete_lines = [
        json.dumps({"type": "user", "sessionId": "sess-c1", "message": {"role": "user", "content": "hi"}}),
        json.dumps({
            "type": "assistant",
            "sessionId": "sess-c1",
            "timestamp": "2026-12-08T12:00:00Z",
            "message": {
                "role": "assistant",
                "model": "claude-sonnet-4-5-20250929",
                "usage": {
                    "input_tokens": 1000,
                    "output_tokens": 250,
                    "cache_read_input_tokens": 4000,
                    "cache_creation_input_tokens": 500,
                },
            },
        }),
        json.dumps({
            "type": "assistant",
            "sessionId": "sess-c1",
            "timestamp": "2026-12-08T12:01:00Z",
            "message": {"role": "assistant", "model": "claude-sonnet-4-5-20250929"},
        }),
        json.dumps({"type": "future_weird_event", "sessionId": "sess-c1", "data": 1}),
    ]
    partial_tail = '{"type": "assistant", "sessionId": "sess-c1", "message": {"usage": {"input_tokens": 200'
    raw_bytes = ("\n".join(complete_lines) + "\n" + partial_tail).encode("utf-8")
    log_path.write_bytes(raw_bytes)

    res1 = eos_finops_parsers.parse_claude_jsonl(log_path, offset=0, allowed_root=tmp_path / "claude")
    assert len(res1["events"]) == 1
    ev = res1["events"][0]
    assert ev["tool"] == "claude"
    assert ev["model"] == "claude-sonnet-4-5-20250929"
    assert ev["model_family"] == "anthropic_claude"
    assert ev["session_id"] == "sess-c1"
    assert ev["input_tokens"] == 1000
    assert ev["output_tokens"] == 250
    assert ev["cache_read_tokens"] == 4000
    assert ev["cache_creation_tokens"] == 500
    assert ev["tokens"] == 5750
    assert ev["source_fingerprint"].startswith("sha256:")

    warn_codes = {w["code"] for w in res1["parse_warnings"]}
    assert "missing_usage" in warn_codes
    assert "unrecognized_event" in warn_codes
    # Cursor must stop right before the partial trailing line
    expected_offset = len(("\n".join(complete_lines) + "\n").encode("utf-8"))
    assert res1["new_offset"] == expected_offset

    # Finish writing the partial trailing line and parse from new_offset
    rest_of_line = ', "output_tokens": 50}, "model": "claude-sonnet-4-5"}}\n'
    with log_path.open("ab") as fh:
        fh.write(rest_of_line.encode("utf-8"))

    res2 = eos_finops_parsers.parse_claude_jsonl(
        log_path,
        offset=res1["new_offset"],
        allowed_root=tmp_path / "claude",
        initial_session_id=res1["context_session_id"],
        initial_model=res1["context_model"],
    )
    assert len(res2["events"]) == 1
    assert res2["events"][0]["input_tokens"] == 200
    assert res2["events"][0]["output_tokens"] == 50
    assert res2["events"][0]["tokens"] == 250
    assert res2["new_offset"] == log_path.stat().st_size


def test_parse_codex_jsonl_flat_and_date_nested_layouts(tmp_path: Path) -> None:
    codex_root = tmp_path / "codex"
    nested = codex_root / "2026" / "12" / "08" / "rollout-2026-12-08T10-00-00-abc.jsonl"
    _write_jsonl(
        nested,
        [
            {
                "type": "session_meta",
                "timestamp": "2026-12-08T10:00:00Z",
                "payload": {"id": "sess-codex-nested", "model": "gpt-5-codex"},
            },
            {
                "type": "event_msg",
                "timestamp": "2026-12-08T10:00:10Z",
                "payload": {
                    "type": "token_count",
                    "info": {
                        "last_token_usage": {
                            "input_tokens": 1200,
                            "cached_input_tokens": 300,
                            "output_tokens": 150,
                        },
                        "total_token_usage": {
                            "input_tokens": 99999,
                            "cached_input_tokens": 99999,
                            "output_tokens": 99999,
                        },
                    },
                },
            },
            {
                "type": "event_msg",
                "timestamp": "2026-12-08T10:00:20Z",
                "payload": {"type": "token_count", "info": None},
            },
            {
                "type": "response.completed",
                "timestamp": "2026-12-08T10:01:00Z",
                "response": {
                    "id": "resp_1",
                    "model": "gpt-5-codex",
                    "usage": {
                        "input_tokens": 800,
                        "input_tokens_details": {"cached_tokens": 200},
                        "output_tokens": 100,
                        "total_tokens": 900,
                    },
                },
            },
            {
                "type": "response.completed",
                "timestamp": "2026-12-08T10:02:00Z",
                "response": {"id": "resp_2", "model": "gpt-5-codex"},
            },
        ],
    )

    res = eos_finops_parsers.parse_codex_jsonl(nested, allowed_root=codex_root)
    assert len(res["events"]) == 2
    ev0, ev1 = res["events"]
    assert ev0["tool"] == "codex"
    assert ev0["session_id"] == "sess-codex-nested"
    assert ev0["model"] == "gpt-5-codex"
    assert ev0["model_family"] == "openai"
    assert ev0["input_tokens"] == 1200
    assert ev0["cache_read_tokens"] == 300
    assert ev0["output_tokens"] == 150
    assert ev0["tokens"] == 1650  # uses last_token_usage, NOT cumulative total_token_usage

    assert ev1["input_tokens"] == 800
    assert ev1["cache_read_tokens"] == 200
    assert ev1["output_tokens"] == 100
    assert ev1["tokens"] == 900

    # Two missing-usage lines (token_count with info=None + response.completed without usage)
    missing_warns = [w for w in res["parse_warnings"] if w["code"] == "missing_usage"]
    assert len(missing_warns) == 2

    # Direct flat layout + incremental offset header recovery
    flat = codex_root / "sess-codex-flat.jsonl"
    _write_jsonl(
        flat,
        [
            {"type": "session_meta", "payload": {"id": "sess-codex-flat", "model": "o3"}},
            {"type": "token_count", "timestamp": "2026-12-08T11:00:00Z", "usage": {"input_tokens": 400, "output_tokens": 50}},
        ],
    )
    first_line_len = len(flat.read_bytes().splitlines(keepends=True)[0])
    tail_res = eos_finops_parsers.parse_codex_jsonl(flat, offset=first_line_len, allowed_root=codex_root)
    assert len(tail_res["events"]) == 1
    assert tail_res["events"][0]["session_id"] == "sess-codex-flat"
    assert tail_res["events"][0]["model"] == "o3"


def test_deferred_tools_return_structured_warning_without_touching_pb_or_sqlite(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, _ep = _init_repo(tmp_path)
    opencode_dir = tmp_path / "opencode_db"
    opencode_dir.mkdir()
    sqlite_file = opencode_dir / "opencode.sqlite"
    sqlite_file.write_bytes(b"SQLite format 3\x00poison")

    ag_dir = tmp_path / "antigravity_brain"
    ag_dir.mkdir()
    pb_file = ag_dir / "conv-123.pb"
    pb_file.write_bytes(b"\x08\x96\x01\x00binary-pb")

    opened_paths: list[str] = []
    orig_open = Path.open

    def _spy_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        opened_paths.append(str(self))
        return orig_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", _spy_open)

    # v1.6.0 promoted opencode (isolated RO-SQLite) and antigravity (OTLP JSONL)
    # into SUPPORTED_INGEST_TOOLS while preserving BINARY_LOG_SUFFIXES so the
    # JSONL scanner never opens .pb or .sqlite via Path.open.
    res = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("opencode", "antigravity", "devin"),
        search_roots={"opencode": opencode_dir, "antigravity": ag_dir},
    )
    assert res["ingested_events"] == 0
    assert res["by_tool"]["devin"]["supported"] is False
    assert res["by_tool"]["devin"]["deferred"] is False
    assert ".sqlite" in eos_finops_parsers.BINARY_LOG_SUFFIXES
    assert ".pb" in eos_finops_parsers.BINARY_LOG_SUFFIXES

    warn_tools = {w["tool"]: w for w in res["warnings"]}
    assert warn_tools["devin"]["code"] == "explicit_only_tool"
    assert "eos usage record" in warn_tools["devin"]["message"]

    assert str(sqlite_file) not in opened_paths
    assert str(pb_file) not in opened_paths


def test_symlink_escape_refused_and_binary_skipped_and_reads_bounded(tmp_path: Path) -> None:
    repo, _ep = _init_repo(tmp_path)
    claude_root = tmp_path / "claude_root"
    (claude_root / "proj").mkdir(parents=True)

    outside_dir = tmp_path / "outside_secrets"
    outside_dir.mkdir()
    outside_file = outside_dir / "secret.jsonl"
    _write_jsonl(
        outside_file,
        [
            {
                "type": "assistant",
                "sessionId": "stolen-sess",
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 999, "output_tokens": 111}},
            }
        ],
    )
    outside_subdir = outside_dir / "nested"
    outside_subdir.mkdir()
    _write_jsonl(
        outside_subdir / "more.jsonl",
        [
            {
                "type": "assistant",
                "sessionId": "stolen-sess-2",
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 888, "output_tokens": 222}},
            }
        ],
    )

    escape_file_link = claude_root / "proj" / "escape.jsonl"
    escape_dir_link = claude_root / "escape_dir"
    os.symlink(outside_file, escape_file_link)
    os.symlink(outside_subdir, escape_dir_link)

    # Also drop a binary .pb file inside claude_root (must be skipped cleanly)
    (claude_root / "proj" / "ignored.pb").write_bytes(b"\x00\x01\x02")

    res = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude",),
        search_roots={"claude": claude_root},
    )
    assert res["ingested_events"] == 0
    assert res["files_scanned"] == 0
    symlink_warns = [w for w in res["warnings"] if w["code"] == "symlink_rejected"]
    assert len(symlink_warns) >= 2

    # Direct parse_claude_jsonl with allowed_root also refuses escaping symlink
    direct_refusal = eos_finops_parsers.parse_claude_jsonl(escape_file_link, allowed_root=claude_root)
    assert direct_refusal["events"] == []
    assert any(w["code"] == "symlink_rejected" for w in direct_refusal["parse_warnings"])

    # Direct binary .pb refusal
    pb_res = eos_finops_parsers.parse_claude_jsonl(claude_root / "proj" / "ignored.pb", allowed_root=claude_root)
    assert pb_res["events"] == []
    assert any(w["code"] == "binary_file_skipped" for w in pb_res["parse_warnings"])

    # Bounded read limits (max_lines_per_file)
    many_file = claude_root / "proj" / "many.jsonl"
    _write_jsonl(
        many_file,
        [
            {
                "type": "assistant",
                "sessionId": "bounded-s",
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 10 + i, "output_tokens": 5}},
            }
            for i in range(5)
        ],
    )
    bounded = eos_finops_parsers.parse_claude_jsonl(many_file, max_lines_per_file=2, allowed_root=claude_root)
    assert len(bounded["events"]) == 2
    assert any(w["code"] == "max_lines_reached" for w in bounded["parse_warnings"])


def test_cursor_idempotency_append_tailing_and_0600_mode(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _write_card(ep_dir, "S1-01", session_id="sess-idem")

    claude_root = tmp_path / "claude"
    log_file = claude_root / "p1" / "sess-idem.jsonl"
    _write_jsonl(
        log_file,
        [
            {
                "type": "assistant",
                "sessionId": "sess-idem",
                "timestamp": "2026-12-08T14:00:00Z",
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 1000, "output_tokens": 200}},
            },
            {
                "type": "assistant",
                "sessionId": "sess-idem",
                "timestamp": "2026-12-08T14:01:00Z",
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 500, "output_tokens": 100}},
            },
        ],
    )

    # Dry run must not mutate ledger or ingest_state.json
    dry = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude",),
        search_roots={"claude": claude_root},
        dry_run=True,
    )
    assert dry["dry_run"] is True
    assert dry["ingested_events"] == 2
    assert not eos_finops_parsers.ingest_state_path(repo).exists()
    assert eos_device.load_usage_ledger(repo)["events"] == []

    # First real ingest
    r1 = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude",),
        search_roots={"claude": claude_root},
    )
    assert r1["ingested_events"] == 2
    assert r1["skipped_duplicates"] == 0
    state_path = eos_finops_parsers.ingest_state_path(repo)
    assert state_path.is_file()
    assert stat.S_IMODE(state_path.stat().st_mode) == 0o600
    assert len(eos_device.load_usage_ledger(repo)["events"]) == 2

    # Second ingest: zero new lines, zero duplicates added
    r2 = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude",),
        search_roots={"claude": claude_root},
    )
    assert r2["ingested_events"] == 0
    assert r2["skipped_duplicates"] == 0
    assert len(eos_device.load_usage_ledger(repo)["events"]) == 2

    # Append 1 new line: ingests ONLY the 1 new line
    with log_file.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps({
                "type": "assistant",
                "sessionId": "sess-idem",
                "timestamp": "2026-12-08T14:02:00Z",
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 300, "output_tokens": 50}},
            })
            + "\n"
        )
    r3 = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude",),
        search_roots={"claude": claude_root},
    )
    assert r3["ingested_events"] == 1
    assert len(eos_device.load_usage_ledger(repo)["events"]) == 3

    # Layer-2 idempotency: reset ingest_state.json and verify source_fingerprint deduplicates all 3
    eos_finops_parsers._save_ingest_state(repo, {"version": 1, "files": {}})
    r4 = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude",),
        search_roots={"claude": claude_root},
    )
    assert r4["ingested_events"] == 0
    assert r4["skipped_duplicates"] == 3
    assert len(eos_device.load_usage_ledger(repo)["events"]) == 3


def test_unambiguous_vs_ambiguous_card_attribution(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    # 1. Unambiguous via card frontmatter claimed_session_id
    _write_card(ep_dir, "S1-01", claimed_session_id="sess-yaml-only", agent="worker-a", claim_epoch=1)
    # 2. Unambiguous via .eos-board/presence.json
    _write_card(ep_dir, "S2-02", stage="S2")
    eos_board.record_presence(
        repo,
        agent="worker-b",
        status="active",
        tool="codex",
        session_id="sess-pres-only",
        epic="EPIC_000_EOS",
        card="S2-02",
    )
    # 3. Ambiguous: two different cards share the same session_id -> MUST set card_uid=""
    _write_card(ep_dir, "S1-03", session_id="sess-ambiguous")
    _write_card(ep_dir, "S1-04", session_id="sess-ambiguous")

    claude_root = tmp_path / "claude"
    _write_jsonl(
        claude_root / "p" / "sessions.jsonl",
        [
            {
                "type": "assistant",
                "sessionId": "sess-yaml-only",
                "timestamp": "2026-12-08T15:00:00Z",
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 100, "output_tokens": 20}},
            },
            {
                "type": "assistant",
                "sessionId": "sess-ambiguous",
                "timestamp": "2026-12-08T15:01:00Z",
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 200, "output_tokens": 40}},
            },
            {
                "type": "assistant",
                "sessionId": "sess-unknown",
                "timestamp": "2026-12-08T15:02:00Z",
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 300, "output_tokens": 60}},
            },
        ],
    )
    codex_root = tmp_path / "codex"
    _write_jsonl(
        codex_root / "2026" / "12" / "08" / "rollout-1.jsonl",
        [
            {
                "type": "token_count",
                "session_id": "sess-pres-only",
                "model": "gpt-5-codex",
                "timestamp": "2026-12-08T15:03:00Z",
                "usage": {"input_tokens": 400, "output_tokens": 80, "cached_input_tokens": 100},
            }
        ],
    )

    res = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude", "codex"),
        search_roots={"claude": claude_root, "codex": codex_root},
    )
    assert res["ingested_events"] == 4
    assert any(w["code"] == "ambiguous_session_attribution" for w in res["warnings"])

    by_sid = {ev["session_id"]: ev for ev in eos_device.load_usage_ledger(repo)["events"]}
    assert by_sid["sess-yaml-only"]["card_uid"] == "EPIC_000_EOS/S1-01"
    assert by_sid["sess-yaml-only"]["stage"] == "S1"
    assert by_sid["sess-yaml-only"]["actor"] == "worker-a"

    assert by_sid["sess-pres-only"]["card_uid"] == "EPIC_000_EOS/S2-02"
    assert by_sid["sess-pres-only"]["stage"] == "S2"
    assert by_sid["sess-pres-only"]["actor"] == "worker-b"

    assert by_sid["sess-ambiguous"]["card_uid"] == ""
    assert by_sid["sess-unknown"]["card_uid"] == ""


def test_pricing_fallback_override_and_subscription_zero_cost(tmp_path: Path) -> None:
    repo_fb, ep_fb = _init_repo(tmp_path, "repo_fb")
    _write_card(
        ep_fb,
        "S1-01",
        status="done",
        session_id="sess-fb",
        evidence=["pytest"],
    )
    claude_root = tmp_path / "claude_fb"
    _write_jsonl(
        claude_root / "p" / "fb.jsonl",
        [
            {
                "type": "assistant",
                "sessionId": "sess-fb",
                "timestamp": "2026-12-08T16:00:00Z",
                "message": {
                    "model": "claude-sonnet-4-5",
                    "usage": {"input_tokens": 1_000_000, "output_tokens": 0, "cache_read_input_tokens": 0},
                },
            }
        ],
    )
    res_fb = eos_finops_parsers.ingest_local_sessions(
        repo_fb,
        tools=("claude",),
        search_roots={"claude": claude_root},
    )
    assert res_fb["ingested_events"] == 1
    assert res_fb["pricing_warnings"]
    ev_fb = eos_device.load_usage_ledger(repo_fb)["events"][0]
    assert ev_fb["cost_source"] == "estimated_fallback"
    assert ev_fb["cost_usd"] == pytest.approx(3.0)

    # Repo with custom API + subscription pricing override
    repo_ov, ep_ov = _init_repo(tmp_path, "repo_ov")
    _write_card(ep_ov, "S1-01", status="done", session_id="sess-sub", evidence=["verify: pytest"])
    _write_card(ep_ov, "S1-02", status="done", session_id="sess-api", evidence=["verify: pytest"])
    pricing_path = eos_finops.local_pricing_path(repo_ov)
    pricing_path.parent.mkdir(parents=True, exist_ok=True)
    pricing_path.write_text(
        json.dumps({
            "effective_date": "2026-12-08",
            "models": {
                "claude-sonnet-4-5": {
                    "input_per_1m": 10.0,
                    "output_per_1m": 20.0,
                    "cache_read_per_1m": 1.0,
                    "billing_mode": "subscription",
                },
                "gpt-5-codex": {
                    "input_per_1m": 2.0,
                    "output_per_1m": 8.0,
                    "cache_read_per_1m": 0.5,
                    "billing_mode": "api",
                },
            },
        }),
        encoding="utf-8",
    )

    claude_ov = tmp_path / "claude_ov"
    _write_jsonl(
        claude_ov / "p" / "sub.jsonl",
        [
            {
                "type": "assistant",
                "sessionId": "sess-sub",
                "timestamp": "2026-12-08T16:10:00Z",
                "message": {
                    "model": "claude-sonnet-4-5",
                    "usage": {"input_tokens": 500_000, "output_tokens": 100_000},
                },
            }
        ],
    )
    codex_ov = tmp_path / "codex_ov"
    _write_jsonl(
        codex_ov / "api.jsonl",
        [
            {
                "type": "token_count",
                "session_id": "sess-api",
                "model": "gpt-5-codex",
                "timestamp": "2026-12-08T16:11:00Z",
                "usage": {"input_tokens": 500_000, "output_tokens": 250_000, "cached_input_tokens": 0},
            }
        ],
    )
    res_ov = eos_finops_parsers.ingest_local_sessions(
        repo_ov,
        tools=("claude", "codex"),
        search_roots={"claude": claude_ov, "codex": codex_ov},
    )
    assert res_ov["ingested_events"] == 2
    assert res_ov["pricing_warnings"] == []

    evs = {ev["session_id"]: ev for ev in eos_device.load_usage_ledger(repo_ov)["events"]}
    assert evs["sess-sub"]["cost_usd"] == 0.0
    assert evs["sess-sub"]["tokens"] == 600_000
    assert evs["sess-sub"]["cost_source"] == "user_pricing_table"

    # 0.5M * $2 + 0.25M * $8 = $1.0 + $2.0 = $3.0
    assert evs["sess-api"]["cost_usd"] == pytest.approx(3.0)
    assert evs["sess-api"]["cost_source"] == "user_pricing_table"

    # Leaderboard integration check
    lb = eos_finops.compute_finops_leaderboard(repo_ov)
    assert lb["summary"]["total_verified_cards"] == 2
    assert lb["summary"]["verified_cost_usd"] == pytest.approx(3.0)


def test_record_explicit_usage_helper(tmp_path: Path) -> None:
    repo, _ep = _init_repo(tmp_path)
    out_exp = eos_finops_parsers.record_explicit_usage(
        repo,
        card_uid="EPIC_000_EOS/S1-05",
        tool="devin",
        model="devin-acu",
        input_tokens=100,
        output_tokens=50,
        cost_usd=2.25,
        actor="devin-cloud",
    )
    assert out_exp["cost_source"] == "explicit"
    assert out_exp["event"]["tokens"] == 150
    assert out_exp["event"]["stage"] == "S1"
    assert out_exp["event"]["model_family"] == "devin"
    assert out_exp["event"]["cost_usd"] == pytest.approx(2.25)

    out_est = eos_finops_parsers.record_explicit_usage(
        repo,
        card_uid="EPIC_000_EOS/S2-01",
        tool="claude",
        model="claude-sonnet-4-5",
        input_tokens=1_000_000,
        output_tokens=0,
    )
    assert out_est["cost_source"] == "estimated_fallback"
    assert out_est["pricing_warnings"]
    assert out_est["event"]["cost_usd"] == pytest.approx(3.0)


def test_since_hours_and_max_file_bytes_bounds(tmp_path: Path) -> None:
    repo, _ep = _init_repo(tmp_path)
    claude_root = tmp_path / "claude_since"
    log_file = claude_root / "p" / "time.jsonl"
    now_ep = 1_800_000_000.0
    _write_jsonl(
        log_file,
        [
            {
                "type": "assistant",
                "sessionId": "sess-old",
                "timestamp": eos_finops._utc_iso(now_ep - 48 * 3600),
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 100, "output_tokens": 10}},
            },
            {
                "type": "assistant",
                "sessionId": "sess-new",
                "timestamp": eos_finops._utc_iso(now_ep - 1800),
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 200, "output_tokens": 20}},
            },
        ],
    )
    os.utime(log_file, (now_ep - 1800, now_ep - 1800))
    stale_file = claude_root / "p" / "stale.jsonl"
    _write_jsonl(
        stale_file,
        [
            {
                "type": "assistant",
                "sessionId": "sess-stale-file",
                "timestamp": eos_finops._utc_iso(now_ep - 1800),
                "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 999, "output_tokens": 99}},
            }
        ],
    )
    os.utime(stale_file, (now_ep - 48 * 3600, now_ep - 48 * 3600))
    res = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude",),
        since_hours=24,
        search_roots={"claude": claude_root},
        now_epoch=now_ep,
    )
    assert res["ingested_events"] == 1
    events = eos_device.load_usage_ledger(repo)["events"]
    assert len(events) == 1
    assert events[0]["session_id"] == "sess-new"

    # max_file_bytes stops cleanly on line boundary without advancing over cut line
    line1_len = len(log_file.read_bytes().splitlines(keepends=True)[0])
    bounded = eos_finops_parsers.parse_claude_jsonl(
        log_file,
        max_file_bytes=line1_len + 10,
        allowed_root=claude_root,
    )
    assert len(bounded["events"]) == 1
    assert bounded["new_offset"] == line1_len
    assert any(w["code"] == "max_file_bytes_reached" for w in bounded["parse_warnings"])
