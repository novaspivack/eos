"""Integration tests for EPIC_021_PRF S1-02 (stale/HEAD drift) & EPIC_022_ONB S1-03 (CLI/uvx/upgrade)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import swarmcns_pkg  # noqa: E402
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
    assert (target / "_cns" / "EPIC.md").is_file()
    assert (target / "_cns" / "STATE.md").is_file()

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
    assert (target2 / "_cns" / "EPIC.md").is_file()


def test_swarmcns_pkg_init_replay_and_wheel_bundling(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", sys.path[:])
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_PACKAGE_INSTALL", raising=False)

    instr_dir = swarmcns_pkg.resolve_instructions_dir()
    assert instr_dir.is_dir()
    assert (instr_dir / "CNS_AGENT_RULES.md").is_file()
    assert (instr_dir / "EPIC_DEVELOPMENT_DISCIPLINE.md").is_file()
    assert (instr_dir / "AGENTS.example.md").is_file()

    pyproject_txt = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"instructions" = "swarmcns_pkg/_instructions"' in pyproject_txt

    repo = tmp_path / "onboard_repo"
    _init_git_repo(repo)
    (repo / "AGENTS.md").write_text("# Custom Project Rules\n\nKeep me intact.\n", encoding="utf-8")

    # 1. Dry-run via swarmcns_pkg.main() leaves repo untouched
    rc_dry = swarmcns_pkg.main(["init", "--repo", str(repo), "--dry-run", "--json"])
    assert rc_dry == 0
    assert not (repo / "cns").exists()

    # 2. Apply via swarmcns_pkg.main() (--yes --no-open)
    rc_apply = swarmcns_pkg.main(["init", "--repo", str(repo), "--yes", "--no-open", "--json"])
    assert rc_apply == 0
    assert (repo / "cns" / "epic.py").is_file()
    assert (repo / "cns" / "cns_proof.py").is_file()
    assert (repo / "cns" / "cns_clients.py").is_file()
    assert (repo / "cns" / "cns_init.py").is_file()
    assert (repo / "cns" / "cns_replay.py").is_file()
    assert (repo / "cns" / "site_assets" / "replay.html").is_file()
    assert (repo / "cns" / "CNS_MANIFEST.json").is_file()
    assert "Keep me intact." in (repo / "AGENTS.md").read_text(encoding="utf-8")

    # 3. install.py --upgrade upgrades an eos init-bootstrapped repo with ZERO drift!
    up_res = install_mod.upgrade(repo)
    assert up_res["manifest"].is_file()
    assert "cns_repo_config.yaml" in up_res["preserved"]

    # 4. Replay CLI via swarmcns_pkg.main() generates HTML & 1200x630 SVG
    html_out = tmp_path / "out" / "build-replay.html"
    svg_out = tmp_path / "out" / "build-replay.svg"
    rc_rpl = swarmcns_pkg.main(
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
    rc_un = swarmcns_pkg.main(["init", "--repo", str(repo), "--uninstall", "--json"])
    assert rc_un == 0
    assert not (repo / "cns" / "epic.py").exists()
    assert "Keep me intact." in (repo / "AGENTS.md").read_text(encoding="utf-8")
    assert (repo / "specs" / "CNS_HOME.md").is_file()
    assert "CNS_TRUSTED_RUNTIME" not in os.environ
    assert "CNS_PACKAGE_INSTALL" not in os.environ


def test_wheel_bundled_modules_and_core_check_pr_without_github_bridge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib.util

    # Simulate an installed PyPI wheel layout: site-packages/swarmcns_pkg/{_framework,_modules}
    pkg_root = tmp_path / "site_packages" / "swarmcns_pkg"
    fw_dst = pkg_root / "_framework"
    mods_dst = pkg_root / "_modules"
    shutil.copytree(FRAMEWORK_DIR, fw_dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copytree(REPO_ROOT / "modules", mods_dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    spec = importlib.util.spec_from_file_location("wheel_eos_config", fw_dst / "cns_config.py")
    assert spec and spec.loader
    wcfg = importlib.util.module_from_spec(spec)
    sys.modules["wheel_eos_config"] = wcfg
    spec.loader.exec_module(wcfg)

    try:
        monkeypatch.setenv("CNS_TRUSTED_RUNTIME", "1")
        monkeypatch.setenv("CNS_PACKAGE_INSTALL", "1")
        wcfg.clear_module_hook_cache()

        # Resolves wheel-bundled _modules/github_bridge cleanly without OFFICIAL_MANIFEST.json
        mod_path = wcfg.module_dir("github_bridge")
        assert mod_path is not None
        assert mod_path.resolve() == (mods_dst / "github_bridge").resolve()
        hooks = wcfg.module_hooks_by_name(config={"modules": ["github_bridge"]})
        assert [name for name, _m in hooks] == ["github_bridge"]

        # Without CNS_PACKAGE_INSTALL=1, trusted runtime STILL fails closed when OFFICIAL_MANIFEST.json is absent!
        monkeypatch.delenv("CNS_PACKAGE_INSTALL", raising=False)
        wcfg.clear_module_hook_cache()
        assert wcfg.module_dir("github_bridge") is None

        # Core `check-pr` subcommand works even on a repo WITHOUT modules: [github_bridge]
        repo = tmp_path / "core_check_pr_repo"
        _init_git_repo(repo)
        assert swarmcns_pkg.main(["init", "--repo", str(repo), "--yes", "--no-open", "--json"]) == 0
        ep_dir = repo / "specs" / "EPIC_001_CPR"
        epic.init_epic(ep_dir, "EPIC_001_CPR", "Core Check PR", light=True)
        assert _git(repo, "add", "-A").returncode == 0
        assert _git(repo, "commit", "-m", "chore: install EOS and init epic").returncode == 0
        base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
        ep = epic.load_epic(ep_dir)
        epic.new_card(
            ep,
            "S1-01",
            "Verified core PR card",
            "S1",
            owns_paths=["src/app.py"],
            acceptance="- [x] Core check-pr passes",
            extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini", "skeptic_by": "gemini-rev"},
        )
        epic.claim_card(ep, "S1-01", agent="claude-dev")
        (repo / "src" / "app.py").write_text("def run():\n    return 99\n", encoding="utf-8")
        assert _git(repo, "add", "-A").returncode == 0
        assert _git(repo, "commit", "-m", "feat: S1-01").returncode == 0
        epic.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('ok')"], agent="claude-dev")
        epic.release_card(ep, "S1-01", status="done", agent="claude-dev", note="Done", skeptic_by="gemini-rev", auditor_model_family="gemini")
        assert _git(repo, "add", "-A").returncode == 0
        assert _git(repo, "commit", "-m", "chore: verify S1-01").returncode == 0

        res = _run_cli(
            repo,
            "check-pr",
            "--repo",
            str(repo),
            "--epic",
            str(ep_dir),
            "--cards",
            "S1-01",
            "--base",
            base_sha,
            "--head",
            "HEAD",
            "--strict",
            "--format",
            "json",
        )
        assert res.returncode == 0, res.stdout + res.stderr
        pkt = json.loads(res.stdout)
        assert pkt["verdict"] == "pass_verified"
        assert pkt["passed"] is True
    finally:
        sys.modules.pop("wheel_eos_config", None)


def test_cns_trust_manifest_deletion_catches_v140_core_modules(tmp_path: Path) -> None:
    import cns_trust

    repo = tmp_path / "trust_core_repo"
    _init_git_repo(repo)
    install_mod.install(repo)
    ref_manifest = json.loads((repo / "cns" / "CNS_MANIFEST.json").read_text(encoding="utf-8"))
    trusted_path = tmp_path / "OFFICIAL_MANIFEST.json"
    trusted_path.write_text(json.dumps(ref_manifest), encoding="utf-8")

    # Delete CNS_MANIFEST.json and tamper with cns_proof.py & cns_init.py
    (repo / "cns" / "CNS_MANIFEST.json").unlink()
    for mod_name in ("cns_proof.py", "cns_init.py", "cns_replay.py", "cns_clients.py"):
        assert mod_name in cns_trust.CORE_REQUIRED_EOS_FILES
    (repo / "cns" / "cns_proof.py").write_text("# tampered proof\n", encoding="utf-8")
    (repo / "cns" / "cns_init.py").write_text("# tampered init\n", encoding="utf-8")

    rep = cns_trust.verify_repo_security(repo, trusted_manifest_path=trusted_path)
    assert rep["ok"] is False
    assert any("cns/cns_proof.py SHA-256 differs" in f for f in rep["critical_findings"])
    assert any("cns/cns_init.py SHA-256 differs" in f for f in rep["critical_findings"])


def test_xray_and_onboard_aliases(tmp_path: Path) -> None:
    repo = tmp_path / "alias_repo"
    _init_git_repo(repo)
    res_xray = _run_cli(repo, "xray", "--repo", str(repo), "--json")
    assert res_xray.returncode == 0, res_xray.stderr
    parsed = json.loads(res_xray.stdout)
    assert parsed["status"] == "dry_run"
    assert not (repo / "cns").exists()

    res_onb = _run_cli(repo, "onboard", "--repo", str(repo), "--yes", "--no-open", "--json")
    assert res_onb.returncode == 0, res_onb.stderr
    assert json.loads(res_onb.stdout)["status"] == "applied"
    assert (repo / "cns" / "epic.py").is_file()


def test_stale_tracked_only_catches_gitignored_verify_receipts(tmp_path: Path) -> None:
    repo = tmp_path / "stale_ci_repo"
    _init_git_repo(repo)
    (repo / ".gitignore").write_text("specs/**/evidence/verify-*.log\nignored_local/\n", encoding="utf-8")
    (repo / "cns").mkdir(parents=True, exist_ok=True)
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        "repo_id: stale-ci\napproval_authority: Owner\ntool_path: cns/epic.py\n",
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
    (repo / "eos" / "cns_repo_config.yaml").write_text(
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
