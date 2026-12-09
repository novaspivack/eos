"""Formal Lean 4 parity and seeded chaos fuzz suite for Cross-Model Writer != Auditor Gate (EPIC_026_AUT S2-01 Part A)."""

from __future__ import annotations

import random
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import eos_config  # noqa: E402
import eos_orchestrator  # noqa: E402
import epic as epic_mod  # noqa: E402
import export_eos_tables_to_lean  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_git_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Audit Fuzzer")
    _git(repo, "config", "user.email", "audit-fuzzer@example.invalid")
    return repo


# ---------------------------------------------------------------------------
# 1. Lean 4 CrossModelAuditGateMatrix Parity & Zero-Sorry Verification (128 States)
# ---------------------------------------------------------------------------


def test_cross_model_audit_gate_matrix_lean_parity_and_128_states() -> None:
    mismatches = export_eos_tables_to_lean.check_lean_files()
    assert mismatches == []

    root_lean = (ROOT / "formal" / "lean" / "EOSFormal.lean").read_text(encoding="utf-8")
    assert re.search(r"^import\s+EOSFormal\.CrossModelAuditGateMatrix\s*$", root_lean, re.M)

    lean_path = ROOT / "formal" / "lean" / "EOSFormal" / "CrossModelAuditGateMatrix.lean"
    txt = lean_path.read_text(encoding="utf-8")
    assert not re.search(r"\bsorry\b", txt)
    assert not re.search(r"^axiom\b", txt, re.M)

    required_theorems = (
        "table_matches_model",
        "disabled_bypasses",
        "upstream_locked_blocks_skip",
        "missing_metadata_fails_closed",
        "attestation_conflict_fails_closed",
        "same_family_always_denied",
        "pass_iff_distinct_known_consistent_unskipped",
        "gate_exhaustive_coverage",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*CrossModelAuditVerdict\.(\w+)\s*$",
        txt,
        flags=re.M,
    )
    assert len(arms) == 128
    parsed = {
        tuple(x == "true" for x in row[:7]): row[7]
        for row in arms
    }
    for bits in range(128):
        vec = tuple(bool((bits >> i) & 1) for i in range(6, -1, -1))
        expected = eos_orchestrator.evaluate_cross_model_audit_gate(*vec)
        assert parsed[vec] == expected
        assert expected in eos_orchestrator.CROSS_MODEL_AUDIT_GATE_VERDICTS


# ---------------------------------------------------------------------------
# 2. Seeded Alias / Family Normalization & Tool Expectation Collisions (400 trials)
# ---------------------------------------------------------------------------


def test_fuzz_model_family_normalization_and_tool_expectation_400_trials() -> None:
    rng = random.Random(20262601)
    family_samples: list[tuple[str, str]] = [
        ("claude-sonnet-4-5", "anthropic_claude"),
        ("anthropic/claude-opus-4", "anthropic_claude"),
        ("CLAUDE_CODE", "anthropic_claude"),
        ("gemini-2.5-pro", "google_gemini"),
        ("google/gemini-2.5-flash", "google_gemini"),
        ("antigravity-neon", "google_gemini"),
        ("antigravity:hydrogen", "google_gemini"),
        ("antigravity/carbon", "google_gemini"),
        ("gpt-5", "openai"),
        ("openai/gpt-4o", "openai"),
        ("codex-cli", "openai"),
        ("o3-mini", "openai"),
        ("grok-4", "xai_grok"),
        ("xai/grok-3", "xai_grok"),
        ("deepseek-r1", "open_weights"),
        ("qwen-2.5-coder", "open_weights"),
        ("llama-3.3-70b", "open_weights"),
        ("mistral-large", "open_weights"),
        ("ollama/llama3", "open_weights"),
    ]
    multi_model_tools = (
        "opencode",
        "cursor",
        "windsurf",
        "cline",
        "roo",
        "devin",
        "openhands",
        "amp",
        "goose",
        "antigravity",
    )
    seps = ("/", ":", "-", "_", " ")

    for trial in range(400):
        base_raw, expected_fam = rng.choice(family_samples)
        # Mutate casing and separators
        mutated = base_raw.upper() if trial % 2 == 0 else base_raw.lower()
        mutated = (" " * rng.randint(0, 2)) + mutated.replace("-", rng.choice(seps)) + (" " * rng.randint(0, 2))
        assert eos_orchestrator.normalize_model_family(mutated) == expected_fam

        # Multi-model tools must NEVER force a single expected model family
        mm_tool = rng.choice(multi_model_tools)
        mm_mut = mm_tool.upper() if trial % 3 == 0 else mm_tool
        assert eos_orchestrator._tool_expected_model_family(mm_mut) is None

        # Unknown garbage strings fail closed to 'unknown'
        garbage = f"proprietary-engine-{trial}-{rng.randint(100, 999)}"
        assert eos_orchestrator.normalize_model_family(garbage) == "unknown"


# ---------------------------------------------------------------------------
# 3. Allowlist & Pairing Permutations (250 trials)
# ---------------------------------------------------------------------------


def test_fuzz_allowlists_and_recommended_pairings_250_trials() -> None:
    rng = random.Random(20262602)
    models_by_family = {
        "anthropic_claude": ["claude-sonnet-4-5", "anthropic/claude-opus-4"],
        "google_gemini": ["gemini-2.5-pro", "antigravity-neon", "antigravity-hydrogen"],
        "openai": ["gpt-5", "codex-cli", "o3"],
        "xai_grok": ["grok-4", "xai/grok-3"],
        "open_weights": ["deepseek-r1", "ollama/llama3"],
    }
    families = list(models_by_family.keys())

    for trial in range(250):
        fam = rng.choice(families)
        other_fam = rng.choice([f for f in families if f != fam])
        raw_model = rng.choice(models_by_family[fam])
        norm = eos_orchestrator.normalize_model_family(raw_model)
        assert norm == fam

        # Broad family allowlist accepts matching models and rejects disjoint families
        assert eos_orchestrator._model_matches_allowlist(raw_model, norm, [fam]) is True
        assert eos_orchestrator._model_matches_allowlist(raw_model, norm, [other_fam]) is False
        assert eos_orchestrator._model_matches_allowlist("", "unknown", [fam]) is False

        # Pairing hint supports dict, list-of-pairs, list-of-dicts, recommended_auditor_model, preferred_model
        shape = trial % 4
        if shape == 0:
            cfg: dict[str, Any] = {"recommended_auditor_model": "claude-opus-4"}
        elif shape == 1:
            cfg = {"recommended_pairings": {fam: [other_fam]}}
        elif shape == 2:
            cfg = {"recommended_pairings": [[fam, other_fam]]}
        else:
            cfg = {"recommended_pairings": [{"writer": fam, "auditor": other_fam}]}
        hint = eos_orchestrator._recommend_auditor_hint(fam, cfg)
        assert hint.startswith(" (") and hint.endswith(")")


# ---------------------------------------------------------------------------
# 4. Master Policy Lock-In & Attestation Conflict Fuzzing (120 trials)
# ---------------------------------------------------------------------------


def test_fuzz_master_policy_lock_and_attestation_conflicts_120_trials(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rng = random.Random(20262603)
    repo = _init_git_repo(tmp_path / "cm_fuzz_repo")
    (repo / "eos").mkdir()
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: cm-fuzz\n"
        "skeptic:\n"
        "  enabled: true\n"
        "  auto_on_done: true\n"
        "  reopen_on_defect: true\n"
        "  require_different_agent: true\n"
        "  require_different_model_family: false\n",
        encoding="utf-8",
    )
    master_policy_path = tmp_path / "master_policy.yaml"
    master_policy_path.write_text(
        "skeptic:\n"
        "  enabled: true\n"
        "  auto_on_done: true\n"
        "  require_different_model_family: true\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(master_policy_path))
    monkeypatch.setattr(eos_config, "_CONFIG", None)

    ep_dir = repo / "specs" / "EPIC_001_CMA"
    epic_mod.init_epic(ep_dir, "EPIC_001_CMA", "Cross-Model Fuzz", light=True)
    ep = epic_mod.load_epic(ep_dir)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")

    single_vendor_tools = (
        ("claude-code", "anthropic_claude", "google_gemini"),
        ("codex-cli", "openai", "anthropic_claude"),
        ("antigravity-neon", "google_gemini", "openai"),
        ("grok-cli", "xai_grok", "google_gemini"),
    )

    for trial in range(120):
        cid = f"S1-{trial + 1:03d}"
        tool_name, expected_w_fam, spoofed_w_fam = rng.choice(single_vendor_tools)
        mode = trial % 3
        if mode == 0:
            # Spoofed writer_model_family vs single-vendor writer_tool -> attestation conflict
            w_fam = spoofed_w_fam
            a_fam = expected_w_fam  # distinct from spoofed_w_fam, so conflict must win!
        elif mode == 1:
            # Same family writer + auditor -> deny_same_model_family
            w_fam = expected_w_fam
            a_fam = expected_w_fam
        else:
            # Consistent distinct families -> pass_cross_model unless skip requested under Master lock
            w_fam = expected_w_fam
            a_fam = spoofed_w_fam

        card_path = epic_mod.new_card(
            ep,
            cid,
            f"Fuzz card {trial}",
            "S1",
            owns_paths=[f"src/f{trial}.py"],
            scope="Fuzz cross-model audit.",
            acceptance="- Checked",
            auto_approve_dangerous=True,
        )
        # Inject verification evidence, agent, + done status directly
        ev_file = ep.root / "evidence" / f"verify-{cid}.log"
        ev_file.parent.mkdir(parents=True, exist_ok=True)
        ev_file.write_text(
            "EOS Verification Receipt (v1.4.0)\n"
            f"Card: {cid}\n"
            "Epic: EPIC_001_CMA\n"
            "Agent: worker-1\n"
            "Status: PASS\n"
            "Exit Code: 0\n"
            "Git HEAD: deadbeef\n",
            encoding="utf-8",
        )
        ev_hash = epic_mod.hash_evidence_target(ev_file)
        text = card_path.read_text(encoding="utf-8")
        text = text.replace("status: todo", "status: done", 1)
        text = text.replace("agent: null", "agent: worker-1", 1)
        text = text.replace("evidence: []", f"evidence:\n  - evidence/verify-{cid}.log", 1)
        text = text.replace(
            "depends_on: []",
            "depends_on: []\n"
            f"writer_tool: {tool_name}\n"
            f"writer_model_family: {w_fam}\n"
            f"auditor_model_family: {a_fam}\n"
            "evidence_hashes:\n"
            f"  evidence/verify-{cid}.log: {ev_hash}",
            1,
        )
        card_path.write_text(text + "\n- 2026-12-08 — verified pytest -q (PASS)\n", encoding="utf-8")
        cards, _ = epic_mod.load_cards(ep)
        pol = eos_orchestrator.effective_policy(repo, master_policy_path=master_policy_path)
        assert "skeptic.require_different_model_family" in pol["upstream_locked_true"]

        defects = eos_orchestrator._audit_single_done_card(
            ep,
            cards[cid],
            cards,
            set(),
            pol,
            skeptic_by="auditor-2",
            auditor_model_family=a_fam,
            skip_cross_model=(mode == 2 and trial % 2 == 0),
        )
        codes = {d["code"] for d in defects}
        if mode == 0:
            assert "cross_model_attestation_conflict" in codes
        elif mode == 1:
            assert "same_model_family_denied" in codes
        elif trial % 2 == 0:
            assert "skip_cross_model_denied" in codes
        else:
            assert not (codes & {
                "cross_model_attestation_conflict",
                "same_model_family_denied",
                "skip_cross_model_denied",
                "missing_model_family_metadata",
            })
        # Clean up card so epic stays light across iterations
        card_path.unlink()
