"""Tests for SwarmCNS v2.4.0 S1-06: Shared Additive Paths & Safe Merge-Driver Hook."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_orchestrator  # noqa: E402
import cns_security  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {proc.stderr or proc.stdout}")
    return proc


def _init_repo(repo_dir: Path) -> Path:
    repo_dir.mkdir(parents=True, exist_ok=True)
    _git(repo_dir, "init", "-b", "main")
    _git(repo_dir, "config", "user.name", "CNS Test")
    _git(repo_dir, "config", "user.email", "cns-test@example.com")
    (repo_dir / "CHANGELOG.md").write_text("# Changelog\n", encoding="utf-8")
    _git(repo_dir, "add", "CHANGELOG.md")
    _git(repo_dir, "commit", "-m", "init")
    return repo_dir


def test_validate_shared_additive_paths_rejects_wildcards_and_protected() -> None:
    valid = cns_board.validate_shared_additive_paths(
        ["CHANGELOG.md", "./docs/registry.yaml", "src/locales/"]
    )
    assert valid == ["CHANGELOG.md", "docs/registry.yaml", "src/locales"]

    forbidden = [
        "*",
        "**",
        "src/*",
        "src/**",
        ".",
        "../outside",
        "/etc/passwd",
        "~/secret",
        ".git/config",
        "_cns/STATE.md",
        "_eos/STATE.md",
        ".cns-local/usage.json",
        ".eos-local/usage.json",
        "AGENTS.md",
        ".github/workflows/ci.yml",
        ".env",
        ".env.local",
        "cns/epic.py",
        "lakefile.lean",
    ]
    for bad in forbidden:
        with pytest.raises(ValueError):
            cns_board.validate_shared_additive_paths([bad])

    for prot in cns_security.DEFAULT_PROTECTED_PATHS:
        sample = prot[:-3] + "/file.txt" if prot.endswith("/**") else prot.replace("*", "x")
        with pytest.raises(ValueError):
            cns_board.validate_shared_additive_paths([sample])


def test_reserve_paths_allows_shared_additive_overlap_with_warning(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "shared_res_repo")
    shared = ["CHANGELOG.md", "src/locales"]

    r1 = cns_board.reserve_paths(
        repo,
        paths=["CHANGELOG.md", "src/core.py"],
        agent="worker-1",
        shared_additive_paths=shared,
    )
    assert len(r1) == 2

    # Hard overlap on non-shared path still raises ReservationConflictError
    with pytest.raises(cns_board.ReservationConflictError):
        cns_board.reserve_paths(
            repo,
            paths=["src/core.py"],
            agent="worker-2",
            shared_additive_paths=shared,
        )

    # Overlap strictly on shared_additive_paths succeeds with explicit structured warning
    r2 = cns_board.reserve_paths(
        repo,
        paths=["CHANGELOG.md"],
        agent="worker-2",
        shared_additive_paths=shared,
    )
    assert len(r2) == 1
    warnings = r2[0].get("shared_additive_warnings") or []
    assert len(warnings) == 1
    assert warnings[0]["type"] == "shared_additive_overlap"
    assert warnings[0]["holder"] == "worker-1"
    assert r2[0].get("shared_additive") is True

    # Both reservations remain active on the board
    active = cns_board.list_reservations(repo)
    changelog_holders = {r["agent"] for r in active if r.get("resource") == "CHANGELOG.md"}
    assert changelog_holders == {"worker-1", "worker-2"}

    # Broad parent directory overlapping a shared path still blocks hard
    with pytest.raises(cns_board.ReservationConflictError):
        cns_board.reserve_paths(
            repo,
            paths=["src"],
            agent="worker-3",
            shared_additive_paths=shared,
        )


def test_adjudicate_conflict_honors_shared_additive_paths(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "adj_repo")
    (repo / "cns").mkdir(parents=True, exist_ok=True)
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        "orchestrator:\n  enabled: true\n", encoding="utf-8"
    )
    cns_board.clear_caches()
    candidates = [
        {
            "card_id": "S1-01",
            "agent": "worker-1",
            "branch": "cns/EPIC/S1-01",
            "owns_paths": ["CHANGELOG.md"],
            "priority": 1,
            "claimed_at": "2026-12-16T10:00:00Z",
        },
        {
            "card_id": "S1-02",
            "agent": "worker-2",
            "branch": "cns/EPIC/S1-02",
            "owns_paths": ["CHANGELOG.md"],
            "priority": 1,
            "claimed_at": "2026-12-16T10:01:00Z",
        },
    ]
    res_shared = cns_orchestrator.adjudicate_conflict(
        repo,
        candidates=candidates,
        shared_additive_paths=["CHANGELOG.md"],
    )
    assert res_shared["ok"] is True
    assert res_shared["status"] == "shared_additive_allowed"
    assert len(res_shared["shared_additive_warnings"]) == 1

    # Without shared_additive_paths, same overlap is adjudicated normally
    res_hard = cns_orchestrator.adjudicate_conflict(repo, candidates=candidates)
    assert res_hard["status"] == "adjudicated"
    assert res_hard["winner"]["card_id"] == "S1-01"


def test_run_merge_driver_hook_security_and_git_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = tmp_path / "base.txt"
    ours = tmp_path / "ours.txt"
    theirs = tmp_path / "theirs.txt"
    out = tmp_path / "out.txt"

    base.write_text("line1\nline2\nline3\n", encoding="utf-8")
    ours.write_text("line1-ours\nline2\nline3\n", encoding="utf-8")
    theirs.write_text("line1\nline2\nline3-theirs\n", encoding="utf-8")

    # 1. Untrusted repo -> blocks custom driver and falls back cleanly to standard git merge-file
    r_untrusted = cns_orchestrator.run_merge_driver_hook(
        base, ours, theirs, out, driver_argv=["mergiraf", "merge"], repo_trusted=False
    )
    assert r_untrusted["ok"] is True
    assert r_untrusted["fallback"] is True
    assert r_untrusted["blocked"] is True
    assert r_untrusted["reason"] == "untrusted_repo_driver_blocked"
    assert "line1-ours" in out.read_text(encoding="utf-8")
    assert "line3-theirs" in out.read_text(encoding="utf-8")

    # 2. Disallowed interpreters/shells blocked even when repo_trusted=True
    for bad_exe in ("sh", "bash", "zsh", "python", "python3", "node", "env", "eval"):
        out.unlink(missing_ok=True)
        r_bad = cns_orchestrator.run_merge_driver_hook(
            base, ours, theirs, out, driver_argv=[bad_exe, "-c", "echo pwned"], repo_trusted=True
        )
        assert r_bad["fallback"] is True
        assert r_bad["blocked"] is True
        assert r_bad["reason"] == "driver_disallowed"

    # 3. Missing allowlisted driver falls back cleanly
    out.unlink(missing_ok=True)
    monkeypatch.setattr(cns_orchestrator.shutil, "which", lambda _name: None)
    r_missing = cns_orchestrator.run_merge_driver_hook(
        base, ours, theirs, out, driver_argv=["mergiraf", "merge"], repo_trusted=True
    )
    assert r_missing["ok"] is True
    assert r_missing["fallback"] is True
    assert r_missing["reason"] == "driver_missing"

    # 4. Allowlisted driver success (shell=False, direct argv)
    out.unlink(missing_ok=True)
    monkeypatch.setattr(cns_orchestrator.shutil, "which", lambda name: "/usr/local/bin/mergiraf" if name == "mergiraf" else None)
    real_run = cns_orchestrator.subprocess.run

    def _mock_mergiraf_ok(cmd, **kwargs):
        if cmd and cmd[0] == "/usr/local/bin/mergiraf":
            assert kwargs.get("shell") is False
            Path(cmd[-1]).write_text("MERGED_BY_MERGIRAF\n", encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return real_run(cmd, **kwargs)

    monkeypatch.setattr(cns_orchestrator.subprocess, "run", _mock_mergiraf_ok)
    r_ok = cns_orchestrator.run_merge_driver_hook(
        base, ours, theirs, out, driver_argv=["mergiraf", "merge"], repo_trusted=True
    )
    assert r_ok["ok"] is True
    assert r_ok["fallback"] is False
    assert r_ok["driver"] == "mergiraf"
    assert out.read_text(encoding="utf-8") == "MERGED_BY_MERGIRAF\n"

    # 5. Non-zero exit from allowlisted driver falls back cleanly to standard git merge
    out.unlink(missing_ok=True)

    def _mock_mergiraf_fail(cmd, **kwargs):
        if cmd and cmd[0] == "/usr/local/bin/mergiraf":
            return subprocess.CompletedProcess(cmd, 2, "", "parse failed")
        return real_run(cmd, **kwargs)

    monkeypatch.setattr(cns_orchestrator.subprocess, "run", _mock_mergiraf_fail)
    r_nz = cns_orchestrator.run_merge_driver_hook(
        base, ours, theirs, out, driver_argv=["mergiraf", "merge"], repo_trusted=True
    )
    assert r_nz["ok"] is True
    assert r_nz["fallback"] is True
    assert r_nz["reason"] == "driver_nonzero_exit"
    assert "line1-ours" in out.read_text(encoding="utf-8")


def test_claim_card_enforces_hard_overlap_and_warns_on_shared_additive(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Regression: claim_card() must block hard owns_paths overlaps and allow/warn shared_additive_paths."""
    import epic as epic_mod

    repo = tmp_path / "claim_ov_repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.com"], check=True, capture_output=True)
    (repo / "cns").mkdir()
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        "repo_id: claim-ov\nshared_additive_paths:\n  - src/routes.py\n",
        encoding="utf-8",
    )
    epic_mod.init_epic(repo / "specs" / "EPIC_001_OVL", epic_id="EPIC_001_OVL", title="Overlap Test")
    ep = epic_mod.Epic(repo / "specs" / "EPIC_001_OVL")
    for cid, own in (("S1-01", "src/app.py"), ("S1-02", "src/app.py"), ("S1-03", "src/routes.py"), ("S1-04", "src/routes.py")):
        epic_mod.new_card(ep, cid, title=f"Card {cid}", stage="S1", scope="scope", acceptance="done")
        cpath = ep.work / f"{cid}.md"
        txt = cpath.read_text(encoding="utf-8").replace("owns_paths: []", f"owns_paths: [{own}]")
        cpath.write_text(txt, encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)

    epic_mod.claim_card(ep, "S1-01", agent="agent-a", owns_paths=["src/app.py"])
    with pytest.raises(epic_mod.CardClaimedError):
        epic_mod.claim_card(ep, "S1-02", agent="agent-b", owns_paths=["src/app.py"], ack_precedence="test")

    epic_mod.claim_card(ep, "S1-03", agent="agent-a", owns_paths=["src/routes.py"], ack_precedence="test")
    epic_mod.claim_card(ep, "S1-04", agent="agent-b", owns_paths=["src/routes.py"], ack_precedence="test")
    err = capsys.readouterr().err
    assert "shares additive hub path" in err
    assert "src/routes.py" in err

