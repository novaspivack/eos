"""Tests for EOS v1.9.0 strict 5-field UTC coalescing schedule triggers (S1-04)."""

from __future__ import annotations

import ast
import json
import os
import stat
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
for _p in (ROOT, FRAMEWORK):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import eos_triggers  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Strict 5-Field UTC Cron Parsing & Validation
# ---------------------------------------------------------------------------


def test_parse_cron_all_syntax_variants_and_aliases() -> None:
    s_min = eos_triggers.parse_cron_expression("* * * * *")
    assert len(s_min.minutes) == 60
    assert len(s_min.hours) == 24
    assert s_min.days_of_month == tuple(range(1, 32))
    assert s_min.months == tuple(range(1, 13))
    assert s_min.days_of_week == tuple(range(0, 7))
    assert s_min.min_interval_seconds == 60
    assert not s_min.dom_restricted
    assert not s_min.dow_restricted

    s_step = eos_triggers.parse_cron_expression("*/15 9-17/2 1-10/3 */2 1,3,5")
    assert s_step.minutes == (0, 15, 30, 45)
    assert s_step.hours == (9, 11, 13, 15, 17)
    assert s_step.days_of_month == (1, 4, 7, 10)
    assert s_step.months == (1, 3, 5, 7, 9, 11)
    assert s_step.days_of_week == (1, 3, 5)
    assert s_step.dom_restricted
    assert s_step.dow_restricted
    assert s_step.min_interval_seconds == 900

    s_mix = eos_triggers.parse_cron_expression("0,10-20/5,45 00 05 12 *")
    assert s_mix.minutes == (0, 10, 15, 20, 45)
    assert s_mix.hours == (0,)
    assert s_mix.days_of_month == (5,)
    assert s_mix.months == (12,)

    expected_aliases = {
        "@hourly": "0 * * * *",
        "@daily": "0 0 * * *",
        "@weekly": "0 0 * * 0",
        "@monthly": "0 0 1 * *",
        "@HOURLY": "0 * * * *",
    }
    for alias, norm in expected_aliases.items():
        assert eos_triggers.validate_cron_expression(alias) == []
        parsed = eos_triggers.parse_cron_expression(alias)
        assert parsed.normalized == norm
        assert parsed.alias == alias.lower()


def test_sunday_zero_and_seven_normalization() -> None:
    s0 = eos_triggers.parse_cron_expression("0 8 * * 0")
    s7 = eos_triggers.parse_cron_expression("0 8 * * 7")
    s07 = eos_triggers.parse_cron_expression("0 8 * * 0,7")
    assert s0.days_of_week == (0,)
    assert s7.days_of_week == (0,)
    assert s07.days_of_week == (0,)

    s_range = eos_triggers.parse_cron_expression("0 8 * * 5-7")
    assert s_range.days_of_week == (0, 5, 6)

    s_step = eos_triggers.parse_cron_expression("0 8 * * 1-7/2")
    assert s_step.days_of_week == (0, 1, 3, 5)

    # 2026-12-13 is Sunday; 2026-12-14 is Monday
    sunday = datetime(2026, 12, 13, 8, 0, tzinfo=timezone.utc)
    monday = datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc)
    assert s7.matches(sunday)
    assert not s7.matches(monday)
    assert s_range.matches(sunday)
    assert not s_range.matches(monday)


@pytest.mark.parametrize(
    "bad_expr",
    [
        None,
        123,
        [],
        "",
        "   ",
        "0 * * * *\n",
        "0\t* * * *",
        "* * * *",
        "* * * * * *",
        "*/30 * * * * *",
        "0 0 * * * * *",
        "*/30s * * * *",
        "0/10s * * * *",
        "100ms * * * *",
        "@every 30s",
        "@every 5m",
        "@reboot",
        "@yearly",
        "@unknown",
        "60 * * * *",
        "0 24 * * *",
        "0 0 0 * *",
        "0 0 32 * *",
        "0 0 * 0 *",
        "0 0 * 13 *",
        "0 0 * * 8",
        "-1 * * * *",
        "30-10 * * * *",
        "0 0 * * 5-2",
        "*/0 * * * *",
        "1-10/0 * * * *",
        "*/-2 * * * *",
        "5/2 * * * *",
        "1,,2 * * * *",
        ",1 * * * *",
        "1, * * * *",
        "1-2-3 * * * *",
        "*/2/3 * * * *",
        "0 0 ? * *",
        "0 0 L * *",
        "0 0 * JAN *",
        "0 0 * * MON",
        "٥ * * * *",
        "0 0 31 2 *",
        "0 0 30 2 *",
        "0 0 31 4 *",
    ],
)
def test_validate_and_parse_rejects_malformed_subminute_and_bounds(bad_expr: object) -> None:
    errs = eos_triggers.validate_cron_expression(bad_expr)  # type: ignore[arg-type]
    assert len(errs) >= 1
    with pytest.raises(ValueError):
        eos_triggers.parse_cron_expression(bad_expr)  # type: ignore[arg-type]


def test_wraparound_min_interval_and_or_date_validation() -> None:
    wrap = eos_triggers.parse_cron_expression("0,59 * * * *")
    assert wrap.min_interval_seconds == 60

    # Feb 31 with restricted DOW (Monday) IS reachable via standard cron OR semantics
    assert eos_triggers.validate_cron_expression("0 0 31 2 1") == []


# ---------------------------------------------------------------------------
# 2. UTC Next / Prev Search & Calendar Boundary Edge Cases
# ---------------------------------------------------------------------------


def test_next_and_prev_cron_time_feb29_and_apr30_boundaries() -> None:
    # Leap year Feb 29
    feb29 = "0 0 29 2 *"
    assert eos_triggers.next_cron_time(
        feb29, datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
    ) == datetime(2028, 2, 29, 0, 0, tzinfo=timezone.utc)
    assert eos_triggers.next_cron_time(
        feb29, datetime(2028, 2, 29, 0, 0, tzinfo=timezone.utc)
    ) == datetime(2032, 2, 29, 0, 0, tzinfo=timezone.utc)
    # 2100 is not a leap year; 2096 -> 2104 spans 8 years
    assert eos_triggers.next_cron_time(
        feb29, datetime(2096, 2, 29, 0, 0, tzinfo=timezone.utc)
    ) == datetime(2104, 2, 29, 0, 0, tzinfo=timezone.utc)
    assert eos_triggers.prev_cron_time(
        feb29, datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc)
    ) == datetime(2024, 2, 29, 0, 0, tzinfo=timezone.utc)

    # Apr 30
    apr30 = "15 6 30 4 *"
    assert eos_triggers.next_cron_time(
        apr30, datetime(2026, 4, 30, 6, 15, tzinfo=timezone.utc)
    ) == datetime(2027, 4, 30, 6, 15, tzinfo=timezone.utc)
    assert eos_triggers.prev_cron_time(
        apr30, datetime(2026, 5, 1, 0, 0, tzinfo=timezone.utc)
    ) == datetime(2026, 4, 30, 6, 15, tzinfo=timezone.utc)

    # 31st skips short months (Feb, Apr)
    dom31 = "0 0 31 * *"
    assert eos_triggers.next_cron_time(
        dom31, datetime(2026, 1, 31, 0, 0, tzinfo=timezone.utc)
    ) == datetime(2026, 3, 31, 0, 0, tzinfo=timezone.utc)
    assert eos_triggers.next_cron_time(
        dom31, datetime(2026, 3, 31, 0, 0, tzinfo=timezone.utc)
    ) == datetime(2026, 5, 31, 0, 0, tzinfo=timezone.utc)


def test_next_prev_exact_bounds_year_rollover_and_tz_conversion() -> None:
    # Year rollover
    assert eos_triggers.next_cron_time(
        "* * * * *", datetime(2026, 12, 31, 23, 59, 45, tzinfo=timezone.utc)
    ) == datetime(2027, 1, 1, 0, 0, tzinfo=timezone.utc)
    assert eos_triggers.prev_cron_time(
        "* * * * *", datetime(2027, 1, 1, 0, 0, 30, tzinfo=timezone.utc)
    ) == datetime(2027, 1, 1, 0, 0, tzinfo=timezone.utc)
    assert eos_triggers.prev_cron_time(
        "*/15 * * * *", datetime(2027, 1, 1, 0, 14, 59, tzinfo=timezone.utc)
    ) == datetime(2027, 1, 1, 0, 0, tzinfo=timezone.utc)

    # Non-UTC ZoneInfo converted strictly to UTC
    ny_time = datetime(2026, 12, 10, 19, 0, tzinfo=ZoneInfo("America/New_York"))  # 00:00 UTC next day
    assert eos_triggers.prev_cron_time("@daily", ny_time) == datetime(2026, 12, 11, 0, 0, tzinfo=timezone.utc)

    # DOM + DOW OR semantics: 2026-12-14 is Monday (DOW=1), 2026-12-15 is Tuesday (DOM=15)
    or_expr = "0 0 15 * 1"
    assert eos_triggers.next_cron_time(
        or_expr, datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc)
    ) == datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc)
    assert eos_triggers.next_cron_time(
        or_expr, datetime(2026, 12, 14, 0, 0, tzinfo=timezone.utc)
    ) == datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# 3. Coalescing Zero-Backfill & Same-Minute Idempotency
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("expr", "gap"),
    [
        ("* * * * *", timedelta(hours=72)),
        ("*/5 * * * *", timedelta(hours=72)),
        ("@hourly", timedelta(hours=72)),
        ("@daily", timedelta(days=30)),
    ],
)
def test_laptop_sleep_coalesces_to_strictly_one_tick(tmp_path: Path, expr: str, gap: timedelta) -> None:
    t0 = datetime(2026, 12, 1, 12, 0, 5, tzinfo=timezone.utc)
    r0 = eos_triggers.evaluate_schedule_due("sleep-job", expr, repo_root=tmp_path, now_utc=t0)
    assert r0["due"] is True
    assert r0["ticks"] == 1
    assert r0["emitted_ticks"] == 1
    assert r0["recorded"] is True

    # Machine sleeps for 72h (or 30 days) -> must emit strictly ONE coalesced tick
    t_wake = t0 + gap + timedelta(seconds=20)
    r1 = eos_triggers.evaluate_schedule_due("sleep-job", expr, repo_root=tmp_path, now_utc=t_wake)
    assert r1["due"] is True
    assert r1["ticks"] == 1
    assert r1["emitted_ticks"] == 1
    assert r1["coalesced"] is True
    assert r1["recorded"] is True

    # Immediate retry in the same UTC minute emits 0 ticks
    r2 = eos_triggers.evaluate_schedule_due(
        "sleep-job", expr, repo_root=tmp_path, now_utc=t_wake + timedelta(seconds=25)
    )
    assert r2["due"] is False
    assert r2["ticks"] == 0
    assert r2["emitted_ticks"] == 0
    assert r2["recorded"] is False


def test_same_minute_idempotency_and_next_minute_transition(tmp_path: Path) -> None:
    t_a = datetime(2026, 12, 10, 8, 15, 2, tzinfo=timezone.utc)
    r_a = eos_triggers.evaluate_schedule_due("tick-1m", "* * * * *", repo_root=tmp_path, now_utc=t_a)
    assert r_a["due"] is True
    assert r_a["ticks"] == 1

    # Repeated calls inside same UTC minute emit 0 ticks
    for sec in (15, 30, 59):
        t_same = datetime(2026, 12, 10, 8, 15, sec, tzinfo=timezone.utc)
        r_same = eos_triggers.evaluate_schedule_due("tick-1m", "* * * * *", repo_root=tmp_path, now_utc=t_same)
        assert r_same["due"] is False
        assert r_same["ticks"] == 0

    # Advancing into next minute fires strictly 1 tick
    t_next = datetime(2026, 12, 10, 8, 16, 0, tzinfo=timezone.utc)
    r_next = eos_triggers.evaluate_schedule_due("tick-1m", "* * * * *", repo_root=tmp_path, now_utc=t_next)
    assert r_next["due"] is True
    assert r_next["ticks"] == 1


def test_stateless_and_record_false_do_not_create_files(tmp_path: Path) -> None:
    t0 = datetime(2026, 12, 10, 10, 0, 0, tzinfo=timezone.utc)
    # Stateless (repo_root=None)
    r_stateless = eos_triggers.evaluate_schedule_due(
        "job-a",
        "@hourly",
        now_utc=datetime(2026, 12, 13, 10, 5, 0, tzinfo=timezone.utc),
        last_fired_utc=t0,
    )
    assert r_stateless["due"] is True
    assert r_stateless["ticks"] == 1
    assert r_stateless["coalesced"] is True
    assert r_stateless["recorded"] is False

    # record=False on repo_root must not create .eos-local
    r_dry = eos_triggers.evaluate_schedule_due(
        "job-a", "@hourly", repo_root=tmp_path, now_utc=t0, record=False
    )
    assert r_dry["due"] is True
    assert r_dry["recorded"] is False
    assert not (tmp_path / ".eos-local").exists()


# ---------------------------------------------------------------------------
# 4. Atomic 0o600 Persistence & Symlink / Security Guards
# ---------------------------------------------------------------------------


def test_atomic_0600_state_persistence_and_symlink_guards(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    now = datetime(2026, 12, 10, 14, 0, 10, tzinfo=timezone.utc)

    res = eos_triggers.evaluate_schedule_due("card:EPIC_030_V19/S1-04", "@daily", repo_root=repo, now_utc=now)
    assert res["due"] is True
    assert res["recorded"] is True

    state_file = repo / ".eos-local" / "schedule_state.json"
    lock_file = repo / ".eos-local" / "schedule_state.lock"
    assert state_file.is_file()
    assert lock_file.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(state_file.stat().st_mode) == 0o600
        assert stat.S_IMODE(lock_file.stat().st_mode) == 0o600

    payload = json.loads(state_file.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    entry = payload["schedules"]["card:EPIC_030_V19/S1-04"]
    assert entry["last_fired_utc"] == "2026-12-10T00:00:00Z"
    assert entry["fire_count"] == 1

    # Reject insecure permissions (0o644) fail-closed
    if os.name != "nt":
        os.chmod(state_file, 0o644)
        with pytest.raises(eos_triggers.ScheduleStateError):
            eos_triggers.evaluate_schedule_due("card:EPIC_030_V19/S1-04", "@daily", repo_root=repo, now_utc=now)
        os.chmod(state_file, 0o600)

    # Reject corrupt JSON fail-closed
    state_file.write_text("{not-valid-json", encoding="utf-8")
    with pytest.raises(eos_triggers.ScheduleStateError):
        eos_triggers.evaluate_schedule_due("card:EPIC_030_V19/S1-04", "@daily", repo_root=repo, now_utc=now)

    # Reject symlinked schedule_state.json (including dangling symlink)
    state_file.unlink()
    os.symlink(str(tmp_path / "outside.json"), str(state_file))
    with pytest.raises(eos_triggers.ScheduleStateError):
        eos_triggers.evaluate_schedule_due(
            "card:EPIC_030_V19/S1-04", "@daily", repo_root=repo, now_utc=now, record=False
        )

    # Reject symlinked .eos-local directory
    evil_repo = tmp_path / "evil_repo"
    evil_repo.mkdir()
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    os.symlink(str(outside_dir), str(evil_repo / ".eos-local"))
    with pytest.raises(eos_triggers.ScheduleStateError):
        eos_triggers.evaluate_schedule_due("s1", "@hourly", repo_root=evil_repo, now_utc=now, record=False)

    # Reject symlinked repo_root
    link_repo = tmp_path / "link_repo"
    os.symlink(str(repo), str(link_repo))
    with pytest.raises(eos_triggers.ScheduleStateError):
        eos_triggers.evaluate_schedule_due("s1", "@hourly", repo_root=link_repo, now_utc=now, record=False)


# ---------------------------------------------------------------------------
# 5. evaluate_card_schedules (S2-06 Reflex + S2-04 Validate Integration)
# ---------------------------------------------------------------------------


def test_evaluate_card_schedules_for_reflex_and_validate(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    cards = [
        {"id": "S1-01", "epic_id": "EPIC_030_V19", "status": "todo", "schedule": "0 * * * *"},
        {"id": "S1-02", "epic_id": "EPIC_030_V19", "status": "deferred", "schedule": {"cron": "@daily"}},
        {"id": "S1-03", "epic_id": "EPIC_030_V19", "status": "done", "schedule": "* * * * *"},
        {"id": "S1-04", "epic_id": "EPIC_030_V19", "status": "todo", "schedule": {"cron": "* * * * *", "enabled": False}},
        {"id": "S1-05", "epic_id": "EPIC_030_V19", "status": "todo", "schedule": "* * * * * *"},
        {"id": "S1-06", "epic_id": "EPIC_030_V19", "status": "todo"},  # unscheduled
    ]

    t0 = datetime(2026, 12, 10, 12, 5, 10, tzinfo=timezone.utc)

    # Read-only validation mode (record=False) does not mutate disk
    dry = eos_triggers.evaluate_card_schedules(repo, cards, now_utc=t0, record=False)
    assert dry["summary"]["scanned_count"] == 6
    assert dry["summary"]["scheduled_count"] == 5
    assert [d["card_id"] for d in dry["due_schedules"]] == ["S1-01", "S1-02"]
    assert [s["card_id"] for s in dry["skipped_schedules"]] == ["S1-03", "S1-04"]
    assert [i["card_id"] for i in dry["invalid_schedules"]] == ["S1-05"]
    assert not (repo / ".eos-local").exists()

    # Active reflex mode (record=True) persists 0o600 state and suppresses same-minute duplicates
    live1 = eos_triggers.evaluate_card_schedules(repo, cards, now_utc=t0, record=True)
    assert [d["card_id"] for d in live1["due_schedules"]] == ["S1-01", "S1-02"]
    assert all(d["recorded"] is True for d in live1["due_schedules"])

    live2 = eos_triggers.evaluate_card_schedules(
        repo, cards, now_utc=t0 + timedelta(seconds=30), record=True
    )
    assert live2["due_schedules"] == []
    assert [w["card_id"] for w in live2["waiting_schedules"]] == ["S1-01", "S1-02"]

    # Next hour fires S1-01 again, while @daily S1-02 stays waiting until next UTC midnight
    live3 = eos_triggers.evaluate_card_schedules(
        repo, cards, now_utc=datetime(2026, 12, 10, 13, 0, 5, tzinfo=timezone.utc), record=True
    )
    assert [d["card_id"] for d in live3["due_schedules"]] == ["S1-01"]
    assert [w["card_id"] for w in live3["waiting_schedules"]] == ["S1-02"]


# ---------------------------------------------------------------------------
# 6. Existing wake_on: Regression Parity & Offline/Stdlib Hygiene
# ---------------------------------------------------------------------------


def test_wake_on_regression_parity_and_offline_ast() -> None:
    assert eos_triggers.evaluate_wake_on_gate(True, True, True, False, False) == "surface_ready_to_wake"
    assert eos_triggers.evaluate_wake_on_gate(True, True, True, False, True) == "allow_human_wake"
    errs, warns = eos_triggers.validate_wake_on_schema({"date": "2026-12-20"}, card_status="deferred")
    assert errs == [] and warns == []
    assert eos_triggers.compute_snooze_until(7, today=datetime(2026, 12, 10, tzinfo=timezone.utc).date()) == "2026-12-17"

    src_path = FRAMEWORK / "eos_triggers.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"), str(src_path))
    forbidden_modules = {"urllib", "http", "socket", "requests", "httpx", "aiohttp", "ftplib", "smtplib", "croniter"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in forbidden_modules
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in forbidden_modules
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant):
                    assert kw.value.value is not True
