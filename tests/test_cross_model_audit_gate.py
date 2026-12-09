"""Tests for EPIC_026_AUT Part A: Cross-Model Writer != Auditor Gate & Master Policy Lock-In."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import eos_config  # noqa: E402
import eos_orchestrator  # noqa: E402
import epic  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_master_policy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(tmp_path / "nonexistent_master_policy.yaml"))


def _setup_repo(
    tmp_path: Path,
    *,
    config_extra: str = "",
    name: str = "cm_repo",
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], capture_output=True, check=False)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "dev@example.com"], capture_output=True, check=False)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Dev"], capture_output=True, check=False)
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: test-cross-model\n"
        "approval_authority: Test Owner\n"
        "tool_path: eos/epic.py\n"
        + config_extra,
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_CMT"
    epic.init_epic(ep_dir, "EPIC_001_CMT", "Cross-Model Test Epic")
    ep = epic.load_epic(ep_dir)
    (ep.eos / "DECISIONS.md").write_text(
        "# Decisions\n\n## D-20261208-01 — Baseline\n- **Date:** 2026-12-08\n- **Status:** active\n",
        encoding="utf-8",
    )
    return repo, ep_dir


def _make_verifiable_card(
    ep: epic.Epic,
    card_id: str,
    *,
    evidence: list[str] | None = None,
    owns_paths: list[str] | None = None,
) -> Path:
    path = epic.new_card(
        ep,
        card_id,
        f"Card {card_id}",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        evidence or [],
        f"Implement {card_id}.",
        owns_paths=owns_paths,
        status="todo",
    )
    text = path.read_text(encoding="utf-8")
    text = text.replace(epic.PLACEHOLDER_ACCEPTANCE, "- [x] Tests pass")
    text = text.replace(epic.PLACEHOLDER_KEY_FACTS, "Verified via pytest exit 0.")
    text = text.replace("- <What is left before this card can move to done.>", "none")
    path.write_text(text, encoding="utf-8")
    return path


def _run_cli(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(FRAMEWORK_DIR / "epic.py"), *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )


def test_normalize_model_family_aliases() -> None:
    assert eos_orchestrator.normalize_model_family("claude-sonnet-4-5") == "anthropic_claude"
    assert eos_orchestrator.normalize_model_family("anthropic/claude-opus-4") == "anthropic_claude"
    assert eos_orchestrator.normalize_model_family("claude-code") == "anthropic_claude"

    assert eos_orchestrator.normalize_model_family("gemini-2.5-pro") == "google_gemini"
    assert eos_orchestrator.normalize_model_family("google/gemini-2.5-flash") == "google_gemini"
    assert eos_orchestrator.normalize_model_family("antigravity-neon") == "google_gemini"
    assert eos_orchestrator.normalize_model_family("antigravity-hydrogen") == "google_gemini"
    assert eos_orchestrator.normalize_model_family("antigravity-carbon") == "google_gemini"

    assert eos_orchestrator.normalize_model_family("gpt-5") == "openai"
    assert eos_orchestrator.normalize_model_family("openai/gpt-4o") == "openai"
    assert eos_orchestrator.normalize_model_family("o1") == "openai"
    assert eos_orchestrator.normalize_model_family("o3-mini") == "openai"
    assert eos_orchestrator.normalize_model_family("o4-mini") == "openai"
    assert eos_orchestrator.normalize_model_family("codex") == "openai"
    assert eos_orchestrator.normalize_model_family("codex-cli") == "openai"

    assert eos_orchestrator.normalize_model_family("grok-4") == "xai_grok"
    assert eos_orchestrator.normalize_model_family("xai/grok-3") == "xai_grok"

    assert eos_orchestrator.normalize_model_family("deepseek-r1") == "open_weights"
    assert eos_orchestrator.normalize_model_family("qwen-2.5-coder") == "open_weights"
    assert eos_orchestrator.normalize_model_family("llama-3.3-70b") == "open_weights"
    assert eos_orchestrator.normalize_model_family("mistral-large") == "open_weights"
    assert eos_orchestrator.normalize_model_family("ollama/llama3") == "open_weights"

    # Unrecognized or multi-model bare IDE name -> unknown
    assert eos_orchestrator.normalize_model_family("custom-local-v1") == "unknown"
    assert eos_orchestrator.normalize_model_family("antigravity") == "unknown"
    assert eos_orchestrator.normalize_model_family("") == "unknown"
    assert eos_orchestrator.normalize_model_family(None) == "unknown"


def test_evaluate_cross_model_audit_gate_all_128_states() -> None:
    seen_verdicts: set[str] = set()
    state_count = 0
    for req_cm in (False, True):
        for up_lock in (False, True):
            for skip_req in (False, True):
                for has_w in (False, True):
                    for has_a in (False, True):
                        for same_fam in (False, True):
                            for att_conflict in (False, True):
                                state_count += 1
                                verdict = eos_orchestrator.evaluate_cross_model_audit_gate(
                                    req_cm,
                                    up_lock,
                                    skip_req,
                                    has_w,
                                    has_a,
                                    same_fam,
                                    att_conflict,
                                )
                                assert verdict in eos_orchestrator.CROSS_MODEL_AUDIT_GATE_VERDICTS
                                seen_verdicts.add(verdict)
                                if not req_cm:
                                    assert verdict == "bypass_disabled"
                                elif skip_req:
                                    assert verdict == ("deny_skip_locked" if up_lock else "allow_audited_skip")
                                elif not has_w or not has_a:
                                    assert verdict == "deny_missing_metadata"
                                elif att_conflict:
                                    assert verdict == "deny_attestation_conflict"
                                elif same_fam:
                                    assert verdict == "deny_same_model_family"
                                else:
                                    assert verdict == "pass_cross_model"
    assert state_count == 128
    assert seen_verdicts == set(eos_orchestrator.CROSS_MODEL_AUDIT_GATE_VERDICTS)


def test_skeptic_and_pr_proof_config_defaults_and_validation() -> None:
    sk_default = eos_config.load_skeptic_config({})
    assert sk_default["require_different_model_family"] is False
    assert sk_default["allow_unknown_model_family"] is False
    assert sk_default["enforce_cross_model_attestation"] is True
    assert sk_default["allowed_writer_models"] == []
    assert sk_default["allowed_auditor_models"] == []
    assert sk_default["recommended_auditor_model"] is None
    assert "google_gemini" in sk_default["recommended_pairings"]

    bad_sk = eos_config.validate_skeptic_config(
        {
            "skeptic": {
                "require_different_model_family": "yes",
                "allowed_writer_models": "claude",
                "recommended_auditor_model": 123,
                "recommended_pairings": "bad",
            }
        }
    )
    assert len(bad_sk) == 4

    assert eos_config.validate_pr_proof_config(
        {
            "pr_proof": {
                "strict_scope": True,
                "allowed_unowned_globs": ["docs/**"],
                "require_cross_model": False,
                "require_head_match": True,
                "allow_unlinked_prs": False,
                "case_insensitive": False,
            }
        }
    ) == []
    bad_pr = eos_config.validate_pr_proof_config(
        {
            "pr_proof": {
                "strict_scope": "yes",
                "allowed_unowned_globs": ["/etc/passwd", "../secret"],
                "unknown_key": True,
            }
        }
    )
    assert len(bad_pr) >= 3


def test_cross_model_gate_blocks_same_family_and_passes_distinct(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        config_extra=(
            "skeptic:\n"
            "  enabled: true\n"
            "  auto_on_done: true\n"
            "  require_different_agent: true\n"
            "  require_different_model_family: true\n"
            "  reopen_on_defect: true\n"
        ),
    )
    ep = epic.load_epic(ep_dir)
    ev = ep_dir / "evidence" / "ok.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")

    # 1. Same model family across two DIFFERENT agent IDs -> denied!
    _make_verifiable_card(ep, "S1-01", evidence=["evidence/ok.txt"])
    epic.claim_card(ep, "S1-01", agent="claude-dev-1", model_family="claude-sonnet-4-5")
    with pytest.raises(epic.SkepticQaError) as exc_same:
        epic.release_card(
            ep,
            "S1-01",
            status="done",
            agent="claude-dev-1",
            note="Done",
            skeptic_by="claude-reviewer-2",
            auditor_model_family="anthropic/claude-opus-4",
        )
    assert any(d["code"] == "same_model_family_denied" for d in exc_same.value.defects)
    assert epic.parse_card(ep.work / "S1-01.md").status == "todo"

    # 2. Missing auditor_model_family AND omitted --skeptic-by -> fail-closed (never defaults skeptic_by to rel_agent!)
    _make_verifiable_card(ep, "S1-02", evidence=["evidence/ok.txt"])
    epic.claim_card(ep, "S1-02", agent="claude-dev-1", model_family="claude-sonnet-4-5")
    with pytest.raises(epic.SkepticQaError) as exc_missing:
        epic.release_card(ep, "S1-02", status="done", agent="claude-dev-1", note="Done")
    codes_missing = {d["code"] for d in exc_missing.value.defects}
    assert "self_audit_not_allowed" in codes_missing
    assert "missing_model_family_metadata" in codes_missing
    assert epic.parse_card(ep.work / "S1-02.md").status == "todo"

    # 3. Distinct model families (anthropic_claude writer vs google_gemini auditor) -> passes!
    _make_verifiable_card(ep, "S1-03", evidence=["evidence/ok.txt"])
    epic.claim_card(ep, "S1-03", agent="claude-dev-1", session_tool="claude-code", model_family="claude-sonnet-4-5")
    epic.release_card(
        ep,
        "S1-03",
        status="done",
        agent="claude-dev-1",
        note="Verified cleanly",
        skeptic_by="gemini-auditor-1",
        auditor_model_family="antigravity-neon",
        auditor_tool="antigravity",
    )
    c3 = epic.parse_card(ep.work / "S1-03.md")
    assert c3.status == "done"
    assert c3.opt("writer_model_family") == "anthropic_claude"
    assert c3.opt("auditor_model_family") == "google_gemini"
    assert c3.opt("writer_tool") == "claude-code"
    assert c3.opt("auditor_tool") == "antigravity"
    assert c3.opt("cross_model_attestation") in ("self_reported", "transcript_corroborated", "dispatcher_observed")


def test_attestation_conflict_allowlists_and_unknown_policy(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        config_extra=(
            "skeptic:\n"
            "  enabled: true\n"
            "  auto_on_done: true\n"
            "  require_different_model_family: true\n"
            "  allowed_writer_models: [anthropic_claude, openai]\n"
            "  allowed_auditor_models: [google_gemini]\n"
            "  reopen_on_defect: true\n"
        ),
    )
    ep = epic.load_epic(ep_dir)
    ev = ep_dir / "evidence" / "ok.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")

    # 1. Attestation conflict: session_tool=claude-code claiming google_gemini!
    _make_verifiable_card(ep, "S1-01", evidence=["evidence/ok.txt"])
    epic.claim_card(ep, "S1-01", agent="worker-1", session_tool="claude-code", model_family="gemini-2.5-pro")
    with pytest.raises(epic.SkepticQaError) as exc_att:
        epic.release_card(
            ep,
            "S1-01",
            status="done",
            agent="worker-1",
            note="Done",
            skeptic_by="auditor-1",
            auditor_model_family="openai",
        )
    codes = {d["code"] for d in exc_att.value.defects}
    assert "cross_model_attestation_conflict" in codes
    assert "disallowed_writer_model" in codes
    assert "disallowed_auditor_model" in codes

    # 2. allow_unknown_model_family: true allows distinct custom models
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: test-unknown\n"
        "approval_authority: Test Owner\n"
        "tool_path: eos/epic.py\n"
        "skeptic:\n"
        "  enabled: true\n"
        "  auto_on_done: true\n"
        "  require_different_model_family: true\n"
        "  allow_unknown_model_family: true\n",
        encoding="utf-8",
    )
    _make_verifiable_card(ep, "S1-02", evidence=["evidence/ok.txt"])
    epic.claim_card(ep, "S1-02", agent="worker-a", model_family="custom-local-alpha")
    epic.release_card(
        ep,
        "S1-02",
        status="done",
        agent="worker-a",
        note="Done",
        skeptic_by="auditor-b",
        auditor_model_family="custom-local-beta",
    )
    assert epic.parse_card(ep.work / "S1-02.md").status == "done"


def test_master_policy_locks_cross_model_and_blocks_skip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    master = tmp_path / "master_policy.yaml"
    master.write_text(
        "skeptic:\n"
        "  enabled: true\n"
        "  auto_on_done: true\n"
        "  require_different_model_family: true\n"
        "  enforce_cross_model_attestation: true\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(master))

    # Project tries to disable require_different_model_family and enforce_cross_model_attestation
    repo, ep_dir = _setup_repo(
        tmp_path,
        config_extra=(
            "skeptic:\n"
            "  enabled: true\n"
            "  auto_on_done: true\n"
            "  require_different_model_family: false\n"
            "  enforce_cross_model_attestation: false\n"
        ),
    )
    pol = eos_orchestrator.effective_policy(repo, master_policy_path=master)
    assert pol["skeptic"]["require_different_model_family"] is True
    assert pol["skeptic"]["enforce_cross_model_attestation"] is True
    assert "skeptic.require_different_model_family" in pol["upstream_locked_true"]
    assert "skeptic.enforce_cross_model_attestation" in pol["upstream_locked_true"]

    ep = epic.load_epic(ep_dir)
    ev = ep_dir / "evidence" / "ok.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")
    _make_verifiable_card(ep, "S1-01", evidence=["evidence/ok.txt"])
    epic.claim_card(ep, "S1-01", agent="worker-1", model_family="claude-sonnet-4-5")

    # --skip-cross-model is DENIED when Master Policy locks require_different_model_family
    with pytest.raises(epic.SkepticQaError) as exc_skip:
        epic.release_card(
            ep,
            "S1-01",
            status="done",
            agent="worker-1",
            note="Attempt skip",
            skeptic_by="reviewer-1",
            auditor_model_family="claude-opus-4",
            skip_cross_model=True,
        )
    assert any(d["code"] == "skip_cross_model_denied" for d in exc_skip.value.defects)


def test_verify_receipt_records_model_metadata_and_cli_skeptic(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        config_extra=(
            "skeptic:\n"
            "  enabled: true\n"
            "  require_different_model_family: true\n"
        ),
    )
    ep = epic.load_epic(ep_dir)
    _make_verifiable_card(ep, "S1-01")

    cl = _run_cli(
        repo,
        "claim",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--agent",
        "codex-dev",
        "--session-tool",
        "codex",
        "--model-family",
        "gpt-5-codex",
    )
    assert cl.returncode == 0, cl.stderr

    ver = _run_cli(
        repo,
        "verify",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--",
        sys.executable,
        "-c",
        "print('ok')",
    )
    assert ver.returncode == 0, ver.stderr
    receipt = (ep_dir / "evidence" / "verify-S1-01.log").read_text(encoding="utf-8")
    assert "Card: S1-01" in receipt
    assert "Epic: EPIC_001_CMT" in receipt
    assert "Git HEAD:" in receipt
    assert "Writer Model: gpt-5-codex" in receipt
    assert "Writer Model Family: openai" in receipt
    assert "Writer Tool: codex" in receipt

    rl = _run_cli(
        repo,
        "release",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--agent",
        "codex-dev",
        "--status",
        "done",
        "--note",
        "Verified",
        "--skip-cross-model",
    )
    assert rl.returncode == 0, rl.stderr

    sk_fail = _run_cli(
        repo,
        "orchestrator",
        "skeptic",
        "--repo",
        str(repo),
        "--by",
        "openai-auditor",
        "--auditor-model-family",
        "o3-mini",
        "--json",
    )
    assert sk_fail.returncode == 0, sk_fail.stderr
    fail_data = json.loads(sk_fail.stdout)
    assert fail_data["flagged_count"] == 1
    assert any(d["code"] == "same_model_family_denied" for d in fail_data["findings"][0]["defects"])

    sk_ok = _run_cli(
        repo,
        "orchestrator",
        "skeptic",
        "--repo",
        str(repo),
        "--by",
        "claude-auditor",
        "--auditor-model-family",
        "claude-sonnet-4-5",
        "--auditor-tool",
        "claude-code",
        "--apply",
        "--json",
    )
    assert sk_ok.returncode == 0, sk_ok.stderr
    ok_data = json.loads(sk_ok.stdout)
    assert ok_data["flagged_count"] == 0
    assert ok_data["clean"] is True
    assert epic.parse_card(ep.work / "S1-01.md").opt("auditor_model_family") == "anthropic_claude"


def test_disabled_cross_model_emits_nonblocking_self_audit_notice(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        config_extra=(
            "skeptic:\n"
            "  enabled: true\n"
            "  require_different_model_family: false\n"
        ),
    )
    ep = epic.load_epic(ep_dir)
    ev = ep_dir / "evidence" / "ok.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")
    _make_verifiable_card(ep, "S1-01", evidence=["evidence/ok.txt"])
    epic.claim_card(ep, "S1-01", agent="claude-dev", model_family="claude-sonnet-4-5")
    epic.release_card(ep, "S1-01", status="done", agent="claude-dev", note="Verified")

    res = eos_orchestrator.skeptic_audit(repo, by="claude-dev", auditor_model_family="claude-sonnet-4-5")
    assert res["clean"] is True
    assert res["flagged_count"] == 0
    assert len(res["cross_model_notices"]) == 1
    assert res["cross_model_notices"][0]["notice"] == "Same-Model Self-Audit"


def test_cross_model_one_line_opt_in_and_skip_skeptic_locked_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # P0-2 & P1-2: 1-line opt-in `require_different_model_family: true` without auto_on_done/enabled
    repo, ep_dir = _setup_repo(
        tmp_path,
        name="one_line_cm",
        config_extra=(
            "skeptic:\n"
            "  require_different_model_family: true\n"
        ),
    )
    ep = epic.load_epic(ep_dir)
    ev = ep_dir / "evidence" / "ok.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")

    _make_verifiable_card(ep, "S1-01", evidence=["evidence/ok.txt"])
    epic.claim_card(ep, "S1-01", agent="claude-dev", model_family="claude-sonnet-4-5")

    # 1. Enforces Writer != Auditor on release even without skeptic.auto_on_done: true
    with pytest.raises(epic.SkepticQaError) as exc_same:
        epic.release_card(
            ep,
            "S1-01",
            status="done",
            agent="claude-dev",
            note="Attempt same family",
            skeptic_by="claude-rev",
            auditor_model_family="claude-opus-4",
        )
    assert any(d["code"] == "same_model_family_denied" for d in exc_same.value.defects)
    assert epic.parse_card(ep.work / "S1-01.md").status == "todo"

    # 2. Enforces on `status done` too
    epic.claim_card(ep, "S1-01", agent="claude-dev", model_family="claude-sonnet-4-5")
    with pytest.raises(epic.SkepticQaError) as exc_status:
        epic.set_status(
            ep,
            "S1-01",
            "done",
            "Attempt status done without cross-model",
            skeptic_by="claude-rev",
            auditor_model_family="claude-opus-4",
        )
    assert any(d["code"] == "same_model_family_denied" for d in exc_status.value.defects)
    assert epic.parse_card(ep.work / "S1-01.md").status == "todo"

    # 3. Solo `orchestrator skeptic` runs automatically without `--solo` under 1-line opt-in
    sk_res = _run_cli(
        repo,
        "orchestrator",
        "skeptic",
        "--repo",
        str(repo),
        "--json",
    )
    assert sk_res.returncode == 0, sk_res.stderr
    sk_data = json.loads(sk_res.stdout)
    assert sk_data["enabled"] is True

    # 4. Master Policy locking `require_different_model_family: true` blocks `--skip-skeptic` fail-closed!
    master = tmp_path / "cm_master_policy.yaml"
    master.write_text(
        "skeptic:\n"
        "  require_different_model_family: true\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(master))
    epic.claim_card(ep, "S1-01", agent="claude-dev", model_family="claude-sonnet-4-5")
    with pytest.raises(epic.SkepticQaError) as exc_skip_sk:
        epic.release_card(
            ep,
            "S1-01",
            status="done",
            agent="claude-dev",
            note="Attempt --skip-skeptic bypass",
            skeptic_by="claude-rev",
            auditor_model_family="claude-opus-4",
            skip_skeptic=True,
        )
    assert any("locked by Master/Parent Policy" in d["message"] for d in exc_skip_sk.value.defects)
    assert epic.parse_card(ep.work / "S1-01.md").status == "todo"


def test_specific_model_allowlists_preserve_raw_ids_end_to_end(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        name="allowlist_specific",
        config_extra=(
            "skeptic:\n"
            "  require_different_model_family: true\n"
            "  allowed_writer_models: [claude-sonnet-4-5]\n"
            "  allowed_auditor_models: [gemini-2.5-pro]\n"
            "  reopen_on_defect: true\n"
        ),
    )
    ep = epic.load_epic(ep_dir)
    ev = ep_dir / "evidence" / "ok.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")

    # 1. Exact allowed specific writer + specific auditor passes end-to-end
    _make_verifiable_card(ep, "S1-01", evidence=["evidence/ok.txt"])
    cl = _run_cli(
        repo,
        "claim",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--agent",
        "dev-1",
        "--model-family",
        "claude-sonnet-4-5",
    )
    assert cl.returncode == 0, cl.stderr
    ver = _run_cli(
        repo,
        "verify",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--",
        sys.executable,
        "-c",
        "print('ok')",
    )
    assert ver.returncode == 0, ver.stderr
    receipt_txt = (ep_dir / "evidence" / "verify-S1-01.log").read_text(encoding="utf-8")
    assert "Writer Model: claude-sonnet-4-5" in receipt_txt
    assert "Writer Model Family: anthropic_claude" in receipt_txt

    rl = _run_cli(
        repo,
        "release",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--agent",
        "dev-1",
        "--status",
        "done",
        "--note",
        "Verified",
        "--skeptic-by",
        "aud-1",
        "--auditor-model-family",
        "gemini-2.5-pro",
    )
    assert rl.returncode == 0, rl.stderr
    c1 = epic.parse_card(ep.work / "S1-01.md")
    assert c1.status == "done"
    assert c1.opt("writer_model") == "claude-sonnet-4-5"
    assert c1.opt("writer_model_family") == "anthropic_claude"
    assert c1.opt("auditor_model_family") == "google_gemini"
    assert c1.opt("reviewer_model") == "gemini-2.5-pro"

    # 2. Disallowed specific model within the SAME family is still rejected!
    _make_verifiable_card(ep, "S1-02", evidence=["evidence/ok.txt"])
    epic.claim_card(ep, "S1-02", agent="dev-2", model_family="claude-opus-4")
    with pytest.raises(epic.SkepticQaError) as exc_dis:
        epic.release_card(
            ep,
            "S1-02",
            status="done",
            agent="dev-2",
            note="Wrong specific models",
            skeptic_by="aud-2",
            auditor_model_family="gemini-2.0-flash",
        )
    dis_codes = {d["code"] for d in exc_dis.value.defects}
    assert "disallowed_writer_model" in dis_codes
    assert "disallowed_auditor_model" in dis_codes



def test_reopen_clears_stale_reviewer_model_preventing_cross_model_bypass(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        name="reopen_clear_reviewer",
        config_extra=(
            "skeptic:\n"
            "  require_different_model_family: true\n"
            "  reopen_on_defect: true\n"
        ),
    )
    ep = epic.load_epic(ep_dir)
    ev = ep_dir / "evidence" / "ok.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")
    _make_verifiable_card(ep, "S1-01", evidence=["evidence/ok.txt"])

    epic.claim_card(ep, "S1-01", agent="claude-dev", model_family="claude-sonnet-4-5")
    epic.release_card(
        ep,
        "S1-01",
        status="done",
        agent="claude-dev",
        note="Initial verified close",
        skeptic_by="gemini-aud",
        auditor_model_family="gemini-2.5-pro",
    )
    assert epic.parse_card(ep.work / "S1-01.md").opt("reviewer_model") == "gemini-2.5-pro"

    # Reopen card -> must clear auditor_model, auditor_model_family, auditor_tool, AND reviewer_model
    epic.set_status(ep, "S1-01", "todo", "Reopening for follow-up fix")
    reopened = epic.parse_card(ep.work / "S1-01.md")
    assert reopened.opt("auditor_model") is None
    assert reopened.opt("auditor_model_family") is None
    assert reopened.opt("reviewer_model") is None

    # Subsequent unaudited release without auditor_model_family MUST fail closed
    epic.claim_card(ep, "S1-01", agent="claude-dev", model_family="claude-sonnet-4-5")
    with pytest.raises(epic.SkepticQaError) as exc_missing:
        epic.release_card(
            ep,
            "S1-01",
            status="done",
            agent="claude-dev",
            note="Unaudited second close",
        )
    assert any(d["code"] == "missing_model_family_metadata" for d in exc_missing.value.defects)
    assert epic.parse_card(ep.work / "S1-01.md").status == "todo"
