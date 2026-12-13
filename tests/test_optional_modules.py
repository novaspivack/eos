"""Comprehensive tests for optional modules (`experiments`, `releases`, `ops`),
simultaneous 4-module composition, trusted global packaging, and AST invariants.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import cns_config  # noqa: E402
import cns_security  # noqa: E402
import cns_trust  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402
import install_global as install_global_mod  # noqa: E402
import check_cns_invariants as invariants_mod  # noqa: E402
import streams  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _run_py(repo: Path, *args: str, ok: bool = True, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ("PORTABLE_EOS_CONFIG", "EXAMPLE_EOS_CONFIG", "CNS_TRUSTED_RUNTIME")}
    if extra_env:
        env.update(extra_env)
    res = subprocess.run([sys.executable, *args], cwd=repo, capture_output=True, text=True, env=env)
    if ok:
        assert res.returncode == 0, res.stdout + res.stderr
    return res


def _init_repo(tmp_path: Path, name: str, *, modules: tuple[str, ...] = (), epic_id: str = "EPIC_001_TST") -> tuple[Path, str]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    installer.install(repo, modules=modules)
    ep_rel = f"specs/{epic_id}"
    _run_py(repo, "cns/epic.py", "init", "--epic", ep_rel, "--id", epic_id, "--title", f"Test {epic_id}")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    return repo, ep_rel


def _add_fm(repo: Path, ep_rel: str, cid: str, lines: list[str]) -> Path:
    p = repo / ep_rel / "_cns" / "work" / f"{cid}.md"
    text = p.read_text(encoding="utf-8")
    block = "\n".join(lines)
    p.write_text(text.replace("\ncreated:", f"\n{block}\ncreated:", 1), encoding="utf-8")
    return p


def _set_status(repo: Path, ep_rel: str, cid: str, status: str) -> None:
    p = repo / ep_rel / "_cns" / "work" / f"{cid}.md"
    p.write_text(p.read_text(encoding="utf-8").replace("status: todo", f"status: {status}", 1), encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. modules/experiments/
# ---------------------------------------------------------------------------


def test_experiments_greedy_ratchet_ledger_oracle_sha_and_safe_discard(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    repo, ep_rel = _init_repo(tmp_path, "exp_repo", modules=("experiments",), epic_id="EPIC_001_EXP")

    # Create target file and locked deterministic oracle script.
    target_file = repo / "target_ansatz.py"
    target_file.write_text("COEFF = 1.0\n", encoding="utf-8")
    eval_script = repo / "eval_oracle.py"
    eval_script.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "txt = Path('target_ansatz.py').read_text()\n"
        "val = 0.25 if '0.25' in txt else float(sys.argv[1])\n"
        "print(json.dumps({'val_loss': val}))\n",
        encoding="utf-8",
    )
    eval_sha = hashlib.sha256(eval_script.read_bytes()).hexdigest()
    unrelated = repo / "notes_untouched.txt"
    unrelated.write_text("do not reset me\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add oracle and target")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # Create 2 candidate cards in wave 1: EXP-01 improves (0.35 < 0.50), EXP-02 regresses (0.75 > 0.50).
    _run_py(repo, "cns/epic.py", "new", "EXP-01", "--epic", ep_rel, "--title", "Lower lr", "--stage", "EXP")
    _add_fm(
        repo,
        ep_rel,
        "EXP-01",
        [
            "metric_name: val_loss",
            "metric_direction: min",
            "strategy: greedy",
            "oracle_type: mechanical",
            'eval_cmd: "python3 eval_oracle.py 0.35"',
            f"eval_script_sha256: {eval_sha}",
            "timeout_sec: 30",
            "editable_paths: [target_ansatz.py]",
            f"baseline_sha: {base_sha}",
            "baseline_value: 0.5",
            "keep_decision: pending",
            "wave: 1",
        ],
    )
    _run_py(repo, "cns/epic.py", "new", "EXP-02", "--epic", ep_rel, "--title", "Bad step", "--stage", "EXP")
    _add_fm(
        repo,
        ep_rel,
        "EXP-02",
        [
            "metric_name: val_loss",
            "metric_direction: min",
            "strategy: greedy",
            "oracle_type: mechanical",
            'eval_cmd: "python3 eval_oracle.py 0.75"',
            f"eval_script_sha256: {eval_sha}",
            "timeout_sec: 30",
            "editable_paths: [target_ansatz.py]",
            f"baseline_sha: {base_sha}",
            "baseline_value: 0.5",
            "keep_decision: pending",
            "wave: 1",
        ],
    )

    res = _run_py(repo, "cns/epic.py", "exp", "evaluate", "--wave", "1", "--epic", ep_rel, "--strategy", "greedy", "--json")
    payload = json.loads(res.stdout)
    by_id = {r["card_id"]: r for r in payload["results"]}
    assert by_id["EXP-01"]["keep_decision"] == "keep"
    assert by_id["EXP-01"]["candidate_value"] == 0.35
    assert by_id["EXP-01"]["oracle_sha256"] == eval_sha
    assert by_id["EXP-02"]["keep_decision"] == "discard"
    assert by_id["EXP-02"]["candidate_value"] == 0.75

    # Append-only ledger recorded both runs (negative result preserved!).
    ledger = repo / ep_rel / "_cns" / "experiments" / "ledger.jsonl"
    assert ledger.is_file()
    lines = [json.loads(ln) for ln in ledger.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 2

    # Validate passes after render.
    _run_py(repo, "cns/epic.py", "render", "--epic", ep_rel)
    _run_py(repo, "cns/epic.py", "validate", "--epic", ep_rel)

    # Compare and leaderboard commands work.
    cmp_res = json.loads(_run_py(repo, "cns/epic.py", "exp", "compare", "EXP-01", "EXP-02", "--epic", ep_rel, "--json").stdout)
    assert cmp_res["winner"] == "EXP-01"
    lb_res = json.loads(_run_py(repo, "cns/epic.py", "exp", "leaderboard", "--epic", ep_rel, "--json").stdout)
    assert lb_res["entries"][0]["id"] == "EXP-01"

    # Tampering eval_oracle.py fails BOTH validate AND exp evaluate before running!
    eval_script.write_text("print('{\"val_loss\": 0.0001}')\n", encoding="utf-8")
    bad_val = _run_py(repo, "cns/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert bad_val.returncode != 0
    assert "eval_script_sha256 mismatch" in bad_val.stdout + bad_val.stderr
    bad_eval = _run_py(repo, "cns/epic.py", "exp", "evaluate", "--wave", "1", "--epic", ep_rel, ok=False)
    assert bad_eval.returncode != 0
    assert "eval_script_sha256 mismatch" in bad_eval.stdout + bad_eval.stderr

    # Restore oracle & test safe discard isolation (never git reset --hard on main, restores only editable_paths).
    eval_script.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "txt = Path('target_ansatz.py').read_text()\n"
        "val = 0.25 if '0.25' in txt else float(sys.argv[1])\n"
        "print(json.dumps({'val_loss': val}))\n",
        encoding="utf-8",
    )
    target_file.write_text("COEFF = 999.0 # candidate dirty edit\n", encoding="utf-8")
    unrelated.write_text("user local edit preserved\n", encoding="utf-8")
    _run_py(repo, "cns/epic.py", "new", "EXP-03", "--epic", ep_rel, "--title", "Discarded dirty candidate", "--stage", "EXP")
    _add_fm(
        repo,
        ep_rel,
        "EXP-03",
        [
            "metric_name: val_loss",
            "metric_direction: min",
            "strategy: greedy",
            "oracle_type: mechanical",
            'eval_cmd: "python3 eval_oracle.py 0.90"',
            f"eval_script_sha256: {eval_sha}",
            "editable_paths: [target_ansatz.py]",
            f"baseline_sha: {base_sha}",
            "baseline_value: 0.5",
            "keep_decision: pending",
            "wave: 2",
        ],
    )
    # Protected checkout (main/master) refuses git checkout and uses snapshot_restore only.
    res_w2_prot = _run_py(
        repo,
        "cns/epic.py",
        "exp",
        "evaluate",
        "--wave",
        "2",
        "--epic",
        ep_rel,
        "--restore-discard",
        "--json",
    )
    p_w2_prot = json.loads(res_w2_prot.stdout)
    assert p_w2_prot["results"][0]["keep_decision"] == "discard"
    assert p_w2_prot["results"][0]["discard_restore"]["method"] == "snapshot_restore"
    assert p_w2_prot["results"][0]["discard_restore"]["protected_checkout"] is True
    assert target_file.read_text(encoding="utf-8") == "COEFF = 999.0 # candidate dirty edit\n"
    assert unrelated.read_text(encoding="utf-8") == "user local edit preserved\n"

    # On a non-protected experiment branch, safe_discard_restore restores editable_paths to baseline_sha.
    _git(repo, "checkout", "-qb", "exp/wave-2")
    _run_py(repo, "cns/epic.py", "new", "EXP-04", "--epic", ep_rel, "--title", "Branch discarded candidate", "--stage", "EXP")
    _add_fm(
        repo,
        ep_rel,
        "EXP-04",
        [
            "metric_name: val_loss",
            "metric_direction: min",
            "strategy: greedy",
            "oracle_type: mechanical",
            'eval_cmd: "python3 eval_oracle.py 0.91"',
            f"eval_script_sha256: {eval_sha}",
            "editable_paths: [target_ansatz.py]",
            f"baseline_sha: {base_sha}",
            "baseline_value: 0.5",
            "keep_decision: pending",
            "wave: 3",
        ],
    )
    res_w3 = _run_py(
        repo,
        "cns/epic.py",
        "exp",
        "evaluate",
        "--wave",
        "3",
        "--epic",
        ep_rel,
        "--restore-discard",
        "--json",
    )
    p_w3 = json.loads(res_w3.stdout)
    assert p_w3["results"][0]["keep_decision"] == "discard"
    assert p_w3["results"][0]["discard_restore"]["method"] == "git_path_checkout"
    # Unrelated file and HEAD were NOT reset; target_ansatz.py was restored to baseline_sha!
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == base_sha
    assert unrelated.read_text(encoding="utf-8") == "user local edit preserved\n"
    assert target_file.read_text(encoding="utf-8") == "COEFF = 1.0\n"


def test_experiments_beam_mode_validation_constraints_and_goodhart_warning(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    repo, ep_rel = _init_repo(tmp_path, "exp_beam", modules=("experiments",), epic_id="EPIC_002_EXP")
    eval_script = repo / "eval_beam.py"
    eval_script.write_text("# uses llm_as_judge fallback check\nprint('0.80')\n", encoding="utf-8")
    eval_sha = hashlib.sha256(eval_script.read_bytes()).hexdigest()

    # Wave 1 in beam mode (width=2) with 3 candidates, all worse than baseline 0.50 (rugged landscape).
    for idx, val in ((1, 0.55), (2, 0.62), (3, 0.95)):
        cid = f"EXP-0{idx}"
        _run_py(repo, "cns/epic.py", "new", cid, "--epic", ep_rel, "--title", f"Beam cand {idx}", "--stage", "EXP")
        _add_fm(
            repo,
            ep_rel,
            cid,
            [
                "metric_name: pde_residual",
                "metric_direction: min",
                "strategy: beam",
                "beam_width: 2",
                "oracle_type: mechanical",
                f"editable_paths: [ansatz_{idx}.py]",
                "baseline_value: 0.5",
                f"candidate_value: {val}",
                "keep_decision: pending",
                "wave: 1",
                f'eval_cmd: "python3 eval_beam.py"',
                f"eval_script_sha256: {eval_sha}",
            ],
        )
        # Note: eval_beam.py prints 0.80 when run; clear eval_cmd on pre-scored test or test pre-scored values:
        p = repo / ep_rel / "_cns" / "work" / f"{cid}.md"
        p.write_text(p.read_text(encoding="utf-8").replace(f'eval_cmd: "python3 eval_beam.py"\n', ""), encoding="utf-8")

    # Remove eval_script_sha256 since eval_cmd was removed for pre-scored beam test, keep one card with eval_beam.py to test Goodhart warning
    for idx in (1, 2, 3):
        p = repo / ep_rel / "_cns" / "work" / f"EXP-0{idx}.md"
        p.write_text(p.read_text(encoding="utf-8").replace(f"eval_script_sha256: {eval_sha}\n", ""), encoding="utf-8")

    res = json.loads(_run_py(repo, "cns/epic.py", "exp", "evaluate", "--wave", "1", "--epic", ep_rel, "--strategy", "beam", "--beam-width", "2", "--json").stdout)
    decs = {r["card_id"]: r["keep_decision"] for r in res["results"]}
    assert decs == {"EXP-01": "beam_keep", "EXP-02": "beam_keep", "EXP-03": "discard"}

    _run_py(repo, "cns/epic.py", "render", "--epic", ep_rel)
    _run_py(repo, "cns/epic.py", "validate", "--epic", ep_rel)

    # Validation rejects non-improving keep_decision: keep without D-* override, and rejects >beam_width beam_keep
    _add_fm(repo, ep_rel, "EXP-03", [])
    p3 = repo / ep_rel / "_cns" / "work" / "EXP-03.md"
    p3.write_text(p3.read_text(encoding="utf-8").replace("keep_decision: discard", "keep_decision: beam_keep"), encoding="utf-8")
    v_over = _run_py(repo, "cns/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert v_over.returncode != 0
    assert "exceeding beam_width=2" in v_over.stdout

    # Anti-Goodhart warning triggers when eval_cmd script mentions llm_as_judge
    _run_py(repo, "cns/epic.py", "new", "EXP-04", "--epic", ep_rel, "--title", "Goodhart test", "--stage", "EXP")
    _add_fm(
        repo,
        ep_rel,
        "EXP-04",
        [
            "metric_name: llm_judge_score",
            "metric_direction: max",
            "strategy: greedy",
            "oracle_type: mechanical",
            'eval_cmd: "python3 eval_beam.py"',
            f"eval_script_sha256: {eval_sha}",
            "baseline_value: 0.5",
            "candidate_value: 0.4",
            "keep_decision: keep",
            "wave: 2",
        ],
    )
    v_bad = _run_py(repo, "cns/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert v_bad.returncode != 0
    assert "strictly improve" in v_bad.stdout
    assert "Goodhart" in v_bad.stdout


# ---------------------------------------------------------------------------
# 2. modules/releases/
# ---------------------------------------------------------------------------


def test_releases_gates_changelog_postmortem_and_core_release_intact(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    repo, ep_rel = _init_repo(tmp_path, "rel_repo", modules=("releases",), epic_id="EPIC_001_REL")

    # Tag v0.9.0 at initial commit, then add done feature, P0 bug, SEV1 incident, and REL-01.
    _git(repo, "tag", "v0.9.0")
    _run_py(repo, "cns/epic.py", "new", "S1-01", "--epic", ep_rel, "--title", "Add streaming parser", "--stage", "S1", "--status", "done")
    _run_py(repo, "cns/epic.py", "new", "BUG-01", "--epic", ep_rel, "--title", "Crash on null header", "--stage", "BUG", "--severity", "P0")
    _run_py(repo, "cns/epic.py", "new", "INC-01", "--epic", ep_rel, "--title", "Queue stall outage", "--stage", "INC")
    _add_fm(repo, ep_rel, "INC-01", ["incident_severity: SEV1"])

    _run_py(repo, "cns/epic.py", "new", "REL-01", "--epic", ep_rel, "--title", "Release v1.0.0", "--stage", "REL", "--depends-on", "S1-01")
    _add_fm(
        repo,
        ep_rel,
        "REL-01",
        [
            "release_tag: v1.0.0",
            "previous_tag: v0.9.0",
            "release_gates: [ci_green, security_scan]",
        ],
    )
    _set_status(repo, ep_rel, "REL-01", "done")
    _run_py(repo, "cns/epic.py", "render", "--epic", ep_rel)

    # Validate MUST block REL-01 done on open P0 bug, open SEV1 incident, and missing rollback_plan.
    v_blocked = _run_py(repo, "cns/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert v_blocked.returncode != 0
    out = v_blocked.stdout
    assert "missing rollback_plan" in out
    assert "open blocking bug: BUG-01" in out
    assert "open blocking incident: INC-01" in out

    # gate-check CLI returns exit 1 while blocked.
    gc_blocked = _run_py(repo, "cns/epic.py", "rel", "gate-check", "REL-01", "--epic", ep_rel, "--json", ok=False)
    assert gc_blocked.returncode == 1
    assert json.loads(gc_blocked.stdout)["ready"] is False

    # Closing INC-01 without root_cause_card or action_items fails validate.
    _set_status(repo, ep_rel, "INC-01", "done")
    v_inc = _run_py(repo, "cns/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert "must link root_cause_card or non-empty action_items" in v_inc.stdout

    # Fix BUG-01, link INC-01 root_cause_card + action_items, add rollback_plan to REL-01.
    _set_status(repo, ep_rel, "BUG-01", "done")
    _add_fm(repo, ep_rel, "INC-01", ["root_cause_card: BUG-01", 'action_items: ["Add regression test for null header"]'])
    _add_fm(repo, ep_rel, "REL-01", ['rollback_plan: "Revert tag v1.0.0 to v0.9.0"'])
    _run_py(repo, "cns/epic.py", "render", "--epic", ep_rel)
    _run_py(repo, "cns/epic.py", "validate", "--epic", ep_rel)

    gc_ok = _run_py(repo, "cns/epic.py", "rel", "gate-check", "REL-01", "--epic", ep_rel, "--json")
    assert json.loads(gc_ok.stdout)["ready"] is True

    # Auto-changelog draft and postmortem commands work.
    draft = json.loads(_run_py(repo, "cns/epic.py", "rel", "draft", "--tag", "v1.0.0", "--since", "v0.9.0", "--epic", ep_rel, "--json").stdout)
    assert "S1-01" in draft["markdown"] and "BUG-01" in draft["markdown"] and "INC-01" in draft["markdown"]
    pm = json.loads(_run_py(repo, "cns/epic.py", "rel", "postmortem", "INC-01", "--epic", ep_rel, "--json").stdout)
    assert "Add regression test for null header" in pm["markdown"]

    # Core `epic.py release <CARD_ID>` remains 100% intact!
    _run_py(repo, "cns/epic.py", "new", "S1-02", "--epic", ep_rel, "--title", "Claimable task", "--stage", "S1")
    _run_py(repo, "cns/epic.py", "claim", "S1-02", "--epic", ep_rel, "--agent", "worker-1")
    _run_py(repo, "cns/epic.py", "release", "S1-02", "--epic", ep_rel, "--agent", "worker-1", "--status", "done", "--note", "finished")


# ---------------------------------------------------------------------------
# 3. modules/ops/
# ---------------------------------------------------------------------------


def test_ops_due_touch_and_hard_pii_commit_guard(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    repo, ep_rel = _init_repo(tmp_path, "ops_repo", modules=("ops",), epic_id="EPIC_001_CRM")

    # 1. Tracked public CRM card with unredacted email fails validate AND pii-scan, even if pii_redacted: true.
    _run_py(
        repo,
        "cns/epic.py",
        "new",
        "CRM-01",
        "--epic",
        ep_rel,
        "--title",
        "Partner A",
        "--stage",
        "CRM",
        "--contact",
        "Alice <alice@realcompany.com>",
        "--pipeline-stage",
        "awaiting_reply",
        "--last-touch",
        "2026-11-01",
        "--next-due",
        "2026-11-08",
    )
    _add_fm(repo, ep_rel, "CRM-01", ["cadence_days: 7", "pii_redacted: true"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add tracked crm card with pii")
    _run_py(repo, "cns/epic.py", "render", "--epic", ep_rel)

    v_pii = _run_py(repo, "cns/epic.py", "validate", "--strict", "--epic", ep_rel, ok=False)
    assert v_pii.returncode != 0
    assert "unredacted PII/secret" in v_pii.stdout
    scan_fail = _run_py(repo, "cns/epic.py", "ops", "pii-scan", "--repo", str(repo), "--json", ok=False)
    assert scan_fail.returncode == 1
    assert json.loads(scan_fail.stdout)["violations"][0]["id"] == "CRM-01"

    # 2. Scrubbing PII on public CRM-01 + pii_redacted: true passes validate --strict!
    p1 = repo / ep_rel / "_cns" / "work" / "CRM-01.md"
    p1.write_text(p1.read_text(encoding="utf-8").replace("Alice <alice@realcompany.com>", "[REDACTED]"), encoding="utf-8")
    _run_py(repo, "cns/epic.py", "render", "--epic", ep_rel)
    _run_py(repo, "cns/epic.py", "validate", "--strict", "--epic", ep_rel)

    # 3. Gitignored private CRM stream CAN hold real contact email without failing validate --strict or pii-scan!
    (repo / ".gitignore").write_text("internal/founder-private/\n", encoding="utf-8")
    priv_ep = "internal/founder-private/EPIC_002_CRM"
    _run_py(repo, "cns/epic.py", "init", "--epic", priv_ep, "--id", "EPIC_002_CRM", "--title", "Private CRM")
    _run_py(
        repo,
        "cns/epic.py",
        "new",
        "CRM-02",
        "--epic",
        priv_ep,
        "--title",
        "Confidential Investor",
        "--stage",
        "CRM",
        "--contact",
        "Bob <bob@confidential-vc.com>",
        "--pipeline-stage",
        "negotiating",
        "--last-touch",
        "2026-11-20",
        "--next-due",
        "2026-11-27",
    )
    _add_fm(repo, priv_ep, "CRM-02", ["cadence_days: 14"])
    _run_py(repo, "cns/epic.py", "render", "--epic", priv_ep)
    _run_py(repo, "cns/epic.py", "validate", "--strict", "--epic", priv_ep)
    scan_ok = json.loads(_run_py(repo, "cns/epic.py", "ops", "pii-scan", "--repo", str(repo), "--json").stdout)
    assert scan_ok["ok"] is True
    assert scan_ok["skipped_gitignored"] == 1

    # 4. ops touch recomputes next_due = touch_date + cadence_days; ops_due callable returns due items.
    touched = json.loads(
        _run_py(
            repo,
            "cns/epic.py",
            "ops",
            "touch",
            "CRM-02",
            "--epic",
            priv_ep,
            "--date",
            "2026-12-01",
            "--note",
            "Sent term sheet",
            "--json",
        ).stdout
    )
    assert touched["last_touch"] == "2026-12-01"
    assert touched["next_due"] == "2026-12-15"

    hooks_list = dict(cns_config.module_hooks_by_name(repo_root=repo))
    due_res = hooks_list["ops"].ops_due(repo, days=7)
    due_ids = {it["id"] for it in due_res["items"]}
    assert "CRM-01" in due_ids
    due_cli = json.loads(_run_py(repo, "cns/epic.py", "ops", "due", "--days", "7", "--repo", str(repo), "--json").stdout)
    assert any(it["id"] == "CRM-01" for it in due_cli["items"])


# ---------------------------------------------------------------------------
# 4. Simultaneous 4-module composition + trusted packaging + AST invariants
# ---------------------------------------------------------------------------


def test_four_module_simultaneous_composition(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    mods = ("theory", "experiments", "releases", "ops")
    repo, ep_rel = _init_repo(tmp_path, "composed_repo", modules=mods, epic_id="EPIC_001_ALL")

    cfg_text = (repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8")
    for m in mods:
        assert m in cfg_text

    # Create cards from every module in the same epic and verify zero schema/stage/snapshot collisions.
    _run_py(repo, "cns/epic.py", "new", "IDE-H1", "--epic", ep_rel, "--title", "Hypothesis 1", "--stage", "IDE", "--status", "deferred")
    _run_py(repo, "cns/epic.py", "new", "EXP-01", "--epic", ep_rel, "--title", "Experiment 1", "--stage", "EXP")
    _add_fm(
        repo,
        ep_rel,
        "EXP-01",
        [
            "metric_name: score",
            "metric_direction: max",
            "strategy: greedy",
            "oracle_type: benchmark",
            "baseline_value: 0.4",
            "candidate_value: 0.7",
            "keep_decision: keep",
            "wave: 1",
            "supports: [IDE-H1]",
        ],
    )
    _run_py(repo, "cns/epic.py", "new", "INC-01", "--epic", ep_rel, "--title", "Minor incident", "--stage", "INC", "--status", "done")
    _add_fm(repo, ep_rel, "INC-01", ["incident_severity: SEV2", 'action_items: ["Document runbook"]'])
    _run_py(repo, "cns/epic.py", "new", "REL-01", "--epic", ep_rel, "--title", "Release v0.1.0", "--stage", "REL", "--depends-on", "INC-01")
    _add_fm(repo, ep_rel, "REL-01", ["release_tag: v0.1.0", 'rollback_plan: "Revert commit"'])
    _set_status(repo, ep_rel, "REL-01", "done")
    _run_py(repo, "cns/epic.py", "new", "CRM-01", "--epic", ep_rel, "--title", "Redacted partner", "--stage", "CRM")
    _add_fm(repo, ep_rel, "CRM-01", ["cadence_days: 7", "pii_redacted: true"])

    _run_py(repo, "cns/epic.py", "render", "--epic", ep_rel)
    _run_py(repo, "cns/epic.py", "validate", "--strict", "--epic", ep_rel)

    snap = streams.collect_repo_snapshot(repo, epic_mod=epic_mod)
    assert "reasoning" in snap
    assert set(snap["modules"].keys()) == {"theory", "experiments", "releases", "ops"}
    # Strictly JSON-serializable primitives
    dumped = json.dumps(snap["modules"])
    assert json.loads(dumped) == snap["modules"]


def test_install_global_trusted_modules_and_ast_invariants(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cns_config.clear_module_hook_cache()
    prefix = tmp_path / "global_eos"
    res = install_global_mod.install_global_eos(prefix)
    trusted = res["trusted_dir"]
    manifest = json.loads(res["manifest_path"].read_text(encoding="utf-8"))
    pinned = manifest["file_sha256"]

    # Every official module is installed at 0444 and pinned in OFFICIAL_MANIFEST.json
    for mod_name in ("theory", "experiments", "releases", "ops"):
        hooks_path = trusted / "modules" / mod_name / "hooks.py"
        assert hooks_path.is_file()
        assert stat.S_IMODE(hooks_path.stat().st_mode) == 0o444
        rel_key = f"modules/{mod_name}/hooks.py"
        assert pinned[rel_key] == hashlib.sha256(hooks_path.read_bytes()).hexdigest()

    # Trusted runtime loads official modules cleanly from trusted_dir under CNS_TRUSTED_RUNTIME=1
    spec = importlib.util.spec_from_file_location("trusted_eos_cfg", trusted / "cns_config.py")
    assert spec and spec.loader
    tcfg = importlib.util.module_from_spec(spec)
    sys.modules["trusted_eos_cfg"] = tcfg
    spec.loader.exec_module(tcfg)

    monkeypatch.setenv("CNS_TRUSTED_RUNTIME", "1")
    loaded = tcfg.module_hooks_by_name(config={"modules": ["theory", "experiments", "releases", "ops"]})
    assert [name for name, _m in loaded] == ["theory", "experiments", "releases", "ops"]

    # Tampering a trusted module file fails closed with SHA-256 mismatch
    tampered_hooks = trusted / "modules" / "ops" / "hooks.py"
    os.chmod(tampered_hooks, 0o644)
    tampered_hooks.write_text("TAMPERED = True\n", encoding="utf-8")
    tcfg.clear_module_hook_cache()
    with pytest.raises(tcfg.SwarmCNSConfigError, match="SHA-256 mismatch"):
        tcfg.module_hooks_by_name(config={"modules": ["ops"]})

    # Verify scripts/check_cns_invariants.py passes on modules/, framework/, and scripts/
    inv_errors: list[str] = []
    invariants_mod.check_zero_dep_imports(inv_errors)
    invariants_mod.check_dangerous_apis(inv_errors)
    invariants_mod.check_lock_ordering(inv_errors)
    assert inv_errors == [], inv_errors


# ---------------------------------------------------------------------------
# 5. Wave-2 Security & Hardening Regressions (P0-2, P2-14, P1-9, P1-10)
# ---------------------------------------------------------------------------


def _set_local_identity(repo: Path, *, uid: str, handle: str, role: str) -> None:
    ident_path = repo / ".eos-local" / "identity.json"
    ident_path.parent.mkdir(parents=True, exist_ok=True)
    ident_path.write_text(
        json.dumps({"uid": uid, "handle": handle, "role": role}, indent=2) + "\n",
        encoding="utf-8",
    )


def test_experiments_multi_user_zero_trust_eval_cmd_gates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cns_config.clear_module_hook_cache()
    monkeypatch.setattr(
        cns_trust,
        "detect_sandbox_environment",
        lambda: {"is_sandboxed": False, "platform": "darwin", "reasons": []},
    )

    repo, ep_rel = _init_repo(tmp_path, "exp_mu", modules=("experiments",), epic_id="EPIC_001_EMU")
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8")
        + "\nteam:\n  mode: multi_user\n  leader: alice\n  members:\n    - uid: u-alice\n      handle: alice\n      role: leader\n    - uid: u-bob\n      handle: bob\n      role: member\n",
        encoding="utf-8",
    )
    eval_script = repo / "eval_mu.py"
    eval_script.write_text(
        "from pathlib import Path\n"
        "Path('ran_eval.marker').write_text('RAN', encoding='utf-8')\n"
        "print('0.25')\n",
        encoding="utf-8",
    )
    eval_sha = hashlib.sha256(eval_script.read_bytes()).hexdigest()
    ep_obj = epic_mod.load_epic(repo / ep_rel)

    # 1. Leader running locally-authored card stays zero-friction on bare metal.
    _set_local_identity(repo, uid="u-alice", handle="alice", role="leader")
    epic_mod.new_card(
        ep_obj, "EXP-01", "Leader local exp", "EXP",
        scope="Test", created_by="alice",
        extra_meta={
            "metric_name": "val_loss",
            "metric_direction": "min",
            "oracle_type": "mechanical",
            "eval_cmd": "python3 eval_mu.py",
            "eval_script_sha256": eval_sha,
            "baseline_value": 0.5,
            "keep_decision": "pending",
            "wave": 1,
        },
    )
    hooks_mod = dict(cns_config.module_hooks_by_name(repo_root=repo))["experiments"]
    exp_mod = hooks_mod.experiments
    res_leader = exp_mod.evaluate_wave(ep_obj.root, wave=1)
    assert res_leader["results"][0]["keep_decision"] == "keep"
    assert (repo / "ran_eval.marker").is_file()
    (repo / "ran_eval.marker").unlink()

    # 2. Unsandboxed joined collaborator hits SandboxRequiredError before eval_cmd runs.
    _set_local_identity(repo, uid="u-bob", handle="bob", role="member")
    cns_trust.update_local_trust_policy(repo, joined_multi_user=True, require_sandbox=True)
    epic_mod.new_card(
        ep_obj, "EXP-02", "Peer exp", "EXP",
        scope="Peer run", created_by="alice",
        extra_meta={
            "metric_name": "val_loss",
            "metric_direction": "min",
            "oracle_type": "mechanical",
            "eval_cmd": "python3 eval_mu.py",
            "eval_script_sha256": eval_sha,
            "baseline_value": 0.5,
            "keep_decision": "pending",
            "wave": 2,
        },
    )
    with pytest.raises(cns_trust.SandboxRequiredError):
        exp_mod.evaluate_wave(ep_obj.root, wave=2)
    assert not (repo / "ran_eval.marker").exists()

    # 3. Inside sandbox, unapproved peer card hits ConsentRequiredError before eval_cmd runs.
    monkeypatch.setattr(
        cns_trust,
        "detect_sandbox_environment",
        lambda: {"is_sandboxed": True, "platform": "linux", "reasons": ["container"]},
    )
    with pytest.raises(cns_security.ConsentRequiredError):
        exp_mod.evaluate_wave(ep_obj.root, wave=2)
    assert not (repo / "ran_eval.marker").exists()

    # 4. Dangerous peer card (protected editable_paths or high-risk eval_cmd) hits DangerousCardError.
    epic_mod.new_card(
        ep_obj, "EXP-03", "Dangerous peer exp", "EXP",
        scope="Dangerous", created_by="alice",
        extra_meta={
            "metric_name": "val_loss",
            "metric_direction": "min",
            "oracle_type": "mechanical",
            "eval_cmd": "python3 eval_mu.py",
            "eval_script_sha256": eval_sha,
            "editable_paths": [".env"],
            "baseline_value": 0.5,
            "keep_decision": "pending",
            "wave": 3,
        },
    )
    with pytest.raises(cns_trust.DangerousCardError):
        exp_mod.evaluate_wave(ep_obj.root, wave=3)
    assert not (repo / "ran_eval.marker").exists()

    # 5. Approving safe peer card EXP-02 unlocks execution for sandboxed joiner.
    epic_mod.approve_card(ep_obj, "EXP-02")
    res_joiner = exp_mod.evaluate_wave(ep_obj.root, wave=2)
    assert res_joiner["results"][0]["keep_decision"] == "keep"
    assert (repo / "ran_eval.marker").is_file()


def test_experiments_oracle_lock_bypasses_and_unsafe_restore_and_p2_14(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    repo, ep_rel = _init_repo(tmp_path, "exp_lock", modules=("experiments",), epic_id="EPIC_001_ELK")
    eval_script = repo / "eval_ok.py"
    eval_script.write_text("print('0.2')\n", encoding="utf-8")
    eval_sha = hashlib.sha256(eval_script.read_bytes()).hexdigest()
    shared_file = repo / "shared.py"
    shared_file.write_text("VAL = 'baseline'\n", encoding="utf-8")
    loser_file = repo / "loser_only.py"
    loser_file.write_text("LOSER = 'baseline'\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add eval and targets")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    hooks_mod = dict(cns_config.module_hooks_by_name(repo_root=repo))["experiments"]
    exp_mod = hooks_mod.experiments
    ep_obj = epic_mod.load_epic(repo / ep_rel)

    # 1. Oracle lock bypasses blocked: -c, -m, env/PYTHONPATH overrides, and non-script cmds.
    for bad_cmd in (
        "python3 -c 'print(0.0)'",
        "python3 -m http.server",
        "env PYTHONPATH=. python3 eval_ok.py",
        "PYTHONPATH=. python3 eval_ok.py",
        "echo 0.0",
    ):
        _p, _s, err = exp_mod.verify_locked_oracle(
            {"oracle_type": "mechanical", "eval_cmd": bad_cmd},
            repo,
            ep_obj.root,
        )
        assert err is not None, f"Expected error for locked eval_cmd={bad_cmd!r}"
        _p2, _s2, err2 = exp_mod.verify_locked_oracle(
            {"eval_script_sha256": eval_sha, "eval_cmd": bad_cmd},
            repo,
            ep_obj.root,
        )
        assert err2 is not None, f"Expected error for sha-pinned eval_cmd={bad_cmd!r}"

    # 2. Protected checkout refuses git checkout when snapshot is absent, and rejects bad baseline_sha.
    for bad_ref in ("-f", "--force", "main", "HEAD~1", "not-hex"):
        with pytest.raises(epic_mod.CnsError, match="Invalid baseline_sha"):
            exp_mod.safe_discard_restore(repo, ["shared.py"], baseline_sha=bad_ref)
    with pytest.raises(epic_mod.CnsError, match="Refusing git checkout on protected checkout"):
        exp_mod.safe_discard_restore(repo, ["shared.py"], baseline_sha=base_sha)

    # 3. Winner overlap protection + claim key clearing + _format_exp_fm_value finite float check.
    _git(repo, "checkout", "-qb", "exp/winner-overlap")
    shared_file.write_text("VAL = 'winner'\n", encoding="utf-8")
    loser_file.write_text("LOSER = 'dirty'\n", encoding="utf-8")

    epic_mod.new_card(
        ep_obj, "EXP-01", "Winner", "EXP",
        scope="Win",
        extra_meta={
            "metric_name": "val_loss",
            "metric_direction": "min",
            "strategy": "greedy",
            "oracle_type": "mechanical",
            "editable_paths": ["shared.py"],
            "baseline_sha": base_sha,
            "baseline_value": 0.5,
            "candidate_value": 0.2,
            "keep_decision": "pending",
            "wave": 1,
        },
    )
    epic_mod.claim_card(ep_obj, "EXP-01", agent="worker-a", owner_pid=os.getpid())
    epic_mod.new_card(
        ep_obj, "EXP-02", "Loser overlapping winner", "EXP",
        scope="Lose",
        extra_meta={
            "metric_name": "val_loss",
            "metric_direction": "min",
            "strategy": "greedy",
            "oracle_type": "mechanical",
            "editable_paths": ["shared.py", "loser_only.py"],
            "baseline_sha": base_sha,
            "baseline_value": 0.5,
            "candidate_value": 0.9,
            "keep_decision": "pending",
            "wave": 1,
        },
    )
    res = exp_mod.evaluate_wave(ep_obj.root, wave=1, restore_discard=True)
    by_id = {r["card_id"]: r for r in res["results"]}
    assert by_id["EXP-01"]["keep_decision"] == "keep"
    assert by_id["EXP-02"]["keep_decision"] == "discard"
    # Winner's shared.py MUST NOT be clobbered by EXP-02's discard restore; loser_only.py IS restored!
    assert shared_file.read_text(encoding="utf-8") == "VAL = 'winner'\n"
    assert loser_file.read_text(encoding="utf-8") == "LOSER = 'baseline'\n"

    # Active claim keys cleared when transitioning EXP-01 to done.
    done_cards, _ = epic_mod.load_cards(ep_obj)
    c1 = done_cards["EXP-01"]
    assert c1.status == "done"
    for k in ("agent", "claimed_at", "owner_pid"):
        assert k not in c1.meta

    # _format_exp_fm_value enforces finite floats.
    with pytest.raises(epic_mod.CnsError):
        exp_mod._format_exp_fm_value(float("nan"))
    with pytest.raises(epic_mod.CnsError):
        exp_mod._format_exp_fm_value(float("inf"))

    # 4. Mixed metric_name / metric_direction in a wave fails loudly.
    epic_mod.new_card(
        ep_obj, "EXP-03", "Metric A", "EXP",
        scope="A",
        extra_meta={"metric_name": "loss", "metric_direction": "min", "wave": 2},
    )
    epic_mod.new_card(
        ep_obj, "EXP-04", "Metric B", "EXP",
        scope="B",
        extra_meta={"metric_name": "acc", "metric_direction": "max", "wave": 2},
    )
    with pytest.raises(epic_mod.CnsError, match="mixes metric_name"):
        exp_mod.evaluate_wave(ep_obj.root, wave=2)

    epic_mod.new_card(
        ep_obj, "EXP-05", "Same metric min", "EXP",
        scope="C",
        extra_meta={"metric_name": "loss", "metric_direction": "min", "wave": 3},
    )
    epic_mod.new_card(
        ep_obj, "EXP-06", "Same metric max", "EXP",
        scope="D",
        extra_meta={"metric_name": "loss", "metric_direction": "max", "wave": 3},
    )
    with pytest.raises(epic_mod.CnsError, match="mixes metric_direction"):
        exp_mod.evaluate_wave(ep_obj.root, wave=3)

    # 5. Beam-mode winner overlap also protects beam_keep editable_paths.
    beam_win = repo / "beam_win.py"
    beam_win.write_text("BEAM = 'winner'\n", encoding="utf-8")
    epic_mod.new_card(
        ep_obj, "EXP-07", "Beam winner", "EXP",
        scope="BeamKeep",
        extra_meta={
            "metric_name": "val_loss",
            "metric_direction": "min",
            "strategy": "beam",
            "beam_width": 1,
            "editable_paths": ["beam_win.py"],
            "baseline_sha": base_sha,
            "baseline_value": 0.5,
            "candidate_value": 0.4,
            "keep_decision": "pending",
            "wave": 4,
        },
    )
    epic_mod.new_card(
        ep_obj, "EXP-08", "Beam loser", "EXP",
        scope="BeamDiscard",
        extra_meta={
            "metric_name": "val_loss",
            "metric_direction": "min",
            "strategy": "beam",
            "beam_width": 1,
            "editable_paths": ["beam_win.py"],
            "baseline_sha": base_sha,
            "baseline_value": 0.5,
            "candidate_value": 0.9,
            "keep_decision": "pending",
            "wave": 4,
        },
    )
    res_b = exp_mod.evaluate_wave(ep_obj.root, wave=4, strategy="beam", beam_width=1, restore_discard=True)
    b_by_id = {r["card_id"]: r for r in res_b["results"]}
    assert b_by_id["EXP-07"]["keep_decision"] == "beam_keep"
    assert b_by_id["EXP-08"]["keep_decision"] == "discard"
    assert beam_win.read_text(encoding="utf-8") == "BEAM = 'winner'\n"


def test_releases_cross_epic_depends_on_and_git_ref_injection(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    repo, ep1_rel = _init_repo(tmp_path, "rel_xepic", modules=("releases",), epic_id="EPIC_001_REL")
    ep2_rel = "specs/EPIC_002_DEP"
    _run_py(repo, "cns/epic.py", "init", "--epic", ep2_rel, "--id", "EPIC_002_DEP", "--title", "Dep Epic")
    _run_py(repo, "cns/epic.py", "new", "S1-01", "--epic", ep2_rel, "--title", "Upstream dep", "--stage", "S1")
    _run_py(repo, "cns/epic.py", "new", "REL-01", "--epic", ep1_rel, "--title", "Cross-epic release", "--stage", "REL", "--depends-on", "EPIC_002_DEP/S1-01")
    _add_fm(repo, ep1_rel, "REL-01", ['rollback_plan: "Revert tag"'])

    hooks_mod = dict(cns_config.module_hooks_by_name(repo_root=repo))["releases"]
    rel_mod = hooks_mod.releases

    # Blocked while EPIC_002_DEP/S1-01 is todo
    ep1 = epic_mod.load_epic(repo / ep1_rel)
    cards1, _ = epic_mod.load_cards(ep1)
    gate_blocked = rel_mod.evaluate_release_gates(ep1, cards1, cards1["REL-01"])
    assert gate_blocked["ready"] is False
    assert any("EPIC_002_DEP/S1-01" in b and "status=todo" in b for b in gate_blocked["blockers"])

    # Ready once EPIC_002_DEP/S1-01 is done
    _set_status(repo, ep2_rel, "S1-01", "done")
    gate_ready = rel_mod.evaluate_release_gates(ep1, cards1, cards1["REL-01"])
    assert gate_ready["ready"] is True, gate_ready["blockers"]

    # Leading-dash since_ref rejected in git helpers
    for bad_ref in ("--output=/tmp/evil", "-n", "--all"):
        with pytest.raises(epic_mod.CnsError, match="Invalid git ref"):
            rel_mod._git_changed_files_since(repo, bad_ref)
        with pytest.raises(epic_mod.CnsError, match="Invalid git ref"):
            rel_mod._git_tag_date(repo, bad_ref)


def test_ops_modern_tokens_and_snapshot_masks_title_org_addresses(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    repo, ep_rel = _init_repo(tmp_path, "ops_p1_10", modules=("ops",), epic_id="EPIC_001_OPS")
    hooks_mod = dict(cns_config.module_hooks_by_name(repo_root=repo))["ops"]
    ops_mod = hooks_mod.ops

    tok_ant = "sk-ant-" + "A1b2C3d4E5f6G7h8I9j0"
    tok_proj = "sk-proj-" + "Z9y8X7w6V5u4T3s2R1q0"
    tok_pat = "github_pat_" + "1234567890abcdefghijkl"
    tok_ghu = "ghu_" + "AbCdEfGhIjKlMnOpQrStUv"
    tok_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"

    for tok in (tok_ant, tok_proj, tok_pat, tok_ghu, tok_jwt):
        findings = ops_mod.scan_text_for_pii(f"token: {tok}")
        assert any(f["kind"] == "secret_token" for f in findings), f"Missed token {tok}"
        assert "[REDACTED_TOKEN]" in ops_mod._mask_pii_text(f"token: {tok}")

    # Create CRM card with PII in title, org, contact, and account (due today).
    today_str = epic_mod.now_et().strftime("%Y-%m-%d")
    _run_py(
        repo,
        "cns/epic.py",
        "new",
        "CRM-01",
        "--epic",
        ep_rel,
        "--title",
        f"Call ceo@leak.example at 742 Evergreen Street {tok_ant}",
        "--stage",
        "CRM",
        "--contact",
        "555-234-5678",
        "--pipeline-stage",
        "active",
        "--last-touch",
        today_str,
        "--next-due",
        today_str,
    )
    _add_fm(
        repo,
        ep_rel,
        "CRM-01",
        [
            'org: "Acme 123-45-6789 org@acme.example"',
            f'account: "acct {tok_pat}"',
            "cadence_days: 7",
        ],
    )
    snap = ops_mod.site_snapshot(repo)
    assert len(snap["due_items"]) == 1
    row = snap["due_items"][0]
    assert "ceo@leak.example" not in row["title"]
    assert "742 Evergreen Street" not in row["title"]
    assert tok_ant not in row["title"]
    assert "123-45-6789" not in row["org"]
    assert "org@acme.example" not in row["org"]
    assert "555-234-5678" not in row["contact"]
    assert tok_pat not in row["account"]
    assert "[REDACTED_EMAIL]" in row["title"]
    assert "[REDACTED_ADDRESS]" in row["title"]
    assert "[REDACTED_TOKEN]" in row["title"]
    assert "[REDACTED_SSN]" in row["org"]
    assert "[REDACTED_EMAIL]" in row["org"]


def test_p1_02_multi_repo_module_hook_isolation(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    for stale_key in [k for k in list(sys.modules) if k in ("experiments", "lean_audit", "lean_dag") or k.startswith("cns_module_")]:
        sys.modules.pop(stale_key, None)

    repo_a = tmp_path / "repoA"
    repo_b = tmp_path / "repoB"
    for label, repo in (("repoA", repo_a), ("repoB", repo_b)):
        (repo / "eos" / "modules" / "experiments").mkdir(parents=True, exist_ok=True)
        (repo / "eos" / "cns_repo_config.yaml").write_text(
            f"repo_id: {label}\nmodules:\n  - experiments\n",
            encoding="utf-8",
        )
        (repo / "eos" / "modules" / "experiments" / "hooks.py").write_text(
            (ROOT / "modules" / "experiments" / "hooks.py").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (repo / "eos" / "modules" / "experiments" / "experiments.py").write_text(
            "from __future__ import annotations\n"
            "from typing import Any\n"
            "MODULE_NAME = 'experiments'\n"
            "EXTRA_STAGES = ('EX',)\n"
            "CARD_SCHEMA = {}\n"
            "def validate(epic: Any, cards: dict, rep: Any) -> None:\n"
            "    return None\n"
            "def register_cli(subparsers: Any, common_parent: Any) -> None:\n"
            "    return None\n"
            "def site_snapshot(repo_root: Any) -> dict[str, Any]:\n"
            f"    return {{'repo_marker': '{label}', 'repo_root': str(repo_root)}}\n",
            encoding="utf-8",
        )

    hooks_a = dict(cns_config.module_hooks_by_name(repo_root=repo_a))["experiments"]
    hooks_b = dict(cns_config.module_hooks_by_name(repo_root=repo_b))["experiments"]

    assert hooks_a is not hooks_b
    assert hooks_a.experiments is not hooks_b.experiments
    assert hooks_a.__package__ != hooks_b.__package__
    assert hooks_a.site_snapshot(repo_a)["repo_marker"] == "repoA"
    assert hooks_b.site_snapshot(repo_b)["repo_marker"] == "repoB"
    assert "experiments" not in sys.modules
