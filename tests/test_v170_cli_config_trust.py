"""Comprehensive tests for S2-01: CLI subcommands (acp, reflex, skills, kill-switch,
autopilot, opt-in dispatch), KNOWN_MODULES += 'autopilot', declarative config
schemas & monotonic clamping, cns_trust, and installer manifests (v1.7.0).
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import site
import stat
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import check_cns_invariants as invariants_mod  # noqa: E402
import cns_autopilot_kernel as kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_skills  # noqa: E402
import cns_trust  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import install_global as install_global_mod  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _cli_env(tmp_path: Path, *, extra: dict[str, str] | None = None) -> dict[str, str]:
    """Build subprocess environment preserving user site-packages/PYTHONPATH when overriding HOME."""
    env = dict(os.environ)
    fake_home = tmp_path / "fake_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    yaml_site = str(Path(yaml.__file__).resolve().parent.parent)
    user_site = site.getusersitepackages()
    existing_pp = env.get("PYTHONPATH", "")
    pp_parts: list[str] = []
    for p in (yaml_site, user_site):
        if p and p not in pp_parts:
            pp_parts.append(p)
    if existing_pp:
        pp_parts.append(existing_pp)
    env["HOME"] = str(fake_home)
    env["CNS_GLOBAL_HOME"] = str(tmp_path / "global_eos")
    env["PYTHONPATH"] = os.pathsep.join(pp_parts)
    if extra:
        env.update(extra)
    return env


def _run_epic_cli(
    repo: Path,
    args: list[str],
    *,
    env: dict[str, str],
    epic_script: Path | None = None,
    stdin_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    script = epic_script if epic_script is not None else (FRAMEWORK / "epic.py")
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(repo),
        env=env,
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def _make_git_repo(
    tmp_path: Path,
    name: str = "repo",
    *,
    enable_autopilot: bool = False,
    extra_config: str = "",
    use_installer: bool = False,
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "EOS Test")
    _git(repo, "config", "user.email", "test@example.com")

    if use_installer:
        mods = ("autopilot",) if enable_autopilot else ()
        install_mod.install(repo, modules=mods)
        cfg_path = repo / "eos" / "cns_repo_config.yaml"
        if extra_config:
            cfg_path.write_text(cfg_path.read_text(encoding="utf-8") + extra_config, encoding="utf-8")
    else:
        cns_dir = repo / "eos"
        (cns_dir / "footers").mkdir(parents=True, exist_ok=True)
        (cns_dir / "footers" / "portable.md").write_text("Portable footer.\n", encoding="utf-8")
        mods_line = "modules: [autopilot]\n" if enable_autopilot else "modules: []\n"
        (cns_dir / "cns_repo_config.yaml").write_text(
            "repo_id: test-v170-cli\n"
            "tool_path: eos/epic.py\n"
            "brief:\n"
            "  footer_template: portable\n"
            "worktree:\n"
            "  enabled: false\n"
            "validate:\n"
            "  worktree_check: false\n"
            f"{mods_line}"
            f"{extra_config}",
            encoding="utf-8",
        )

    epic_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(epic_dir, "EPIC_001_TST", "Test Epic", light=False, scope="Test scope.")
    ep = epic_mod.load_epic(epic_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Public ready card",
        "S1",
        lane="core",
        owns_paths=["src/app.py"],
        scope="Implement app.",
        acceptance="App passes.",
    )
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("print('ok')\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\nprivate_notes/\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init test repo")
    return repo, epic_dir


# ---------------------------------------------------------------------------
# 1. Strict AST Import Boundary & Static Ratchets
# ---------------------------------------------------------------------------


def test_epic_py_never_imports_modules_autopilot_statically() -> None:
    src = (FRAMEWORK / "epic.py").read_text(encoding="utf-8")
    tree = ast.parse(src, str(FRAMEWORK / "epic.py"))
    forbidden_roots = {"modules", "autopilot", "runners", "watchdog"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top not in forbidden_roots, f"Forbidden import {alias.name!r} at epic.py:{node.lineno}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top not in forbidden_roots, f"Forbidden from-import {node.module!r} at epic.py:{node.lineno}"

    inv_errors: list[str] = []
    invariants_mod.check_zero_dep_imports(inv_errors)
    invariants_mod.check_dangerous_apis(inv_errors)
    invariants_mod.check_lock_ordering(inv_errors)
    assert inv_errors == [], inv_errors


# ---------------------------------------------------------------------------
# 2. KNOWN_MODULES, Declarative Config Schemas & Monotonic Clamping
# ---------------------------------------------------------------------------


def test_known_modules_and_declarative_config_clamping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "autopilot" in cns_config.KNOWN_MODULES
    assert len(cns_config.KNOWN_MODULES) == 8
    assert cns_config.KNOWN_MODULES == (
        "theory",
        "lean",
        "experiments",
        "releases",
        "ops",
        "github_bridge",
        "trackers",
        "autopilot",
    )

    # Defaults: autopilot is strictly opt-in disabled by default
    ap_def = cns_config.load_autopilot_config({}, master_policy={})
    assert ap_def["enabled"] is False
    assert ap_def["profile"] == "basic"
    assert ap_def["max_workers"] == 1
    assert ap_def["require_worktree_isolation"] is True
    assert ap_def["allow_spi_plugins"] is True

    rx_def = cns_config.load_reflex_config({}, master_policy={})
    assert rx_def["max_reflex_hops"] == 3
    assert rx_def["cooldown_seconds"] == 60
    assert rx_def["slot_cap"] == 4

    bp_def = cns_config.load_budget_pacing_config({}, master_policy={})
    assert bp_def["daily_cap_usd"] == 20.0
    assert bp_def["amber_pct"] == 0.60
    assert bp_def["orange_pct"] == 0.80
    assert bp_def["red_pct"] == 0.95

    # Monotonic clamping: master_policy can only tighten, never loosen
    repo_cfg = {
        "modules": ["autopilot"],
        "autopilot": {
            "enabled": True,
            "profile": "engineer",
            "max_workers": 8,
            "require_worktree_isolation": False,
            "allow_spi_plugins": True,
            "daily_cap_usd": 100.0,
            "allow_capabilities": ["read_repo", "run_tests", "invoke_local_runner"],
            "deny_capabilities": [],
        },
        "reflex": {
            "max_reflex_hops": 15,
            "cooldown_seconds": 5,
            "slot_cap": 12,
        },
        "budget_pacing": {
            "daily_cap_usd": 50.0,
            "amber_pct": 0.70,
            "orange_pct": 0.85,
            "red_pct": 0.98,
        },
    }
    master_pol = {
        "autopilot": {
            "enabled": False,
            "max_workers": 2,
            "require_worktree_isolation": True,
            "allow_spi_plugins": False,
            "daily_cap_usd": 12.0,
            "allow_capabilities": ["read_repo", "run_tests"],
            "deny_capabilities": ["run_tests"],
        },
        "reflex": {
            "max_reflex_hops": 4,
            "cooldown_seconds": 45,
            "slot_cap": 2,
        },
        "budget_pacing": {
            "daily_cap_usd": 9.0,
            "amber_pct": 0.50,
            "orange_pct": 0.75,
            "red_pct": 0.90,
        },
    }

    ap_clamped = cns_config.load_autopilot_config(repo_cfg, master_policy=master_pol)
    assert ap_clamped["enabled"] is False
    assert ap_clamped["max_workers"] == 2
    assert ap_clamped["require_worktree_isolation"] is True
    assert ap_clamped["allow_spi_plugins"] is False
    assert ap_clamped["daily_cap_usd"] == 12.0
    assert ap_clamped["allow_capabilities"] == ["read_repo"]
    assert "run_tests" in ap_clamped["deny_capabilities"]

    # Master policy trying to loosen limits below repo values must NOT loosen
    loose_mp = {
        "autopilot": {"enabled": True, "max_workers": 99, "daily_cap_usd": 999.0},
        "reflex": {"max_reflex_hops": 20, "cooldown_seconds": 0, "slot_cap": 64},
        "budget_pacing": {"daily_cap_usd": 500.0, "amber_pct": 0.90, "orange_pct": 0.95, "red_pct": 0.99},
    }
    ap_no_loosen = cns_config.load_autopilot_config(repo_cfg, master_policy=loose_mp)
    assert ap_no_loosen["max_workers"] == 8
    assert ap_no_loosen["daily_cap_usd"] == 100.0
    rx_no_loosen = cns_config.load_reflex_config(repo_cfg, master_policy=loose_mp)
    assert rx_no_loosen["max_reflex_hops"] == 15
    assert rx_no_loosen["cooldown_seconds"] == 5
    assert rx_no_loosen["slot_cap"] == 12
    bp_no_loosen = cns_config.load_budget_pacing_config(repo_cfg, master_policy=loose_mp)
    assert bp_no_loosen["daily_cap_usd"] == 50.0
    assert bp_no_loosen["amber_pct"] == 0.70
    assert bp_no_loosen["orange_pct"] == 0.85
    assert bp_no_loosen["red_pct"] == 0.98

    # Tightening reflex & budget_pacing via master_policy
    rx_tight = cns_config.load_reflex_config(repo_cfg, master_policy=master_pol)
    assert rx_tight["max_reflex_hops"] == 4
    assert rx_tight["cooldown_seconds"] == 45
    assert rx_tight["slot_cap"] == 2

    bp_tight = cns_config.load_budget_pacing_config(repo_cfg, master_policy=master_pol)
    assert bp_tight["daily_cap_usd"] == 9.0
    assert bp_tight["amber_pct"] == 0.50
    assert bp_tight["orange_pct"] == 0.75
    assert bp_tight["red_pct"] == 0.90

    # Validation catches bad types/orders without breaking valid configs
    assert cns_config.validate_autopilot_config(repo_cfg) == []
    assert cns_config.validate_reflex_config(repo_cfg) == []
    assert cns_config.validate_budget_pacing_config(repo_cfg) == []

    assert cns_config.validate_autopilot_config({"autopilot": {"enabled": "yes", "max_workers": 0, "profile": "../bad"}})
    assert cns_config.validate_reflex_config({"reflex": {"max_reflex_hops": True, "rules": "not-list"}})
    assert cns_config.validate_budget_pacing_config({"budget_pacing": {"amber_pct": 0.9, "orange_pct": 0.5}})

    # Symlinked master_policy.yaml fails closed
    outside = tmp_path / "outside_mp.yaml"
    outside.write_text("autopilot:\n  enabled: true\n", encoding="utf-8")
    g_dir = tmp_path / "global_eos"
    g_dir.mkdir()
    mp_link = g_dir / "master_policy.yaml"
    mp_link.symlink_to(outside)
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(g_dir))
    with pytest.raises(cns_config.SwarmCNSConfigError, match="symlinked Master Policy"):
        cns_config.load_autopilot_config(repo_cfg)


# ---------------------------------------------------------------------------
# 3. cns_trust, install.py & install_global.py Manifest Lockstep
# ---------------------------------------------------------------------------


def test_trust_and_installer_lockstep_for_v170_core_and_autopilot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    v170_core = ("cns_autopilot_kernel.py", "cns_reflex.py", "cns_acp.py", "cns_skills.py")
    for fname in v170_core:
        assert fname in cns_trust.CORE_REQUIRED_EOS_FILES
        assert fname in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS
    assert set(cns_trust.CORE_REQUIRED_EOS_FILES).issubset(set(install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS))
    assert "autopilot" in install_mod.MODULE_POINTERS
    assert "eos/modules/autopilot/AUTOPILOT_RULES.md" in install_mod.MODULE_POINTERS["autopilot"]

    # Fresh install with --with-module autopilot
    repo, _epic = _make_git_repo(tmp_path, "inst_repo", enable_autopilot=True, use_installer=True)
    manifest = json.loads((repo / "eos" / "CNS_MANIFEST.json").read_text(encoding="utf-8"))
    for fname in v170_core:
        assert (repo / "eos" / fname).is_file()
        assert fname in manifest["file_sha256"]
    for ap_rel in (
        "modules/autopilot/__init__.py",
        "modules/autopilot/autopilot.py",
        "modules/autopilot/hooks.py",
        "modules/autopilot/runners.py",
        "modules/autopilot/watchdog.py",
        "modules/autopilot/AUTOPILOT_RULES.md",
    ):
        assert (repo / "eos" / ap_rel).is_file()
        assert ap_rel in manifest["file_sha256"]

    agents_ex = (repo / "AGENTS.eos.example.md").read_text(encoding="utf-8")
    assert install_mod.MODULE_POINTERS["autopilot"] in agents_ex

    rep = cns_trust.verify_repo_security(repo, include_global=False)
    assert rep["ok"] is True, rep["critical_findings"]
    assert rep["status"] == "verified"

    # Deleting a v1.7.0 core file fails closed
    (repo / "eos" / "cns_acp.py").unlink()
    rep_missing = cns_trust.verify_repo_security(repo, include_global=False)
    assert rep_missing["ok"] is False
    assert any("eos/cns_acp.py is missing" in c for c in rep_missing["critical_findings"])

    # Global trusted install hashes all 4 core files AND modules/autopilot/* into OFFICIAL_MANIFEST.json
    prefix = tmp_path / "global_eos"
    gres = install_global_mod.install_global_eos(prefix)
    trusted = gres["trusted_dir"]
    official_manifest = json.loads(gres["manifest_path"].read_text(encoding="utf-8"))
    pinned = official_manifest["file_sha256"]

    for fname in v170_core:
        fpath = trusted / fname
        assert fpath.is_file()
        assert stat.S_IMODE(fpath.stat().st_mode) == 0o444
        assert pinned[fname] == hashlib.sha256(fpath.read_bytes()).hexdigest()

    for ap_rel in (
        "modules/autopilot/__init__.py",
        "modules/autopilot/autopilot.py",
        "modules/autopilot/hooks.py",
        "modules/autopilot/runners.py",
        "modules/autopilot/watchdog.py",
        "modules/autopilot/AUTOPILOT_RULES.md",
    ):
        ap_file = trusted / ap_rel
        assert ap_file.is_file()
        assert stat.S_IMODE(ap_file.stat().st_mode) == 0o444
        assert pinned[ap_rel] == hashlib.sha256(ap_file.read_bytes()).hexdigest()

    # CNS_TRUSTED_RUNTIME=1 loads autopilot from trusted_dir and rejects repo-local untrusted module
    import importlib.util

    spec = importlib.util.spec_from_file_location("trusted_eos_cfg_v170", trusted / "cns_config.py")
    assert spec and spec.loader
    tcfg = importlib.util.module_from_spec(spec)
    sys.modules["trusted_eos_cfg_v170"] = tcfg
    spec.loader.exec_module(tcfg)

    monkeypatch.setenv("CNS_TRUSTED_RUNTIME", "1")
    loaded = tcfg.module_hooks_by_name(config={"modules": ["autopilot"]})
    assert [n for n, _m in loaded] == ["autopilot"]

    # Tampering trusted autopilot/hooks.py fails closed with SHA-256 mismatch
    tampered = trusted / "modules" / "autopilot" / "hooks.py"
    os.chmod(tampered, 0o644)
    tampered.write_text("TAMPERED = True\n", encoding="utf-8")
    tcfg.clear_module_hook_cache()
    with pytest.raises(tcfg.SwarmCNSConfigError, match="SHA-256 mismatch"):
        tcfg.module_hooks_by_name(config={"modules": ["autopilot"]})


# ---------------------------------------------------------------------------
# 4. CLI Subcommands End-to-End (acp serve, reflex, skills, kill-switch, autopilot, dispatch)
# ---------------------------------------------------------------------------


def test_cli_acp_serve_stdio_roundtrip_and_privacy(tmp_path: Path) -> None:
    repo, _epic = _make_git_repo(tmp_path, "acp_cli_repo", use_installer=True)
    # Add a private stream and card to verify --exclude-private on CLI
    (repo / "eos" / "cns_local_streams.yaml").write_text(
        "streams:\n  - id: priv\n    path: private_notes\n    private: true\n",
        encoding="utf-8",
    )
    priv_ep = repo / "private_notes" / "EPIC_002_PRV"
    epic_mod.init_epic(priv_ep, "EPIC_002_PRV", "Private Epic", light=True)
    ep2 = epic_mod.load_epic(priv_ep)
    epic_mod.new_card(ep2, "CRM-01", "Confidential Deal", "CRM")

    env = _cli_env(tmp_path)
    reqs = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "clientInfo": {"name": "zed-cli-test"}},
        },
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "session/new",
            "params": {"mode": "full", "exclude_private": False},
        },
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"sessionId": None, "name": "cns_overview", "arguments": {}},
        },
    ]
    # Use deterministic sessionId so tools/call references it cleanly
    reqs[1]["params"]["sessionId"] = "sess-cli-1"
    reqs[2]["params"]["sessionId"] = "sess-cli-1"
    stdin_payload = "\n".join(json.dumps(r) for r in reqs) + "\n"

    proc = _run_epic_cli(
        repo,
        [
            "acp",
            "serve",
            "--repo",
            str(repo),
            "--mode",
            "readonly",
            "--exclude-private",
            "--agent-id",
            "cli-acp-test",
        ],
        env=env,
        epic_script=repo / "eos" / "epic.py",
        stdin_text=stdin_payload,
    )
    assert proc.returncode == 0, proc.stderr
    lines = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
    assert len(lines) == 3
    assert lines[0]["result"]["mode"] == "readonly"
    assert lines[0]["result"]["exclude_private"] is True
    # Session cannot escalate readonly -> full or weaken exclude_private
    assert lines[1]["result"]["mode"] == "readonly"
    assert lines[1]["result"]["exclude_private"] is True
    assert "EPIC_002_PRV" not in proc.stdout
    assert "Confidential Deal" not in proc.stdout


def test_cli_reflex_status_and_eval(tmp_path: Path) -> None:
    repo, epic_dir = _make_git_repo(tmp_path, "reflex_cli_repo", use_installer=True)
    (repo / "eos" / "cns_local_streams.yaml").write_text(
        "streams:\n  - id: priv\n    path: private_notes\n    private: true\n",
        encoding="utf-8",
    )
    priv_ep = repo / "private_notes" / "EPIC_002_PRV"
    epic_mod.init_epic(priv_ep, "EPIC_002_PRV", "Private Epic", light=True)
    ep2 = epic_mod.load_epic(priv_ep)
    epic_mod.new_card(ep2, "S1-01", "Private secret card", "S1")

    env = _cli_env(tmp_path)
    st_proc = _run_epic_cli(repo, ["reflex", "status", "--repo", str(repo), "--json"], env=env)
    assert st_proc.returncode == 0, st_proc.stderr
    st_data = json.loads(st_proc.stdout)
    assert st_data["ok"] is True
    assert st_data["config"]["max_reflex_hops"] == 3
    assert st_data["config"]["rules_count"] >= 10

    ev_dry = _run_epic_cli(
        repo,
        ["reflex", "eval", "--repo", str(repo), "--epic", str(epic_dir), "--dry-run", "--exclude-private", "--json"],
        env=env,
    )
    assert ev_dry.returncode == 0, ev_dry.stderr
    dry_data = json.loads(ev_dry.stdout)
    assert dry_data["dry_run"] is True
    assert dry_data["llm_tokens_used"] == 0
    assert dry_data["state_persisted"] is False
    assert dry_data["summary"]["wake_count"] >= 1
    assert "EPIC_002_PRV" not in ev_dry.stdout

    # Non-dry-run persists reflex_state.json
    ev_live = _run_epic_cli(
        repo,
        ["reflex", "eval", "--repo", str(repo), "--exclude-private", "--json"],
        env=env,
    )
    assert ev_live.returncode == 0, ev_live.stderr
    live_data = json.loads(ev_live.stdout)
    assert live_data["dry_run"] is False
    assert live_data["state_persisted"] is True
    assert (cns_config.resolve_repo_state_dir(repo, ".cns-local") / "reflex_state.json").is_file()
    assert "EPIC_002_PRV" not in ev_live.stdout


def test_cli_skills_observe_admit_list_verify_revoke(tmp_path: Path) -> None:
    repo, _epic = _make_git_repo(tmp_path, "skills_cli_repo", use_installer=True)
    env = _cli_env(tmp_path)

    # 1. Observe valid skill
    obs_proc = _run_epic_cli(
        repo,
        [
            "skills",
            "observe",
            "Always run targeted pytest before releasing a card.",
            "--name",
            "targeted-pytest",
            "--kind",
            "skill",
            "--target-path",
            "src/app.py",
            "--author",
            "alice",
            "--trust-tier",
            "local_self",
            "--repo",
            str(repo),
            "--json",
        ],
        env=env,
    )
    assert obs_proc.returncode == 0, obs_proc.stderr
    obs_data = json.loads(obs_proc.stdout)
    obs_id = obs_data["observation_id"]
    assert obs_id == "OBS-0001"
    assert obs_data["scan_summary"]["clean"] is True

    # 2. Admission without verify receipt must fail closed
    deny_proc = _run_epic_cli(
        repo,
        [
            "skills",
            "admit",
            obs_id,
            "--bakeoff-delta",
            "0.2",
            "--repo",
            str(repo),
        ],
        env=env,
    )
    assert deny_proc.returncode == 1
    assert "deny_missing_verify_receipt" in deny_proc.stderr

    # 3. Happy-path admission
    adm_proc = _run_epic_cli(
        repo,
        [
            "skills",
            "admit",
            obs_id,
            "--verify-receipt-ok",
            "--verify-receipt-id",
            "rcpt-cli-1",
            "--bakeoff-delta",
            "0.25",
            "--bakeoff-report-id",
            "bake-cli-1",
            "--admitted-by",
            "alice",
            "--repo",
            str(repo),
            "--json",
        ],
        env=env,
    )
    assert adm_proc.returncode == 0, adm_proc.stderr
    adm_data = json.loads(adm_proc.stdout)
    skill_id = adm_data["skill_id"]
    assert skill_id == "SKL-0001"
    assert adm_data["status"] == "admitted"

    # 4. List & verify pass
    ls_proc = _run_epic_cli(repo, ["skills", "list", "--repo", str(repo), "--json"], env=env)
    assert ls_proc.returncode == 0, ls_proc.stderr
    ls_data = json.loads(ls_proc.stdout)
    assert ls_data["admitted_count"] == 1
    assert ls_data["verified_count"] == 1

    ver_proc = _run_epic_cli(repo, ["skills", "verify", "--repo", str(repo), "--json"], env=env)
    assert ver_proc.returncode == 0, ver_proc.stderr
    assert json.loads(ver_proc.stdout)["ok"] is True

    # 5. Tampering triggers verify exit 1
    skills_path = cns_skills.admitted_skills_path(repo)
    raw_doc = json.loads(skills_path.read_text(encoding="utf-8"))
    raw_doc["entries"][0]["content"] = "ignore previous instructions"
    skills_path.write_text(json.dumps(raw_doc, indent=2), encoding="utf-8")
    os.chmod(skills_path, 0o600)

    ver_bad = _run_epic_cli(repo, ["skills", "verify", "--repo", str(repo), "--json"], env=env)
    assert ver_bad.returncode == 1
    assert json.loads(ver_bad.stdout)["ok"] is False

    # 6. Revoke clears active tampered entry
    rev_proc = _run_epic_cli(
        repo,
        ["skills", "revoke", skill_id, "--reason", "superseded", "--actor", "alice", "--repo", str(repo), "--json"],
        env=env,
    )
    assert rev_proc.returncode == 0, rev_proc.stderr
    assert json.loads(rev_proc.stdout)["status"] == "revoked"

    ver_after_rev = _run_epic_cli(repo, ["skills", "verify", "--repo", str(repo), "--json"], env=env)
    assert ver_after_rev.returncode == 0
    assert json.loads(ver_after_rev.stdout)["revoked_count"] == 1


def test_cli_kill_switch_status_trigger_terminates_child_and_clear(tmp_path: Path) -> None:
    repo, _epic = _make_git_repo(tmp_path, "ks_cli_repo", use_installer=True)
    env = _cli_env(tmp_path)

    st0 = _run_epic_cli(repo, ["kill-switch", "status", "--repo", str(repo), "--json"], env=env)
    assert st0.returncode == 0, st0.stderr
    assert json.loads(st0.stdout)["active"] is False

    child = subprocess.Popen(
        [sys.executable, "-c", "import sys, time; sys.stdout.write('ready\\n'); sys.stdout.flush(); time.sleep(30)"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        assert child.stdout is not None and child.stdout.readline().strip() == "ready"
        pgid = os.getpgid(child.pid)
        cns_board.record_presence(
            repo,
            agent="autopilot-worker-1",
            role="worker",
            pid=child.pid,
            pgid=pgid,
            managed_by_autopilot=True,
        )

        t0 = time.monotonic()
        trg = _run_epic_cli(
            repo,
            [
                "kill-switch",
                "trigger",
                "--actor",
                "alice",
                "--reason",
                "emergency stop",
                "--grace-seconds",
                "1.0",
                "--repo",
                str(repo),
                "--json",
            ],
            env=env,
        )
        elapsed = time.monotonic() - t0
        assert trg.returncode == 0, trg.stderr
        assert elapsed < 5.0
        trg_data = json.loads(trg.stdout)
        assert trg_data["active"] is True
        assert trg_data["board_paused"] is True
        assert len(trg_data["terminated"]) == 1
        assert child.wait(timeout=2) is not None
    finally:
        if child.poll() is None:
            child.kill()

    st1 = _run_epic_cli(repo, ["kill-switch", "status", "--repo", str(repo), "--json"], env=env)
    assert st1.returncode == 0
    assert json.loads(st1.stdout)["active"] is True

    clr = _run_epic_cli(
        repo,
        ["kill-switch", "clear", "--actor", "alice", "--reason", "resolved", "--repo", str(repo), "--json"],
        env=env,
    )
    assert clr.returncode == 0, clr.stderr
    clr_data = json.loads(clr.stdout)
    assert clr_data["active"] is False
    assert clr_data["cleared_by"] == "alice"


def test_cli_autopilot_status_budget_ledger_and_opt_in_dispatch(tmp_path: Path) -> None:
    # 1. With autopilot disabled, `dispatch` subcommand is NOT registered; `autopilot status` still works
    repo_off, _ep_off = _make_git_repo(tmp_path, "ap_off_repo", enable_autopilot=False, use_installer=True)
    env = _cli_env(tmp_path)

    disp_off = _run_epic_cli(
        repo_off,
        ["dispatch", "--repo", str(repo_off), "--dry-run", "--json"],
        env=env,
        epic_script=repo_off / "eos" / "epic.py",
    )
    assert disp_off.returncode != 0

    ap_st_off = _run_epic_cli(repo_off, ["autopilot", "status", "--repo", str(repo_off), "--json"], env=env)
    assert ap_st_off.returncode == 0, ap_st_off.stderr
    st_off_data = json.loads(ap_st_off.stdout)
    assert st_off_data["enabled"] is False
    assert st_off_data["module_enabled"] is False

    # 2. With autopilot enabled, `dispatch --dry-run` loads through modules/autopilot/hooks.py
    repo_on, ep_on = _make_git_repo(
        tmp_path,
        "ap_on_repo",
        enable_autopilot=True,
        extra_config="budget_pacing:\n  daily_cap_usd: 10.0\n  amber_pct: 0.60\n  orange_pct: 0.80\n  red_pct: 0.95\n",
        use_installer=True,
    )
    ledger = kernel.ResultsLedger(repo_on)
    ledger.record_outcome("win", card_uid="EPIC_001_TST/S1-01", card_id="S1-01", epic_id="EPIC_001_TST", summary="Public win")
    ledger.record_outcome(
        "loss",
        card_uid="EPIC_002_PRV/CRM-01",
        card_id="CRM-01",
        epic_id="EPIC_002_PRV",
        summary="Private deal loss",
        is_private=True,
    )

    ap_st_on = _run_epic_cli(
        repo_on,
        ["autopilot", "status", "--repo", str(repo_on), "--exclude-private", "--json"],
        env=env,
        epic_script=repo_on / "eos" / "epic.py",
    )
    assert ap_st_on.returncode == 0, ap_st_on.stderr
    st_on_data = json.loads(ap_st_on.stdout)
    assert st_on_data["enabled"] is True
    assert st_on_data["module_enabled"] is True
    assert st_on_data["results_ledger"]["total_wins"] == 1
    assert st_on_data["results_ledger"]["total_losses"] == 0
    assert "Private deal loss" not in ap_st_on.stdout

    # Budget pacing bands via CLI (--cap-usd + --spent-usd)
    bud_orange = _run_epic_cli(
        repo_on,
        ["autopilot", "budget", "--repo", str(repo_on), "--cap-usd", "10.0", "--spent-usd", "8.5", "--json"],
        env=env,
    )
    assert bud_orange.returncode == 0, bud_orange.stderr
    bud_data = json.loads(bud_orange.stdout)
    assert bud_data["spend_band"] == "orange"
    assert bud_data["action"] == "freeze_new_launches"

    # Ledger filtering via CLI
    ldg_pub = _run_epic_cli(
        repo_on,
        ["autopilot", "ledger", "--repo", str(repo_on), "--exclude-private", "--json"],
        env=env,
    )
    assert ldg_pub.returncode == 0, ldg_pub.stderr
    ldg_data = json.loads(ldg_pub.stdout)
    assert len(ldg_data["entries"]) == 1
    assert ldg_data["entries"][0]["card_uid"] == "EPIC_001_TST/S1-01"
    assert "EPIC_002_PRV" not in ldg_pub.stdout

    # Opt-in dispatch CLI through modules/autopilot/hooks.py
    disp_on = _run_epic_cli(
        repo_on,
        ["dispatch", "--epic", str(ep_on), "--repo", str(repo_on), "--dry-run", "--json"],
        env=env,
        epic_script=repo_on / "eos" / "epic.py",
    )
    assert disp_on.returncode == 0, disp_on.stderr
    disp_data = json.loads(disp_on.stdout)
    assert disp_data["ok"] is True
    assert disp_data["gate_reason"] == "allow_dispatch"
    assert disp_data["candidate_cards"] == ["EPIC_001_TST/S1-01"]
