"""Integration tests for EPIC_021_PRF S1-02 (stale/HEAD drift) & EPIC_022_ONB S1-03 (CLI/uvx/upgrade)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import eos_pkg  # noqa: E402
import epic  # noqa: E402
import install as install_mod  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _init_git_repo(repo: Path, *, name: str = "sample-proj") -> None:
    repo.mkdir(parents=True, exist_ok=True)
    assert _git(repo, "init", "-b", "main").returncode == 0
    assert _git(repo, "config", "user.email", "dev@example.com").returncode == 0
    assert _git(repo, "config", "user.name", "Dev").returncode == 0
    (repo / "README.md").write_text(f"# {name}\n\n- [ ] Ship feature X\n", encoding="utf-8")
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    (repo / "src" / "other.py").write_text("def other():\n    return 2\n", encoding="utf-8")
    assert _git(repo, "add", "README.md", "src/app.py", "src/other.py").returncode == 0
    assert _git(repo, "commit", "-m", "chore: initial commit").returncode == 0


def _run_cli(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(FRAMEWORK_DIR / "epic.py"), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )


def test_legacy_init_and_init_epic_compatibility(tmp_path: Path) -> None:
    target = tmp_path / "EPIC_999_TST"
    res = _run_cli(
        tmp_path,
        "init",
        "--epic",
        str(target),
        "--id",
        "EPIC_999_TST",
        "--title",
        "Legacy Bootstrap",
    )
    assert res.returncode == 0, res.stderr
    assert (target / "_eos" / "EPIC.md").is_file()
    assert (target / "_eos" / "STATE.md").is_file()

    # Passing --id without --epic fails closed (exit 2)
    bad = _run_cli(tmp_path, "init", "--id", "EPIC_999_BAD", "--title", "Missing Epic")
    assert bad.returncode == 2

    # Explicit init-epic alias works identically
    target2 = tmp_path / "EPIC_998_ALS"
    res2 = _run_cli(
        tmp_path,
        "init-epic",
        "--epic",
        str(target2),
        "--id",
        "EPIC_998_ALS",
        "--title",
        "Alias Bootstrap",
        "--light",
    )
    assert res2.returncode == 0, res2.stderr
    assert (target2 / "_eos" / "EPIC.md").is_file()


def test_eos_pkg_init_replay_and_wheel_bundling(tmp_path: Path) -> None:
    instr_dir = eos_pkg.resolve_instructions_dir()
    assert instr_dir.is_dir()
    assert (instr_dir / "EOS_AGENT_RULES.md").is_file()
    assert (instr_dir / "EPIC_DEVELOPMENT_DISCIPLINE.md").is_file()
    assert (instr_dir / "AGENTS.example.md").is_file()

    pyproject_txt = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"instructions" = "eos_pkg/_instructions"' in pyproject_txt

    repo = tmp_path / "onboard_repo"
    _init_git_repo(repo)
    (repo / "AGENTS.md").write_text("# Custom Project Rules\n\nKeep me intact.\n", encoding="utf-8")

    # 1. Dry-run via eos_pkg.main() leaves repo untouched
    rc_dry = eos_pkg.main(["init", "--repo", str(repo), "--dry-run", "--json"])
    assert rc_dry == 0
    assert not (repo / "eos").exists()

    # 2. Apply via eos_pkg.main() (--yes --no-open)
    rc_apply = eos_pkg.main(["init", "--repo", str(repo), "--yes", "--no-open", "--json"])
    assert rc_apply == 0
    assert (repo / "eos" / "epic.py").is_file()
    assert (repo / "eos" / "eos_proof.py").is_file()
    assert (repo / "eos" / "eos_clients.py").is_file()
    assert (repo / "eos" / "eos_init.py").is_file()
    assert (repo / "eos" / "eos_replay.py").is_file()
    assert (repo / "eos" / "site_assets" / "replay.html").is_file()
    assert (repo / "eos" / "EOS_MANIFEST.json").is_file()
    assert "Keep me intact." in (repo / "AGENTS.md").read_text(encoding="utf-8")

    # 3. install.py --upgrade upgrades an eos init-bootstrapped repo with ZERO drift!
    up_res = install_mod.upgrade(repo)
    assert up_res["manifest"].is_file()
    assert "eos_repo_config.yaml" in up_res["preserved"]

    # 4. Replay CLI via eos_pkg.main() generates HTML & 1200x630 SVG
    html_out = tmp_path / "out" / "build-replay.html"
    svg_out = tmp_path / "out" / "build-replay.svg"
    rc_rpl = eos_pkg.main(
        [
            "replay",
            "--repo",
            str(repo),
            "--out",
            str(html_out),
            "--svg-out",
            str(svg_out),
            "--theme",
            "dark",
            "--json",
        ]
    )
    assert rc_rpl == 0
    assert html_out.is_file()
    assert svg_out.is_file()
    assert "<svg" in svg_out.read_text(encoding="utf-8")
    assert "<!doctype html>" in html_out.read_text(encoding="utf-8").lower()

    # 5. Uninstall reversibly removes EOS markers and runtime while keeping specs/
    rc_un = eos_pkg.main(["init", "--repo", str(repo), "--uninstall", "--json"])
    assert rc_un == 0
    assert not (repo / "eos" / "epic.py").exists()
    assert "Keep me intact." in (repo / "AGENTS.md").read_text(encoding="utf-8")
    assert (repo / "specs" / "EOS_HOME.md").is_file()


def test_xray_and_onboard_aliases(tmp_path: Path) -> None:
    repo = tmp_path / "alias_repo"
    _init_git_repo(repo)
    res_xray = _run_cli(repo, "xray", "--repo", str(repo), "--json")
    assert res_xray.returncode == 0, res_xray.stderr
    parsed = json.loads(res_xray.stdout)
    assert parsed["status"] == "dry_run"
    assert not (repo / "eos").exists()

    res_onb = _run_cli(repo, "onboard", "--repo", str(repo), "--yes", "--no-open", "--json")
    assert res_onb.returncode == 0, res_onb.stderr
    assert json.loads(res_onb.stdout)["status"] == "applied"
    assert (repo / "eos" / "epic.py").is_file()


def test_stale_tracked_only_catches_gitignored_verify_receipts(tmp_path: Path) -> None:
    repo = tmp_path / "stale_ci_repo"
    _init_git_repo(repo)
    (repo / ".gitignore").write_text("specs/**/evidence/verify-*.log\nignored_local/\n", encoding="utf-8")
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: stale-ci\napproval_authority: Owner\ntool_path: eos/epic.py\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_CIR"
    epic.init_epic(ep_dir, "EPIC_001_CIR", "CI Receipt Test")
    ep = epic.load_epic(ep_dir)
    epic.new_card(
        ep,
        "S1-01",
        "Card with gitignored verify receipt",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        [],
        "Run verification.",
        owns_paths=["src/app.py"],
        status="todo",
    )
    epic.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('pass')"], agent="dev-1")
    epic.release_card(ep, "S1-01", status="done", agent=None, force=True, note="Done")

    # Simulate CI checkout where gitignored verify-S1-01.log does NOT exist on disk
    receipt_file = ep_dir / "evidence" / "verify-S1-01.log"
    assert receipt_file.is_file()
    receipt_file.unlink()

    # Plain --tracked-only (legacy default without --require-hashes / --require-committed-receipts) skips gitignored path
    res_legacy = _run_cli(repo, "stale", "--repo", str(repo), "--tracked-only", "--strict")
    assert res_legacy.returncode == 0, res_legacy.stdout

    # --tracked-only --require-hashes MUST flag the missing gitignored verify-*.log!
    res_req_h = _run_cli(repo, "stale", "--repo", str(repo), "--tracked-only", "--require-hashes", "--strict", "--json")
    assert res_req_h.returncode == 1
    data_h = json.loads(res_req_h.stdout)
    assert data_h["count"] == 1
    assert any("gitignored/untracked verification receipt" in r for r in data_h["items"][0]["reasons"])

    # --tracked-only --require-committed-receipts MUST also flag it!
    res_req_c = _run_cli(
        repo,
        "stale",
        "--repo",
        str(repo),
        "--tracked-only",
        "--require-committed-receipts",
        "--strict",
        "--json",
    )
    assert res_req_c.returncode == 1
    data_c = json.loads(res_req_c.stdout)
    assert data_c["count"] == 1


def test_check_receipt_head_drift_and_stale_require_git_head_fresh(tmp_path: Path) -> None:
    repo = tmp_path / "head_drift_repo"
    _init_git_repo(repo)
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: head-drift\napproval_authority: Owner\ntool_path: eos/epic.py\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_DRF"
    epic.init_epic(ep_dir, "EPIC_001_DRF", "Head Drift Test")
    ep = epic.load_epic(ep_dir)
    epic.new_card(
        ep,
        "S1-01",
        "Owned module verification",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        [],
        "Verify src/app.py.",
        owns_paths=["src/app.py"],
        status="todo",
    )
    epic.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('pass')"], agent="dev-1")
    epic.release_card(ep, "S1-01", status="done", agent=None, force=True, note="Verified")

    card = epic.parse_card(ep.work / "S1-01.md")
    drift_clean = epic.check_receipt_head_drift(ep, card, repo_root=repo)
    assert drift_clean["checked"] is True
    assert drift_clean["drifted"] is False

    # Commit modifying UNRELATED file (src/other.py) -> NOT drifted
    (repo / "src" / "other.py").write_text("def other():\n    return 99\n", encoding="utf-8")
    assert _git(repo, "add", "src/other.py").returncode == 0
    assert _git(repo, "commit", "-m", "chore: edit other file").returncode == 0

    assert epic.check_receipt_head_drift(ep, card, repo_root=repo)["drifted"] is False
    assert _run_cli(repo, "stale", "--repo", str(repo), "--require-git-head-fresh", "--strict").returncode == 0

    # Commit modifying OWNED file (src/app.py) AFTER verify -> DRIFTED!
    (repo / "src" / "app.py").write_text("def run():\n    return 42\n", encoding="utf-8")
    assert _git(repo, "add", "src/app.py").returncode == 0
    assert _git(repo, "commit", "-m", "fix: post-verify edit to app.py").returncode == 0

    drift_bad = epic.check_receipt_head_drift(ep, card, repo_root=repo)
    assert drift_bad["drifted"] is True
    assert drift_bad["drifted_files"] == ["src/app.py"]

    res_stale = _run_cli(
        repo,
        "stale",
        "--repo",
        str(repo),
        "--require-git-head-fresh",
        "--strict",
        "--json",
    )
    assert res_stale.returncode == 1
    stale_json = json.loads(res_stale.stdout)
    assert stale_json["count"] == 1
    assert any("post-verify Git HEAD drift" in r for r in stale_json["items"][0]["reasons"])
