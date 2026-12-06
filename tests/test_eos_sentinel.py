"""Unit and CLI tests for framework/eos_sentinel.py (`epic.py sentinel`)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_board  # noqa: E402
import eos_sentinel  # noqa: E402
import epic as epic_mod  # noqa: E402


def _init_git_repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "sentinel_repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()
    return repo, head


def test_sentinel_lifecycle_exit_codes_ci_head_and_broadcast(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, head = _init_git_repo(tmp_path)

    # 1. Missing sentinel -> exit 2
    rc_missing = epic_mod.main(["sentinel", "check", "series-a", "--repo", str(repo), "--json"])
    assert rc_missing == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["exists"] is False and payload["status"] == "MISSING" and payload["ready"] is False

    # 2. PENDING -> exit 2
    rc_pend = epic_mod.main([
        "sentinel", "set", "series-a", "--repo", str(repo),
        "--status", "PENDING", "--notes", "Wave 1 running", "--json",
    ])
    assert rc_pend == 0
    capsys.readouterr()
    rc_chk_p = epic_mod.main(["sentinel", "check", "series-a", "--repo", str(repo)])
    assert rc_chk_p == 2
    capsys.readouterr()

    # 3. READY without --ci-green -> exit 0 normally, exit 2 with --require-ci
    rc_r1 = epic_mod.main(["sentinel", "set", "series-a", "--repo", str(repo), "--status", "READY"])
    assert rc_r1 == 0
    capsys.readouterr()
    assert epic_mod.main(["sentinel", "check", "series-a", "--repo", str(repo)]) == 0
    capsys.readouterr()
    assert epic_mod.main(["sentinel", "check", "series-a", "--repo", str(repo), "--require-ci"]) == 2
    capsys.readouterr()

    # 4. READY with --ci-green, high_water_marks, completed_epics, and --broadcast -> exit 0
    rc_r2 = epic_mod.main([
        "sentinel", "set", "series-a", "--repo", str(repo),
        "--status", "READY",
        "--ci-green",
        "--completed-epic", "EPIC_001_MON",
        "--completed-epic", "EPIC_002_CAT",
        "--gate", "G1",
        "--ci-run", "ci=https://github.com/example/repo/actions/runs/1",
        "--hwm", "last_migration=0104",
        "--hwm", "mcp_tools=24",
        "--next-series", "Series B",
        "--notes", "Pushed and CI green",
        "--broadcast",
        "--json",
    ])
    assert rc_r2 == 0
    set_data = json.loads(capsys.readouterr().out)
    rec = set_data["sentinel"]
    assert rec["head_sha"] == head
    assert rec["ci_verified_green"] is True
    assert rec["completed_epics"] == ["EPIC_001_MON", "EPIC_002_CAT"]
    assert rec["high_water_marks"] == {"last_migration": "0104", "mcp_tools": 24}

    # Check with --require-ci and --verify-head passes (exit 0)
    rc_ok = epic_mod.main([
        "sentinel", "check", "series-a", "--repo", str(repo), "--require-ci", "--verify-head", "--json"
    ])
    assert rc_ok == 0
    ok_data = json.loads(capsys.readouterr().out)
    assert ok_data["ready"] is True and ok_data["head_matches_local"] is True

    # Broadcast posted a handoff message to .eos-board/
    snap = eos_board.collect_board_snapshot(repo)
    assert any(
        m.get("kind") == "handoff" and "[sentinel:series-a]" in str(m.get("message") or "")
        for m in snap.get("messages") or []
    )

    # Mismatched HEAD fails --verify-head (exit 2)
    epic_mod.main([
        "sentinel", "set", "series-a", "--repo", str(repo),
        "--status", "READY", "--ci-green", "--head-sha", "0" * 40,
    ])
    capsys.readouterr()
    assert epic_mod.main(["sentinel", "check", "series-a", "--repo", str(repo), "--verify-head"]) == 2
    capsys.readouterr()

    # 5. List & Clear
    assert epic_mod.main(["sentinel", "list", "--repo", str(repo), "--json"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["sentinels"]) == 1 and listed["sentinels"][0]["slug"] == "series-a"

    assert epic_mod.main(["sentinel", "clear", "series-a", "--repo", str(repo), "--json"]) == 0
    cleared = json.loads(capsys.readouterr().out)
    assert cleared["cleared"] is True
    assert epic_mod.main(["sentinel", "check", "series-a", "--repo", str(repo)]) == 2


def test_sentinel_blocked_requires_error_summary_and_exits_3(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, _ = _init_git_repo(tmp_path)
    with pytest.raises(eos_sentinel.SentinelError):
        eos_sentinel.set_sentinel(repo, "series-b", status="BLOCKED", error_summary="")

    rc_set = epic_mod.main([
        "sentinel", "set", "series-b", "--repo", str(repo),
        "--status", "BLOCKED", "--error", "CI lint job failed on Python 3.10",
    ])
    assert rc_set == 0
    capsys.readouterr()

    rc_chk = epic_mod.main(["sentinel", "check", "series-b", "--repo", str(repo), "--json"])
    assert rc_chk == 3
    data = json.loads(capsys.readouterr().out)
    assert data["blocked"] is True and data["ready"] is False
    assert "Python 3.10" in data["reason"]


def test_sentinel_rejects_path_traversal_slugs(tmp_path: Path) -> None:
    repo, _ = _init_git_repo(tmp_path)
    for bad in ("../escape", "a/b", "a\\b", ".hidden", "bad\x00slug", ""):
        with pytest.raises(eos_sentinel.SentinelError):
            eos_sentinel.set_sentinel(repo, bad, status="READY")
        with pytest.raises(eos_sentinel.SentinelError):
            eos_sentinel.check_sentinel(repo, bad)
