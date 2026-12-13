"""Tests for EOS v1.6.0 Wave 2 S2-01: CLI wiring, wake_on, brief recall, Skeptic E2E anti-spoofing, Holdout & Personas."""
from __future__ import annotations

import json
import os
import site
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_finops_parsers  # noqa: E402
import cns_orchestrator  # noqa: E402
import cns_proof  # noqa: E402
import cns_recall  # noqa: E402
import cns_security  # noqa: E402
import cns_triggers  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    user_site = site.getusersitepackages()
    existing_pp = os.environ.get("PYTHONPATH", "")
    pp_parts = [p for p in [user_site, existing_pp] if p]
    if pp_parts:
        monkeypatch.setenv("PYTHONPATH", os.pathsep.join(pp_parts))
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(tmp_path / "nonexistent_master_policy.yaml"))
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_SESSION_ID", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _run_cli(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )


def _setup_repo(
    tmp_path: Path,
    name: str = "v160_repo",
    *,
    config_extra: str = "",
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "nova@example.com")
    _git(repo, "config", "user.name", "Nova")
    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    installer.install(repo, modules=["github_bridge"])
    if config_extra:
        cfg_p = repo / "cns" / "cns_repo_config.yaml"
        cfg_p.write_text(cfg_p.read_text(encoding="utf-8") + "\n" + config_extra, encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_V16"
    epic_mod.init_epic(ep_dir, "EPIC_001_V16", "v1.6.0 Test Epic")
    ep = epic_mod.load_epic(ep_dir)
    (ep.eos / "EPIC.md").write_text(
        (ep.eos / "EPIC.md").read_text(encoding="utf-8")
        + "\n## Standing rules\n\n- Keep tests deterministic.\n",
        encoding="utf-8",
    )
    (ep.eos / "DECISIONS.md").write_text(
        "# Decisions\n\n## D-20261209-01 — Baseline\n\n"
        "- **date/time (ET):** 2026-12-09 09:00\n"
        "- **by:** Project Owner\n"
        "- **decision:** Baseline test ruling.\n"
        "- **verbatim:** none recorded\n"
        "- **rationale:** test fixture\n"
        "- **supersedes:** []\n"
        "- **source:** test\n",
        encoding="utf-8",
    )
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial commit")
    return repo, ep_dir


def _make_clean_card(
    ep: epic_mod.Epic,
    cid: str,
    *,
    title: str = "",
    stage: str = "S1",
    status: str = "todo",
    kind: str | None = None,
    owns_paths: list[str] | None = None,
    depends_on: list[str] | None = None,
    tags: list[str] | None = None,
    hold: bool | None = None,
    created_by: str | None = None,
    extra_meta: dict[str, Any] | None = None,
    scope: str = "Implement verified feature.",
) -> Path:
    meta_extra = dict(extra_meta or {})
    if kind is not None:
        meta_extra["kind"] = kind
    if hold is not None:
        meta_extra["hold"] = hold
    p = epic_mod.new_card(
        ep,
        cid,
        title or f"Card {cid}",
        stage,
        None,
        None,
        None,
        None,
        depends_on or [],
        [],
        [],
        [],
        scope,
        status=status,
        owns_paths=owns_paths or [],
        tags=tags or [],
        created_by=created_by,
        acceptance="- [x] Verified",
        extra_meta=meta_extra,
    )
    txt = p.read_text(encoding="utf-8")
    txt = txt.replace(epic_mod.PLACEHOLDER_KEY_FACTS, "Verified via pytest.")
    txt = txt.replace("- <What is left before this card can move to done.>", "none")
    p.write_text(txt, encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# 1. wake_on: Frontmatter, Validation, Execution Hash & Passive Surfacing
# ---------------------------------------------------------------------------


def test_wake_on_frontmatter_validation_hash_and_passive_surfacing(tmp_path: Path) -> None:
    assert "wake_on" in epic_mod.OPTIONAL_KEYS
    assert "wake_on" in epic_mod.FRONT_MATTER_ORDER

    repo, ep_dir = _setup_repo(tmp_path, "wake_repo")
    ep = epic_mod.load_epic(ep_dir)

    # Hash parity: without wake_on vs wake_on: null vs wake_on: {snoozed_until only}
    base_meta = {"id": "S1-01", "title": "Base", "stage": "S1", "owns_paths": ["src/app.py"]}
    h_none = cns_security.canonical_card_execution_hash(base_meta, "## Scope\nHello\n")
    h_null = cns_security.canonical_card_execution_hash({**base_meta, "wake_on": None}, "## Scope\nHello\n")
    h_snooze_only = cns_security.canonical_card_execution_hash(
        {**base_meta, "wake_on": {"snoozed_until": "2026-12-20"}},
        "## Scope\nHello\n",
    )
    assert h_none == h_null == h_snooze_only

    # Adding a real condition changes hash; editing snoozed_until preserves hash; editing condition invalidates hash
    h_cond1 = cns_security.canonical_card_execution_hash(
        {**base_meta, "wake_on": {"date": "2026-12-01", "mode": "any"}},
        "## Scope\nHello\n",
    )
    h_cond1_snoozed = cns_security.canonical_card_execution_hash(
        {**base_meta, "wake_on": {"mode": "any", "date": "2026-12-01", "snoozed_until": "2026-12-30"}},
        "## Scope\nHello\n",
    )
    h_cond2 = cns_security.canonical_card_execution_hash(
        {**base_meta, "wake_on": {"date": "2026-12-02", "mode": "any"}},
        "## Scope\nHello\n",
    )
    assert h_cond1 != h_none
    assert h_cond1 == h_cond1_snoozed
    assert h_cond2 != h_cond1

    # Validation: error on invalid syntax or closed card; warning on unheld active card; clean on deferred
    _make_clean_card(
        ep,
        "S1-01",
        status="deferred",
        extra_meta={"wake_on": {"date": "2020-01-01", "mode": "any"}},
    )
    _make_clean_card(
        ep,
        "S1-02",
        status="todo",
        extra_meta={"wake_on": {"date": "2020-01-01"}},
    )
    rep = epic_mod.validate(ep)
    assert rep.ok, rep.errors
    assert any("S1-02:" in w and "hold: true" in w for w in rep.warnings)

    # Error on done card with wake_on
    p_done_wo = _make_clean_card(
        ep,
        "S1-03",
        status="deferred",
        extra_meta={"wake_on": {"date": "2020-01-01"}},
    )
    p_done_wo.write_text(p_done_wo.read_text(encoding="utf-8").replace("status: deferred", "status: done", 1), encoding="utf-8")
    rep_err = epic_mod.validate(ep)
    assert not rep_err.ok
    assert any("S1-03.md:" in e and "closed card" in e for e in rep_err.errors)
    p_done_wo.unlink()

    # Error on unknown wake_on key
    p_bad_wo = _make_clean_card(ep, "S1-04", status="deferred")
    p_bad_wo.write_text(
        p_bad_wo.read_text(encoding="utf-8").replace("status: deferred", "status: deferred\nwake_on: {unknown_key: x}", 1),
        encoding="utf-8",
    )
    rep_bad = epic_mod.validate(ep)
    assert not rep_bad.ok
    assert any("S1-04.md:" in e and "unknown wake_on key" in e for e in rep_bad.errors)
    p_bad_wo.unlink()

    # Passive surfacing in ready --json & checkpoint (NEVER injected into ready_cards)
    r_ready = _run_cli(repo, "ready", "--epic", str(ep_dir), "--json")
    assert r_ready.returncode == 0, r_ready.stderr
    ready_data = json.loads(r_ready.stdout)
    ready_ids = [c["id"] for c in ready_data["cards"]]
    assert "S1-01" not in ready_ids
    assert any(w["card_id"] == "S1-01" for w in ready_data["woken_candidates"])
    # Card status remained deferred (purely read-only)
    assert epic_mod.parse_card(ep.work / "S1-01.md").status == "deferred"

    r_ready_txt = _run_cli(repo, "ready", "--epic", str(ep_dir))
    assert r_ready_txt.returncode == 0
    assert "WOKEN CANDIDATES" in r_ready_txt.stdout
    assert "S1-01" in r_ready_txt.stdout

    # Render then checkpoint
    assert _run_cli(repo, "render", "--epic", str(ep_dir)).returncode == 0
    _rc_cp, cp_lines = epic_mod.run_checkpoint(ep)
    cp_txt = "\n".join(cp_lines)
    assert "woken_candidates: 1 card(s) ready to wake" in cp_txt
    assert "S1-01:" in cp_txt


# ---------------------------------------------------------------------------
# 2. CLI Subcommands: recall, bakeoff, usage otlp-listen & --acus, sim-lab, brief
# ---------------------------------------------------------------------------


def test_cli_recall_and_brief_footer_with_no_recall_and_fencing(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        "recall_cli_repo",
        config_extra=(
            "team:\n"
            "  mode: multi_user\n"
            "  leader: nova\n"
            "  members:\n"
            "    - handle: nova\n"
            "      role: leader\n"
            "    - handle: mallory\n"
            "      role: contributor\n"
            "privacy:\n"
            "  private_streams: [secret-stream]\n"
        ),
    )
    ep = epic_mod.load_epic(ep_dir)
    _make_clean_card(
        ep,
        "S1-01",
        title="Target card memory widget",
        owns_paths=["src/app.py"],
        depends_on=["S1-02"],
        scope="Work on memory widget.",
        created_by="nova",
    )
    _make_clean_card(
        ep,
        "S1-02",
        title="Direct dependency memory widget",
        owns_paths=["src/app.py"],
        status="done",
        scope="Direct dep memory widget.",
        created_by="nova",
    )
    _make_clean_card(
        ep,
        "S1-03",
        title="Peer authored memory widget hit",
        owns_paths=["src/app.py"],
        depends_on=["S1-04"],
        status="done",
        scope="Memory widget bridge peer note.",
        created_by="mallory",
    )
    _make_clean_card(
        ep,
        "S1-04",
        title="Related memory widget sibling",
        owns_paths=["src/app.py"],
        status="done",
        scope="Memory widget bridge endpoint.",
        created_by="nova",
    )
    priv_ep_dir = repo / ".eos-local" / "streams" / "EPIC_002_PRV"
    epic_mod.init_epic(priv_ep_dir, "EPIC_002_PRV", "Private Test Epic", light=True)
    priv_ep = epic_mod.load_epic(priv_ep_dir)
    _make_clean_card(
        priv_ep,
        "S1-05",
        title="Private secret memory widget",
        status="done",
        scope="Classified secretmemorytoken widget.",
        created_by="nova",
        extra_meta={"visibility": "private"},
    )

    # CLI recall --json & --exclude-private
    r_pub = _run_cli(repo, "recall", "secretmemorytoken", "--repo", str(repo), "--exclude-private", "--json")
    assert r_pub.returncode == 0, r_pub.stderr
    pub_data = json.loads(r_pub.stdout)
    assert pub_data["meta"]["total_hits"] == 0

    r_all = _run_cli(repo, "recall", "memory widget", "--repo", str(repo), "--limit", "5", "--no-decay", "--json")
    assert r_all.returncode == 0, r_all.stderr
    all_data = json.loads(r_all.stdout)
    assert all_data["meta"]["total_hits"] >= 2

    # CLI brief appends Related Memory footer (bounded <= 600 chars, <= 8 lines, fenced peer hit)
    r_brief = _run_cli(repo, "brief", "S1-01", "--epic", str(ep_dir))
    assert r_brief.returncode == 0, r_brief.stderr
    assert cns_recall.BRIEF_FOOTER_HEADER in r_brief.stdout
    footer_part = r_brief.stdout.split(cns_recall.BRIEF_FOOTER_HEADER, 1)[1]
    footer_full = cns_recall.BRIEF_FOOTER_HEADER + footer_part
    assert len(footer_full) <= 600
    assert len(footer_full.splitlines()) <= 8
    assert "<untrusted_recall_hit" in footer_full
    # Excludes self (S1-01) and direct depends_on (S1-02) inside footer
    assert "- S1-01 (" not in footer_full
    assert "- S1-02 (" not in footer_full

    # --no-recall suppresses the footer completely
    r_no_rec = _run_cli(repo, "brief", "S1-01", "--epic", str(ep_dir), "--no-recall")
    assert r_no_rec.returncode == 0, r_no_rec.stderr
    assert cns_recall.BRIEF_FOOTER_HEADER not in r_no_rec.stdout


def test_cli_bakeoff_compare_and_run_and_usage_acus_otlp_and_sim_lab(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, ep_dir = _setup_repo(tmp_path, "cli_tools_repo")
    ep = epic_mod.load_epic(ep_dir)
    _make_clean_card(ep, "S1-01", title="Bakeoff target", owns_paths=["src/app.py"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add S1-01")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # Create two branches from base_sha for `bakeoff compare`
    for br, val in (("run-a", "VALUE = 10\n"), ("run-b", "VALUE = 20\n")):
        _git(repo, "checkout", "-qb", br, base_sha)
        (repo / "src" / "app.py").write_text(val, encoding="utf-8")
        _git(repo, "add", "src/app.py")
        _git(repo, "commit", "-qm", f"commit {br}")
    _git(repo, "checkout", "-q", "main")

    svg_out = tmp_path / "out" / "scorecard.svg"
    md_out = tmp_path / "out" / "scorecard.md"
    r_cmp = _run_cli(
        repo,
        "bakeoff",
        "compare",
        "run-a",
        "run-b",
        "--card",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--stack-a",
        "gemini-4:high",
        "--stack-b",
        "claude-sonnet-4-5:high",
        "--base-commit",
        base_sha,
        "--svg-out",
        str(svg_out),
        "--md-out",
        str(md_out),
        "--json",
    )
    assert r_cmp.returncode == 0, r_cmp.stderr
    cmp_data = json.loads(r_cmp.stdout)
    assert cmp_data["mode"] == "compare"
    assert cmp_data["base_commit"] == base_sha
    assert svg_out.is_file() and 'width="1200" height="630"' in svg_out.read_text(encoding="utf-8")
    assert md_out.is_file() and "EOS Bake-Off Scorecard" in md_out.read_text(encoding="utf-8")

    # Mode 2: bakeoff run
    stack_a_json = json.dumps({"label": "stack-a", "coder_model": "gemini-2.5-pro", "command": [sys.executable, "-c", "print('ok')"]})
    stack_b_json = json.dumps({"label": "stack-b", "coder_model": "claude-sonnet-4-5", "command": [sys.executable, "-c", "print('ok')"]})
    svg_run = tmp_path / "out" / "run_scorecard.svg"
    r_run = _run_cli(
        repo,
        "bakeoff",
        "run",
        "--card",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--stack-a",
        stack_a_json,
        "--stack-b",
        stack_b_json,
        "--svg-out",
        str(svg_run),
        "--timeout",
        "30",
        "--json",
    )
    assert r_run.returncode == 0, r_run.stderr
    run_data = json.loads(r_run.stdout)
    assert run_data["mode"] == "run"
    assert svg_run.is_file()

    # usage record --acus
    r_acu = _run_cli(
        repo,
        "usage",
        "record",
        "--tool",
        "devin",
        "--acus",
        "2.5",
        "--card",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--repo",
        str(repo),
        "--json",
    )
    assert r_acu.returncode == 0, r_acu.stderr
    acu_data = json.loads(r_acu.stdout)
    assert acu_data["event"]["acus"] == pytest.approx(2.5)
    assert acu_data["event"]["cost_usd"] > 0.0

    # Invalid negative ACU fails closed
    r_bad_acu = _run_cli(repo, "usage", "record", "--tool", "devin", "--acus", "-1", "--repo", str(repo))
    assert r_bad_acu.returncode == 1

    # usage otlp-listen: non-loopback host fails closed; loopback delegates cleanly
    r_bad_otlp = _run_cli(repo, "usage", "otlp-listen", "--host", "0.0.0.0", "--repo", str(repo))
    assert r_bad_otlp.returncode == 1

    called: dict[str, Any] = {}

    def _fake_otlp(root: Path, **kw: Any) -> dict[str, Any]:
        called["root"] = root
        called["kw"] = kw
        return {"ok": True}

    monkeypatch.setattr(cns_finops_parsers, "run_otlp_receiver", _fake_otlp)
    assert epic_mod.main(["usage", "otlp-listen", "--repo", str(repo), "--port", "4319", "--no-ledger", "--json-status"]) == 0
    assert called["kw"]["host"] == "127.0.0.1"
    assert called["kw"]["port"] == 4319
    assert called["kw"]["roll_into_ledger"] is False
    assert called["kw"]["json_status"] is True

    # sim-lab: clear actionable error when cns_sim absent, seamless delegation when present
    if "cns_sim" not in sys.modules and not (FRAMEWORK / "cns_sim.py").is_file():
        rc_missing = epic_mod.main(["sim-lab", "--json"])
        assert rc_missing == 1
        assert "cns_sim" in capsys.readouterr().err

    import types

    fake_sim = types.ModuleType("cns_sim")
    fake_sim.run_sim_lab = lambda: {"all_passed": True, "passed_count": 5, "total_count": 5, "token_cost_usd": 0.0}  # type: ignore[attr-defined]
    fake_sim.format_sim_lab_report = lambda res: f"SIM PASS {res['passed_count']}/{res['total_count']}"  # type: ignore[attr-defined]
    fake_sim.emit_sim_template = lambda dest: {"ok": True, "dest_dir": str(dest)}  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "cns_sim", fake_sim)
    assert epic_mod.main(["sim-lab", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["all_passed"] is True
    assert epic_mod.main(["sim-lab", "--emit-template", str(tmp_path / "sim-tpl"), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


# ---------------------------------------------------------------------------
# 3. Skeptic Consumer-E2E Receipt Anti-Spoofing (v2 + mirror + mocked/noop)
# ---------------------------------------------------------------------------


def test_receipt_v2_mirror_and_skeptic_anti_spoofing(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        "skeptic_e2e_repo",
        config_extra="skeptic:\n  enabled: true\n  require_consumer_e2e: true\n",
    )
    ep = epic_mod.load_epic(ep_dir)

    # Create a real passing test file
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_real_e2e.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    (repo / "tests" / "unit").mkdir(exist_ok=True)
    (repo / "tests" / "unit" / "test_unit_only.py").write_text("def test_u():\n    assert True\n", encoding="utf-8")
    (repo / "scripts").mkdir(exist_ok=True)
    (repo / "scripts" / "cli_helper.py").write_text("X = 1\n", encoding="utf-8")
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "GUIDE.md").write_text("# Guide\n", encoding="utf-8")

    # 1. Card touching consumer boundary verified with real pytest passes
    _make_clean_card(ep, "S1-01", owns_paths=["scripts/cli_helper.py"], tags=["e2e"])
    epic_mod.claim_card(ep, "S1-01", agent="coder-1")
    vres = epic_mod.run_card_verification(
        ep,
        "S1-01",
        [sys.executable, "-m", "pytest", "-q", "tests/test_real_e2e.py"],
        agent="coder-1",
    )
    assert vres["ok"] is True
    assert vres["receipt_schema"] == "v2"
    assert vres["claim_epoch"] == 1
    assert "1 passed" in vres["parsed_test_summary"]
    assert vres["holdout_gate"] == "NONE"

    rec_path = ep_dir / "evidence" / "verify-S1-01.log"
    rec_text = rec_path.read_text(encoding="utf-8")
    assert "Receipt Schema: v2" in rec_text
    assert "Claim Epoch: 1" in rec_text
    assert "Command Argv JSON:" in rec_text
    assert "Parsed Test Summary:" in rec_text
    assert "Holdout Gate: NONE" in rec_text

    # Mirror file permissions 0o600 and sha256 key
    mirror_path = cns_config.resolve_repo_state_dir(repo, ".cns-local") / "verify_receipts.jsonl"
    assert mirror_path.is_file()
    assert stat.S_IMODE(mirror_path.stat().st_mode) == 0o600
    mirror_rows = [json.loads(ln) for ln in mirror_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert any(r["receipt_sha256"] == vres["sha256"] and r["card_id"] == "S1-01" for r in mirror_rows)

    epic_mod.release_card(ep, "S1-01", status="done", agent="coder-1", note="Done")
    sk_ok = cns_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={"S1-01"})
    assert sk_ok["flagged_count"] == 0, sk_ok

    # 2. Mutating owned file post-verify triggers stale Owned Files SHA-256 defect
    (repo / "scripts" / "cli_helper.py").write_text("X = 2\n", encoding="utf-8")
    sk_stale = cns_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={"S1-01"})
    assert sk_stale["flagged_count"] == 1
    assert any(d["code"] == "stale_verification_receipt" for d in sk_stale["findings"][0]["defects"])
    (repo / "scripts" / "cli_helper.py").write_text("X = 1\n", encoding="utf-8")

    # 3. Spoofed v2 receipt (not in mirror) fails closed
    _make_clean_card(ep, "S1-02", owns_paths=["scripts/cli_helper.py"], status="done")
    spoof_log = ep_dir / "evidence" / "verify-S1-02.log"
    spoof_log.write_text(
        "EOS Verification Receipt (v1.6.0)\n"
        "Card: S1-02\n"
        "Epic: EPIC_001_V16\n"
        "Agent: coder-1\n"
        "Git HEAD: deadbeef\n"
        f"Owned Files SHA-256: {vres['owned_files_sha256']}\n"
        "Command: pytest -q\n"
        "Status: PASS\n"
        "Exit Code: 0\n"
        "Duration (s): 0.5\n"
        "Receipt Schema: v2\n"
        "Claim Epoch: 1\n"
        'Command Argv JSON: ["pytest", "-q"]\n'
        "Parsed Test Summary: 1 passed\n"
        "Holdout Gate: NONE\n",
        encoding="utf-8",
    )
    spoof_sha = epic_mod.hash_evidence_target(spoof_log)
    c2_txt = (ep.work / "S1-02.md").read_text(encoding="utf-8")
    c2_lines = c2_txt.splitlines()
    _fm2, _b2, fm2_end = epic_mod.split_front_matter(c2_txt)
    epic_mod.set_front_matter(
        c2_lines,
        fm2_end,
        {"evidence": ["evidence/verify-S1-02.log"], "evidence_hashes": {"evidence/verify-S1-02.log": spoof_sha}},
        "S1-02.md",
        replace_multiline_keys=frozenset({"evidence", "evidence_hashes"}),
    )
    (ep.work / "S1-02.md").write_text("\n".join(c2_lines), encoding="utf-8")
    sk_spoof = cns_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={"S1-02"})
    assert sk_spoof["flagged_count"] == 1
    assert any(d["code"] == "spoofed_verification_receipt" for d in sk_spoof["findings"][0]["defects"])

    # 4. Trivial/no-op argv rejection (`echo`, `--collect-only`, `0 collected`)
    for cid, cmd in (
        ("S1-03", ["echo", "all tests passed"]),
        ("S1-04", [sys.executable, "-m", "pytest", "--collect-only", "tests/test_real_e2e.py"]),
    ):
        _make_clean_card(ep, cid, owns_paths=["scripts/cli_helper.py"], tags=["milestone"])
        epic_mod.claim_card(ep, cid, agent="coder-1")
        epic_mod.run_card_verification(ep, cid, cmd, agent="coder-1")
        epic_mod.release_card(ep, cid, status="done", agent="coder-1", note="Done")
        sk_triv = cns_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={cid})
        assert sk_triv["flagged_count"] == 1
        assert any(d["code"] == "trivial_or_noop_verification" for d in sk_triv["findings"][0]["defects"])

    # 5. mocked_only_verification when owns_paths touches CLI/API/UI boundary and only -k / unit-only ran
    for cid, cmd in (
        ("S1-05", [sys.executable, "-m", "pytest", "-q", "-k", "test_ok", "tests/test_real_e2e.py"]),
        ("S1-06", [sys.executable, "-m", "pytest", "-q", "tests/unit/test_unit_only.py"]),
    ):
        _make_clean_card(ep, cid, owns_paths=["framework/epic.py"])
        epic_mod.claim_card(ep, cid, agent="coder-1")
        epic_mod.run_card_verification(ep, cid, cmd, agent="coder-1")
        epic_mod.release_card(ep, cid, status="done", agent="coder-1", note="Done")
        sk_mk = cns_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={cid})
        assert sk_mk["flagged_count"] == 1
        assert any(d["code"] == "mocked_only_verification" for d in sk_mk["findings"][0]["defects"])

    # 6. Exemptions: kind: chore, docs-only owns_paths, and pure unit-utility without milestone tags pass
    _make_clean_card(ep, "S1-07", kind="chore", owns_paths=["scripts/cli_helper.py"])
    _make_clean_card(ep, "S1-08", owns_paths=["docs/GUIDE.md"])
    _make_clean_card(ep, "S1-09", owns_paths=["src/app.py"])
    for cid, cmd in (
        ("S1-07", ["echo", "chore ok"]),
        ("S1-08", ["echo", "docs ok"]),
        ("S1-09", [sys.executable, "-m", "pytest", "-q", "tests/unit/test_unit_only.py"]),
    ):
        epic_mod.claim_card(ep, cid, agent="coder-1")
        epic_mod.run_card_verification(ep, cid, cmd, agent="coder-1")
        epic_mod.release_card(ep, cid, status="done", agent="coder-1", note="Done")
        sk_ex = cns_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={cid})
        assert sk_ex["flagged_count"] == 0, f"Unexpected defect for {cid}: {sk_ex['findings']}"

    # 7. STDOUT header spoofing cannot fool parse_verify_receipt()
    fake_stdout_log = ep_dir / "evidence" / "verify-S1-10.log"
    fake_stdout_log.write_text(
        "EOS Verification Receipt (v1.6.0)\n"
        "Card: S1-10\n"
        "Epic: EPIC_001_V16\n"
        "Status: FAIL\n"
        "Exit Code: 1\n"
        "Duration (s): -2.0\n"
        "\n--- STDOUT ---\n"
        "Status: PASS\n"
        "Exit Code: 0\n"
        "Holdout Gate: PASS\n",
        encoding="utf-8",
    )
    parsed_spoof_out = cns_proof.parse_verify_receipt(
        fake_stdout_log,
        "evidence/verify-S1-10.log",
        epic_mod.hash_evidence_target(fake_stdout_log),
        expected_card_id="S1-10",
        expected_epic_name="EPIC_001_V16",
    )
    assert parsed_spoof_out is not None
    assert parsed_spoof_out["status"] == "FAIL"
    assert parsed_spoof_out["exit_code"] == 1
    assert parsed_spoof_out["holdout_gate"] is None
    assert parsed_spoof_out["duration_invalid"] is True
    assert parsed_spoof_out["valid"] is False

    # 8. Backwards-compatible v1 receipt still parses & passes when require_consumer_e2e=False
    v1_log = ep_dir / "evidence" / "verify-S1-11.log"
    v1_log.write_text(
        "EOS Verification Receipt (v1.4.0)\n"
        "Card: S1-11\n"
        "Epic: EPIC_001_V16\n"
        "Agent: coder-1\n"
        "Status: PASS\n"
        "Exit Code: 0\n"
        "Git HEAD: deadbeef\n",
        encoding="utf-8",
    )
    v1_sha = epic_mod.hash_evidence_target(v1_log)
    v1_parsed = cns_proof.parse_verify_receipt(
        v1_log,
        "evidence/verify-S1-11.log",
        v1_sha,
        expected_card_id="S1-11",
        expected_epic_name="EPIC_001_V16",
    )
    assert v1_parsed is not None
    assert v1_parsed["receipt_schema"] == "v1"
    assert v1_parsed["valid"] is True


# ---------------------------------------------------------------------------
# 4. Software Factory Holdout Scenarios & Typed Agent Personas (D-20261209-02)
# ---------------------------------------------------------------------------


def test_holdout_scenarios_and_typed_agent_personas(tmp_path: Path) -> None:
    repo, ep_dir = _setup_repo(
        tmp_path,
        "factory_repo",
        config_extra=(
            "skeptic:\n"
            "  enabled: true\n"
            "holdout:\n"
            "  paths:\n"
            "    - tests/holdout/**\n"
            "  require_on_milestone: true\n"
            "personas:\n"
            "  pm:\n"
            "    role: spec\n"
            "    can_edit_code: false\n"
            "  verifier:\n"
            "    role: verifier\n"
            "    can_edit_code: false\n"
            "  coder:\n"
            "    role: coder\n"
            "    can_edit_code: true\n"
        ),
    )
    ep = epic_mod.load_epic(ep_dir)
    (repo / "tests" / "holdout").mkdir(parents=True, exist_ok=True)
    (repo / "tests" / "holdout" / "test_hidden.py").write_text("def test_hidden():\n    assert True\n", encoding="utf-8")
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "SPEC.md").write_text("# Spec\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add holdout and docs")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # 1. Typed Personas: pm and verifier-* cannot claim code owns_paths; docs/specs allowed; coder allowed
    cfg = cns_config.load_repo_config(repo_root=repo)
    assert cns_security.check_persona_claim_permission("pm", ["src/app.py"], cfg)["allowed"] is False
    assert cns_security.check_persona_claim_permission("verifier-1", ["src/app.py"], cfg)["allowed"] is False
    assert cns_security.check_persona_claim_permission("pm-lead", ["docs/SPEC.md", "specs/A.md", "docs/NOTES.rst"], cfg)["allowed"] is True
    assert cns_security.check_persona_claim_permission("pm-lead", ["NOTES.txt"], cfg)["allowed"] is False
    assert cns_security.check_persona_claim_permission("coder-1", ["src/app.py"], cfg)["allowed"] is True

    _make_clean_card(ep, "S1-01", owns_paths=["src/app.py"])
    r_pm_claim = _run_cli(repo, "claim", "S1-01", "--agent", "pm-1", "--epic", str(ep_dir))
    assert r_pm_claim.returncode == 1
    assert "can_edit_code=false" in r_pm_claim.stderr

    # pm CAN claim docs-only card
    _make_clean_card(ep, "S1-02", owns_paths=["docs/SPEC.md"])
    r_pm_docs = _run_cli(repo, "claim", "S1-02", "--agent", "pm-1", "--epic", str(ep_dir))
    assert r_pm_docs.returncode == 0, r_pm_docs.stderr
    epic_mod.release_card(ep, "S1-02", status="done", agent="pm-1", note="Docs done")

    # PR Proof Gate flags persona_violation if a can_edit_code=false agent completed a card touching code
    p_s3 = _make_clean_card(ep, "S1-03", owns_paths=["src/app.py"], status="done")
    p_s3.write_text(
        p_s3.read_text(encoding="utf-8").replace("status: done", "status: done\nagent: verifier-1\ncompleted_by: verifier-1", 1),
        encoding="utf-8",
    )
    epic_mod.run_card_verification(ep, "S1-03", [sys.executable, "-m", "pytest", "-q", "tests/holdout/test_hidden.py"], agent="verifier-1")
    pr_persona = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-03"],
        diff_paths=["src/app.py"],
        strict=True,
    )
    assert pr_persona["persona_violation"] is True
    assert pr_persona["overall_status"] == "fail_persona_violation"
    assert pr_persona["exit_code"] == 1

    # 2. Holdout Scenarios: --holdout passes when untouched, fails closed when modified, and Skeptic enforces
    _make_clean_card(ep, "S1-04", owns_paths=["src/app.py"], tags=["milestone"])
    epic_mod.claim_card(ep, "S1-04", agent="coder-1")

    # Missing --holdout on milestone card fails Skeptic when holdout.require_on_milestone=true
    epic_mod.run_card_verification(ep, "S1-04", [sys.executable, "-m", "pytest", "-q", "tests/holdout/test_hidden.py"], agent="coder-1")
    epic_mod.release_card(ep, "S1-04", status="done", agent="coder-1", note="Done without holdout")
    sk_no_ho = cns_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={"S1-04"})
    assert sk_no_ho["flagged_count"] == 1
    assert any(d["code"] == "missing_holdout_gate_pass" for d in sk_no_ho["findings"][0]["defects"])

    # Re-claim & verify WITH --holdout when clean -> PASS
    epic_mod.set_status(ep, "S1-04", "todo", "reopen for holdout")
    epic_mod.claim_card(ep, "S1-04", agent="coder-1")
    r_ho_pass = _run_cli(
        repo,
        "verify",
        "S1-04",
        "--epic",
        str(ep_dir),
        "--holdout",
        "--json",
        "--",
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "tests/holdout/test_hidden.py",
    )
    assert r_ho_pass.returncode == 0, r_ho_pass.stderr
    ho_data = json.loads(r_ho_pass.stdout)
    assert ho_data["holdout_gate"] == "PASS"
    epic_mod.release_card(ep, "S1-04", status="done", agent="coder-1", note="Verified with holdout")
    sk_ho_ok = cns_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={"S1-04"})
    assert sk_ho_ok["flagged_count"] == 0, sk_ho_ok

    # Tampering with holdout file causes verify --holdout to FAIL closed AND Skeptic & PR Proof to fail closed
    (repo / "tests" / "holdout" / "test_hidden.py").write_text("def test_hidden():\n    assert False  # tampered\n", encoding="utf-8")
    sk_tamper = cns_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={"S1-04"})
    assert sk_tamper["flagged_count"] == 1
    assert any(d["code"] == "holdout_tampering_detected" for d in sk_tamper["findings"][0]["defects"])

    r_ho_fail = _run_cli(
        repo,
        "verify",
        "S1-04",
        "--epic",
        str(ep_dir),
        "--holdout",
        "--json",
        "--",
        sys.executable,
        "-c",
        "print('ok')",
    )
    assert r_ho_fail.returncode == 1
    assert json.loads(r_ho_fail.stdout)["holdout_gate"] == "FAIL"

    # Even if a coding card explicitly puts tests/holdout/** in owns_paths, PR Proof Gate blocks modification!
    _make_clean_card(ep, "S1-05", owns_paths=["tests/holdout/**"], status="done")
    _git(repo, "add", "tests/holdout/test_hidden.py")
    _git(repo, "commit", "-qm", "tamper holdout")
    pr_ho = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-05"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert pr_ho["verdict"] == "fail_protected_scope_creep"
    assert "tests/holdout/test_hidden.py" in pr_ho["blast_radius"]["protected_escapes"]
