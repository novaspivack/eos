"""Regression and O(N) performance tests for EOS v1.10.2 batched usage ingestion."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_device  # noqa: E402
import cns_finops  # noqa: E402
import cns_finops_parsers  # noqa: E402


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "batch_repo"
    (repo / "specs").mkdir(parents=True, exist_ok=True)
    return repo


def test_record_usage_events_batch_dedup_pruning_and_single_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_repo(tmp_path)
    writes: list[Path] = []
    orig_write = cns_device._write_ledger_atomically

    def _spy_write(path: Path, payload: dict) -> None:
        writes.append(path)
        orig_write(path, payload)

    monkeypatch.setattr(cns_device, "_write_ledger_atomically", _spy_write)

    # Empty batch -> zero disk writes
    assert cns_device.record_usage_events_batch(repo, []) == []
    assert len(writes) == 0

    now_ep = 1_800_000_000.0
    old_ep = now_ep - float(cns_device.USAGE_LEDGER_RETENTION_SECONDS) - 3600.0
    specs = [
        {"kind": "usage", "tokens": 100, "cost_usd": 0.01, "tool": "claude", "model": "claude-sonnet-5-5", "now_epoch": now_ep - 60.0, "source_fingerprint": "fp-1"},
        {"kind": "usage", "tokens": 100, "cost_usd": 0.01, "tool": "claude", "model": "claude-sonnet-5-5", "now_epoch": now_ep - 60.0, "source_fingerprint": "fp-1"},  # within-batch dup
        {"kind": "usage", "tokens": 200, "cost_usd": 0.02, "tool": "antigravity", "model": "gemini-4-neon", "now_epoch": now_ep - 30.0, "source_fingerprint": "fp-2"},
        {"kind": "usage", "tokens": 500, "cost_usd": 0.05, "tool": "codex", "model": "gpt-5.4", "now_epoch": old_ep, "source_fingerprint": "fp-old"},
    ]
    recorded = cns_device.record_usage_events_batch(repo, specs, now_epoch=now_ep)
    assert len(recorded) == 3
    assert len(writes) == 1

    # Recent events stay in usage_ledger.json (0600); >7d event archived to finops_rollup.json
    ledger = cns_device.load_usage_ledger(repo)
    assert [e["source_fingerprint"] for e in ledger["events"]] == ["fp-1", "fp-2"]
    assert "fp-old" in cns_finops.load_archived_fingerprints(repo)
    if os.name == "posix":
        assert (cns_device.usage_ledger_path(repo).stat().st_mode & 0o777) == 0o600

    # Re-ingesting identical fingerprints (both live and archived) performs 0 ledger writes
    again = cns_device.record_usage_events_batch(repo, specs, now_epoch=now_ep)
    assert again == []
    assert len(writes) == 1


def test_record_usage_events_batch_validates_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_repo(tmp_path)
    writes: list[Path] = []
    monkeypatch.setattr(cns_device, "_write_ledger_atomically", lambda p, d: writes.append(p))
    with pytest.raises(ValueError, match="tokens"):
        cns_device.record_usage_events_batch(
            repo,
            [
                {"kind": "usage", "tokens": 10, "cost_usd": 0.01},
                {"kind": "usage", "tokens": -5, "cost_usd": 0.01},
            ],
        )
    assert len(writes) == 0


def test_ingest_local_sessions_2000_antigravity_events_single_write_and_fast(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_repo(tmp_path)
    brain = tmp_path / "fake_brain"
    conv_dir = brain / "conv-perf-2000" / ".system_generated" / "logs"
    conv_dir.mkdir(parents=True, exist_ok=True)
    tr_path = conv_dir / "transcript.jsonl"

    base_ts = 1_796_990_000
    lines = [
        json.dumps({"step_index": 0, "source": "USER", "type": "USER_INPUT", "created_at": "2026-12-11T12:00:00Z", "content": f"Work in {repo}"})
    ]
    for i in range(1, 2001):
        lines.append(
            json.dumps(
                {
                    "step_index": i,
                    "source": "MODEL",
                    "type": "PLANNER_RESPONSE",
                    "status": "DONE",
                    "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(base_ts + i)),
                    "model": "gemini-4-neon-high",
                    "input_tokens": 1200,
                    "cache_read_tokens": 400,
                    "output_tokens": 250,
                }
            )
        )
    tr_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    writes: list[Path] = []
    orig_write = cns_device._write_ledger_atomically

    def _spy_write(path: Path, payload: dict) -> None:
        writes.append(path)
        orig_write(path, payload)

    monkeypatch.setattr(cns_device, "_write_ledger_atomically", _spy_write)

    # Dry-run writes 0 times
    dry = cns_finops_parsers.ingest_local_sessions(
        repo,
        tools=("antigravity",),
        search_roots={"antigravity": [brain]},
        dry_run=True,
        now_epoch=float(base_ts + 3000),
    )
    assert dry["ingested_events"] == 2000
    assert len(writes) == 0

    # Real run writes usage_ledger.json EXACTLY ONCE and finishes quickly (O(N))
    t0 = time.monotonic()
    res = cns_finops_parsers.ingest_local_sessions(
        repo,
        tools=("antigravity",),
        search_roots={"antigravity": [brain]},
        dry_run=False,
        now_epoch=float(base_ts + 3000),
    )
    elapsed = time.monotonic() - t0
    assert res["ingested_events"] == 2000
    assert len(writes) == 1, f"Expected 1 batched ledger write, got {len(writes)}"
    assert elapsed < 5.0, f"Batched 2000-event ingest took {elapsed:.2f}s (expected < 5s)"

    ledger = cns_device.load_usage_ledger(repo)
    assert len(ledger["events"]) == 2000

    # Second run is idempotent with 0 additional writes
    res2 = cns_finops_parsers.ingest_local_sessions(
        repo,
        tools=("antigravity",),
        search_roots={"antigravity": [brain]},
        dry_run=False,
        now_epoch=float(base_ts + 3000),
    )
    assert res2["ingested_events"] == 0
    assert len(writes) == 1


def test_cli_usage_ingest_accepts_since_hours_alias(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    env = dict(os.environ)
    env["HOME"] = str(tmp_path)
    proc = subprocess.run(
        [
            sys.executable,
            str(FRAMEWORK / "epic.py"),
            "usage",
            "ingest",
            "--tool",
            "claude",
            "--since-hours",
            "24",
            "--dry-run",
            "--repo",
            str(repo),
            "--json",
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=15,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["dry_run"] is True
    assert "by_tool" in payload


def test_cap_warnings_bounds_noise_and_preserves_distinct_codes() -> None:
    noisy = [{"code": "unrecognized_event", "line": i} for i in range(1, 500)]
    noisy.append({"code": "invalid_json", "line": 500})
    noisy.append({"code": "negative_tokens_clamped", "line": 501})

    capped = cns_finops_parsers._cap_warnings(noisy, limit=10, tool="codex")
    assert len(capped) <= 11  # <= limit samples + 1 warnings_truncated summary
    codes = {str(w.get("code")) for w in capped}
    assert "unrecognized_event" in codes
    assert "invalid_json" in codes
    assert "negative_tokens_clamped" in codes
    assert "warnings_truncated" in codes
    summary = [w for w in capped if w.get("code") == "warnings_truncated"][-1]
    assert "Suppressed" in str(summary.get("message") or "")

    # Small list under limit is returned untouched
    small = cns_finops_parsers._cap_warnings(noisy[:3], limit=10, tool="codex")
    assert small == noisy[:3]


def test_pricing_fallback_matches_gpt6_and_codex_auto_prefixes(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    # Version-bump and arbitrary non-snapshot suffixes must NOT silently fall back to gpt-6 / codex-auto
    est6 = cns_finops.estimate_event_cost(
        repo,
        model="gpt-6.2-preview",
        tool="codex",
        input_tokens=1_000_000,
        output_tokens=100_000,
    )
    assert est6["cost_source"] == "unattributed"
    assert est6["unpriced"] is True
    assert est6["matched_model"] == ""
    assert est6["cost_usd"] is None

    est_snap = cns_finops.estimate_event_cost(
        repo,
        model="gpt-6-2026-01-15",
        tool="codex",
        input_tokens=1_000_000,
        output_tokens=100_000,
    )
    assert est_snap["cost_source"] == "prefix_fallback"
    assert est_snap["matched_model"] == "gpt-6"
    assert est_snap["cost_usd"] > 0.0

    # Explicit v2.1.0 fallback table entry prices codex-auto-review cleanly
    est_rev = cns_finops.estimate_event_cost(
        repo,
        model="codex-auto-review",
        tool="codex",
        input_tokens=1_000_000,
        output_tokens=100_000,
    )
    assert est_rev["cost_source"] == "estimated_fallback"
    assert est_rev["matched_model"] == "codex-auto-review"
    assert est_rev["unpriced"] is False
    assert est_rev["cost_usd"] is not None and est_rev["cost_usd"] > 0.0

    # Arbitrary non-snapshot codex-auto suffix still stays honestly unattributed/unpriced
    est_rev_unknown = cns_finops.estimate_event_cost(
        repo,
        model="codex-auto-experimental-v99",
        tool="codex",
        input_tokens=1_000_000,
        output_tokens=100_000,
    )
    assert est_rev_unknown["cost_source"] == "unattributed"
    assert est_rev_unknown["unpriced"] is True
    assert est_rev_unknown["cost_usd"] is None

    # Unknown model on codex still stays honestly unattributed/unpriced
    est_unk = cns_finops.estimate_event_cost(
        repo,
        model="totally-unknown-codex-model",
        tool="codex",
        input_tokens=10_000,
    )
    assert est_unk["cost_source"] == "unattributed"
    assert est_unk["unpriced"] is True
    assert est_unk["cost_usd"] is None


def test_historical_log_ingest_without_now_epoch_keeps_ledger_events(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    claude_root = tmp_path / "claude_proj"
    claude_root.mkdir()
    # Historical log > 30 days before current wall-clock time
    (claude_root / "old.jsonl").write_text(
        json.dumps(
            {
                "type": "assistant",
                "timestamp": "2026-01-10T10:00:00Z",
                "sessionId": "hist-sess",
                "message": {
                    "model": "claude-sonnet-4-5",
                    "usage": {"input_tokens": 500, "output_tokens": 100},
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    res = cns_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude",),
        search_roots={"claude": [claude_root]},
        dry_run=False,
    )
    assert res["ingested_events"] == 1
    ledger = cns_device.load_usage_ledger(repo)
    assert len(ledger["events"]) == 1
    assert ledger["events"][0]["tokens"] == 600


def test_otlp_batch_preserves_acus_on_pruned_historical_spans(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    projected = [
        {
            "tool_name": "devin",
            "model": "devin",
            "input_tokens": 100,
            "output_tokens": 50,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "acus": 2.5,
            "timestamp_utc": "2027-01-01T00:00:00Z",
            "duration_ms": 1000,
            "session_id": "s-old",
            "source_fingerprint": " fp-old-acu ",
        },
        {
            "tool_name": "devin",
            "model": "devin",
            "input_tokens": 200,
            "output_tokens": 50,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "acus": 1.25,
            "timestamp_utc": "2027-01-15T00:00:00Z",
            "duration_ms": 1000,
            "session_id": "s-new",
            "source_fingerprint": "",  # empty fingerprint still preserves acus
        },
    ]
    recorded = cns_finops_parsers._record_otlp_events_to_ledger(repo, projected, runner="otlp-test")
    assert recorded == 2

    ledger = cns_device.load_usage_ledger(repo)["events"]
    assert len(ledger) == 1
    assert ledger[0]["acus"] == pytest.approx(1.25)

    rollup = cns_finops.load_finops_rollup(repo)
    assert rollup["summary"]["total_acus"] == pytest.approx(2.5)
    assert "fp-old-acu" in cns_finops.load_archived_fingerprints(repo)


def test_total_warnings_matches_raw_by_tool_count_when_per_file_capped(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    codex_root = tmp_path / "codex_noisy"
    codex_root.mkdir()
    noisy_lines = [json.dumps({"type": "event_msg", "payload": {"type": "noise"}}) for _ in range(120)]
    (codex_root / "noisy.jsonl").write_text("\n".join(noisy_lines) + "\n", encoding="utf-8")

    res = cns_finops_parsers.ingest_local_sessions(
        repo,
        tools=("codex",),
        search_roots={"codex": [codex_root]},
        dry_run=True,
    )
    raw_by_tool = sum(int(v.get("warnings") or 0) for v in res["by_tool"].values())
    assert raw_by_tool >= 120
    assert res["total_warnings"] == raw_by_tool
    assert len(res["warnings"]) <= cns_finops_parsers.DEFAULT_MAX_INGEST_WARNINGS + 1


def test_unreadable_chmod_000_root_emits_warning_and_batch_now_epoch_parity(tmp_path: Path) -> None:
    assert "load_archived_fingerprints" in cns_finops.__all__
    repo = _make_repo(tmp_path)

    # Batch now_epoch applies to specs that omit now_epoch
    future_ep = 1_900_000_000.0
    recorded = cns_device.record_usage_events_batch(
        repo,
        [{"kind": "usage", "tokens": 42, "cost_usd": 0.01}],
        now_epoch=future_ep,
    )
    assert len(recorded) == 1
    assert recorded[0]["ts_epoch"] == pytest.approx(future_ep)
    assert len(cns_device.load_usage_ledger(repo)["events"]) == 1

    if os.name == "posix" and os.geteuid() != 0:
        locked = tmp_path / "locked_sessions"
        locked.mkdir()
        (locked / "sub.jsonl").write_text("{}\n", encoding="utf-8")
        locked.chmod(0o000)
        try:
            _files, warns = cns_finops_parsers._discover_tool_files("claude", [locked])
            assert any(w.get("code") == "unreadable_root" for w in warns), warns
            _dbs, oc_warns = cns_finops_parsers._discover_opencode_dbs([locked])
            assert any(w.get("code") == "unreadable_root" for w in oc_warns), oc_warns
        finally:
            locked.chmod(0o700)



