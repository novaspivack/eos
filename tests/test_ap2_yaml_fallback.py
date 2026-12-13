"""Unit tests for BUG-003: multi-line quoted and plain YAML scalars in cns_yaml_fallback."""

from __future__ import annotations

import importlib.abc
import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_yaml_fallback  # noqa: E402


def _load_pyyaml_if_available() -> Any:
    try:
        import yaml  # type: ignore[import-untyped]
    except ModuleNotFoundError:
        return None
    return yaml


def _assert_matches_pyyaml(text: str, expected: Any) -> None:
    parsed = cns_yaml_fallback.safe_load(text)
    assert parsed == expected
    pyyaml = _load_pyyaml_if_available()
    if pyyaml is not None:
        assert parsed == pyyaml.safe_load(text)


def test_cns_repo_config_parses_cleanly_and_matches_pyyaml() -> None:
    cfg_path = FRAMEWORK_DIR / "cns_repo_config.yaml"
    text = cfg_path.read_text(encoding="utf-8")
    parsed = cns_yaml_fallback.safe_load(text)
    assert isinstance(parsed, dict)
    assert parsed["repo_id"] == "example-project"
    assert parsed["tool_path"] == "framework/epic.py"
    pyyaml = _load_pyyaml_if_available()
    if pyyaml is not None:
        assert parsed == pyyaml.safe_load(text)


def test_cns_repo_config_with_multiline_persona_brief_guidance_matches_pyyaml() -> None:
    """Reproduces the exact PyYAML-dumped cns_repo_config.yaml persona structure from BUG-003."""
    sample = """repo_id: example-project
approval_authority: Project Owner
push_policy: no_push
validate:
  worktree_check: false
  plugins:
  - optional_audit
  - paper_changes
personas:
  scientist:
    role: scientist
    can_edit_code: false
    allowed_write_paths:
    - docs/research/**
    - specs/**
    model_profile: local_default
    source_format: cns_persona_template
    template: scientist
    recommended_model_tier: frontier
    brief_guidance: 'Apply rigorous scientific method: state falsifiable hypotheses,
      mathematical derivations or formal proof obligations, baselines, ablations,
      and statistical criteria. Distinguish proven facts from conjectures, report
      negative results honestly, and pair with `researcher`, `dialectical-panel`,
      or `breakthrough_strategist` when needed.'
  solutions_architect:
    role: architect
    can_edit_code: false
    allowed_write_paths:
    - specs/**
    - docs/**
    model_profile: local_default
    source_format: cns_persona_template
    template: solutions_architect
    recommended_model_tier: frontier
    brief_guidance: Design modular interfaces, data schemas, security boundaries,
      and failure-handling contracts under specs/** and docs/** only. Identify cross-seam
      impacts, record architectural tradeoffs cleanly, and leave implementation changes
      to coding roles.
  technical_writer:
    role: writer
    can_edit_code: false
    allowed_write_paths:
    - docs/**
    - README.md
    model_profile: local_default
    source_format: cns_persona_template
    template: technical_writer
    recommended_model_tier: standard
    default_ac_format: freeform
    brief_guidance: 'You are an optional Technical Writer persona (`can_edit_code:
      false`).

      - Update user-facing docs, handbooks, CLI/API references, release notes, `docs/REPO_MAP.md`
      prose, and translations strictly within allowed documentation paths.

      - Never modify application source code, build scripts, or CI workflows.

      - Verify every documented CLI flag, command, file path, and count directly against
      live source files; put runnable commands on their own lines in fenced code blocks
      and keep `README.md` concise while placing deep specs in handbooks.'
  program_manager:
    role: coordinator
    can_edit_code: false
    allowed_write_paths:
    - specs/**
    - docs/**
    model_profile: local_default
    source_format: cns_persona_template
    template: program_manager
    recommended_model_tier: frontier
    brief_guidance: Coordinate multi-epic dependencies, sentinel waves (`nested-program`),
      release milestones, and critical-path blockers under specs/** and docs/** only.
"""
    parsed = cns_yaml_fallback.safe_load(sample)
    assert isinstance(parsed, dict)
    personas = parsed["personas"]
    assert set(personas.keys()) == {"scientist", "solutions_architect", "technical_writer", "program_manager"}
    assert personas["scientist"]["brief_guidance"] == (
        "Apply rigorous scientific method: state falsifiable hypotheses, "
        "mathematical derivations or formal proof obligations, baselines, ablations, "
        "and statistical criteria. Distinguish proven facts from conjectures, report "
        "negative results honestly, and pair with `researcher`, `dialectical-panel`, "
        "or `breakthrough_strategist` when needed."
    )
    assert personas["technical_writer"]["brief_guidance"] == (
        "You are an optional Technical Writer persona (`can_edit_code: false`).\n"
        "- Update user-facing docs, handbooks, CLI/API references, release notes, "
        "`docs/REPO_MAP.md` prose, and translations strictly within allowed documentation paths.\n"
        "- Never modify application source code, build scripts, or CI workflows.\n"
        "- Verify every documented CLI flag, command, file path, and count directly against "
        "live source files; put runnable commands on their own lines in fenced code blocks "
        "and keep `README.md` concise while placing deep specs in handbooks."
    )
    pyyaml = _load_pyyaml_if_available()
    if pyyaml is not None:
        assert parsed == pyyaml.safe_load(sample)


@pytest.mark.parametrize(
    ("yaml_text", "expected"),
    [
        (
            "a: 'hello\n  world'\n",
            {"a": "hello world"},
        ),
        (
            "a: 'hello\n\n  world'\n",
            {"a": "hello\nworld"},
        ),
        (
            "a: 'hello\n\n\n  world'\n",
            {"a": "hello\n\nworld"},
        ),
        (
            "a: 'hello\n    \n  world'\n",
            {"a": "hello\nworld"},
        ),
        (
            "a: '\n  hello\n  world'\n",
            {"a": " hello world"},
        ),
        (
            "a: 'hello\n  world\n  '\n",
            {"a": "hello world "},
        ),
        (
            "a: 'hello\n\n  '\n",
            {"a": "hello\n"},
        ),
        (
            "a: '  hello  \n  world  '\n",
            {"a": "  hello world  "},
        ),
        (
            "a: 'it''s\n  fine''\n  here'\n",
            {"a": "it's fine' here"},
        ),
        (
            "a: 'hello\n  ''quoted''\n  end'\n",
            {"a": "hello 'quoted' end"},
        ),
        (
            "a: 'line 1\n  # not a comment\n  line 3' # real comment\n",
            {"a": "line 1 # not a comment line 3"},
        ),
        (
            "a: 'line 1\n  line 2'#inline-comment\n",
            {"a": "line 1 line 2"},
        ),
    ],
)
def test_multiline_single_quoted_scalars(yaml_text: str, expected: dict[str, Any]) -> None:
    _assert_matches_pyyaml(yaml_text, expected)


@pytest.mark.parametrize(
    ("yaml_text", "expected"),
    [
        (
            'a: "hello\n  world"\n',
            {"a": "hello world"},
        ),
        (
            'a: "hello\n\n  world"\n',
            {"a": "hello\nworld"},
        ),
        (
            'a: "\n  hello\n  world"\n',
            {"a": " hello world"},
        ),
        (
            'a: "hello\n  world\n  "\n',
            {"a": "hello world "},
        ),
        (
            'a: "say \\"hi\\"\n  world"\n',
            {"a": 'say "hi" world'},
        ),
        (
            'a: "hello\\"\n  world"\n',
            {"a": 'hello" world'},
        ),
        (
            'a: "hello\\\n  world"\n',
            {"a": "helloworld"},
        ),
        (
            'a: "hello \\\n  world"\n',
            {"a": "hello world"},
        ),
        (
            'a: "hello\\\\\n  world"\n',
            {"a": "hello\\ world"},
        ),
        (
            'a: "hello\\\\\\\n  world"\n',
            {"a": "hello\\world"},
        ),
        (
            'a: "hello\\\n\n  world"\n',
            {"a": "hello\nworld"},
        ),
        (
            'a: "a\\\n  \\\n  b"\n',
            {"a": "ab"},
        ),
        (
            'a: "hello\\   \n  world"\n',
            {"a": "hello  world"},
        ),
        (
            'a: "hello\n  \\ world"\n',
            {"a": "hello  world"},
        ),
        (
            'a: "line1\\nline2\n  line3\\t\\u0041"\n',
            {"a": "line1\nline2 line3\tA"},
        ),
        (
            'a: "hello\\\n  "\n',
            {"a": "hello"},
        ),
        (
            'a: "line 1\n  # not a comment\n  line 3" # real comment\n',
            {"a": "line 1 # not a comment line 3"},
        ),
    ],
)
def test_multiline_double_quoted_scalars(yaml_text: str, expected: dict[str, Any]) -> None:
    _assert_matches_pyyaml(yaml_text, expected)


def test_multiline_quoted_scalars_in_nested_dicts_and_lists() -> None:
    sample = """root:
  nested:
    single: 'first line
      second line'
    double: "alpha \\"beta\\"
      gamma"
  list_of_scalars:
    - 'item one
      cont'
    - "item two
      cont"
    -
      'indented block
      scalar'
    - plain item
      continued
  list_of_dicts:
    - name: alpha
      desc: 'dict item
        with ''quotes''
        and # hash'
      extra: "double
        line"
    - name: beta
      desc: ok
"""
    expected = {
        "root": {
            "nested": {
                "single": "first line second line",
                "double": 'alpha "beta" gamma',
            },
            "list_of_scalars": [
                "item one cont",
                "item two cont",
                "indented block scalar",
                "plain item continued",
            ],
            "list_of_dicts": [
                {
                    "name": "alpha",
                    "desc": "dict item with 'quotes' and # hash",
                    "extra": "double line",
                },
                {
                    "name": "beta",
                    "desc": "ok",
                },
            ],
        }
    }
    _assert_matches_pyyaml(sample, expected)


@pytest.mark.parametrize(
    "bad_yaml",
    [
        "a: '",
        'a: "',
        "a: 'unterminated\n",
        'a: "unterminated\n',
        "a: 'line 1\n  line 2\nb: 3\n",
        'a: "line 1\n  line 2\nb: 3\n',
        "a: 'ends with escaped''\n  still open\n",
        'a: "ends with escaped\\"\n  still open\n',
        "a: 'closed'\n  garbage: 1\n",
        "a: 'closed' unexpected\n",
        'a: "closed" unexpected\n',
        "a: 'line 1\n  line 2' unexpected\n",
        'a: "line 1\n  line 2" unexpected\n',
        "a: 'unterminated\n...\nmore: 'ignored'\n",
    ],
)
def test_unterminated_and_malformed_quoted_strings_raise_yaml_error(bad_yaml: str) -> None:
    with pytest.raises(cns_yaml_fallback.YAMLError):
        cns_yaml_fallback.safe_load(bad_yaml)


def test_install_enable_module_without_pyyaml_handles_multiline_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_spec = importlib.util.spec_from_file_location("install", ROOT / "scripts" / "install.py")
    assert install_spec is not None and install_spec.loader is not None
    install_mod = importlib.util.module_from_spec(install_spec)
    install_spec.loader.exec_module(install_mod)

    cfg = tmp_path / "cns_repo_config.yaml"
    cfg.write_text(
        "repo_id: sample\n"
        "personas:\n"
        "  scientist:\n"
        "    role: scientist\n"
        "    brief_guidance: 'Apply scientific method:\n"
        "      falsifiable hypotheses.'\n"
        "  technical_writer:\n"
        "    role: writer\n"
        "    brief_guidance: 'Line 1\n\n"
        "      - Bullet 2'\n",
        encoding="utf-8",
    )

    class _BlockPyYaml(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname: str, path: Any = None, target: Any = None) -> None:
            if fullname == "yaml" or fullname.startswith("yaml."):
                raise ModuleNotFoundError("No module named 'yaml'")
            return None

    saved_yaml_mods = {k: v for k, v in sys.modules.items() if k == "yaml" or k.startswith("yaml.")}
    for k in list(saved_yaml_mods):
        monkeypatch.delitem(sys.modules, k, raising=False)
    monkeypatch.setattr(sys, "meta_path", [_BlockPyYaml(), *sys.meta_path])

    changed = install_mod.enable_module_in_config(cfg, "releases")
    assert changed is True
    reloaded = cns_yaml_fallback.safe_load(cfg.read_text(encoding="utf-8"))
    assert reloaded["modules"] == ["releases"]
    assert reloaded["personas"]["scientist"]["brief_guidance"] == "Apply scientific method: falsifiable hypotheses."
    assert reloaded["personas"]["technical_writer"]["brief_guidance"] == "Line 1\n- Bullet 2"
