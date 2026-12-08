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
                ".eos-plugin.json",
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
                ".eos-plugin.json",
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
                ".eos-plugin.json",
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
    if target in ("claude", "cursor", "codex"):
        stamp_raw = (prefix / ".eos-plugin.json").read_text(encoding="utf-8")
        assert stamp_raw.endswith("\n")
        stamp = json.loads(stamp_raw)
        assert stamp == {"name": "eos", "target": target, "version": EOS_VERSION}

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
    (cl_dir / "skills" / "eos-workflow").mkdir(parents=True)
    (cl_dir / "eos-mcp.snippet.json").write_text('{"mcpServers": {}}\n', encoding="utf-8")
    (cl_dir / "skills" / "eos-workflow" / "SKILL.md").write_text("# skill\n", encoding="utf-8")

    # Stamped Cursor install (current version)
    cur_dir = home / ".cursor"
    cur_dir.mkdir(parents=True)
    (cur_dir / ".eos-plugin.json").write_text(
        json.dumps({"name": "eos", "target": "cursor", "version": EOS_VERSION}) + "\n",
        encoding="utf-8",
    )

    found = install_plugin.detect_installed_plugins(home_dir=home)
    by_target = {item["target"]: item for item in found}
    assert set(by_target) == {"antigravity", "claude", "cursor"}
    assert by_target["antigravity"]["version"] == "1.2.0"
    assert by_target["antigravity"]["legacy_unstamped"] is False
    assert by_target["claude"]["version"] is None
    assert by_target["claude"]["legacy_unstamped"] is True
    assert by_target["cursor"]["version"] == EOS_VERSION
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
    eos_home = tmp_path / "eos_home"
    (eos_home / "bin").mkdir(parents=True)
    (eos_home / "bin" / "eos").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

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
        ["--target", "all", "--upgrade", "--home-dir", str(home), "--eos-home", str(eos_home), "--json"]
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
    (cl_dir / "skills" / "eos-workflow").mkdir(parents=True)
    (cl_dir / "eos-mcp.snippet.json").write_text('{"mcpServers": {}}\n', encoding="utf-8")
    (cl_dir / "skills" / "eos-workflow" / "SKILL.md").write_text("# old skill\n", encoding="utf-8")
    (cl_dir / "CLAUDE.md").write_text("# Keep my personal Claude instructions\n", encoding="utf-8")

    # Dry run previews only antigravity + claude without writing .eos-plugin.json or touching cursor/codex
    dry = _run_installer(
        ["--target", "all", "--upgrade", "--dry-run", "--home-dir", str(home), "--eos-home", str(eos_home), "--json"]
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
        ["--target", "all", "--upgrade", "--home-dir", str(home), "--eos-home", str(eos_home), "--json"],
        use_python3=True,
    )
    assert up.returncode == 0, up.stdout + up.stderr
    up_data = json.loads(up.stdout)
    assert up_data["ok"] is True
    assert up_data["status"] == "upgraded"
    assert up_data["version"] == EOS_VERSION
    assert up_data["targets"] == ["antigravity", "claude"]
    assert json.loads((ag_dir / "plugin.json").read_text(encoding="utf-8"))["version"] == EOS_VERSION
    assert json.loads((cl_dir / ".eos-plugin.json").read_text(encoding="utf-8"))["version"] == EOS_VERSION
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
