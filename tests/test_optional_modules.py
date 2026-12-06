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

import eos_config  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402
import install_global as install_global_mod  # noqa: E402
import check_eos_invariants as invariants_mod  # noqa: E402
import streams  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _run_py(repo: Path, *args: str, ok: bool = True, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ("PORTABLE_EOS_CONFIG", "EXAMPLE_EOS_CONFIG", "EOS_TRUSTED_RUNTIME")}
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
    _run_py(repo, "eos/epic.py", "init", "--epic", ep_rel, "--id", epic_id, "--title", f"Test {epic_id}")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    return repo, ep_rel


def _add_fm(repo: Path, ep_rel: str, cid: str, lines: list[str]) -> Path:
    p = repo / ep_rel / "_eos" / "work" / f"{cid}.md"
    text = p.read_text(encoding="utf-8")
    block = "\n".join(lines)
    p.write_text(text.replace("\ncreated:", f"\n{block}\ncreated:", 1), encoding="utf-8")
    return p


def _set_status(repo: Path, ep_rel: str, cid: str, status: str) -> None:
    p = repo / ep_rel / "_eos" / "work" / f"{cid}.md"
    p.write_text(p.read_text(encoding="utf-8").replace("status: todo", f"status: {status}", 1), encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. modules/experiments/
# ---------------------------------------------------------------------------


def test_experiments_greedy_ratchet_ledger_oracle_sha_and_safe_discard(tmp_path: Path) -> None:
    eos_config.clear_module_hook_cache()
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
    _run_py(repo, "eos/epic.py", "new", "EXP-01", "--epic", ep_rel, "--title", "Lower lr", "--stage", "EXP")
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
    _run_py(repo, "eos/epic.py", "new", "EXP-02", "--epic", ep_rel, "--title", "Bad step", "--stage", "EXP")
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

    res = _run_py(repo, "eos/epic.py", "exp", "evaluate", "--wave", "1", "--epic", ep_rel, "--strategy", "greedy", "--json")
    payload = json.loads(res.stdout)
    by_id = {r["card_id"]: r for r in payload["results"]}
    assert by_id["EXP-01"]["keep_decision"] == "keep"
    assert by_id["EXP-01"]["candidate_value"] == 0.35
    assert by_id["EXP-01"]["oracle_sha256"] == eval_sha
    assert by_id["EXP-02"]["keep_decision"] == "discard"
    assert by_id["EXP-02"]["candidate_value"] == 0.75

    # Append-only ledger recorded both runs (negative result preserved!).
    ledger = repo / ep_rel / "_eos" / "experiments" / "ledger.jsonl"
    assert ledger.is_file()
    lines = [json.loads(ln) for ln in ledger.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 2

    # Validate passes after render.
    _run_py(repo, "eos/epic.py", "render", "--epic", ep_rel)
    _run_py(repo, "eos/epic.py", "validate", "--epic", ep_rel)

    # Compare and leaderboard commands work.
    cmp_res = json.loads(_run_py(repo, "eos/epic.py", "exp", "compare", "EXP-01", "EXP-02", "--epic", ep_rel, "--json").stdout)
    assert cmp_res["winner"] == "EXP-01"
    lb_res = json.loads(_run_py(repo, "eos/epic.py", "exp", "leaderboard", "--epic", ep_rel, "--json").stdout)
    assert lb_res["entries"][0]["id"] == "EXP-01"

    # Tampering eval_oracle.py fails BOTH validate AND exp evaluate before running!
    eval_script.write_text("print('{\"val_loss\": 0.0001}')\n", encoding="utf-8")
    bad_val = _run_py(repo, "eos/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert bad_val.returncode != 0
    assert "eval_script_sha256 mismatch" in bad_val.stdout + bad_val.stderr
    bad_eval = _run_py(repo, "eos/epic.py", "exp", "evaluate", "--wave", "1", "--epic", ep_rel, ok=False)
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
    _run_py(repo, "eos/epic.py", "new", "EXP-03", "--epic", ep_rel, "--title", "Discarded dirty candidate", "--stage", "EXP")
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
    res_w2 = _run_py(
        repo,
        "eos/epic.py",
        "exp",
        "evaluate",
        "--wave",
        "2",
        "--epic",
        ep_rel,
        "--restore-discard",
        "--json",
    )
    p_w2 = json.loads(res_w2.stdout)
    assert p_w2["results"][0]["keep_decision"] == "discard"
    # Unrelated file and HEAD were NOT reset; target_ansatz.py was restored to baseline_sha!
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == base_sha
    assert unrelated.read_text(encoding="utf-8") == "user local edit preserved\n"
    assert target_file.read_text(encoding="utf-8") == "COEFF = 1.0\n"


def test_experiments_beam_mode_validation_constraints_and_goodhart_warning(tmp_path: Path) -> None:
    eos_config.clear_module_hook_cache()
    repo, ep_rel = _init_repo(tmp_path, "exp_beam", modules=("experiments",), epic_id="EPIC_002_EXP")
    eval_script = repo / "eval_beam.py"
    eval_script.write_text("# uses llm_as_judge fallback check\nprint('0.80')\n", encoding="utf-8")
    eval_sha = hashlib.sha256(eval_script.read_bytes()).hexdigest()

    # Wave 1 in beam mode (width=2) with 3 candidates, all worse than baseline 0.50 (rugged landscape).
    for idx, val in ((1, 0.55), (2, 0.62), (3, 0.95)):
        cid = f"EXP-0{idx}"
        _run_py(repo, "eos/epic.py", "new", cid, "--epic", ep_rel, "--title", f"Beam cand {idx}", "--stage", "EXP")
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
        p = repo / ep_rel / "_eos" / "work" / f"{cid}.md"
        p.write_text(p.read_text(encoding="utf-8").replace(f'eval_cmd: "python3 eval_beam.py"\n', ""), encoding="utf-8")

    # Remove eval_script_sha256 since eval_cmd was removed for pre-scored beam test, keep one card with eval_beam.py to test Goodhart warning
    for idx in (1, 2, 3):
        p = repo / ep_rel / "_eos" / "work" / f"EXP-0{idx}.md"
        p.write_text(p.read_text(encoding="utf-8").replace(f"eval_script_sha256: {eval_sha}\n", ""), encoding="utf-8")

    res = json.loads(_run_py(repo, "eos/epic.py", "exp", "evaluate", "--wave", "1", "--epic", ep_rel, "--strategy", "beam", "--beam-width", "2", "--json").stdout)
    decs = {r["card_id"]: r["keep_decision"] for r in res["results"]}
    assert decs == {"EXP-01": "beam_keep", "EXP-02": "beam_keep", "EXP-03": "discard"}

    _run_py(repo, "eos/epic.py", "render", "--epic", ep_rel)
    _run_py(repo, "eos/epic.py", "validate", "--epic", ep_rel)

    # Validation rejects non-improving keep_decision: keep without D-* override, and rejects >beam_width beam_keep
    _add_fm(repo, ep_rel, "EXP-03", [])
    p3 = repo / ep_rel / "_eos" / "work" / "EXP-03.md"
    p3.write_text(p3.read_text(encoding="utf-8").replace("keep_decision: discard", "keep_decision: beam_keep"), encoding="utf-8")
    v_over = _run_py(repo, "eos/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert v_over.returncode != 0
    assert "exceeding beam_width=2" in v_over.stdout

    # Anti-Goodhart warning triggers when eval_cmd script mentions llm_as_judge
    _run_py(repo, "eos/epic.py", "new", "EXP-04", "--epic", ep_rel, "--title", "Goodhart test", "--stage", "EXP")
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
    v_bad = _run_py(repo, "eos/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert v_bad.returncode != 0
    assert "strictly improve" in v_bad.stdout
    assert "Goodhart" in v_bad.stdout


# ---------------------------------------------------------------------------
# 2. modules/releases/
# ---------------------------------------------------------------------------


def test_releases_gates_changelog_postmortem_and_core_release_intact(tmp_path: Path) -> None:
    eos_config.clear_module_hook_cache()
    repo, ep_rel = _init_repo(tmp_path, "rel_repo", modules=("releases",), epic_id="EPIC_001_REL")

    # Tag v0.9.0 at initial commit, then add done feature, P0 bug, SEV1 incident, and REL-01.
    _git(repo, "tag", "v0.9.0")
    _run_py(repo, "eos/epic.py", "new", "S1-01", "--epic", ep_rel, "--title", "Add streaming parser", "--stage", "S1", "--status", "done")
    _run_py(repo, "eos/epic.py", "new", "BUG-01", "--epic", ep_rel, "--title", "Crash on null header", "--stage", "BUG", "--severity", "P0")
    _run_py(repo, "eos/epic.py", "new", "INC-01", "--epic", ep_rel, "--title", "Queue stall outage", "--stage", "INC")
    _add_fm(repo, ep_rel, "INC-01", ["incident_severity: SEV1"])

    _run_py(repo, "eos/epic.py", "new", "REL-01", "--epic", ep_rel, "--title", "Release v1.0.0", "--stage", "REL", "--depends-on", "S1-01")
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
    _run_py(repo, "eos/epic.py", "render", "--epic", ep_rel)

    # Validate MUST block REL-01 done on open P0 bug, open SEV1 incident, and missing rollback_plan.
    v_blocked = _run_py(repo, "eos/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert v_blocked.returncode != 0
    out = v_blocked.stdout
    assert "missing rollback_plan" in out
    assert "open blocking bug: BUG-01" in out
    assert "open blocking incident: INC-01" in out

    # gate-check CLI returns exit 1 while blocked.
    gc_blocked = _run_py(repo, "eos/epic.py", "rel", "gate-check", "REL-01", "--epic", ep_rel, "--json", ok=False)
    assert gc_blocked.returncode == 1
    assert json.loads(gc_blocked.stdout)["ready"] is False

    # Closing INC-01 without root_cause_card or action_items fails validate.
    _set_status(repo, ep_rel, "INC-01", "done")
    v_inc = _run_py(repo, "eos/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert "must link root_cause_card or non-empty action_items" in v_inc.stdout

    # Fix BUG-01, link INC-01 root_cause_card + action_items, add rollback_plan to REL-01.
    _set_status(repo, ep_rel, "BUG-01", "done")
    _add_fm(repo, ep_rel, "INC-01", ["root_cause_card: BUG-01", 'action_items: ["Add regression test for null header"]'])
    _add_fm(repo, ep_rel, "REL-01", ['rollback_plan: "Revert tag v1.0.0 to v0.9.0"'])
    _run_py(repo, "eos/epic.py", "render", "--epic", ep_rel)
    _run_py(repo, "eos/epic.py", "validate", "--epic", ep_rel)

    gc_ok = _run_py(repo, "eos/epic.py", "rel", "gate-check", "REL-01", "--epic", ep_rel, "--json")
    assert json.loads(gc_ok.stdout)["ready"] is True

    # Auto-changelog draft and postmortem commands work.
    draft = json.loads(_run_py(repo, "eos/epic.py", "rel", "draft", "--tag", "v1.0.0", "--since", "v0.9.0", "--epic", ep_rel, "--json").stdout)
    assert "S1-01" in draft["markdown"] and "BUG-01" in draft["markdown"] and "INC-01" in draft["markdown"]
    pm = json.loads(_run_py(repo, "eos/epic.py", "rel", "postmortem", "INC-01", "--epic", ep_rel, "--json").stdout)
    assert "Add regression test for null header" in pm["markdown"]

    # Core `epic.py release <CARD_ID>` remains 100% intact!
    _run_py(repo, "eos/epic.py", "new", "S1-02", "--epic", ep_rel, "--title", "Claimable task", "--stage", "S1")
    _run_py(repo, "eos/epic.py", "claim", "S1-02", "--epic", ep_rel, "--agent", "worker-1")
    _run_py(repo, "eos/epic.py", "release", "S1-02", "--epic", ep_rel, "--agent", "worker-1", "--status", "done", "--note", "finished")


# ---------------------------------------------------------------------------
# 3. modules/ops/
# ---------------------------------------------------------------------------


def test_ops_due_touch_and_hard_pii_commit_guard(tmp_path: Path) -> None:
    eos_config.clear_module_hook_cache()
    repo, ep_rel = _init_repo(tmp_path, "ops_repo", modules=("ops",), epic_id="EPIC_001_CRM")

    # 1. Tracked public CRM card with unredacted email fails validate AND pii-scan, even if pii_redacted: true.
    _run_py(
        repo,
        "eos/epic.py",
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
    _run_py(repo, "eos/epic.py", "render", "--epic", ep_rel)

    v_pii = _run_py(repo, "eos/epic.py", "validate", "--strict", "--epic", ep_rel, ok=False)
    assert v_pii.returncode != 0
    assert "unredacted PII/secret" in v_pii.stdout
    scan_fail = _run_py(repo, "eos/epic.py", "ops", "pii-scan", "--repo", str(repo), "--json", ok=False)
    assert scan_fail.returncode == 1
    assert json.loads(scan_fail.stdout)["violations"][0]["id"] == "CRM-01"

    # 2. Scrubbing PII on public CRM-01 + pii_redacted: true passes validate --strict!
    p1 = repo / ep_rel / "_eos" / "work" / "CRM-01.md"
    p1.write_text(p1.read_text(encoding="utf-8").replace("Alice <alice@realcompany.com>", "[REDACTED]"), encoding="utf-8")
    _run_py(repo, "eos/epic.py", "render", "--epic", ep_rel)
    _run_py(repo, "eos/epic.py", "validate", "--strict", "--epic", ep_rel)

    # 3. Gitignored private CRM stream CAN hold real contact email without failing validate --strict or pii-scan!
    (repo / ".gitignore").write_text("internal/founder-private/\n", encoding="utf-8")
    priv_ep = "internal/founder-private/EPIC_002_CRM"
    _run_py(repo, "eos/epic.py", "init", "--epic", priv_ep, "--id", "EPIC_002_CRM", "--title", "Private CRM")
    _run_py(
        repo,
        "eos/epic.py",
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
    _run_py(repo, "eos/epic.py", "render", "--epic", priv_ep)
    _run_py(repo, "eos/epic.py", "validate", "--strict", "--epic", priv_ep)
    scan_ok = json.loads(_run_py(repo, "eos/epic.py", "ops", "pii-scan", "--repo", str(repo), "--json").stdout)
    assert scan_ok["ok"] is True
    assert scan_ok["skipped_gitignored"] == 1

    # 4. ops touch recomputes next_due = touch_date + cadence_days; ops_due callable returns due items.
    touched = json.loads(
        _run_py(
            repo,
            "eos/epic.py",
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

    hooks_list = dict(eos_config.module_hooks_by_name(repo_root=repo))
    due_res = hooks_list["ops"].ops_due(repo, days=7)
    due_ids = {it["id"] for it in due_res["items"]}
    assert "CRM-01" in due_ids
    due_cli = json.loads(_run_py(repo, "eos/epic.py", "ops", "due", "--days", "7", "--repo", str(repo), "--json").stdout)
    assert any(it["id"] == "CRM-01" for it in due_cli["items"])


# ---------------------------------------------------------------------------
# 4. Simultaneous 4-module composition + trusted packaging + AST invariants
# ---------------------------------------------------------------------------


def test_four_module_simultaneous_composition(tmp_path: Path) -> None:
    eos_config.clear_module_hook_cache()
    mods = ("theory", "experiments", "releases", "ops")
    repo, ep_rel = _init_repo(tmp_path, "composed_repo", modules=mods, epic_id="EPIC_001_ALL")

    cfg_text = (repo / "eos" / "eos_repo_config.yaml").read_text(encoding="utf-8")
    for m in mods:
        assert m in cfg_text

    # Create cards from every module in the same epic and verify zero schema/stage/snapshot collisions.
    _run_py(repo, "eos/epic.py", "new", "IDE-H1", "--epic", ep_rel, "--title", "Hypothesis 1", "--stage", "IDE", "--status", "deferred")
    _run_py(repo, "eos/epic.py", "new", "EXP-01", "--epic", ep_rel, "--title", "Experiment 1", "--stage", "EXP")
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
    _run_py(repo, "eos/epic.py", "new", "INC-01", "--epic", ep_rel, "--title", "Minor incident", "--stage", "INC", "--status", "done")
    _add_fm(repo, ep_rel, "INC-01", ["incident_severity: SEV2", 'action_items: ["Document runbook"]'])
    _run_py(repo, "eos/epic.py", "new", "REL-01", "--epic", ep_rel, "--title", "Release v0.1.0", "--stage", "REL", "--depends-on", "INC-01")
    _add_fm(repo, ep_rel, "REL-01", ["release_tag: v0.1.0", 'rollback_plan: "Revert commit"'])
    _set_status(repo, ep_rel, "REL-01", "done")
    _run_py(repo, "eos/epic.py", "new", "CRM-01", "--epic", ep_rel, "--title", "Redacted partner", "--stage", "CRM")
    _add_fm(repo, ep_rel, "CRM-01", ["cadence_days: 7", "pii_redacted: true"])

    _run_py(repo, "eos/epic.py", "render", "--epic", ep_rel)
    _run_py(repo, "eos/epic.py", "validate", "--strict", "--epic", ep_rel)

    snap = streams.collect_repo_snapshot(repo, epic_mod=epic_mod)
    assert "reasoning" in snap
    assert set(snap["modules"].keys()) == {"theory", "experiments", "releases", "ops"}
    # Strictly JSON-serializable primitives
    dumped = json.dumps(snap["modules"])
    assert json.loads(dumped) == snap["modules"]


def test_install_global_trusted_modules_and_ast_invariants(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    eos_config.clear_module_hook_cache()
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

    # Trusted runtime loads official modules cleanly from trusted_dir under EOS_TRUSTED_RUNTIME=1
    spec = importlib.util.spec_from_file_location("trusted_eos_cfg", trusted / "eos_config.py")
    assert spec and spec.loader
    tcfg = importlib.util.module_from_spec(spec)
    sys.modules["trusted_eos_cfg"] = tcfg
    spec.loader.exec_module(tcfg)

    monkeypatch.setenv("EOS_TRUSTED_RUNTIME", "1")
    loaded = tcfg.module_hooks_by_name(config={"modules": ["theory", "experiments", "releases", "ops"]})
    assert [name for name, _m in loaded] == ["theory", "experiments", "releases", "ops"]

    # Tampering a trusted module file fails closed with SHA-256 mismatch
    tampered_hooks = trusted / "modules" / "ops" / "hooks.py"
    os.chmod(tampered_hooks, 0o644)
    tampered_hooks.write_text("TAMPERED = True\n", encoding="utf-8")
    tcfg.clear_module_hook_cache()
    with pytest.raises(tcfg.EosConfigError, match="SHA-256 mismatch"):
        tcfg.module_hooks_by_name(config={"modules": ["ops"]})

    # Verify scripts/check_eos_invariants.py passes on modules/, framework/, and scripts/
    inv_errors: list[str] = []
    invariants_mod.check_zero_dep_imports(inv_errors)
    invariants_mod.check_dangerous_apis(inv_errors)
    invariants_mod.check_lock_ordering(inv_errors)
    assert inv_errors == [], inv_errors
