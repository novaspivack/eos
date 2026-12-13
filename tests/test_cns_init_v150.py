"""Tests for EPIC_022_ONB S1-01: cns_clients, Repo X-Ray, and reversible cns_init."""

from __future__ import annotations

import itertools
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_clients  # noqa: E402
import cns_config  # noqa: E402
import cns_init  # noqa: E402
import cns_rules_lint  # noqa: E402
import cns_trust  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _make_git_repo(tmp_path: Path, name: str = "sample_repo") -> Path:
    repo = tmp_path / name
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# Sample Project\n\nA clean test repo.\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text('[project]\nname = "sample-proj"\nversion = "0.1.0"\n', encoding="utf-8")
    (repo / "src" / "main.py").write_text("def hello() -> str:\n    return 'hi'\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test Author")
    _git(repo, "config", "user.email", "author@example.com")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "chore: initial commit")
    return repo


def test_evaluate_init_target_gate_exhaustive_48_states() -> None:
    seen_decisions: set[str] = set()
    for is_git, is_sym, m_state, is_tty, mode in itertools.product(
        (True, False),
        (True, False),
        cns_init.VALID_INIT_MARKER_STATES,
        (True, False),
        cns_init.VALID_INIT_MODES,
    ):
        dec = cns_init.evaluate_init_target_gate(is_git, is_sym, m_state, is_tty, mode)
        assert dec in cns_init.VALID_INIT_GATE_DECISIONS
        seen_decisions.add(dec)

        if is_sym:
            assert dec == "refuse_symlink"
        elif m_state == "malformed":
            assert dec == "refuse_malformed_markers"
        elif mode == "dry_run":
            assert dec == "dry_run_only"
        elif not is_tty and mode == "interactive":
            assert dec == "refuse_non_tty_without_yes"
        elif not is_git:
            assert dec == "dry_run_only"
        else:
            assert dec == "allow_apply"

    assert seen_decisions == set(cns_init.VALID_INIT_GATE_DECISIONS)

    with pytest.raises(ValueError):
        cns_init.evaluate_init_target_gate(True, False, "bad_state", True, "yes")
    with pytest.raises(ValueError):
        cns_init.evaluate_init_target_gate(True, False, "absent", True, "bad_mode")


def test_cns_clients_detection_is_readonly_and_covers_all_9_clients(tmp_path: Path) -> None:
    expected_ids = (
        "antigravity",
        "claude",
        "cursor",
        "codex",
        "opencode",
        "cline",
        "roo",
        "windsurf",
        "devin",
        "zed",
        "goose",
        "amp",
        "gemini-cli",
    )
    assert tuple(s.client_id for s in cns_clients.CLIENT_DETECTION_SPECS) == expected_ids

    empty_repo = tmp_path / "empty_repo"
    empty_home = tmp_path / "empty_home"
    empty_repo.mkdir()
    empty_home.mkdir()

    assert cns_clients.detect_installed_clients(empty_repo, home_dir=empty_home) == []
    assert list(empty_repo.iterdir()) == []
    assert list(empty_home.iterdir()) == []

    # Populate selective repo + home markers
    (empty_repo / "CLAUDE.md").write_text("# User Claude\n", encoding="utf-8")
    (empty_repo / ".clinerules").write_text("Follow tests.\n", encoding="utf-8")
    (empty_home / ".config" / "opencode").mkdir(parents=True)
    (empty_home / ".roo").mkdir(parents=True)

    detected = cns_clients.detect_installed_clients(empty_repo, home_dir=empty_home)
    by_id = {d["client_id"]: d for d in detected}
    assert set(by_id) == {"claude", "opencode", "cline", "roo"}
    assert by_id["claude"]["in_repo"] is True and by_id["claude"]["in_home"] is False
    assert by_id["opencode"]["in_home"] is True and by_id["opencode"]["in_repo"] is False
    # Never created unused IDE dirs
    assert not (empty_home / ".cursor").exists()
    assert not (empty_home / ".codex").exists()


def test_cns_clients_marker_helpers_preserve_prose_and_fail_closed() -> None:
    assert cns_clients.inspect_marker_state("") == "absent"
    assert cns_clients.inspect_marker_state("# Plain rules\n") == "absent"

    user_doc = "# My Project Rules\n\nKeep code clean.\n\n## Footer\nDo not delete.\n"
    applied = cns_clients.apply_marker_rule(user_doc, "EOS Pointer Body")
    assert cns_clients.inspect_marker_state(applied) == "valid"
    assert applied.startswith(user_doc)
    assert "EOS Pointer Body" in applied

    # Re-apply updates cleanly without duplicating markers or touching prose
    updated = cns_clients.apply_marker_rule(applied, "EOS Updated Body")
    assert updated.count(cns_clients.CNS_MARKER_START) == 1
    assert updated.count(cns_clients.CNS_MARKER_END) == 1
    assert "EOS Updated Body" in updated
    assert "EOS Pointer Body" not in updated

    # Removal restores original prose byte-for-byte
    restored = cns_clients.remove_marker_rule(updated)
    assert restored == user_doc

    # Middle-of-file preservation
    mid_doc = "# Top\n\n<!-- cns:start -->\nold\n<!-- cns:end -->\n\n# Bottom\n"
    mid_updated = cns_clients.apply_marker_rule(mid_doc, "new")
    assert mid_updated == "# Top\n\n<!-- cns:start -->\nnew\n<!-- cns:end -->\n\n# Bottom\n"
    assert cns_clients.remove_marker_rule(mid_updated) == "# Top\n\n# Bottom\n"

    # Malformed marker states fail closed
    malformed_cases = (
        f"{cns_clients.CNS_MARKER_START}\nunclosed",
        f"orphan end\n{cns_clients.CNS_MARKER_END}",
        f"{cns_clients.CNS_MARKER_END}\nreversed\n{cns_clients.CNS_MARKER_START}",
        f"{cns_clients.CNS_MARKER_START}\na\n{cns_clients.CNS_MARKER_START}\nb\n{cns_clients.CNS_MARKER_END}",
        f"{cns_clients.CNS_MARKER_START}\na\n{cns_clients.CNS_MARKER_END}\n{cns_clients.CNS_MARKER_START}\nb\n{cns_clients.CNS_MARKER_END}",
    )
    for bad_txt in malformed_cases:
        assert cns_clients.inspect_marker_state(bad_txt) == "malformed"
        with pytest.raises(cns_clients.MarkerRuleError):
            cns_clients.apply_marker_rule(bad_txt, "new")
        with pytest.raises(cns_clients.MarkerRuleError):
            cns_clients.remove_marker_rule(bad_txt)

    with pytest.raises(cns_clients.MarkerRuleError):
        cns_clients.apply_marker_rule("# clean\n", f"bad {cns_clients.CNS_MARKER_START}")


def test_default_xray_skips_source_todos_unless_scan_todos_enabled(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "xray_repo")
    secret_tok = "sk-" + "TestSecretValue1234567890abcd"
    gh_tok = "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"
    home_leak = "/Users/" + "testperson/private/keys.txt"
    (repo / "src" / "app.py").write_text(
        f"# TODO: rotate key {secret_tok} and {gh_tok} at {home_leak}\n"
        "# FIXME: fix retry backoff in worker\n",
        encoding="utf-8",
    )
    (repo / "ROADMAP.md").write_text("# Roadmap\n\n- [ ] Ship v1 release\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "feat: add code and roadmap")

    # 1. Default X-Ray MUST NOT scan source code TODOs
    default_xray = cns_init.xray_repo(repo, home_dir=tmp_path / "empty_home")
    assert default_xray["todo_scan_enabled"] is False
    assert default_xray["todo_files_scanned"] == 0
    assert default_xray["todos"] == []
    assert "ROADMAP.md" in default_xray["docs_found"]
    assert len(default_xray["roadmap_items"]) == 1

    # 2. Opt-in --scan-todos scans bounded source TODOs AND redacts secrets/paths
    todo_xray = cns_init.xray_repo(repo, scan_todos=True, home_dir=tmp_path / "empty_home")
    assert todo_xray["todo_scan_enabled"] is True
    assert todo_xray["todo_files_scanned"] >= 1
    assert len(todo_xray["todos"]) == 2
    serialized = json.dumps(todo_xray["todos"])
    assert secret_tok not in serialized
    assert gh_tok not in serialized
    assert home_leak not in serialized
    assert "[REDACTED]" in serialized


def test_scan_todos_skips_gitignored_binaries_and_enforces_bounds(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "bounded_repo")
    (repo / ".gitignore").write_text("ignored.py\n.env\n", encoding="utf-8")
    (repo / "ignored.py").write_text("# TODO: should be ignored\n", encoding="utf-8")
    (repo / ".env").write_text("# TODO: SECRET_KEY=123\n", encoding="utf-8")
    (repo / "src" / "binary.bin").write_bytes(b"\x00\x01# TODO: binary\n")
    (repo / "src" / "huge.py").write_text("# TODO: too big\n" + ("x" * (300 * 1024)), encoding="utf-8")
    (repo / "src" / "many.py").write_text(
        "\n".join(f"# TODO: item {i}" for i in range(40)) + "\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".gitignore", "src/binary.bin", "src/huge.py", "src/many.py")
    _git(repo, "commit", "-m", "test: bounded scan fixtures")

    xray = cns_init.xray_repo(repo, scan_todos=True, home_dir=tmp_path / "no_home")
    assert len(xray["todos"]) == cns_init.MAX_TODO_ITEMS
    files_seen = {item["file"] for item in xray["todos"]}
    assert "ignored.py" not in files_seen
    assert ".env" not in files_seen
    assert "src/binary.bin" not in files_seen
    assert "src/huge.py" not in files_seen


def test_dry_run_non_tty_symlink_and_malformed_marker_refusals(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "guard_repo")
    home = tmp_path / "home"
    home.mkdir()

    # 1. --dry-run makes zero mutations
    dry = cns_init.run_repo_init(repo, dry_run=True, home_dir=home, is_tty=False)
    assert dry["ok"] is True
    assert dry["status"] == "dry_run"
    assert dry["gate"] == "dry_run_only"
    assert not (repo / "eos").exists()
    assert not (repo / "AGENTS.md").exists()

    # 2. Non-TTY without --yes or --dry-run fails closed with exit_code=2
    non_tty = cns_init.run_repo_init(repo, home_dir=home, is_tty=False)
    assert non_tty["ok"] is False
    assert non_tty["exit_code"] == 2
    assert non_tty["gate"] == "refuse_non_tty_without_yes"
    assert not (repo / "eos").exists()

    # 3. Malformed markers fail closed even with --yes
    (repo / "AGENTS.md").write_text(f"# Rules\n{cns_clients.CNS_MARKER_START}\nbroken\n", encoding="utf-8")
    bad_markers = cns_init.run_repo_init(repo, yes=True, home_dir=home, is_tty=False)
    assert bad_markers["ok"] is False
    assert bad_markers["exit_code"] == 2
    assert bad_markers["gate"] == "refuse_malformed_markers"
    assert not (repo / "eos").exists()

    # 4. Symlinked rule file fails closed
    (repo / "AGENTS.md").unlink()
    outside = tmp_path / "outside.md"
    outside.write_text("# Outside\n", encoding="utf-8")
    (repo / "AGENTS.md").symlink_to(outside)
    sym_res = cns_init.run_repo_init(repo, yes=True, home_dir=home, is_tty=False)
    assert sym_res["ok"] is False
    assert sym_res["exit_code"] == 2
    assert sym_res["gate"] == "refuse_symlink"
    assert not (repo / "eos").exists()


def test_yes_apply_manifest_install_upgrade_lint_and_uninstall_roundtrip(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "apply_repo")
    home = tmp_path / "home"
    (home / ".cursor").mkdir(parents=True)
    (home / ".cline").mkdir(parents=True)

    orig_agents = "# Existing Agents Rules\n\nAlways run pytest.\n"
    orig_claude = "# Existing Claude Rules\n\nKeep functions small.\n"
    (repo / "AGENTS.md").write_text(orig_agents, encoding="utf-8")
    (repo / "CLAUDE.md").write_text(orig_claude, encoding="utf-8")

    res = cns_init.run_repo_init(repo, yes=True, no_open=True, home_dir=home, is_tty=False)
    assert res["ok"] is True, res
    assert res["status"] == "applied"
    assert res["cross_model"] is False
    assert res["dashboard_opened"] is False
    assert res["verification"]["lint_strict_ok"] is True
    assert res["verification"]["validate_ok"] is True

    # Config defaults cross-model to false and never leaks ephemeral cache paths
    cfg = yaml.safe_load((repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    assert cfg["tool_path"] == "cns/epic.py"
    assert cfg["push_policy"] == "no_push"
    assert cfg["skeptic"]["require_different_model_family"] is False

    # Existing prose preserved byte-for-byte + concise markers added
    agents_after = (repo / "AGENTS.md").read_text(encoding="utf-8")
    claude_after = (repo / "CLAUDE.md").read_text(encoding="utf-8")
    assert agents_after.startswith(orig_agents)
    assert claude_after.startswith(orig_claude)
    assert (repo / ".cursor" / "rules" / "cns.mdc").is_file()
    assert (repo / ".clinerules").is_file()
    assert len(cns_init.CNS_INIT_RULE_BLOCK_BODY) < 1500

    # No unused IDE files created
    assert not (repo / ".roo").exists()
    assert not (repo / "opencode.md").exists()

    # Manifest compatible with scripts/install.py --upgrade and cns_trust
    up = install_mod.upgrade(repo)
    assert up["to_version"]
    lint_rep = cns_rules_lint.lint_repo_rules(repo)
    assert lint_rep["strict_ok"] is True, lint_rep["findings"]

    # Reversible --uninstall restores AGENTS.md and CLAUDE.md byte-for-byte, removes cns/ & created rules, keeps specs/
    un = cns_init.run_repo_init(repo, uninstall=True, home_dir=home, is_tty=False)
    assert un["ok"] is True
    assert un["status"] == "uninstalled"
    assert (repo / "AGENTS.md").read_text(encoding="utf-8") == orig_agents
    assert (repo / "CLAUDE.md").read_text(encoding="utf-8") == orig_claude
    assert not (repo / ".cursor" / "rules" / "cns.mdc").exists()
    assert not (repo / ".clinerules").exists()
    assert not (repo / "cns").exists()
    assert (repo / "specs" / "EPIC_000_CNS" / "_cns" / "EPIC.md").is_file()


def test_trial_mode_creates_sibling_clone_without_touching_original_repo(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "real_repo")
    home = tmp_path / "home"
    home.mkdir()

    res = cns_init.run_repo_init(repo, trial=True, yes=True, no_open=True, home_dir=home, is_tty=False)
    assert res["ok"] is True, res
    assert res["status"] == "trial_applied"
    assert res["trial"] is True
    trial_dir = Path(res["trial_dir"])
    assert trial_dir == tmp_path / "real_repo-cns-trial"
    assert (trial_dir / "cns" / "epic.py").is_file()
    assert (trial_dir / "specs" / "CNS_HOME.md").is_file()
    cfg = yaml.safe_load((trial_dir / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    assert cfg["push_policy"] == "no_push"

    # Original repo remained completely untouched
    assert not (repo / "cns").exists()
    assert not (repo / "eos").exists()
    assert not (repo / "specs").exists()
    assert not (repo / "AGENTS.md").exists()


def test_interactive_cross_model_opt_in_and_uvx_cache_path_isolation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Interactive TTY cross-model prompt = yes
    repo = _make_git_repo(tmp_path, "cm_repo")
    home = tmp_path / "home"
    home.mkdir()
    answers = iter(["y", "Y"])
    res = cns_init.run_repo_init(
        repo,
        no_open=True,
        home_dir=home,
        is_tty=True,
        input_fn=lambda _prompt: next(answers),
    )
    assert res["ok"] is True, res
    assert res["cross_model"] is True
    cfg = yaml.safe_load((repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    assert cfg["skeptic"]["require_different_model_family"] is True
    assert cfg["skeptic"]["auto_on_done"] is True
    assert cfg["skeptic"]["require_different_agent"] is True

    # 2. Simulated uvx ephemeral wheel cache directory never leaks into cns_repo_config.yaml
    uvx_cache_fw = tmp_path / ".cache" / "uv" / "archive-v0" / "swarmcns_pkg" / "_framework"
    shutil.copytree(FRAMEWORK, uvx_cache_fw, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    monkeypatch.setattr(cns_init, "resolve_framework_dir", lambda: uvx_cache_fw)

    repo2 = _make_git_repo(tmp_path, "uvx_target")
    res2 = cns_init.run_repo_init(repo2, yes=True, no_open=True, cross_model=True, home_dir=home, is_tty=False)
    assert res2["ok"] is True, res2
    cfg2_text = (repo2 / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8")
    assert "archive-v0" not in cfg2_text
    assert ".cache/uv" not in cfg2_text
    assert "tool_path: cns/epic.py" in cfg2_text

    # Ephemeral tool_path explicitly rejected
    with pytest.raises(ValueError, match="ephemeral"):
        cns_init.validate_tool_path(str(uvx_cache_fw / "epic.py"))


def test_global_trusted_init_filters_trusted_artifacts_copies_instructions_and_detects_windsurf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import cns_trust  # noqa: E402
    import install_global as install_global_mod  # noqa: E402

    prefix = tmp_path / "global_eos"
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(prefix))
    installed = install_global_mod.install_global_eos(prefix)
    trusted_dir = Path(installed["trusted_dir"])

    # install_global.py copies global artifacts + modules + instructions/ templates
    assert (trusted_dir / "OFFICIAL_MANIFEST.json").is_file()
    assert (trusted_dir / "CNS_GLOBAL_SAFETY_RULE.md").is_file()
    assert (trusted_dir / "modules" / "theory" / "hooks.py").is_file()
    for tmpl in ("AGENTS.example.md", "CNS_AGENT_RULES.md", "EPIC_DEVELOPMENT_DISCIPLINE.md"):
        assert (trusted_dir / "instructions" / tmpl).is_file()

    # Simulate running `eos init` from ~/.eos/trusted/
    monkeypatch.setattr(cns_init, "resolve_framework_dir", lambda: trusted_dir)
    assert cns_init.resolve_instructions_dir(trusted_dir) == trusted_dir / "instructions"

    repo = _make_git_repo(tmp_path, "windsurf_global_init_repo")
    home = tmp_path / "home_ws"
    (home / ".codeium" / "windsurf").mkdir(parents=True)
    orig_ws = "# Windsurf Rules\n\nKeep changes minimal.\n"
    (repo / ".windsurfrules").write_text(orig_ws, encoding="utf-8")

    res = cns_init.run_repo_init(repo, yes=True, no_open=True, home_dir=home, is_tty=False)
    assert res["ok"] is True, res
    assert res["status"] == "applied"

    # Global-only artifacts and opt-in modules MUST NOT pollute <target>/cns/
    assert not (repo / "cns" / "OFFICIAL_MANIFEST.json").exists()
    assert not (repo / "cns" / "CNS_GLOBAL_SAFETY_RULE.md").exists()
    assert not (repo / "cns" / "modules").exists()
    assert not (repo / "cns" / "instructions").exists()

    # Core rules + AGENTS.cns.example.md MUST be written cleanly and verify-repo passes against OFFICIAL_MANIFEST.json
    assert (repo / "cns" / "CNS_AGENT_RULES.md").is_file()
    assert (repo / "cns" / "EPIC_DEVELOPMENT_DISCIPLINE.md").is_file()
    assert (repo / "AGENTS.cns.example.md").is_file()
    assert "cns/CNS_AGENT_RULES.md" in (repo / "AGENTS.cns.example.md").read_text(encoding="utf-8")
    trust_rep = cns_trust.verify_repo_security(repo)
    assert trust_rep["ok"] is True, trust_rep

    # Windsurf .windsurfrules detected, updated reversibly, and cleanly restored on uninstall
    assert ".windsurfrules" in res["xray"]["rule_targets"]
    ws_after = (repo / ".windsurfrules").read_text(encoding="utf-8")
    assert ws_after.startswith(orig_ws)
    assert cns_clients.CNS_MARKER_START in ws_after

    un = cns_init.run_repo_init(repo, uninstall=True, home_dir=home, is_tty=False)
    assert un["ok"] is True
    assert (repo / ".windsurfrules").read_text(encoding="utf-8") == orig_ws


def test_build_verified_badge_snippet_offline_remote_parsing(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path, "badge_repo")
    # Default fallback when no origin remote exists
    fallback = cns_init.build_verified_badge_snippet(repo)
    assert fallback == (
        "[![Verified by SwarmCNS](https://github.com/<owner>/<repo>/actions/workflows/cns-pr-proof.yml/badge.svg)]"
        "(https://github.com/swarmcns/swarmcns)"
    )

    # SSH origin remote
    subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", "git@github.com:acme-org/rocket.git"], check=True)
    ssh_badge = cns_init.build_verified_badge_snippet(repo)
    assert "https://github.com/acme-org/rocket/actions/workflows/cns-pr-proof.yml/badge.svg" in ssh_badge

    # HTTPS origin remote
    subprocess.run(["git", "-C", str(repo), "remote", "set-url", "origin", "https://github.com/acme-org/rocket2.git"], check=True)
    https_badge = cns_init.build_verified_badge_snippet(repo)
    assert "https://github.com/acme-org/rocket2/actions/workflows/cns-pr-proof.yml/badge.svg" in https_badge

    # Included in init summary output
    summary = cns_init.format_init_summary({"message": "ok", "verified_badge_markdown": https_badge})
    assert "README badge:" in summary
    assert https_badge in summary
