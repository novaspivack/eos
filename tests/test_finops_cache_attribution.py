"""Tests for EPIC_052_P25 S1-02: Prompt Cache Hit %, Session Auto-Attribution & Tiered Gemini 4 Pricing."""

from __future__ import annotations

import json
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


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    for key in (
        "ANTIGRAVITY_CONVERSATION_ID",
        "ANTIGRAVITY_ARTIFACT_DIR",
        "ANTIGRAVITY_BRAIN_DIR",
        "CNS_SESSION_ID",
        "EOS_SESSION_ID",
        "CLAUDE_SESSION_ID",
        "CLAUDE_CODE_SESSION_ID",
        "CODEX_THREAD_ID",
        "CODEX_SESSION_ID",
        "CURSOR_SESSION_ID",
        "CURSOR_TRACE_ID",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(tmp_path: Path, name: str = "cache_attr_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init cns repo")
    ep_dir = repo / "specs" / "EPIC_000_CNS"
    return repo, ep_dir


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    status: str = "todo",
    stage: str = "S1",
    agent: str | None = None,
    session_id: str | None = None,
    claimed_session_id: str | None = None,
    claimed_at: str | None = None,
    started_at: str | None = None,
    completed_at: str | None = None,
    writer_tool: str | None = None,
    writer_model: str | None = None,
    evidence: list[str] | None = None,
    evidence_hashes: dict[str, str] | None = None,
    history_lines: list[str] | None = None,
) -> Path:
    work_dir = ep_dir / "_cns" / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "id": card_id,
        "title": f"Card {card_id}",
        "stage": stage,
        "status": status,
        "depends_on": [],
        "evidence": evidence or [],
        "created": "2026-12-17",
        "updated": "2026-12-17",
    }
    if agent is not None:
        meta["agent"] = agent
    if session_id is not None:
        meta["session_id"] = session_id
    if claimed_session_id is not None:
        meta["claimed_session_id"] = claimed_session_id
    if claimed_at is not None:
        meta["claimed_at"] = claimed_at
    if started_at is not None:
        meta["started_at"] = started_at
    if completed_at is not None:
        meta["completed_at"] = completed_at
    if writer_tool is not None:
        meta["writer_tool"] = writer_tool
    if writer_model is not None:
        meta["writer_model"] = writer_model
    if evidence_hashes is not None:
        meta["evidence_hashes"] = evidence_hashes

    hist = "\n".join(history_lines or ["- 2026-12-17 09:00 ET — created."])
    path = work_dir / f"{card_id}.md"
    path.write_text(f"---\n{yaml.safe_dump(meta, sort_keys=False)}---\n\n# {card_id}\n\n## History\n\n{hist}\n", encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# 1. Vendor-Accurate Prompt Cache Hit % (INB-024)
# ---------------------------------------------------------------------------


def test_compute_cache_hit_metrics_vendor_accounting() -> None:
    # Antigravity: denom = input + cache_read
    ag = cns_finops.compute_cache_hit_metrics("antigravity", 200, 800, 999)
    assert ag == {
        "cache_read_tokens": 800,
        "cache_write_tokens": 999,
        "cache_denom_tokens": 1000,
        "cache_hit_ratio": 0.8,
        "cache_hit_pct": 80.0,
    }

    # Claude Code variants: denom = input + cache_write + cache_read
    for claude_tool in ("claude", "claude_code", "claude-code"):
        cl = cns_finops.compute_cache_hit_metrics(claude_tool, 100, 700, 200)
        assert cl == {
            "cache_read_tokens": 700,
            "cache_write_tokens": 200,
            "cache_denom_tokens": 1000,
            "cache_hit_ratio": 0.7,
            "cache_hit_pct": 70.0,
        }

    # Codex: input_tokens already includes cached_input_tokens -> NO double counting
    cx = cns_finops.compute_cache_hit_metrics("codex", 1000, 750, 0)
    assert cx == {
        "cache_read_tokens": 750,
        "cache_write_tokens": 0,
        "cache_denom_tokens": 1000,
        "cache_hit_ratio": 0.75,
        "cache_hit_pct": 75.0,
    }
    # Guard when cache_read > input in synthetic fixture -> clamped to [0.0, 1.0]
    cx_clamp = cns_finops.compute_cache_hit_metrics("codex", 500, 800, 0)
    assert cx_clamp["cache_denom_tokens"] == 800
    assert cx_clamp["cache_hit_ratio"] == 1.0
    assert cx_clamp["cache_hit_pct"] == 100.0

    # Generic / opencode: denom = input + cache_write + cache_read
    oc = cns_finops.compute_cache_hit_metrics("opencode", 250, 500, 250)
    assert oc["cache_denom_tokens"] == 1000
    assert oc["cache_hit_ratio"] == 0.5
    assert oc["cache_hit_pct"] == 50.0

    # Zero denominator returns None ratios (never 0.0)
    zero = cns_finops.compute_cache_hit_metrics("claude", 0, 0, 0)
    assert zero["cache_denom_tokens"] == 0
    assert zero["cache_hit_ratio"] is None
    assert zero["cache_hit_pct"] is None


def test_mixed_vendor_ingestion_and_7d_rollup_cache_hit_leaderboard(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "mixed_cache_repo")
    _write_card(ep_dir, "S1-01", status="done", session_id="sess-cl", evidence=["ok"])
    _write_card(ep_dir, "S1-02", status="done", session_id="sess-cx", evidence=["ok"])
    _write_card(ep_dir, "S1-03", status="done", session_id="sess-ag", evidence=["ok"])

    now_ep = 1_800_000_000.0
    old_ts = cns_finops._utc_iso(now_ep - 10 * 86400.0)  # >7d -> immediately archived to finops_rollup.json
    new_ts = cns_finops._utc_iso(now_ep - 60.0)

    # Claude logs: one >7d old (rolled into finops_rollup.json) + one fresh
    # Old: in=100, cw=300, cr=600 -> denom=1000, cr=600
    # New: in=200, cw=0, cr=800 -> denom=1000, cr=800
    # Combined Claude: cr=1400, cw=300, denom=2000 -> 70.0%
    claude_dir = tmp_path / "claude"
    (claude_dir / "proj").mkdir(parents=True)
    (claude_dir / "proj" / "cl.jsonl").write_text(
        "\n".join([
            json.dumps({
                "type": "assistant",
                "sessionId": "sess-cl",
                "timestamp": old_ts,
                "message": {
                    "model": "claude-sonnet-4-5",
                    "usage": {
                        "input_tokens": 100,
                        "output_tokens": 50,
                        "cache_read_input_tokens": 600,
                        "cache_creation_input_tokens": 300,
                    },
                },
            }),
            json.dumps({
                "type": "assistant",
                "sessionId": "sess-cl",
                "timestamp": new_ts,
                "message": {
                    "model": "claude-sonnet-4-5",
                    "usage": {
                        "input_tokens": 200,
                        "output_tokens": 50,
                        "cache_read_input_tokens": 800,
                        "cache_creation_input_tokens": 0,
                    },
                },
            }),
        ]) + "\n",
        encoding="utf-8",
    )

    # Codex log: input_tokens=1000 (includes cached 400) -> denom=1000, cr=400 -> 40.0%
    codex_dir = tmp_path / "codex"
    codex_dir.mkdir()
    (codex_dir / "cx.jsonl").write_text(
        "\n".join([
            json.dumps({"type": "session_meta", "payload": {"id": "sess-cx", "model": "gpt-5.3-codex"}}),
            json.dumps({
                "type": "response.completed",
                "timestamp": new_ts,
                "response": {
                    "model": "gpt-5.3-codex",
                    "usage": {
                        "input_tokens": 1000,
                        "input_tokens_details": {"cached_tokens": 400},
                        "output_tokens": 100,
                        "total_tokens": 1100,
                    },
                },
            }),
        ]) + "\n",
        encoding="utf-8",
    )

    # Antigravity transcript: input=100, cache_read=900 -> denom=1000, cr=900 -> 90.0%
    brain = tmp_path / "brain"
    tr = brain / "sess-ag" / ".system_generated" / "logs" / "transcript.jsonl"
    tr.parent.mkdir(parents=True)
    tr.write_text(
        json.dumps({
            "step_index": 1,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "created_at": new_ts,
            "model": "gemini-4-hydrogen-tiered-high",
            "input_tokens": 100,
            "cache_read_tokens": 900,
            "output_tokens": 50,
        }) + "\n",
        encoding="utf-8",
    )

    ing = cns_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude", "codex", "antigravity"),
        search_roots={"claude": [claude_dir], "codex": [codex_dir], "antigravity": [brain]},
        now_epoch=now_ep,
    )
    assert ing["ingested_events"] == 4

    # Verify old Claude event was archived to finops_rollup.json WITH cache_write_tokens & cache_denom_tokens
    rollup = cns_finops.load_finops_rollup(repo)
    assert rollup["archived_events_count"] == 1
    assert rollup["summary"]["cache_read_tokens"] == 600
    assert rollup["summary"]["cache_write_tokens"] == 300
    assert rollup["summary"]["cache_denom_tokens"] == 1000

    lb = cns_finops.build_finops_leaderboard(repo)
    by_tool = {r["tool"]: r for r in lb["rows"]}

    cl_row = by_tool["claude"]
    assert cl_row["cache_read_tokens"] == 1400
    assert cl_row["cache_write_tokens"] == 300
    assert cl_row["cache_denom_tokens"] == 2000
    assert cl_row["cache_hit_ratio"] == 0.7
    assert cl_row["cache_hit_pct"] == 70.0

    cx_row = by_tool["codex"]
    assert cx_row["cache_read_tokens"] == 400
    assert cx_row["cache_write_tokens"] == 0
    assert cx_row["cache_denom_tokens"] == 1000
    assert cx_row["cache_hit_ratio"] == 0.4
    assert cx_row["cache_hit_pct"] == 40.0

    ag_row = by_tool["antigravity"]
    assert ag_row["model"] == "gemini-4-hydrogen-tiered-high"
    assert ag_row["model_family"] == "google_gemini"
    assert ag_row["cache_read_tokens"] == 900
    assert ag_row["cache_write_tokens"] == 0
    assert ag_row["cache_denom_tokens"] == 1000
    assert ag_row["cache_hit_ratio"] == 0.9
    assert ag_row["cache_hit_pct"] == 90.0

    # Summary aggregates across all rows: (1400 + 400 + 900) / (2000 + 1000 + 1000) = 2700 / 4000 = 0.675 (67.5%)
    assert lb["summary"]["cache_read_tokens"] == 2700
    assert lb["summary"]["cache_write_tokens"] == 300
    assert lb["summary"]["cache_denom_tokens"] == 4000
    assert lb["summary"]["cache_hit_ratio"] == 0.675
    assert lb["summary"]["cache_hit_pct"] == 67.5

    cli_txt = cns_finops.format_leaderboard_text(lb)
    assert "cache_hit=67.5%" in cli_txt
    assert "cache_hit=70.0%" in cli_txt
    assert "cache_hit=40.0%" in cli_txt
    assert "cache_hit=90.0%" in cli_txt


def test_zero_denom_leaderboard_cache_hit_is_none_and_renders_dash(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "zero_denom_repo")
    _write_card(ep_dir, "S1-01", status="done", evidence=["ok"])
    cns_finops_parsers.record_explicit_usage(
        repo,
        card_uid="EPIC_000_CNS/S1-01",
        tool="devin",
        acus=1.0,
        attempt_outcome="verified_done",
    )
    lb = cns_finops.compute_finops_leaderboard(repo)
    row = lb["rows"][0]
    assert row["cache_denom_tokens"] == 0
    assert row["cache_hit_ratio"] is None
    assert row["cache_hit_pct"] is None
    assert lb["summary"]["cache_hit_ratio"] is None
    assert lb["summary"]["cache_hit_pct"] is None

    cli_txt = cns_finops.format_leaderboard_text(lb)
    assert "cache_hit=—" in cli_txt


# ---------------------------------------------------------------------------
# 2. discover_active_session_id() + Epic Auto-Recording + Window Attribution (INB-025)
# ---------------------------------------------------------------------------


def test_discover_active_session_id_precedence_and_artifact_dir() -> None:
    assert cns_finops.discover_active_session_id({}) == ""
    assert cns_finops.discover_active_session_id({"ANTIGRAVITY_CONVERSATION_ID": "ag-1"}) == "ag-1"
    assert cns_finops.discover_active_session_id({"CNS_SESSION_ID": "cns-1"}) == "cns-1"
    assert cns_finops.discover_active_session_id({"EOS_SESSION_ID": "eos-1"}) == "eos-1"
    assert cns_finops.discover_active_session_id({"CLAUDE_SESSION_ID": "cl-1"}) == "cl-1"
    assert cns_finops.discover_active_session_id({"CODEX_THREAD_ID": "cx-1"}) == "cx-1"

    uuid_val = "58b95c89-5415-4ab1-82ed-718c20953afe"
    assert (
        cns_finops.discover_active_session_id(
            {"ANTIGRAVITY_ARTIFACT_DIR": f"/Users/nova/.gemini/antigravity/brain/{uuid_val}"}
        )
        == uuid_val
    )
    assert (
        cns_finops.discover_active_session_id(
            {"ANTIGRAVITY_BRAIN_DIR": f"/Users/nova/.gemini/antigravity/brain/{uuid_val}/scratch"}
        )
        == uuid_val
    )
    # Bare brain root without conversation folder returns ""
    assert (
        cns_finops.discover_active_session_id(
            {"ANTIGRAVITY_BRAIN_DIR": "/Users/nova/.gemini/antigravity/brain"}
        )
        == ""
    )


def test_epic_claim_verify_release_auto_record_session_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep_dir = _init_repo(tmp_path, "auto_sid_epic")
    _write_card(ep_dir, "S1-01", status="todo", stage="S1")

    conv_uuid = "11111111-2222-3333-4444-555555555555"
    monkeypatch.setenv("ANTIGRAVITY_ARTIFACT_DIR", f"/tmp/brain/{conv_uuid}")

    ep = epic_mod.load_epic(ep_dir)
    epic_mod.claim_card(ep, "S1-01", agent="worker-ag")
    claimed = epic_mod.parse_card(ep.work / "S1-01.md")
    assert claimed.opt("session_id") == conv_uuid
    assert claimed.opt("claimed_session_id") == conv_uuid

    # Verify failure records session_id on verify_fail usage event even if card had none
    _write_card(ep_dir, "S1-02", status="in_progress", stage="S1", agent="worker-ag")
    epic_mod.run_card_verification(ep, "S1-02", [sys.executable, "-c", "import sys; sys.exit(1)"], agent="worker-ag")
    v2 = epic_mod.parse_card(ep.work / "S1-02.md")
    assert v2.opt("session_id") == conv_uuid
    fail_evs = [e for e in cns_device.load_usage_ledger(repo)["events"] if e.get("kind") == "verify_fail"]
    assert fail_evs and fail_evs[-1]["session_id"] == conv_uuid

    # Verify pass + release done records session_id on verified_done lifecycle marker
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('ok')"], agent="worker-ag")
    epic_mod.release_card(
        ep,
        "S1-01",
        status="done",
        agent="worker-ag",
        note="Completed cleanly",
        skip_skeptic=True,
    )
    released = epic_mod.parse_card(ep.work / "S1-01.md")
    assert released.status == "done"
    assert released.opt("session_id") == conv_uuid
    done_evs = [
        e for e in cns_device.load_usage_ledger(repo)["events"]
        if e.get("attempt_outcome") == "verified_done" and str(e.get("card_uid", "")).endswith("/S1-01")
    ]
    assert done_evs and done_evs[-1]["session_id"] == conv_uuid


def test_claim_window_fallback_and_overlap_safety(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "window_attr_repo")

    # S1-01: active card with claimed_at and NO session_id -> unambiguous window [10:00:00Z, open]
    _write_card(
        ep_dir,
        "S1-01",
        status="in_progress",
        stage="S1",
        agent="worker-1",
        claimed_at="2026-12-17T10:00:00Z",
        writer_tool="antigravity",
    )
    # S1-02: completed earlier [09:00:00Z, 09:30:00Z]
    _write_card(
        ep_dir,
        "S1-02",
        status="done",
        stage="S1",
        agent="worker-2",
        started_at="2026-12-17T09:00:00Z",
        completed_at="2026-12-17T09:30:00Z",
        writer_tool="antigravity",
        evidence=["ok"],
    )

    brain = tmp_path / "brain"
    tr = brain / "conv-no-card-sid" / ".system_generated" / "logs" / "transcript.jsonl"
    tr.parent.mkdir(parents=True)
    tr.write_text(
        "\n".join([
            json.dumps({
                "step_index": 0,
                "source": "USER",
                "type": "USER_INPUT",
                "created_at": "2026-12-17T09:15:00Z",
                "content": f"Work in {repo}",
            }),
            json.dumps({
                "step_index": 1,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-17T09:15:00Z",
                "model": "gemini-4-hydrogen-tiered-high",
                "input_tokens": 500,
                "cache_read_tokens": 500,
                "output_tokens": 50,
            }),
            json.dumps({
                "step_index": 2,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-17T10:05:00Z",
                "model": "gemini-4-hydrogen-tiered-high",
                "input_tokens": 200,
                "cache_read_tokens": 800,
                "output_tokens": 50,
            }),
            json.dumps({
                "step_index": 3,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-17T09:45:00Z",
                "model": "gemini-4-hydrogen-tiered-high",
                "input_tokens": 100,
                "cache_read_tokens": 0,
                "output_tokens": 20,
            }),
        ]) + "\n",
        encoding="utf-8",
    )

    now_ep = cns_finops._parse_iso_epoch("2026-12-17T10:10:00Z")
    res = cns_finops_parsers.ingest_local_sessions(
        repo,
        tools=("antigravity",),
        search_roots={"antigravity": [brain]},
        now_epoch=now_ep,
    )
    assert res["ingested_events"] == 3
    events = sorted(cns_device.load_usage_ledger(repo)["events"], key=lambda e: e["ts_epoch"])
    assert events[0]["card_uid"] == "EPIC_000_CNS/S1-02"  # 09:15 inside S1-02 window
    assert events[1]["card_uid"] == ""                    # 09:45 outside all windows
    assert events[2]["card_uid"] == "EPIC_000_CNS/S1-01"  # 10:05 inside S1-01 window
    assert all(e["model"] == "gemini-4-hydrogen-tiered-high" for e in events)

    # Overlapping concurrent active cards with no session_id match MUST stay unattributed
    repo_ov, ep_ov = _init_repo(tmp_path, "overlap_repo")
    _write_card(ep_ov, "S1-01", status="in_progress", claimed_at="2026-12-17T10:00:00Z", writer_tool="antigravity")
    _write_card(ep_ov, "S1-02", status="in_progress", claimed_at="2026-12-17T10:01:00Z", writer_tool="antigravity")
    idx_ov = cns_finops.build_card_claim_window_index(repo_ov)
    ov_ts = cns_finops._parse_iso_epoch("2026-12-17T10:05:00Z")
    uid, _st, _act, _ep, _warn = cns_finops.attribute_event_to_card(
        {"session_id": "unknown-conv", "ts_epoch": ov_ts, "tool": "antigravity"},
        idx_ov,
        now_epoch=ov_ts + 60.0,
    )
    assert uid == ""


# ---------------------------------------------------------------------------
# 3. Tiered Gemini 4 Pricing & Family Normalization
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("model_name", "expected_in", "expected_out", "expected_cr"),
    [
        ("gemini-4-hydrogen-tiered", 0.50, 3.0, 0.05),
        ("gemini-4-hydrogen-tiered-low", 0.50, 3.0, 0.05),
        ("gemini-4-hydrogen-tiered-medium", 0.50, 3.0, 0.05),
        ("gemini-4-hydrogen-tiered-high", 0.50, 3.0, 0.05),
        ("gemini-4-hydrogen-tiered-xhigh", 0.50, 3.0, 0.05),
        ("gemini-4-neon-tiered", 2.0, 12.0, 0.20),
        ("gemini-4-neon-tiered-low", 2.0, 12.0, 0.20),
        ("gemini-4-neon-tiered-medium", 2.0, 12.0, 0.20),
        ("gemini-4-neon-tiered-high", 2.0, 12.0, 0.20),
        ("gemini-4-neon-tiered-xhigh", 2.0, 12.0, 0.20),
        ("gemini-4-carbon-tiered", 1.25, 10.0, 0.125),
        ("gemini-4-carbon-tiered-low", 1.25, 10.0, 0.125),
        ("gemini-4-carbon-tiered-medium", 1.25, 10.0, 0.125),
        ("gemini-4-carbon-tiered-high", 1.25, 10.0, 0.125),
        ("gemini-4-carbon-tiered-xhigh", 1.25, 10.0, 0.125),
        ("gemini-4-helium-tiered", 0.25, 1.50, 0.025),
        ("gemini-4-helium-tiered-low", 0.25, 1.50, 0.025),
        ("gemini-4-helium-tiered-medium", 0.25, 1.50, 0.025),
        ("gemini-4-helium-tiered-high", 0.25, 1.50, 0.025),
        ("gemini-4-helium-tiered-xhigh", 0.25, 1.50, 0.025),
    ],
)
def test_tiered_gemini4_models_resolve_pricing_and_family(
    tmp_path: Path,
    model_name: str,
    expected_in: float,
    expected_out: float,
    expected_cr: float,
) -> None:
    assert cns_finops._normalize_model_family(model_name) == "google_gemini"
    resolved = cns_finops.resolve_model_pricing(model_name, tool="antigravity", repo_root=tmp_path)
    assert resolved["priced"] is True
    assert resolved["matched_model"] == model_name
    assert resolved["match_type"] == "exact"
    assert resolved["model_family"] == "google_gemini"
    assert resolved["rates"]["input_per_1m"] == pytest.approx(expected_in)
    assert resolved["rates"]["output_per_1m"] == pytest.approx(expected_out)
    assert resolved["rates"]["cache_read_per_1m"] == pytest.approx(expected_cr)

    est = cns_finops.estimate_event_cost(
        tmp_path,
        model=model_name,
        tool="antigravity",
        input_tokens=1_000_000,
        output_tokens=1_000_000,
        cache_read_tokens=1_000_000,
    )
    assert est["unpriced"] is False
    assert est["cost_source"] == "estimated_fallback"
    assert est["cost_usd"] == pytest.approx(expected_in + expected_out + expected_cr)


def test_cross_session_forced_release_preserves_claimer_session_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression for P2-3: releasing a card from another session must not overwrite claimer's session_id."""
    repo, ep_dir = _init_repo(tmp_path, "cross_session_rel")
    _write_card(ep_dir, "S1-01", status="todo", stage="S1")

    ep = epic_mod.Epic(ep_dir)
    # Claim under worker session
    monkeypatch.setenv("ANTIGRAVITY_CONVERSATION_ID", "worker-session-111")
    epic_mod.claim_card(ep, "S1-01", agent="worker-a", owns_paths=["src/app.py"])

    # Forced release under coordinator session
    monkeypatch.setenv("ANTIGRAVITY_CONVERSATION_ID", "coordinator-session-999")
    epic_mod.release_card(
        ep,
        "S1-01",
        agent="worker-a",
        status="todo",
        note="Handing back from coordinator",
        force=True,
    )

    loaded = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md")
    assert loaded.opt("session_id") == "worker-session-111"


def test_codex_estimate_event_cost_does_not_double_bill_cached_tokens(tmp_path: Path) -> None:
    """Regression for P2-6: Codex input_tokens includes cached tokens; bill uncached at input rate + cached at cache rate."""
    est = cns_finops.estimate_event_cost(
        tmp_path,
        model="gpt-5.3-codex",
        tool="codex",
        input_tokens=1_000_000,
        cache_read_tokens=800_000,
        output_tokens=100_000,
    )
    # 200k uncached * $1.75/1M = $0.35 + 800k cached * $0.175/1M = $0.14 + 100k out * $14.0/1M = $1.40 => $1.89
    assert est["cost_usd"] == pytest.approx(1.89, abs=1e-6)


def test_concurrent_window_tool_narrowing_prefers_ledger_claim_tool(tmp_path: Path) -> None:
    """Regression for P2-4: ledger claim tool overrides card creator writer_tool during concurrent disambiguation."""
    repo, ep_dir = _init_repo(tmp_path, "claim_tool_pref")
    _write_card(ep_dir, "S1-01", status="in_progress", claimed_at="2026-12-17T10:00:00Z", writer_tool="antigravity")
    _write_card(ep_dir, "S1-02", status="in_progress", claimed_at="2026-12-17T10:00:00Z", writer_tool="antigravity")

    t0 = cns_finops._parse_iso_epoch("2026-12-17T10:00:00Z")
    cns_device.record_usage_event(
        repo, kind="claim", card_uid="EPIC_000_CNS/S1-01", actor="w1", tool="claude", now_epoch=t0
    )
    cns_device.record_usage_event(
        repo, kind="claim", card_uid="EPIC_000_CNS/S1-02", actor="w2", tool="codex", now_epoch=t0
    )
    idx = cns_finops.build_card_claim_window_index(repo)
    uid, _st, _act, _ep, warn = cns_finops.attribute_event_to_card(
        {"session_id": "", "ts_epoch": t0 + 60.0, "tool": "codex"},
        idx,
        now_epoch=t0 + 120.0,
    )
    assert uid == "EPIC_000_CNS/S1-02"
    assert warn is None


def test_pinned_https_connection_falls_back_across_dual_stack_pinned_ips(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression for P2-5: _PinnedHTTPSConnection tries each validated IP in order on connect failure."""
    import ssl
    import cns_remote_transport

    attempted: list[str] = []

    class _DummySock:
        pass

    class _DummyCtx:
        verify_mode = ssl.CERT_REQUIRED
        check_hostname = True
        post_handshake_auth = None

        def wrap_socket(self, sock, server_hostname=None):
            return (sock, server_hostname)

    def _fake_create_conn(addr, timeout=None, source_address=None):
        host_ip, _port = addr
        attempted.append(host_ip)
        if host_ip == "2001:db8::1":
            raise OSError("IPv6 unreachable")
        return _DummySock()

    monkeypatch.setattr(cns_remote_transport.socket, "create_connection", _fake_create_conn)
    conn = cns_remote_transport._PinnedHTTPSConnection(
        "api.github.com",
        443,
        context=_DummyCtx(),
        pinned_ips=("2001:db8::1", "140.82.121.6"),
    )
    conn.connect()
    assert attempted == ["2001:db8::1", "140.82.121.6"]
    assert conn.sock[1] == "api.github.com"
