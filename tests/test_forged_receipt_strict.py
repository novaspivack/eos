"""Regression tests for S1-01: unified strict verify-receipt integrity & forged-receipt refusal (Issue #7 #1)."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_proof  # noqa: E402
import epic as epic_mod  # noqa: E402
import streams as streams_mod  # noqa: E402


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _init_epic_git_repo(tmp_path: Path, name: str = "forged_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".cns-local/\n.eos-local/\n.cns-board/\n.eos-board/\n__pycache__/\n", encoding="utf-8")
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_SEC"
    epic_mod.init_epic(ep_dir, "EPIC_001_SEC", "Receipt Integrity Epic", light=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "chore: initial repo")
    return repo, ep_dir


def _create_verified_done_card(
    repo: Path,
    ep_dir: Path,
    card_id: str = "S1-01",
    *,
    commit: bool = True,
) -> Path:
    ep = epic_mod.load_epic(ep_dir)
    cpath = epic_mod.new_card(
        ep,
        card_id,
        f"Card {card_id}",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    epic_mod.claim_card(ep, card_id, agent="claude-dev")
    (repo / "src" / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    epic_mod.run_card_verification(
        ep,
        card_id,
        [sys.executable, "-c", "print('honest ok')"],
        agent="claude-dev",
    )
    epic_mod.release_card(
        ep,
        card_id,
        status="done",
        agent="claude-dev",
        note="Verified honestly",
        skeptic_by="gemini-rev",
        auditor_model_family="gemini",
    )
    if commit:
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", f"feat({card_id}): honest verified commit")
    return cpath


def _recompute_card_receipt_hash(cpath: Path, rec_path: Path, norm_ref: str) -> str:
    new_sha = "sha256:" + hashlib.sha256(rec_path.read_bytes()).hexdigest()
    txt = cpath.read_text(encoding="utf-8")
    lines = txt.splitlines()
    _fm, _body, fm_end = epic_mod.split_front_matter(txt)
    card = epic_mod.parse_card(cpath)
    hashes = dict(card.evidence_hashes)
    hashes[norm_ref] = new_sha
    epic_mod.set_front_matter(lines, fm_end, {"evidence_hashes": hashes}, cpath.name)
    epic_mod.atomic_write_text(cpath, "\n".join(lines) + "\n", encoding="utf-8")
    return new_sha


def test_issue7_repro1_forged_receipt_and_recomputed_hash_fails_strict_check_pr(tmp_path: Path) -> None:
    """Exact Issue #7 Repro #1: mutating a committed receipt + recomputing card hash MUST fail --strict."""
    repo, ep_dir = _init_epic_git_repo(tmp_path, "issue7_repro1")
    cpath = _create_verified_done_card(repo, ep_dir, "S1-01", commit=True)

    # Honest base (HEAD~1 after the next commit) passes cleanly when compared against initial commit
    base_before_forge = _git(repo, "rev-parse", "HEAD").stdout.strip()
    rec_path = ep_dir / "evidence" / "verify-S1-01.log"
    orig_rec = rec_path.read_text(encoding="utf-8")

    # Forge: edit receipt Command: and Parsed Test Summary:, recompute SHA-256 in card markdown, commit over honest base
    forged_rec = (
        orig_rec
        .replace("Command: ", "Command: forged-command --skip-all # ")
        .replace("Parsed Test Summary: ", "Parsed Test Summary: 999 passed (forged) # ")
    )
    if forged_rec == orig_rec:
        forged_rec = orig_rec + "\n# forged summary line\n"
    rec_path.write_text(forged_rec, encoding="utf-8")
    _recompute_card_receipt_hash(cpath, rec_path, "specs/EPIC_001_SEC/evidence/verify-S1-01.log")

    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "chore: forge receipt and recompute card hash")

    # Run real CLI check-pr --repo . --cards S1-01 --strict --base HEAD~1 --head HEAD --format json
    cli = subprocess.run(
        [
            sys.executable,
            str(FRAMEWORK / "epic.py"),
            "check-pr",
            "--repo",
            str(repo),
            "--cards",
            "S1-01",
            "--strict",
            "--base",
            "HEAD~1",
            "--head",
            "HEAD",
            "--format",
            "json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert cli.returncode != 0, cli.stdout + cli.stderr
    payload = json.loads(cli.stdout)
    assert payload["passed"] is False
    assert payload["exit_code"] == 1
    assert payload["overall_status"] != "pass_verified"
    assert payload["verdict"] == "fail_stale_or_invalid_evidence"
    assert payload["receipts"]["forged_or_mutated_from_base"] >= 1
    assert payload["cards"][0]["receipt_mutated_from_base"] is True
    assert payload["merge_confidence"]["level"] == "LOW"
    assert any("mutated relative to base" in r.lower() for r in payload["remediation"])

    # Also verify direct API call with explicit base SHA
    api_res = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_before_forge,
        head="HEAD",
        strict=True,
    )
    assert api_res["passed"] is False
    assert api_res["exit_code"] == 1
    assert api_res["overall_status"] == "fail_stale_or_invalid_evidence"
    assert "Receipt Integrity Gate" in api_res["markdown"]


def test_adding_or_replacing_receipt_on_already_done_base_card_fails_unless_trusted(tmp_path: Path) -> None:
    repo, ep_dir = _init_epic_git_repo(tmp_path, "replace_receipt")
    cpath = _create_verified_done_card(repo, ep_dir, "S1-01", commit=True)
    honest_base = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # Replace receipt file with a newly named forged receipt on the already-done card
    old_rec = ep_dir / "evidence" / "verify-S1-01.log"
    new_rec = ep_dir / "evidence" / "verify-S1-01-forged.log"
    new_rec.write_text(old_rec.read_text(encoding="utf-8") + "\n# swapped\n", encoding="utf-8")
    new_sha = "sha256:" + hashlib.sha256(new_rec.read_bytes()).hexdigest()

    txt = cpath.read_text(encoding="utf-8")
    lines = txt.splitlines()
    _fm, _b, fm_end = epic_mod.split_front_matter(txt)
    epic_mod.set_front_matter(
        lines,
        fm_end,
        {
            "evidence": ["specs/EPIC_001_SEC/evidence/verify-S1-01-forged.log"],
            "evidence_hashes": {"specs/EPIC_001_SEC/evidence/verify-S1-01-forged.log": new_sha},
        },
        cpath.name,
    )
    epic_mod.atomic_write_text(cpath, "\n".join(lines) + "\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "chore: swap receipt on done card")

    res_fail = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=honest_base,
        head="HEAD",
        strict=True,
    )
    assert res_fail["passed"] is False
    assert res_fail["exit_code"] == 1
    assert res_fail["receipts"]["forged_or_mutated_from_base"] >= 1

    # When matched against an independent CI-written receipt SHA (trusted_receipt_shas)
    # and the original base receipt hash isn't broken (here we test mutating receipt content
    # matching an independent trusted SHA):
    repo2, ep_dir2 = _init_epic_git_repo(tmp_path, "ci_trusted")
    cpath2 = _create_verified_done_card(repo2, ep_dir2, "S1-01", commit=True)
    head_prev = _git(repo2, "rev-parse", "HEAD").stdout.strip()
    rec2 = ep_dir2 / "evidence" / "verify-S1-01.log"
    rec2_txt = rec2.read_text(encoding="utf-8")
    # Independent CI runner verifies at head_prev and writes a new trusted receipt
    lines_rec2 = [
        f"Git HEAD: {head_prev}" if ln.startswith("Git HEAD:") else ln
        for ln in rec2_txt.splitlines()
    ]
    rec2.write_text("\n".join(lines_rec2) + "\n# ci re-verified\n", encoding="utf-8")
    ci_sha = _recompute_card_receipt_hash(cpath2, rec2, "specs/EPIC_001_SEC/evidence/verify-S1-01.log")
    _git(repo2, "add", "-A")
    _git(repo2, "commit", "-qm", "ci: write independent receipt")

    res_ci = cns_proof.run_pr_proof_check(
        repo2,
        epic_path=ep_dir2,
        card_ids=["S1-01"],
        base="HEAD~1",
        head="HEAD",
        strict=True,
        trusted_receipt_shas=[ci_sha],
    )
    assert res_ci["passed"] is True
    assert res_ci["exit_code"] == 0
    assert res_ci["receipts"]["forged_or_mutated_from_base"] == 0


def test_legitimate_1_commit_pr_still_passes_and_multi_commit_receipt_edit_fails(tmp_path: Path) -> None:
    repo, ep_dir = _init_epic_git_repo(tmp_path, "one_commit_vs_multicommit")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    cpath = _create_verified_done_card(repo, ep_dir, "S1-01", commit=True)

    # Legitimate 1-commit PR relative to base_sha passes cleanly
    res_ok = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res_ok["passed"] is True
    assert res_ok["exit_code"] == 0
    assert res_ok["verdict"] == "pass_verified"
    assert res_ok["receipts"]["forged_or_mutated_from_base"] == 0

    # Now in a second commit on the SAME PR branch, edit receipt without re-verifying (Git HEAD stays stale)
    rec_path = ep_dir / "evidence" / "verify-S1-01.log"
    rec_path.write_text(rec_path.read_text(encoding="utf-8") + "\n# post-commit edit\n", encoding="utf-8")
    _recompute_card_receipt_hash(cpath, rec_path, "specs/EPIC_001_SEC/evidence/verify-S1-01.log")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "chore: edit receipt in second commit")

    res_multi = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res_multi["passed"] is False
    assert res_multi["exit_code"] == 1
    assert res_multi["receipts"]["forged_or_mutated_from_base"] >= 1


def test_wiring_parity_between_cns_proof_and_streams_stale(tmp_path: Path) -> None:
    """Verify streams.scan_repo_stale_evidence routes verify receipts through cns_proof.check_receipt_integrity."""
    repo, ep_dir = _init_epic_git_repo(tmp_path, "wiring_parity")
    cpath = _create_verified_done_card(repo, ep_dir, "S1-01", commit=True)

    # 1. Mutate receipt + recompute hash relative to HEAD~1
    rec_path = ep_dir / "evidence" / "verify-S1-01.log"
    rec_path.write_text(rec_path.read_text(encoding="utf-8") + "\n# forged\n", encoding="utf-8")
    _recompute_card_receipt_hash(cpath, rec_path, "specs/EPIC_001_SEC/evidence/verify-S1-01.log")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "forge receipt")

    ep = epic_mod.load_epic(ep_dir)
    card = epic_mod.parse_card(cpath)

    # Direct check_receipt_integrity detects base mutation
    integrity = cns_proof.check_receipt_integrity(
        repo,
        ep,
        card,
        base_ref="HEAD~1",
        head_ref="HEAD",
        strict=True,
        epic_mod=epic_mod,
    )
    assert integrity["ok"] is False
    assert integrity["receipt_or_hash_mutated_from_base"] is True
    assert "receipt_mutated_from_base" in integrity["issues"]

    # streams.scan_repo_stale_evidence invokes cns_proof.check_receipt_integrity and flags it too
    with mock.patch("cns_proof.check_receipt_integrity", wraps=cns_proof.check_receipt_integrity) as spy:
        stale_items = streams_mod.scan_repo_stale_evidence(
            repo,
            strict=True,
            base_ref="HEAD~1",
            head_ref="HEAD",
            require_hashes=True,
            epic_mod=epic_mod,
        )
    assert spy.call_count >= 1
    assert any(item["uid"] == "EPIC_001_SEC/S1-01" for item in stale_items)
    assert any(
        "mutated relative to base" in r.lower()
        for item in stale_items
        for r in item.get("reasons", [])
    )

    # Also test invalid Status: FAIL receipt caught by streams even without base_ref
    repo2, ep_dir2 = _init_epic_git_repo(tmp_path, "wiring_fail_status")
    cpath2 = _create_verified_done_card(repo2, ep_dir2, "S1-01", commit=True)
    rec2 = ep_dir2 / "evidence" / "verify-S1-01.log"
    rec2.write_text(rec2.read_text(encoding="utf-8").replace("Status: PASS", "Status: FAIL"), encoding="utf-8")
    _recompute_card_receipt_hash(cpath2, rec2, "specs/EPIC_001_SEC/evidence/verify-S1-01.log")

    stale_fail = streams_mod.scan_repo_stale_evidence(
        repo2,
        strict=True,
        require_hashes=True,
        epic_mod=epic_mod,
    )
    assert any(item["uid"] == "EPIC_001_SEC/S1-01" for item in stale_fail)
    assert any(
        "status=fail" in r.lower()
        for item in stale_fail
        for r in item.get("reasons", [])
    )


def test_validate_strict_personas_and_orchestrator_post_verify_mutation(tmp_path: Path) -> None:
    import cns_orchestrator as orch_mod

    # 1. Invalid personas config must fail validate(ep, strict=True) even with 0 verified-done cards
    repo, ep_dir = _init_epic_git_repo(tmp_path, "validate_personas_strict")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_p.parent.mkdir(parents=True, exist_ok=True)
    cfg_p.write_text(
        "repo_id: validate-personas\n"
        "approval_authority: Owner\n"
        "personas:\n"
        "  enabled: true\n"
        "  custom:\n"
        "    bad_role:\n"
        "      allowed_write_paths: ['**']\n",
        encoding="utf-8",
    )
    ep = epic_mod.load_epic(ep_dir)
    rep = epic_mod.validate(ep, strict=True)
    assert any("personas" in e.lower() or "allowed_write_paths" in e.lower() for e in rep.errors), rep.errors

    # 2. Multi-commit post-verify receipt edit is caught by orchestrator._audit_single_done_card
    repo2, ep_dir2 = _init_epic_git_repo(tmp_path, "orch_post_verify_mut")
    cpath2 = _create_verified_done_card(repo2, ep_dir2, "S1-01", commit=True)
    rec2 = ep_dir2 / "evidence" / "verify-S1-01.log"
    rec2.write_text(rec2.read_text(encoding="utf-8") + "\n# post-verify forged edit\n", encoding="utf-8")
    _recompute_card_receipt_hash(cpath2, rec2, "specs/EPIC_001_SEC/evidence/verify-S1-01.log")
    _git(repo2, "add", "-A")
    _git(repo2, "commit", "-qm", "mutate receipt in follow-up commit")

    ep2 = epic_mod.load_epic(ep_dir2)
    cards2, _ = epic_mod.load_cards(ep2)
    card2 = cards2["S1-01"]
    pol2 = orch_mod.effective_policy(repo2)
    defects2 = orch_mod._audit_single_done_card(
        ep2,
        card2,
        cards2,
        set(),
        pol2,
    )
    assert any(d.get("code") == "spoofed_verification_receipt" for d in defects2), defects2
