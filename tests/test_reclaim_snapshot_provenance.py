"""Tests for SwarmCNS v2.4.0 S1-03: Reclaim Snapshot Provenance v2 & Triage Pinning."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_diff  # noqa: E402


def test_reclaim_snapshot_v2_provenance_and_v1_compat(tmp_path: Path) -> None:
    repo = tmp_path / "snap_repo"
    repo.mkdir()

    diff_payload = {
        "ok": True,
        "decision": "allow_live_diff",
        "worktree": str(repo),
        "branch": "cns/EPIC_042_SWX/S1-03",
        "files": [
            {
                "path": "app/main.py",
                "status": "M",
                "added": 2,
                "removed": 1,
                "binary": False,
                "sensitive": False,
                "redacted_count": 0,
                "diff_lines": ["+print('v2')"],
            }
        ],
        "diff_text": "+print('v2')",
        "total_files": 1,
        "shown_files": 1,
        "total_lines": 1,
    }
    prov = {
        "previous_owner": "worker-old",
        "reclaimed_by": "coordinator",
        "reclaim_reason": "stale lease token=ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456",
        "liveness_status": "dead_pid",
        "head_sha": "a" * 40,
        "last_verify_passed": True,
        "last_verify_head": "b" * 40,
        "last_agent_status": "idle",
        "seconds_since_last_commit": 3600,
    }

    meta = cns_diff.save_reclaim_diff_snapshot(
        repo,
        epic_id="EPIC_042_SWX",
        card_id="S1-03",
        claim_epoch=2,
        diff_payload=diff_payload,
        provenance=prov,
    )
    assert meta["version"] == 2
    assert meta["snapshot_id"] == "EPIC_042_SWX__S1-03__epoch2"
    assert len(meta["snapshot_sha256"]) == 64

    loaded = cns_diff.load_reclaim_diff_snapshot(
        repo, epic_id="EPIC_042_SWX", card_id="S1-03", claim_epoch=2
    )
    assert loaded is not None
    assert loaded["version"] == 2
    assert loaded["provenance"]["previous_owner"] == "worker-old"
    assert loaded["provenance"]["reclaimed_by"] == "coordinator"
    assert "ghp_" not in (loaded["provenance"]["reclaim_reason"] or "")
    assert loaded["provenance"]["liveness_status"] == "dead_pid"
    assert loaded["provenance"]["head_sha"] == "a" * 40
    assert loaded["provenance"]["last_verify_passed"] is True
    assert loaded["provenance"]["last_verify_head"] == "b" * 40
    assert loaded["provenance"]["last_agent_status"] == "idle"
    assert loaded["provenance"]["seconds_since_last_commit"] == 3600
    assert loaded["provenance"]["snapshot_sha256"] == meta["snapshot_sha256"]
    assert loaded["triage"] == {
        "status": "pending",
        "triaged_by": None,
        "triaged_at": None,
        "note": "",
    }

    # Backward compatibility: hand-crafted v1 snapshot loads cleanly with normalized defaults
    snap_dir = repo / ".cns-local" / "reclaim-diffs"
    v1_path = snap_dir / "EPIC_042_SWX__S1-03__epoch1.json"
    v1_path.write_text(
        json.dumps(
            {
                "version": 1,
                "saved_at": "2026-12-01T00:00:00Z",
                "epic_id": "EPIC_042_SWX",
                "card_id": "S1-03",
                "claim_epoch": 1,
                "files": [],
                "diff_text": "+legacy v1",
            }
        ),
        encoding="utf-8",
    )
    loaded_v1 = cns_diff.load_reclaim_diff_snapshot(
        repo, epic_id="EPIC_042_SWX", card_id="S1-03", claim_epoch=1
    )
    assert loaded_v1 is not None
    assert loaded_v1["ok"] is True
    assert loaded_v1["version"] == 1
    assert loaded_v1["diff_text"] == "+legacy v1"
    assert loaded_v1["triage"]["status"] == "pending"
    assert "previous_owner" in loaded_v1["provenance"]


def test_triage_validation_and_kept_pinning_against_pruning(tmp_path: Path) -> None:
    repo = tmp_path / "triage_repo"
    repo.mkdir()
    base_payload = {"files": [], "diff_text": "+change", "total_files": 0}

    # Save epoch 1 and pin it as "kept"
    cns_diff.save_reclaim_diff_snapshot(
        repo, epic_id="EPIC_042_SWX", card_id="S1-03", claim_epoch=1, diff_payload=base_payload, max_keep=50
    )
    res_keep = cns_diff.set_reclaim_diff_triage(
        repo,
        "EPIC_042_SWX",
        "S1-03",
        "EPIC_042_SWX__S1-03__epoch1",
        status="kept",
        actor="nova",
        note="salvageable algorithm",
    )
    assert res_keep["ok"] is True
    assert res_keep["triage"]["status"] == "kept"
    assert res_keep["triage"]["triaged_by"] == "nova"

    # Invalid triage status / empty actor rejected
    with pytest.raises(ValueError):
        cns_diff.set_reclaim_diff_triage(
            repo, "EPIC_042_SWX", "S1-03", "latest", status="archived", actor="nova"
        )
    with pytest.raises(ValueError):
        cns_diff.set_reclaim_diff_triage(
            repo, "EPIC_042_SWX", "S1-03", "latest", status="kept", actor=""
        )

    # Save 6 more snapshots with max_keep=3; pinned epoch1 MUST NEVER be pruned
    for ep in range(2, 8):
        time.sleep(0.01)
        cns_diff.save_reclaim_diff_snapshot(
            repo,
            epic_id="EPIC_042_SWX",
            card_id="S1-03",
            claim_epoch=ep,
            diff_payload=base_payload,
            max_keep=3,
        )

    snap_dir = repo / ".cns-local" / "reclaim-diffs"
    remaining = sorted(p.name for p in snap_dir.glob("*.json"))
    assert "EPIC_042_SWX__S1-03__epoch1.json" in remaining
    assert len(remaining) == 3

    # Marking latest as discarded allows pruning normally
    res_disc = cns_diff.set_reclaim_diff_triage(
        repo, "EPIC_042_SWX", "S1-03", "latest", status="discarded", actor="nova", note="obsolete"
    )
    assert res_disc["triage"]["status"] == "discarded"
    removed = cns_diff.prune_reclaim_diff_snapshots(repo, max_keep=1)
    assert removed == 2
    remaining_after = [p.name for p in snap_dir.glob("*.json")]
    assert remaining_after == ["EPIC_042_SWX__S1-03__epoch1.json"]
