"""Regression tests for EOS v1.0.11 anti-fake-done hardening:
1. Block silent `done -> done` hash laundering (preserve pinned hashes; explicit `--rehash-evidence` & auditable rehash).
2. Lock `--skip-skeptic` against silent bypass (fail-closed when Master/Parent-locked; loud Comments+stderr audit on repo opt-in).
3. Local command-receipt runner (`epic.py verify`) & `skeptic.require_evidence_files` enforcement.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_config  # noqa: E402
import eos_orchestrator  # noqa: E402
import epic  # noqa: E402


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _run_epic_cli(
    repo: Path,
    *args: str,
    env_extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    # Isolate from workstation ~/.eos/master_policy.yaml unless explicitly passed
    env.setdefault("EOS_GLOBAL_HOME", str(repo / ".isolated_eos_home"))
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), *args],
        cwd=str(repo),
        env=env,
        capture_output=True,
        check=False,
    )


def _setup_repo(tmp_path: Path, config_extra: str = "") -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    eos_dir = repo / "eos"
    eos_dir.mkdir(exist_ok=True)
    cfg_text = (
        "repo_id: test-v1011\n"
        "approval_authority: Test Owner\n"
        "tool_path: eos/epic.py\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epics_dir\n"
        "    path: specs\n"
        "    category: epics\n"
        + config_extra
    )
    (eos_dir / "eos_repo_config.yaml").write_text(cfg_text, encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic.init_epic(ep_dir, "EPIC_001_TST", "Test Epic v1011", light=False, scope="Test v1.0.11 features.")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    return repo, ep_dir


def _make_clean_card(
    ep: epic.Epic,
    card_id: str,
    *,
    evidence: list[str] | None = None,
    status: str = "todo",
    acceptance: str = "- [x] All unit tests pass.",
    remaining: str = "none",
    key_facts: str = "Verified with pytest (exit 0).",
) -> Path:
    path = epic.new_card(
        ep,
        card_id,
        f"Task {card_id}",
        "S1",
        evidence=evidence or [],
        status=status,
        scope="Implement and verify test target.",
        acceptance=acceptance,
        key_facts=key_facts,
    )
    txt = path.read_text(encoding="utf-8").replace("<What is left; 'none' when done.>", remaining)
    path.write_text(txt, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# 1. Anti-laundering: done -> done preserves pinned hashes unless --rehash-evidence
# ---------------------------------------------------------------------------

def test_done_to_done_blocks_silent_hash_laundering_and_requires_explicit_rehash(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)

    ev_file = ep_dir / "evidence" / "proof.txt"
    ev_file.parent.mkdir(parents=True, exist_ok=True)
    ev_file.write_text("original verified output\n", encoding="utf-8")

    _make_clean_card(ep, "S1-01", evidence=["evidence/proof.txt"])
    epic.claim_card(ep, "S1-01", agent="worker-a")
    epic.release_card(ep, "S1-01", status="done", agent="worker-a", note="Completed with proof")

    orig_card = epic.parse_card(ep.work / "S1-01.md")
    orig_hash = orig_card.evidence_hashes["evidence/proof.txt"]
    assert orig_hash.startswith("sha256:")
    assert orig_card.opt("completed_by") == "worker-a"

    # Tamper with evidence file after done
    ev_file.write_text("silently altered evidence\n", encoding="utf-8")

    # Attempt to launder hash by re-running `epic.py status S1-01 done` without --rehash-evidence
    res_launder = _run_epic_cli(
        repo,
        "status",
        "S1-01",
        "done",
        "--epic",
        str(ep_dir),
        "--note",
        "re-checking my own summary",
    )
    assert res_launder.returncode == 0, res_launder.stderr.decode()

    after_launder = epic.parse_card(ep.work / "S1-01.md")
    # Hash MUST remain pinned to the original digest — NOT overwritten!
    assert after_launder.evidence_hashes["evidence/proof.txt"] == orig_hash
    assert after_launder.opt("completed_by") == "worker-a"

    # stale --strict MUST still fail!
    res_stale = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_stale.returncode == 1, "done -> done must never launder tampered evidence hashes"

    # Explicit --rehash-evidence DOES refresh the hash AND writes an audible History entry
    res_rehash = _run_epic_cli(
        repo,
        "status",
        "S1-01",
        "done",
        "--epic",
        str(ep_dir),
        "--rehash-evidence",
        "--note",
        "approved updated evidence",
    )
    assert res_rehash.returncode == 0, res_rehash.stderr.decode()

    after_rehash = epic.parse_card(ep.work / "S1-01.md")
    assert after_rehash.evidence_hashes["evidence/proof.txt"] != orig_hash
    raw_md = (ep.work / "S1-01.md").read_text(encoding="utf-8")
    assert "[EVIDENCE REHASHED: evidence/proof.txt]" in raw_md

    res_fresh = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_fresh.returncode == 0, res_fresh.stdout.decode() + res_fresh.stderr.decode()


def test_stale_backfill_rehash_logs_audible_history_entry(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)

    ev_file = ep_dir / "evidence" / "proof.txt"
    ev_file.parent.mkdir(parents=True, exist_ok=True)
    ev_file.write_text("v1\n", encoding="utf-8")

    _make_clean_card(ep, "S1-01", evidence=["evidence/proof.txt"])
    epic.set_status(ep, "S1-01", "done", note="done v1")
    ev_file.write_text("v2\n", encoding="utf-8")

    res = _run_epic_cli(repo, "stale", "--repo", str(repo), "--backfill", "--rehash")
    assert res.returncode == 0, res.stderr.decode()
    raw_md = (ep.work / "S1-01.md").read_text(encoding="utf-8")
    assert "[EVIDENCE REHASHED via stale --backfill --rehash: evidence/proof.txt]" in raw_md


# ---------------------------------------------------------------------------
# 2. --skip-skeptic lock (Master/Parent fail-closed; repo opt-in audited)
# ---------------------------------------------------------------------------

def test_skip_skeptic_on_repo_opt_in_is_audited_not_silent(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        config_extra="skeptic:\n  auto_on_done: true\n  require_evidence_files: true\n",
    )
    ep = epic.load_epic(ep_dir)
    # Card intentionally lacks evidence files — would fail skeptic without --skip-skeptic
    _make_clean_card(ep, "S1-01", evidence=[])

    # Even with an unrelated master_policy.yaml (that does NOT lock auto_on_done), repo opt-in allows audited escape
    mp_path = tmp_path / "unrelated_master_policy.yaml"
    mp_path.write_text("schema_version: 1\nroot_human_handle: TestOwner\n", encoding="utf-8")

    res = _run_epic_cli(
        repo,
        "status",
        "S1-01",
        "done",
        "--epic",
        str(ep_dir),
        "--skip-skeptic",
        "--note",
        "emergency bypass",
        env_extra={eos_config.MASTER_POLICY_ENV_VAR: str(mp_path)},
    )
    assert res.returncode == 0, res.stderr.decode()
    assert "WARN: Skeptic QA bypassed on S1-01 via --skip-skeptic" in res.stderr.decode()
    raw_md = (ep.work / "S1-01.md").read_text(encoding="utf-8")
    assert "[SKEPTIC QA SKIPPED]" in raw_md
    assert epic.parse_card(ep.work / "S1-01.md").status == "done"


def test_skip_skeptic_refused_and_reopened_when_master_policy_locks_auto_on_done(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)
    _make_clean_card(ep, "S1-01", evidence=[])

    mp_path = tmp_path / "locked_master_policy.yaml"
    mp_path.write_text(
        "schema_version: 1\n"
        "skeptic:\n"
        "  auto_on_done: true\n"
        "  require_evidence_files: true\n",
        encoding="utf-8",
    )

    res = _run_epic_cli(
        repo,
        "status",
        "S1-01",
        "done",
        "--epic",
        str(ep_dir),
        "--skip-skeptic",
        "--note",
        "attempting silent bypass",
        env_extra={eos_config.MASTER_POLICY_ENV_VAR: str(mp_path)},
    )
    assert res.returncode != 0
    err_txt = res.stderr.decode() + res.stdout.decode()
    assert "skip_skeptic_denied" in err_txt or "locked by Master/Parent Policy" in err_txt
    # Card MUST be reopened to todo fail-closed!
    card = epic.parse_card(ep.work / "S1-01.md")
    assert card.status == "todo"


def test_master_policy_locks_require_evidence_files_monotonically(tmp_path: Path) -> None:
    repo, _ep_dir = _setup_repo(
        tmp_path,
        config_extra="skeptic:\n  require_evidence_files: false\n",
    )
    mp_path = tmp_path / "master_policy.yaml"
    mp_path.write_text(
        "schema_version: 1\n"
        "skeptic:\n"
        "  auto_on_done: true\n"
        "  require_evidence_files: true\n",
        encoding="utf-8",
    )
    pol = eos_orchestrator.effective_policy(repo, master_policy_path=mp_path)
    assert pol["skeptic"]["require_evidence_files"] is True
    assert "skeptic.require_evidence_files" in pol["upstream_locked_true"]
    assert any(c["field"] == "skeptic.require_evidence_files" for c in pol["clamped_overrides"])


# ---------------------------------------------------------------------------
# 3. Real command-receipt runner (`epic.py verify`) & `require_evidence_files`
# ---------------------------------------------------------------------------

def test_verify_passing_command_creates_hashed_receipt_and_satisfies_require_evidence_files(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        config_extra="skeptic:\n  auto_on_done: true\n  require_evidence_files: true\n",
    )
    ep = epic.load_epic(ep_dir)
    _make_clean_card(ep, "S1-01", evidence=[], key_facts="Verified with pytest (exit 0).")

    # Prose-only summary MUST be rejected when require_evidence_files is true
    res_prose = _run_epic_cli(
        repo,
        "status",
        "S1-01",
        "done",
        "--epic",
        str(ep_dir),
        "--note",
        "I checked my own summary",
    )
    assert res_prose.returncode != 0
    assert "missing_evidence_files" in (res_prose.stderr.decode() + res_prose.stdout.decode())
    assert epic.parse_card(ep.work / "S1-01.md").status == "todo"

    # Run real verification command via `epic.py verify`
    res_ver = _run_epic_cli(
        repo,
        "verify",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--agent",
        "worker-a",
        "--json",
        "--",
        sys.executable,
        "-c",
        "print('42 passed in 0.12s')",
    )
    assert res_ver.returncode == 0, res_ver.stderr.decode()
    payload = json.loads(res_ver.stdout.decode())
    assert payload["ok"] is True
    assert payload["status"] == "PASS"
    assert payload["exit_code"] == 0
    assert payload["sha256"].startswith("sha256:")
    assert payload["receipt_path"].endswith("evidence/verify-S1-01.log")

    receipt_file = ep_dir / "evidence" / "verify-S1-01.log"
    assert receipt_file.is_file()
    receipt_txt = receipt_file.read_text(encoding="utf-8")
    assert receipt_txt.startswith("EOS Verification Receipt")
    assert "Status: PASS" in receipt_txt
    assert "Exit Code: 0" in receipt_txt
    assert "42 passed in 0.12s" in receipt_txt

    card_pre = epic.parse_card(ep.work / "S1-01.md")
    assert payload["receipt_path"] in card_pre.lst("evidence")

    # Now marking done MUST succeed and pin the receipt's SHA-256!
    res_done = _run_epic_cli(
        repo,
        "status",
        "S1-01",
        "done",
        "--epic",
        str(ep_dir),
        "--agent",
        "worker-a",
        "--note",
        "Verified via epic.py verify",
    )
    assert res_done.returncode == 0, res_done.stderr.decode()
    card_done = epic.parse_card(ep.work / "S1-01.md")
    assert card_done.status == "done"
    assert payload["receipt_path"] in card_done.evidence_hashes
    assert card_done.evidence_hashes[payload["receipt_path"]] == payload["sha256"]

    # Tampering with the receipt after done triggers stale --strict exit 1
    receipt_file.write_text(receipt_txt + "\n# tampered\n", encoding="utf-8")
    res_stale = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_stale.returncode == 1


def test_verify_failing_command_exits_nonzero_and_skeptic_rejects_failed_receipt(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        config_extra="skeptic:\n  auto_on_done: true\n  require_evidence_files: true\n",
    )
    ep = epic.load_epic(ep_dir)
    _make_clean_card(ep, "S1-01", evidence=[])

    # Run a failing command with custom receipt filename
    res_ver = _run_epic_cli(
        repo,
        "verify",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--out",
        "custom-test-run.log",
        "--",
        sys.executable,
        "-c",
        "import sys; print('1 failed'); sys.exit(3)",
    )
    assert res_ver.returncode == 3
    receipt_file = ep_dir / "evidence" / "custom-test-run.log"
    assert receipt_file.is_file()
    txt = receipt_file.read_text(encoding="utf-8")
    assert "Status: FAIL" in txt
    assert "Exit Code: 3" in txt

    # Attempting to mark done with a failing verification receipt MUST fail Skeptic QA!
    res_done = _run_epic_cli(
        repo,
        "status",
        "S1-01",
        "done",
        "--epic",
        str(ep_dir),
        "--note",
        "pretending it passed",
    )
    assert res_done.returncode != 0
    err_txt = res_done.stderr.decode() + res_done.stdout.decode()
    assert "failed_verification_receipt" in err_txt
    assert epic.parse_card(ep.work / "S1-01.md").status == "todo"


def test_done_to_done_preserves_hash_even_when_evidence_file_is_deleted(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)

    ev_file = ep_dir / "evidence" / "deleted_later.txt"
    ev_file.parent.mkdir(parents=True, exist_ok=True)
    ev_file.write_text("verified proof\n", encoding="utf-8")

    _make_clean_card(ep, "S1-01", evidence=["evidence/deleted_later.txt"])
    epic.set_status(ep, "S1-01", "done", note="initially done")
    orig_hash = epic.parse_card(ep.work / "S1-01.md").evidence_hashes["evidence/deleted_later.txt"]

    # Delete the evidence file and re-run `status S1-01 done` without --rehash-evidence
    ev_file.unlink()
    res = _run_epic_cli(repo, "status", "S1-01", "done", "--epic", str(ep_dir), "--note", "re-done")
    assert res.returncode == 0, res.stderr.decode()

    card = epic.parse_card(ep.work / "S1-01.md")
    assert card.evidence_hashes["evidence/deleted_later.txt"] == orig_hash
    res_stale = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_stale.returncode == 1

