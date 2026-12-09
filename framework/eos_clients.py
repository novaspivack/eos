"""Shared canonical IDE/agent client registry and reversible marker helpers for EOS.

Pure Python 3.9+ stdlib ONLY — zero third-party dependencies, zero network imports,
zero filesystem mutations on detection. Bundled inside the PyPI wheel (``eos_pkg/_framework``)
so both ``framework/eos_init.py`` and ``scripts/install_plugin.py`` consume a single
wheel-safe source of truth.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

EOS_MARKER_START = "<!-- eos:start -->"
EOS_MARKER_END = "<!-- eos:end -->"

VALID_MARKER_STATES: tuple[str, ...] = ("absent", "valid", "malformed")


class MarkerRuleError(ValueError):
    """Raised when an instruction file contains malformed, unpaired, or nested EOS markers."""


@dataclass(frozen=True)
class ClientDetectionSpec:
    """Declarative metadata for detecting and wiring an AI coding client."""

    client_id: str
    display_name: str
    repo_markers: tuple[str, ...]
    home_markers: tuple[str, ...]
    plugin_target: str | None
    plugin_prefix_rel: str | None
    repo_rule_path: str
    rule_mode: str  # "marker" | "dedicated"


CLIENT_DETECTION_SPECS: tuple[ClientDetectionSpec, ...] = (
    ClientDetectionSpec(
        client_id="antigravity",
        display_name="Antigravity",
        repo_markers=(".gemini", ".gemini/settings.json", "GEMINI.md"),
        home_markers=(".gemini/config", ".gemini/config/plugins/eos"),
        plugin_target="antigravity",
        plugin_prefix_rel=".gemini/config",
        repo_rule_path="GEMINI.md",
        rule_mode="marker",
    ),
    ClientDetectionSpec(
        client_id="claude",
        display_name="Claude Code",
        repo_markers=("CLAUDE.md", ".claude", ".claude/settings.json", ".claude/settings.local.json"),
        home_markers=(".claude",),
        plugin_target="claude",
        plugin_prefix_rel=".claude",
        repo_rule_path="CLAUDE.md",
        rule_mode="marker",
    ),
    ClientDetectionSpec(
        client_id="cursor",
        display_name="Cursor",
        repo_markers=(".cursor", ".cursor/rules", ".cursorrules", ".cursor/mcp.json"),
        home_markers=(".cursor",),
        plugin_target="cursor",
        plugin_prefix_rel=".cursor",
        repo_rule_path=".cursor/rules/eos.mdc",
        rule_mode="dedicated",
    ),
    ClientDetectionSpec(
        client_id="codex",
        display_name="Codex",
        repo_markers=(".codex", ".codex/config.toml", "AGENTS.md"),
        home_markers=(".codex",),
        plugin_target="codex",
        plugin_prefix_rel=".codex",
        repo_rule_path="AGENTS.md",
        rule_mode="marker",
    ),
    ClientDetectionSpec(
        client_id="opencode",
        display_name="OpenCode",
        repo_markers=("opencode.json", "opencode.md", ".opencode"),
        home_markers=(".config/opencode",),
        plugin_target="opencode",
        plugin_prefix_rel=".config/opencode",
        repo_rule_path="opencode.md",
        rule_mode="marker",
    ),
    ClientDetectionSpec(
        client_id="cline",
        display_name="Cline",
        repo_markers=(".clinerules", ".cline", ".cline/mcp.json"),
        home_markers=(".cline",),
        plugin_target="cline",
        plugin_prefix_rel=".cline",
        repo_rule_path=".clinerules",
        rule_mode="marker",
    ),
    ClientDetectionSpec(
        client_id="roo",
        display_name="Roo Code",
        repo_markers=(".roo", ".roo/rules", ".roo/mcp.json"),
        home_markers=(".roo",),
        plugin_target="roo",
        plugin_prefix_rel=".roo",
        repo_rule_path=".roo/rules/eos.md",
        rule_mode="dedicated",
    ),
    ClientDetectionSpec(
        client_id="windsurf",
        display_name="Windsurf",
        repo_markers=(".windsurfrules", ".windsurf"),
        home_markers=(".codeium/windsurf",),
        plugin_target=None,
        plugin_prefix_rel=None,
        repo_rule_path=".windsurfrules",
        rule_mode="marker",
    ),
    ClientDetectionSpec(
        client_id="devin",
        display_name="Devin",
        repo_markers=(".devin", "devin.json"),
        home_markers=(".devin",),
        plugin_target=None,
        plugin_prefix_rel=None,
        repo_rule_path="AGENTS.md",
        rule_mode="marker",
    ),
    ClientDetectionSpec(
        client_id="zed",
        display_name="Zed",
        repo_markers=(".rules", ".zed", ".zed/settings.json"),
        home_markers=(".config/zed", ".config/zed/settings.json"),
        plugin_target="zed",
        plugin_prefix_rel=".config/zed",
        repo_rule_path=".rules",
        rule_mode="marker",
    ),
    ClientDetectionSpec(
        client_id="goose",
        display_name="Block Goose",
        repo_markers=(".goosehints", ".goose"),
        home_markers=(".config/goose", ".config/goose/config.yaml"),
        plugin_target="goose",
        plugin_prefix_rel=".config/goose",
        repo_rule_path=".goosehints",
        rule_mode="marker",
    ),
    ClientDetectionSpec(
        client_id="amp",
        display_name="Sourcegraph Amp",
        repo_markers=(".amp", ".amp/settings.json"),
        home_markers=(".config/amp", ".config/amp/settings.json"),
        plugin_target="amp",
        plugin_prefix_rel=".config/amp",
        repo_rule_path="AGENTS.md",
        rule_mode="marker",
    ),
    ClientDetectionSpec(
        client_id="gemini-cli",
        display_name="Google Gemini CLI",
        repo_markers=(".gemini/settings.json",),
        home_markers=(".gemini/settings.json", ".gemini/GEMINI.md"),
        plugin_target=None,
        plugin_prefix_rel=None,
        repo_rule_path="GEMINI.md",
        rule_mode="marker",
    ),
)

CLIENT_SPECS_BY_ID: dict[str, ClientDetectionSpec] = {
    spec.client_id: spec for spec in CLIENT_DETECTION_SPECS
}


def supported_clients() -> tuple[str, ...]:
    """Return all registered client IDs in canonical detection order."""
    return tuple(spec.client_id for spec in CLIENT_DETECTION_SPECS)


def _safe_non_symlink_exists(base: Path, rel: str) -> bool:
    """Return True iff ``base / rel`` exists safely without traversing symlinks."""
    try:
        base_res = base.resolve()
        cur = base
        for part in Path(rel).parts:
            cur = cur / part
            if cur.is_symlink():
                return False
        if not cur.exists():
            return False
        return cur.resolve().is_relative_to(base_res)
    except (OSError, ValueError):
        return False


def detect_installed_clients(
    repo_root: Path | str | None,
    home_dir: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Detect installed coding IDEs/agents strictly read-only without creating any directories."""
    eff_repo: Path | None = None
    if repo_root is not None:
        raw_repo = Path(repo_root).expanduser()
        try:
            if not raw_repo.is_symlink() and raw_repo.is_dir():
                eff_repo = raw_repo.resolve()
        except OSError:
            eff_repo = None

    eff_home: Path | None = None
    raw_home = Path(home_dir).expanduser() if home_dir is not None else Path.home()
    try:
        if not raw_home.is_symlink() and raw_home.is_dir():
            eff_home = raw_home.resolve()
    except OSError:
        eff_home = None

    detected: list[dict[str, Any]] = []
    for spec in CLIENT_DETECTION_SPECS:
        repo_hits: list[str] = []
        home_hits: list[str] = []
        if eff_repo is not None:
            for rel in spec.repo_markers:
                if _safe_non_symlink_exists(eff_repo, rel):
                    repo_hits.append(rel)
        if eff_home is not None:
            for rel in spec.home_markers:
                if _safe_non_symlink_exists(eff_home, rel):
                    home_hits.append(f"~/{rel}")
        if repo_hits or home_hits:
            detected.append(
                {
                    "client_id": spec.client_id,
                    "display_name": spec.display_name,
                    "in_repo": bool(repo_hits),
                    "in_home": bool(home_hits),
                    "detected_via": [*repo_hits, *home_hits],
                    "plugin_target": spec.plugin_target,
                    "repo_rule_path": spec.repo_rule_path,
                    "rule_mode": spec.rule_mode,
                }
            )
    return detected


def inspect_marker_state(text: str) -> str:
    """Inspect ``text`` for reversible EOS marker integrity.

    Returns:
      - ``"absent"`` when neither start nor end marker is present.
      - ``"valid"`` when exactly one ``<!-- eos:start -->`` precedes exactly one
        ``<!-- eos:end -->`` cleanly.
      - ``"malformed"`` on unpaired, reversed, duplicated, or nested markers.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    start_count = text.count(EOS_MARKER_START)
    end_count = text.count(EOS_MARKER_END)
    if start_count == 0 and end_count == 0:
        return "absent"
    if start_count == 1 and end_count == 1:
        start_idx = text.find(EOS_MARKER_START)
        end_idx = text.find(EOS_MARKER_END)
        if 0 <= start_idx < end_idx:
            # Ensure end marker does not overlap start marker (disjoint tokens guaranteed here)
            # and reject same-line inline collisions such as "<!-- eos:start --><!-- eos:end -->"
            # only if empty/corrupted? Inline empty pair is still syntactically paired; check
            # line-cleanliness only if needed, otherwise start < end is valid.
            return "valid"
    return "malformed"


def apply_marker_rule(existing_text: str, block_body: str) -> str:
    """Insert or replace the ``<!-- eos:start --> ... <!-- eos:end -->`` block byte-safely.

    Preserves all surrounding user prose byte-for-byte. Fails closed with
    ``MarkerRuleError`` if ``existing_text`` contains malformed/unpaired/nested markers
    or if ``block_body`` embeds marker tokens.
    """
    state = inspect_marker_state(existing_text)
    if state == "malformed":
        raise MarkerRuleError(
            "Malformed EOS marker block (unpaired, reversed, or nested markers); refusing to modify file."
        )
    if EOS_MARKER_START in block_body or EOS_MARKER_END in block_body:
        raise MarkerRuleError("block_body must not contain EOS marker tokens.")

    clean_body = block_body.strip("\n")
    wrapped = (
        f"{EOS_MARKER_START}\n{clean_body}\n{EOS_MARKER_END}"
        if clean_body
        else f"{EOS_MARKER_START}\n{EOS_MARKER_END}"
    )

    if state == "valid":
        start_idx = existing_text.index(EOS_MARKER_START)
        end_idx = existing_text.index(EOS_MARKER_END) + len(EOS_MARKER_END)
        return existing_text[:start_idx] + wrapped + existing_text[end_idx:]

    if existing_text == "":
        return wrapped + "\n"
    if existing_text.endswith("\n\n"):
        return existing_text + wrapped + "\n"
    if existing_text.endswith("\n"):
        return existing_text + "\n" + wrapped + "\n"
    return existing_text + "\n\n" + wrapped + "\n"


def remove_marker_rule(existing_text: str) -> str:
    """Remove the ``<!-- eos:start --> ... <!-- eos:end -->`` block while preserving user prose.

    Fails closed with ``MarkerRuleError`` on malformed markers.
    """
    state = inspect_marker_state(existing_text)
    if state == "absent":
        return existing_text
    if state == "malformed":
        raise MarkerRuleError(
            "Malformed EOS marker block (unpaired, reversed, or nested markers); refusing to modify file."
        )

    start_idx = existing_text.index(EOS_MARKER_START)
    end_idx = existing_text.index(EOS_MARKER_END) + len(EOS_MARKER_END)
    before = existing_text[:start_idx]
    after = existing_text[end_idx:]

    if before == "" and after in ("", "\n"):
        return ""
    if after in ("", "\n"):
        if before.endswith("\n\n"):
            return before[:-1]
        return before
    if before == "":
        if after.startswith("\n\n"):
            return after[2:]
        if after.startswith("\n"):
            return after[1:]
        return after
    if before.endswith("\n\n") and after.startswith("\n\n"):
        return before + after[2:]
    if before.endswith("\n") and after.startswith("\n"):
        return before + after[1:]
    return before + after


__all__ = [
    "CLIENT_DETECTION_SPECS",
    "CLIENT_SPECS_BY_ID",
    "ClientDetectionSpec",
    "EOS_MARKER_END",
    "EOS_MARKER_START",
    "MarkerRuleError",
    "VALID_MARKER_STATES",
    "apply_marker_rule",
    "detect_installed_clients",
    "inspect_marker_state",
    "remove_marker_rule",
    "supported_clients",
]
