"""Tests for S1-02: Official EOS Antigravity Plugin & Multi-IDE Installer."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
BUNDLE_DIR = ROOT / "plugins" / "antigravity-swarmcns"
INSTALLER_SCRIPT = ROOT / "scripts" / "install_plugin.py"
FRAMEWORK_DIR = ROOT / "framework"

if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_rules_lint  # noqa: E402
from cns_version import CNS_VERSION  # noqa: E402

_LOCAL_PATH_RE = re.compile(r"(?:/" + r"Users/[A-Za-z0-9._-]+/|/" + r"home/[A-Za-z0-9._-]+/)")


def _run_installer(args: list[str], *, use_python3: bool = False) -> subprocess.CompletedProcess[str]:
    exe = "python3" if use_python3 else sys.executable
    return subprocess.run(
        [exe, str(INSTALLER_SCRIPT), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )


def test_plugin_manifest_and_mcp_config_are_valid():
    manifest_path = BUNDLE_DIR / "plugin.json"
    mcp_path = BUNDLE_DIR / "mcp_config.json"
    readme_path = BUNDLE_DIR / "README.md"
    assert manifest_path.is_file()
    assert mcp_path.is_file()
    assert readme_path.is_file()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    allowed_antigravity_keys = {
        "$schema",
        "name",
        "displayName",
        "version",
        "description",
        "author",
        "homepage",
        "repository",
        "license",
        "logo",
        "suggestedPrompts",
        "disabled",
    }
    assert set(manifest).issubset(allowed_antigravity_keys), (
        f"Unexpected non-schema top-level keys in plugins/antigravity-swarmcns/plugin.json: "
        f"{sorted(set(manifest) - allowed_antigravity_keys)}"
    )
    assert manifest["$schema"] == "https://antigravity.google/schemas/v1/plugin.json"
    assert manifest["name"] == "cns"
    assert manifest["displayName"] == "SwarmCNS"
    assert manifest["version"] == CNS_VERSION
    assert manifest["author"] == {"name": "Nova Spivack", "url": "https://github.com/novaspivack"}
    assert manifest["homepage"] == "https://swarmcns.ai"
    assert manifest["repository"] == "https://github.com/swarmcns/swarmcns"
    assert isinstance(manifest["description"], str) and len(manifest["description"].strip()) >= 20
    assert isinstance(manifest["suggestedPrompts"], list) and len(manifest["suggestedPrompts"]) == 3

    assert manifest["logo"] == "assets/logo.svg"
    assert (BUNDLE_DIR / manifest["logo"]).is_file()
    assert (BUNDLE_DIR / "skills" / "cns-workflow" / "SKILL.md").is_file()
    assert (BUNDLE_DIR / "rules" / "AGENTS.md").is_file()

    mcp = json.loads(mcp_path.read_text(encoding="utf-8"))
    cns_srv = mcp["mcpServers"]["cns"]
    assert cns_srv["command"] == "~/.cns/bin/cns"
    assert cns_srv["args"] == ["mcp", "serve", "--profile", "cos"]


def test_logo_svg_hygiene():
    svg_path = BUNDLE_DIR / "assets" / "logo.svg"
    assert svg_path.is_file()
    text = svg_path.read_text(encoding="utf-8")

    root = ET.fromstring(text)
    assert root.tag.endswith("svg")
    for elem in root.iter():
        tag_name = elem.tag.rsplit("}", 1)[-1].lower()
        assert tag_name not in ("script", "foreignobject", "iframe")
        for attr_name, attr_val in elem.attrib.items():
            low_name = attr_name.lower()
            low_val = attr_val.strip().lower()
            assert not low_name.startswith("on"), f"Unexpected event handler {attr_name!r}"
            assert "javascript:" not in low_val
            if low_name in ("href", "xlink:href", "src"):
                assert not low_val.startswith(("http://", "https://", "//"))

    urls = re.findall(r"https?://[^\s'\"<>)]+", text, flags=re.IGNORECASE)
    assert all(u == "http://www.w3.org/2000/svg" for u in urls), f"Unexpected external URLs in SVG: {urls}"


def test_skill_frontmatter_and_core_workflow_coverage():
    skill_path = BUNDLE_DIR / "skills" / "cns-workflow" / "SKILL.md"
    text = skill_path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    fm_end = text.find("\n---\n", 4)
    assert fm_end != -1
    fm = yaml.safe_load(text[4:fm_end])
    assert fm["name"] == "cns-workflow"
    assert isinstance(fm["description"], str) and fm["description"].strip()

    body = text[fm_end + 5 :]
    for required_token in (
        "specs/CNS_HOME.md",
        "_cns/STATE.md",
        "_cns/DECISIONS.md",
        "epic.py claim",
        "epic.py verify",
        "board post --to-epic",
        "board read --for coordinator --unread",
        "stale --strict",
        "validate --strict",
        "--role program-lead",
        "--no-global",
        "~/.cns/bin/cns",
    ):
        assert required_token in body, f"Missing expected workflow guidance {required_token!r}"


def test_plugin_rules_pass_check_rules_strict():
    rules_path = BUNDLE_DIR / "rules" / "AGENTS.md"
    text = rules_path.read_text(encoding="utf-8")
    assert not text.startswith("---"), "Plugin rules/AGENTS.md must be plain markdown without YAML frontmatter"
    assert len(text) < 3000

    report = cns_rules_lint.lint_repo_rules(ROOT, extra_files=[rules_path])
    assert report["strict_ok"] is True, report["findings"]
    assert report["counts"]["errors"] == 0
    assert report["counts"]["warnings"] == 0

    cli = subprocess.run(
        [sys.executable, str(FRAMEWORK_DIR / "epic.py"), "check-rules", "--strict", "--extra-file", str(rules_path)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert cli.returncode == 0, cli.stdout + cli.stderr


def test_zero_machine_local_paths_in_bundle_and_installer():
    extra_marketplace_files = [
        ROOT / "AGENTS.md",
        ROOT / "pyproject.toml",
        ROOT / "server.json",
        ROOT / ".claude-plugin" / "marketplace.json",
        ROOT / ".claude-plugin" / "plugin.json",
        ROOT / ".cursor-plugin" / "plugin.json",
        ROOT / "examples" / "integrations" / "hermes-plugin-catalog-swarmcns.yaml",
        *(
            p
            for p in sorted((ROOT / "swarmcns_pkg").rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
        ),
        *(
            p
            for p in sorted((ROOT / "plugins" / "agent-plugin").rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
        ),
        *(
            p
            for p in sorted((ROOT / "plugins" / "hermes-swarmcns").rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
        ),
    ]
    files_to_scan = [
        INSTALLER_SCRIPT,
        *(
            p
            for p in sorted(BUNDLE_DIR.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
        ),
        *extra_marketplace_files,
    ]
    for path in files_to_scan:
        content = path.read_text(encoding="utf-8")
        m = _LOCAL_PATH_RE.search(content)
        assert m is None, f"Found machine-local path {m.group(0)!r} in {path}"


@pytest.mark.parametrize(
    ("target", "expected_rel_files", "preserved_user_file", "preserved_content"),
    [
        (
            "antigravity",
            [
                "plugins/cns/README.md",
                "plugins/cns/plugin.json",
                "plugins/cns/hooks.json",
                "plugins/cns/hooks/cns_board_poll.py",
                "plugins/cns/mcp_config.json",
                "plugins/cns/assets/logo.svg",
                "plugins/cns/rules/AGENTS.md",
                "plugins/cns/skills/cns-workflow/SKILL.md",
            ],
            "config.json",
            '{"keep": true}\n',
        ),
        (
            "claude",
            [
                "cns-mcp.snippet.json",
                "skills/cns-workflow/SKILL.md",
                "cns-claude.snippet.md",
                ".cns-plugin.json",
            ],
            "CLAUDE.md",
            "# Personal Claude Instructions\n",
        ),
        (
            "cursor",
            [
                "cns-mcp.snippet.json",
                "rules/cns.mdc",
                "skills/cns-workflow/SKILL.md",
                ".cns-plugin.json",
            ],
            "mcp.json",
            '{"mcpServers": {"other": {"command": "echo"}}}\n',
        ),
        (
            "codex",
            [
                "cns-mcp.snippet.toml",
                "cns-mcp.snippet.json",
                "skills/cns-workflow/SKILL.md",
                "cns-agents.snippet.md",
                ".cns-plugin.json",
            ],
            "AGENTS.md",
            "# Personal Codex Instructions\n",
        ),
    ],
)
def test_install_plugin_lifecycle_all_targets(
    tmp_path: Path,
    target: str,
    expected_rel_files: list[str],
    preserved_user_file: str,
    preserved_content: str,
):
    prefix = tmp_path / f"prefix_{target}"
    cns_home = tmp_path / "cns_home_missing"

    # 1. Dry-run writes zero files and creates no directories inside prefix.
    dry = _run_installer(
        ["--target", target, "--prefix", str(prefix), "--eos-home", str(cns_home), "--dry-run", "--json"]
    )
    assert dry.returncode == 0, dry.stdout + dry.stderr
    dry_data = json.loads(dry.stdout)
    assert dry_data["ok"] is True
    assert dry_data["status"] == "dry_run"
    assert dry_data["target"] == target
    assert dry_data["global_cli_installed"] is False
    assert "install_global.py" in dry_data["global_cli_hint"]
    assert not prefix.exists()
    assert not cns_home.exists()

    # Pre-seed an existing user file in prefix to verify it is never clobbered.
    prefix.mkdir(parents=True, exist_ok=True)
    user_file = prefix / preserved_user_file
    user_file.write_text(preserved_content, encoding="utf-8")

    # 2. Initial install succeeds and creates expected files.
    inst = _run_installer(["--target", target, "--prefix", str(prefix), "--eos-home", str(cns_home), "--json"])
    assert inst.returncode == 0, inst.stdout + inst.stderr
    inst_data = json.loads(inst.stdout)
    assert inst_data["ok"] is True
    assert inst_data["status"] == "installed"
    assert inst_data["version"] == CNS_VERSION
    assert inst_data["global_cli_installed"] is False
    assert "install_global.py" in inst_data["global_cli_hint"]
    assert user_file.read_text(encoding="utf-8") == preserved_content

    for rel in expected_rel_files:
        assert (prefix / rel).is_file(), f"Missing expected installed artifact {rel} for target {target}"

    if target == "antigravity":
        hook_mode = (prefix / "plugins" / "cns" / "hooks" / "cns_board_poll.py").stat().st_mode
        assert hook_mode & 0o111, "Installed cns_board_poll.py must preserve executable permissions"

    if target == "cursor":
        mdc_text = (prefix / "rules" / "cns.mdc").read_text(encoding="utf-8")
        assert mdc_text.startswith("---\n") and "alwaysApply: true" in mdc_text
    if target == "codex":
        toml_text = (prefix / "cns-mcp.snippet.toml").read_text(encoding="utf-8")
        assert "[mcp_servers.cns]" in toml_text and "~/.cns/bin/cns" in toml_text
    if target in ("claude", "cursor", "codex"):
        stamp_raw = (prefix / ".cns-plugin.json").read_text(encoding="utf-8")
        assert stamp_raw.endswith("\n")
        stamp = json.loads(stamp_raw)
        assert stamp == {"name": "cns", "target": target, "version": CNS_VERSION}

    # 3. Re-installing without --upgrade refuses to overwrite existing files.
    first_installed = prefix / expected_rel_files[0]
    first_installed.write_text("custom-sentinel-content\n", encoding="utf-8")
    second = _run_installer(["--target", target, "--prefix", str(prefix), "--eos-home", str(cns_home), "--json"])
    assert second.returncode != 0
    second_data = json.loads(second.stdout)
    assert second_data["ok"] is False
    assert second_data["status"] == "already_installed"
    assert first_installed.read_text(encoding="utf-8") == "custom-sentinel-content\n"
    assert user_file.read_text(encoding="utf-8") == preserved_content

    # 4. --upgrade refreshes EOS files cleanly when global CLI exists, leaving user files intact.
    (cns_home / "bin").mkdir(parents=True, exist_ok=True)
    (cns_home / "bin" / "eos").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

    up = _run_installer(
        ["--target", target, "--prefix", str(prefix), "--eos-home", str(cns_home), "--upgrade", "--json"]
    )
    assert up.returncode == 0, up.stdout + up.stderr
    up_data = json.loads(up.stdout)
    assert up_data["ok"] is True
    assert up_data["status"] == "upgraded"
    assert up_data["global_cli_installed"] is True
    assert up_data["global_cli_hint"] == ""
    assert first_installed.read_text(encoding="utf-8") != "custom-sentinel-content\n"
    assert user_file.read_text(encoding="utf-8") == preserved_content


def test_install_plugin_human_output_and_stdlib_only_python3(tmp_path: Path):
    prefix = tmp_path / "human_ag"
    cns_home = tmp_path / "missing_eos"

    res = _run_installer(
        ["--target", "antigravity", "--prefix", str(prefix), "--eos-home", str(cns_home)],
        use_python3=True,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert f"Installed SwarmCNS v{CNS_VERSION}" in res.stdout
    assert "scripts/install_global.py" in res.stdout
    assert (prefix / "plugins" / "cns" / "plugin.json").is_file()

    dup = _run_installer(
        ["--target", "antigravity", "--prefix", str(prefix), "--eos-home", str(cns_home)],
        use_python3=True,
    )
    assert dup.returncode != 0
    assert "--upgrade" in dup.stderr


def test_detect_installed_plugins_stamped_legacy_empty_and_oserror(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import install_plugin  # noqa: E402

    assert install_plugin._load_bundle_version(tmp_path / "missing_bundle") == "1.2.1"

    empty_home = tmp_path / "empty_home"
    empty_home.mkdir()
    assert install_plugin.detect_installed_plugins(home_dir=empty_home) == []

    home = tmp_path / "multi_home"
    # Stamped Antigravity (older version)
    ag_dir = home / ".gemini" / "config" / "plugins" / "eos"
    ag_dir.mkdir(parents=True)
    (ag_dir / "plugin.json").write_text('{"name": "eos", "version": "1.2.0"}\n', encoding="utf-8")

    # Legacy un-stamped Claude install (v1.2.0 style without .eos-plugin.json)
    cl_dir = home / ".claude"
    (cl_dir / "skills" / "cns-workflow").mkdir(parents=True)
    (cl_dir / "cns-mcp.snippet.json").write_text('{"mcpServers": {}}\n', encoding="utf-8")
    (cl_dir / "skills" / "cns-workflow" / "SKILL.md").write_text("# skill\n", encoding="utf-8")

    # Stamped Cursor install (current version)
    cur_dir = home / ".cursor"
    cur_dir.mkdir(parents=True)
    (cur_dir / ".eos-plugin.json").write_text(
        json.dumps({"name": "eos", "target": "cursor", "version": CNS_VERSION}) + "\n",
        encoding="utf-8",
    )

    found = install_plugin.detect_installed_plugins(home_dir=home)
    by_target = {item["target"]: item for item in found}
    assert set(by_target) == {"antigravity", "claude", "cursor"}
    assert by_target["antigravity"]["version"] == "1.2.0"
    assert by_target["antigravity"]["legacy_unstamped"] is False
    assert by_target["claude"]["version"] is None
    assert by_target["claude"]["legacy_unstamped"] is True
    assert by_target["cursor"]["version"] == CNS_VERSION
    assert by_target["cursor"]["legacy_unstamped"] is False

    # OSError resilience on sandboxed home
    orig_is_file = Path.is_file

    def _boom_is_file(self: Path) -> bool:
        if ".codex" in self.parts:
            raise PermissionError("sandbox denied")
        return orig_is_file(self)

    monkeypatch.setattr(Path, "is_file", _boom_is_file)
    found_safe = install_plugin.detect_installed_plugins(home_dir=home)
    assert {item["target"] for item in found_safe} == {"antigravity", "claude", "cursor"}


def test_target_all_fail_closed_and_selective_upgrade(tmp_path: Path):
    home = tmp_path / "user_home"
    cns_home = tmp_path / "cns_home"
    (cns_home / "bin").mkdir(parents=True)
    (cns_home / "bin" / "eos").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

    # 1. --target all without --upgrade fails closed with exit 2 and creates nothing
    bad = _run_installer(["--target", "all", "--home-dir", str(home), "--json"])
    assert bad.returncode == 2
    bad_data = json.loads(bad.stdout)
    assert bad_data["ok"] is False
    assert "--upgrade" in bad_data["error"]
    assert not home.exists()

    # 2. --target all --upgrade --prefix is rejected cleanly with exit 2
    bad_prefix = _run_installer(["--target", "all", "--upgrade", "--prefix", str(tmp_path / "p")])
    assert bad_prefix.returncode == 2
    assert "--prefix" in bad_prefix.stderr

    # 3. --target all --upgrade on empty home is a clean noop creating zero IDE directories
    home.mkdir(parents=True)
    noop = _run_installer(
        ["--target", "all", "--upgrade", "--home-dir", str(home), "--eos-home", str(cns_home), "--json"]
    )
    assert noop.returncode == 0, noop.stdout + noop.stderr
    noop_data = json.loads(noop.stdout)
    assert noop_data["status"] == "noop"
    assert noop_data["targets"] == []
    assert list(home.iterdir()) == []

    # 4. Seed ONLY Antigravity (v1.2.0) and Claude (legacy un-stamped + user CLAUDE.md)
    ag_dir = home / ".gemini" / "config" / "plugins" / "eos"
    ag_dir.mkdir(parents=True)
    (ag_dir / "plugin.json").write_text('{"name": "eos", "version": "1.2.0"}\n', encoding="utf-8")

    cl_dir = home / ".claude"
    (cl_dir / "skills" / "cns-workflow").mkdir(parents=True)
    (cl_dir / "cns-mcp.snippet.json").write_text('{"mcpServers": {}}\n', encoding="utf-8")
    (cl_dir / "skills" / "cns-workflow" / "SKILL.md").write_text("# old skill\n", encoding="utf-8")
    (cl_dir / "CLAUDE.md").write_text("# Keep my personal Claude instructions\n", encoding="utf-8")

    # Dry run previews only antigravity + claude without writing .eos-plugin.json or touching cursor/codex
    dry = _run_installer(
        ["--target", "all", "--upgrade", "--dry-run", "--home-dir", str(home), "--eos-home", str(cns_home), "--json"]
    )
    assert dry.returncode == 0, dry.stdout + dry.stderr
    dry_data = json.loads(dry.stdout)
    assert dry_data["status"] == "dry_run"
    assert dry_data["targets"] == ["antigravity", "claude"]
    assert not (cl_dir / ".eos-plugin.json").exists()
    assert not (home / ".cursor").exists()
    assert not (home / ".codex").exists()

    # Live --target all --upgrade refreshes ONLY antigravity + claude, stamps claude, preserves CLAUDE.md
    up = _run_installer(
        ["--target", "all", "--upgrade", "--home-dir", str(home), "--eos-home", str(cns_home), "--json"],
        use_python3=True,
    )
    assert up.returncode == 0, up.stdout + up.stderr
    up_data = json.loads(up.stdout)
    assert up_data["ok"] is True
    assert up_data["status"] == "upgraded"
    assert up_data["version"] == CNS_VERSION
    assert up_data["targets"] == ["antigravity", "claude"]
    assert json.loads((home / ".gemini" / "config" / "plugins" / "cns" / "plugin.json").read_text(encoding="utf-8"))["version"] == CNS_VERSION
    assert json.loads((cl_dir / ".cns-plugin.json").read_text(encoding="utf-8"))["version"] == CNS_VERSION
    assert (cl_dir / "CLAUDE.md").read_text(encoding="utf-8") == "# Keep my personal Claude instructions\n"
    assert not (home / ".cursor").exists()
    assert not (home / ".codex").exists()


def test_detect_installed_plugins_rejects_symlinks_and_survives_non_utf8(tmp_path: Path):
    import importlib.util

    spec = importlib.util.spec_from_file_location("install_plugin", INSTALLER_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    home = tmp_path / "adv_home"
    # Non-UTF-8 bytes in Antigravity plugin.json must not crash with UnicodeDecodeError
    ag_dir = home / ".gemini" / "config" / "plugins" / "eos"
    ag_dir.mkdir(parents=True)
    (ag_dir / "plugin.json").write_bytes(b"\xff\xfe\x00invalid-utf8")

    # Symlinked .eos-plugin.json in Cursor pointing outside must NOT be followed/detected
    outside_secret = tmp_path / "outside.json"
    outside_secret.write_text('{"version": "0.1.0"}\n', encoding="utf-8")
    cur_dir = home / ".cursor"
    cur_dir.mkdir(parents=True)
    (cur_dir / ".eos-plugin.json").symlink_to(outside_secret)

    found = mod.detect_installed_plugins(home_dir=home)
    targets = {p["target"]: p for p in found}
    assert "antigravity" in targets
    assert targets["antigravity"]["version"] is None
    assert targets["antigravity"]["legacy_unstamped"] is True
    assert "cursor" not in targets


def test_marketplace_manifests_across_ecosystems():
    # 1. Antigravity hooks.json + pure-stdlib executable hook script
    hooks_path = BUNDLE_DIR / "hooks.json"
    hook_script = BUNDLE_DIR / "hooks" / "cns_board_poll.py"
    assert hooks_path.is_file()
    assert hook_script.is_file()
    assert hook_script.stat().st_mode & 0o111, "cns_board_poll.py must be executable (0o755)"

    hooks_cfg = json.loads(hooks_path.read_text(encoding="utf-8"))
    pre_inv = hooks_cfg["eos-live-board-directives"]["PreInvocation"]
    assert isinstance(pre_inv, list) and len(pre_inv) == 1
    assert pre_inv[0] == {
        "type": "command",
        "command": "python3 ./hooks/cns_board_poll.py",
        "timeout": 3,
    }

    import ast

    hook_tree = ast.parse(hook_script.read_text(encoding="utf-8"), filename=str(hook_script))
    imported_modules: set[str] = set()
    for node in ast.walk(hook_tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_modules.add(node.module.split(".")[0])
    banned = {"yaml", "urllib", "http", "socket", "ssl", "requests", "httpx", "aiohttp", "subprocess"}
    assert not (imported_modules & banned), f"cns_board_poll.py must be pure stdlib without net/yaml/subprocess: {imported_modules & banned}"

    # 2. Portable Agent Plugins v1.0.0 bundle (plugins/agent-plugin/) + Hermes catalog entry
    ap_dir = ROOT / "plugins" / "agent-plugin"
    ap_plugin = json.loads((ap_dir / "plugin.json").read_text(encoding="utf-8"))
    assert ap_plugin["$schema"] == "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    assert ap_plugin["name"] == "cns"
    assert ap_plugin["version"] == CNS_VERSION
    assert ap_plugin["author"] == {"name": "Nova Spivack", "url": "https://github.com/novaspivack"}
    assert ap_plugin["license"] == "Apache-2.0"
    assert set(ap_plugin).issubset(
        {"$schema", "name", "version", "description", "author", "homepage", "repository", "license", "keywords", "extensions"}
    )

    ap_mcp = json.loads((ap_dir / "mcp.json").read_text(encoding="utf-8"))
    assert set(ap_mcp) == {"$schema", "mcpServers"}
    assert ap_mcp["$schema"] == "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"
    ap_eos_srv = ap_mcp["mcpServers"]["cns"]
    assert set(ap_eos_srv).issubset({"type", "command", "args", "env", "cwd"})
    assert ap_eos_srv["type"] == "stdio"
    assert ap_eos_srv["command"] == "cns"
    assert "/" not in ap_eos_srv["command"] and "\\" not in ap_eos_srv["command"]
    assert ap_eos_srv["args"] == ["mcp", "serve", "--profile", "cos"]
    assert (ap_dir / "README.md").is_file()
    ap_skill = (ap_dir / "skills" / "cns-workflow" / "SKILL.md").read_text(encoding="utf-8")
    assert ap_skill.startswith("---\nname: cns-workflow\n")
    # Zero Python runtime files in configuration-only Agent Plugins v1 bundle
    assert not list(ap_dir.rglob("*.py"))

    # Legacy Hermes Python wrapper stays synced & backward-compatible
    hermes_dir = ROOT / "plugins" / "hermes-swarmcns"
    hermes_yaml = yaml.safe_load((hermes_dir / "plugin.yaml").read_text(encoding="utf-8"))
    assert hermes_yaml["name"] == "cns"
    assert hermes_yaml["version"] == CNS_VERSION
    assert hermes_yaml["requires_hermes"] == ">=0.21.6"
    assert hermes_yaml["author"] == "Nova Spivack"
    assert hermes_yaml["license"] == "Apache-2.0"
    assert hermes_yaml["entrypoint"] == "__init__.py"
    assert hermes_yaml["mcp_servers"]["cns"]["command"] == "~/.cns/bin/cns"
    assert hermes_yaml["mcp_servers"]["cns"]["args"] == ["mcp", "serve", "--profile", "cos"]
    assert (hermes_dir / "README.md").is_file()

    import importlib.util

    h_spec = importlib.util.spec_from_file_location("hermes_eos", hermes_dir / "__init__.py")
    assert h_spec and h_spec.loader
    h_mod = importlib.util.module_from_spec(h_spec)
    h_spec.loader.exec_module(h_mod)
    assert h_mod.get_mcp_server_config("cos") == {
        "name": "cns",
        "transport": "stdio",
        "command": "~/.cns/bin/cns",
        "args": ["mcp", "serve", "--profile", "cos"],
        "profile": "cos",
    }
    assert h_mod.get_mcp_server_config("readonly", repo=".")["args"] == [
        "mcp",
        "serve",
        "--profile",
        "readonly",
        "--repo",
        ".",
    ]
    with pytest.raises(ValueError):
        h_mod.get_mcp_server_config("invalid-profile")
    ctx: dict = {}
    reg = h_mod.register(ctx, profile="full")
    assert reg["version"] == CNS_VERSION
    assert ctx["mcp_servers"]["cns"]["profile"] == "full"

    catalog_yaml = yaml.safe_load(
        (ROOT / "examples" / "integrations" / "hermes-plugin-catalog-swarmcns.yaml").read_text(encoding="utf-8")
    )
    assert catalog_yaml["name"] == "cns"
    assert catalog_yaml["title"] == "SwarmCNS"
    assert catalog_yaml["maintainer"] == "Nova Spivack"
    assert catalog_yaml["tier"] == "community"
    assert catalog_yaml["category"] == "automation"
    assert catalog_yaml["repo"] == "https://github.com/swarmcns/swarmcns"
    assert catalog_yaml["subdir"] == "plugins/agent-plugin"
    assert catalog_yaml["version"] == CNS_VERSION
    assert catalog_yaml["requires_hermes"] == ">=0.21.6"
    assert "sha" in catalog_yaml
    assert "capabilities" in catalog_yaml

    # 3. Claude Code Plugin Marketplace (.claude-plugin/)
    cl_market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    cl_plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert cl_market["name"] == "cns-marketplace"
    assert cl_market["plugins"][0]["name"] == "cns"
    assert cl_market["plugins"][0]["version"] == CNS_VERSION
    assert cl_market["plugins"][0]["source"] == "./"
    assert cl_plugin["name"] == "cns"
    assert cl_plugin["version"] == CNS_VERSION
    assert cl_plugin["author"] == {"name": "Nova Spivack", "url": "https://github.com/novaspivack"}
    assert cl_plugin["license"] == "Apache-2.0"
    assert cl_plugin["skills"] == ["./.agents/skills/cns-workflow", "./.agents/skills/cns-govern"]
    assert cl_plugin["mcpServers"]["cns"] == {
        "command": "~/.cns/bin/cns",
        "args": ["mcp", "serve", "--profile", "cos"],
    }

    # 4. Cursor / Grok Build Marketplace (.cursor-plugin/plugin.json)
    cur_plugin = json.loads((ROOT / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert cur_plugin["name"] == "cns"
    assert cur_plugin["version"] == CNS_VERSION
    assert cur_plugin["displayName"]
    assert cur_plugin["author"] == {"name": "Nova Spivack", "url": "https://github.com/novaspivack"}
    assert cur_plugin["license"] == "Apache-2.0"
    assert (ROOT / cur_plugin["logo"]).is_file()
    assert cur_plugin["skills"] == ["./.agents/skills/cns-workflow", "./.agents/skills/cns-govern"]
    assert cur_plugin["mcpServers"]["cns"] == {
        "command": "~/.cns/bin/cns",
        "args": ["mcp", "serve", "--profile", "cos"],
    }

    # 5. Official MCP Registry (server.json) + PyPI packaging sync
    srv = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    assert srv["$schema"] == "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json"
    assert srv["name"] == "ai.swarmcns/swarmcns"
    assert srv["version"] == CNS_VERSION
    assert 1 <= len(srv["description"]) <= 100, (
        f"Official MCP Registry requires server.json description <= 100 chars, got {len(srv['description'])}"
    )
    assert srv["repository"]["url"] == "https://github.com/swarmcns/swarmcns"
    pkg = srv["packages"][0]
    assert pkg["registryType"] == "pypi"
    assert pkg["identifier"] == "swarmcns"
    assert pkg["version"] == CNS_VERSION
    assert pkg["runtimeHint"] == "uvx"
    assert pkg["transport"]["type"] == "stdio"
    assert pkg["metadata"]["profiles"]["readonly"]["tools"] == 40
    assert pkg["metadata"]["profiles"]["owner_readonly"]["tools"] == 40
    assert pkg["metadata"]["profiles"]["inbox_only"]["tools"] == 2
    assert pkg["metadata"]["profiles"]["cos"]["tools"] == 81
    assert pkg["metadata"]["profiles"]["full"]["tools"] == 83

    readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert (
        "<!-- mcp-name: ai.swarmcns/swarmcns -->" in readme_text
        or "<!-- mcp-name: io.github.swarmcns/swarmcns -->" in readme_text
    )

    pyproject_text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "swarmcns"' in pyproject_text
    assert f'version = "{CNS_VERSION}"' in pyproject_text
    assert 'cns = "swarmcns_pkg:main"' in pyproject_text
    assert 'cns-mcp = "swarmcns_pkg:main_mcp"' in pyproject_text
    assert 'eos = "swarmcns_pkg:main_legacy_eos"' in pyproject_text
    assert 'eos-mcp = "swarmcns_pkg:main_legacy_eos_mcp"' in pyproject_text


def test_pypi_eos_pkg_zero_trust_isolation_and_cli(tmp_path: Path):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import swarmcns_pkg

    assert swarmcns_pkg.__version__ == CNS_VERSION
    fw = swarmcns_pkg.resolve_framework_dir()
    assert (fw / "epic.py").is_file()

    untrusted_repo = tmp_path / "untrusted_repo"
    untrusted_repo.mkdir()
    untrusted_eos = untrusted_repo / "eos"
    untrusted_eos.mkdir()
    cleaned = swarmcns_pkg._prepare_isolated_sys_path(
        fw,
        ["--repo", str(untrusted_repo), "status"],
        current_sys_path=["", ".", str(tmp_path), str(untrusted_repo), str(untrusted_eos), "/usr/lib/python"],
        cwd=str(tmp_path),
    )
    assert cleaned[0] == str(fw.resolve())
    assert "" not in cleaned and "." not in cleaned
    assert str(tmp_path) not in cleaned
    assert str(untrusted_repo) not in cleaned
    assert str(untrusted_eos) not in cleaned
    assert "/usr/lib/python" in cleaned

    proc = subprocess.run(
        [sys.executable, "-m", "swarmcns_pkg", "--version"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert CNS_VERSION in proc.stdout


def _run_hook_poll(stdin_payload: str, *, plugin_data: Path, use_python3: bool = False) -> subprocess.CompletedProcess[str]:
    import os

    hook_script = BUNDLE_DIR / "hooks" / "cns_board_poll.py"
    env = dict(os.environ)
    env["PLUGIN_DATA"] = str(plugin_data)
    exe = "python3" if use_python3 else sys.executable
    return subprocess.run(
        [exe, str(hook_script)],
        input=stdin_payload,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_antigravity_preinvocation_hook_live_directives_and_dedup(tmp_path: Path):
    plugin_data = tmp_path / "plugin_data"

    # 1. Malformed or empty stdin -> fail-open {} with exit 0
    for bad_in in ("", "not-json{", "[]"):
        bad = _run_hook_poll(bad_in, plugin_data=plugin_data, use_python3=True)
        assert bad.returncode == 0
        assert json.loads(bad.stdout) == {}

    # 2. Non-EOS workspace -> {} with exit 0
    plain_ws = tmp_path / "plain_repo"
    plain_ws.mkdir()
    non_eos = _run_hook_poll(
        json.dumps({"conversationId": "conv-1", "cwd": str(plain_ws), "workspacePaths": [str(plain_ws)]}),
        plugin_data=plugin_data,
        use_python3=True,
    )
    assert non_eos.returncode == 0
    assert json.loads(non_eos.stdout) == {}

    # 3. EOS workspace with messages: peer-only note, own coordinator directive, and target directives
    cns_repo = tmp_path / "cns_repo"
    bdir = cns_repo / ".eos-board"
    bdir.mkdir(parents=True)
    msgs = [
        {
            "id": "MSG-20261208-100000-aaa111",
            "ts": "2026-12-08T10:00:00Z",
            "from_agent": "owner",
            "to": "@worker-2",
            "kind": "directive",
            "priority": "high",
            "message": "Not for coordinator",
        },
        {
            "id": "MSG-20261208-100001-bbb222",
            "ts": "2026-12-08T10:00:01Z",
            "from_agent": "coordinator",
            "to": "@all",
            "kind": "directive",
            "priority": "critical",
            "message": "Self message ignored",
        },
        {
            "id": "MSG-20261208-100002-ccc333",
            "ts": "2026-12-08T10:00:02Z",
            "from_agent": "owner",
            "to": "epic:EPIC_001_TST",
            "epic": "EPIC_001_TST",
            "kind": "directive",
            "priority": "high",
            "message": "Prioritize security gate fix",
        },
        {
            "id": "MSG-20261208-100003-ddd444",
            "ts": "2026-12-08T10:00:03Z",
            "from_agent": "program-lead",
            "to": "@coordinator",
            "kind": "note",
            "priority": "critical",
            "message": "Hold release tag until tests pass",
        },
    ]
    (bdir / "messages.jsonl").write_text("".join(json.dumps(m) + "\n" for m in msgs), encoding="utf-8")

    # First call for conv-A injects both matching unread directives
    payload_a = json.dumps({"conversationId": "conv-A", "cwd": str(cns_repo), "workspacePaths": [str(cns_repo)]})
    res1 = _run_hook_poll(payload_a, plugin_data=plugin_data, use_python3=True)
    assert res1.returncode == 0
    out1 = json.loads(res1.stdout)
    sys_msg = out1["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "[CNS LIVE BOARD DIRECTIVE — automatic plugin hook]" in sys_msg
    assert "MSG-20261208-100002-ccc333" in sys_msg
    assert "MSG-20261208-100003-ddd444" in sys_msg
    assert "MSG-20261208-100000-aaa111" not in sys_msg
    assert "MSG-20261208-100001-bbb222" not in sys_msg
    assert "board post --from coordinator --kind answer --reply-to MSG-20261208-100003-ddd444" in sys_msg
    assert "board ack --agent coordinator --up-to MSG-20261208-100003-ddd444" in sys_msg

    # Second call for conv-A is deduped -> {}
    res2 = _run_hook_poll(payload_a, plugin_data=plugin_data, use_python3=True)
    assert res2.returncode == 0
    assert json.loads(res2.stdout) == {}

    # Different conversation conv-B still receives unread directives
    payload_b = json.dumps({"conversationId": "conv-B", "cwd": str(cns_repo), "workspacePaths": [str(cns_repo)]})
    res_b = _run_hook_poll(payload_b, plugin_data=plugin_data)
    assert res_b.returncode == 0
    assert "injectSteps" in json.loads(res_b.stdout)

    # 4. Worktree .git file resolution (gitdir -> commondir) works without subprocesses
    wt_dir = tmp_path / "cns_worktree"
    wt_gitdir = cns_repo / ".git" / "worktrees" / "wt1"
    wt_gitdir.mkdir(parents=True)
    (wt_gitdir / "commondir").write_text("../..\n", encoding="utf-8")
    wt_dir.mkdir()
    (wt_dir / ".git").write_text(f"gitdir: {wt_gitdir}\n", encoding="utf-8")

    payload_wt = json.dumps({"conversationId": "conv-wt", "cwd": str(wt_dir), "workspacePaths": [str(wt_dir)]})
    res_wt = _run_hook_poll(payload_wt, plugin_data=plugin_data, use_python3=True)
    assert res_wt.returncode == 0
    out_wt = json.loads(res_wt.stdout)
    assert "MSG-20261208-100003-ddd444" in out_wt["injectSteps"][0]["systemMessage"]["systemMessage"]

    # 5. Acked directive via cursors.json:
    #    - In a solo repo with no peer sessions -> {}
    solo_repo = tmp_path / "solo_cns_repo"
    solo_bdir = solo_repo / ".cns-board"
    solo_bdir.mkdir(parents=True)
    (solo_bdir / "messages.jsonl").write_text(json.dumps(msgs[3]) + "\n", encoding="utf-8")
    (solo_bdir / "cursors.json").write_text(
        json.dumps(
            {
                "coordinator": {
                    "last_read_id": "MSG-20261208-100003-ddd444",
                    "last_read_ts": "2026-12-08T10:00:03Z",
                }
            }
        ),
        encoding="utf-8",
    )
    res_solo = _run_hook_poll(
        json.dumps({"conversationId": "conv-solo", "cwd": str(solo_repo), "workspacePaths": [str(solo_repo)]}),
        plugin_data=plugin_data,
        use_python3=True,
    )
    assert res_solo.returncode == 0
    assert json.loads(res_solo.stdout) == {}

    #    - In a multi-session repo with active sibling heartbeats -> surfaces [CNS AMBIENT] peer radar!
    (bdir / "cursors.json").write_text(
        json.dumps(
            {
                "coordinator": {
                    "last_read_id": "MSG-20261208-100003-ddd444",
                    "last_read_ts": "2026-12-08T10:00:03Z",
                }
            }
        ),
        encoding="utf-8",
    )
    payload_c = json.dumps({"conversationId": "conv-C", "cwd": str(cns_repo), "workspacePaths": [str(cns_repo)]})
    res_c = _run_hook_poll(payload_c, plugin_data=plugin_data, use_python3=True)
    assert res_c.returncode == 0
    out_c = json.loads(res_c.stdout)
    ambient_msg = out_c["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "[CNS AMBIENT]" in ambient_msg
    assert "Peers(3):" in ambient_msg
    assert "antigravity-conv-A" in ambient_msg

    # 6. Bounded seen list (last 200 IDs) when >200 directives are processed
    many_msgs = [
        {
            "id": f"MSG-20261208-120000-{i:04d}",
            "ts": f"2026-12-08T12:00:{i % 60:02d}Z",
            "from_agent": "owner",
            "to": "@coordinator",
            "kind": "directive",
            "priority": "high",
            "message": f"Directive {i}",
        }
        for i in range(215)
    ]
    (bdir / "cursors.json").unlink()
    (bdir / "messages.jsonl").write_text("".join(json.dumps(m) + "\n" for m in many_msgs), encoding="utf-8")
    res_many = _run_hook_poll(
        json.dumps({"conversationId": "conv-many", "cwd": str(cns_repo)}),
        plugin_data=plugin_data,
        use_python3=True,
    )
    assert res_many.returncode == 0
    seen_saved = json.loads((plugin_data / "seen_conv-many.json").read_text(encoding="utf-8"))
    assert len(seen_saved) == 200
    assert seen_saved[-1] == "MSG-20261208-120000-0214"


EXPECTED_SLASH_COMMANDS: tuple[str, ...] = (
    "cns",
    "cns-status",
    "cns-next",
    "cns-card",
    "cns-bug",
    "cns-ship",
    "cns-rewind",
    "cns-top",
    "cns-plan",
    "cns-crucible",
    "cns-panel",
    "cns-flow",
    "cns-design",
    "cns-audit",
    "cns-harden",
    "cns-govern",
)


def _parse_frontmatter(text: str, path: Path) -> tuple[dict, str]:
    assert text.startswith("---\n"), f"{path} must start with YAML frontmatter"
    fm_end = text.find("\n---\n", 4)
    assert fm_end != -1, f"{path} missing closing frontmatter delimiter"
    fm = yaml.safe_load(text[4:fm_end])
    assert isinstance(fm, dict), f"{path} frontmatter must parse as a mapping"
    return fm, text[fm_end + 5 :]


def test_slash_command_pack_exists_and_valid_across_plugins() -> None:
    ag_skills_dir = BUNDLE_DIR / "skills"
    ap_skills_dir = ROOT / "plugins" / "agent-plugin" / "skills"
    cl_dir = ROOT / "plugins" / "claude-swarmcns"
    cl_commands_dir = cl_dir / "commands"

    # Existing cns-workflow skills remain intact
    assert (ag_skills_dir / "cns-workflow" / "SKILL.md").is_file()
    assert (ap_skills_dir / "cns-workflow" / "SKILL.md").is_file()
    assert (cl_dir / "skills" / "cns-workflow" / "SKILL.md").is_file()

    # Claude Code plugin.json cleanly declares commands/ and keeps skills/
    cl_manifest = json.loads((cl_dir / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert cl_manifest["version"] == CNS_VERSION
    assert cl_manifest["commands"] == "./commands"
    assert (cl_dir / cl_manifest["commands"]).is_dir()
    assert cl_manifest["skills"] == ["./skills/cns-workflow"]

    for cmd in EXPECTED_SLASH_COMMANDS:
        ag_skill = ag_skills_dir / cmd / "SKILL.md"
        ap_skill = ap_skills_dir / cmd / "SKILL.md"
        cl_cmd = cl_commands_dir / f"{cmd}.md"
        assert ag_skill.is_file(), f"Missing Antigravity skill {ag_skill}"
        assert ap_skill.is_file(), f"Missing Agent Plugin skill {ap_skill}"
        assert cl_cmd.is_file(), f"Missing Claude Code command {cl_cmd}"

        ag_text = ag_skill.read_text(encoding="utf-8")
        ap_text = ap_skill.read_text(encoding="utf-8")
        cl_text = cl_cmd.read_text(encoding="utf-8")

        # Portable Agent Plugin mirrors Antigravity skill identically
        assert ap_text == ag_text, f"{ap_skill} must match {ag_skill}"

        ag_fm, ag_body = _parse_frontmatter(ag_text, ag_skill)
        assert ag_fm["name"] == cmd
        assert ag_fm.get("license") == "Apache-2.0"
        assert isinstance(ag_fm["description"], str) and ag_fm["description"].strip()
        assert "\n" not in ag_fm["description"].strip()
        assert len(ag_body.strip()) >= 80
        assert "epic.py dag" not in ag_text, f"{ag_skill} references non-existent 'epic.py dag' (use render)"

        cl_fm, cl_body = _parse_frontmatter(cl_text, cl_cmd)
        assert isinstance(cl_fm["description"], str) and cl_fm["description"].strip()
        assert "\n" not in cl_fm["description"].strip()
        assert "$ARGUMENTS" in cl_body, f"{cl_cmd} should support $ARGUMENTS"
        assert "epic.py dag" not in cl_text, f"{cl_cmd} references non-existent 'epic.py dag' (use render)"
        assert _LOCAL_PATH_RE.search(cl_text) is None, f"Local path leaked in {cl_cmd}"

    # Zero Python runtime files in configuration-only Agent Plugin bundle
    assert not list((ROOT / "plugins" / "agent-plugin").rglob("*.py"))

    # .agents/skills/cns-govern/SKILL.md mirrors Antigravity cns-govern identically
    agents_govern = ROOT / ".agents" / "skills" / "cns-govern" / "SKILL.md"
    assert agents_govern.is_file()
    assert agents_govern.read_text(encoding="utf-8") == (ag_skills_dir / "cns-govern" / "SKILL.md").read_text(encoding="utf-8")
    govern_text = agents_govern.read_text(encoding="utf-8")
    for tok in ("mandate constitution", "mandate lint", "decide rollback", "--dry-run", "autopilot freeze", "wait-human", "purge"):
        assert tok in govern_text, f"Missing {tok!r} in cns-govern SKILL.md"


@pytest.mark.parametrize("target", ["antigravity", "claude", "cursor", "opencode"])
def test_install_plugin_slash_commands_and_non_clobber_upgrade(tmp_path: Path, target: str) -> None:
    prefix = tmp_path / f"slash_{target}"
    cns_home = tmp_path / "cns_home"
    (cns_home / "bin").mkdir(parents=True)
    (cns_home / "bin" / "eos").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

    # Seed a custom user slash command (for command-dir IDEs) to guarantee zero clobbering
    if target != "antigravity":
        custom_cmd = prefix / "commands" / "my-custom.md"
        custom_cmd.parent.mkdir(parents=True, exist_ok=True)
        custom_cmd.write_text("---\ndescription: User command\n---\nKeep me.\n", encoding="utf-8")
    else:
        custom_cmd = None

    # 1. Initial install lays down all 13 slash commands
    inst = _run_installer(["--target", target, "--prefix", str(prefix), "--eos-home", str(cns_home), "--json"])
    assert inst.returncode == 0, inst.stdout + inst.stderr
    inst_data = json.loads(inst.stdout)
    assert inst_data["ok"] is True
    assert inst_data["status"] == "installed"

    for cmd in EXPECTED_SLASH_COMMANDS:
        if target == "antigravity":
            dest = prefix / "plugins" / "cns" / "skills" / cmd / "SKILL.md"
        else:
            dest = prefix / "commands" / f"{cmd}.md"
        assert dest.is_file(), f"Missing installed slash command {dest} for target {target}"

    if target == "antigravity":
        assert (prefix / "plugins" / "cns" / "skills" / "cns-workflow" / "SKILL.md").is_file()
        assert (prefix / "plugins" / "cns" / "skills" / "cns-govern" / "SKILL.md").is_file()
    else:
        assert (prefix / "skills" / "cns-workflow" / "SKILL.md").is_file()
        assert (prefix / "skills" / "cns-govern" / "SKILL.md").is_file()
        assert custom_cmd is not None and custom_cmd.read_text(encoding="utf-8").endswith("Keep me.\n")

    # 2. Modify an installed slash command file -> re-install without --upgrade refuses to clobber
    sentinel_dest = (
        prefix / "plugins" / "cns" / "skills" / "cns" / "SKILL.md"
        if target == "antigravity"
        else prefix / "commands" / "cns.md"
    )
    sentinel_dest.write_text("# local-override\n", encoding="utf-8")

    dup = _run_installer(["--target", target, "--prefix", str(prefix), "--eos-home", str(cns_home), "--json"])
    assert dup.returncode != 0
    dup_data = json.loads(dup.stdout)
    assert dup_data["ok"] is False
    assert dup_data["status"] == "already_installed"
    assert sentinel_dest.read_text(encoding="utf-8") == "# local-override\n"

    # 3. --upgrade refreshes EOS slash commands cleanly while keeping custom user commands intact
    up = _run_installer(
        ["--target", target, "--prefix", str(prefix), "--eos-home", str(cns_home), "--upgrade", "--json"]
    )
    assert up.returncode == 0, up.stdout + up.stderr
    up_data = json.loads(up.stdout)
    assert up_data["ok"] is True
    assert up_data["status"] == "upgraded"
    assert sentinel_dest.read_text(encoding="utf-8") != "# local-override\n"
    if custom_cmd is not None:
        assert custom_cmd.read_text(encoding="utf-8").endswith("Keep me.\n")


def test_antigravity_pretooluse_card_creation_guard(tmp_path: Path):
    """Verify cns_card_guard.py mechanically blocks raw hand-written EOS cards/epics across IDEs."""
    import ast

    hooks_path = BUNDLE_DIR / "hooks.json"
    guard_script = BUNDLE_DIR / "hooks" / "cns_card_guard.py"
    assert guard_script.is_file(), "Missing cns_card_guard.py PreToolUse hook"
    assert guard_script.stat().st_mode & 0o111, "cns_card_guard.py must be executable (0o755)"

    # 1. Pure stdlib AST invariant (no network, yaml, subprocess)
    tree = ast.parse(guard_script.read_text(encoding="utf-8"), filename=str(guard_script))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    banned = {"yaml", "urllib", "http", "socket", "requests", "subprocess"}
    assert not (imported & banned), f"cns_card_guard.py must stay pure stdlib: {imported & banned}"

    # 2. Registered in hooks.json under PreToolUse
    hooks_cfg = json.loads(hooks_path.read_text(encoding="utf-8"))
    pre_tool = hooks_cfg["cns-card-creation-guard"]["PreToolUse"]
    assert isinstance(pre_tool, list) and len(pre_tool) == 1
    assert "write_file" in pre_tool[0]["matcher"]
    assert "Write" in pre_tool[0]["matcher"]
    assert pre_tool[0]["hooks"][0]["command"] == "python3 ./hooks/cns_card_guard.py"

    def _run_guard(payload: Any) -> dict[str, Any]:
        raw_in = payload if isinstance(payload, str) else json.dumps(payload)
        proc = subprocess.run(
            [sys.executable, str(guard_script)],
            input=raw_in,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        return json.loads(proc.stdout)

    # 3. Malformed stdin fails open {}
    assert _run_guard("") == {}
    assert _run_guard("{broken") == {}

    # 4. Antigravity write_file targeting _eos/work/CMP-03.md -> hard deny
    ag_card = _run_guard(
        {
            "cwd": "/workspace/myrepo",
            "toolCall": {
                "id": "t1",
                "name": "write_file",
                "args": {"Path": "/workspace/myrepo/specs/EPIC_001_APP/_eos/work/S1-05.md", "Content": "---"},
            },
        }
    )
    assert ag_card.get("decision") == "deny"
    assert set(ag_card.keys()) == {"decision", "reason"}
    assert "cns new" in ag_card["reason"]

    # 5. Antigravity write_file targeting _eos/EPIC.md -> hard deny pointing to cns init
    ag_epic = _run_guard(
        {
            "cwd": "/workspace/myrepo",
            "toolCall": {
                "id": "t2",
                "name": "write_file",
                "args": {"Path": "internal/private/COMPETITORS/_eos/EPIC.md", "Content": "---"},
            },
        }
    )
    assert ag_epic.get("decision") == "deny"
    assert "cns init" in ag_epic["reason"]

    # 6. Claude Code Write tool targeting _eos/work/S1-09.md -> Claude Code hookSpecificOutput deny
    cc_card = _run_guard(
        {
            "cwd": "/workspace/myrepo",
            "tool_name": "Write",
            "tool_input": {"file_path": "/workspace/myrepo/specs/EPIC_001_APP/_eos/work/S1-09.md"},
        }
    )
    assert cc_card["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "cns new" in cc_card["hookSpecificOutput"]["permissionDecisionReason"]

    # 7. Targeted edit_file on existing card -> explicit Antigravity allow
    assert (
        _run_guard(
            {
                "cwd": "/workspace/myrepo",
                "toolCall": {
                    "id": "t3",
                    "name": "edit_file",
                    "args": {"Path": "/workspace/myrepo/specs/EPIC_001_APP/_eos/work/S1-05.md"},
                },
            }
        )
        == {"decision": "allow"}
    )

    # 8. Non-EOS files and tmp/tests fixture paths -> explicit Antigravity allow
    assert (
        _run_guard(
            {
                "cwd": "/workspace/myrepo",
                "toolCall": {
                    "id": "t4",
                    "name": "write_file",
                    "args": {"Path": "/workspace/myrepo/src/app.py"},
                },
            }
        )
        == {"decision": "allow"}
    )
    assert (
        _run_guard(
            {
                "cwd": "/tmp/pytest-run",
                "toolCall": {
                    "id": "t5",
                    "name": "write_file",
                    "args": {"Path": "/tmp/pytest-run/specs/EPIC_001/_eos/work/S1-01.md"},
                },
            }
        )
        == {"decision": "allow"}
    )
    assert (
        _run_guard(
            {
                "cwd": "/workspace/myrepo",
                "toolCall": {
                    "id": "t6",
                    "name": "write_file",
                    "args": {"Path": "/workspace/myrepo/tests/fixtures/EPIC_001/_eos/work/S1-01.md"},
                },
            }
        )
        == {"decision": "allow"}
    )
