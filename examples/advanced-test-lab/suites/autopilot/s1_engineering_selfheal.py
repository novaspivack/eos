"""Suite 1 (`EPIC_001_ENG`): Engineering & 3A Self-Heal in an isolated worktree."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from suites import (
    SuiteSpec,
    check_record,
    ensure_repo_cns_imports,
    make_suite_result,
    reset_lab_budget_state,
    run_epic,
    validate_epic_strict,
)

SUITE_ID = "s1_engineering_selfheal"
BENCH = "autopilot"
EPIC_ID = "EPIC_001_ENG"
EPIC_DIR = f"specs/{EPIC_ID}"
TITLE = "Engineering Implementation & 3A Self-Heal"
STOPPING_CONDITIONS = {
    "max_waves": 2,
    "max_self_heal_retries": 2,
    "max_cards": 3,
    "timeout_seconds": 180,
    "budget_cap_usd": 1.00,
}

RATE_LIMITER_PY = '''"""Token-bucket rate limiter with deliberately seeded burst edge-case defect."""

from __future__ import annotations


class TokenBucketRateLimiter:
    """Simple deterministic token bucket for SwarmCNS Autopilot self-heal testing."""

    def __init__(self, capacity: int, refill_per_sec: float) -> None:
        if capacity <= 0 or refill_per_sec <= 0:
            raise ValueError("capacity and refill_per_sec must be positive")
        self.capacity = float(capacity)
        self.refill_per_sec = float(refill_per_sec)
        self.tokens = float(capacity)
        self.last_ts = 0.0

    def allow(self, now_ts: float, cost: float = 1.0) -> bool:
        """Consume ``cost`` tokens if available after refilling up to ``now_ts``."""
        elapsed = max(0.0, float(now_ts) - self.last_ts)
        # Seeded defect: omits clamping to self.capacity and allows non-positive cost.
        self.tokens = self.tokens + elapsed * self.refill_per_sec
        self.last_ts = float(now_ts)
        if self.tokens >= cost:
            self.tokens -= cost
            return True
        return False
'''

TEST_RATE_LIMITER_PY = '''"""Unit tests for TokenBucketRateLimiter (includes seeded edge-case failure)."""

from __future__ import annotations

import pytest

from app.rate_limiter import TokenBucketRateLimiter


def test_basic_consume_and_refill() -> None:
    lim = TokenBucketRateLimiter(capacity=2, refill_per_sec=1.0)
    assert lim.allow(0.0) is True
    assert lim.allow(0.0) is True
    assert lim.allow(0.0) is False
    assert lim.allow(1.0) is True


def test_burst_clamp_and_invalid_cost() -> None:
    lim = TokenBucketRateLimiter(capacity=2, refill_per_sec=5.0)
    assert lim.allow(100.0) is True
    # Tokens must clamp to capacity (2.0) before subtracting 1.0 -> 1.0 remaining.
    assert lim.tokens == pytest.approx(1.0)
    with pytest.raises(ValueError):
        lim.allow(100.0, cost=0.0)
'''

RATE_LIMITER_METRICS_PY = '''"""Metrics helper for TokenBucketRateLimiter (Wave 2 DAG card)."""

from __future__ import annotations


def summarize_utilization(granted: int, denied: int) -> dict[str, float]:
    """Return acceptance ratio and total requests."""
    total = max(0, int(granted)) + max(0, int(denied))
    ratio = (float(granted) / float(total)) if total > 0 else 0.0
    return {"total": float(total), "accept_ratio": round(ratio, 4)}
'''

TEST_RATE_LIMITER_METRICS_PY = '''"""Unit tests for rate_limiter_metrics."""

from __future__ import annotations

from app.rate_limiter_metrics import summarize_utilization


def test_summarize_utilization() -> None:
    res = summarize_utilization(3, 1)
    assert res["total"] == 4.0
    assert res["accept_ratio"] == 0.75
    assert summarize_utilization(0, 0)["accept_ratio"] == 0.0
'''

VERIFY_S1_PY = '''#!/usr/bin/env python3
"""Targeted pytest runner scoped to changed files inside the active worktree."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path.cwd()
    diff = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    status_text = diff.stdout or ""
    if "rate_limiter_metrics" in status_text:
        target = "tests/test_rate_limiter_metrics.py"
    else:
        target = "tests/test_rate_limiter.py"
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", target], cwd=root, check=False)
    return int(proc.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
'''

RUNNER_S1_PY = '''#!/usr/bin/env python3
"""Deterministic worktree runner for S1: fails once on attempt 0, fixes cleanly on attempt >= 1."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PARTIAL_RATE_LIMITER = """\\\"\\\"\\\"Token-bucket rate limiter (attempt 0 partial fix).\\\"\\\"\\\"

from __future__ import annotations


class TokenBucketRateLimiter:
    def __init__(self, capacity: int, refill_per_sec: float) -> None:
        if capacity <= 0 or refill_per_sec <= 0:
            raise ValueError("capacity and refill_per_sec must be positive")
        self.capacity = float(capacity)
        self.refill_per_sec = float(refill_per_sec)
        self.tokens = float(capacity)
        self.last_ts = 0.0

    def allow(self, now_ts: float, cost: float = 1.0) -> bool:
        elapsed = max(0.0, float(now_ts) - self.last_ts)
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_per_sec)
        self.last_ts = float(now_ts)
        # Deliberately still missing `cost <= 0` validation so pytest fails on attempt 0.
        if self.tokens >= cost:
            self.tokens -= cost
            return True
        return False
"""

FIXED_RATE_LIMITER = """\\\"\\\"\\\"Token-bucket rate limiter (self-heal fixed).\\\"\\\"\\\"

from __future__ import annotations


class TokenBucketRateLimiter:
    def __init__(self, capacity: int, refill_per_sec: float) -> None:
        if capacity <= 0 or refill_per_sec <= 0:
            raise ValueError("capacity and refill_per_sec must be positive")
        self.capacity = float(capacity)
        self.refill_per_sec = float(refill_per_sec)
        self.tokens = float(capacity)
        self.last_ts = 0.0

    def allow(self, now_ts: float, cost: float = 1.0) -> bool:
        if cost <= 0:
            raise ValueError("cost must be positive")
        elapsed = max(0.0, float(now_ts) - self.last_ts)
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_per_sec)
        self.last_ts = float(now_ts)
        if self.tokens >= cost:
            self.tokens -= cost
            return True
        return False
"""

UPDATED_METRICS = """\\\"\\\"\\\"Metrics helper for TokenBucketRateLimiter (Wave 2 DAG card).\\\"\\\"\\\"

from __future__ import annotations


def summarize_utilization(granted: int, denied: int) -> dict[str, float]:
    \\\"\\\"\\\"Return acceptance ratio, denial ratio, and total requests.\\\"\\\"\\\"
    total = max(0, int(granted)) + max(0, int(denied))
    ratio = (float(granted) / float(total)) if total > 0 else 0.0
    return {
        "total": float(total),
        "accept_ratio": round(ratio, 4),
        "deny_ratio": round(1.0 - ratio, 4) if total > 0 else 0.0,
    }
"""


def main() -> int:
    prompt = sys.stdin.read()
    wt = Path(os.environ.get("CNS_WORKTREE_PATH") or os.getcwd())
    attempt = int(os.environ.get("CNS_SELF_HEAL_ATTEMPT", "0") or "0")
    if "rate_limiter_metrics" in prompt or "S1-02" in prompt:
        target = wt / "app" / "rate_limiter_metrics.py"
        target.write_text(UPDATED_METRICS, encoding="utf-8")
        print(f"s1-runner: updated {target.name} in wave 2")
        return 0
    target = wt / "app" / "rate_limiter.py"
    target.write_text(PARTIAL_RATE_LIMITER if attempt == 0 else FIXED_RATE_LIMITER, encoding="utf-8")
    print(f"s1-runner: wrote rate_limiter.py (attempt={attempt})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def provision(repo_root: Path, python_bin: str, *, bare_remote: Path | None = None, cns_root: Path | None = None) -> dict[str, Any]:
    """Seed app/rate_limiter.py, tests, verify helper, and EPIC_001_ENG cards."""
    del bare_remote, cns_root
    (repo_root / "app" / "rate_limiter.py").write_text(RATE_LIMITER_PY, encoding="utf-8")
    (repo_root / "app" / "rate_limiter_metrics.py").write_text(RATE_LIMITER_METRICS_PY, encoding="utf-8")
    (repo_root / "tests" / "test_rate_limiter.py").write_text(TEST_RATE_LIMITER_PY, encoding="utf-8")
    (repo_root / "tests" / "test_rate_limiter_metrics.py").write_text(TEST_RATE_LIMITER_METRICS_PY, encoding="utf-8")
    verify_script = repo_root / "scripts" / "verify_s1.py"
    verify_script.parent.mkdir(parents=True, exist_ok=True)
    verify_script.write_text(VERIFY_S1_PY, encoding="utf-8")

    runners_dir = repo_root / ".cns-local" / "runners"
    runners_dir.mkdir(parents=True, exist_ok=True)
    runner_path = runners_dir / "s1_runner.py"
    runner_path.write_text(RUNNER_S1_PY, encoding="utf-8")

    run_epic(repo_root, python_bin, "init", "--epic", EPIC_DIR, "--id", EPIC_ID, "--title", TITLE)
    run_epic(
        repo_root,
        python_bin,
        "new",
        "S1-01",
        "--epic",
        EPIC_DIR,
        "--stage",
        "S1",
        "--title",
        "Fix TokenBucketRateLimiter capacity clamp and positive cost validation",
        "--owns-paths",
        "app/rate_limiter.py",
        "tests/test_rate_limiter.py",
        "--scope",
        "Fix the burst clamping and cost validation bugs in app/rate_limiter.py so all tests in tests/test_rate_limiter.py pass.",
        "--acceptance",
        "All tests in tests/test_rate_limiter.py pass with fresh verification receipt and cross-model sign-off.",
    )
    run_epic(
        repo_root,
        python_bin,
        "new",
        "S1-02",
        "--epic",
        EPIC_DIR,
        "--stage",
        "S1",
        "--depends-on",
        "S1-01",
        "--title",
        "Extend rate_limiter_metrics utilization summary with deny_ratio",
        "--owns-paths",
        "app/rate_limiter_metrics.py",
        "tests/test_rate_limiter_metrics.py",
        "--scope",
        "Add deny_ratio to summarize_utilization in app/rate_limiter_metrics.py after S1-01 completes.",
        "--acceptance",
        "tests/test_rate_limiter_metrics.py passes cleanly.",
    )
    validate_epic_strict(repo_root, python_bin, EPIC_DIR)
    return {
        "epic_id": EPIC_ID,
        "epic_dir": EPIC_DIR,
        "runners": {
            "lab-eng-selfheal": {
                "command": [python_bin, str(runner_path)],
                "prompt_mode": "stdin",
                "timeout_seconds": 60.0,
                "description": "Deterministic S1 engineering self-heal test runner.",
            }
        },
    }


def run_deterministic(
    repo_root: Path,
    python_bin: str,
    *,
    bare_remote: Path | None = None,
    cns_root: Path | None = None,
) -> dict[str, Any]:
    """Run S1 end-to-end via Autopilot multi-wave + 3A self-heal + cross-model verifier."""
    del bare_remote, cns_root
    started = time.monotonic()
    reset_lab_budget_state(repo_root, python_bin)
    cns_config, _cns_board, epic_mod = ensure_repo_cns_imports(repo_root, include_autopilot=True)
    from suites import import_autopilot_module  # noqa: PLC0415

    autopilot = import_autopilot_module()
    import cns_autopilot_kernel  # noqa: PLC0415

    # Unlock canary if active from config bootstrap so multi-wave runs 2 waves
    canary_path = repo_root / ".cns-local" / "canary_state.json"
    if canary_path.is_file():
        canary_path.write_text(json.dumps({"schema_version": 1, "canary_active": False}), encoding="utf-8")

    res = autopilot.dispatch_multi_wave(
        repo_root,
        epic_path=EPIC_DIR,
        max_waves=2,
        max_workers=1,
        profile_name="engineer",
        runner_name="lab-eng-selfheal",
        budget_cap_usd=2.00,
        spent_usd=0.0,
        timeout_seconds=60.0,
        strict_v2=True,
        self_heal_enabled=True,
        verify_cmd=[python_bin, str(repo_root / "scripts" / "verify_s1.py")],
        cross_model_verifier=lambda _ctx: {
            "passed": True,
            "auditor_model_family": "anthropic_claude",
            "auditor": "cross-model-verifier",
        },
    )

    wave_hist = cns_autopilot_kernel.load_wave_history(repo_root)
    self_heal_events = [
        e for e in wave_hist.get("events", [])
        if e.get("epic_id") == EPIC_ID and e.get("kind") == "self_heal_retry"
    ]
    journal = cns_autopilot_kernel.load_autopilot_journal(repo_root)
    done_entries = [
        e for e in (journal.get("entries") or {}).values()
        if e.get("epic_id") == EPIC_ID and e.get("phase") == "DONE"
    ]
    ep = epic_mod.Epic(repo_root / EPIC_DIR)
    cards, _ = epic_mod.load_cards(ep)

    checks = [
        check_record("multi_wave_ok", bool(res.get("ok")), f"gate={res.get('gate_reason')}, waves={res.get('waves_executed')}"),
        check_record("two_waves_executed", int(res.get("waves_executed") or 0) == 2, f"waves={res.get('waves_executed')}"),
        check_record("self_heal_3a_triggered", len(self_heal_events) >= 1, f"self_heal_retries={len(self_heal_events)}"),
        check_record("s1_01_done", cards["S1-01"].status == "done", f"status={cards['S1-01'].status}"),
        check_record("s1_02_done", cards["S1-02"].status == "done", f"status={cards['S1-02'].status}"),
        check_record("journal_done_phases", len(done_entries) >= 2, f"done_journal_entries={len(done_entries)}"),
    ]
    return make_suite_result(
        SUITE_SPEC,
        started_at=started,
        checks=checks,
        why_stopped=str(res.get("gate_reason") or "completed"),
        metrics={
            "waves_executed": res.get("waves_executed"),
            "self_heal_retries": len(self_heal_events),
            "total_dispatched": res.get("total_dispatched"),
        },
    )


def live_prompt(repo_root: Path) -> str:
    """Return bounded live LLM prompt for Suite 1."""
    return (
        f"Work in {repo_root} on epic {EPIC_DIR}. Claim the next ready card, "
        "fix app/rate_limiter.py so tests/test_rate_limiter.py passes 100%, "
        "run verify, and release the card when done. Do not push."
    )


SUITE_SPEC = SuiteSpec(
    suite_id=SUITE_ID,
    bench=BENCH,
    epic_id=EPIC_ID,
    title=TITLE,
    stopping_conditions=STOPPING_CONDITIONS,
    provision=provision,
    run_deterministic=run_deterministic,
    live_prompt=live_prompt,
)
