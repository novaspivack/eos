"""Seeded deterministic chaos fuzz & formal assurance suite for EPIC_024_WKT (S2-01)."""

from __future__ import annotations

import itertools
import json
import os
import random
import re
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_cns_invariants  # noqa: E402
import cns_config  # noqa: E402
import cns_diff  # noqa: E402
import cns_rewind  # noqa: E402
import cns_worktree  # noqa: E402
import export_cns_tables_to_lean  # noqa: E402


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _init_repo(tmp_path: Path, name: str = "chaos_wkt_repo") -> Path:
    repo = tmp_path / name
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "main.py").write_text("VALUE = 0\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n.eos-local/\n.eos-board/\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Chaos Tester")
    _git(repo, "config", "user.email", "chaos@example.com")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "initial commit")
    return repo


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    return fake_home


# ---------------------------------------------------------------------------
# 1. Lean 4 Matrix Parity & AST Ratchet Verification
# ---------------------------------------------------------------------------


def test_worktree_and_rewind_lean_matrices_parity_zero_sorry() -> None:
    lean_dir = ROOT / "formal" / "lean" / "CnsFormal"
    for mod_name in ("WorktreeReleaseGateMatrix", "RewindGateMatrix"):
        p = lean_dir / f"{mod_name}.lean"
        assert p.is_file(), f"Missing {p}"
        txt = p.read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", txt)
        assert not re.search(r"^axiom\b", txt, re.M)

    wkt_txt = (lean_dir / "WorktreeReleaseGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "no_worktree_always_allows",
        "dirty_never_allow_clean_merged",
        "unmerged_never_allow_clean_merged",
        "missing_never_allow_clean_merged",
        "allow_clean_merged_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", wkt_txt)

    wkt_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*WorktreeReleaseDecision\.(\w+)\s*$",
        wkt_txt,
        flags=re.MULTILINE,
    )
    assert len(wkt_arms) == 32
    wkt_map = {
        (a == "true", b == "true", c == "true", d == "true", e == "true"): dec
        for a, b, c, d, e, dec in wkt_arms
    }
    for tup in itertools.product((False, True), repeat=5):
        assert wkt_map[tup] == cns_worktree.evaluate_worktree_release_gate(*tup)

    rew_txt = (lean_dir / "RewindGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "unclaimed_card_never_allows_rewind",
        "outside_boundary_never_allows_rewind",
        "missing_ref_never_allows_rewind",
        "unarchived_dirty_never_allows_rewind",
        "allow_rewind_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", rew_txt)

    rew_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*RewindGateDecision\.(\w+)\s*$",
        rew_txt,
        flags=re.MULTILINE,
    )
    assert len(rew_arms) == 32
    rew_map = {
        (a == "true", b == "true", c == "true", d == "true", e == "true"): dec
        for a, b, c, d, e, dec in rew_arms
    }
    for tup in itertools.product((False, True), repeat=5):
        assert rew_map[tup] == cns_rewind.evaluate_rewind_gate(*tup)

    assert export_cns_tables_to_lean.check_lean_files() == []


def test_worktree_rewind_ast_ratchets_reject_unsafe_git_mutations(tmp_path: Path) -> None:
    assert "worktree_common" not in check_cns_invariants.ALLOWED_LOCAL_MODULES
    assert "worktree_cap_check" not in check_cns_invariants.ALLOWED_LOCAL_MODULES

    bad_repo = tmp_path / "bad_wkt_ratchet"
    (bad_repo / "framework").mkdir(parents=True, exist_ok=True)
    (bad_repo / "framework" / "cns_rewind.py").write_text(
        "import requests\n"
        "def bad_helper(wt):\n"
        "    cmd1 = ['git', 'clean', '-fd']\n"
        "    cmd2 = ['git', 'reset', '--hard', 'HEAD']\n"
        "def format_negative_memory_entry():\n"
        "    return 'diff_text'\n"
        "def reset_worktree_to_pre_claim():\n"
        "    return None\n"
        "def rewind_worktree():\n"
        "    return None\n",
        encoding="utf-8",
    )
    (bad_repo / "framework" / "cns_worktree.py").write_text(
        "def bad_gc(wt):\n"
        "    return ['git', 'worktree', 'remove', '--force', wt]\n",
        encoding="utf-8",
    )
    errs: list[str] = []
    check_cns_invariants.check_v150_worktree_rewind_top_finops_ratchets(
        errs, repo_root=bad_repo, tracked_files=[]
    )
    joined = "\n".join(errs)
    assert "requests" in joined
    assert "git clean" in joined
    assert "git reset --hard" in joined
    assert "diff_text" in joined
    assert "git worktree remove --force" in joined


# ---------------------------------------------------------------------------
# 2. Seeded Chaos State Machine Fuzzing: Claim / Edit / Rewind / Release
# ---------------------------------------------------------------------------


def test_seeded_chaos_claim_rewind_release_state_sequences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rng = random.Random(20261209)
    repo = _init_repo(tmp_path, "state_fuzz")
    wt = cns_worktree.spawn_worktree(repo, "EPIC_024_WKT", "S2-01", epoch=1)["worktree"]
    wt_path = Path(wt)

    # Create pre-existing untracked file that must survive every rewind
    (wt_path / "keep_pre_existing.txt").write_text("baseline-untracked\n", encoding="utf-8")

    epic_id = "EPIC_024_WKT"
    card_id = "S2-01"
    epoch = 0
    claimed = False
    pre_claim_sha = ""
    expected_archived_epochs: list[int] = []

    for step in range(28):
        op = rng.choice(["claim", "edit_dirty", "commit", "rewind", "rewind_fail_archive", "release_check"])
        if op == "claim" and not claimed:
            epoch += 1
            res = cns_rewind.stamp_pre_claim_ref(repo, epic_id, card_id, epoch, worktree_path=wt_path)
            assert res["ok"] is True
            pre_claim_sha = res["target_sha"]
            claimed = True
        elif op == "edit_dirty" and claimed:
            (wt_path / "src" / "main.py").write_text(f"VALUE = {step}\n", encoding="utf-8")
            (wt_path / f"post_claim_{step}.tmp").write_text(f"temp {step}\n", encoding="utf-8")
        elif op == "commit" and claimed:
            (wt_path / "src" / "main.py").write_text(f"VALUE = {step * 10}\n", encoding="utf-8")
            _git(wt_path, "add", "src/main.py")
            _git(wt_path, "commit", "-m", f"step {step} commit")
        elif op == "rewind_fail_archive" and claimed:
            # Make dirty worktree and force archive write failure -> MUST block reset!
            (wt_path / "src" / "main.py").write_text(f"UNSAVED = {step}\n", encoding="utf-8")
            head_before = _git(wt_path, "rev-parse", "HEAD").stdout.strip()
            with monkeypatch.context() as mp:
                mp.setattr(
                    cns_rewind,
                    "atomic_write_text",
                    lambda *_a, **_kw: (_ for _ in ()).throw(PermissionError("simulated io failure")),
                )
                blocked = cns_rewind.rewind_worktree(
                    repo,
                    wt_path,
                    epic_id,
                    card_id,
                    epoch,
                    card_claimed=True,
                    reason=f"blocked step {step}",
                )
            assert blocked["ok"] is False
            assert blocked["decision"] == "block_unarchived_dirty_work"
            assert blocked["reset"] is False
            assert _git(wt_path, "rev-parse", "HEAD").stdout.strip() == head_before
            assert f"UNSAVED = {step}" in (wt_path / "src" / "main.py").read_text(encoding="utf-8")
        elif op == "rewind" and claimed:
            cat = rng.choice(cns_rewind.VALID_FAILURE_CATEGORIES)
            rew = cns_rewind.rewind_worktree(
                repo,
                wt_path,
                epic_id,
                card_id,
                epoch,
                card_claimed=True,
                reason=f"chaos rewind step {step}",
                failure_category=cat,
            )
            assert rew["ok"] is True
            assert rew["reset"] is True
            assert _git(wt_path, "rev-parse", "HEAD").stdout.strip() == pre_claim_sha
            assert (wt_path / "keep_pre_existing.txt").read_text(encoding="utf-8") == "baseline-untracked\n"
            assert not list(wt_path.glob("post_claim_*.tmp"))
            expected_archived_epochs.append(epoch)
            claimed = False
        elif op == "release_check":
            chk = cns_worktree.check_worktree(repo, wt_path, target_branch="main")
            if chk["is_dirty"]:
                assert chk["decision"] == "block_dirty_worktree"
            elif not chk["merge_verified"]:
                assert chk["decision"] == "block_unmerged_worktree"
            else:
                assert chk["decision"] == "allow_clean_merged"

    # Verify all archived attempts exist with 0o600 permissions and valid epochs
    attempts = cns_rewind.load_card_attempts(repo, epic_id, card_id, include_patch=True)
    assert [a["claim_epoch"] for a in attempts] == expected_archived_epochs
    for ep_num in expected_archived_epochs:
        jp = repo / ".cns-local" / "attempts" / epic_id / card_id / f"epoch_{ep_num}.json"
        pp = repo / ".cns-local" / "attempts" / epic_id / card_id / f"epoch_{ep_num}.patch"
        assert stat.S_IMODE(jp.stat().st_mode) == 0o600
        assert stat.S_IMODE(pp.stat().st_mode) == 0o600


# ---------------------------------------------------------------------------
# 3. Symlink & Path-Traversal Fuzzing on Allowlist & Boundary Validation
# ---------------------------------------------------------------------------


def test_fuzz_allowlist_and_worktree_boundary_symlink_traversal_attacks(tmp_path: Path) -> None:
    rng = random.Random(20261209 + 1)
    repo = _init_repo(tmp_path, "traversal_repo")
    wt = Path(cns_worktree.spawn_worktree(repo, "EPIC_024_WKT", "S2-01", epoch=1)["worktree"])

    outside_dir = tmp_path / "outside_secrets"
    outside_dir.mkdir(parents=True, exist_ok=True)
    (outside_dir / "secret.txt").write_text("TOP_SECRET\n", encoding="utf-8")

    # Outside repo & traversal paths must be rejected by validate_worktree_path
    outside_repo = tmp_path / "unrelated_git"
    _init_repo(tmp_path, "unrelated_git")
    malicious_wt_paths = [
        "",
        "   ",
        "~/escape",
        "../outside_secrets",
        "a/../../outside_secrets",
        "bad\x00path",
        "bad\npath",
        str(outside_dir),
        str(outside_repo),
    ]
    rng.shuffle(malicious_wt_paths)
    for bad_wt in malicious_wt_paths:
        with pytest.raises(cns_worktree.WorktreeError):
            cns_worktree.validate_worktree_path(repo, bad_wt)
        assert not cns_diff.is_path_inside_worktree_boundary(repo, bad_wt) or bad_wt in ("", "   ")

    # Symlinked .cns-local or worktree_env_allowlist must be rejected
    cns_local = repo / ".cns-local"
    cns_local.mkdir(parents=True, exist_ok=True)
    malicious_allowlist_entries = [
        "/etc/passwd",
        "~/secret",
        "C:\\Windows\\System32",
        "../outside_secrets/secret.txt",
        "sub/../../outside",
        ".git/config",
        ".git/hooks/pre-commit",
        "_cns/work/S2-01.md",
        ".cns-board/control.json",
        ".cns-local/usage_ledger.json",
        "bad\x00file",
        ".",
        "./",
    ]
    rng.shuffle(malicious_allowlist_entries)
    allowlist_file = cns_local / "worktree_env_allowlist"
    for entry in malicious_allowlist_entries:
        allowlist_file.write_text(f"{entry}\n", encoding="utf-8")
        with pytest.raises(cns_worktree.WorktreeError):
            cns_worktree.sync_worktree_env_allowlist(repo, wt)

    # Symlinked allowlist file pointing outside
    allowlist_file.unlink()
    allowlist_file.symlink_to(outside_dir / "secret.txt")
    with pytest.raises(cns_worktree.WorktreeError, match="symlinked"):
        cns_worktree.sync_worktree_env_allowlist(repo, wt)
    allowlist_file.unlink()

    # Valid entry pointing to a symlinked source inside repo must also be rejected
    (repo / "link_out.env").symlink_to(outside_dir / "secret.txt")
    allowlist_file.write_text("link_out.env\n", encoding="utf-8")
    with pytest.raises(cns_worktree.WorktreeError, match="symlink"):
        cns_worktree.sync_worktree_env_allowlist(repo, wt)

    # Valid regular non-secret file copies cleanly without overwriting existing target
    (repo / ".env.local.example").write_text("SAFE_MODE=1\n", encoding="utf-8")
    allowlist_file.write_text("# comment\n.env.local.example\n", encoding="utf-8")
    res = cns_worktree.sync_worktree_env_allowlist(repo, wt)
    assert res["copied"] == [".env.local.example"]
    assert (wt / ".env.local.example").read_text(encoding="utf-8") == "SAFE_MODE=1\n"


# ---------------------------------------------------------------------------
# 4. Detached-HEAD, Mid-Rebase, and Squash-Merge Permutations
# ---------------------------------------------------------------------------


def test_detached_head_mid_rebase_and_squash_merge_permutations(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "merge_perm_repo")
    wt = Path(cns_worktree.spawn_worktree(repo, "EPIC_024_WKT", "S2-02", epoch=1)["worktree"])

    # Make feature commits in worktree
    (wt / "src" / "feature.py").write_text("def feat():\n    return 42\n", encoding="utf-8")
    _git(wt, "add", "src/feature.py")
    _git(wt, "commit", "-m", "add feature")
    feat_sha = _git(wt, "rev-parse", "HEAD").stdout.strip()

    # Unmerged worktree must fail both regular and fallback checks
    unmerged = cns_worktree.verify_branch_merged(repo, wt, target_branch="main")
    assert unmerged["merged"] is False
    assert unmerged["method"] == "unmerged"

    # Squash-merge into main
    _git(repo, "merge", "--squash", "eos/EPIC_024_WKT/S2-02")
    _git(repo, "commit", "-m", "squash feature into main")

    # Both Git >= 2.38 merge-tree and < 2.38 patch-id fallback verify squash merge
    sq_tree = cns_worktree.verify_branch_merged(repo, wt, target_branch="main", _force_merge_tree_unsupported=False)
    assert sq_tree["merged"] is True
    sq_fb = cns_worktree.verify_branch_merged(repo, wt, target_branch="main", _force_merge_tree_unsupported=True)
    assert sq_fb["merged"] is True

    # Detached HEAD in worktree at squash-equivalent commit still verifies clean & merged
    _git(wt, "checkout", "--detach", feat_sha)
    det_res = cns_worktree.verify_branch_merged(repo, wt, target_branch="main")
    assert det_res["merged"] is True
    assert cns_worktree.check_worktree(repo, wt, target_branch="main")["decision"] == "allow_clean_merged"

    # Simulated mid-rebase state (REBASE_HEAD / rebase-merge inside worktree gitdir) MUST block release
    git_dir = cns_worktree.resolve_git_dir(wt)
    assert git_dir is not None
    (git_dir / "REBASE_HEAD").write_text(f"{feat_sha}\n", encoding="utf-8")
    try:
        mid_rebase = cns_worktree.verify_branch_merged(repo, wt, target_branch="main")
        assert mid_rebase["merged"] is False
        assert mid_rebase["method"] == "in_progress_git_op"
        chk_rebase = cns_worktree.check_worktree(repo, wt, target_branch="main")
        assert chk_rebase["decision"] == "block_dirty_worktree"
        # Only explicit accept_worktree_override allows release
        chk_ov = cns_worktree.check_worktree(repo, wt, target_branch="main", accept_worktree_override=True)
        assert chk_ov["decision"] == "allow_accepted_override"
    finally:
        (git_dir / "REBASE_HEAD").unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 5. Secret, Host-Path & BiDi Injection in Failed Patches, Reasons & Diffstats
# ---------------------------------------------------------------------------


def test_secret_host_path_bidi_injection_in_rewind_patches_reasons_diffstats(tmp_path: Path) -> None:
    rng = random.Random(20261209 + 2)
    repo = _init_repo(tmp_path, "secret_inject_repo")
    wt = Path(cns_worktree.spawn_worktree(repo, "EPIC_024_WKT", "S2-03", epoch=1)["worktree"])
    cns_rewind.stamp_pre_claim_ref(repo, "EPIC_024_WKT", "S2-03", 1, worktree_path=wt)

    secret_tokens = [
        "sk-" + "A1b2C3d4E5f6G7h8I9j0K1L2",
        "ghp_" + "Z9y8X7w6V5u4T3s2R1q0P9o8N7m6",
        "AIza" + "SyA1B2C3D4E5F6G7H8I9J0K1L2M3N4O5P6Q",
        "AKIA" + "IOSFODNN7EXAMPLE",
    ]
    host_paths = [
        "/Users/alice/private-secrets/id_rsa",
        "/home/bob/work/secret_repo/key.txt",
        "C:\\Users\\carol\\Documents\\token.txt",
    ]
    bidi_payload = "\u202ereversed\u202c\u2066iso\u2069\x1b]52;c;QUJD\x07\U000e0041"

    # Inject sensitive file + normal file containing secrets, host paths, and BiDi
    secret_file_name = "secret_payload_file.py"
    (wt / secret_file_name).write_text(
        "\n".join([
            f"TOKEN = '{rng.choice(secret_tokens)}'",
            f"HOME_LOG = '{rng.choice(host_paths)}'",
            f"MSG = '{bidi_payload}'",
        ]) + "\n",
        encoding="utf-8",
    )
    (wt / ".env.secret").write_text("API_KEY=ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456\n", encoding="utf-8")

    verify_log = repo / ".cns-local" / "verify-S2-03.log"
    verify_log.parent.mkdir(parents=True, exist_ok=True)
    verify_log.write_text(
        f"FAIL at {host_paths[0]} with token {secret_tokens[1]} {bidi_payload}\n",
        encoding="utf-8",
    )

    # Count-only diffstat MUST contain zero filenames
    ds = cns_rewind.compute_secret_safe_diffstat(wt, base_ref="HEAD")
    assert secret_file_name not in ds["one_line"]
    assert ".env.secret" not in ds["one_line"]
    assert ds["files_changed"] >= 2

    rew = cns_rewind.rewind_worktree(
        repo,
        wt,
        "EPIC_024_WKT",
        "S2-03",
        1,
        card_claimed=True,
        reason=f"Failed at {host_paths[1]} token {secret_tokens[0]} {bidi_payload}",
        failure_category="verify_fail",
        verify_log_path=verify_log,
    )
    assert rew["ok"] is True
    arch = rew["archive"]
    neg_entry = arch["negative_memory_entry"]
    patch_text = Path(arch["patch_path"]).read_text(encoding="utf-8")
    rec_json = json.loads(Path(arch["json_path"]).read_text(encoding="utf-8"))

    # Zero raw secrets, host paths, or BiDi/ANSI/tag chars in Negative Memory or verify_log_tail or patch
    for blob in (neg_entry, patch_text, rec_json["reason"], rec_json["verify_log_tail"]):
        for tok in secret_tokens:
            assert tok not in blob
        for hp in ("/Users/alice/", "/home/bob/", "C:\\Users\\carol\\"):
            assert hp not in blob
    for ch in ("\u202e", "\u2066", "\x1b", "\U000e0041"):
        assert ch not in neg_entry
        assert ch not in rec_json["reason"]
        assert ch not in rec_json["verify_log_tail"]
    assert ".env.secret" not in neg_entry  # sensitive filename stripped from Negative Memory

    # Private card Negative Memory must never be written into tracked card Markdown
    card_md = "# S2-03\n\n## Scope\nPrivate.\n\n## History\n- created\n"
    updated_priv, changed_priv = cns_rewind.apply_negative_memory_to_card_text(
        card_md,
        {"id": "S2-03", "visibility": "private"},
        neg_entry,
    )
    assert changed_priv is False
    assert updated_priv == card_md
