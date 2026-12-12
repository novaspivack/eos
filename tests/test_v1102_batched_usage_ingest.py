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

import eos_device  # noqa: E402
import eos_finops  # noqa: E402
import eos_finops_parsers  # noqa: E402


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "batch_repo"
    (repo / "specs").mkdir(parents=True, exist_ok=True)
    return repo


def test_record_usage_events_batch_dedup_pruning_and_single_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_repo(tmp_path)
    writes: list[Path] = []
    orig_write = eos_device._write_ledger_atomically

    def _spy_write(path: Path, payload: dict) -> None:
        writes.append(path)
        orig_write(path, payload)

    monkeypatch.setattr(eos_device, "_write_ledger_atomically", _spy_write)

    # Empty batch -> zero disk writes
    assert eos_device.record_usage_events_batch(repo, []) == []
    assert len(writes) == 0

    now_ep = 1_800_000_000.0
    old_ep = now_ep - float(eos_device.USAGE_LEDGER_RETENTION_SECONDS) - 3600.0
    specs = [
        {"kind": "usage", "tokens": 100, "cost_usd": 0.01, "tool": "claude", "model": "claude-sonnet-5-5", "now_epoch": now_ep - 60.0, "source_fingerprint": "fp-1"},
        {"kind": "usage", "tokens": 100, "cost_usd": 0.01, "tool": "claude", "model": "claude-sonnet-5-5", "now_epoch": now_ep - 60.0, "source_fingerprint": "fp-1"},  # within-batch dup
        {"kind": "usage", "tokens": 200, "cost_usd": 0.02, "tool": "antigravity", "model": "gemini-4-neon", "now_epoch": now_ep - 30.0, "source_fingerprint": "fp-2"},
        {"kind": "usage", "tokens": 500, "cost_usd": 0.05, "tool": "codex", "model": "gpt-5.4", "now_epoch": old_ep, "source_fingerprint": "fp-old"},
    ]
    recorded = eos_device.record_usage_events_batch(repo, specs, now_epoch=now_ep)
    assert len(recorded) == 3
    assert len(writes) == 1

    # Recent events stay in usage_ledger.json (0600); >7d event archived to finops_rollup.json
    ledger = eos_device.load_usage_ledger(repo)
    assert [e["source_fingerprint"] for e in ledger["events"]] == ["fp-1", "fp-2"]
    assert "fp-old" in eos_finops.load_archived_fingerprints(repo)
    if os.name == "posix":
        assert (eos_device.usage_ledger_path(repo).stat().st_mode & 0o777) == 0o600

    # Re-ingesting identical fingerprints (both live and archived) performs 0 ledger writes
    again = eos_device.record_usage_events_batch(repo, specs, now_epoch=now_ep)
    assert again == []
    assert len(writes) == 1


def test_record_usage_events_batch_validates_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_repo(tmp_path)
    writes: list[Path] = []
    monkeypatch.setattr(eos_device, "_write_ledger_atomically", lambda p, d: writes.append(p))
    with pytest.raises(ValueError, match="tokens"):
        eos_device.record_usage_events_batch(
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
    orig_write = eos_device._write_ledger_atomically

    def _spy_write(path: Path, payload: dict) -> None:
        writes.append(path)
        orig_write(path, payload)

    monkeypatch.setattr(eos_device, "_write_ledger_atomically", _spy_write)

    # Dry-run writes 0 times
    dry = eos_finops_parsers.ingest_local_sessions(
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
    res = eos_finops_parsers.ingest_local_sessions(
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

    ledger = eos_device.load_usage_ledger(repo)
    assert len(ledger["events"]) == 2000

    # Second run is idempotent with 0 additional writes
    res2 = eos_finops_parsers.ingest_local_sessions(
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

    capped = eos_finops_parsers._cap_warnings(noisy, limit=10, tool="codex")
    assert len(capped) <= 11  # <= limit samples + 1 warnings_truncated summary
    codes = {str(w.get("code")) for w in capped}
    assert "unrecognized_event" in codes
    assert "invalid_json" in codes
    assert "negative_tokens_clamped" in codes
    assert "warnings_truncated" in codes
    summary = [w for w in capped if w.get("code") == "warnings_truncated"][-1]
    assert "Suppressed" in str(summary.get("message") or "")

    # Small list under limit is returned untouched
    small = eos_finops_parsers._cap_warnings(noisy[:3], limit=10, tool="codex")
    assert small == noisy[:3]


def test_pricing_fallback_matches_gpt6_and_codex_auto_prefixes(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    est6 = eos_finops.estimate_event_cost(
        repo,
        model="gpt-6.2-preview",
        tool="codex",
        input_tokens=1_000_000,
        output_tokens=100_000,
    )
    assert est6["cost_source"] == "estimated_fallback"
    assert est6["matched_model"] == "gpt-6"
    assert est6["cost_usd"] > 0.0

    est_rev = eos_finops.estimate_event_cost(
        repo,
        model="codex-auto-review",
        tool="codex",
        input_tokens=1_000_000,
        output_tokens=100_000,
    )
    assert est_rev["cost_source"] == "estimated_fallback"
    assert est_rev["matched_model"] == "codex-auto"
    assert est_rev["cost_usd"] > 0.0

    # Unknown model on codex still stays honestly unattributed
    est_unk = eos_finops.estimate_event_cost(
        repo,
        model="totally-unknown-codex-model",
        tool="codex",
        input_tokens=10_000,
    )
    assert est_unk["cost_source"] == "unattributed"
    assert est_unk["cost_usd"] == 0.0


