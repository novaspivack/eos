#!/usr/bin/env python3
"""Install official SwarmCNS IDE plugin bundles and non-destructive MCP/skill snippets.

Supports ten IDE/agent targets (plus ``all --upgrade``) using pure Python 3.10+ stdlib:
- ``antigravity``: installs ``plugins/antigravity-swarmcns/`` into ``<prefix>/plugins/cns/``
  (default ``~/.gemini/config``).
- ``claude``: writes dedicated non-clobbering MCP/skill/rule snippets, native
  ``commands/cns*.md`` slash commands, and ``.cns-plugin.json`` under ``<prefix>``
  (default ``~/.claude``).
- ``cursor``: writes dedicated non-clobbering MCP/skill/``.mdc`` rule snippets,
  ``commands/cns*.md`` slash commands, and ``.cns-plugin.json`` under ``<prefix>``
  (default ``~/.cursor``).
- ``codex``: writes dedicated non-clobbering MCP TOML+JSON, skill, AGENTS snippets, and
  ``.cns-plugin.json`` under ``<prefix>`` (default ``~/.codex``).
- ``opencode``: writes dedicated non-clobbering OpenCode ``mcp.cns`` snippet, native
  zero-dependency lifecycle hooks plugin ``plugins/cns.ts``, skill, ``commands/cns*.md``
  slash commands, ``cns-opencode.snippet.md``, and ``.cns-plugin.json`` under ``<prefix>``
  (default ``~/.config/opencode``; pass ``--prefix <repo>/.opencode`` for repo-local hooks).
- ``cline``: writes dedicated non-clobbering MCP/skill/``cns-cline.snippet.md`` snippets and
  ``.cns-plugin.json`` under ``<prefix>`` (default ``~/.cline``).
- ``roo``: writes dedicated non-clobbering MCP/skill/``rules/cns.md`` snippets and
  ``.cns-plugin.json`` under ``<prefix>`` (default ``~/.roo``).
- ``zed``: writes dedicated non-clobbering Zed ``context_servers.cns`` snippet, skill,
  ``cns-zed.snippet.md``, and ``.cns-plugin.json`` under ``<prefix>`` (default ``~/.config/zed``).
- ``goose``: writes dedicated non-clobbering Block Goose ``extensions.cns`` YAML+JSON snippets,
  skill, ``cns-goose.snippet.md``, and ``.cns-plugin.json``
  under ``<prefix>`` (default ``~/.config/goose``).
- ``amp``: writes dedicated non-clobbering Sourcegraph Amp ``amp.mcpServers.cns`` snippet, skill,
  ``cns-amp.snippet.md``, and ``.cns-plugin.json`` under ``<prefix>`` (default ``~/.config/amp``).
- ``all`` (with ``--upgrade``): detects and upgrades every already-installed SwarmCNS/EOS IDE plugin
  (including legacy ``plugins/eos`` and ``.eos-plugin.json``) without creating directories or files for unused IDEs.

Existing SwarmCNS plugin files are never overwritten unless ``--upgrade`` is passed, and
existing user files (``settings.json``, ``config.yaml``, ``CLAUDE.md``, ``AGENTS.md``,
``.clinerules``, ``.goosehints``, ``.rules``, ``opencode.md``, ``mcp.json``, ``config.toml``)
are never clobbered.
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
_FRAMEWORK_DIR = str(ROOT / "framework")
if _FRAMEWORK_DIR not in sys.path:
    sys.path.insert(0, _FRAMEWORK_DIR)

import cns_clients  # noqa: E402

BUNDLE_DIR = ROOT / "plugins" / "antigravity-swarmcns"
CLAUDE_COMMANDS_DIR = ROOT / "plugins" / "claude-swarmcns" / "commands"
OPENCODE_PLUGIN_PATH = ROOT / "plugins" / "opencode-swarmcns" / "cns.ts"
VALID_TARGETS: tuple[str, ...] = (
    "antigravity",
    "claude",
    "cursor",
    "codex",
    "opencode",
    "cline",
    "roo",
    "zed",
    "goose",
    "amp",
)
CLI_TARGETS: tuple[str, ...] = (*VALID_TARGETS, "all")
_SKIP_FILENAMES: frozenset[str] = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})


def _default_prefix(target: str) -> Path:
    spec = cns_clients.CLIENT_SPECS_BY_ID.get(target)
    if spec is not None and spec.plugin_target == target and spec.plugin_prefix_rel:
        return Path.home().joinpath(*Path(spec.plugin_prefix_rel).parts)
    raise ValueError(f"Unsupported target {target!r}; expected one of {', '.join(VALID_TARGETS)}")


def _resolve_eos_home(cns_home: Path | str | None = None) -> Path:
    if cns_home is not None:
        return Path(cns_home).expanduser().resolve()
    for env_key in ("CNS_GLOBAL_HOME", "EOS_GLOBAL_HOME"):
        env_home = os.environ.get(env_key, "").strip()
        if env_home:
            return Path(env_home).expanduser().resolve()
    primary = (Path.home() / ".cns").expanduser().resolve()
    legacy = (Path.home() / ".eos").expanduser().resolve()
    try:
        if not (primary / "bin" / "cns").exists() and not primary.exists() and legacy.exists():
            return legacy
    except OSError:
        pass
    return primary


_resolve_cns_home = _resolve_eos_home


def _load_bundle_version(bundle_dir: Path) -> str:
    manifest_path = bundle_dir / "plugin.json"
    if manifest_path.is_file():
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("version"), str) and data["version"].strip():
                return data["version"].strip()
        except (OSError, ValueError):
            pass
    return "1.2.1"


def _build_plugin_stamp_bytes(target: str, version: str) -> bytes:
    payload = {
        "name": "cns",
        "target": target,
        "version": version,
    }
    return (json.dumps(payload, indent=2) + "\n").encode("utf-8")


def _atomic_write_bytes(dest: Path, data: bytes, *, mode: int = 0o644) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not dest.is_symlink():
        try:
            os.chmod(dest, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
    fd, tmp_raw = tempfile.mkstemp(prefix=".cns-plugin.", suffix=".tmp", dir=str(dest.parent))
    tmp = Path(tmp_raw)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.chmod(tmp, mode)
        os.replace(tmp, dest)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _read_bundle_text(bundle_dir: Path, rel_path: str) -> bytes:
    src = bundle_dir / rel_path
    if not src.is_file() or src.is_symlink():
        raise FileNotFoundError(f"Missing bundled plugin asset: {src}")
    return src.read_bytes()


def _load_opencode_plugin_bytes(plugin_path: Path | None = None) -> bytes:
    src = (plugin_path or OPENCODE_PLUGIN_PATH).expanduser().resolve()
    if not src.is_file() or src.is_symlink():
        raise FileNotFoundError(f"Bundled OpenCode plugin not found: {src}")
    return src.read_bytes()


def _read_opencode_plugin_version(path: Path) -> str | None:
    try:
        if path.is_symlink() or not path.is_file():
            return None
        head = path.read_text(encoding="utf-8", errors="replace")[:2048]
    except OSError:
        return None
    for line in head.splitlines():
        s = line.strip()
        if s.startswith("// SwarmCNS-Plugin-Version:"):
            ver = s.split(":", 1)[1].strip()
            if ver:
                return ver
        if "SWARMCNS_OPENCODE_PLUGIN_VERSION" in s and "=" in s:
            rhs = s.split("=", 1)[1].strip().rstrip(";").strip().strip('"').strip("'")
            if rhs:
                return rhs
    return None


def _load_slash_commands(commands_dir: Path | None = None) -> list[tuple[str, bytes]]:
    src_dir = (commands_dir or CLAUDE_COMMANDS_DIR).expanduser().resolve()
    if not src_dir.is_dir() or src_dir.is_symlink():
        raise FileNotFoundError(f"Bundled slash commands directory not found: {src_dir}")
    commands: list[tuple[str, bytes]] = []
    for src in sorted(src_dir.glob("*.md")):
        if not src.is_file() or src.is_symlink() or src.name in _SKIP_FILENAMES or src.name.startswith("._"):
            continue
        commands.append((src.name, src.read_bytes()))
    return commands


def _load_bundle_skills(bundle_dir: Path) -> list[tuple[Path, bytes]]:
    skills_dir = bundle_dir / "skills"
    if not skills_dir.is_dir() or skills_dir.is_symlink():
        raise FileNotFoundError(f"Bundled skills directory not found: {skills_dir}")
    skills: list[tuple[Path, bytes]] = []
    for src in sorted(skills_dir.rglob("*")):
        if (
            not src.is_file()
            or src.is_symlink()
            or "__pycache__" in src.parts
            or src.suffix == ".pyc"
            or src.name in _SKIP_FILENAMES
            or src.name.startswith("._")
        ):
            continue
        skills.append((src.relative_to(bundle_dir), src.read_bytes()))
    return skills


def _build_cursor_mdc(rules_bytes: bytes) -> bytes:
    body = rules_bytes.decode("utf-8").lstrip("\n")
    frontmatter = (
        "---\n"
        "description: SwarmCNS pointer rule for repositories using specs/CNS_HOME.md or eos/epic.py\n"
        "globs:\n"
        "alwaysApply: true\n"
        "---\n\n"
    )
    return (frontmatter + body).encode("utf-8")


def _parse_mcp_command_and_args(mcp_bytes: bytes) -> tuple[str, list[str]]:
    cfg = json.loads(mcp_bytes.decode("utf-8"))
    servers = cfg.get("mcpServers", {}) if isinstance(cfg, dict) else {}
    cns_cfg = servers.get("cns") or servers.get("eos") or {}
    command = str(cns_cfg.get("command", "~/.cns/bin/cns"))
    args = [str(a) for a in cns_cfg.get("args", ["mcp", "serve", "--profile", "cos"])]
    return command, args


def _build_codex_toml_snippet(mcp_bytes: bytes) -> bytes:
    command, args = _parse_mcp_command_and_args(mcp_bytes)
    args_toml = ", ".join(json.dumps(a) for a in args)
    text = (
        "# SwarmCNS Chief of Staff stdio MCP server snippet (add to ~/.codex/config.toml)\n"
        "[mcp_servers.cns]\n"
        f"command = {json.dumps(command)}\n"
        f"args = [{args_toml}]\n"
    )
    return text.encode("utf-8")


def _build_opencode_mcp_snippet(mcp_bytes: bytes) -> bytes:
    command, args = _parse_mcp_command_and_args(mcp_bytes)
    payload = {
        "mcp": {
            "cns": {
                "type": "local",
                "command": [command, *args],
                "enabled": True,
            }
        }
    }
    return (json.dumps(payload, indent=2) + "\n").encode("utf-8")


def _build_zed_mcp_snippet(mcp_bytes: bytes) -> bytes:
    command, args = _parse_mcp_command_and_args(mcp_bytes)
    payload = {
        "context_servers": {
            "cns": {
                "command": {
                    "path": command,
                    "args": args,
                }
            }
        }
    }
    return (json.dumps(payload, indent=2) + "\n").encode("utf-8")


def _build_goose_mcp_yaml_snippet(mcp_bytes: bytes) -> bytes:
    command, args = _parse_mcp_command_and_args(mcp_bytes)
    args_lines = "\n".join(f"      - {json.dumps(a)}" for a in args)
    text = (
        "# SwarmCNS Chief of Staff stdio MCP extension snippet (merge into ~/.config/goose/config.yaml)\n"
        "extensions:\n"
        "  cns:\n"
        '    name: "cns"\n'
        '    type: "stdio"\n'
        "    enabled: true\n"
        f"    cmd: {json.dumps(command)}\n"
        "    args:\n"
        f"{args_lines}\n"
    )
    return text.encode("utf-8")


def _build_goose_mcp_json_snippet(mcp_bytes: bytes) -> bytes:
    command, args = _parse_mcp_command_and_args(mcp_bytes)
    payload = {
        "extensions": {
            "cns": {
                "name": "cns",
                "type": "stdio",
                "enabled": True,
                "cmd": command,
                "args": args,
            }
        }
    }
    return (json.dumps(payload, indent=2) + "\n").encode("utf-8")


def _build_amp_mcp_snippet(mcp_bytes: bytes) -> bytes:
    command, args = _parse_mcp_command_and_args(mcp_bytes)
    payload = {
        "amp.mcpServers": {
            "cns": {
                "command": command,
                "args": args,
            }
        }
    }
    return (json.dumps(payload, indent=2) + "\n").encode("utf-8")


def _build_marker_rule_bytes(rules_bytes: bytes, existing_text: str = "") -> bytes:
    body = rules_bytes.decode("utf-8").strip("\n")
    return cns_clients.apply_marker_rule(existing_text, body).encode("utf-8")


def _plan_target_files(
    target: str,
    prefix: Path,
    bundle_dir: Path,
) -> tuple[Path, list[tuple[Path, bytes]], list[str]]:
    if not bundle_dir.is_dir():
        raise FileNotFoundError(f"Bundled plugin directory not found: {bundle_dir}")

    mcp_bytes = _read_bundle_text(bundle_dir, "mcp_config.json")
    _read_bundle_text(bundle_dir, "skills/cns-workflow/SKILL.md")
    _read_bundle_text(bundle_dir, "skills/cns-govern/SKILL.md")
    bundle_skills = _load_bundle_skills(bundle_dir)
    rules_bytes = _read_bundle_text(bundle_dir, "rules/AGENTS.md")
    version = _load_bundle_version(bundle_dir)

    if target == "antigravity":
        install_dir = prefix / "plugins" / "cns"
        planned: list[tuple[Path, bytes]] = []
        for src in sorted(bundle_dir.rglob("*")):
            if (
                not src.is_file()
                or src.is_symlink()
                or "__pycache__" in src.parts
                or src.suffix == ".pyc"
                or src.name in _SKIP_FILENAMES
                or src.name.startswith("._")
            ):
                continue
            rel = src.relative_to(bundle_dir)
            planned.append((install_dir / rel, src.read_bytes()))
        next_steps = [
            f"SwarmCNS Antigravity plugin installed at {install_dir}.",
            "Toggle or inspect the `cns` plugin in Antigravity Customizations.",
        ]
        return install_dir, planned, next_steps

    if target == "claude":
        install_dir = prefix
        slash_commands = _load_slash_commands()
        planned = [
            (install_dir / "cns-mcp.snippet.json", mcp_bytes),
            *((install_dir / rel, data) for rel, data in bundle_skills),
            *((install_dir / "commands" / cmd_name, cmd_bytes) for cmd_name, cmd_bytes in slash_commands),
            (install_dir / "cns-claude.snippet.md", rules_bytes),
            (install_dir / ".cns-plugin.json", _build_plugin_stamp_bytes(target, version)),
        ]
        next_steps = [
            f"Merge {install_dir / 'cns-mcp.snippet.json'} into your Claude MCP config (`~/.claude.json` or `~/.claude/settings.json` -> `mcpServers`).",
            f"Optionally import {install_dir / 'cns-claude.snippet.md'} into your Claude instructions without clobbering existing `CLAUDE.md`.",
            f"{len(slash_commands)} native `/cns*` slash commands installed in `{install_dir / 'commands'}`.",
        ]
        return install_dir, planned, next_steps

    if target == "cursor":
        install_dir = prefix
        slash_commands = _load_slash_commands()
        planned = [
            (install_dir / "cns-mcp.snippet.json", mcp_bytes),
            (install_dir / "rules" / "cns.mdc", _build_cursor_mdc(rules_bytes)),
            *((install_dir / rel, data) for rel, data in bundle_skills),
            *((install_dir / "commands" / cmd_name, cmd_bytes) for cmd_name, cmd_bytes in slash_commands),
            (install_dir / ".cns-plugin.json", _build_plugin_stamp_bytes(target, version)),
        ]
        next_steps = [
            f"Merge {install_dir / 'cns-mcp.snippet.json'} into `{install_dir / 'mcp.json'}` -> `mcpServers`.",
            f"Cursor/Grok Build rule snippet written to `{install_dir / 'rules' / 'cns.mdc'}`.",
            f"{len(slash_commands)} `/cns*` slash commands installed in `{install_dir / 'commands'}`.",
        ]
        return install_dir, planned, next_steps

    if target == "codex":
        install_dir = prefix
        slash_commands = _load_slash_commands()
        planned = [
            (install_dir / "cns-mcp.snippet.toml", _build_codex_toml_snippet(mcp_bytes)),
            (install_dir / "cns-mcp.snippet.json", mcp_bytes),
            *((install_dir / rel, data) for rel, data in bundle_skills),
            *((install_dir / "commands" / cmd_name, cmd_bytes) for cmd_name, cmd_bytes in slash_commands),
            (install_dir / "cns-agents.snippet.md", rules_bytes),
            (install_dir / ".cns-plugin.json", _build_plugin_stamp_bytes(target, version)),
        ]
        next_steps = [
            f"Append `{install_dir / 'cns-mcp.snippet.toml'}` to `{install_dir / 'config.toml'}`.",
            f"Optionally merge `{install_dir / 'cns-agents.snippet.md'}` into `{install_dir / 'AGENTS.md'}`.",
        ]
        return install_dir, planned, next_steps

    if target == "opencode":
        install_dir = prefix
        slash_commands = _load_slash_commands()
        opencode_hook_bytes = _load_opencode_plugin_bytes()
        planned = [
            (install_dir / "plugins" / "cns.ts", opencode_hook_bytes),
            (install_dir / "cns-mcp.snippet.json", _build_opencode_mcp_snippet(mcp_bytes)),
            *((install_dir / rel, data) for rel, data in bundle_skills),
            *((install_dir / "commands" / cmd_name, cmd_bytes) for cmd_name, cmd_bytes in slash_commands),
            (install_dir / "cns-opencode.snippet.md", rules_bytes),
            (install_dir / ".cns-plugin.json", _build_plugin_stamp_bytes(target, version)),
        ]
        next_steps = [
            f"Native OpenCode lifecycle hooks plugin installed at `{install_dir / 'plugins' / 'cns.ts'}` (auto-loaded by OpenCode from `~/.config/opencode/plugins/` or `<repo>/.opencode/plugins/`).",
            f"Merge `{install_dir / 'cns-mcp.snippet.json'}` into your OpenCode `opencode.json` -> `mcp`.",
            f"Optionally include `{install_dir / 'cns-opencode.snippet.md'}` or pass `--repo <path>` to wire `opencode.md` non-destructively.",
            f"{len(slash_commands)} `/cns*` slash commands installed in `{install_dir / 'commands'}`.",
        ]
        return install_dir, planned, next_steps

    if target == "cline":
        install_dir = prefix
        planned = [
            (install_dir / "cns-mcp.snippet.json", mcp_bytes),
            *((install_dir / rel, data) for rel, data in bundle_skills),
            (install_dir / "cns-cline.snippet.md", rules_bytes),
            (install_dir / ".cns-plugin.json", _build_plugin_stamp_bytes(target, version)),
        ]
        next_steps = [
            f"Merge `{install_dir / 'cns-mcp.snippet.json'}` into your Cline `cline_mcp_settings.json` -> `mcpServers`.",
            f"Pass `--repo <path>` to insert reversible `{cns_clients.CNS_MARKER_START}` markers into `.clinerules` without touching existing rules.",
        ]
        return install_dir, planned, next_steps

    if target == "roo":
        install_dir = prefix
        planned = [
            (install_dir / "cns-mcp.snippet.json", mcp_bytes),
            (install_dir / "rules" / "cns.md", _build_marker_rule_bytes(rules_bytes)),
            *((install_dir / rel, data) for rel, data in bundle_skills),
            (install_dir / ".cns-plugin.json", _build_plugin_stamp_bytes(target, version)),
        ]
        next_steps = [
            f"Merge `{install_dir / 'cns-mcp.snippet.json'}` into your Roo Code `.roo/mcp.json` / `mcp_settings.json` -> `mcpServers`.",
            f"Roo Code dedicated rule written to `{install_dir / 'rules' / 'cns.md'}` (pass `--repo <path>` to write `.roo/rules/cns.md`).",
        ]
        return install_dir, planned, next_steps

    if target == "zed":
        install_dir = prefix
        planned = [
            (install_dir / "cns-mcp.snippet.json", _build_zed_mcp_snippet(mcp_bytes)),
            *((install_dir / rel, data) for rel, data in bundle_skills),
            (install_dir / "cns-zed.snippet.md", rules_bytes),
            (install_dir / ".cns-plugin.json", _build_plugin_stamp_bytes(target, version)),
        ]
        next_steps = [
            f"Merge `{install_dir / 'cns-mcp.snippet.json'}` into `{install_dir / 'settings.json'}` -> `context_servers`.",
            f"Pass `--repo <path>` to insert reversible `{cns_clients.CNS_MARKER_START}` markers into `.rules` without clobbering existing Zed rules.",
        ]
        return install_dir, planned, next_steps

    if target == "goose":
        install_dir = prefix
        planned = [
            (install_dir / "cns-mcp.snippet.yaml", _build_goose_mcp_yaml_snippet(mcp_bytes)),
            (install_dir / "cns-mcp.snippet.json", _build_goose_mcp_json_snippet(mcp_bytes)),
            *((install_dir / rel, data) for rel, data in bundle_skills),
            (install_dir / "cns-goose.snippet.md", rules_bytes),
            (install_dir / ".cns-plugin.json", _build_plugin_stamp_bytes(target, version)),
        ]
        next_steps = [
            f"Merge `{install_dir / 'cns-mcp.snippet.yaml'}` into `{install_dir / 'config.yaml'}` -> `extensions`.",
            f"Pass `--repo <path>` to insert reversible `{cns_clients.CNS_MARKER_START}` markers into `.goosehints` without clobbering existing Goose hints.",
        ]
        return install_dir, planned, next_steps

    if target == "amp":
        install_dir = prefix
        planned = [
            (install_dir / "cns-mcp.snippet.json", _build_amp_mcp_snippet(mcp_bytes)),
            *((install_dir / rel, data) for rel, data in bundle_skills),
            (install_dir / "cns-amp.snippet.md", rules_bytes),
            (install_dir / ".cns-plugin.json", _build_plugin_stamp_bytes(target, version)),
        ]
        next_steps = [
            f"Merge `{install_dir / 'cns-mcp.snippet.json'}` into `{install_dir / 'settings.json'}` -> `amp.mcpServers`.",
            f"Pass `--repo <path>` to insert reversible `{cns_clients.CNS_MARKER_START}` markers into `AGENTS.md` without clobbering existing instructions.",
        ]
        return install_dir, planned, next_steps

    raise ValueError(f"Unsupported target {target!r}; expected one of {', '.join(VALID_TARGETS)}")


def apply_repo_rule_for_target(
    target: str,
    repo_root: Path | str,
    *,
    dry_run: bool = False,
    bundle_dir: Path | None = None,
) -> dict[str, Any]:
    """Safely wire repo-local EOS pointer rules for ``target`` without clobbering existing user prose."""
    if target not in VALID_TARGETS:
        raise ValueError(f"Unsupported target {target!r}; expected one of {', '.join(VALID_TARGETS)}")
    spec = cns_clients.CLIENT_SPECS_BY_ID[target]
    raw_repo = Path(repo_root).expanduser()
    if raw_repo.is_symlink():
        raise ValueError(f"Refusing symlinked repository root: {raw_repo}")
    resolved_repo = raw_repo.resolve()
    src_bundle = (bundle_dir or BUNDLE_DIR).expanduser().resolve()
    rules_bytes = _read_bundle_text(src_bundle, "rules/AGENTS.md")
    rules_text = rules_bytes.decode("utf-8").strip("\n")

    rule_rel = spec.repo_rule_path
    cur = resolved_repo
    for part in Path(rule_rel).parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"Refusing symlinked rule path: {cur}")
    dest = resolved_repo / rule_rel
    if not dest.resolve().is_relative_to(resolved_repo):
        raise ValueError(f"Rule path escapes repository root: {dest}")

    if spec.rule_mode == "dedicated" and target == "cursor":
        existing = dest.read_text(encoding="utf-8") if dest.is_file() else ""
        if existing:
            new_text = cns_clients.apply_marker_rule(existing, rules_text)
        else:
            new_text = _build_cursor_mdc(_build_marker_rule_bytes(rules_bytes)).decode("utf-8")
    else:
        existing = dest.read_text(encoding="utf-8") if dest.is_file() else ""
        new_text = cns_clients.apply_marker_rule(existing, rules_text)

    if not dry_run:
        _atomic_write_bytes(dest, new_text.encode("utf-8"), mode=0o644)
    return {
        "ok": True,
        "target": target,
        "rule_file": str(dest),
        "rel_path": rule_rel,
        "dry_run": bool(dry_run),
    }


def _target_file_mode(target: str, bundle_dir: Path, install_dir: Path, dest: Path) -> int:
    """Return POSIX file mode for installed plugin artifacts, preserving +x on hook scripts."""
    if target == "antigravity":
        try:
            rel = dest.relative_to(install_dir)
            src = bundle_dir / rel
            if (rel.parts and rel.parts[0] == "hooks" and dest.suffix in (".py", ".sh")) or (
                src.is_file() and bool(src.stat().st_mode & stat.S_IXUSR)
            ):
                return 0o755
        except (OSError, ValueError):
            pass
    return 0o644


def install_plugin(
    target: str,
    *,
    prefix: Path | str | None = None,
    dry_run: bool = False,
    upgrade: bool = False,
    bundle_dir: Path | None = None,
    cns_home: Path | str | None = None,
) -> dict[str, Any]:
    """Install or preview EOS plugin artifacts for ``target`` without clobbering user files."""
    if target not in VALID_TARGETS:
        raise ValueError(f"Unsupported target {target!r}; expected one of {', '.join(VALID_TARGETS)}")

    src_bundle = (bundle_dir or BUNDLE_DIR).expanduser().resolve()
    resolved_prefix = (
        Path(prefix).expanduser().resolve() if prefix is not None else _default_prefix(target).expanduser().resolve()
    )
    resolved_eos_home = _resolve_eos_home(cns_home)
    primary_cli_path = resolved_eos_home / "bin" / "cns"
    legacy_cli_path = resolved_eos_home / "bin" / "eos"
    global_cli_path = primary_cli_path
    try:
        if primary_cli_path.is_file():
            global_cli_installed = True
        elif legacy_cli_path.is_file():
            global_cli_installed = True
            global_cli_path = legacy_cli_path
        else:
            global_cli_installed = False
    except OSError:
        global_cli_installed = False

    global_cli_hint = (
        ""
        if global_cli_installed
        else (
            "Global Trusted SwarmCNS CLI not found at ~/.cns/bin/cns. "
            "Run `python3 scripts/install_global.py` to install it before launching the SwarmCNS MCP server."
        )
    )

    install_dir, planned, next_steps = _plan_target_files(target, resolved_prefix, src_bundle)
    planned_paths = [dest for dest, _data in planned]

    existing_files: list[Path] = [dest for dest in planned_paths if dest.exists() or dest.is_symlink()]
    if target == "antigravity" and install_dir.exists() and not existing_files:
        # Catch partially/differently populated existing plugin directory without overwriting.
        for entry in sorted(install_dir.rglob("*")):
            if entry.is_file() or entry.is_symlink():
                existing_files.append(entry)

    version = _load_bundle_version(src_bundle)

    if existing_files and not upgrade:
        return {
            "ok": False,
            "status": "already_installed",
            "target": target,
            "version": version,
            "prefix": str(resolved_prefix),
            "install_dir": str(install_dir),
            "dry_run": bool(dry_run),
            "upgrade": False,
            "files": [str(p) for p in planned_paths],
            "existing_files": [str(p) for p in existing_files],
            "global_cli_path": str(global_cli_path),
            "global_cli_installed": global_cli_installed,
            "global_cli_hint": global_cli_hint,
            "message": (
                f"SwarmCNS plugin artifacts for target '{target}' already exist at {install_dir}. "
                "Re-run with --upgrade to update existing SwarmCNS files cleanly."
            ),
            "next_steps": [
                f"Re-run `python3 scripts/install_plugin.py --target {target} --prefix {resolved_prefix} --upgrade` to update."
            ],
        }

    if dry_run:
        return {
            "ok": True,
            "status": "dry_run",
            "target": target,
            "version": version,
            "prefix": str(resolved_prefix),
            "install_dir": str(install_dir),
            "dry_run": True,
            "upgrade": bool(upgrade),
            "files": [str(p) for p in planned_paths],
            "existing_files": [str(p) for p in existing_files],
            "global_cli_path": str(global_cli_path),
            "global_cli_installed": global_cli_installed,
            "global_cli_hint": global_cli_hint,
            "message": f"Dry run: would write {len(planned_paths)} file(s) for target '{target}' into {install_dir}.",
            "next_steps": next_steps,
        }

    for dest, data in planned:
        _atomic_write_bytes(dest, data, mode=_target_file_mode(target, src_bundle, install_dir, dest))

    status = "upgraded" if (upgrade and existing_files) else "installed"
    return {
        "ok": True,
        "status": status,
        "target": target,
        "version": version,
        "prefix": str(resolved_prefix),
        "install_dir": str(install_dir),
        "dry_run": False,
        "upgrade": bool(upgrade),
        "files": [str(p) for p in planned_paths],
        "existing_files": [str(p) for p in existing_files],
        "global_cli_path": str(global_cli_path),
        "global_cli_installed": global_cli_installed,
        "global_cli_hint": global_cli_hint,
        "message": f"{status.capitalize()} SwarmCNS v{version} bundle for target '{target}' at {install_dir}.",
        "next_steps": next_steps,
    }


def _safe_is_file(path: Path) -> bool:
    try:
        return not path.is_symlink() and path.is_file()
    except OSError:
        return False


def _read_json_version(path: Path) -> tuple[bool, str | None]:
    """Return ``(readable_file, version_or_none)`` without raising on OSError/UTF-8/JSON errors or following symlinks."""
    try:
        if path.is_symlink() or not path.is_file():
            return False, None
        raw = path.read_text(encoding="utf-8", errors="replace")
    except (OSError, UnicodeDecodeError):
        return False, None
    try:
        data = json.loads(raw)
    except ValueError:
        return True, None
    if isinstance(data, dict):
        ver = data.get("version")
        if isinstance(ver, str) and ver.strip():
            return True, ver.strip()
    return True, None


def detect_installed_plugins(home_dir: Path | None = None) -> list[dict[str, Any]]:
    """Inspect all default IDE/agent locations for installed SwarmCNS/EOS plugins (stamped or legacy un-stamped)."""
    raw_home = home_dir if home_dir is not None else Path.home()
    eff_home = Path(raw_home).expanduser()
    try:
        eff_home = eff_home.resolve()
    except OSError:
        pass

    detected: list[dict[str, Any]] = []

    ag_prefix = eff_home / ".gemini" / "config"
    for ag_name in ("cns", "eos"):
        ag_dir = ag_prefix / "plugins" / ag_name
        ag_manifest = ag_dir / "plugin.json"
        has_ag_manifest, ag_ver = _read_json_version(ag_manifest)
        if has_ag_manifest:
            detected.append(
                {
                    "target": "antigravity",
                    "prefix": str(ag_prefix),
                    "install_dir": str(ag_dir),
                    "manifest_path": str(ag_manifest),
                    "version": ag_ver,
                    "legacy_unstamped": ag_ver is None,
                    "legacy_layout": ag_name == "eos",
                }
            )
            break
        elif _safe_is_file(ag_dir / "mcp_config.json") and (
            _safe_is_file(ag_dir / "skills" / "cns-workflow" / "SKILL.md")
            or _safe_is_file(ag_dir / "skills" / "eos-workflow" / "SKILL.md")
        ):
            detected.append(
                {
                    "target": "antigravity",
                    "prefix": str(ag_prefix),
                    "install_dir": str(ag_dir),
                    "manifest_path": str(ag_manifest),
                    "version": None,
                    "legacy_unstamped": True,
                    "legacy_layout": ag_name == "eos",
                }
            )
            break

    for spec in cns_clients.CLIENT_DETECTION_SPECS:
        target = spec.plugin_target
        if not target or target == "antigravity" or not spec.plugin_prefix_rel:
            continue
        prefix = eff_home.joinpath(*Path(spec.plugin_prefix_rel).parts)
        matched_stamp = False
        for stamp_name in (".cns-plugin.json", ".eos-plugin.json"):
            stamp_path = prefix / stamp_name
            has_stamp, ver = _read_json_version(stamp_path)
            if has_stamp:
                detected.append(
                    {
                        "target": target,
                        "prefix": str(prefix),
                        "install_dir": str(prefix),
                        "manifest_path": str(stamp_path),
                        "version": ver,
                        "legacy_unstamped": ver is None,
                        "legacy_layout": stamp_name == ".eos-plugin.json",
                    }
                )
                matched_stamp = True
                break
        if matched_stamp:
            continue
        has_skill = (
            _safe_is_file(prefix / "skills" / "cns-workflow" / "SKILL.md")
            or _safe_is_file(prefix / "skills" / "eos-workflow" / "SKILL.md")
        )
        has_mcp = (
            _safe_is_file(prefix / "cns-mcp.snippet.json")
            or _safe_is_file(prefix / "eos-mcp.snippet.json")
            or (target == "codex" and (_safe_is_file(prefix / "cns-mcp.snippet.toml") or _safe_is_file(prefix / "eos-mcp.snippet.toml")))
            or (target == "goose" and (_safe_is_file(prefix / "cns-mcp.snippet.yaml") or _safe_is_file(prefix / "eos-mcp.snippet.yaml")))
        )
        if has_skill and has_mcp:
            detected.append(
                {
                    "target": target,
                    "prefix": str(prefix),
                    "install_dir": str(prefix),
                    "manifest_path": str(prefix / ".cns-plugin.json"),
                    "version": None,
                    "legacy_unstamped": True,
                }
            )
            continue
        if target == "opencode" and _safe_is_file(prefix / "plugins" / "cns.ts"):
            hook_ver = _read_opencode_plugin_version(prefix / "plugins" / "cns.ts")
            detected.append(
                {
                    "target": target,
                    "prefix": str(prefix),
                    "install_dir": str(prefix),
                    "manifest_path": str(prefix / "plugins" / "cns.ts"),
                    "version": hook_ver,
                    "legacy_unstamped": hook_ver is None,
                }
            )

    return detected


def upgrade_installed_plugins(
    *,
    home_dir: Path | None = None,
    dry_run: bool = False,
    bundle_dir: Path | None = None,
    cns_home: Path | str | None = None,
) -> dict[str, Any]:
    """Upgrade every already-installed SwarmCNS/EOS IDE plugin without creating installs for unused IDEs."""
    src_bundle = (bundle_dir or BUNDLE_DIR).expanduser().resolve()
    version = _load_bundle_version(src_bundle)
    installed = detect_installed_plugins(home_dir=home_dir)
    if not installed:
        return {
            "ok": True,
            "status": "noop",
            "version": version,
            "dry_run": bool(dry_run),
            "targets": [],
            "results": [],
            "message": "No installed SwarmCNS IDE plugins detected; nothing to upgrade.",
        }

    results: list[dict[str, Any]] = []
    targets: list[str] = []
    for item in installed:
        target = str(item["target"])
        res = install_plugin(
            target,
            prefix=item["prefix"],
            dry_run=dry_run,
            upgrade=True,
            bundle_dir=src_bundle,
            cns_home=cns_home,
        )
        results.append(res)
        targets.append(target)

    status = "dry_run" if dry_run else "upgraded"
    action_word = "Dry run: would upgrade" if dry_run else "Upgraded"
    return {
        "ok": all(bool(r.get("ok")) for r in results),
        "status": status,
        "version": version,
        "dry_run": bool(dry_run),
        "targets": targets,
        "results": results,
        "message": f"{action_word} {len(targets)} installed SwarmCNS IDE plugin(s) ({', '.join(targets)}) to v{version}.",
    }


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--target",
        required=True,
        choices=CLI_TARGETS,
        help=(
            "IDE or agent client target (antigravity, claude, cursor, codex, opencode, "
            "cline, roo, zed, goose, amp, or 'all' with --upgrade)"
        ),
    )
    ap.add_argument(
        "--prefix",
        type=Path,
        default=None,
        help=(
            "override target user config directory (defaults to ~/.gemini/config, ~/.claude, "
            "~/.cursor, ~/.codex, ~/.config/opencode, ~/.cline, ~/.roo, ~/.config/zed, "
            "~/.config/goose, or ~/.config/amp)"
        ),
    )
    ap.add_argument(
        "--repo",
        type=Path,
        default=None,
        help=(
            "optional repository root to also wire reversible repo-local EOS rule markers "
            "(e.g. .clinerules, .roo/rules/cns.md, opencode.md, .rules, .goosehints, AGENTS.md)"
        ),
    )
    ap.add_argument(
        "--cns-home",
        "--eos-home",
        dest="cns_home",
        type=Path,
        default=None,
        help="optional override for Global Trusted SwarmCNS home when checking bin/cns (default: ~/.cns, legacy fallback: ~/.eos)",
    )
    ap.add_argument(
        "--home-dir",
        type=Path,
        default=None,
        help="optional user home override when scanning installed plugins with --target all (default: ~)",
    )
    ap.add_argument("--dry-run", action="store_true", help="preview planned file writes without modifying disk")
    ap.add_argument("--upgrade", action="store_true", help="update existing SwarmCNS/EOS-managed plugin/snippet files")
    ap.add_argument("--json", dest="as_json", action="store_true", help="emit machine-readable JSON output")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = _build_parser()
    args = ap.parse_args(argv)
    if args.target == "all":
        if not args.upgrade:
            err = "--target all requires --upgrade so unused IDE directories are never created."
            if args.as_json:
                print(json.dumps({"ok": False, "status": "error", "error": err}, indent=2))
            else:
                print(f"Error: {err}", file=sys.stderr)
            return 2
        if args.prefix is not None:
            err = "--prefix cannot be combined with --target all."
            if args.as_json:
                print(json.dumps({"ok": False, "status": "error", "error": err}, indent=2))
            else:
                print(f"Error: {err}", file=sys.stderr)
            return 2

        result = upgrade_installed_plugins(
            home_dir=args.home_dir,
            dry_run=args.dry_run,
            cns_home=args.cns_home,
        )
        if args.as_json:
            print(json.dumps(result, indent=2))
        else:
            stream = sys.stdout if result["ok"] else sys.stderr
            print(result["message"], file=stream)
            for item in result["results"]:
                print(f"  - {item['target']}: {item['status']} ({item['install_dir']})", file=stream)
                for file_path in item["files"]:
                    prefix_tag = "[preview]" if result["dry_run"] else "[file]   "
                    print(f"      {prefix_tag} {file_path}", file=stream)
            hints = [r["global_cli_hint"] for r in result["results"] if r.get("global_cli_hint")]
            if hints:
                print(f"\nHint: {hints[0]}", file=stream)
        return 0 if result["ok"] else 1

    result = install_plugin(
        args.target,
        prefix=args.prefix,
        dry_run=args.dry_run,
        upgrade=args.upgrade,
        cns_home=args.cns_home,
    )
    if args.repo is not None and result.get("ok"):
        try:
            repo_rule_res = apply_repo_rule_for_target(args.target, args.repo, dry_run=args.dry_run)
            result["repo_rule"] = repo_rule_res
            result.setdefault("files", []).append(repo_rule_res["rule_file"])
        except (OSError, ValueError) as exc:
            result = {
                "ok": False,
                "status": "error",
                "target": args.target,
                "error": str(exc),
                "message": f"Failed to wire repo rule for {args.target}: {exc}",
                "files": result.get("files", []),
                "install_dir": result.get("install_dir", ""),
                "global_cli_hint": result.get("global_cli_hint", ""),
                "next_steps": [],
            }
    if args.as_json:
        print(json.dumps(result, indent=2))
    else:
        stream = sys.stdout if result["ok"] else sys.stderr
        print(result["message"], file=stream)
        print(f"  Target:      {result['target']}", file=stream)
        print(f"  Install dir: {result['install_dir']}", file=stream)
        for file_path in result["files"]:
            prefix_tag = "[preview]" if result["dry_run"] else "[file]   "
            print(f"  {prefix_tag} {file_path}", file=stream)
        if result["global_cli_hint"]:
            print(f"\nHint: {result['global_cli_hint']}", file=stream)
        if result["next_steps"]:
            print("\nNext steps:", file=stream)
            for step in result["next_steps"]:
                print(f"  - {step}", file=stream)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
