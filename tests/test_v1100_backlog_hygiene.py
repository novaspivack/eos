"""Comprehensive tests for S1-14: Pure-Stdlib $0 Offline Backlog Hygiene & PRIV-01 Overlap Fix."""

from __future__ import annotations

from datetime import date, timedelta
import inspect
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_backlog  # noqa: E402
import eos_config  # noqa: E402
import eos_doctor  # noqa: E402
import eos_hygiene  # noqa: E402
import epic as epic_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    epic_mod.clear_path_caches()
    return fake_home


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _make_repo(tmp_path: Path, name: str = "hyg_repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / ".gitignore").write_text(
        "\n".join(eos_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n",
        encoding="utf-8",
    )
    return repo


def _set_card_field(card_path: Path, key: str, value: str) -> None:
    txt = card_path.read_text(encoding="utf-8")
    lines = txt.splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith(f"{key}:"):
            lines[i] = f"{key}: {value}"
            card_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return
    raise AssertionError(f"{key}: not found in {card_path}")


def _set_epic_status(ep: epic_mod.Epic, new_status: str) -> None:
    epic_md = ep.eos / "EPIC.md"
    txt = epic_md.read_text(encoding="utf-8")
    epic_md.write_text(txt.replace("status: active", f"status: {new_status}", 1), encoding="utf-8")


def test_clean_repo_read_only_and_100_readiness(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "clean")
    ep_dir = repo / "specs" / "EPIC_001_CLN"
    epic_mod.init_epic(ep_dir, "EPIC_001_CLN", "Clean Epic", scope="Clean backlog test")
    ep = epic_mod.load_epic(ep_dir)

    c1 = epic_mod.new_card(
        ep,
        "S1-01",
        "Implement deterministic token parser",
        "S1",
        scope="Parse config tokens without external dependencies.",
        acceptance="Parser returns canonical token list on all valid inputs.",
        owns_paths=["src/parser.py"],
    )
    c2 = epic_mod.new_card(
        ep,
        "S1-02",
        "Build HTTP webhook signature verifier",
        "S1",
        scope="Validate HMAC-SHA256 headers for incoming payloads.",
        acceptance="Invalid HMAC signatures fail closed with 401 status.",
        owns_paths=["src/webhook.py"],
        depends_on=["S1-01"],
    )
    epic_mod.render_epic(ep)

    before_bytes = {p: p.read_bytes() for p in (c1, c2, ep.eos / "STATE.md")}
    report = eos_hygiene.audit_backlog_hygiene(repo, epic_mod=epic_mod)

    assert report["ok"] is True
    assert report["read_only"] is True
    assert report["summary"]["total_cards"] == 2
    assert report["summary"]["duplicates_count"] == 0
    assert report["summary"]["stale_count"] == 0
    assert report["summary"]["placeholder_count"] == 0
    assert report["summary"]["gherkin_failures_count"] == 0
    assert report["summary"]["broken_deps_count"] == 0
    assert report["summary"]["missing_owns_paths_count"] == 0
    assert report["summary"]["readiness_score"] == 100
    assert report["findings"] == []
    assert "private_findings" not in report
    for p, raw in before_bytes.items():
        assert p.read_bytes() == raw

    md = eos_hygiene.format_hygiene_markdown(report)
    assert "Readiness score:** 100 / 100" in md


def test_duplicate_clustering_stale_placeholder_gherkin_and_broken_dag(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "findings")
    ep1_dir = repo / "specs" / "EPIC_001_ALP"
    ep2_dir = repo / "specs" / "EPIC_002_BET"
    epic_mod.init_epic(ep1_dir, "EPIC_001_ALP", "Alpha", scope="Alpha epic")
    epic_mod.init_epic(ep2_dir, "EPIC_002_BET", "Beta", scope="Beta epic")
    ep1 = epic_mod.load_epic(ep1_dir)
    ep2 = epic_mod.load_epic(ep2_dir)

    today = date(2026, 12, 11)
    old_date = (today - timedelta(days=120)).isoformat()
    recent_date = (today - timedelta(days=5)).isoformat()

    # Duplicate pair across epics (high Jaccard overlap on title + scope)
    p_dup1 = epic_mod.new_card(
        ep1,
        "S1-01",
        "Add OAuth PKCE refresh token rotation",
        "S1",
        scope="Implement OAuth PKCE refresh token rotation endpoint and storage.",
        acceptance="Given a valid refresh token\nWhen rotated\nThen old token is revoked.",
        owns_paths=["src/auth.py"],
    )
    p_dup2 = epic_mod.new_card(
        ep2,
        "S1-01",
        "Implement OAuth PKCE refresh token rotation",
        "S1",
        scope="Add OAuth PKCE refresh token rotation storage and endpoint.",
        acceptance="Refresh tokens rotate cleanly.",
        owns_paths=["src/oauth.py"],
    )
    _set_card_field(p_dup1, "updated", f'"{old_date}"')
    _set_card_field(p_dup2, "updated", f'"{recent_date}"')

    # Placeholder scope + acceptance + broken self-dep + missing owns_paths
    p_bad = epic_mod.new_card(
        ep1,
        "S1-02",
        "Telemetry pipeline metrics",
        "S1",
        depends_on=["S1-02", "S1-99"],
    )
    _set_card_field(p_bad, "updated", f'"{recent_date}"')

    # Fenced Gherkin trap (Given/When/Then only inside ```gherkin``` block -> must FAIL!)
    p_gk_fail = epic_mod.new_card(
        ep1,
        "S1-03",
        "Billing invoice PDF exporter",
        "S1",
        scope="Generate billing invoice PDFs.",
        acceptance="```gherkin\nGiven an invoice\nWhen exported\nThen PDF renders\n```\nSee code block.",
        owns_paths=["src/billing.py"],
        tags=["gherkin-ac-required"],
    )
    _set_card_field(p_gk_fail, "updated", f'"{recent_date}"')

    # Blocked stale card with valid non-fenced Gherkin
    p_blocked = epic_mod.new_card(
        ep2,
        "S1-02",
        "Hardware HSM key rotation",
        "S1",
        status="blocked",
        scope="Rotate HSM signing keys cleanly.",
        acceptance="- **Given** an active HSM slot\n- **When** rotation triggers\n- **Then** new key becomes active",
        owns_paths=["src/hsm.py"],
    )
    _set_card_field(p_blocked, "updated", f'"{old_date}"')

    report = eos_hygiene.audit_backlog_hygiene(
        repo,
        stale_days=90,
        duplicate_threshold=0.55,
        check_gherkin=True,
        today=today,
        epic_mod=epic_mod,
    )
    s = report["summary"]
    assert s["total_cards"] == 5
    assert s["duplicates_count"] == 1
    assert s["stale_count"] == 2
    assert s["placeholder_count"] == 1
    assert s["gherkin_failures_count"] >= 2  # ep2/S1-01 (no GWT), ep1/S1-02 (placeholder), ep1/S1-03 (fenced)
    assert s["broken_deps_count"] == 2  # S1-02 self-ref + S1-99 missing
    assert s["missing_owns_paths_count"] == 1  # ep1/S1-02
    assert 0 <= s["readiness_score"] < 100

    cluster_uids = {c["uid"] for c in report["duplicate_clusters"][0]["cards"]}
    assert cluster_uids == {"EPIC_001_ALP/S1-01", "EPIC_002_BET/S1-01"}

    gk_fail_uids = {f["uid"] for f in report["findings"] if f["code"] == "gherkin_ac_invalid"}
    assert "EPIC_001_ALP/S1-03" in gk_fail_uids
    assert "EPIC_001_ALP/S1-01" not in gk_fail_uids
    assert "EPIC_002_BET/S1-02" not in gk_fail_uids

    # When check_gherkin=False, only cards with gherkin-ac-required tag (or ac_format: gherkin) run Gherkin check
    report_opt = eos_hygiene.audit_backlog_hygiene(
        repo,
        check_gherkin=False,
        today=today,
        epic_mod=epic_mod,
    )
    opt_gk_uids = {f["uid"] for f in report_opt["findings"] if f["code"] == "gherkin_ac_invalid"}
    assert opt_gk_uids == {"EPIC_001_ALP/S1-03"}

    # epic_filter scopes report cleanly
    filtered = eos_hygiene.audit_backlog_hygiene(
        repo,
        epic_filter="EPIC_001_ALP",
        check_gherkin=False,
        today=today,
        epic_mod=epic_mod,
    )
    assert filtered["summary"]["epics_scanned"] == 1
    assert filtered["summary"]["total_cards"] == 3


def test_hygiene_strict_priv06_disjoint_partitioning(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "priv_hyg")
    pub_dir = repo / "specs" / "EPIC_001_PUB"
    priv_dir = repo / ".eos-local" / "streams" / "EPIC_900_PRV"
    priv_spec_dir = repo / "specs" / "EPIC_901_SEC"

    epic_mod.init_epic(pub_dir, "EPIC_001_PUB", "Public Epic", scope="Public work")
    epic_mod.init_epic(priv_dir, "EPIC_900_PRV", "Private Local Stream", light=True)
    epic_mod.init_epic(priv_spec_dir, "EPIC_901_SEC", "Private Marked Epic", light=True)

    # Mark EPIC_901_SEC private in EPIC.md
    ep901_md = priv_spec_dir / "_eos" / "EPIC.md"
    ep901_md.write_text(
        ep901_md.read_text(encoding="utf-8").replace("status: active", "status: active\nvisibility: private", 1),
        encoding="utf-8",
    )

    pub_ep = epic_mod.load_epic(pub_dir)
    priv_ep = epic_mod.load_epic(priv_dir)
    priv_ep2 = epic_mod.load_epic(priv_spec_dir)

    # Identical title + scope across public vs private partitions MUST NEVER cluster together!
    epic_mod.new_card(
        pub_ep,
        "S1-01",
        "XylophoneProject Acquisition Integration Bridge",
        "S1",
        scope="Build XylophoneProject integration connector.",
        acceptance="Connector passes smoke tests.",
        owns_paths=["src/bridge.py"],
    )
    # Private-tagged / visibility:private card inside public epic (simulated legacy file)
    priv_in_pub_path = epic_mod.new_card(
        pub_ep,
        "S1-02",
        "SecretMergerTermSheet Review",
        "S1",
        scope="SecretMergerTermSheet confidential legal diligence.",
        acceptance="Legal diligence complete.",
    )
    priv_in_pub_path.write_text(
        priv_in_pub_path.read_text(encoding="utf-8").replace("status: todo", "status: todo\nvisibility: private", 1),
        encoding="utf-8",
    )
    # Identical title + scope in private stream .eos-local/streams/EPIC_900_PRV
    epic_mod.new_card(
        priv_ep,
        "S1-01",
        "XylophoneProject Acquisition Integration Bridge",
        "S1",
        scope="Build XylophoneProject integration connector.",
        acceptance="Connector passes smoke tests.",
    )
    # Private duplicate pair inside private partition
    epic_mod.new_card(
        priv_ep2,
        "S1-01",
        "PrivateChimeraVendor Renewal Contract",
        "S1",
        scope="Renew PrivateChimeraVendor annual enterprise agreement.",
        acceptance="Agreement signed.",
    )
    epic_mod.new_card(
        priv_ep,
        "S1-02",
        "PrivateChimeraVendor Renewal Contract",
        "S1",
        scope="Sign PrivateChimeraVendor annual enterprise renewal agreement.",
        acceptance="Signed copy archived.",
    )

    # 1. Default exclude_private=True: zero private IDs, titles, or tokens anywhere
    rep_default = eos_hygiene.audit_backlog_hygiene(repo, duplicate_threshold=0.45, epic_mod=epic_mod)
    blob_default = json.dumps(rep_default)
    assert rep_default["summary"]["total_cards"] == 1
    assert rep_default["summary"]["duplicates_count"] == 0
    assert "private_findings" not in rep_default
    for secret_tok in ("EPIC_900_PRV", "EPIC_901_SEC", "SecretMergerTermSheet", "PrivateChimeraVendor"):
        assert secret_tok not in blob_default

    # 2. include_private=True WITHOUT exclude_private=False must STILL stay public-only!
    rep_half = eos_hygiene.audit_backlog_hygiene(
        repo,
        duplicate_threshold=0.45,
        include_private=True,
        epic_mod=epic_mod,
    )
    assert "private_findings" not in rep_half
    assert "EPIC_900_PRV" not in json.dumps(rep_half)

    # 3. Both include_private=True AND exclude_private=False -> separate private_findings, zero cross-partition leak
    rep_both = eos_hygiene.audit_backlog_hygiene(
        repo,
        duplicate_threshold=0.45,
        exclude_private=False,
        include_private=True,
        epic_mod=epic_mod,
    )
    pub_blob = json.dumps(
        {
            "summary": rep_both["summary"],
            "per_epic": rep_both["per_epic"],
            "duplicate_clusters": rep_both["duplicate_clusters"],
            "findings": rep_both["findings"],
            "promotion_summary": rep_both["promotion_summary"],
        }
    )
    assert rep_both["summary"]["duplicates_count"] == 0
    for secret_tok in ("EPIC_900_PRV", "EPIC_901_SEC", "SecretMergerTermSheet", "PrivateChimeraVendor"):
        assert secret_tok not in pub_blob

    assert "private_findings" in rep_both
    assert rep_both["private_summary"]["duplicates_count"] == 1
    priv_cluster_uids = {c["uid"] for c in rep_both["private_duplicate_clusters"][0]["cards"]}
    assert priv_cluster_uids == {"EPIC_900_PRV/S1-02", "EPIC_901_SEC/S1-01"}
    # Public S1-01 must NEVER be clustered with private EPIC_900_PRV/S1-01
    assert "EPIC_001_PUB/S1-01" not in priv_cluster_uids


def test_eos_backlog_priv01_shipped_overlap_partitioning(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "priv01_overlap")
    pub_def_dir = repo / "specs" / "DEFERRED" / "EPIC_002_IDE"
    pub_done_dir = repo / "specs" / "EPIC_010_PUB"
    priv_done_dir = repo / "specs" / "EPIC_900_PRV"
    priv_def_dir = repo / "specs" / "DEFERRED" / "EPIC_901_PID"

    epic_mod.init_epic(pub_def_dir, "EPIC_002_IDE", "Public Ideas", scope="Deferred public ideas")
    epic_mod.init_epic(pub_done_dir, "EPIC_010_PUB", "Public Completed", scope="Public shipped work")
    epic_mod.init_epic(priv_done_dir, "EPIC_900_PRV", "Private Completed", scope="Private shipped work")
    epic_mod.init_epic(priv_def_dir, "EPIC_901_PID", "Private Ideas", scope="Private deferred ideas")

    # Mark EPIC_900_PRV and EPIC_901_PID as private epics via EPIC.md
    for p_dir in (priv_done_dir, priv_def_dir):
        ep_md = p_dir / "_eos" / "EPIC.md"
        ep_md.write_text(
            ep_md.read_text(encoding="utf-8").replace("status: active", "status: active\nvisibility: private", 1),
            encoding="utf-8",
        )

    pub_def_ep = epic_mod.load_epic(pub_def_dir)
    pub_done_ep = epic_mod.load_epic(pub_done_dir)
    priv_done_ep = epic_mod.load_epic(priv_done_dir)
    priv_def_ep = epic_mod.load_epic(priv_def_dir)

    # Public deferred card shares identical keywords/tags and is even cited in PRIVATE done card
    epic_mod.new_card(
        pub_def_ep,
        "IDE-01",
        "Quantum Ledger Telemetry Compaction",
        "IDE",
        status="deferred",
        tags=["quantum-ledger", "compaction"],
        scope="Compact ledger checkpoints.",
    )
    epic_mod.new_card(
        priv_done_ep,
        "S1-01",
        "Quantum Ledger Telemetry Compaction",
        "S1",
        status="done",
        tags=["quantum-ledger", "compaction"],
        scope="Shipped IDE-01 privately for confidential partner.",
    )
    # Private deferred card shares identical keywords/tags with PUBLIC done card -> must NEVER cross-match!
    epic_mod.new_card(
        priv_def_ep,
        "IDE-02",
        "Confidential Partner Billing Reconciler",
        "IDE",
        status="deferred",
        tags=["partner-billing", "reconciler"],
        scope="Reconcile private partner invoices.",
    )
    epic_mod.new_card(
        pub_done_ep,
        "S1-01",
        "Confidential Partner Billing Reconciler",
        "S1",
        status="done",
        tags=["partner-billing", "reconciler"],
        scope="Public billing reconciler.",
    )

    _set_epic_status(pub_done_ep, "complete")
    _set_epic_status(priv_done_ep, "complete")

    # Cross-partition matches MUST be zero!
    rec_rep = eos_backlog.audit_backlog_reconciliation(repo, strict=True, epic_mod=epic_mod)
    assert rec_rep["shipped_overlap"] == []
    doc12 = eos_backlog.doctor_backlog_findings(repo, epic_mod=epic_mod)
    assert doc12 == []

    # Same-partition public-vs-public overlap MUST still be detected!
    epic_mod.new_card(
        pub_done_ep,
        "S1-02",
        "Quantum Ledger Telemetry Compaction",
        "S1",
        status="done",
        tags=["quantum-ledger", "compaction"],
        scope="Public shipped compaction.",
    )
    rec_pub = eos_backlog.audit_backlog_reconciliation(repo, strict=True, epic_mod=epic_mod)
    assert len(rec_pub["shipped_overlap"]) == 1
    ov = rec_pub["shipped_overlap"][0]
    assert ov["uid"] == "EPIC_002_IDE/IDE-01"
    assert ov["matched_targets"] == ["EPIC_010_PUB/S1-02"]
    assert "EPIC_900_PRV" not in json.dumps(rec_pub["shipped_overlap"])

    # Preserve exact 6-bool Lean 4 gate signature
    sig = inspect.signature(eos_backlog.evaluate_backlog_promotion_gate)
    assert list(sig.parameters.keys()) == [
        "src_is_open",
        "has_moved_to",
        "dest_has_promoted_from",
        "dest_epic_complete",
        "links_match",
        "watchlist_stale",
    ]
