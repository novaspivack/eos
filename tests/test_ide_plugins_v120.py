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
BUNDLE_DIR = ROOT / "plugins" / "antigravity-eos"
INSTALLER_SCRIPT = ROOT / "scripts" / "install_plugin.py"
FRAMEWORK_DIR = ROOT / "framework"

if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import eos_rules_lint  # noqa: E402
from eos_version import EOS_VERSION  # noqa: E402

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
    assert manifest_path.is_file()
    assert mcp_path.is_file()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["name"] == "eos"
    assert manifest["version"] == EOS_VERSION
    assert manifest["author"] == "Nova Spivack"
    assert manifest["license"] == "AGPL-3.0"
    assert manifest["repository"] == "https://github.com/novaspivack/eos"
    assert isinstance(manifest["description"], str) and len(manifest["description"].strip()) >= 20

    assert manifest["logo"] == "assets/logo.svg"
    assert (BUNDLE_DIR / manifest["logo"]).is_file()
    assert manifest["mcp_config"] == "mcp_config.json"
    assert (BUNDLE_DIR / manifest["mcp_config"]).is_file()
    assert manifest["skills"] == ["skills/eos-workflow"]
    assert (BUNDLE_DIR / "skills" / "eos-workflow" / "SKILL.md").is_file()
    assert manifest["rules"] == ["rules/AGENTS.md"]
    assert (BUNDLE_DIR / "rules" / "AGENTS.md").is_file()

    mcp = json.loads(mcp_path.read_text(encoding="utf-8"))
    eos_srv = mcp["mcpServers"]["eos"]
    assert eos_srv["command"] == "~/.eos/bin/eos"
    assert eos_srv["args"] == ["mcp", "serve", "--profile", "cos"]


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
    skill_path = BUNDLE_DIR / "skills" / "eos-workflow" / "SKILL.md"
    text = skill_path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    fm_end = text.find("\n---\n", 4)
    assert fm_end != -1
    fm = yaml.safe_load(text[4:fm_end])
    assert fm["name"] == "eos-workflow"
    assert isinstance(fm["description"], str) and fm["description"].strip()

    body = text[fm_end + 5 :]
    for required_token in (
        "specs/EOS_HOME.md",
        "_eos/STATE.md",
        "_eos/DECISIONS.md",
        "epic.py claim",
        "epic.py verify",
        "board post --to-epic",
        "board read --for coordinator --unread",
        "stale --strict",
        "validate --strict",
        "--role program-lead",
        "--no-global",
        "~/.eos/bin/eos",
    ):
        assert required_token in body, f"Missing expected workflow guidance {required_token!r}"


def test_plugin_rules_pass_check_rules_strict():
    rules_path = BUNDLE_DIR / "rules" / "AGENTS.md"
    text = rules_path.read_text(encoding="utf-8")
    assert not text.startswith("---"), "Plugin rules/AGENTS.md must be plain markdown without YAML frontmatter"
    assert len(text) < 3000

    report = eos_rules_lint.lint_repo_rules(ROOT, extra_files=[rules_path])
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
    files_to_scan = [INSTALLER_SCRIPT, *(p for p in sorted(BUNDLE_DIR.rglob("*")) if p.is_file())]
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
                "plugins/eos/plugin.json",
                "plugins/eos/mcp_config.json",
                "plugins/eos/assets/logo.svg",
                "plugins/eos/rules/AGENTS.md",
                "plugins/eos/skills/eos-workflow/SKILL.md",
            ],
            "config.json",
            '{"keep": true}\n',
        ),
        (
            "claude",
            [
                "eos-mcp.snippet.json",
                "skills/eos-workflow/SKILL.md",
                "eos-claude.snippet.md",
            ],
            "CLAUDE.md",
            "# Personal Claude Instructions\n",
        ),
        (
            "cursor",
            [
                "eos-mcp.snippet.json",
                "rules/eos.mdc",
                "skills/eos-workflow/SKILL.md",
            ],
            "mcp.json",
            '{"mcpServers": {"other": {"command": "echo"}}}\n',
        ),
        (
            "codex",
            [
                "eos-mcp.snippet.toml",
                "eos-mcp.snippet.json",
                "skills/eos-workflow/SKILL.md",
                "eos-agents.snippet.md",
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
    eos_home = tmp_path / "eos_home_missing"

    # 1. Dry-run writes zero files and creates no directories inside prefix.
    dry = _run_installer(
        ["--target", target, "--prefix", str(prefix), "--eos-home", str(eos_home), "--dry-run", "--json"]
    )
    assert dry.returncode == 0, dry.stdout + dry.stderr
    dry_data = json.loads(dry.stdout)
    assert dry_data["ok"] is True
    assert dry_data["status"] == "dry_run"
    assert dry_data["target"] == target
    assert dry_data["global_cli_installed"] is False
    assert "install_global.py" in dry_data["global_cli_hint"]
    assert not prefix.exists()
    assert not eos_home.exists()

    # Pre-seed an existing user file in prefix to verify it is never clobbered.
    prefix.mkdir(parents=True, exist_ok=True)
    user_file = prefix / preserved_user_file
    user_file.write_text(preserved_content, encoding="utf-8")

    # 2. Initial install succeeds and creates expected files.
    inst = _run_installer(["--target", target, "--prefix", str(prefix), "--eos-home", str(eos_home), "--json"])
    assert inst.returncode == 0, inst.stdout + inst.stderr
    inst_data = json.loads(inst.stdout)
    assert inst_data["ok"] is True
    assert inst_data["status"] == "installed"
    assert inst_data["version"] == EOS_VERSION
    assert inst_data["global_cli_installed"] is False
    assert "install_global.py" in inst_data["global_cli_hint"]
    assert user_file.read_text(encoding="utf-8") == preserved_content

    for rel in expected_rel_files:
        assert (prefix / rel).is_file(), f"Missing expected installed artifact {rel} for target {target}"

    if target == "cursor":
        mdc_text = (prefix / "rules" / "eos.mdc").read_text(encoding="utf-8")
        assert mdc_text.startswith("---\n") and "alwaysApply: true" in mdc_text
    if target == "codex":
        toml_text = (prefix / "eos-mcp.snippet.toml").read_text(encoding="utf-8")
        assert "[mcp_servers.eos]" in toml_text and "~/.eos/bin/eos" in toml_text

    # 3. Re-installing without --upgrade refuses to overwrite existing files.
    first_installed = prefix / expected_rel_files[0]
    first_installed.write_text("custom-sentinel-content\n", encoding="utf-8")
    second = _run_installer(["--target", target, "--prefix", str(prefix), "--eos-home", str(eos_home), "--json"])
    assert second.returncode != 0
    second_data = json.loads(second.stdout)
    assert second_data["ok"] is False
    assert second_data["status"] == "already_installed"
    assert first_installed.read_text(encoding="utf-8") == "custom-sentinel-content\n"
    assert user_file.read_text(encoding="utf-8") == preserved_content

    # 4. --upgrade refreshes EOS files cleanly when global CLI exists, leaving user files intact.
    (eos_home / "bin").mkdir(parents=True, exist_ok=True)
    (eos_home / "bin" / "eos").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

    up = _run_installer(
        ["--target", target, "--prefix", str(prefix), "--eos-home", str(eos_home), "--upgrade", "--json"]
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
    eos_home = tmp_path / "missing_eos"

    res = _run_installer(
        ["--target", "antigravity", "--prefix", str(prefix), "--eos-home", str(eos_home)],
        use_python3=True,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert f"Installed EOS v{EOS_VERSION}" in res.stdout
    assert "scripts/install_global.py" in res.stdout
    assert (prefix / "plugins" / "eos" / "plugin.json").is_file()

    dup = _run_installer(
        ["--target", "antigravity", "--prefix", str(prefix), "--eos-home", str(eos_home)],
        use_python3=True,
    )
    assert dup.returncode != 0
    assert "--upgrade" in dup.stderr
