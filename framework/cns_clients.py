"""Shared canonical IDE/agent client registry and reversible marker helpers for SwarmCNS.

Pure Python 3.9+ stdlib ONLY — zero third-party dependencies, zero network imports,
zero filesystem mutations on detection. Bundled inside the PyPI wheel (``swarmcns_pkg/_framework``)
so both ``framework/cns_init.py`` and ``scripts/install_plugin.py`` consume a single
wheel-safe source of truth.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

CNS_MARKER_START = "<!-- cns:start -->"
CNS_MARKER_END = "<!-- cns:end -->"
LEGACY_EOS_MARKER_START = "<!-- eos:start -->"
LEGACY_EOS_MARKER_END = "<!-- eos:end -->"

VALID_MARKER_STATES: tuple[str, ...] = ("absent", "valid", "malformed")


class MarkerRuleError(ValueError):
    """Raised when an instruction file contains malformed, unpaired, or nested SwarmCNS markers."""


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
        home_markers=(".gemini/config", ".gemini/config/plugins/cns", ".gemini/config/plugins/eos"),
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
        repo_rule_path=".cursor/rules/cns.mdc",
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
        repo_markers=("opencode.json", "opencode.md", ".opencode", ".opencode/plugins"),
        home_markers=(".config/opencode", ".config/opencode/plugins/cns.ts"),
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
        repo_rule_path=".roo/rules/cns.md",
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


def _find_marker_pair(text: str) -> tuple[str, str, str]:
    """Return ``(state, start_marker, end_marker)`` supporting both canonical and legacy markers."""
    mg_start = text.count(CNS_MARKER_START)
    mg_end = text.count(CNS_MARKER_END)
    eos_start = text.count(LEGACY_EOS_MARKER_START)
    eos_end = text.count(LEGACY_EOS_MARKER_END)

    if mg_start == 0 and mg_end == 0 and eos_start == 0 and eos_end == 0:
        return ("absent", CNS_MARKER_START, CNS_MARKER_END)
    if (mg_start > 0 or mg_end > 0) and (eos_start > 0 or eos_end > 0):
        return ("malformed", CNS_MARKER_START, CNS_MARKER_END)

    for s_tok, e_tok, s_cnt, e_cnt in (
        (CNS_MARKER_START, CNS_MARKER_END, mg_start, mg_end),
        (LEGACY_EOS_MARKER_START, LEGACY_EOS_MARKER_END, eos_start, eos_end),
    ):
        if s_cnt == 0 and e_cnt == 0:
            continue
        if s_cnt == 1 and e_cnt == 1:
            start_idx = text.find(s_tok)
            end_idx = text.find(e_tok)
            if 0 <= start_idx < end_idx:
                return ("valid", s_tok, e_tok)
        return ("malformed", s_tok, e_tok)

    return ("malformed", CNS_MARKER_START, CNS_MARKER_END)


def inspect_marker_state(text: str) -> str:
    """Inspect ``text`` for reversible SwarmCNS/EOS marker integrity.

    Returns:
      - ``"absent"`` when neither start nor end marker is present.
      - ``"valid"`` when exactly one start marker precedes exactly one matching end marker
        cleanly (supporting both ``<!-- cns:start/end -->`` and legacy ``<!-- eos:start/end -->``).
      - ``"malformed"`` on unpaired, reversed, duplicated, mixed, or nested markers.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    state, _, _ = _find_marker_pair(text)
    return state


def apply_marker_rule(existing_text: str, block_body: str) -> str:
    """Insert or replace the ``<!-- cns:start --> ... <!-- cns:end -->`` block byte-safely.

    Migrates legacy ``<!-- eos:start/end -->`` blocks in-place to ``<!-- cns:start/end -->``.
    Preserves all surrounding user prose byte-for-byte. Fails closed with
    ``MarkerRuleError`` if ``existing_text`` contains malformed/unpaired/nested markers
    or if ``block_body`` embeds marker tokens.
    """
    if not isinstance(existing_text, str):
        raise TypeError("existing_text must be a str")
    state, active_start, active_end = _find_marker_pair(existing_text)
    if state == "malformed":
        raise MarkerRuleError(
            "Malformed EOS marker block (unpaired, reversed, or nested markers); refusing to modify file."
        )
    if any(
        tok in block_body
        for tok in (CNS_MARKER_START, CNS_MARKER_END, LEGACY_EOS_MARKER_START, LEGACY_EOS_MARKER_END)
    ):
        raise MarkerRuleError("block_body must not contain EOS marker tokens.")

    clean_body = block_body.strip("\n")
    wrapped = (
        f"{CNS_MARKER_START}\n{clean_body}\n{CNS_MARKER_END}"
        if clean_body
        else f"{CNS_MARKER_START}\n{CNS_MARKER_END}"
    )

    if state == "valid":
        start_idx = existing_text.index(active_start)
        end_idx = existing_text.index(active_end) + len(active_end)
        return existing_text[:start_idx] + wrapped + existing_text[end_idx:]

    if existing_text == "":
        return wrapped + "\n"
    if existing_text.endswith("\n\n"):
        return existing_text + wrapped + "\n"
    if existing_text.endswith("\n"):
        return existing_text + "\n" + wrapped + "\n"
    return existing_text + "\n\n" + wrapped + "\n"


def remove_marker_rule(existing_text: str) -> str:
    """Remove the SwarmCNS or legacy EOS marker block while preserving user prose.

    Fails closed with ``MarkerRuleError`` on malformed markers.
    """
    if not isinstance(existing_text, str):
        raise TypeError("existing_text must be a str")
    state, active_start, active_end = _find_marker_pair(existing_text)
    if state == "absent":
        return existing_text
    if state == "malformed":
        raise MarkerRuleError(
            "Malformed EOS marker block (unpaired, reversed, or nested markers); refusing to modify file."
        )

    start_idx = existing_text.index(active_start)
    end_idx = existing_text.index(active_end) + len(active_end)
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
    "CNS_MARKER_END",
    "CNS_MARKER_START",
    "MarkerRuleError",
    "VALID_MARKER_STATES",
    "apply_marker_rule",
    "detect_installed_clients",
    "inspect_marker_state",
    "remove_marker_rule",
    "supported_clients",
]
