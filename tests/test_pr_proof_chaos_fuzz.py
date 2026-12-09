"""Formal Lean 4 parity, workflow security ratchets, and seeded chaos fuzz suite for EOS PR Proof Gate (EPIC_021_PRF S2-01)."""

from __future__ import annotations

import json
import os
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

import check_eos_invariants  # noqa: E402
import eos_board  # noqa: E402
import eos_proof  # noqa: E402
import eos_security  # noqa: E402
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
    _git(repo, "config", "user.name", "Proof Fuzzer")
    _git(repo, "config", "user.email", "proof-fuzzer@example.invalid")
    return repo


# ---------------------------------------------------------------------------
# 1. Lean 4 PrProofGateMatrix Parity & Zero-Sorry Verification (256 States)
# ---------------------------------------------------------------------------


def test_pr_proof_gate_matrix_lean_parity_and_256_states() -> None:
    mismatches = export_eos_tables_to_lean.check_lean_files()
    assert mismatches == []

    root_lean = (ROOT / "formal" / "lean" / "EOSFormal.lean").read_text(encoding="utf-8")
    assert re.search(r"^import\s+EOSFormal\.PrProofGateMatrix\s*$", root_lean, re.M)

    lean_path = ROOT / "formal" / "lean" / "EOSFormal" / "PrProofGateMatrix.lean"
    txt = lean_path.read_text(encoding="utf-8")
    assert not re.search(r"\bsorry\b", txt)
    assert not re.search(r"^axiom\b", txt, re.M)

    required_theorems = (
        "table_matches_model",
        "no_linked_cards_fails",
        "protected_creep_always_fails",
        "incomplete_cards_never_pass",
        "stale_or_invalid_never_passes",
        "missing_cross_model_never_passes",
        "strict_scope_blocks_unowned",
        "pass_verified_iff",
        "gate_exhaustive_coverage",
    )
    for thm in required_theorems:
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*PrProofVerdict\.(\w+)\s*$",
        txt,
        flags=re.M,
    )
    assert len(arms) == 256
    parsed = {
        tuple(x == "true" for x in row[:8]): row[8]
        for row in arms
    }
    for bits in range(256):
        vec = tuple(bool((bits >> i) & 1) for i in range(7, -1, -1))
        expected = eos_proof.evaluate_pr_proof_gate(*vec)
        assert parsed[vec] == expected
        assert expected in eos_proof.PR_PROOF_GATE_VERDICTS


# ---------------------------------------------------------------------------
# 2. Seeded Adversarial Diff-Path & Blast-Radius Fuzzing (320 trials)
# ---------------------------------------------------------------------------


def test_fuzz_diff_paths_and_blast_radius_protected_non_bypass_320_trials(tmp_path: Path) -> None:
    rng = random.Random(20262101)
    repo = _init_git_repo(tmp_path / "diff_fuzz_repo")
    outside_file = tmp_path / "secret_outside.txt"
    outside_file.write_text("do-not-read", encoding="utf-8")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("print('ok')\n", encoding="utf-8")
    try:
        (repo / "src" / "escape_link.txt").symlink_to(outside_file)
        has_symlink = True
    except OSError:
        has_symlink = False

    bad_inputs = [
        "../outside.py",
        "src/../../etc/passwd",
        "/etc/passwd",
        "\\Windows\\System32\\cmd.exe",
        "C:\\Users\\alice\\secret.txt",
        "D:relative_drive.txt",
        "src/\x00null.py",
        "src/\u202ebidi.py",
        "src/\U000e0020tag.py",
        ".",
        "/",
        "../",
    ]
    if has_symlink:
        bad_inputs.append("src/escape_link.txt")

    for trial in range(160):
        raw_bad = rng.choice(bad_inputs)
        if trial % 3 == 0 and not raw_bad.startswith(("/", "\\")) and ":" not in raw_bad:
            raw_bad = raw_bad.replace("/", "\\")
        with pytest.raises(eos_proof.ProofPathError):
            eos_proof.normalize_diff_path(raw_bad, repo_root=repo)

    # Protected paths can NEVER be bypassed via broad owns_paths wildcards or allowed_unowned_globs
    protected_samples = [
        ".github/workflows/ci.yml",
        "eos/eos_repo_config.yaml",
        ".eos-local/secrets.json",
        ".env",
        ".env.local",
        "AGENTS.md",
        ".cursor/mcp.json",
        "lakefile.lean",
        ".git/hooks/pre-commit",
    ]
    broad_globs = [".", "*", "**", "**/*", ".github/**", "eos/**", "*"]
    for trial in range(160):
        prot_target = rng.choice(protected_samples)
        normal_target = rng.choice(["src/app.py", "tests/test_app.py", "docs/guide.md"])
        owns_broad = rng.sample(broad_globs[:3], k=rng.randint(1, 3))
        allow_globs = rng.sample(broad_globs, k=rng.randint(1, 3)) + [prot_target]
        res = eos_proof.classify_blast_radius(
            [prot_target, normal_target],
            owns_broad,
            allowed_unowned_globs=allow_globs,
            case_insensitive=bool(trial % 2),
        )
        assert res["protected_outside_owns"] is True
        assert prot_target in res["protected_escapes"]
        assert eos_proof.evaluate_pr_proof_gate(
            has_linked_cards=True,
            all_cards_done=True,
            receipts_valid_and_fresh=True,
            protected_outside_owns=res["protected_outside_owns"],
            non_protected_creep=res["non_protected_creep"],
            strict_scope=False,
            require_cross_model=False,
            cross_model_distinct=True,
        ) == "fail_protected_scope_creep"


# ---------------------------------------------------------------------------
# 3. Seeded Forged Receipt, HEAD Drift, Redaction & Malformed PR Metadata Fuzz
# ---------------------------------------------------------------------------


def test_fuzz_forged_receipts_and_head_drift_120_trials(tmp_path: Path) -> None:
    rng = random.Random(20262102)
    repo = _init_git_repo(tmp_path / "receipt_fuzz_repo")
    (repo / "src").mkdir()
    (repo / "src" / "mod.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "src/mod.py")
    _git(repo, "commit", "-m", "base")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    (repo / "src" / "mod.py").write_text("x = 2\n", encoding="utf-8")
    _git(repo, "add", "src/mod.py")
    _git(repo, "commit", "-m", "change")
    head_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    for trial in range(120):
        rec_path = tmp_path / f"verify-S1-{trial:03d}.log"
        mode = trial % 5
        card_id = "S1-02" if mode == 0 else "S1-01"
        epic_id = "EPIC_999_FAKE" if mode == 1 else "EPIC_001_PRF"
        status = "FAIL" if mode == 2 else "PASS"
        exit_code = 1 if mode == 2 else 0
        rec_head = base_sha if mode == 3 else head_sha

        body = (
            "EOS Verification Receipt (v1.4.0)\n"
            f"Card: {card_id}\n"
            f"Epic: {epic_id}\n"
            "Agent: worker-fuzz\n"
            f"Git HEAD: {rec_head}\n"
            "Command: pytest -q\n"
            f"Status: {status}\n"
            f"Exit Code: {exit_code}\n"
            "Finished (UTC): 2026-12-08T12:00:00Z\n"
            "Duration (s): 0.25\n"
        )
        rec_path.write_text(body, encoding="utf-8")
        actual_hash = epic_mod.hash_evidence_target(rec_path)
        recorded_hash = "sha256:" + ("0" * 64) if mode == 4 else actual_hash

        parsed = eos_proof.parse_verify_receipt(
            rec_path,
            f"evidence/{rec_path.name}",
            recorded_hash,
            expected_card_id="S1-01",
            expected_epic_name="EPIC_001_PRF",
        )
        assert parsed is not None
        if mode in (0, 1, 2, 4):
            assert parsed["valid"] is False
        else:
            assert parsed["valid"] is True
            drifted, dfiles, _ = eos_proof._check_git_head_drift(
                repo,
                parsed["git_head"],
                "HEAD",
                ["src/mod.py"],
                ["src/mod.py"],
            )
            assert drifted is True
            assert "src/mod.py" in dfiles
        if rng.random() < 0.25:
            # Ensure non-receipt file names without EOS header return None
            bogus = tmp_path / f"notes-{trial}.txt"
            bogus.write_text("arbitrary log", encoding="utf-8")
            assert eos_proof.parse_verify_receipt(bogus, bogus.name, actual_hash) is None


def test_fuzz_private_redaction_and_malformed_pr_metadata_150_trials(tmp_path: Path) -> None:
    rng = random.Random(20262103)
    repo = _init_git_repo(tmp_path / "priv_pr_repo")
    (repo / "src").mkdir()
    (repo / "src" / "pub.py").write_text("v = 1\n", encoding="utf-8")
    _git(repo, "add", "src/pub.py")
    _git(repo, "commit", "-m", "base")

    (repo / ".gitignore").write_text(".eos-local/\n", encoding="utf-8")
    (repo / "eos").mkdir()
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: priv-pr-fuzz\n"
        "streams:\n"
        "  - id: priv-stream\n"
        "    title: Private Stream\n"
        "    path: .eos-local/streams/priv\n"
        "    kind: eos_epics\n"
        "    private: true\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".gitignore", "eos/eos_repo_config.yaml")
    _git(repo, "commit", "-m", "config")

    ep_dir = repo / ".eos-local" / "streams" / "priv" / "EPIC_001_PRV"
    epic_mod.init_epic(ep_dir, "EPIC_001_PRV", "Proof Privacy Fuzz", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Secret client /Users/alice/private.pem sk-ant-secret1234567890abcdef",
        "S1",
        owns_paths=["src/pub.py"],
        visibility="private",
        scope="Private scope.",
        auto_approve_dangerous=True,
    )

    for trial in range(150):
        # Mix malformed PR metadata shapes & adversarial strings
        bad_shapes: list[Any] = [
            None,
            [],
            "not-a-dict",
            {"title": 123, "body": None, "head": "bad"},
            {
                "title": f"S1-01 <script>alert({trial})</script> /Users/bob/repo/.eos-local/secret.json",
                "body": "Fixes S1-01 \u202e\x07 gh_pat_abc12345678901234567890",
                "head": {"ref": "feat/S1-01-\u2066fuzz"},
            },
        ]
        pr_meta = rng.choice(bad_shapes)
        ids = eos_proof._extract_pr_card_ids(pr_meta if isinstance(pr_meta, dict) else None)
        if isinstance(pr_meta, dict) and isinstance(pr_meta.get("title"), str):
            assert "S1-01" in ids

        res = eos_proof.run_pr_proof_check(
            repo,
            epic_path=ep_dir,
            card_ids=["S1-01"],
            diff_paths=["src/pub.py"],
            pr_meta=pr_meta if isinstance(pr_meta, dict) else None,
        )
        md = res["markdown"]
        assert "/Users/alice" not in md
        assert "/Users/bob" not in md
        assert ".eos-local/" not in md
        assert "sk-ant-" not in md
        assert res["cards"][0]["is_private"] is True
        assert res["cards"][0]["title"] == "[REDACTED PRIVATE CARD]"
        assert res["cards"][0]["owns_paths"] == []


# ---------------------------------------------------------------------------
# 4. Shipped GitHub Workflow Security Ratchet (Positive + Negative)
# ---------------------------------------------------------------------------


def test_shipped_workflow_security_ratchet_positive_and_negative(tmp_path: Path) -> None:
    live_errs: list[str] = []
    check_eos_invariants.check_shipped_workflow_security_ratchet(live_errs, repo_root=ROOT)
    assert live_errs == []

    bad_repo = tmp_path / "bad_wf_repo"
    (bad_repo / ".github" / "workflows").mkdir(parents=True)
    (bad_repo / "actions" / "eos-proof-check").mkdir(parents=True)
    (bad_repo / "examples" / "ci").mkdir(parents=True)

    # 1. pull_request_target + head checkout -> MUST fail
    (bad_repo / ".github" / "workflows" / "eos-pr-proof-reusable.yml").write_text(
        "name: Bad PR Target\n"
        "on:\n"
        "  pull_request_target:\n"
        "jobs:\n"
        "  bad:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "        with:\n"
        "          ref: ${{ github.event.pull_request.head.sha }}\n",
        encoding="utf-8",
    )
    # 2. Inline github.event.* inside run: -> MUST fail
    (bad_repo / "examples" / "ci" / "bad.yml").write_text(
        "name: Bad Interp\n"
        "on: [pull_request]\n"
        "jobs:\n"
        "  bad:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - run: echo \"${{ github.event.pull_request.title }}\"\n",
        encoding="utf-8",
    )
    # 3. Safe env: toJson(github.event.pull_request) -> MUST pass
    (bad_repo / "actions" / "eos-proof-check" / "action.yml").write_text(
        "name: Safe Action\n"
        "runs:\n"
        "  using: composite\n"
        "  steps:\n"
        "    - shell: bash\n"
        "      env:\n"
        "        PR_JSON: ${{ toJson(github.event.pull_request) }}\n"
        "      run: echo ok\n",
        encoding="utf-8",
    )

    bad_errs: list[str] = []
    check_eos_invariants.check_shipped_workflow_security_ratchet(bad_errs, repo_root=bad_repo)
    assert any("pull_request_target" in e for e in bad_errs)
    assert any("script-injection" in e for e in bad_errs)
    assert not any("Safe Action" in e or "action.yml" in e for e in bad_errs)
