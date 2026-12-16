"""Regression tests for SwarmCNS v2.4.1 community polish:
- S1-01: MCP `cns_claim` & CLI `cns claim --json` cross-worktree overlap warnings + strict_path_locks docs
- S1-02: PRIV-06-safe compact `source_id` provenance stamps across all 6 repo-exiting outputs
"""

from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_config  # noqa: E402
import cns_control  # noqa: E402
import cns_digest  # noqa: E402
import cns_mcp  # noqa: E402
import cns_proof  # noqa: E402
import cns_recall  # noqa: E402
import cns_site  # noqa: E402
import epic  # noqa: E402


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo_with_epic(tmp_path: Path, *, strict_path_locks: bool = False) -> tuple[Path, Path, epic.Epic]:
    repo = tmp_path / "demo-app"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    (repo / "src").mkdir()
    (repo / "src" / "shared.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "cns").mkdir()
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        f"repo_id: demo-app\nstrict_path_locks: {'true' if strict_path_locks else 'false'}\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "initial")

    ep_dir = repo / "specs" / "EPIC_001_TST"
    subprocess.run(
        [
            sys.executable,
            str(FRAMEWORK / "epic.py"),
            "init",
            "--epic",
            str(ep_dir),
            "--id",
            "EPIC_001_TST",
            "--title",
            "Demo Test Epic",
        ],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    for cid, title in (
        ("S1-01", "First overlapping task"),
        ("S1-02", "Second overlapping task"),
        ("S1-03", "Third overlapping task"),
    ):
        subprocess.run(
            [
                sys.executable,
                str(FRAMEWORK / "epic.py"),
                "new",
                cid,
                "--epic",
                str(ep_dir),
                "--stage",
                "S1",
                "--title",
                title,
                "--owns-paths",
                "src/shared.py",
                "--scope",
                "Edit shared module safely.",
                "--acceptance",
                "Unit tests pass.",
            ],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
        )
    ep = epic.Epic(ep_dir)
    return repo, ep_dir, ep


def test_mcp_cns_claim_surfaces_cross_worktree_overlap_warnings_in_json(tmp_path: Path) -> None:
    repo, ep_dir, _ = _init_repo_with_epic(tmp_path, strict_path_locks=False)
    wt1 = tmp_path / "wt1"
    wt2 = tmp_path / "wt2"
    _git(repo, "worktree", "add", "-b", "feat/s1-01", str(wt1))
    _git(repo, "worktree", "add", "-b", "feat/s1-02", str(wt2))

    srv = cns_mcp.EosMcpServer(repo_root=repo, profile="full")

    res1 = cns_mcp._tool_claim(
        srv,
        {
            "card_id": "S1-01",
            "epic": "EPIC_001_TST",
            "agent": "agent-a",
            "owns_paths": ["src/shared.py"],
            "worktree": str(wt1),
            "branch": "feat/s1-01",
        },
    )
    assert res1["ok"] is True
    assert not res1.get("warnings")

    # Same working tree hard-refuses by default
    with pytest.raises(epic.CardClaimedError, match="same working tree"):
        cns_mcp._tool_claim(
            srv,
            {
                "card_id": "S1-02",
                "epic": "EPIC_001_TST",
                "agent": "agent-b",
                "owns_paths": ["src/shared.py"],
                "worktree": str(wt1),
                "branch": "feat/s1-01",
            },
        )

    # Separate worktree succeeds with advisory WARN returned directly in MCP JSON payload
    res2 = cns_mcp._tool_claim(
        srv,
        {
            "card_id": "S1-02",
            "epic": "EPIC_001_TST",
            "agent": "agent-b",
            "owns_paths": ["src/shared.py"],
            "worktree": str(wt2),
            "branch": "feat/s1-02",
        },
    )
    assert res2["ok"] is True
    warnings = res2.get("warnings") or []
    assert len(warnings) >= 1
    assert any("src/shared.py" in w and "strict_path_locks" in w for w in warnings)

    # strict_paths=True hard-refuses even across separate worktrees
    wt3 = tmp_path / "wt3"
    _git(repo, "worktree", "add", "-b", "feat/s1-03", str(wt3))
    with pytest.raises(epic.CardClaimedError, match="strict_path_locks"):
        cns_mcp._tool_claim(
            srv,
            {
                "card_id": "S1-03",
                "epic": "EPIC_001_TST",
                "agent": "agent-c",
                "owns_paths": ["src/shared.py"],
                "worktree": str(wt3),
                "branch": "feat/s1-03",
                "strict_paths": True,
            },
        )


def test_cli_claim_json_surfaces_overlap_warnings_and_stderr(tmp_path: Path) -> None:
    repo, ep_dir, _ = _init_repo_with_epic(tmp_path, strict_path_locks=False)
    wt1 = tmp_path / "wt_cli_1"
    wt2 = tmp_path / "wt_cli_2"
    _git(repo, "worktree", "add", "-b", "feat/cli-1", str(wt1))
    _git(repo, "worktree", "add", "-b", "feat/cli-2", str(wt2))

    r1 = subprocess.run(
        [
            sys.executable,
            str(FRAMEWORK / "epic.py"),
            "claim",
            "S1-01",
            "--epic",
            str(ep_dir),
            "--agent",
            "cli-a",
            "--owns-paths",
            "src/shared.py",
            "--worktree",
            str(wt1),
            "--branch",
            "feat/cli-1",
            "--json",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    d1 = json.loads(r1.stdout)
    assert d1["ok"] is True
    assert "warnings" not in d1

    r2 = subprocess.run(
        [
            sys.executable,
            str(FRAMEWORK / "epic.py"),
            "claim",
            "S1-02",
            "--epic",
            str(ep_dir),
            "--agent",
            "cli-b",
            "--owns-paths",
            "src/shared.py",
            "--worktree",
            str(wt2),
            "--branch",
            "feat/cli-2",
            "--json",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "WARN:" in r2.stderr
    d2 = json.loads(r2.stdout)
    assert d2["ok"] is True
    assert any("src/shared.py" in w for w in (d2.get("warnings") or []))


def test_format_source_id_priv06_hygiene_and_sanitization(tmp_path: Path) -> None:
    non_git = tmp_path / "plain_folder"
    non_git.mkdir()
    sid = cns_config.format_source_id(non_git, "brief", "EPIC_001/S1-01")
    assert sid == "plain_folder@nogit:brief/EPIC_001/S1-01"

    # Private redaction omits artifact_ref completely (PRIV-06)
    redacted = cns_config.format_source_id(
        non_git,
        "brief",
        "ROADMAP_PRIVATE/RDM-09",
        repo_id="demo-app",
        git_sha="abcdef1234567890",
        redact_ref=True,
    )
    assert redacted == "demo-app@abcdef1:brief"
    assert "RDM-09" not in redacted
    assert "ROADMAP_PRIVATE" not in redacted

    # Path traversal and absolute home prefixes are scrubbed
    scrubbed = cns_config.format_source_id(
        non_git,
        "replay",
        "../../Users/alice/secret",
        repo_id="my repo / prod",
        git_sha="1234567",
    )
    assert ".." not in scrubbed
    assert scrubbed.startswith("my-repo-prod@1234567:replay/")

    # Double hyphens are collapsed so XML 1.0 SVG comments remain well-formed
    xml_safe = cns_config.format_source_id(
        non_git,
        "replay--card",
        "EPIC--001/S1--01",
        repo_id="my--app--repo",
        git_sha="abcdef1",
    )
    assert "--" not in xml_safe
    assert not xml_safe.endswith("-")
    assert xml_safe == "my-app-repo@abcdef1:replay-card/EPIC-001/S1-01"


def test_all_six_export_surfaces_emit_priv06_safe_source_id(tmp_path: Path) -> None:
    repo, ep_dir, ep = _init_repo_with_epic(tmp_path, strict_path_locks=False)
    short_sha = _git(repo, "rev-parse", "--short=7", "HEAD")

    # 1. Brief
    brief_md = epic.build_brief(ep, "S1-01", no_recall=True, no_repo_map=True)
    assert f"Source ID: `demo-app@{short_sha}:brief/EPIC_001_TST/S1-01`" in brief_md

    # 2. Recall (JSON meta + text footer)
    rec = cns_recall.query_recall(repo, "shared module", exclude_private=True)
    assert rec["meta"]["source_id"] == f"demo-app@{short_sha}:recall"
    rec_text = cns_recall.format_recall_text(rec)
    assert f"Source ID: demo-app@{short_sha}:recall" in rec_text

    # 3. PR Proof (JSON + Markdown footer)
    pr_res = cns_proof.run_pr_proof_check(repo, diff_paths=["src/shared.py"], pr_meta={"title": "S1-01"})
    assert pr_res["source_id"] == f"demo-app@{short_sha}:pr-proof"
    assert f"Source: `demo-app@{short_sha}:pr-proof`" in pr_res["markdown"]

    # 4. Digests (weekly + strategy)
    wk = cns_digest.build_weekly_digest(repo, exclude_private=True)
    assert wk["source_id"] == f"demo-app@{short_sha}:digest"
    assert f"Source ID: `demo-app@{short_sha}:digest`" in cns_digest.format_weekly_digest_markdown(wk)

    st = cns_digest.build_strategy_digest(repo, exclude_private=True, write=False)
    assert st["source_id"] == f"demo-app@{short_sha}:strategy-digest"
    assert f"`demo-app@{short_sha}:strategy-digest`" in st["markdown"]

    # 5. Build Replay (HTML + SVG)
    rep_html = cns_control.build_replay_artifact(repo, fmt="html", exclude_private=True)
    assert rep_html["source_id"] == f"demo-app@{short_sha}:replay/all"
    assert f"<!-- cns-source-id: demo-app@{short_sha}:replay/all -->" in rep_html["content"]

    rep_svg = cns_control.build_replay_artifact(repo, fmt="svg", exclude_private=True)
    assert rep_svg["source_id"] == f"demo-app@{short_sha}:replay/all"
    assert f"<!-- cns-source-id: demo-app@{short_sha}:replay/all -->" in rep_svg["content"]

    # 6. Public Progress Export
    pub_out = tmp_path / "public-out"
    pub_res = cns_site.export_public_progress(repo, pub_out)
    assert pub_res["payload"]["source_id"] == f"demo-app@{short_sha}:public-export"
    assert str(tmp_path) not in pub_res["payload"]["source_id"]


def test_cli_replay_and_svg_xml_safety_and_recall_early_returns(tmp_path: Path) -> None:
    repo, ep_dir, _ = _init_repo_with_epic(tmp_path, strict_path_locks=False)
    # Give repo_id a double-hyphen to prove SVG XML stays valid under ElementTree
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        "repo_id: demo--double--dash\nstrict_path_locks: false\n",
        encoding="utf-8",
    )
    short_sha = _git(repo, "rev-parse", "--short=7", "HEAD")
    expected_repo = "demo-double-dash"

    # 1. CLI `cns replay` emits source_id in JSON, HTML, and valid XML SVG (single comment each)
    html_out = tmp_path / "replay.html"
    svg_out = tmp_path / "replay.svg"
    proc = subprocess.run(
        [
            sys.executable,
            str(FRAMEWORK / "epic.py"),
            "replay",
            "--format",
            "html",
            "--out",
            str(html_out),
            "--svg-out",
            str(svg_out),
            "--json",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    summary_payload = json.loads(proc.stdout)
    expected_sid = f"{expected_repo}@{short_sha}:replay/all"
    assert summary_payload["ok"] is True
    assert summary_payload["source_id"] == expected_sid
    assert "--" not in expected_sid

    html_txt = html_out.read_text(encoding="utf-8")
    svg_txt = svg_out.read_text(encoding="utf-8")
    stamp = f"<!-- cns-source-id: {expected_sid} -->"
    assert html_txt.count(stamp) == 1
    assert svg_txt.count(stamp) == 1
    assert ET.fromstring(svg_txt).tag.endswith("svg")

    # Control layer must not double-stamp HTML or SVG
    ctrl_svg = cns_control.build_replay_artifact(repo, fmt="svg", exclude_private=True)
    assert ctrl_svg["source_id"] == expected_sid
    assert ctrl_svg["content"].count(stamp) == 1
    assert ET.fromstring(ctrl_svg["content"]).tag.endswith("svg")

    # 2. `query_recall()` early returns both include meta.source_id
    denied = cns_recall.query_recall(repo, "anything", exclude_private=False, is_static_export=True)
    assert denied["meta"]["visibility_decision"] == "deny_static_export"
    assert denied["meta"]["source_id"] == f"{expected_repo}@{short_sha}:recall"

    no_db = cns_recall.query_recall(repo, "anything", refresh=False, exclude_private=True)
    assert no_db["meta"]["total_hits"] == 0
    assert no_db["meta"]["source_id"] == f"{expected_repo}@{short_sha}:recall"
