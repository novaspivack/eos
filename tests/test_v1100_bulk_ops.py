"""Comprehensive tests for S1-15: Safe Dry-Run-By-Default Bulk Card Operations Engine."""

from __future__ import annotations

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
import eos_bulk  # noqa: E402
import eos_config  # noqa: E402
import eos_doctor  # noqa: E402
import eos_privacy  # noqa: E402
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


def _make_repo(tmp_path: Path, name: str = "bulk_repo") -> Path:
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


def _ensure_v1100_schema_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow persona/ac_format schema keys if running before S1-12 config merge."""
    if "persona" in epic_mod.KNOWN_CARD_FIELDS and "ac_format" in epic_mod.KNOWN_CARD_FIELDS:
        return
    monkeypatch.setitem(eos_config.V19_CARD_SCHEMA, "persona", "str")
    monkeypatch.setitem(eos_config.V19_CARD_SCHEMA, "ac_format", "str")
    monkeypatch.setattr(
        eos_config,
        "V19_CARD_OPTIONAL_KEYS",
        tuple(eos_config.V19_CARD_SCHEMA.keys()),
    )
    monkeypatch.setattr(
        epic_mod,
        "OPTIONAL_KEYS",
        tuple(dict.fromkeys((*epic_mod.OPTIONAL_KEYS, "persona", "ac_format"))),
    )
    monkeypatch.setattr(
        epic_mod,
        "KNOWN_CARD_FIELDS",
        frozenset(epic_mod.KNOWN_CARD_FIELDS) | {"persona", "ac_format"},
    )
    monkeypatch.setattr(
        epic_mod,
        "FRONT_MATTER_ORDER",
        tuple(dict.fromkeys((*epic_mod.FRONT_MATTER_ORDER, "persona", "ac_format"))),
    )


def test_dry_run_default_makes_zero_disk_writes(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "dry_run")
    ep_dir = repo / "specs" / "EPIC_001_DRY"
    epic_mod.init_epic(ep_dir, "EPIC_001_DRY", "Dry Run Epic", scope="Dry run scope")
    ep = epic_mod.load_epic(ep_dir)

    c1 = epic_mod.new_card(
        ep,
        "S1-01",
        "Release v1.10.0 billing check",
        "S1",
        tags=["v1.10.0"],
        scope="Verify v1.10.0 billing flow.",
        acceptance="v1.10.0 billing passes.",
    )
    epic_mod.render_epic(ep)

    files_to_watch = [c1, ep.eos / "STATE.md", ep.generated / "LEDGER.md", ep.generated / "DAG.md"]
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in files_to_watch}

    res = eos_bulk.run_bulk_card_operation(
        repo,
        epic_paths=["specs/EPIC_001_DRY"],
        tag_filter="v1.10.0",
        replace_tags=["v1.10.0=v1.10.1"],
        replace_text=["v1.10.0=v1.10.1"],
        set_lane="ops",
        note="Dry run shift",
        epic_mod=epic_mod,
    )
    assert res["dry_run"] is True
    assert res["apply"] is False
    assert res["matched_count"] == 1
    assert res["modified_count"] == 1
    assert res["modified_cards"] == []
    assert len(res["planned_changes"]) == 1
    assert set(res["planned_changes"][0]["changes"].keys()) == {"tags", "lane", "title", "body_text"}

    for p, (raw, mtime) in before.items():
        assert p.read_bytes() == raw
        assert p.stat().st_mtime_ns == mtime

    report_txt = eos_bulk.format_bulk_report(res)
    assert "DRY-RUN (no files modified)" in report_txt


def test_all_epics_release_shift_preserves_history_and_provenance(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "all_epics")
    ep1_dir = repo / "specs" / "EPIC_001_ONE"
    ep2_dir = repo / "specs" / "EPIC_002_TWO"
    epic_mod.init_epic(ep1_dir, "EPIC_001_ONE", "Epic One", scope="First epic")
    epic_mod.init_epic(ep2_dir, "EPIC_002_TWO", "Epic Two", scope="Second epic")
    ep1 = epic_mod.load_epic(ep1_dir)
    ep2 = epic_mod.load_epic(ep2_dir)

    # Register D-20261211-01 in both DECISIONS.md so validate(strict=True) succeeds
    for ep in (ep1, ep2):
        dec_md = ep.eos / "DECISIONS.md"
        dec_md.write_text(
            dec_md.read_text(encoding="utf-8")
            + "\n## D-20261211-01 — Target v1.10.1 Shift\n\n"
            + "- **date/time (ET):** 2026-12-11 06:00\n"
            + "- **by:** Project Owner\n"
            + "- **decision:** Shift heavy wave to v1.10.1.\n"
            + "- **verbatim:** Shift to v1.10.1.\n"
            + "- **rationale:** Keep v1.10.0 focused.\n"
            + "- **supersedes:** []\n"
            + "- **source:** Test fixture\n",
            encoding="utf-8",
        )

    evidence_file = repo / "docs" / "PROOF.md"
    evidence_file.parent.mkdir(parents=True, exist_ok=True)
    evidence_file.write_text("proof artifact\n", encoding="utf-8")
    digest = epic_mod.hash_evidence_target(evidence_file)

    c1_path = epic_mod.new_card(
        ep1,
        "S1-01",
        "Ship v1.10.0 Companion Node",
        "S1",
        tags=["v1.10.0", "core"],
        scope="Deliver v1.10.0 Companion Node.",
        acceptance="v1.10.0 Companion Node passes E2E.",
        key_facts="Targeted for v1.10.0.",
        evidence=["docs/PROOF.md"],
        extra_meta={"evidence_hashes": {"docs/PROOF.md": digest}},
    )
    # Inject a History line mentioning v1.10.0 inside ## History to prove History is NEVER mutated by replace_text
    orig_c1 = c1_path.read_text(encoding="utf-8")
    hist_marker = "- 2026-12-11 05:00 ET — initial planning targeted v1.10.0."
    assert "## History" in orig_c1
    c1_path.write_text(
        orig_c1.replace("## History\n", f"## History\n\n{hist_marker}", 1),
        encoding="utf-8",
    )
    orig_created = epic_mod.parse_card(c1_path).opt("created")

    c2_path = epic_mod.new_card(
        ep2,
        "S1-01",
        "Ship v1.10.0 Companion UI",
        "S1",
        tags=["v1.10.0"],
        scope="Build v1.10.0 Companion UI.",
        acceptance="v1.10.0 UI passes QA.",
    )
    c_untouched = epic_mod.new_card(
        ep2,
        "S1-02",
        "Keep in v1.9.4",
        "S1",
        tags=["v1.9.4"],
        scope="Already scoped to v1.9.4.",
        acceptance="Stays unchanged.",
    )

    res = eos_bulk.run_bulk_card_operation(
        repo,
        all_epics=True,
        tag_filter="v1.10.0",
        replace_tags=["v1.10.0=v1.10.1"],
        add_tags=["shifted"],
        remove_tags=["core"],
        replace_text=["v1.10.0=v1.10.1"],
        set_lane="platform",
        set_priority=3,
        add_decisions=["D-20261211-01"],
        add_related=["EPIC_001_ONE/S1-01"],
        note="Shifted to v1.10.1",
        apply=True,
        epic_mod=epic_mod,
    )
    assert res["ok"] is True
    assert res["dry_run"] is False
    assert res["modified_count"] == 2
    assert set(res["epics_touched"]) == {"EPIC_001_ONE", "EPIC_002_TWO"}
    assert res["validation"]["EPIC_001_ONE"]["ok"] is True
    assert res["validation"]["EPIC_002_TWO"]["ok"] is True

    # Verify c1 mutations & immutability
    c1 = epic_mod.parse_card(c1_path)
    assert c1.title == "Ship v1.10.1 Companion Node"
    assert c1.lst("tags") == ["v1.10.1", "shifted"]
    assert c1.opt("lane") == "platform"
    assert c1.meta["priority"] == 3
    assert c1.lst("decisions") == ["D-20261211-01"]
    assert c1.lst("related") == ["EPIC_001_ONE/S1-01"]
    assert c1.id == "S1-01"
    assert c1.opt("created") == orig_created
    assert c1.lst("evidence") == ["docs/PROOF.md"]
    assert c1.evidence_hashes == {"docs/PROOF.md": digest}

    sections = eos_backlog._extract_body_sections(c1.body)
    assert "v1.10.1" in sections["scope"]
    assert "v1.10.1" in sections["acceptance"]
    assert "v1.10.1" in sections["key facts"]
    # Existing History line MUST remain untouched!
    assert hist_marker in sections["history"]
    assert "bulk update:" in sections["history"]
    assert "Shifted to v1.10.1" in sections["history"]

    # Verify c_untouched was never touched
    assert epic_mod.parse_card(c_untouched).lst("tags") == ["v1.9.4"]
    # Verify strict validate passes on both epics after render
    assert epic_mod.validate(ep1, strict=True).ok
    assert epic_mod.validate(ep2, strict=True).ok


def test_refuses_unsafe_done_moved_and_protects_claimed_cards(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "guards")
    ep_dir = repo / "specs" / "EPIC_001_GRD"
    epic_mod.init_epic(ep_dir, "EPIC_001_GRD", "Guards", scope="Guardrails")
    ep = epic_mod.load_epic(ep_dir)

    p_todo = epic_mod.new_card(ep, "S1-01", "Open Todo", "S1", scope="Todo", acceptance="Done")
    p_claimed = epic_mod.new_card(
        ep,
        "S1-02",
        "Active Worker Card",
        "S1",
        status="in_progress",
        scope="Running",
        acceptance="Done",
        extra_meta=None,
    )
    # Mark agent on S1-02 via status
    epic_mod.set_status(ep, "S1-02", "in_progress", "claimed", agent="w5-s114")

    with pytest.raises(ValueError, match="Refusing bulk set_status='done'"):
        eos_bulk.run_bulk_card_operation(
            repo,
            epic_paths=[ep_dir],
            set_status="done",
            apply=True,
            epic_mod=epic_mod,
        )

    with pytest.raises(ValueError, match="Refusing bulk set_status='moved'"):
        eos_bulk.run_bulk_card_operation(
            repo,
            epic_paths=[ep_dir],
            set_status="moved",
            apply=False,
            epic_mod=epic_mod,
        )

    claimed_before = p_claimed.read_bytes()
    res = eos_bulk.run_bulk_card_operation(
        repo,
        epic_paths=[ep_dir],
        add_tags=["triaged"],
        set_owner="owner",
        apply=True,
        epic_mod=epic_mod,
    )
    assert res["matched_count"] == 2
    assert res["modified_count"] == 1
    assert res["skipped_claimed_count"] == 1
    assert res["skipped_claimed"][0]["card_id"] == "S1-02"
    assert p_claimed.read_bytes() == claimed_before
    assert "triaged" in epic_mod.parse_card(p_todo).lst("tags")


def test_priv06_isolation_and_leak_refusal(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "priv_bulk")
    pub_dir = repo / "specs" / "EPIC_001_PUB"
    priv_dir = repo / ".eos-local" / "streams" / "EPIC_900_PRV"
    priv_spec_dir = repo / "specs" / "EPIC_901_SEC"
    epic_mod.init_epic(pub_dir, "EPIC_001_PUB", "Public", scope="Public epic")
    epic_mod.init_epic(priv_dir, "EPIC_900_PRV", "Private", light=True)
    epic_mod.init_epic(priv_spec_dir, "EPIC_901_SEC", "Private Marked Epic", light=True)
    ep901_md = priv_spec_dir / "_eos" / "EPIC.md"
    ep901_md.write_text(
        ep901_md.read_text(encoding="utf-8").replace("status: active", "status: active\nvisibility: private", 1),
        encoding="utf-8",
    )
    pub_ep = epic_mod.load_epic(pub_dir)
    priv_ep = epic_mod.load_epic(priv_dir)
    priv_ep2 = epic_mod.load_epic(priv_spec_dir)

    p_pub = epic_mod.new_card(
        pub_ep,
        "S1-01",
        "Public Feature TARGET_TOKEN",
        "S1",
        scope="Scope with TARGET_TOKEN.",
        acceptance="Passes checks.",
    )
    p_pub_priv = epic_mod.new_card(
        pub_ep,
        "S1-02",
        "Hidden Card TARGET_TOKEN",
        "S1",
        scope="Confidential TARGET_TOKEN.",
        acceptance="Done.",
    )
    p_pub_priv.write_text(
        p_pub_priv.read_text(encoding="utf-8").replace("status: todo", "status: todo\nvisibility: private", 1),
        encoding="utf-8",
    )
    p_priv = epic_mod.new_card(
        priv_ep,
        "S1-01",
        "Private Stream Card TARGET_TOKEN",
        "S1",
        scope="Private TARGET_TOKEN.",
        acceptance="Done.",
    )
    p_priv2 = epic_mod.new_card(
        priv_ep2,
        "S1-01",
        "Private Marked Card TARGET_TOKEN",
        "S1",
        scope="Private marked TARGET_TOKEN.",
        acceptance="Done.",
    )

    priv_bytes_before = p_priv.read_bytes()
    priv2_bytes_before = p_priv2.read_bytes()
    pub_priv_bytes_before = p_pub_priv.read_bytes()

    # Default include_private=False MUST skip private epics and private card
    res_pub = eos_bulk.run_bulk_card_operation(
        repo,
        all_epics=True,
        match_text="TARGET_TOKEN",
        add_tags=["audited"],
        apply=True,
        epic_mod=epic_mod,
    )
    assert res_pub["modified_count"] == 1
    assert res_pub["skipped_private_count"] >= 2
    assert "EPIC_900_PRV" not in json.dumps(res_pub)
    assert "EPIC_901_SEC" not in json.dumps(res_pub)
    assert "Hidden Card" not in json.dumps(res_pub)
    assert p_priv.read_bytes() == priv_bytes_before
    assert p_priv2.read_bytes() == priv2_bytes_before
    assert p_pub_priv.read_bytes() == pub_priv_bytes_before

    # Injecting a private path or private epic ID into a public card MUST fail closed with 0 writes
    pub_before = p_pub.read_bytes()
    with pytest.raises(eos_privacy.PrivacyPolicyError):
        eos_bulk.run_bulk_card_operation(
            repo,
            epic_paths=[pub_dir],
            ids=["S1-01"],
            replace_text=["TARGET_TOKEN=.eos-local/streams/EPIC_900_PRV/S1-01"],
            apply=True,
            epic_mod=epic_mod,
        )
    assert p_pub.read_bytes() == pub_before

    with pytest.raises(eos_privacy.PrivacyPolicyError):
        eos_bulk.run_bulk_card_operation(
            repo,
            epic_paths=[pub_dir],
            ids=["S1-01"],
            add_related=["EPIC_900_PRV/S1-01"],
            apply=True,
            epic_mod=epic_mod,
        )
    assert p_pub.read_bytes() == pub_before

    # Adding a force-private tag (e.g. "crm") onto a public card MUST also fail closed
    with pytest.raises(eos_privacy.PrivacyPolicyError):
        eos_bulk.run_bulk_card_operation(
            repo,
            epic_paths=[pub_dir],
            ids=["S1-01"],
            add_tags=["crm"],
            apply=True,
            epic_mod=epic_mod,
        )
    assert p_pub.read_bytes() == pub_before

    # Explicit include_private=True reaches private epic cleanly
    res_priv = eos_bulk.run_bulk_card_operation(
        repo,
        all_epics=True,
        include_private=True,
        ids=["S1-01"],
        match_text="Private Stream Card",
        add_tags=["priv-checked"],
        apply=True,
        epic_mod=epic_mod,
    )
    assert res_priv["modified_count"] == 1
    assert "priv-checked" in epic_mod.parse_card(p_priv).lst("tags")


def test_persona_ac_format_and_validation_rollback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _ensure_v1100_schema_keys(monkeypatch)
    repo = _make_repo(tmp_path, "persona_acf")
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "personas:\n  security_auditor:\n    role: auditor\n    can_edit_code: false\n    allowed_write_paths: []\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_PRS"
    epic_mod.init_epic(ep_dir, "EPIC_001_PRS", "Persona Test", scope="Test persona/ac_format")
    ep = epic_mod.load_epic(ep_dir)

    c1_path = epic_mod.new_card(
        ep,
        "S1-01",
        "Audit Auth Flow",
        "S1",
        scope="Inspect auth flow.",
        acceptance="Given auth\nWhen checked\nThen valid",
    )
    res1 = eos_bulk.run_bulk_card_operation(
        repo,
        epic_paths=[ep_dir],
        set_persona="security_auditor",
        set_ac_format="gherkin",
        apply=True,
        epic_mod=epic_mod,
    )
    assert res1["modified_count"] == 1
    assert res1["validation"]["EPIC_001_PRS"]["ok"] is True
    c1 = epic_mod.parse_card(c1_path)
    assert c1.opt("persona") == "security_auditor"
    assert c1.opt("ac_format") == "gherkin"

    # Subsequent filter by persona_filter matches cleanly
    res2 = eos_bulk.run_bulk_card_operation(
        repo,
        epic_paths=[ep_dir],
        persona_filter="security_auditor",
        add_tags=["sec-reviewed"],
        apply=False,
        epic_mod=epic_mod,
    )
    assert res2["matched_count"] == 1

    # Nonexistent decision fails validate(strict=True) and rolls back cleanly!
    before_bytes = c1_path.read_bytes()
    with pytest.raises(epic_mod.EosError, match="Bulk edit validation failed"):
        eos_bulk.run_bulk_card_operation(
            repo,
            epic_paths=[ep_dir],
            add_decisions=["D-99999999-99"],
            apply=True,
            epic_mod=epic_mod,
        )
    assert c1_path.read_bytes() == before_bytes
