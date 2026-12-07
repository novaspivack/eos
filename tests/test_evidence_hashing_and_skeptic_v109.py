"""Regression tests for EOS v1.0.9: card evidence SHA-256 hashing, legacy backfill, solo Skeptic QA,
independent-agent enforcement, and external input snapshots."""

from __future__ import annotations

import json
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
import streams  # noqa: E402


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _run_epic_cli(repo: Path, *args: str, stdin_bytes: bytes | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), *args],
        cwd=str(repo),
        input=stdin_bytes,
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
        "repo_id: test-v109\n"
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
    epic.init_epic(ep_dir, "EPIC_001_TST", "Test Epic v109", light=False, scope="Test v1.0.9 features.")
    return repo, ep_dir


def _make_clean_card(
    ep: epic.Epic,
    card_id: str,
    *,
    evidence: list[str] | None = None,
    status: str = "todo",
    acceptance: str = "- [x] All unit tests pass.",
    remaining: str = "none",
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
        key_facts="Verified with pytest (exit 0).",
    )
    txt = path.read_text(encoding="utf-8").replace("<What is left; 'none' when done.>", remaining)
    path.write_text(txt, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# 1. Card evidence SHA-256 hashing on done + stale --strict edit/delete/unchanged
# ---------------------------------------------------------------------------

def test_stale_strict_detects_edited_and_deleted_evidence_files(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)

    ev_file = ep_dir / "evidence" / "log.txt"
    ev_file.parent.mkdir(parents=True, exist_ok=True)
    ev_file.write_text("pytest passed: 10/10\n", encoding="utf-8")

    _make_clean_card(ep, "S1-01", evidence=["evidence/log.txt"])
    epic.claim_card(ep, "S1-01", agent="worker-a")
    epic.release_card(ep, "S1-01", status="done", agent="worker-a", note="Verified pytest passed")

    card = epic.parse_card(ep.work / "S1-01.md")
    assert "evidence/log.txt" in card.evidence_hashes
    assert card.evidence_hashes["evidence/log.txt"].startswith("sha256:")
    assert card.opt("completed_by") == "worker-a"

    # Unchanged -> exit 0
    res_ok = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_ok.returncode == 0, res_ok.stdout.decode() + res_ok.stderr.decode()

    # Edited -> exit 1 with hash mismatch!
    ev_file.write_text("pytest passed: 10/10 (TAMPERED)\n", encoding="utf-8")
    res_edit = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_edit.returncode == 1
    out_edit = res_edit.stdout.decode()
    assert "hash mismatch" in out_edit
    assert "evidence/log.txt" in out_edit

    # Restored -> exit 0 again
    ev_file.write_text("pytest passed: 10/10\n", encoding="utf-8")
    res_restored = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_restored.returncode == 0

    # Deleted -> exit 1 with missing evidence path
    ev_file.unlink()
    res_del = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_del.returncode == 1
    assert "missing evidence path: evidence/log.txt" in res_del.stdout.decode()


def test_evidence_directory_hash_and_new_card_done_and_reopen(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)

    ev_dir = ep_dir / "evidence" / "bundle"
    ev_dir.mkdir(parents=True, exist_ok=True)
    (ev_dir / "a.txt").write_text("alpha\n", encoding="utf-8")

    # Card created directly with status=done hashes immediately
    _make_clean_card(ep, "S1-02", evidence=["evidence/bundle"], status="done")
    card = epic.parse_card(ep.work / "S1-02.md")
    assert "evidence/bundle" in card.evidence_hashes
    assert streams.scan_repo_stale_evidence(repo, config_path=repo / "eos" / "eos_repo_config.yaml", epic_mod=epic) == []

    # Mutating a file inside the evidence directory flags stale
    (ev_dir / "b.txt").write_text("beta\n", encoding="utf-8")
    stale_rows = streams.scan_repo_stale_evidence(repo, config_path=repo / "eos" / "eos_repo_config.yaml", epic_mod=epic)
    assert len(stale_rows) == 1
    assert "hash mismatch" in stale_rows[0]["reasons"][0]

    # Reopening clears evidence_hashes; re-completing pins the new directory hash
    epic.set_status(ep, "S1-02", "todo", note="Reopen after bundle update")
    reopened = epic.parse_card(ep.work / "S1-02.md")
    assert reopened.evidence_hashes == {}
    epic.set_status(ep, "S1-02", "done", note="Re-verified updated bundle")
    assert streams.scan_repo_stale_evidence(repo, config_path=repo / "eos" / "eos_repo_config.yaml", epic_mod=epic) == []


def test_legacy_unhashed_done_card_warns_and_backfill_pins_hashes(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)

    ev_file = ep_dir / "evidence" / "legacy.txt"
    ev_file.parent.mkdir(parents=True, exist_ok=True)
    ev_file.write_text("legacy proof\n", encoding="utf-8")

    # Simulate a legacy v1.0.8 done card with evidence: but NO evidence_hashes:
    cpath = _make_clean_card(ep, "S1-03", evidence=["evidence/legacy.txt"], status="todo")
    raw = cpath.read_text(encoding="utf-8").replace("status: todo", "status: done")
    cpath.write_text(raw, encoding="utf-8")
    assert epic.parse_card(cpath).evidence_hashes == {}

    # Default stale --strict warns on stderr (exit 0) and reports unhashed_warnings in --json
    res_warn = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_warn.returncode == 0
    assert "stale --backfill" in res_warn.stderr.decode()

    res_json = _run_epic_cli(repo, "stale", "--repo", str(repo), "--json")
    payload = json.loads(res_json.stdout.decode())
    assert payload["count"] == 0
    assert payload["unhashed_count"] == 1
    assert payload["unhashed_warnings"][0]["paths"] == ["evidence/legacy.txt"]

    # --require-hashes --strict fails closed on unhashed legacy cards
    res_req = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict", "--require-hashes")
    assert res_req.returncode == 1
    assert "unhashed legacy evidence path" in res_req.stdout.decode()

    # --backfill --dry-run does not modify card
    res_dry = _run_epic_cli(repo, "stale", "--repo", str(repo), "--backfill", "--dry-run")
    assert res_dry.returncode == 0
    assert epic.parse_card(cpath).evidence_hashes == {}

    # --backfill writes hashes cleanly
    res_bf = _run_epic_cli(repo, "stale", "--repo", str(repo), "--backfill")
    assert res_bf.returncode == 0
    assert "evidence/legacy.txt" in epic.parse_card(cpath).evidence_hashes

    # Now editing legacy.txt triggers stale --strict exit 1!
    ev_file.write_text("legacy proof edited\n", encoding="utf-8")
    res_after = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_after.returncode == 1
    assert "hash mismatch" in res_after.stdout.decode()

    # --backfill --rehash refreshes recorded hash cleanly
    res_rehash = _run_epic_cli(repo, "stale", "--repo", str(repo), "--backfill", "--rehash")
    assert res_rehash.returncode == 0
    assert _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict").returncode == 0


def test_doctor_suggests_optional_backfill_without_failing_strict(tmp_path: Path) -> None:
    import eos_doctor

    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)
    ev_file = ep_dir / "evidence" / "legacy_doc.txt"
    ev_file.parent.mkdir(parents=True, exist_ok=True)
    ev_file.write_text("legacy\n", encoding="utf-8")

    cpath = _make_clean_card(ep, "S1-01", evidence=["evidence/legacy_doc.txt"], status="todo")
    cpath.write_text(cpath.read_text(encoding="utf-8").replace("status: todo", "status: done"), encoding="utf-8")

    report = eos_doctor.run_doctor(repo, include_global=False)
    doc07 = [f for f in report["findings"] if f.get("code") == "DOC-07"]
    assert len(doc07) == 1
    assert doc07[0]["severity"] == "info"
    assert "stale --backfill" in doc07[0]["recommendation"]
    assert report["counts"]["errors"] == 0

    epic.backfill_evidence_hashes(repo)
    report_after = eos_doctor.run_doctor(repo, include_global=False)
    assert not [f for f in report_after["findings"] if f.get("code") == "DOC-07"]


def test_closed_epic_keeps_local_evidence_hash_locked_while_allowing_shared_repo_evolution(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)

    shared_doc = repo / "README.md"
    shared_doc.write_text("# v1\n", encoding="utf-8")
    local_ev = ep_dir / "evidence" / "proof.txt"
    local_ev.parent.mkdir(parents=True, exist_ok=True)
    local_ev.write_text("immutable proof\n", encoding="utf-8")

    _make_clean_card(ep, "S1-01", evidence=["README.md", "evidence/proof.txt"], status="done")

    # While epic is active, editing shared README.md DOES fail stale --strict
    shared_doc.write_text("# v2\n", encoding="utf-8")
    assert _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict").returncode == 1

    # Once EPIC.md is explicitly closed (status: complete), shared living README.md may evolve cleanly...
    epic_md = ep.eos / "EPIC.md"
    epic_md.write_text(epic_md.read_text(encoding="utf-8").replace("status: active", "status: complete"), encoding="utf-8")
    assert _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict").returncode == 0

    # ...while editing epic-local evidence/proof.txt STILL fails stale --strict!
    local_ev.write_text("tampered proof\n", encoding="utf-8")
    res_local = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_local.returncode == 1
    assert "hash mismatch" in res_local.stdout.decode()


# ---------------------------------------------------------------------------
# 2. Solo Skeptic QA opt-in, auto_on_done, and require_different_agent
# ---------------------------------------------------------------------------

def test_skeptic_solo_default_disabled_and_solo_opt_in(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)
    _make_clean_card(ep, "S1-01", status="done", acceptance="- [ ] Unchecked item")

    # Default solo mode: skeptic_audit is disabled unless opted in or allow_solo=True
    res_default = eos_orchestrator.skeptic_audit(repo)
    assert res_default["enabled"] is False
    assert res_default["audited_count"] == 0

    # Explicit --solo / allow_solo=True runs immediately in solo mode
    res_solo = eos_orchestrator.skeptic_audit(repo, allow_solo=True)
    assert res_solo["enabled"] is True
    assert res_solo["audited_count"] == 1
    assert res_solo["flagged_count"] == 1
    assert any(d["code"] == "unchecked_acceptance_box" for d in res_solo["findings"][0]["defects"])

    cli_solo = _run_epic_cli(repo, "orchestrator", "skeptic", "--repo", str(repo), "--solo", "--json")
    assert cli_solo.returncode == 0
    parsed = json.loads(cli_solo.stdout.decode())
    assert parsed["enabled"] is True and parsed["flagged_count"] == 1


def test_skeptic_auto_on_done_in_solo_mode(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        config_extra=(
            "skeptic:\n"
            "  auto_on_done: true\n"
            "  reopen_on_defect: true\n"
        ),
    )
    ep = epic.load_epic(ep_dir)

    # Corner-cut card with unchecked acceptance item -> rejected & reopened on release --status done
    _make_clean_card(ep, "S1-01", acceptance="- [ ] Forgot to run tests", remaining="- Finish tests")
    epic.claim_card(ep, "S1-01", agent="worker-1")
    with pytest.raises(epic.SkepticQaError) as exc_info:
        epic.release_card(ep, "S1-01", status="done", agent="worker-1", note="Done")
    assert any(d["code"] == "unchecked_acceptance_box" for d in exc_info.value.defects)
    card_after = epic.parse_card(ep.work / "S1-01.md")
    assert card_after.status == "todo"

    # Clean card passes auto_on_done cleanly
    ev = ep_dir / "evidence" / "ok.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")
    _make_clean_card(ep, "S1-02", evidence=["evidence/ok.txt"], acceptance="- [x] Verified", remaining="none")
    epic.claim_card(ep, "S1-02", agent="worker-1")
    epic.release_card(ep, "S1-02", status="done", agent="worker-1", note="Verified with pytest")
    assert epic.parse_card(ep.work / "S1-02.md").status == "done"


def test_skeptic_require_different_agent_and_monotonic_master_lock(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        config_extra=(
            "skeptic:\n"
            "  enabled: true\n"
            "  require_different_agent: true\n"
            "  preferred_model: claude-opus\n"
        ),
    )
    ep = epic.load_epic(ep_dir)
    ev = ep_dir / "evidence" / "out.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")
    _make_clean_card(ep, "S1-01", evidence=["evidence/out.txt"])
    epic.claim_card(ep, "S1-01", agent="codex-worker")
    epic.release_card(ep, "S1-01", status="done", agent="codex-worker", note="Verified pytest")

    # Same agent auditing its own card -> flagged self_audit_not_allowed
    res_same = eos_orchestrator.skeptic_audit(repo, by="codex-worker")
    assert res_same["enabled"] is True
    assert res_same["flagged_count"] == 1
    assert res_same["preferred_model"] == "claude-opus"
    codes = [d["code"] for d in res_same["findings"][0]["defects"]]
    assert "self_audit_not_allowed" in codes
    assert "claude-opus" in res_same["findings"][0]["defects"][0]["message"]

    # Different agent/model auditing the card -> clean!
    res_diff = eos_orchestrator.skeptic_audit(repo, by="claude-skeptic")
    assert res_diff["enabled"] is True
    assert res_diff["flagged_count"] == 0
    assert res_diff["clean"] is True

    # Master policy lock on require_different_agent cannot be weakened by project config
    master = tmp_path / "master_policy.yaml"
    master.write_text("skeptic:\n  require_different_agent: true\n", encoding="utf-8")
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: test-v109\n"
        "approval_authority: Test Owner\n"
        "tool_path: eos/epic.py\n"
        "skeptic:\n"
        "  enabled: true\n"
        "  require_different_agent: false\n",
        encoding="utf-8",
    )
    pol = eos_orchestrator.effective_policy(repo, master_policy_path=master)
    assert pol["skeptic"]["require_different_agent"] is True


# ---------------------------------------------------------------------------
# 3. External non-repo snapshot helper (epic.py snapshot)
# ---------------------------------------------------------------------------

def test_external_snapshot_pin_and_stale_invalidation(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path)
    ep = epic.load_epic(ep_dir)
    _make_clean_card(ep, "S1-01")

    # Pin an external JSON API snapshot via stdin and attach to S1-01
    res1 = _run_epic_cli(
        repo,
        "snapshot",
        "api-rates",
        "--epic",
        str(ep_dir),
        "--stdin",
        "--format",
        "json",
        "--source",
        "https://api.example.com/v1/rates",
        "--card",
        "S1-01",
        "--json",
        stdin_bytes=b'{"usd": 1.0, "eur": 0.92}',
    )
    assert res1.returncode == 0, res1.stderr.decode()
    snap1 = json.loads(res1.stdout.decode())
    assert snap1["changed"] is True
    assert snap1["attached_to_card"] == "S1-01"
    assert (ep_dir / "evidence" / "snapshots" / "api-rates.json").is_file()
    assert (ep_dir / "evidence" / "snapshots" / "api-rates.snapshot.json").is_file()

    # Complete S1-01 -> records snapshot SHA-256 hash automatically
    epic.set_status(ep, "S1-01", "done", note="Verified against api-rates snapshot")
    assert _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict").returncode == 0

    # Re-pin same content -> unchanged, still clean
    res_same = _run_epic_cli(
        repo,
        "snapshot",
        "api-rates",
        "--epic",
        str(ep_dir),
        "--stdin",
        "--format",
        "json",
        "--json",
        stdin_bytes=b'{"eur": 0.92, "usd": 1.0}',  # sorted-key JSON normalization keeps identical bytes!
    )
    assert res_same.returncode == 0
    assert json.loads(res_same.stdout.decode())["changed"] is False
    assert _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict").returncode == 0

    # Pin a newer external snapshot from a file outside the repo -> immediately flags S1-01 stale!
    ext_file = tmp_path / "external_api_dump.json"
    ext_file.write_text('{"usd": 1.0, "eur": 0.89}', encoding="utf-8")
    res2 = _run_epic_cli(
        repo,
        "snapshot",
        "api-rates",
        "--epic",
        str(ep_dir),
        "--from-file",
        str(ext_file),
        "--format",
        "json",
        "--json",
    )
    assert res2.returncode == 0
    snap2 = json.loads(res2.stdout.decode())
    assert snap2["changed"] is True
    assert snap2["previous_sha256"] == snap1["sha256"]

    res_stale = _run_epic_cli(repo, "stale", "--repo", str(repo), "--strict")
    assert res_stale.returncode == 1
    assert "hash mismatch" in res_stale.stdout.decode()
    assert "api-rates.json" in res_stale.stdout.decode()
