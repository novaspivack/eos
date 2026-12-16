"""Tests for EPIC_040_ADP (Light vs Full profile + JIT hints) and EPIC_042_SWX/S1-08 (cross-model discoverability)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_doctor
import cns_init


def _init_git_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-b", "main"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(root), check=True, capture_output=True)
    (root / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(root), check=True, capture_output=True)


def test_init_profile_light_vs_full_and_reversible_upgrade(tmp_path: Path) -> None:
    repo_light = tmp_path / "repo-light"
    repo_light.mkdir()
    _init_git_repo(repo_light)

    res_light = cns_init.run_repo_init(
        repo_light,
        yes=True,
        no_open=True,
        profile="light",
        home_dir=tmp_path / "home",
    )
    assert res_light["ok"] is True
    assert res_light["profile"] == "light"
    assert res_light["cross_model"] is False
    # S1-08: 1-line cross-model discovery hint emitted when disabled
    assert res_light["cross_model_hint"] is not None
    assert "cross-model" in cns_init.format_init_summary(res_light).lower()

    cfg_path = repo_light / "cns" / "cns_repo_config.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert cfg["adoption"]["profile"] == "light"
    assert cfg["skeptic"]["require_different_model_family"] is False
    assert cfg["worktree"]["enabled"] is False
    assert cfg["preflight"]["mode"] == "light"

    # Dry-run upgrade preview mutates nothing
    prev = cns_init.upgrade_repo_profile(repo_light, "full", apply=False)
    assert prev["ok"] is True
    assert prev["applied"] is False
    assert prev["before_profile"] == "light"
    assert prev["target_profile"] == "full"
    assert len(prev["changes"]) >= 3
    assert yaml.safe_load(cfg_path.read_text(encoding="utf-8"))["adoption"]["profile"] == "light"

    # Apply upgrade to full (creates 0o600 backup)
    applied = cns_init.upgrade_repo_profile(repo_light, "full", apply=True)
    assert applied["ok"] is True
    assert applied["applied"] is True
    assert applied["backup_path"] is not None
    assert Path(applied["backup_path"]).is_file()
    cfg_full = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert cfg_full["adoption"]["profile"] == "full"
    assert cfg_full["skeptic"]["require_different_model_family"] is True
    assert cfg_full["worktree"]["enabled"] is True

    # Reversible downgrade back to light deletes zero cards
    down = cns_init.upgrade_repo_profile(repo_light, "light", apply=True)
    assert down["ok"] is True
    assert down["cards_deleted"] == 0
    assert yaml.safe_load(cfg_path.read_text(encoding="utf-8"))["adoption"]["profile"] == "light"


def test_init_profile_full_silences_cross_model_hint(tmp_path: Path) -> None:
    repo_full = tmp_path / "repo-full"
    repo_full.mkdir()
    _init_git_repo(repo_full)

    res_full = cns_init.run_repo_init(
        repo_full,
        yes=True,
        no_open=True,
        profile="full",
        home_dir=tmp_path / "home",
    )
    assert res_full["ok"] is True
    assert res_full["profile"] == "full"
    assert res_full["cross_model"] is True
    assert res_full["cross_model_hint"] is None


def test_doctor_cross_model_hint_silenced_when_dismissed_or_enabled(tmp_path: Path) -> None:
    repo = tmp_path / "repo-doc"
    repo.mkdir()
    _init_git_repo(repo)
    cns_init.run_repo_init(repo, yes=True, no_open=True, profile="light", home_dir=tmp_path / "home")

    rep1 = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert rep1["cross_model_hint"] is not None
    assert "Tip:" in cns_doctor.format_doctor_report(rep1)

    # Dismissing hint silences it permanently
    cns_init.dismiss_hint(repo, "cross_model_qa")
    rep2 = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert rep2["cross_model_hint"] is None

    # Resetting restores it; enabling full profile silences it again
    cns_init.reset_hints(repo)
    cns_init.upgrade_repo_profile(repo, "full", apply=True)
    rep3 = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert rep3["cross_model_hint"] is None


def test_jit_hints_anti_nagging_cooldown_and_auto_retire(tmp_path: Path, monkeypatch: object) -> None:
    monkeypatch.delenv("CI", raising=False)
    # Silent in JSON / non-TTY / quiet / no_hints
    assert cns_init.maybe_emit_jit_hint(tmp_path, "cross_model_qa", is_tty=False) is None
    assert cns_init.maybe_emit_jit_hint(tmp_path, "cross_model_qa", json_mode=True) is None
    assert cns_init.maybe_emit_jit_hint(tmp_path, "cross_model_qa", quiet=True) is None
    assert cns_init.maybe_emit_jit_hint(tmp_path, "cross_model_qa", no_hints=True) is None

    t0 = 1_700_000_000.0
    # Show 1 succeeds
    h1 = cns_init.maybe_emit_jit_hint(tmp_path, "cross_model_qa", now_epoch=t0)
    assert h1 is not None
    # Within 24h cooldown -> suppressed
    assert cns_init.maybe_emit_jit_hint(tmp_path, "cross_model_qa", now_epoch=t0 + 3600) is None
    # After 24h -> show 2 & show 3 succeed
    assert cns_init.maybe_emit_jit_hint(tmp_path, "cross_model_qa", now_epoch=t0 + 90_000) is not None
    assert cns_init.maybe_emit_jit_hint(tmp_path, "cross_model_qa", now_epoch=t0 + 180_000) is not None
    # Show 4 auto-retired (>= 3 shows)
    assert cns_init.maybe_emit_jit_hint(tmp_path, "cross_model_qa", now_epoch=t0 + 270_000) is None
