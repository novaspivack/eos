"""Tests for the 20-50 Agent SwarmCNS Scale Simulation & Contention/Chaos Benchmark Harness."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCALE_SIM = ROOT / "examples" / "advanced-test-lab" / "scale_sim.py"


def _sim_env() -> dict[str, str]:
    env = dict(os.environ)
    yaml_parent = str(Path(yaml.__file__).resolve().parent.parent)
    existing = env.get("PYTHONPATH", "")
    parts = [yaml_parent, str(FRAMEWORK)]
    if existing:
        parts.append(existing)
    env["PYTHONPATH"] = os.pathsep.join(parts)
    return env


def _run_scale_cli(*args: str, timeout: int = 90) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCALE_SIM), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
        env=_sim_env(),
    )


def test_scale_sim_20_agents_with_chaos() -> None:
    """Verify 20 real OS processes across all 5 contention, fencing, board, and chaos planes."""
    proc = _run_scale_cli("--agents", "20", "--cards", "40", "--seed", "42", "--chaos", "--json", timeout=90)
    assert proc.returncode == 0, f"20-agent scale_sim failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    data = json.loads(proc.stdout)

    assert data["ok"] is True
    assert data["violations"] == []
    assert data["agents"] == 20
    assert data["distinct_pids"] == 20
    assert data["cards"] == 40
    assert data["seed"] == 42
    assert data["chaos"] is True
    assert data["double_claims"] == 0
    assert data["corrupted_cards"] == 0
    assert data["lost_board_msgs"] == 0
    assert data["chaos_recovered"] is True
    assert data["validate_strict_ok"] is True
    assert data["claim_ops_per_sec"] > 0
    assert data["p50_ms"] > 0
    assert data["p95_ms"] >= data["p50_ms"]
    assert data["p99_ms"] >= data["p95_ms"]

    p1 = data["planes"]["plane1"]
    assert p1["unique_winners"] == 40
    assert p1["double_claims"] == 0
    assert p1["corrupted_cards"] == 0

    p2 = data["planes"]["plane2"]
    assert p2["stolen_claims"] == 0
    assert p2["stale_rejections"] > 0
    assert p2["stale_releases_rejected"] > 0

    p3 = data["planes"]["plane3"]
    assert p3["overlapping_active_locks"] == 0
    assert p3["path_lock_refusals"] > 0

    p4 = data["planes"]["plane4"]
    assert p4["lost_board_msgs"] == 0
    assert p4["corrupt_jsonl_lines"] == 0
    assert p4["duplicate_markers"] == 0
    assert p4["active_presence_count"] == 20
    assert p4["archive_chunks"] >= 1
    assert p4["cursor_mismatches"] == []

    p5 = data["planes"]["plane5"]
    assert p5["recovered"] is True
    assert p5["stale_epoch_rejected"] is True
    assert p5["diff_redacted_ok"] is True
    assert p5["rewind_ok"] is True
    assert p5["negative_memory_ok"] is True
    assert p5["reclaim_epoch_ok"] is True
    assert p5["index_lock_fresh_refused_ok"] is True
    assert p5["index_lock_stale_cleanup_ok"] is True
    assert p5["index_lock_symlink_refused_ok"] is True


def test_scale_sim_50_agents_with_chaos() -> None:
    """Verify 50 real OS processes under heavy flock contention + seeded chaos recovery."""
    proc = _run_scale_cli("--agents", "50", "--cards", "40", "--seed", "42", "--chaos", "--json", timeout=120)
    assert proc.returncode == 0, f"50-agent scale_sim failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    data = json.loads(proc.stdout)

    assert data["ok"] is True
    assert data["violations"] == []
    assert data["agents"] == 50
    assert data["distinct_pids"] == 50
    assert data["cards"] == 40
    assert data["double_claims"] == 0
    assert data["corrupted_cards"] == 0
    assert data["lost_board_msgs"] == 0
    assert data["chaos_recovered"] is True
    assert data["validate_strict_ok"] is True

    assert data["planes"]["plane1"]["unique_winners"] == 40
    assert data["planes"]["plane2"]["stolen_claims"] == 0
    assert data["planes"]["plane3"]["overlapping_active_locks"] == 0
    assert data["planes"]["plane4"]["corrupt_jsonl_lines"] == 0
    assert data["planes"]["plane4"]["active_presence_count"] == 50
    assert data["planes"]["plane4"]["archive_chunks"] >= 1
    assert data["planes"]["plane5"]["recovered"] is True


def test_scale_sim_markdown_report_mode() -> None:
    """Verify human-readable Markdown benchmark report output when --json is omitted."""
    proc = _run_scale_cli("--agents", "6", "--cards", "8", "--seed", "7", timeout=60)
    assert proc.returncode == 0, f"Markdown report mode failed:\n{proc.stdout}\n{proc.stderr}"
    assert "# SwarmCNS 6-Agent Scale & Chaos Benchmark (PASS)" in proc.stdout
    assert "| Claim Throughput (ops/s) |" in proc.stdout
    assert "## Plane Breakdown" in proc.stdout
