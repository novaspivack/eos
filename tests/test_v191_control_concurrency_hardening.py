"""Pass 2 Control-Plane, Concurrency, Rollback Saga, Autopilot & Doctor Hardening Tests (EOS v1.9.1 S3-03).

Covers:
1. CTL-01..CTL-09 remediation verification (positive, negative, and concurrency tests).
2. Prioritized negative-path test backfill from S1-04 (eos_autopilot_kernel, eos_worktree,
   eos_backlog, eos_email_cos, eos_doctor, and causal rollback compensation).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import contextlib
import json
import os
import plistlib
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_autopilot_kernel  # noqa: E402
import eos_backlog  # noqa: E402
import eos_board  # noqa: E402
import eos_control_loops  # noqa: E402
import eos_doctor  # noqa: E402
import eos_email_cos  # noqa: E402
import eos_human_wait  # noqa: E402
import eos_mandates  # noqa: E402
import eos_methodologies  # noqa: E402
import eos_reflex  # noqa: E402
import eos_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    )


def _create_epic(
    repo: Path,
    epic_id: str,
    *,
    cards: tuple[str, ...] = ("S1-01",),
    kind: str | None = None,
    owns_paths_by_card: dict[str, list[str]] | None = None,
    commit: bool = True,
) -> Path:
    ep = repo / "specs" / epic_id
    eos_dir = ep / "_eos"
    work_dir = eos_dir / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    kind_line = f"kind: {kind}\n" if kind else ""
    (eos_dir / "EPIC.md").write_text(
        f"---\nid: {epic_id}\ntitle: Hardening Epic {epic_id}\nstatus: active\n{kind_line}"
        f"owner: coordinator\nscope: Control hardening tests.\nsupersedes: []\nsuperseded_by: []\n"
        f"tracked_by:\n  - _eos/STATE.md\nopen_items: []\n---\n\n# {epic_id}\n",
        encoding="utf-8",
    )
    (eos_dir / "STATE.md").write_text(
        "# STATE\n\n<!-- eos:auto:start -->\n<!-- eos:auto:end -->\n",
        encoding="utf-8",
    )
    (eos_dir / "DECISIONS.md").write_text("# DECISIONS\n", encoding="utf-8")

    owns_map = owns_paths_by_card or {}
    for cid in cards:
        stage = cid.split("-", 1)[0]
        owns = owns_map.get(cid) or []
        owns_yaml = (
            "owns_paths:\n" + "".join(f"  - {p}\n" for p in owns)
            if owns
            else "owns_paths: []\n"
        )
        (work_dir / f"{cid}.md").write_text(
            f"---\n"
            f"id: {cid}\n"
            f"title: Card {cid}\n"
            f"stage: {stage}\n"
            f"lane: core\n"
            f"gate: G1\n"
            f"status: todo\n"
            f"owner: coordinator\n"
            f"{owns_yaml}"
            f"depends_on: []\n"
            f"decisions: []\n"
            f"spec: []\n"
            f"evidence: []\n"
            f"created: 2026-12-10\n"
            f"updated: 2026-12-10\n"
            f"---\n\n"
            f"## Scope\n\nWork on {cid}.\n\n"
            f"## Acceptance\n\n- Tests pass.\n",
            encoding="utf-8",
        )

    if commit:
        _git(repo, "add", ".")
        _git(repo, "commit", "-q", "-m", f"seed {epic_id}")
    return ep


def _init_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n**/.eos.lock\n", encoding="utf-8")
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "schema_version: 1\nrepo_id: test-hardening\n", encoding="utf-8"
    )
    (repo / "framework").mkdir(parents=True, exist_ok=True)
    (repo / "framework" / "shared.py").write_text("X = 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


# ---------------------------------------------------------------------------
# 1. CTL-01: Cross-epic owns_paths claim TOCTOU & record_presence rollback
# ---------------------------------------------------------------------------


def test_ctl01_concurrent_cross_epic_claim_serializes_and_never_nests_locks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "ctl01_race")
    ep_a_dir = _create_epic(
        repo,
        "EPIC_001_A",
        cards=("S1-01",),
        owns_paths_by_card={"S1-01": ["framework/shared.py"]},
    )
    ep_b_dir = _create_epic(
        repo,
        "EPIC_002_B",
        cards=("S1-01",),
        owns_paths_by_card={"S1-01": ["framework/shared.py"]},
    )
    ep_a = epic_mod.load_epic(ep_a_dir)
    ep_b = epic_mod.load_epic(ep_b_dir)

    lock_tl = threading.local()
    nested_violations: list[str] = []
    orig_epic_lock = epic_mod.epic_lock
    orig_board_lock = eos_board.board_lock

    @contextlib.contextmanager
    def tracked_epic_lock(epic_obj: Any, *, shared: bool = False):
        held = getattr(lock_tl, "held", [])
        lock_tl.held = held
        if "board" in held:
            nested_violations.append("epic_lock inside board_lock")
        held.append("epic")
        try:
            with orig_epic_lock(epic_obj, shared=shared):
                yield
        finally:
            held.pop()

    @contextlib.contextmanager
    def tracked_board_lock(r: Path | str):
        held = getattr(lock_tl, "held", [])
        lock_tl.held = held
        if "epic" in held:
            nested_violations.append("board_lock inside epic_lock")
        held.append("board")
        try:
            with orig_board_lock(r) as bdir:
                yield bdir
        finally:
            held.pop()

    monkeypatch.setattr(epic_mod, "epic_lock", tracked_epic_lock)
    monkeypatch.setattr(eos_board, "board_lock", tracked_board_lock)

    barrier = threading.Barrier(2)

    def _claim(ep: epic_mod.Epic, agent_name: str) -> str:
        barrier.wait(timeout=5)
        try:
            epic_mod.claim_card(ep, "S1-01", agent=agent_name)
            return "claimed"
        except epic_mod.CardClaimedError:
            return "rejected"

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_a = pool.submit(_claim, ep_a, "agent-a")
        fut_b = pool.submit(_claim, ep_b, "agent-b")
        outcomes = sorted([fut_a.result(timeout=15), fut_b.result(timeout=15)])

    assert outcomes == ["claimed", "rejected"]
    assert nested_violations == []

    card_a = epic_mod.parse_card(ep_a.work / "S1-01.md")
    card_b = epic_mod.parse_card(ep_b.work / "S1-01.md")
    statuses = sorted([card_a.status, card_b.status])
    assert statuses == ["in_progress", "todo"]
    loser = card_a if card_a.status == "todo" else card_b
    assert loser.opt("agent") is None


def test_ctl01_record_presence_failure_rolls_back_claimed_card(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "ctl01_rollback")
    ep_dir = _create_epic(
        repo,
        "EPIC_001_RB",
        cards=("S1-01",),
        owns_paths_by_card={"S1-01": ["framework/shared.py"]},
    )
    ep = epic_mod.load_epic(ep_dir)

    def _boom_presence(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise RuntimeError("simulated presence disk write error")

    monkeypatch.setattr(eos_board, "record_presence", _boom_presence)
    with pytest.raises(epic_mod.EosError, match="Failed to register claim presence"):
        epic_mod.claim_card(ep, "S1-01", agent="worker-1")

    c = epic_mod.parse_card(ep.work / "S1-01.md")
    assert c.status == "todo"
    assert c.opt("agent") is None
    assert epic_mod.card_claim_epoch(c) == 0


# ---------------------------------------------------------------------------
# 2. CTL-02 & CTL-03: email-watcher launchd --loop + zero nested locks
# ---------------------------------------------------------------------------


def test_ctl02_render_launchd_plist_email_watcher_uses_loop_and_runs_cleanly(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "ctl02_launchd")
    xml_str = eos_email_cos.render_launchd_plist(repo, "email-watcher")
    plist = plistlib.loads(xml_str.encode("utf-8"))
    assert plist["KeepAlive"] is True
    assert plist["RunAtLoad"] is True
    assert plist["ProgramArguments"][-3:] == ["intake", "watch-email", "--loop"]

    # Negative validation on bad service / unsafe executable tokens
    with pytest.raises(eos_email_cos.EmailCosValidationError):
        eos_email_cos.render_launchd_plist(repo, "not-a-service")
    with pytest.raises(eos_email_cos.EmailCosValidationError):
        eos_email_cos.render_launchd_plist(repo, "email-watcher", extra_args=("--foo\nbar",))
    with pytest.raises(eos_email_cos.EmailCosValidationError):
        eos_email_cos.render_launchd_plist(repo, "tunnel", tunnel_name="bad;tunnel")

    # --loop --max-iterations 1 completes cleanly
    rc, out, _err = _run_epic_cli(repo, ["intake", "watch-email", "--loop", "--max-iterations", "1", "--json"])
    assert rc == 0
    payload = json.loads(out)
    assert payload["ok"] is True
    assert payload["iterations"] == 1


def _run_epic_cli(repo: Path, argv: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, str(ROOT / "framework" / "epic.py"), *argv, "--repo", str(repo)],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def test_ctl03_email_watcher_never_nests_watcher_dedup_or_epic_locks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "ctl03_locks")
    _create_epic(repo, "EPIC_001_INBOX", cards=("INB-001",), kind="triage_inbox")
    eos_email_cos.init_local_email_bridge(
        repo,
        owner_emails=["owner@example.com"],
        inbox_address="cos@example.com",
        backend="resend",
    )

    # Track lock depth across eos_email_cos._local_file_lock + epic_mod.epic_lock
    orig_local_lock = eos_email_cos._local_file_lock
    orig_epic_lock = epic_mod.epic_lock
    active: list[str] = []
    max_depth = 0
    observed: list[str] = []

    @contextlib.contextmanager
    def spy_local_lock(lock_path: Path):
        nonlocal max_depth
        assert active == [], f"Nested lock detected before {lock_path.name}: {active}"
        active.append(lock_path.name)
        observed.append(lock_path.name)
        max_depth = max(max_depth, len(active))
        try:
            with orig_local_lock(lock_path):
                yield
        finally:
            active.pop()

    @contextlib.contextmanager
    def spy_epic_lock(epic_obj: Any, *, shared: bool = False):
        nonlocal max_depth
        assert active == [], f"Nested lock detected before epic_lock: {active}"
        active.append("epic_lock")
        observed.append("epic_lock")
        max_depth = max(max_depth, len(active))
        try:
            with orig_epic_lock(epic_obj, shared=shared):
                yield
        finally:
            active.pop()

    monkeypatch.setattr(eos_email_cos, "_local_file_lock", spy_local_lock)
    monkeypatch.setattr(epic_mod, "epic_lock", spy_epic_lock)

    records_file = repo / ".eos-local" / "inbound.json"
    records_file.parent.mkdir(parents=True, exist_ok=True)
    records_file.write_text(
        json.dumps(
            [
                {
                    "from": "attacker@untrusted.example",
                    "subject": "Quarantine me",
                    "body": "Untrusted inbound mail",
                    "message_id": "<untrusted-1@untrusted.example>",
                },
                {
                    "from": "owner@example.com",
                    "subject": "Status check",
                    "body": "Give status",
                    "message_id": "<owner-1@example.com>",
                    "auth": {"spf": "pass", "dkim": "pass", "dmarc": "pass"},
                },
            ]
        ),
        encoding="utf-8",
    )
    res = eos_email_cos.run_email_watcher_once(repo, from_json=records_file)
    assert res["ok"] is True
    assert res["quarantined"] == 1
    assert res["authorized"] == 1
    assert max_depth == 1
    assert ".email_watcher.lock" in observed
    assert ".owner_cos_dedup.lock" in observed
    assert ".outbound_email_drafts.lock" in observed

    # Direct nested _local_file_lock call must fail loudly
    lock_a = repo / ".eos-local" / ".test_a.lock"
    lock_b = repo / ".eos-local" / ".test_b.lock"
    with orig_local_lock(lock_a):
        with pytest.raises(eos_email_cos.EmailCosError, match="Forbidden nested"):
            with orig_local_lock(lock_b):
                pass


# ---------------------------------------------------------------------------
# 3. CTL-04: Fail-closed quarantine check on corrupt/symlink/unreadable cards
# ---------------------------------------------------------------------------


def test_ctl04_check_card_quarantined_fails_closed_on_corrupt_or_symlink_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "ctl04_quarantine")
    ep_dir = _create_epic(repo, "EPIC_001_Q", cards=("S1-01", "S1-02"))

    # Valid non-quarantined card returns False
    assert eos_control_loops._check_card_quarantined_on_disk(repo, "S1-01") is False

    # Corrupt card YAML frontmatter must fail CLOSED (True)
    (ep_dir / "_eos" / "work" / "S1-01.md").write_text(
        "---\nid: S1-01\ntitle: [unterminated\n---\n", encoding="utf-8"
    )
    assert eos_control_loops._check_card_quarantined_on_disk(repo, "S1-01") is True

    # Corrupt EPIC.md YAML frontmatter must fail CLOSED (True) for S1-02
    (ep_dir / "_eos" / "EPIC.md").write_text(
        "---\nid: EPIC_001_Q\nkind: [broken\n---\n", encoding="utf-8"
    )
    assert eos_control_loops._check_card_quarantined_on_disk(repo, "S1-02") is True

    # Path-traversal card_id fails closed (True)
    assert eos_control_loops._check_card_quarantined_on_disk(repo, "../S1-02") is True

    # Symlinked card fails closed (True)
    sym_card = ep_dir / "_eos" / "work" / "S1-SYM.md"
    sym_card.symlink_to(ep_dir / "_eos" / "work" / "S1-02.md")
    assert eos_control_loops._check_card_quarantined_on_disk(repo, "S1-SYM") is True

    # route_control_event also holds quarantine on parse exception
    def _boom_parse(_p: Path) -> Any:
        raise OSError("EACCES")

    monkeypatch.setattr(eos_control_loops.epic_mod, "parse_card", _boom_parse)
    routed = eos_control_loops.route_control_event(
        repo,
        event_kind="card_ready_unclaimed",
        actor="cos",
        target_epic="EPIC_001_Q",
        card_id="S1-02",
    )
    assert routed["decision"] == "hold_quarantine_for_triage"


# ---------------------------------------------------------------------------
# 4. CTL-05: File-locked RMW + fail-loudly on corrupt skill_waivers.json
# ---------------------------------------------------------------------------


def test_ctl05_skill_waivers_locked_concurrent_rmw_and_corrupt_fail_loudly(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "ctl05_waivers")
    _create_epic(repo, "EPIC_001_SK", cards=("S1-01",))

    def _adj(tag: str) -> dict[str, Any]:
        sha = (tag * 64)[:64]
        return {
            "verdict": "escalate_to_human",
            "sha256": sha,
            "name": f"skill-{tag}",
            "path": f".agents/skills/skill-{tag}/SKILL.md",
            "conflicting_clauses": ["requires approval"],
            "escalation": {"target": "human"},
        }

    # Concurrent request_skill_waiver for 6 distinct hashes must preserve all 6
    tags = ["a", "b", "c", "d", "e", "f"]
    barrier = threading.Barrier(len(tags))

    def _req(t: str) -> dict[str, Any]:
        barrier.wait(timeout=5)
        return eos_methodologies.request_skill_waiver(repo, _adj(t), actor=f"agent-{t}")

    with ThreadPoolExecutor(max_workers=len(tags)) as pool:
        results = list(pool.map(_req, tags))
    assert all(r["ok"] for r in results)

    loaded = eos_methodologies.load_skill_waivers(repo)
    assert len(loaded["waivers"]) == len(tags)

    # Corrupt JSON must fail loudly and NEVER wipe existing waivers
    waiver_path = repo / eos_methodologies.SKILL_WAIVERS_REL_PATH
    waiver_path.write_text("{corrupt-json", encoding="utf-8")
    with pytest.raises(eos_methodologies.SkillWaiverError, match="Corrupt JSON"):
        eos_methodologies.load_skill_waivers(repo)
    with pytest.raises(eos_methodologies.SkillWaiverError, match="Corrupt JSON"):
        eos_methodologies.request_skill_waiver(repo, _adj("z"), actor="agent-z")
    with pytest.raises(eos_methodologies.SkillWaiverError, match="Corrupt JSON"):
        eos_methodologies.decide_skill_waiver(
            repo,
            sha256=("a" * 64),
            decision="approved",
            actor="human",
            actor_type="human",
        )
    # File was NOT overwritten with {}
    assert waiver_path.read_text(encoding="utf-8") == "{corrupt-json"

    # Empty file & symlink also fail loudly
    waiver_path.write_text("", encoding="utf-8")
    with pytest.raises(eos_methodologies.SkillWaiverError, match="Corrupt empty"):
        eos_methodologies.load_skill_waivers(repo)

    waiver_path.unlink()
    outside = tmp_path / "outside.json"
    outside.write_text('{"schema_version": 1, "waivers": {}}', encoding="utf-8")
    waiver_path.symlink_to(outside)
    with pytest.raises(eos_methodologies.SkillWaiverError, match="symlink"):
        eos_methodologies.load_skill_waivers(repo)


# ---------------------------------------------------------------------------
# 5. CTL-06: Causal Rollback Saga Step 3 branch failure + Step 4 symlink guard
# ---------------------------------------------------------------------------


def test_ctl06_rollback_saga_step3_branch_failure_and_step4_symlink_guard(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "ctl06_saga")
    ep_dir = _create_epic(repo, "EPIC_001_RB", cards=("S1-01",))
    ep = epic_mod.load_epic(ep_dir)

    # Claim S1-01 (stamps pre-claim ref) then merge a commit mentioning S1-01
    # so S1-01 classifies as REVERSIBLE_WITH_REVERT_COMMIT.
    epic_mod.claim_card(ep, "S1-01", agent="worker-1")
    (repo / "feature.py").write_text("VAL = 42\n", encoding="utf-8")
    _git(repo, "add", "feature.py")
    _git(repo, "commit", "-q", "-m", "S1-01: implement feature")
    epic_mod.release_card(ep, "S1-01", status="done", agent="worker-1")

    eos_mandates.register_decision(
        repo,
        "DEC-CTL06",
        title="Rollout feature",
        owner_agent="human",
        actor_type="human",
        blocked_cards=["S1-01"],
        epic="EPIC_001_RB",
    )
    eos_mandates.resolve_decision(
        repo,
        "DEC-CTL06",
        resolution="Approved",
        actor="human",
        actor_type="human",
    )

    # Create conflicting branch `eos/rollback` so `git branch -f eos/rollback/DEC-CTL06` fails
    _git(repo, "branch", "eos/rollback")
    preview = epic_mod.execute_decision_rollback(repo, "DEC-CTL06", dry_run=True)
    with pytest.raises(epic_mod.EosError, match="Failed to create compensating revert branch"):
        epic_mod.execute_decision_rollback(
            repo,
            "DEC-CTL06",
            confirm_sha=preview["preview_sha256"],
            reason="Test branch failure",
        )

    saga_files = sorted((repo / ".eos-local" / "rollback_sagas").glob("RB-*.json"))
    assert len(saga_files) == 1
    saga = json.loads(saga_files[0].read_text(encoding="utf-8"))
    assert saga["status"] == "failed"
    assert 3 not in saga["completed_steps"]
    assert saga["compensating_revert_branches"] == []
    assert saga["compensating_revert_cards"] == []

    # Fix conflicting branch -> resume=True completes Step 3 cleanly
    _git(repo, "branch", "-D", "eos/rollback")
    resumed = epic_mod.execute_decision_rollback(
        repo,
        "DEC-CTL06",
        resume=True,
        saga_id=saga.get("saga_id") or saga.get("id"),
    )
    assert resumed["saga_status"] == "COMPLETE"
    assert 3 in resumed["completed_steps"]
    assert "eos/rollback/DEC-CTL06" in resumed["compensating_revert_branches"]

    # Step 4 narrow_rule=True must refuse symlinked eos/mandates.yaml
    repo2 = _init_repo(tmp_path, "ctl06_sym")
    _create_epic(repo2, "EPIC_001_SYM", cards=("S1-01",))
    eos_mandates.register_decision(
        repo2,
        "DEC-SYM06",
        title="Narrow rule symlink test",
        owner_agent="human",
        actor_type="human",
        blocked_cards=["S1-01"],
        epic="EPIC_001_SYM",
    )
    eos_mandates.resolve_decision(
        repo2,
        "DEC-SYM06",
        resolution="Approved",
        actor="human",
        actor_type="human",
    )
    outside_yaml = tmp_path / "evil_mandates.yaml"
    outside_yaml.write_text("schema_version: 1\nrules: []\n", encoding="utf-8")
    (repo2 / "eos" / "mandates.yaml").symlink_to(outside_yaml)
    prev2 = epic_mod.execute_decision_rollback(repo2, "DEC-SYM06", dry_run=True)
    with pytest.raises(epic_mod.EosError, match="symlink"):
        epic_mod.execute_decision_rollback(
            repo2,
            "DEC-SYM06",
            confirm_sha=prev2["preview_sha256"],
            narrow_rule=True,
        )


# ---------------------------------------------------------------------------
# 6. CTL-07: Unified resume-human atomic mutation & zero duplicate episodes
# ---------------------------------------------------------------------------


def test_ctl07_resume_human_idempotent_on_split_crash_and_rolls_back_on_commit_fail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "ctl07_hw")
    ep_dir = _create_epic(repo, "EPIC_001_HW", cards=("S1-01", "S1-02"))
    ep = epic_mod.load_epic(ep_dir)

    # 1. Enter human wait on S1-01
    epic_mod.wait_human_card(ep, "S1-01", awaiting_kind="permission", reason="Approve deploy")

    # Simulate split-crash: human_wait_state.json already marked resumed, while card.md still has human_wait_paused: true
    pre_card = epic_mod.parse_card(ep.work / "S1-01.md")
    first = eos_human_wait.resume_human_wait(
        repo,
        ep.name,
        "S1-01",
        actor="human",
        note="First resume",
        now_ts=time.time() + 120.0,
        card_meta=pre_card.meta,
    )
    assert first["episode_count"] == 1
    first_paused = first["paused_wall_seconds"]

    # Retry via resume_human_wait with stale card_meta must NOT create episode 2 or double-count paused time
    second = eos_human_wait.resume_human_wait(
        repo,
        ep.name,
        "S1-01",
        actor="human",
        note="Retry resume",
        now_ts=time.time() + 240.0,
        card_meta=pre_card.meta,
    )
    assert second["already_resumed"] is True
    assert second["episode_count"] == 1
    assert second["paused_wall_seconds"] == pytest.approx(first_paused)

    # Full resume_human_card finishes updating card frontmatter without adding an extra episode
    unified = epic_mod.resume_human_card(ep, "S1-01", actor="human", note="Finish card sync")
    assert unified["episode_count"] == 1
    assert unified["paused_wall_seconds"] == pytest.approx(first_paused)
    card_after = epic_mod.parse_card(ep.work / "S1-01.md")
    assert card_after.status == "todo"
    assert card_after.meta.get("human_wait_paused") is False

    # 2. If committing human_wait_state.json fails after card update, card frontmatter rolls back
    epic_mod.wait_human_card(ep, "S1-02", awaiting_kind="manual_action", reason="Check DNS")
    orig_resume_hw = eos_human_wait.resume_human_wait

    def _fail_commit(*args: Any, **kwargs: Any) -> dict[str, Any]:
        if kwargs.get("commit", True):
            raise OSError("disk full on human_wait_state.json")
        return orig_resume_hw(*args, **kwargs)

    monkeypatch.setattr(eos_human_wait, "resume_human_wait", _fail_commit)
    with pytest.raises(OSError, match="disk full"):
        epic_mod.resume_human_card(ep, "S1-02", actor="human")

    s2 = epic_mod.parse_card(ep.work / "S1-02.md")
    assert s2.status == "blocked"
    assert s2.meta.get("human_wait_paused") is True


# ---------------------------------------------------------------------------
# 7. CTL-08: eos_doctor surfaces errors in DOC-08/09/17/19 (no silent pass)
# ---------------------------------------------------------------------------


def test_ctl08_doctor_surfaces_errors_instead_of_swallowing_in_doc08_09_17_19(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "ctl08_doc")
    _create_epic(repo, "EPIC_001_DOC", cards=("S1-01",))

    # Inject errors into DOC-08, DOC-09, DOC-17, DOC-19 probes
    def _boom_wt(*_args: Any, **_kwargs: Any) -> list[dict[str, Any]]:
        raise subprocess.TimeoutExpired(cmd="git worktree list", timeout=5)

    def _boom_registry(*_args: Any, **_kwargs: Any) -> list[dict[str, Any]]:
        raise json.JSONDecodeError("bad presence", "{", 1)

    import eos_privacy  # noqa: PLC0415

    def _boom_priv(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise RuntimeError("privacy probe crashed")

    orig_run = eos_doctor.subprocess.run

    def _boom_wh_git(cmd: Any, *args: Any, **kwargs: Any) -> Any:
        if isinstance(cmd, (list, tuple)) and cmd[-1:] == ["ls-files"]:
            raise RuntimeError("git ls-files webhook check error")
        return orig_run(cmd, *args, **kwargs)

    monkeypatch.setattr(eos_doctor, "_scan_worktree_hygiene_doc08", _boom_wt)
    monkeypatch.setattr(eos_doctor.eos_board, "list_agent_registry", _boom_registry)
    monkeypatch.setattr(eos_privacy, "check_privacy", _boom_priv)
    monkeypatch.setattr(eos_doctor.subprocess, "run", _boom_wh_git)

    (repo / ".eos-board").mkdir(parents=True, exist_ok=True)
    rep = eos_doctor.run_doctor(repo, include_global=False)
    by_code = {f["code"]: [] for f in rep["findings"]}
    for f in rep["findings"]:
        by_code[f["code"]].append(f)

    assert any("worktree" in f["category"] for f in by_code.get("DOC-08", []))
    assert any("webhook" in f["category"] for f in by_code.get("DOC-09", []))
    assert any("presence_probe_error" in f["category"] for f in by_code.get("DOC-17", []))
    assert any("privacy_probe_error" in f["category"] for f in by_code.get("DOC-19", []))

    # Also verify DOC-07 stale-evidence and DOC-18 claim-PID probe error handlers report their own distinct codes
    import streams as _streams_mod  # noqa: PLC0415

    monkeypatch.setattr(_streams_mod, "scan_repo_stale_evidence", lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("stale probe boom")))

    class _BoomEpicMod:
        @staticmethod
        def _iter_repo_epics_for_board(_root: Path) -> list[Any]:
            raise RuntimeError("claim pid probe boom")

    doc18_err = eos_doctor._scan_dead_in_progress_claim_pids_doc18(repo, epic_mod=_BoomEpicMod())
    assert any(f["code"] == "DOC-18" and f["category"] == "claim_pid_probe_error" for f in doc18_err), doc18_err

    rep_doc07 = eos_doctor.run_doctor(repo, include_global=False, check_epics=True, epic_mod=epic_mod)
    assert any(
        f["code"] == "DOC-07" and f["category"] == "stale_evidence_probe_error"
        for f in rep_doc07["findings"]
    ), rep_doc07["findings"]


# ---------------------------------------------------------------------------
# 8. CTL-09: eos_reflex runs cyclic deadlock guard BEFORE persisting counters
# ---------------------------------------------------------------------------


def test_ctl09_reflex_cyclic_deadlock_halt_does_not_inflate_persisted_counters(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "ctl09_reflex")
    _create_epic(repo, "EPIC_001_RX", cards=("S1-01", "S1-02"))

    # Seed cyclic autopilot -> fail -> rewind history on disk for S1-01 in autopilot_journal.json
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    base_ts = 1_765_324_700.0
    journal_entries = {
        "J-1": {
            "card_id": "S1-01",
            "epic_id": "EPIC_001_RX",
            "phase": "FAILED",
            "created_at": base_ts + 10.0,
            "updated_at": base_ts + 20.0,
        },
        "J-2": {
            "card_id": "S1-01",
            "epic_id": "EPIC_001_RX",
            "phase": "FAILED",
            "created_at": base_ts + 30.0,
            "updated_at": base_ts + 40.0,
        },
        "J-3": {
            "card_id": "S1-01",
            "epic_id": "EPIC_001_RX",
            "phase": "ROLLED_BACK",
            "created_at": base_ts + 50.0,
            "updated_at": base_ts + 60.0,
        },
    }
    (local_dir / "autopilot_journal.json").write_text(
        json.dumps({"version": 1, "entries": journal_entries}),
        encoding="utf-8",
    )

    events = [
        {
            "event_id": "ev-cyc-1",
            "event_type": "verify_failed",
            "epic_id": "EPIC_001_RX",
            "card_id": "S1-01",
            "target_key": "EPIC_001_RX/S1-01",
            "chain_id": "chain-cyc",
        },
        {
            "event_id": "ev-ok-1",
            "event_type": "verify_failed",
            "epic_id": "EPIC_001_RX",
            "card_id": "S1-02",
            "target_key": "EPIC_001_RX/S1-02",
            "chain_id": "chain-ok",
        },
    ]
    res = eos_reflex.reflex_tick(repo, events=events, now_utc=1_765_324_800.0)
    assert len(res["cyclic_deadlocks_detected"]) == 1
    assert res["summary"]["cyclic_deadlock_count"] == 1
    assert [w["card_id"] for w in res["wake_recommendations"]] == ["S1-02"]
    assert any(
        s.get("card_id") == "S1-01" and s.get("gate_reason") == "halt_cyclic_deadlock"
        for s in res["suppressed_events"]
    )

    # Verify persisted state did NOT inflate counters/hops/cooldowns for halted S1-01
    st = eos_reflex.get_reflex_status(repo)
    assert "chain-cyc" not in st["hop_counts"]
    assert "card:EPIC_001_RX/S1-01" not in (json.loads((local_dir / "reflex_state.json").read_text())["card_hops"])
    assert st["hop_counts"].get("chain-ok") == 1
    assert st["counters"]["total_allowed_wakes"] == 1
    assert st["counters"]["total_suppressed"] >= 1


# ---------------------------------------------------------------------------
# 9. S1-04 Prioritized Test Backfill: Autopilot, Worktree, Backlog, Doctor
# ---------------------------------------------------------------------------


def test_backfill_autopilot_kernel_secret_scrub_spi_env_and_paths(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "bf_autopilot")
    fake_oai = "sk-" + "1234567890abcdefghijklmnop"
    fake_gh = "ghp_" + "A" * 30
    fake_home_path = "/Users/alice/secret/project/file.py"

    scrubbed = eos_autopilot_kernel.scrub_secrets(
        f"Bearer {fake_oai} token={fake_gh} path={fake_home_path}"
    )
    assert fake_oai not in scrubbed
    assert fake_gh not in scrubbed
    assert "/Users/alice/" not in scrubbed

    raw_obj = {"nested": [fake_oai, {"path": fake_home_path}]}
    scrubbed_obj = eos_autopilot_kernel.scrub_obj_secrets(raw_obj)
    assert fake_oai not in json.dumps(scrubbed_obj)
    assert raw_obj["nested"][0] == fake_oai  # input not mutated

    assert eos_autopilot_kernel.path_touches_protected_or_holdout(
        "tests/holdout/secret_test.py",
        protected_paths=["eos/mandates.yaml"],
        holdout_paths=["tests/holdout/**"],
    ) is True
    assert eos_autopilot_kernel.path_touches_protected_or_holdout(
        "./eos/../eos/mandates.yaml",
        protected_paths=["eos/mandates.yaml"],
        holdout_paths=[],
    ) is True
    assert eos_autopilot_kernel.path_touches_protected_or_holdout(
        "framework/normal.py",
        protected_paths=["eos/mandates.yaml"],
        holdout_paths=["tests/holdout/**"],
    ) is False

    # SPI plugin env strips credentials even when explicitly listed in allow_env
    env = eos_autopilot_kernel.build_spi_plugin_env(
        allow_env=("OPENAI_API_KEY", "CUSTOM_TOKEN", "SAFE_VAR"),
        base_env={
            "OPENAI_API_KEY": fake_oai,
            "GITHUB_TOKEN": fake_gh,
            "CUSTOM_TOKEN": "secret-tok",
            "SAFE_VAR": "ok-value",
        },
        repo_root=repo,
    )
    assert "OPENAI_API_KEY" not in env
    assert "GITHUB_TOKEN" not in env
    assert "CUSTOM_TOKEN" not in env
    assert env["SAFE_VAR"] == "ok-value"
    assert env["EOS_REPO_ROOT"] == str(repo.resolve())

    assert eos_autopilot_kernel.autopilot_dispatch_lock_path(repo).name == "autopilot_dispatch.lock"
    assert eos_autopilot_kernel.budget_reservations_path(repo).name == "budget_reservations.json"


def test_backfill_worktree_lineage_corrupt_symlink_and_concurrency(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "bf_wt")
    assert eos_worktree.resolve_default_target_branch(repo) == "main"
    assert eos_worktree.resolve_default_target_branch(repo, preferred="nonexistent-branch") is None

    # Detached HEAD still resolves fallback cleanly
    head_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _git(repo, "checkout", "--detach", "-q", head_sha)
    assert eos_worktree.resolve_default_target_branch(repo) in ("main", "HEAD")
    _git(repo, "checkout", "-q", "main")

    # Concurrent lineage writes preserve all records under worktree_lineage_lock
    wt_dirs = []
    for i in range(4):
        d = repo / f".wt-{i}"
        d.mkdir(parents=True, exist_ok=True)
        wt_dirs.append(d)

    barrier = threading.Barrier(len(wt_dirs))

    def _rec(idx: int) -> None:
        barrier.wait(timeout=5)
        eos_worktree.record_worktree_lineage(
            repo,
            wt_dirs[idx],
            base_commit=head_sha,
            parent_branch="main",
            card_uid=f"EPIC_001_WT/S1-0{idx+1}",
        )

    with ThreadPoolExecutor(max_workers=len(wt_dirs)) as pool:
        list(pool.map(_rec, range(len(wt_dirs))))

    lineage = eos_worktree.load_worktree_lineage(repo)
    assert len(lineage["worktrees"]) == 4

    # Corrupt worktree_lineage.json raises WorktreeError (fail closed)
    lin_path = eos_worktree.worktree_lineage_path(repo)
    lin_path.write_text("{bad-json", encoding="utf-8")
    with pytest.raises(eos_worktree.WorktreeError, match="Invalid JSON"):
        eos_worktree.load_worktree_lineage(repo)


def test_backfill_backlog_promotion_links_and_doctor_corrupt_stores(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "bf_backlog")
    ep_a_dir = _create_epic(repo, "EPIC_001_SRC", cards=("S1-01",))
    ep_b_dir = _create_epic(repo, "EPIC_002_DST", cards=("S1-01",))

    # Inject dangling promoted_from pointing to nonexistent card
    dst_card = ep_b_dir / "_eos" / "work" / "S1-01.md"
    txt = dst_card.read_text(encoding="utf-8")
    dst_card.write_text(txt.replace("id: S1-01\n", "id: S1-01\npromoted_from: EPIC_001_SRC/S1-99\n"), encoding="utf-8")

    ep_b = epic_mod.load_epic(ep_b_dir)
    cards_b, _ = epic_mod.load_cards(ep_b)
    errs, warns = eos_backlog.validate_epic_promotion_links(ep_b, cards_b, repo_root=repo, epic_mod=epic_mod)
    assert errs or warns

    # Corrupt local governance/ledger stores surface actionable Doctor findings
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    (local_dir / "skill_waivers.json").write_text("{corrupt", encoding="utf-8")
    (local_dir / "reflex_state.json").write_text("{corrupt", encoding="utf-8")
    rep = eos_doctor.run_doctor(repo, include_global=False)
    codes = {f["code"] for f in rep["findings"]}
    assert "DOC-19" in codes
    assert "DOC-17" in codes
