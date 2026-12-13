"""End-to-end CLI & integration tests for worktree, rewind, signed-commits, top, and FinOps wiring (EPIC_024_WKT + EPIC_023_TOP)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
for _p in (FRAMEWORK, ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_config  # noqa: E402
import cns_device  # noqa: E402
import cns_orchestrator  # noqa: E402
import cns_rewind  # noqa: E402
import cns_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402

EPIC_PY = str(FRAMEWORK / "epic.py")


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if check and proc.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed in {repo}: {proc.stderr or proc.stdout}")
    return proc


def _run_cli(
    cwd: Path,
    *args: str,
    env_override: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.setdefault("CNS_VERIFY_ALLOW_SOLO", "1")
    if env_override:
        env.update(env_override)
    return subprocess.run(
        [sys.executable, EPIC_PY, *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def _setup_repo(
    tmp_path: Path,
    name: str = "cli_repo",
    *,
    extra_config: str = "",
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        ".cns-local/\n.cns-board/\n.cns-site/\n**/.cns.lock\n"
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    cfg_dir = repo / "eos"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    base_cfg = (FRAMEWORK / "cns_repo_config.yaml").read_text(encoding="utf-8")
    if extra_config:
        base_cfg = base_cfg.rstrip() + "\n" + extra_config.lstrip() + "\n"
    (cfg_dir / "cns_repo_config.yaml").write_text(base_cfg, encoding="utf-8")
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v1'\n", encoding="utf-8")

    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Worktree CLI Test Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Primary test card",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified cleanly",
    )
    epic_mod.new_card(
        ep,
        "S1-02",
        "Secondary test card",
        "S1",
        status="todo",
        owns_paths=["src/other.py"],
        acceptance="- [x] Secondary verified",
    )
    epic_mod.render_epic(ep)
    epic_mod.update_state(ep)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial commit")
    return repo, ep_dir


def test_card_worktree_path_and_orchestrator_allow_sibling_reject_outside(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path, "boundary_repo")
    sib = (tmp_path / "boundary_repo-wt-s1").resolve()
    _git(repo, "worktree", "add", str(sib), "-b", "eos/EPIC_001_TST/S1-01")
    ep = epic_mod.load_epic(ep_dir)

    assert epic_mod.card_worktree_path(ep, str(sib)) == sib
    assert cns_orchestrator._validate_worktree_path(repo, str(sib)) == sib

    outside = tmp_path / "arbitrary_outside"
    outside.mkdir()
    with pytest.raises(epic_mod.PathContainmentError, match=r"(?:outside|escapes) repository root"):
        epic_mod.card_worktree_path(ep, str(outside))
    assert cns_orchestrator._validate_worktree_path(repo, str(outside)) is None

    _git(repo, "worktree", "remove", "--force", str(sib))


def test_primary_checkout_routing_from_linked_worktree(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path, "linked_routing_repo")
    linked = (tmp_path / "linked_routing_repo-wt-ide").resolve()
    _git(repo, "worktree", "add", str(linked), "-b", "feat/ide-s1-01")

    # 1. Claim from inside linked worktree -> auto-binds worktree+branch, writes to primary _cns/, stamps pre-claim ref
    r_claim = _run_cli(linked, "claim", "S1-01", "--agent", "codex-wt", "--epic", "specs/EPIC_001_TST")
    assert r_claim.returncode == 0, r_claim.stderr
    primary_card = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md")
    linked_card = epic_mod.parse_card(linked / "specs" / "EPIC_001_TST" / "_cns" / "work" / "S1-01.md")
    assert primary_card.status == "in_progress"
    assert primary_card.opt("agent") == "codex-wt"
    assert Path(primary_card.opt("worktree")).resolve() == linked
    assert primary_card.opt("branch") == "feat/ide-s1-01"
    assert linked_card.status == "todo"
    assert cns_rewind.resolve_pre_claim_ref(repo, "EPIC_001_TST", "S1-01", epoch=1) is not None

    # 2. status from linked worktree mutates primary _cns/ only
    r_st = _run_cli(linked, "status", "S1-01", "in_progress", "--note", "from linked wt", "--epic", "specs/EPIC_001_TST")
    assert r_st.returncode == 0, r_st.stderr
    assert "from linked wt" in (ep_dir / "_cns" / "work" / "S1-01.md").read_text(encoding="utf-8")
    assert "from linked wt" not in (linked / "specs" / "EPIC_001_TST" / "_cns" / "work" / "S1-01.md").read_text(encoding="utf-8")

    # 3. verify executes in linked worktree cwd while writing receipt to primary _eos/
    cwd_probe = "import os, pathlib; pathlib.Path('.wt_probe').write_text(os.getcwd())"
    r_ver = _run_cli(linked, "verify", "S1-01", "--epic", "specs/EPIC_001_TST", "--", sys.executable, "-c", cwd_probe)
    assert r_ver.returncode == 0, r_ver.stderr
    assert (linked / ".wt_probe").is_file()
    assert not (repo / ".wt_probe").exists()
    assert (ep_dir / "evidence" / "verify-S1-01.log").is_file()
    (linked / ".wt_probe").unlink()

    # Failing verify records rework_verify_fail lifecycle event in primary ledger
    r_vfail = _run_cli(linked, "verify", "S1-01", "--epic", "specs/EPIC_001_TST", "--", sys.executable, "-c", "import sys; sys.exit(2)")
    assert r_vfail.returncode == 2
    ledger = cns_device.load_usage_ledger(repo)
    assert any(ev.get("attempt_outcome") == "rework_verify_fail" for ev in ledger.get("events") or [])

    # 4. checkpoint and validate from linked worktree operate on primary _eos/
    r_ckpt = _run_cli(linked, "checkpoint", "--epic", "specs/EPIC_001_TST")
    assert r_ckpt.returncode == 0, r_ckpt.stdout + r_ckpt.stderr
    r_val = _run_cli(linked, "validate", "--strict", "--epic", "specs/EPIC_001_TST")
    assert r_val.returncode == 0, r_val.stdout + r_val.stderr

    # 5. release --status done from linked worktree releases primary card and records verified_done
    r_rel = _run_cli(linked, "release", "S1-01", "--agent", "codex-wt", "--status", "done", "--epic", "specs/EPIC_001_TST")
    assert r_rel.returncode == 0, r_rel.stderr
    assert epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md").status == "done"
    ledger_after = cns_device.load_usage_ledger(repo)
    assert any(ev.get("attempt_outcome") == "verified_done" for ev in ledger_after.get("events") or [])

    _git(repo, "worktree", "remove", "--force", str(linked))


def test_claim_worktree_spawn_allowlist_and_squash_release_gate(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path, "spawn_gate_repo")
    (repo / ".gitignore").write_text(
        (repo / ".gitignore").read_text(encoding="utf-8") + ".env.local\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-qm", "ignore .env.local")
    (repo / ".env.local").write_text("APP_ENV=local\n", encoding="utf-8")
    (repo / ".cns-local").mkdir(parents=True, exist_ok=True)
    (repo / ".cns-local" / "worktree_env_allowlist").write_text(".env.local\n", encoding="utf-8")

    # claim --worktree from primary checkout spawns sibling worktree + syncs allowlist
    r_cl = _run_cli(repo, "claim", "S1-01", "--agent", "coder-1", "--worktree", "--epic", str(ep_dir))
    assert r_cl.returncode == 0, r_cl.stderr
    card = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md")
    wt_path = Path(card.opt("worktree")).resolve()
    branch_name = card.opt("branch")
    assert wt_path.is_dir()
    assert wt_path != repo.resolve()
    assert (wt_path / ".env.local").read_text(encoding="utf-8") == "APP_ENV=local\n"
    assert branch_name and branch_name.startswith("eos/")

    # Dirty worktree blocks release --status done
    (wt_path / "src" / "app.py").write_text("def hello():\n    return 'dirty'\n", encoding="utf-8")
    r_rel_dirty = _run_cli(repo, "release", "S1-01", "--agent", "coder-1", "--status", "done", "--epic", str(ep_dir))
    assert r_rel_dirty.returncode == 1
    assert "cannot move to done" in r_rel_dirty.stderr

    # Committed but unmerged branch still blocks release --status done
    _git(wt_path, "add", "src/app.py")
    _git(wt_path, "commit", "-qm", "feature commit")
    r_rel_unmerged = _run_cli(repo, "release", "S1-01", "--agent", "coder-1", "--status", "done", "--epic", str(ep_dir))
    assert r_rel_unmerged.returncode == 1
    assert "not merged" in r_rel_unmerged.stderr

    # Squash merge into main allows release --status done!
    _git(repo, "merge", "--squash", branch_name)
    _git(repo, "commit", "-qm", "squash merge S1-01")
    r_rel_ok = _run_cli(repo, "release", "S1-01", "--agent", "coder-1", "--status", "done", "--epic", str(ep_dir))
    assert r_rel_ok.returncode == 0, r_rel_ok.stderr
    assert epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md").status == "done"

    # --accept-worktree override allows dirty/unmerged release with recorded reason
    wt2 = (tmp_path / "spawn_gate_repo-wt-s1-02").resolve()
    _git(repo, "worktree", "add", str(wt2), "-b", "feat/s1-02")
    assert _run_cli(repo, "claim", "S1-02", "--agent", "coder-2", "--worktree", str(wt2), "--epic", str(ep_dir)).returncode == 0
    (wt2 / "src" / "app.py").write_text("def hello():\n    return 'wip'\n", encoding="utf-8")
    r_acc = _run_cli(
        repo,
        "release",
        "S1-02",
        "--agent",
        "coder-2",
        "--status",
        "done",
        "--accept-worktree",
        "intentionally keeping wip branch",
        "--epic",
        str(ep_dir),
    )
    assert r_acc.returncode == 0, r_acc.stderr
    assert "intentionally keeping wip branch" in (ep_dir / "_cns" / "work" / "S1-02.md").read_text(encoding="utf-8")

    _git(repo, "worktree", "remove", "--force", str(wt_path))
    _git(repo, "worktree", "remove", "--force", str(wt2))


def test_worktree_subcommands_list_spawn_bind_check_gc(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path, "wt_sub_repo")

    r_sp = _run_cli(repo, "worktree", "spawn", "S1-01", "--epic", str(ep_dir), "--bind", "--json")
    assert r_sp.returncode == 0, r_sp.stderr
    sp_data = json.loads(r_sp.stdout)
    wt1 = Path(sp_data["worktree"]).resolve()
    assert wt1.is_dir()

    r_ls = _run_cli(repo, "worktree", "list", "--repo", str(repo), "--json")
    assert r_ls.returncode == 0, r_ls.stderr
    ls_data = json.loads(r_ls.stdout)
    assert ls_data["count"] == 2

    # Clean & at-HEAD -> check returns 0
    r_ck_ok = _run_cli(repo, "worktree", "check", "--card", "S1-01", "--epic", str(ep_dir), "--json")
    assert r_ck_ok.returncode == 0, r_ck_ok.stderr
    assert json.loads(r_ck_ok.stdout)["decision"] == "allow_clean_merged"

    # Unmerged dirty -> check returns 1
    (wt1 / "src" / "app.py").write_text("dirty\n", encoding="utf-8")
    r_ck_bad = _run_cli(repo, "worktree", "check", "--card", "S1-01", "--epic", str(ep_dir), "--json")
    assert r_ck_bad.returncode == 1
    assert json.loads(r_ck_bad.stdout)["decision"] == "block_dirty_worktree"

    # Reset wt1 clean and mark S1-01 done so gc sees it eligible
    _git(wt1, "checkout", "--", "src/app.py")
    assert _run_cli(repo, "status", "S1-01", "done", "--note", "done", "--epic", str(ep_dir)).returncode == 0

    # Dry-run default on gc keeps worktree
    r_gc_dry = _run_cli(repo, "worktree", "gc", "--repo", str(repo), "--json")
    assert r_gc_dry.returncode == 0, r_gc_dry.stderr
    gc_dry = json.loads(r_gc_dry.stdout)
    assert len(gc_dry["eligible"]) == 1
    assert gc_dry["removed"] == []
    assert wt1.is_dir()

    # --confirm removes eligible clean merged worktree
    r_gc_yes = _run_cli(repo, "worktree", "gc", "--repo", str(repo), "--confirm", "--json")
    assert r_gc_yes.returncode == 0, r_gc_yes.stderr
    gc_yes = json.loads(r_gc_yes.stdout)
    assert len(gc_yes["removed"]) == 1
    assert not wt1.exists()

    # worktree bind auto from inside linked worktree
    wt2 = (tmp_path / "wt_sub_repo-wt-bind").resolve()
    _git(repo, "worktree", "add", str(wt2), "-b", "feat/bind-s1-02")
    r_bd = _run_cli(wt2, "worktree", "bind", "S1-02", "auto", "--epic", "specs/EPIC_001_TST", "--json")
    assert r_bd.returncode == 0, r_bd.stderr
    assert Path(epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-02.md").opt("worktree")).resolve() == wt2
    _git(repo, "worktree", "remove", "--force", str(wt2))


def test_rewind_roundtrip_and_private_isolation_and_secret_safe_diffstat(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path, "rewind_repo")
    # Claim S1-01 with sibling worktree
    assert _run_cli(repo, "claim", "S1-01", "--agent", "worker-1", "--worktree", "--epic", str(ep_dir)).returncode == 0
    card = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md")
    wt1 = Path(card.opt("worktree")).resolve()

    # Write tracked change + untracked secret .env + failing verify log + fake stale evidence_hashes
    (wt1 / "src" / "app.py").write_text("def hello():\n    return 'broken'\n", encoding="utf-8")
    (wt1 / ".env").write_text("OPENAI_API_KEY=sk-secret1234567890abcdef123456\n", encoding="utf-8")
    _run_cli(wt1, "verify", "S1-01", "--epic", "specs/EPIC_001_TST", "--", sys.executable, "-c", "print('verify failed'); import sys; sys.exit(1)")
    verify_log = ep_dir / "evidence" / "verify-S1-01.log"
    assert verify_log.is_file()

    # Rewind S1-01
    r_rw = _run_cli(
        repo,
        "rewind",
        "S1-01",
        "--reason",
        "bad API_KEY sk-secret1234567890abcdef123456 on approach",
        "--failure-category",
        "test_failure",
        "--epic",
        str(ep_dir),
        "--json",
    )
    assert r_rw.returncode == 0, r_rw.stderr
    rw = json.loads(r_rw.stdout)
    assert rw["ok"] is True
    assert rw["new_status"] == "todo"
    assert rw["rewound_at_epoch"] == 1
    assert rw["claim_epoch"] == 2
    assert rw["archived"] is True
    assert rw["reset"] is True
    assert rw["negative_memory_injected"] is True
    assert rw["verify_receipt_invalidated"] is True
    assert rw["diffstat"].startswith("diffstat: ")

    # Worktree was reset cleanly (.env removed, src/app.py restored)
    assert not (wt1 / ".env").exists()
    assert "'v1'" in (wt1 / "src" / "app.py").read_text(encoding="utf-8")

    # Card markdown updated cleanly, validate --strict passes, ZERO secret values or .env filename in History/card
    card_txt = (ep_dir / "_cns" / "work" / "S1-01.md").read_text(encoding="utf-8")
    rw_card = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md")
    assert rw_card.status == "todo"
    assert rw_card.opt("agent") is None
    assert rw_card.opt("started") is None
    assert rw_card.opt("rewound_at_epoch") == "1"
    assert rw_card.meta.get("claim_epoch") == 2
    assert "## Prior Attempt Summary (Do Not Repeat)" in card_txt
    assert "sk-secret1234567890" not in card_txt
    hist_line = [ln for ln in card_txt.splitlines() if "rewound by" in ln][-1]
    assert "diffstat:" in hist_line
    assert ".env" not in hist_line
    assert "src/app.py" not in hist_line
    assert "sk-secret" not in verify_log.read_text(encoding="utf-8")
    assert "INVALIDATED_BY_REWIND" in verify_log.read_text(encoding="utf-8")

    r_val = _run_cli(repo, "validate", "--strict", "--epic", str(ep_dir))
    assert r_val.returncode == 0, r_val.stdout + r_val.stderr
    ledger = cns_device.load_usage_ledger(repo)
    assert any(ev.get("attempt_outcome") == "rework_rewind" for ev in ledger.get("events") or [])

    # Private card test: Negative Memory must NOT leak into committed card markdown, only local attempts + brief
    ep = epic_mod.load_epic(ep_dir)
    c2_path = ep_dir / "_cns" / "work" / "S1-02.md"
    c2_txt = c2_path.read_text(encoding="utf-8")
    lines2 = c2_txt.splitlines()
    _fm2, _b2, fm_end2 = epic_mod.split_front_matter(c2_txt)
    epic_mod.set_front_matter(lines2, fm_end2, {"visibility": "private"}, c2_path.name)
    epic_mod.atomic_write_text(c2_path, "\n".join(lines2) + "\n", encoding="utf-8")

    assert _run_cli(repo, "claim", "S1-02", "--agent", "worker-2", "--worktree", "--epic", str(ep_dir)).returncode == 0
    wt2 = Path(epic_mod.parse_card(c2_path).opt("worktree")).resolve()
    (wt2 / "src" / "app.py").write_text("private failed attempt\n", encoding="utf-8")
    r_rw2 = _run_cli(repo, "rewind", "S1-02", "--reason", "private failure note", "--epic", str(ep_dir), "--json")
    assert r_rw2.returncode == 0, r_rw2.stderr
    rw2 = json.loads(r_rw2.stdout)
    assert rw2["private_card"] is True
    assert rw2["negative_memory_injected"] is False
    assert "## Prior Attempt Summary (Do Not Repeat)" not in c2_path.read_text(encoding="utf-8")

    # Brief still surfaces local Negative Memory
    r_brief = _run_cli(repo, "brief", "S1-02", "--epic", str(ep_dir))
    assert r_brief.returncode == 0, r_brief.stderr
    assert "## Prior Attempt Summary (Do Not Repeat)" in r_brief.stdout
    assert "private failure note" in r_brief.stdout

    _git(repo, "worktree", "remove", "--force", str(wt1))
    _git(repo, "worktree", "remove", "--force", str(wt2))


def test_reclaim_appends_count_only_diffstat_without_filenames(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path, "reclaim_ds_repo")
    assert _run_cli(repo, "claim", "S1-01", "--agent", "stalled-bot", "--worktree", "--epic", str(ep_dir)).returncode == 0
    wt1 = Path(epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md").opt("worktree")).resolve()
    (wt1 / "src" / "app.py").write_text("edited line\n", encoding="utf-8")
    (wt1 / ".env").write_text("SECRET_TOKEN=xyz\n", encoding="utf-8")

    r_rec = _run_cli(
        repo,
        "reclaim",
        "S1-01",
        "--force",
        "--by",
        "owner",
        "--reason",
        "worker crashed",
        "--epic",
        str(ep_dir),
        "--json",
    )
    assert r_rec.returncode == 0, r_rec.stderr
    rec = json.loads(r_rec.stdout)
    assert rec["diffstat"] and rec["diffstat"].startswith("diffstat: ")
    assert ".env" not in rec["diffstat"]
    assert "src/app.py" not in rec["diffstat"]

    card_txt = (ep_dir / "_cns" / "work" / "S1-01.md").read_text(encoding="utf-8")
    hist_line = [ln for ln in card_txt.splitlines() if "reclaimed by owner" in ln][-1]
    assert "diffstat:" in hist_line
    assert ".env" not in hist_line
    assert "src/app.py" not in hist_line
    ledger = cns_device.load_usage_ledger(repo)
    assert any(ev.get("attempt_outcome") == "rework_reclaim" for ev in ledger.get("events") or [])

    _git(repo, "worktree", "remove", "--force", str(wt1))


def test_opt_in_require_signed_commits_release_validate_and_check_pr(tmp_path: Path) -> None:
    ssh_keygen = shutil.which("ssh-keygen")
    if not ssh_keygen:
        pytest.skip("ssh-keygen not available")

    repo, ep_dir = _setup_repo(
        tmp_path,
        "sig_cli_repo",
        extra_config="modules:\n  github_bridge: true\nsecurity:\n  require_signed_commits: true\n",
    )
    key_path = tmp_path / "signing_key"
    subprocess.run([ssh_keygen, "-t", "ed25519", "-N", "", "-f", str(key_path)], check=True, capture_output=True)
    pub = (tmp_path / "signing_key.pub").read_text(encoding="utf-8").strip()
    allowed = tmp_path / "allowed_signers"
    allowed.write_text(f"tester@example.com {pub}\n", encoding="utf-8")
    _git(repo, "config", "gpg.format", "ssh")
    _git(repo, "config", "user.signingkey", str(key_path))
    _git(repo, "config", "gpg.ssh.allowedSignersFile", str(allowed))
    _git(repo, "commit", "--amend", "-S", "--no-edit", "-q")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # Unsigned commit on branch blocks release --status done when require_signed_commits: true
    wt1 = (tmp_path / "sig_cli_repo-wt-s1").resolve()
    _git(repo, "worktree", "add", str(wt1), "-b", "feat/sig-s1-01")
    assert _run_cli(repo, "claim", "S1-01", "--agent", "sig-coder", "--worktree", str(wt1), "--epic", str(ep_dir)).returncode == 0
    (wt1 / "src" / "app.py").write_text("unsigned work\n", encoding="utf-8")
    _git(wt1, "add", "src/app.py")
    _git(wt1, "commit", "--no-gpg-sign", "-qm", "unsigned commit")
    _git(repo, "merge", "--squash", "feat/sig-s1-01")
    _git(repo, "commit", "-S", "-qm", "squash signed")

    r_rel_fail = _run_cli(repo, "release", "S1-01", "--agent", "sig-coder", "--status", "done", "--epic", str(ep_dir))
    assert r_rel_fail.returncode == 1
    assert "require_signed_commits" in r_rel_fail.stderr

    # Replace branch tip with SSH-signed commit -> release succeeds
    (wt1 / "src" / "app.py").write_text("signed work\n", encoding="utf-8")
    _git(wt1, "add", "src/app.py")
    _git(wt1, "commit", "-S", "-qm", "signed feature commit")
    _git(repo, "merge", "--squash", "-X", "theirs", "feat/sig-s1-01")
    _git(repo, "commit", "-S", "-qm", "squash signed v2")

    r_rel_ok = _run_cli(repo, "release", "S1-01", "--agent", "sig-coder", "--status", "done", "--epic", str(ep_dir))
    assert r_rel_ok.returncode == 0, r_rel_ok.stderr

    # check-pr --strict --require-signed-commits & gh check-pr fail on unsigned base..HEAD if unsigned commit present
    r_pr_fail = _run_cli(
        repo,
        "check-pr",
        "--epic",
        str(ep_dir),
        "--base",
        base_sha,
        "--head",
        "feat/sig-s1-01",
        "--strict",
        "--require-signed-commits",
        "--format",
        "json",
    )
    assert r_pr_fail.returncode == 1
    assert json.loads(r_pr_fail.stdout)["signed_commits"]["ok"] is False

    r_gh_fail = _run_cli(
        repo,
        "gh",
        "check-pr",
        "--repo",
        str(repo),
        "--epic",
        str(ep_dir),
        "--base",
        base_sha,
        "--head",
        "feat/sig-s1-01",
        "--strict",
        "--require-signed-commits",
        "--format",
        "json",
    )
    assert r_gh_fail.returncode == 1
    assert json.loads(r_gh_fail.stdout)["signed_commits"]["ok"] is False

    # Unsigned commit touching DECISIONS.md causes validate --strict to fail closed
    dec_path = ep_dir / "_cns" / "DECISIONS.md"
    dec_txt = dec_path.read_text(encoding="utf-8") + "\n## D-20261208-01 — Unsigned change\n\n- **Date/time (ET):** 2026-12-08 10:00\n- **By:** Tester\n- **Decision:** Test signed decisions.\n- **Verbatim:** > \"Signed only.\"\n- **Rationale:** Testing.\n- **Supersedes:** none\n- **Source:** test\n"
    dec_path.write_text(dec_txt, encoding="utf-8")
    assert _run_cli(repo, "render", "--epic", str(ep_dir)).returncode == 0
    assert _run_cli(repo, "state", "--epic", str(ep_dir)).returncode == 0
    _git(repo, "add", "-A")
    _git(repo, "commit", "--no-gpg-sign", "-qm", "unsigned DECISIONS update")

    r_val_fail = _run_cli(repo, "validate", "--strict", "--epic", str(ep_dir))
    assert r_val_fail.returncode == 1
    combined_val_out = (r_val_fail.stdout + "\n" + r_val_fail.stderr).lower()
    assert "unsigned" in combined_val_out or "signature" in combined_val_out

    # Amend DECISIONS commit to be signed -> validate --strict passes
    _git(repo, "commit", "--amend", "-S", "--no-edit", "-q")
    r_val_ok = _run_cli(repo, "validate", "--strict", "--epic", str(ep_dir))
    assert r_val_ok.returncode == 0, r_val_ok.stdout + r_val_ok.stderr

    _git(repo, "worktree", "remove", "--force", str(wt1))


def test_top_and_finops_usage_cli_subcommands(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path, "top_finops_repo")

    r_rec = _run_cli(
        repo,
        "usage",
        "record",
        "--repo",
        str(repo),
        "--epic",
        str(ep_dir),
        "--card",
        "S1-01",
        "--tool",
        "claude",
        "--model",
        "claude-sonnet-4-5",
        "--input-tokens",
        "1200",
        "--output-tokens",
        "300",
        "--wall-seconds",
        "12.5",
        "--stage",
        "implement",
        "--outcome",
        "verified_done",
        "--json",
    )
    assert r_rec.returncode == 0, r_rec.stderr
    rec_data = json.loads(r_rec.stdout)
    ev = rec_data["event"]
    assert ev["tokens"] == 1500
    assert ev["tool"] == "claude"
    assert ev["model_family"] == "anthropic_claude"
    assert ev["attempt_outcome"] == "verified_done"
    assert ev["cost_usd"] > 0

    fake_home = tmp_path / "fake_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    site_pkgs = next(
        (p for p in sys.path if "site-packages" in p and Path(p).is_dir()),
        "",
    )
    ingest_env = {"HOME": str(fake_home)}
    if site_pkgs:
        ingest_env["PYTHONPATH"] = site_pkgs
    r_ing = _run_cli(
        repo,
        "usage",
        "ingest",
        "--repo",
        str(repo),
        "--tool",
        "all",
        "--dry-run",
        "--json",
        env_override=ingest_env,
    )
    assert r_ing.returncode == 0, r_ing.stderr
    ing = json.loads(r_ing.stdout)
    assert ing["dry_run"] is True

    r_lb = _run_cli(repo, "usage", "leaderboard", "--repo", str(repo), "--epic", str(ep_dir), "--share-card", "--json")
    assert r_lb.returncode == 0, r_lb.stderr
    lb = json.loads(r_lb.stdout)
    assert "share_card" in lb and "leaderboard" in lb
    assert lb["leaderboard"]["rows"]

    r_top_json = _run_cli(repo, "top", "--repo", str(repo), "--once", "--json")
    assert r_top_json.returncode == 0, r_top_json.stderr
    snap = json.loads(r_top_json.stdout)
    assert "active_fleet" in snap and "usage_24h" in snap and "leaderboard" in snap

    r_top_sl = _run_cli(repo, "top", "--repo", str(repo), "--status-line")
    assert r_top_sl.returncode == 0, r_top_sl.stderr
    assert r_top_sl.stdout.strip()

    # Regression (Finding #4): non-JSON `usage ingest` & `usage leaderboard` output must read real keys
    r_ing_txt = _run_cli(
        repo,
        "usage",
        "ingest",
        "--repo",
        str(repo),
        "--tool",
        "all",
        "--dry-run",
        env_override=ingest_env,
    )
    assert r_ing_txt.returncode == 0, r_ing_txt.stderr
    assert "scanned=" in r_ing_txt.stdout
    assert "ingested=" in r_ing_txt.stdout
    assert "skipped_duplicates=" in r_ing_txt.stdout

    # Add an unattributed event (first_pass_verify_rate is None -> formatted as n/a)
    _run_cli(
        repo,
        "usage",
        "record",
        "--repo",
        str(repo),
        "--tool",
        "codex",
        "--model",
        "gpt-5-codex",
        "--input-tokens",
        "500",
        "--output-tokens",
        "100",
    )
    r_lb_txt = _run_cli(repo, "usage", "leaderboard", "--repo", str(repo))
    assert r_lb_txt.returncode == 0, r_lb_txt.stderr
    assert "SwarmCNS FinOps Leaderboard" in r_lb_txt.stdout
    assert "verified_cards=" in r_lb_txt.stdout
    assert "verified_cost=$" in r_lb_txt.stdout
    assert "rework_cost=$" in r_lb_txt.stdout
    assert "unattributed_cost=$" in r_lb_txt.stdout
    assert "first_pass=n/a" in r_lb_txt.stdout


def test_card_worktree_problems_honors_non_main_default_target(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        "develop_target_repo",
        extra_config="worktree:\n  enabled: true\n  default_target: develop\n",
    )
    _git(repo, "checkout", "-b", "develop")
    (repo / "README.md").write_text("# Develop base\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-qm", "develop base")

    r_cl = _run_cli(repo, "claim", "S1-01", "--agent", "dev-1", "--worktree", "--epic", str(ep_dir))
    assert r_cl.returncode == 0, r_cl.stderr
    ep = epic_mod.load_epic(ep_dir)
    card = epic_mod.parse_card(ep.work / "S1-01.md")
    wt_path = Path(card.opt("worktree")).resolve()
    branch = card.opt("branch")
    assert branch

    (wt_path / "src" / "app.py").write_text("def hello():\n    return 'on-develop'\n", encoding="utf-8")
    _git(wt_path, "add", "src/app.py")
    _git(wt_path, "commit", "-qm", "feature for develop")

    # Before merging into develop, card_worktree_problems blocks
    problems_before = epic_mod.card_worktree_problems(ep, str(wt_path))
    assert problems_before

    # Merge into develop (NOT main); card_worktree_problems must honor worktree.default_target: develop
    _git(repo, "merge", "--no-ff", branch, "-m", "merge into develop")
    problems_after = epic_mod.card_worktree_problems(ep, str(wt_path))
    assert problems_after == []

    r_rel = _run_cli(repo, "release", "S1-01", "--agent", "dev-1", "--status", "done", "--epic", str(ep_dir))
    assert r_rel.returncode == 0, r_rel.stderr
    assert epic_mod.parse_card(ep.work / "S1-01.md").status == "done"

    _git(repo, "worktree", "remove", "--force", str(wt_path))


def test_release_and_status_persist_skeptic_by_when_auto_on_done_disabled(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        "persist_skeptic_repo",
        extra_config="skeptic:\n  auto_on_done: false\n  require_different_agent: true\n  require_different_model_family: false\n",
    )
    ep = epic_mod.load_epic(ep_dir)

    # 1. release --status done --skeptic-by --auditor-model-family persists frontmatter even with auto_on_done: false
    assert _run_cli(repo, "claim", "S1-01", "--agent", "claude-writer", "--epic", str(ep_dir)).returncode == 0
    r_rel = _run_cli(
        repo,
        "release",
        "S1-01",
        "--agent",
        "claude-writer",
        "--status",
        "done",
        "--skeptic-by",
        "gemini-auditor",
        "--auditor-model-family",
        "google_gemini",
        "--epic",
        str(ep_dir),
    )
    assert r_rel.returncode == 0, r_rel.stderr
    c1 = epic_mod.parse_card(ep.work / "S1-01.md")
    assert c1.opt("skeptic_by") == "gemini-auditor"
    assert c1.opt("auditor_model_family") == "google_gemini"

    # 2. status done --skeptic-by --auditor-model-family also persists onto frontmatter
    r_st = _run_cli(
        repo,
        "status",
        "S1-02",
        "done",
        "--note",
        "Done with auditor",
        "--agent",
        "codex-writer",
        "--skeptic-by",
        "claude-auditor",
        "--auditor-model-family",
        "anthropic_claude",
        "--epic",
        str(ep_dir),
    )
    assert r_st.returncode == 0, r_st.stderr
    c2 = epic_mod.parse_card(ep.work / "S1-02.md")
    assert c2.opt("skeptic_by") == "claude-auditor"
    assert c2.opt("auditor_model_family") == "anthropic_claude"

    # Strict schema validation must accept skeptic_by frontmatter cleanly
    assert _run_cli(repo, "render", "--epic", str(ep_dir)).returncode == 0
    assert _run_cli(repo, "state", "--epic", str(ep_dir)).returncode == 0
    r_val = _run_cli(repo, "validate", "--strict", "--epic", str(ep_dir))
    assert r_val.returncode == 0, r_val.stdout + r_val.stderr


def test_rewind_primary_reset_preserves_uncommitted_claim_epoch(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(tmp_path, "primary_rewind_epoch_repo")
    # Claim directly on primary checkout WITHOUT committing _eos/work/S1-01.md
    assert _run_cli(repo, "claim", "S1-01", "--agent", "coder-primary", "--epic", str(ep_dir)).returncode == 0
    (repo / "src" / "app.py").write_text("def hello():\n    return 'broken'\n", encoding="utf-8")

    r_rw = _run_cli(
        repo,
        "rewind",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--reason",
        "Primary reset keeps claim_epoch",
        "--allow-primary-reset",
        "--json",
    )
    assert r_rw.returncode == 0, r_rw.stderr
    rw = json.loads(r_rw.stdout)
    assert rw["claim_epoch"] == 2
    assert rw["rewound_at_epoch"] == 1
    assert "return 'v1'" in (repo / "src" / "app.py").read_text(encoding="utf-8")
    c = epic_mod.parse_card(ep_dir / "_cns" / "work" / "S1-01.md")
    assert c.status == "todo"
    assert epic_mod.card_claim_epoch(c) == 2
