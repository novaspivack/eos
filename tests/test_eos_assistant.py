"""Regression tests for EOS Assistant Knowledge parity and local $0 EOS Chat Assistant v1.3.0 capabilities."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for p in (FRAMEWORK, SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import eos_control  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams as streams_mod  # noqa: E402
from eos_version import EOS_VERSION  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def test_assistant_knowledge_contains_v130_surfaces() -> None:
    """EOS_ASSISTANT_KNOWLEDGE.md stays synchronized with EOS_VERSION and v1.3.x capabilities."""
    assert EOS_VERSION == "1.3.1"
    knowledge = (FRAMEWORK / "EOS_ASSISTANT_KNOWLEDGE.md").read_text(encoding="utf-8")
    for needle in (
        f"**EOS Version:** `{EOS_VERSION}`",
        "epic-operating-system",
        "plugins/agent-plugin/",
        "modules/trackers/",
        "epic.py sync",
        "ForkedSessionError",
        "reclaim.retry_loop_threshold",
        "14 Lean 4 modules with 107 public machine-checked `decide` theorems",
        "TrackerImportGateMatrix.lean",
        "ForkedSessionGateMatrix.lean",
        "RetryLoopStallGateMatrix.lean",
        "check_dashboard_i18n_parity()",
        "26` step-by-step operational handbooks",
        "TRACKER_AND_CRM_BRIDGE_HANDBOOK.md",
    ):
        assert needle in knowledge, f"EOS_ASSISTANT_KNOWLEDGE.md missing {needle!r}"


def test_local_eos_chat_assistant_answers_v130_version_and_feature_queries(tmp_path: Path) -> None:
    """Local $0 EOS Chat Assistant answers v1.3.0 what's-new, trackers, fork-safety, and retry-loop queries."""
    repo = tmp_path / "assistant_v130_repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    install_mod.install(repo)
    snap = streams_mod.collect_repo_snapshot(repo, epic_mod=epic_mod)

    # 1. Version / What's New
    res_ver = eos_control.handle_chat_message(repo, snap, "What's new in EOS v1.3.1?", writable=False)
    for needle in (
        EOS_VERSION,
        "epic-operating-system",
        "plugins/agent-plugin/",
        "modules/trackers/",
        "epic.py sync",
        "ForkedSessionError",
        "reclaim.retry_loop_threshold",
        "14 Lean 4",
        "107",
        "26 operational handbooks",
    ):
        assert needle in res_ver["reply"], f"What's New reply missing {needle!r}: {res_ver['reply']}"

    # 2. Trackers / CRM / PII guardrails
    res_trk = eos_control.handle_chat_message(
        repo,
        snap,
        "How do Jira, Linear, Trello, Notion, and Salesforce tracker sync and PII guardrails work?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_trk["reply"]
    assert "trackers" in res_trk["reply"].lower()
    assert "pii" in res_trk["reply"].lower()

    # 3. Conversation Forking Safety
    res_fork = eos_control.handle_chat_message(
        repo,
        snap,
        "How does Conversation Forking Safety and ForkedSessionError protect /fork sessions?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_fork["reply"]
    assert "ForkedSessionError" in res_fork["reply"]

    # 4. Transcript Retry-Loop Stall Detection
    res_retry = eos_control.handle_chat_message(
        repo,
        snap,
        "How does transcript retry-loop stall detection and reclaim.retry_loop_threshold work?",
        writable=False,
    )
    assert "EOS_ASSISTANT_KNOWLEDGE.md" in res_retry["reply"]
    assert "retry_loop_threshold" in res_retry["reply"]
