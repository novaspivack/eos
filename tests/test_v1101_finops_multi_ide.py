"""EOS v1.10.1 multi-IDE FinOps regressions: real card stage, unmetered honesty, pricing, transcript ingest."""

from __future__ import annotations

import json
import sqlite3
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

import cns_config  # noqa: E402
import cns_device  # noqa: E402
import cns_finops  # noqa: E402
import cns_finops_parsers  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402

SECRET_MARKERS = (
    "TOP_SECRET_THINKING",
    "TOP_SECRET_TOOL_ARGS",
    "TOP_SECRET_REPLY",
    "TOP_SECRET_PROMPT",
)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    for key in (
        "CNS_TOOL",
        "CNS_MODEL",
        "ANTHROPIC_MODEL",
        "CLAUDE_MODEL",
        "OPENAI_MODEL",
        "CODEX_MODEL",
        "GEMINI_MODEL",
        "GOOGLE_MODEL",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)


def _init_repo(tmp_path: Path, name: str = "ide_proj") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init eos repo")
    return repo, repo / "specs" / "EPIC_000_CNS"


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    status: str = "done",
    stage: str = "S1",
    session_id: str | None = None,
    writer_tool: str | None = None,
    writer_model: str | None = None,
) -> Path:
    work_dir = ep_dir / "_cns" / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "id": card_id,
        "title": f"Test card {card_id}",
        "stage": stage,
        "status": status,
        "depends_on": [],
        "evidence": ["verify: pytest passed"] if status == "done" else [],
        "evidence_hashes": {"tests/x.py": "sha256:abc"} if status == "done" else {},
    }
    if session_id:
        meta["session_id"] = session_id
    if writer_tool:
        meta["writer_tool"] = writer_tool
    if writer_model:
        meta["writer_model"] = writer_model
    body = f"# {card_id}\n\n## History\n\n- 2026-12-08 10:00 ET — created.\n"
    path = work_dir / f"{card_id}.md"
    path.write_text(f"---\n{yaml.safe_dump(meta, sort_keys=False)}---\n\n{body}", encoding="utf-8")
    return path


def _ledger_events(repo: Path) -> list[dict[str, Any]]:
    return list(cns_device.load_usage_ledger(repo).get("events") or [])


# ---------------------------------------------------------------------------
# 1. Real card stage on lifecycle markers (release / reclaim) + legacy ledgers
# ---------------------------------------------------------------------------


def _init_epic_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "life_repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    _git(repo, "config", "user.name", "Test Owner")
    _git(repo, "config", "user.email", "owner@example.com")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")
    (repo / "eos").mkdir()
    (repo / "eos" / "cns_repo_config.yaml").write_text("schema_version: 1\nrepo_id: ide-life\n", encoding="utf-8")
    ep_root = repo / "specs" / "EPIC_001_TST"
    cns_dir = ep_root / "_eos"
    (cns_dir / "work").mkdir(parents=True)
    (cns_dir / "EPIC.md").write_text(
        "---\nid: EPIC_001_TST\ntitle: Test Epic\nstatus: active\nowner: owner\nscope: s\n"
        "supersedes: []\nsuperseded_by: []\ntracked_by:\n  - _eos/STATE.md\nopen_items: []\n---\n\n# Test Epic\n",
        encoding="utf-8",
    )
    (cns_dir / "STATE.md").write_text("# STATE\n\n<!-- eos:auto:start -->\n<!-- eos:auto:end -->\n", encoding="utf-8")
    (cns_dir / "DECISIONS.md").write_text("# DECISIONS\n", encoding="utf-8")
    (cns_dir / "work" / "S1-01.md").write_text(
        "---\nid: S1-01\ntitle: Card S1-01\nstage: S1\nstatus: todo\ndepends_on: []\nowns_paths: []\n"
        "evidence: []\ncreated: \"2026-12-10\"\nupdated: \"2026-12-10\"\n---\n\n# S1-01\n\n## History\n\n- 2026-12-10 — created.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    return repo, ep_root


def test_release_and_reclaim_markers_keep_real_stage_and_are_unattributed(tmp_path: Path) -> None:
    repo, ep_root = _init_epic_repo(tmp_path)
    ep = epic_mod.load_epic(ep_root)

    epic_mod.claim_card(ep, "S1-01", agent="w1", note="working")
    epic_mod.reclaim_card(ep, "S1-01", by_handle="coordinator", reason="stalled", force=True)
    epic_mod.claim_card(ep, "S1-01", agent="w2", note="finish")
    epic_mod.release_card(ep, "S1-01", status="done", agent="w2", note="verified; pytest passed")

    markers = [e for e in _ledger_events(repo) if e.get("attempt_outcome") in ("rework_reclaim", "verified_done")]
    assert {e["attempt_outcome"] for e in markers} == {"rework_reclaim", "verified_done"}
    for ev in markers:
        assert ev["stage"] == "S1", ev
        assert ev["stage"] not in ("RELEASE", "RECLAIM")
        assert ev["tokens"] == 0 and ev["cost_usd"] == 0.0
        assert ev["cost_source"] == "unattributed"


def test_lifecycle_marker_attribution_propagates_card_and_env_tool_model(monkeypatch: pytest.MonkeyPatch) -> None:
    meta = {"stage": "bug", "writer_tool": "cursor", "writer_model": "gpt-5.4", "writer_model_family": "openai"}
    attrib = epic_mod._lifecycle_marker_attribution("EPIC_X/BUG-02", meta, "release")
    assert attrib == {"stage": "BUG", "tool": "cursor", "model": "gpt-5.4", "model_family": "openai"}

    # No card metadata: stage inferred from the card id; tool/model come from env for ANY IDE.
    monkeypatch.setenv("CNS_TOOL", "windsurf")
    monkeypatch.setenv("CLAUDE_MODEL", "claude-sonnet-5-5-high")
    attrib2 = epic_mod._lifecycle_marker_attribution("EPIC_X/S2-04", None, "")
    assert attrib2["stage"] == "S2"
    assert attrib2["tool"] == "windsurf"
    assert attrib2["model"] == "claude-sonnet-5-5-high"

    # Nothing known -> nothing fabricated.
    monkeypatch.delenv("CNS_TOOL")
    monkeypatch.delenv("CLAUDE_MODEL")
    attrib3 = epic_mod._lifecycle_marker_attribution("EPIC_X/S2-04", {}, "")
    assert attrib3["tool"] == "" and attrib3["model"] == ""


def test_legacy_release_reclaim_marker_stages_defer_to_card_stage(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _write_card(ep_dir, "S1-01", stage="S1")
    _write_card(ep_dir, "S2-01", stage="S2")
    _write_card(ep_dir, "BUG-01", stage="BUG")
    for cid, legacy_stage in (("S1-01", "RELEASE"), ("S2-01", "RECLAIM"), ("BUG-01", "release")):
        cns_device.record_usage_event(
            repo,
            kind="usage",
            card_uid=f"EPIC_000_EOS/{cid}",
            tokens=0,
            cost_usd=0.0,
            stage=legacy_stage,
            attempt_outcome="verified_done",
            cost_source="explicit",
        )
    lb = cns_finops.compute_finops_leaderboard(repo)
    stages = {s["stage"] for s in lb["by_stage"]}
    assert {"S1", "S2", "BUG"} <= stages
    assert not stages & {"RELEASE", "RECLAIM"}


# ---------------------------------------------------------------------------
# 2. Unmetered honesty
# ---------------------------------------------------------------------------


def test_unmetered_lifecycle_markers_are_not_explicit_zero_dollar(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _write_card(ep_dir, "S1-01", stage="S1", writer_tool="antigravity", writer_model="gemini-4-neon-high")
    cns_finops_parsers.record_explicit_usage(
        repo,
        card_uid="EPIC_000_EOS/S1-01",
        tokens=0,
        cost_usd=0.0,
        cost_source="unattributed",
        tool="antigravity",
        model="gemini-4-neon-high",
        stage="S1",
        attempt_outcome="verified_done",
    )
    ev = _ledger_events(repo)[-1]
    assert ev["cost_source"] == "unattributed"
    assert ev["model"] == "gemini-4-neon-high"

    lb = cns_finops.compute_finops_leaderboard(repo)
    assert lb["summary"]["has_cost_telemetry"] is False
    assert lb["summary"]["unmetered_cards"] == 1
    assert lb["rows"], "verified card must still produce a row"
    row = lb["rows"][0]
    assert row["has_cost_telemetry"] is False
    assert row["cost_source_summary"]["primary"] == "unmetered"
    assert row["tool"] == "antigravity"
    assert row["model"] == "gemini-4-neon-high"
    assert row["model"] != "unknown"
    assert [s["stage"] for s in lb["by_stage"]] == ["S1"]


def test_invalid_explicit_cost_source_override_is_rejected(tmp_path: Path) -> None:
    repo, _ep_dir = _init_repo(tmp_path)
    with pytest.raises(ValueError, match="cost_source"):
        cns_finops_parsers.record_explicit_usage(repo, tokens=0, cost_usd=0.0, cost_source="bogus")


def test_genuine_telemetry_keeps_explicit_source_and_flags_true(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _write_card(ep_dir, "S1-01", stage="S1")
    cns_finops_parsers.record_explicit_usage(
        repo,
        card_uid="EPIC_000_CNS/S1-01",
        tokens=0,
        cost_usd=0.0,
        cost_source="unattributed",
        tool="claude",
        model="claude-sonnet-4-5",
        stage="S1",
        attempt_outcome="verified_done",
    )
    cns_finops_parsers.record_explicit_usage(
        repo,
        card_uid="EPIC_000_CNS/S1-01",
        tokens=12000,
        cost_usd=0.08,
        tool="claude",
        model="claude-sonnet-4-5",
        stage="S1",
    )
    lb = cns_finops.compute_finops_leaderboard(repo)
    assert lb["summary"]["has_cost_telemetry"] is True
    assert lb["summary"]["unmetered_cards"] == 0
    row = lb["rows"][0]
    assert row["has_cost_telemetry"] is True
    assert row["cost_source_summary"]["primary"] == "explicit"
    assert abs(row["verified_cost_usd"] - 0.08) < 1e-9


# ---------------------------------------------------------------------------
# 3. Multi-provider pricing + effort suffix normalization
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw_model", "expected_key"),
    [
        ("gemini-4-neon-high", "gemini-4-neon"),
        ("gemini-4-hydrogen-medium", "gemini-4-hydrogen"),
        ("gemini-4-carbon-low", "gemini-4-carbon"),
        ("gemini-3.1-pro", "gemini-3.1-pro"),
        ("gemini-3-flash-high", "gemini-3-flash"),
        ("claude-sonnet-5-5-high", "claude-sonnet-5-5"),
        ("claude-opus-5-5-xhigh", "claude-opus-5-5"),
        ("claude-opus-4-6-medium", "claude-opus-4-6"),
        ("claude-sonnet-4-6", "claude-sonnet-4-6"),
        ("claude-haiku-4-5-low", "claude-haiku-4-5"),
        ("anthropic/claude-sonnet-4.5-high", "claude-sonnet-4-5"),
        ("gpt-5.4", "gpt-5.4"),
        ("gpt-5.4-xhigh", "gpt-5.4"),
        ("gpt-5.3", "gpt-5.3"),
        ("gpt-5.3-codex-high", "gpt-5.3-codex"),
        ("gpt-5.2-codex-high", "gpt-5.2-codex"),
        ("gpt-5-codex", "gpt-5-codex"),
        ("o3-high", "o3"),
        ("o4-mini-low", "o4-mini"),
        ("deepseek-v3.2", "deepseek-v3.2"),
        ("grok-4-high", "grok-4"),
        ("llama-4-maverick", "llama-4-maverick"),
        ("codestral-latest", "codestral-latest"),
    ],
)
def test_modern_multi_provider_pricing_and_effort_suffix_lookup(
    tmp_path: Path, raw_model: str, expected_key: str
) -> None:
    est = cns_finops.estimate_event_cost(
        tmp_path,
        model=raw_model,
        tool="any-ide",
        input_tokens=1_000_000,
        output_tokens=1_000_000,
    )
    assert est["matched_model"] == expected_key, est
    assert est["cost_source"] == "estimated_fallback"
    assert est["cost_usd"] > 0.0


def test_unknown_model_stays_unattributed_not_guessed(tmp_path: Path) -> None:
    est = cns_finops.estimate_event_cost(tmp_path, model="totally-unknown-model-high", tool="x", input_tokens=10)
    assert est["cost_source"] == "unattributed"
    assert est["matched_model"] == ""


# ---------------------------------------------------------------------------
# 4. Antigravity native transcript parser (read-only, metric-only, repo-scoped)
# ---------------------------------------------------------------------------


def _transcript_lines(conv_ref: str, *, mention_repo: Path | None) -> list[str]:
    lines: list[dict[str, Any]] = [
        {
            "step_index": 0,
            "source": "USER_EXPLICIT",
            "type": "USER_INPUT",
            "created_at": "2026-12-11T10:00:00Z",
            "content": "TOP_SECRET_PROMPT"
            + (f" please edit {mention_repo}/framework/epic.py" if mention_repo is not None else ""),
        },
        {
            "step_index": 1,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "status": "DONE",
            "created_at": "2026-12-11T10:00:05Z",
            "model": "gemini-4-neon-high",
            "input_tokens": 40000,
            "cache_read_tokens": 10000,
            "output_tokens": 500,
            "thinking": "TOP_SECRET_THINKING",
            "tool_calls": [{"name": "run_command", "args": {"CommandLine": "TOP_SECRET_TOOL_ARGS"}}],
            "content": "TOP_SECRET_REPLY",
        },
        {"step_index": 2, "source": "MODEL", "type": "GENERIC", "created_at": "2026-12-11T10:00:06Z", "content": "x"},
        {
            "step_index": 3,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-11T10:00:30Z",
            "model": "gemini-4-neon-high",
            "input_tokens": 41000,
            "cache_read_tokens": 30000,
            "output_tokens": 200,
        },
        {  # no telemetry -> never fabricated
            "step_index": 4,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-11T10:00:31Z",
            "model": "gemini-4-neon-high",
        },
    ]
    return [json.dumps(obj) for obj in lines]


def _write_transcript(brain: Path, conv_id: str, lines: list[str]) -> Path:
    path = brain / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # The full transcript duplicate must never be ingested.
    (path.parent / "transcript_full.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_parse_antigravity_transcript_is_metric_only(tmp_path: Path) -> None:
    brain = tmp_path / "brain"
    path = _write_transcript(brain, "conv-metric-1", _transcript_lines("c", mention_repo=None))
    parsed = cns_finops_parsers.parse_antigravity_transcript_jsonl(path, allowed_root=brain)
    events = parsed["events"]
    assert len(events) == 2
    first = events[0]
    assert first["tool"] == "antigravity"
    assert first["session_id"] == "conv-metric-1"
    assert first["model"] == "gemini-4-neon-high"
    assert (first["input_tokens"], first["cache_read_tokens"], first["output_tokens"]) == (40000, 10000, 500)
    assert first["tokens"] == 50500
    assert first["step_index"] == 1
    assert first["ts_epoch"] is not None
    blob = json.dumps(events)
    for secret in SECRET_MARKERS:
        assert secret not in blob
    assert set(first) <= {
        "tool", "model", "model_family", "session_id", "timestamp", "ts_epoch", "step_index",
        "input_tokens", "output_tokens", "cache_read_tokens", "cache_creation_tokens", "tokens",
        "line_number", "byte_offset", "source_fingerprint",
    }
    # Fingerprints are stable across re-parses.
    again = cns_finops_parsers.parse_antigravity_transcript_jsonl(path, allowed_root=brain)
    assert [e["source_fingerprint"] for e in again["events"]] == [e["source_fingerprint"] for e in events]
    assert is_path_ok(path)


def is_path_ok(path: Path) -> bool:
    return cns_finops_parsers.is_antigravity_transcript_path(path) and not cns_finops_parsers.is_antigravity_transcript_path(
        path.parent / "transcript_full.jsonl"
    )


def test_ingest_antigravity_transcripts_repo_scoped_idempotent_and_priced(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    brain = tmp_path / "brain"
    _write_transcript(brain, "conv-mentions-repo", _transcript_lines("a", mention_repo=repo))
    _write_transcript(brain, "conv-unrelated", _transcript_lines("b", mention_repo=None))
    # Third conversation never mentions the repo path but is a known card session id.
    _write_card(ep_dir, "S1-07", status="in_progress", stage="S1", session_id="conv-by-session-id")
    _write_transcript(brain, "conv-by-session-id", _transcript_lines("c", mention_repo=None))

    res = cns_finops_parsers.ingest_local_sessions(repo, tools=("antigravity",), search_roots={"antigravity": [brain]})
    stats = res["by_tool"]["antigravity"]
    assert stats["supported"] is True
    assert stats["ingested_events"] == 4  # 2 events x 2 in-scope conversations
    assert stats["skipped_out_of_scope"] == 1
    events = _ledger_events(repo)
    sids = {e["session_id"] for e in events}
    assert sids == {"conv-mentions-repo", "conv-by-session-id"}
    assert all(e["tool"] == "antigravity" and e["model"] == "gemini-4-neon-high" for e in events)
    assert all(e["cost_usd"] > 0.0 and e["cost_source"] == "estimated_fallback" for e in events)
    attributed = [e for e in events if e["session_id"] == "conv-by-session-id"]
    assert attributed and all(e["card_uid"].endswith("/S1-07") for e in attributed)
    ledger_text = json.dumps(events)
    for secret in SECRET_MARKERS:
        assert secret not in ledger_text

    # Idempotent: identical re-run adds nothing.
    res2 = cns_finops_parsers.ingest_local_sessions(repo, tools=("antigravity",), search_roots={"antigravity": [brain]})
    assert res2["ingested_events"] == 0
    assert len(_ledger_events(repo)) == 4

    # Idempotent even when cursor state is lost (fingerprint dedup against the ledger).
    state_path = cns_finops_parsers.ingest_state_path(repo)
    state_path.unlink()
    res3 = cns_finops_parsers.ingest_local_sessions(repo, tools=("antigravity",), search_roots={"antigravity": [brain]})
    assert res3["ingested_events"] == 0
    assert res3["skipped_duplicates"] == 4
    assert len(_ledger_events(repo)) == 4


def test_ingest_antigravity_transcript_appends_only_new_turns(tmp_path: Path) -> None:
    repo, _ep_dir = _init_repo(tmp_path)
    brain = tmp_path / "brain"
    path = _write_transcript(brain, "conv-grow", _transcript_lines("g", mention_repo=repo))
    roots = {"antigravity": [brain]}
    r1 = cns_finops_parsers.ingest_local_sessions(repo, tools="antigravity", search_roots=roots)
    assert r1["ingested_events"] == 2
    new_turn = {
        "step_index": 9,
        "source": "MODEL",
        "type": "PLANNER_RESPONSE",
        "created_at": "2026-12-11T10:05:00Z",
        "model": "gemini-4-neon-high",
        "input_tokens": 100,
        "cache_read_tokens": 0,
        "output_tokens": 10,
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(new_turn) + "\n")
    r2 = cns_finops_parsers.ingest_local_sessions(repo, tools="antigravity", search_roots=roots)
    assert r2["ingested_events"] == 1


# ---------------------------------------------------------------------------
# 5. Multi-IDE ingest: every local tool discovered by default / --tool all
# ---------------------------------------------------------------------------


def test_ingest_all_tools_discovers_claude_codex_antigravity_opencode(tmp_path: Path) -> None:
    repo, _ep_dir = _init_repo(tmp_path)
    assert cns_finops_parsers.SUPPORTED_INGEST_TOOLS == ("claude", "codex", "antigravity", "opencode")

    claude_dir = tmp_path / "claude"
    claude_dir.mkdir()
    (claude_dir / "s.jsonl").write_text(
        json.dumps({
            "type": "assistant",
            "sessionId": "claude-sess",
            "timestamp": "2026-12-11T09:00:00Z",
            "message": {"role": "assistant", "model": "claude-sonnet-5-5-high",
                        "usage": {"input_tokens": 100, "output_tokens": 20}},
        }) + "\n",
        encoding="utf-8",
    )
    codex_dir = tmp_path / "codex"
    codex_dir.mkdir()
    (codex_dir / "r.jsonl").write_text(
        json.dumps({"type": "session_meta", "payload": {"id": "codex-sess", "model": "gpt-5.4"}}) + "\n"
        + json.dumps({"type": "token_count", "timestamp": "2026-12-11T09:01:00Z",
                      "usage": {"input_tokens": 200, "output_tokens": 30}}) + "\n",
        encoding="utf-8",
    )
    brain = tmp_path / "brain"
    _write_transcript(brain, "ag-conv", _transcript_lines("z", mention_repo=repo))
    oc_dir = tmp_path / "opencode"
    oc_dir.mkdir()
    conn = sqlite3.connect(str(oc_dir / "opencode.sqlite"))
    conn.execute(
        "CREATE TABLE message (id TEXT PRIMARY KEY, session_id TEXT, model_id TEXT, provider_id TEXT, "
        "input_tokens INTEGER, output_tokens INTEGER, cache_read_tokens INTEGER, cache_write_tokens INTEGER, "
        "duration_ms REAL, created_at TEXT)"
    )
    conn.execute(
        "INSERT INTO message VALUES ('m1','oc-sess','claude-sonnet-4-5','anthropic',500,50,0,0,100.0,'2026-12-11T09:02:00Z')"
    )
    conn.commit()
    conn.close()

    res = cns_finops_parsers.ingest_local_sessions(
        repo,
        tools="all",
        search_roots={
            "claude": [claude_dir],
            "codex": [codex_dir],
            "antigravity": [brain],
            "opencode": [oc_dir],
        },
    )
    by_tool = res["by_tool"]
    for tool, expected in (("claude", 1), ("codex", 1), ("antigravity", 2), ("opencode", 1)):
        assert by_tool[tool]["supported"] is True, tool
        assert by_tool[tool]["ingested_events"] == expected, (tool, by_tool[tool])
    tools_in_ledger = {e["tool"] for e in _ledger_events(repo)}
    assert tools_in_ledger == {"claude", "codex", "antigravity", "opencode"}


def test_default_search_roots_cover_every_local_tool(_isolate_env: Path) -> None:
    roots = cns_finops_parsers.default_search_roots()
    assert set(roots) >= {"claude", "codex", "antigravity", "opencode"}
    assert roots["antigravity"] == [_isolate_env / ".gemini" / "antigravity" / "brain"]


def test_cli_usage_ingest_accepts_every_supported_tool() -> None:
    parser = epic_mod.build_parser() if hasattr(epic_mod, "build_parser") else None
    if parser is None:  # pragma: no cover - parser factory name differs
        pytest.skip("epic.build_parser unavailable")
    for tool in ("claude", "codex", "antigravity", "opencode", "all"):
        args = parser.parse_args(["usage", "ingest", "--tool", tool])
        assert args.tool == tool
