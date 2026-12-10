"""Comprehensive unit & integration tests for EOS PR Proof Gate (`framework/eos_proof.py` & `gh check-pr`)."""
from __future__ import annotations

import argparse
import io
import itertools
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
MODULES_GH = ROOT / "modules" / "github_bridge"
for _p in (FRAMEWORK, MODULES_GH):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from modules.github_bridge import bridge as gh_bridge  # noqa: E402
from modules.github_bridge import hooks as gh_hooks  # noqa: E402
import eos_device  # noqa: E402
import eos_proof  # noqa: E402
import eos_security  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _init_git_epic_repo(tmp_path: Path, name: str = "proof_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n", encoding="utf-8")
    installer.install(repo, modules=["github_bridge"])
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Test PR Proof Epic", light=True)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v1'\n", encoding="utf-8")
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial commit")
    return repo, ep_dir


def _run_gh_cli(argv: list[str], *, stdin_text: str | None = None) -> tuple[int, str]:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--epic", required=True)
    parser = argparse.ArgumentParser(prog="epic.py")
    sub = parser.add_subparsers(dest="cmd", required=True)
    gh_hooks.register_cli(sub, common)
    args = parser.parse_args(argv)
    buf = io.StringIO()
    old_stdin = sys.stdin
    try:
        if stdin_text is not None:
            sys.stdin = io.StringIO(stdin_text)
        with redirect_stdout(buf):
            rc = int(args._module_handler(args, epic_mod))
    finally:
        sys.stdin = old_stdin
    return rc, buf.getvalue()


def _make_done_verified_card(
    repo: Path,
    ep_dir: Path,
    card_id: str = "S1-01",
    *,
    owns_paths: list[str] | None = None,
    agent: str = "claude-coder",
    skeptic_by: str = "gemini-verifier",
    writer_model_family: str = "claude",
    auditor_model_family: str = "gemini",
) -> Path:
    ep = epic_mod.load_epic(ep_dir)
    cpath = epic_mod.new_card(
        ep,
        card_id,
        f"Implement {card_id}",
        "S1",
        status="todo",
        owns_paths=owns_paths if owns_paths is not None else ["src/app.py"],
        acceptance="- [x] Tests pass",
        extra_meta={
            "writer_model_family": writer_model_family,
            "auditor_model_family": auditor_model_family,
        },
    )
    epic_mod.claim_card(ep, card_id, agent=agent)
    ok_script = repo.parent / f"ok_verify_{repo.name}.py"
    if not ok_script.exists():
        ok_script.write_text("print('verified ok')\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, card_id, [sys.executable, str(ok_script)], agent=agent)
    epic_mod.set_status(ep, card_id, "done", f"Completed by {agent}", agent=agent, skeptic_by=skeptic_by)
    # Record skeptic_by in frontmatter if not already present (simulating skeptic attribution)
    txt = cpath.read_text(encoding="utf-8")
    lines = txt.splitlines()
    _fm, _b, fm_end = epic_mod.split_front_matter(txt)
    epic_mod.set_front_matter(lines, fm_end, {"skeptic_by": skeptic_by}, cpath.name)
    epic_mod.atomic_write_text(cpath, "\n".join(lines) + "\n", encoding="utf-8")
    return cpath


# ---------------------------------------------------------------------------
# 1. Exhaustive 256-State Pure Gate Matrix
# ---------------------------------------------------------------------------


def test_evaluate_pr_proof_gate_all_256_states() -> None:
    seen_verdicts: set[str] = set()
    for bits in itertools.product((False, True), repeat=8):
        (
            has_linked,
            all_done,
            receipts_ok,
            prot_creep,
            non_prot_creep,
            strict_scope,
            req_cm,
            cm_distinct,
        ) = bits
        verdict = eos_proof.evaluate_pr_proof_gate(*bits)
        assert verdict in eos_proof.PR_PROOF_GATE_VERDICTS
        seen_verdicts.add(verdict)

        if not has_linked:
            assert verdict == "fail_no_linked_cards"
        elif prot_creep:
            assert verdict == "fail_protected_scope_creep"
        elif not all_done:
            assert verdict == "fail_incomplete_cards"
        elif not receipts_ok:
            assert verdict == "fail_stale_or_invalid_evidence"
        elif req_cm and not cm_distinct:
            assert verdict == "fail_cross_model_signoff"
        elif non_prot_creep and strict_scope:
            assert verdict == "fail_scope_creep"
        elif non_prot_creep:
            assert verdict == "pass_with_scope_warning"
        else:
            assert verdict == "pass_verified"

    assert seen_verdicts == set(eos_proof.PR_PROOF_GATE_VERDICTS)


# ---------------------------------------------------------------------------
# 2. Blast Radius, Protected Paths Non-Bypassability, Path Traversal & Symlinks
# ---------------------------------------------------------------------------


def test_blast_radius_protected_paths_cannot_be_bypassed_by_allowed_globs() -> None:
    res = eos_proof.classify_blast_radius(
        diff_paths=[
            "src/app.py",
            ".github/workflows/deploy.yml",
            ".env.production",
            "specs/EPIC_001_TST/evidence/verify-S1-01.log",
            "docs/guide.md",
        ],
        owns_paths=["src/app.py"],
        protected_paths=eos_security.DEFAULT_PROTECTED_PATHS,
        allowed_unowned_globs=["**", ".github/**", ".env*", "specs/**/evidence/**"],
    )
    assert res["in_scope"] == ["src/app.py"]
    assert sorted(res["protected_escapes"]) == [".env.production", ".github/workflows/deploy.yml"]
    assert res["protected_outside_owns"] is True
    assert res["allowed_unowned"] == ["specs/EPIC_001_TST/evidence/verify-S1-01.log", "docs/guide.md"]
    assert res["non_protected_creep"] is False

    # Broad root wildcards in owns_paths also cannot authorize protected paths
    res_wild = eos_proof.classify_blast_radius(
        diff_paths=[".github/workflows/ci.yml", "src/app.py"],
        owns_paths=["**"],
        protected_paths=eos_security.DEFAULT_PROTECTED_PATHS,
    )
    assert res_wild["protected_escapes"] == [".github/workflows/ci.yml"]
    assert res_wild["in_scope"] == ["src/app.py"]


def test_diff_path_rejects_traversal_absolute_control_chars_and_symlink_escapes(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("secret", encoding="utf-8")
    escape_link = repo / "escape_link"
    try:
        os.symlink(outside, escape_link)
        symlink_supported = True
    except (OSError, NotImplementedError):
        symlink_supported = False

    for bad in ("../secret.txt", "a/../../b.py", "/etc/passwd", "C:\\Windows\\win.ini", "bad\x00path.py", "bidi\u202epy"):
        with pytest.raises(eos_proof.ProofPathError):
            eos_proof.normalize_diff_path(bad, repo_root=repo)

    if symlink_supported:
        with pytest.raises(eos_proof.ProofPathError):
            eos_proof.normalize_diff_path("escape_link", repo_root=repo)

    assert eos_proof.normalize_diff_path("./src//app.py", repo_root=repo) == "src/app.py"


# ---------------------------------------------------------------------------
# 3. Shallow Clone Fail-Closed & Missing Merge-Base
# ---------------------------------------------------------------------------


def test_shallow_clone_and_missing_merge_base_fail_closed(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_epic_repo(tmp_path, "origin_repo")
    _make_done_verified_card(repo, ep_dir, "S1-01", owns_paths=["src/app.py"])
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2'\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "second commit")

    shallow = tmp_path / "shallow_clone"
    subprocess.run(
        ["git", "clone", "--depth=1", f"file://{repo}", str(shallow)],
        check=True,
        capture_output=True,
        text=True,
    )
    res = eos_proof.run_pr_proof_check(
        shallow,
        epic_path=shallow / "specs" / "EPIC_001_TST",
        card_ids=["S1-01"],
        base="HEAD~1",
        head="HEAD",
        strict=False,
    )
    assert res["diff_unavailable"] is True
    assert res["is_shallow_clone"] is True
    assert res["passed"] is False
    assert res["exit_code"] == 1
    assert "fetch-depth: 0" in (res["diff_error"] or "")

    # Non-shallow repo with non-existent base ref also fails closed
    res_missing = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base="nonexistent_ref_xyz",
        head="HEAD",
        strict=True,
    )
    assert res_missing["diff_unavailable"] is True
    assert res_missing["exit_code"] == 1


# ---------------------------------------------------------------------------
# 4. Receipt Binding, SHA-256 Tampering, Post-Verify Git HEAD Drift & PR Mutation
# ---------------------------------------------------------------------------


def test_receipt_binding_spoofing_hash_mismatch_and_head_drift(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_epic_repo(tmp_path, "drift_repo")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # Branch change modifying src/app.py
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2'\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "implement S1-01")

    _make_done_verified_card(repo, ep_dir, "S1-01", owns_paths=["src/app.py"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "verify and mark S1-01 done")

    # Clean pass (only _eos metadata changed after verify commit; src/app.py unchanged after verify)
    res_ok = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
        require_cross_model=True,
    )
    assert res_ok["verdict"] == "pass_verified"
    assert res_ok["passed"] is True
    assert res_ok["exit_code"] == 0
    assert res_ok["receipts"]["mutated_in_pr"] == 1

    # Now mutate owned code AFTER verify without re-verifying -> HEAD drift!
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v3-unverified'\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "post-verify edit")

    res_drift = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res_drift["verdict"] == "fail_stale_or_invalid_evidence"
    assert res_drift["exit_code"] == 1
    assert res_drift["cards"][0]["head_drifted"] is True
    assert res_drift["cards"][0]["drifted_files"] == ["src/app.py"]

    # Spoofed Card: header inside receipt log
    rec_path = ep_dir / "evidence" / "verify-S1-01.log"
    orig_txt = rec_path.read_text(encoding="utf-8")
    rec_path.write_text(orig_txt.replace("Card: S1-01", "Card: S1-99"), encoding="utf-8")
    parsed_spoof = gh_bridge._parse_verify_receipt(
        rec_path,
        "specs/EPIC_001_TST/evidence/verify-S1-01.log",
        None,
        expected_card_id="S1-01",
        expected_epic_name="EPIC_001_TST",
    )
    assert parsed_spoof is not None
    assert parsed_spoof["card_matches"] is False
    assert parsed_spoof["valid"] is False


# ---------------------------------------------------------------------------
# 5. Cross-Model Sign-Off & Non-Blocking Same-Model Self-Audit Notice
# ---------------------------------------------------------------------------


def test_cross_model_and_non_blocking_same_model_self_audit_notice(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_epic_repo(tmp_path, "cm_repo")
    _make_done_verified_card(
        repo,
        ep_dir,
        "S1-01",
        owns_paths=["src/app.py"],
        agent="claude-dev",
        skeptic_by="claude-review",
        writer_model_family="claude",
        auditor_model_family="claude",
    )

    # Non-blocking notice when require_cross_model is False
    res_warn = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        strict=True,
        require_cross_model=False,
    )
    assert res_warn["verdict"] == "pass_verified"
    assert res_warn["exit_code"] == 0
    assert res_warn["cross_model"]["same_model_self_audit"] is True
    assert "Same-Model Self-Audit" in res_warn["cross_model"]["notice"]
    assert "Same-Model Self-Audit" in res_warn["markdown"]

    # Blocking fail when require_cross_model is True
    res_fail = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        strict=True,
        require_cross_model=True,
    )
    assert res_fail["verdict"] == "fail_cross_model_signoff"
    assert res_fail["exit_code"] == 1


# ---------------------------------------------------------------------------
# 6. Private Card Redaction, Host-Path / .eos-local / Secret Scrubbing, Usage
# ---------------------------------------------------------------------------


def test_private_card_host_path_and_secret_redaction_in_proof_packet(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_epic_repo(tmp_path, "priv_repo")
    ep = epic_mod.load_epic(ep_dir)
    cpath = _make_done_verified_card(repo, ep_dir, "S1-01", owns_paths=["src/app.py"])
    txt = cpath.read_text(encoding="utf-8")
    lines = txt.splitlines()
    _fm, _b, fm_end = epic_mod.split_front_matter(txt)
    epic_mod.set_front_matter(
        lines,
        fm_end,
        {
            "visibility": "private",
            "title": "TOP SECRET sk-1234567890abcdefghijklmnop /Users/alice/secret.txt",
        },
        cpath.name,
    )
    epic_mod.atomic_write_text(cpath, "\n".join(lines) + "\n", encoding="utf-8")

    # Record a usage event with an actor handle that must NOT leak
    eos_device.record_usage_event(
        repo,
        kind="claim",
        card_uid="EPIC_001_TST/S1-01",
        tokens=1500,
        cost_usd=0.025,
        actor="secret-human-handle",
    )

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        include_usage=True,
    )
    md = res["markdown"]
    assert "[REDACTED PRIVATE CARD]" in md
    assert "TOP SECRET" not in md
    assert "sk-1234567890" not in md
    assert "/Users/alice" not in md
    assert ".eos-local" not in md
    assert "secret-human-handle" not in md
    assert res["efficiency"]["usage_24h"]["tokens_24h"] == 1500

    # Also check sanitize_public_text directly
    scrubbed = eos_proof.sanitize_public_text(
        "Failed at /home/bob/proj/.eos-local/ledger.json with ghp_1234567890abcdefghijklmno",
        repo_root=repo,
    )
    assert "/home/bob" not in scrubbed
    assert ".eos-local" not in scrubbed
    assert "ghp_1234567890" not in scrubbed


# ---------------------------------------------------------------------------
# 7. CLI `gh check-pr`, PR Meta Discovery, Formats, Config & `site_snapshot`
# ---------------------------------------------------------------------------


def test_cli_gh_check_pr_formats_discovery_and_site_snapshot(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_epic_repo(tmp_path, "cli_repo")
    _make_done_verified_card(repo, ep_dir, "S1-01", owns_paths=["src/app.py"])

    pr_meta = {
        "number": 12,
        "title": "feat: implement S1-01",
        "body": "Links S1-01",
        "head": {"ref": "feat/s1-01", "repo": {"fork": False}},
    }
    pr_meta_file = tmp_path / "pr.json"
    pr_meta_file.write_text(json.dumps(pr_meta), encoding="utf-8")

    diff_file = tmp_path / "diff.txt"
    diff_file.write_text("src/app.py\nextra_unowned.py\n", encoding="utf-8")
    json_out_file = tmp_path / "out" / "proof.json"

    # 1. Warning pass (non-strict-scope)
    rc, md_out = _run_gh_cli([
        "gh", "check-pr",
        "--repo", str(repo),
        "--pr-meta-file", str(pr_meta_file),
        "--diff-file", str(diff_file),
        "--strict",
        "--format", "md",
        "--json-out", str(json_out_file),
    ])
    assert rc == 0
    assert md_out.startswith("<!-- eos-pr-summary -->")
    assert "PASS (SCOPE WARNING)" in md_out
    assert json_out_file.is_file()
    saved = json.loads(json_out_file.read_text(encoding="utf-8"))
    assert saved["verdict"] == "pass_with_scope_warning"

    # 2. Strict scope failure via --stdin
    rc_strict, cr_out = _run_gh_cli(
        [
            "gh", "check-pr",
            "--repo", str(repo),
            "--auto-discover",
            "--stdin",
            "--strict",
            "--strict-scope",
            "--format", "check-run",
        ],
        stdin_text="src/app.py\nextra_unowned.py\n",
    )
    assert rc_strict == 1
    cr = json.loads(cr_out)
    assert cr["name"] == "Verified by EOS"
    assert cr["conclusion"] == "failure"
    assert any(a["path"] == "extra_unowned.py" for a in cr["output"]["annotations"])

    # 3. site_snapshot exposes proof_readiness
    snap = gh_hooks.site_snapshot(repo)
    encoded = json.dumps(snap)
    decoded = json.loads(encoded)
    assert decoded["proof_readiness"]["total_cards"] == 1
    assert decoded["proof_readiness"]["ready_cards"] == 1
    assert decoded["proof_readiness"]["cards"][0]["id"] == "S1-01"


# ---------------------------------------------------------------------------
# 8. Gate 2 Hardening Regressions (Model Normalization, Fail-Closed Cross-Model, Nested Private Epics, Command Scrubbing)
# ---------------------------------------------------------------------------


def test_eos_proof_delegates_model_normalization_inherits_skeptic_and_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. _normalize_model_family delegates to eos_orchestrator.normalize_model_family (including antigravity-neon)
    assert not hasattr(eos_proof, "_MODEL_FAMILY_PREFIXES")
    assert eos_proof._normalize_model_family("antigravity-neon") == "google_gemini"
    assert eos_proof._normalize_model_family("claude-sonnet-4-5") == "anthropic_claude"
    assert eos_proof._normalize_model_family("unknown-custom-model") == ""

    # 2. load_pr_proof_config inherits require_cross_model from skeptic.require_different_model_family & Master Policy
    cfg_inherited = eos_proof.load_pr_proof_config({"skeptic": {"require_different_model_family": True}})
    assert cfg_inherited["require_cross_model"] is True

    master = tmp_path / "proof_master_policy.yaml"
    master.write_text("skeptic:\n  require_different_model_family: true\n", encoding="utf-8")
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(master))
    repo, ep_dir = _init_git_epic_repo(tmp_path, "cm_inherit_repo")
    # Even if repo sets pr_proof.require_cross_model: false, Master Policy lock keeps it True
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8") + "\npr_proof:\n  require_cross_model: false\n",
        encoding="utf-8",
    )
    loaded_cfg = eos_proof.load_pr_proof_config(
        {"pr_proof": {"require_cross_model": False}},
        repo_root=repo,
    )
    assert loaded_cfg["require_cross_model"] is True

    # 3. Missing/unknown model families fail CLOSED when require_cross_model=True, even when agent handles differ!
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(tmp_path / "none_master_policy.yaml"))
    cfg_path.write_text(
        "repo_id: cm-inherit\napproval_authority: Owner\ntool_path: eos/epic.py\n"
        "skeptic:\n  require_different_model_family: true\n",
        encoding="utf-8",
    )
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Unknown models distinct agents",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified",
    )
    epic_mod.claim_card(ep, "S1-01", agent="alice-dev")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('ok')"], agent="alice-dev")
    epic_mod.set_status(ep, "S1-01", "done", "Verified by bob", skeptic_by="bob-rev", skip_cross_model=True)
    # Manually record skeptic_by without model families
    cpath = ep.work / "S1-01.md"
    txt = cpath.read_text(encoding="utf-8")
    _fm, _b, fm_end = epic_mod.split_front_matter(txt)
    lines = txt.splitlines()
    epic_mod.set_front_matter(lines, fm_end, {"skeptic_by": "bob-rev"}, cpath.name)
    epic_mod.atomic_write_text(cpath, "\n".join(lines) + "\n", encoding="utf-8")

    res_fail = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        strict=True,
    )
    assert res_fail["require_cross_model"] is True
    assert res_fail["cross_model"]["distinct"] is False
    assert res_fail["verdict"] == "fail_cross_model_signoff"
    assert res_fail["exit_code"] == 1


def test_nested_private_epic_full_redaction_and_receipt_command_repo_root_scrubbing(tmp_path: Path) -> None:
    repo, _pub_ep = _init_git_epic_repo(tmp_path, "priv_nested_repo")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n", encoding="utf-8")
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8")
        + "\nstreams:\n  - id: priv\n    title: Private Stream\n    path: .eos-local/private\n    kind: epics_dir\n    private: true\n",
        encoding="utf-8",
    )

    priv_ep_dir = repo / ".eos-local" / "private" / "EPIC_099_SEC"
    epic_mod.init_epic(priv_ep_dir, "EPIC_099_SEC", "Top Secret Nested Epic", light=True)
    ep = epic_mod.load_epic(priv_ep_dir)
    cpath = epic_mod.new_card(
        ep,
        "S1-01",
        "Confidential Secret Feature",
        "S1",
        owns_paths=["src/app.py"],
        acceptance="- [ ] Pending",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
        auto_approve_dangerous=True,
    )
    epic_mod.claim_card(ep, "S1-01", agent="alice-secret-handle")
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2'\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "post-claim commit")
    epic_mod.run_card_verification(
        ep,
        "S1-01",
        [sys.executable, str(repo / "src" / "app.py")],
        agent="alice-secret-handle",
    )
    # Create post-verify drift to verify drifted_files are redacted too
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v3'\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "post-verify drift")

    # Test parse_verify_receipt scrubs repo_root from command directly
    rec_path = priv_ep_dir / "evidence" / "verify-S1-01.log"
    parsed_rec = eos_proof.parse_verify_receipt(rec_path, "evidence/verify-S1-01.log", None, repo_root=repo)
    assert parsed_rec is not None
    assert str(repo.resolve()) not in (parsed_rec["command"] or "")

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=priv_ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        base="HEAD~2",
        head="HEAD",
    )
    blob = json.dumps(res)
    assert "EPIC_099_SEC" not in blob
    assert ".eos-local" not in blob
    assert "alice-secret-handle" not in blob
    assert "Confidential Secret Feature" not in blob
    assert res["epic"] == "[REDACTED PRIVATE EPIC]"
    assert res["epics"] == ["[REDACTED PRIVATE EPIC]"]
    assert res["cards"][0]["drifted_files"] == []
    assert res["cards"][0]["verify_receipts"][0]["ref"] == "[redacted]"
    assert res["cards"][0]["verify_receipts"][0]["agent"] == "[redacted]"
    assert res["cards"][0]["verify_receipts"][0]["drifted_files"] == []
    assert res["cross_model"]["pairs"][0]["writer_agent"] == "[redacted]"
    assert res["cross_model"]["pairs"][0]["summary"] == "[redacted]"
    assert not any("EPIC_099_SEC" in r or ".eos-local" in r for r in res["remediation"])
    assert "EPIC_099_SEC" not in res["markdown"]



def test_github_bridge_format_pr_comment_and_site_snapshot_redact_private_epics(tmp_path: Path) -> None:
    repo = tmp_path / "gh_priv_repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    (repo / ".gitignore").write_text(".eos-local/\nspecs/private_bucket/\n", encoding="utf-8")
    (repo / "eos").mkdir()
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "version: 1\nmodules:\n  - github_bridge\nstreams:\n"
        "  - id: priv-stream\n    title: Private Stream\n    kind: epics_dir\n"
        "    path: specs/private_bucket\n    private: true\n",
        encoding="utf-8",
    )
    priv_dir = repo / "specs" / "private_bucket" / "EPIC_088_CNF"
    epic_mod.init_epic(priv_dir, "EPIC_088_CNF", "Secret Roadmap", scope="Private")
    ep_priv = epic_mod.load_epic(priv_dir)
    epic_mod.new_card(
        ep_priv,
        "S1-01",
        "Confidential Secret Title",
        "S1",
        scope="Private work",
        owns_paths=["src/secret.py"],
        external_refs=["https://github.com/org/repo/issues/42"],
        created_by="external-github-issue",
    )
    epic_mod.claim_card(ep_priv, "S1-01", agent="secret-writer-agent", model_family="claude-sonnet-4-5")
    epic_mod.run_card_verification(ep_priv, "S1-01", [sys.executable, "-c", "print('ok')"])
    epic_mod.release_card(
        ep_priv,
        "S1-01",
        status="done",
        agent="secret-writer-agent",
        note="Done",
        skeptic_by="secret-auditor",
        auditor_model_family="gemini-2.5-pro",
    )

    comment_res = gh_bridge.format_pr_comment(priv_dir, ["S1-01"])
    comment_blob = json.dumps(comment_res)
    assert "EPIC_088_CNF" not in comment_blob
    assert "secret-writer-agent" not in comment_blob
    assert "secret-auditor" not in comment_blob
    assert "Confidential Secret Title" not in comment_blob
    assert "verify-S1-01" not in comment_blob
    assert comment_res["epic"] == "[REDACTED PRIVATE EPIC]"
    assert comment_res["cards"][0]["cross_model"]["summary"] == "[redacted]"

    snap = gh_bridge.site_snapshot(repo)
    snap_blob = json.dumps(snap)
    assert "EPIC_088_CNF" not in snap_blob
    assert "Confidential Secret Title" not in snap_blob
    assert snap["linked_cards"][0]["epic"] == "[REDACTED PRIVATE EPIC]"
    assert snap["linked_cards"][0]["created_by"] == "[redacted]"


# ---------------------------------------------------------------------------
# 9. 1-Commit PR Flow, Owned Files SHA-256 Tamper Detection & require_cross_model Config Fix
# ---------------------------------------------------------------------------


def _make_1_commit_pr_repo(tmp_path: Path, name: str) -> tuple[Path, Path, str]:
    repo, ep_dir = _init_git_epic_repo(tmp_path, name)
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Single commit PR card",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified before commit",
        extra_meta={"writer_model_family": "claude"},
    )
    epic_mod.claim_card(ep, "S1-01", agent="claude-coder")
    # Edit code WITHOUT committing first (normal 1-commit PR flow)
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2-verified'\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('ok')"], agent="claude-coder")
    epic_mod.release_card(
        ep,
        "S1-01",
        status="done",
        agent="claude-coder",
        note="Verified and released before single commit",
        skeptic_by="gemini-verifier",
        auditor_model_family="gemini",
    )
    return repo, ep_dir, base_sha


def test_single_commit_pr_flow_passes_with_owned_files_sha256(tmp_path: Path) -> None:
    repo, ep_dir, base_sha = _make_1_commit_pr_repo(tmp_path, "one_commit_ok")
    rec_txt = (ep_dir / "evidence" / "verify-S1-01.log").read_text(encoding="utf-8")
    assert "Owned Files SHA-256: sha256:" in rec_txt

    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "feat(S1-01): edit, verify, release, commit")

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res["verdict"] == "pass_verified"
    assert res["passed"] is True
    assert res["exit_code"] == 0
    assert res["cards"][0]["head_drifted"] is False
    assert res["cards"][0]["cross_model"]["auditor_agent"] == "gemini-verifier"


def test_single_commit_pr_pre_commit_post_verify_edit_fails_closed(tmp_path: Path) -> None:
    repo, ep_dir, base_sha = _make_1_commit_pr_repo(tmp_path, "one_commit_pre_tamper")

    # Tamper with owned file AFTER verify/release BEFORE git commit
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v3-tampered-before-commit'\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "feat(S1-01): tampered before commit")

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res["verdict"] == "fail_stale_or_invalid_evidence"
    assert res["passed"] is False
    assert res["exit_code"] == 1
    assert res["cards"][0]["head_drifted"] is True


def test_single_commit_pr_post_commit_edit_fails_closed(tmp_path: Path) -> None:
    repo, ep_dir, base_sha = _make_1_commit_pr_repo(tmp_path, "one_commit_post_tamper")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "feat(S1-01): verified commit")

    # Commit another edit to owns_paths AFTER receipt_commit
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v4-post-commit-edit'\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "post-commit unverified edit")

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res["verdict"] == "fail_stale_or_invalid_evidence"
    assert res["passed"] is False
    assert res["exit_code"] == 1
    assert res["cards"][0]["head_drifted"] is True
    assert res["cards"][0]["drifted_files"] == ["src/app.py"]


def test_require_different_agent_does_not_enable_require_cross_model(tmp_path: Path) -> None:
    cfg = eos_proof.load_pr_proof_config(
        {"skeptic": {"require_different_agent": True, "require_different_model_family": False}}
    )
    assert cfg["require_cross_model"] is False

    # End-to-end: repo with require_different_agent: true & require_different_model_family: false
    # and release(..., skeptic_by=...) with auto_on_done: false shows real auditor attribution and passes
    repo, ep_dir = _init_git_epic_repo(tmp_path, "diff_agent_only_repo")
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_path.write_text(
        "repo_id: diff-agent-only\napproval_authority: Owner\ntool_path: eos/epic.py\n"
        "skeptic:\n  auto_on_done: false\n  require_different_agent: true\n  require_different_model_family: false\n",
        encoding="utf-8",
    )
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Distinct agent without model family",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified",
    )
    epic_mod.claim_card(ep, "S1-01", agent="alice-dev")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('ok')"], agent="alice-dev")
    epic_mod.release_card(
        ep,
        "S1-01",
        status="done",
        agent="alice-dev",
        note="Released with independent reviewer",
        skeptic_by="bob-rev",
    )
    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        strict=True,
    )
    assert res["require_cross_model"] is False
    assert res["verdict"] == "pass_verified"
    assert res["exit_code"] == 0
    assert res["cross_model"]["pairs"][0]["auditor_agent"] == "bob-rev"
    assert "alice-dev != bob-rev" in res["cross_model"]["pairs"][0]["summary"]
