"""PRIV-06 hardening: shared relation-key registry, exact private-ID membership, redacted findings."""

from __future__ import annotations

import json
import os
import site
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_config  # noqa: E402
import cns_privacy  # noqa: E402
import cns_recall  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)

PRIVATE_EPIC = "EPIC_099_CRM"
PUBLIC_EPIC = "EPIC_001_PUB"


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    merged_pp = os.pathsep.join([*extra_paths, *([orig_pp] if orig_pp else [])])
    monkeypatch.setenv("PYTHONPATH", merged_pp)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    # Redaction is exercised explicitly per test; never inherit the ambient CI setting.
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    streams.clear_caches()
    return fake_home


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _init_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=False)
    (repo / ".gitignore").write_text(
        ".cns-local/\n.eos-local/\n.cns-board/\n.eos-board/\n.cns-site/\n.eos-site/\n",
        encoding="utf-8",
    )
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["privacy"] = {"repo_posture": "private_may_publish"}
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    _git(repo, "add", ".gitignore", "cns")
    _git(repo, "commit", "-m", "Initial setup")
    return repo


def _write_card(epic_dir: Path, card_id: str, *, front: dict[str, Any] | None = None, body: str = "Note.\n") -> Path:
    fm: dict[str, Any] = {
        "id": card_id,
        "title": f"Card {card_id}",
        "stage": card_id.split("-")[0],
        "status": "todo",
    }
    fm.update(front or {})
    work = epic_dir / "_cns" / "work"
    work.mkdir(parents=True, exist_ok=True)
    path = work / f"{card_id}.md"
    path.write_text(f"---\n{yaml.safe_dump(fm, sort_keys=False)}---\n\n{body}", encoding="utf-8")
    return path


def _setup_repo(
    tmp_path: Path,
    *,
    private_cards: tuple[str, ...] = ("CRM-02",),
    public_cards: tuple[str, ...] = ("CRM-01", "S1-01"),
) -> tuple[Path, Path, Path]:
    """Repo with a private CRM stream epic and a public epic; returns (repo, private_epic, public_epic)."""
    repo = _init_repo(tmp_path)
    priv_ep = repo / ".cns-local" / "streams" / "crm" / PRIVATE_EPIC
    epic_mod.init_epic(priv_ep, PRIVATE_EPIC, "Private CRM", light=True)
    local_cfg = repo / ".cns-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "crm",
                        "title": "CRM",
                        "kind": "epic_stream",
                        "path": f".cns-local/streams/crm/{PRIVATE_EPIC}",
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    pub_ep = repo / "specs" / PUBLIC_EPIC
    epic_mod.init_epic(pub_ep, PUBLIC_EPIC, "Public", light=True)
    for cid in private_cards:
        _write_card(priv_ep, cid, front={"visibility": "local_private"})
    for cid in public_cards:
        _write_card(pub_ep, cid)
    return repo, priv_ep, pub_ep


def _p6(repo: Path, card: Path, **kw: Any) -> list[dict[str, Any]]:
    return cns_privacy.check_priv06_references(repo, card_path=card, **kw)


# ---------------------------------------------------------------------------
# 1. Shared relation-key registry
# ---------------------------------------------------------------------------

ALL_RELATION_KEYS = (
    "moved_to",
    "promoted_from",
    "depends_on",
    "spec",
    "evidence",
    "related",
    "parent",
    "public_ref",
    "supersedes",
    "supports",
    "derives_from",
    "refutes",
    "contradicts",
    "governs",
    "superseded_by",
    "amends",
    "decisions",
    "blocks",
)


def test_relation_registry_contents_and_recall_coverage() -> None:
    keys = cns_config.CARD_RELATION_METADATA_KEYS
    assert isinstance(keys, tuple)
    assert set(keys) == set(ALL_RELATION_KEYS)
    assert len(keys) == len(set(keys))
    # Every relation key recall materializes into graph edges must be scanned by PRIV-06.
    recall_keys = (set(cns_recall.CARD_RELATION_FIELDS) | set(cns_recall.RELATION_WEIGHTS) | {"moved_to"}) - {"owns_paths"}
    assert recall_keys <= set(keys)
    # Edge labels stay stable for downstream consumers.
    assert {"supersedes", "refutes", "contradicts", "superseded_by", "governs"} <= set(cns_recall.CARD_RELATION_FIELDS)


@pytest.mark.parametrize("key", ALL_RELATION_KEYS)
@pytest.mark.parametrize("ref", ["CRM-02", f"{PRIVATE_EPIC}/CRM-02"], ids=["bare_id", "epic_qualified"])
def test_every_relation_key_leaking_private_card_fails(tmp_path: Path, key: str, ref: str) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    card = _write_card(pub_ep, "S1-02", front={key: [ref]})
    hits = _p6(repo, card)
    assert hits and hits[0]["code"] == "PRIV-06"
    assert f"metadata {key}" in hits[0]["details"]["priv06_hits"][0]
    assert hits[0]["details"]["priv06_refs"][0]["field"] == f"metadata {key}"


@pytest.mark.parametrize("key", ALL_RELATION_KEYS)
def test_every_relation_key_scalar_string_form_fails(tmp_path: Path, key: str) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    card = _write_card(pub_ep, "S1-02", front={key: "CRM-02"})
    assert _p6(repo, card)


@pytest.mark.parametrize("key", ALL_RELATION_KEYS)
def test_every_relation_key_with_public_target_passes(tmp_path: Path, key: str) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    card = _write_card(pub_ep, "S1-02", front={key: ["S1-01", f"{PUBLIC_EPIC}/CRM-01"]})
    assert _p6(repo, card) == []


# ---------------------------------------------------------------------------
# 2. Exact private card-ID / epic-ID membership with core-stage prefixes
# ---------------------------------------------------------------------------


def test_core_stage_prefix_private_id_caught_without_public_false_positive(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    # CRM is a built-in stage, so prefix-only matching is blind to it.
    assert "CRM" in cns_config.CORE_STAGES
    assert "CRM" not in cns_config.private_exclusive_prefixes(repo_root=repo)

    leak = _write_card(pub_ep, "S1-02", front={"supersedes": ["CRM-02"]})
    assert _p6(repo, leak)

    ok = _write_card(pub_ep, "S1-03", front={"supersedes": ["CRM-01"]}, body="See CRM-01 for the public record.\n")
    assert _p6(repo, ok) == []


def test_private_id_in_body_prose_and_code_fails_while_public_sibling_passes(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    prose = _write_card(pub_ep, "S1-02", body="Follow up on CRM-02 next week.\n")
    assert _p6(repo, prose)
    code = _write_card(pub_ep, "S1-03", body="Run `cns show CRM-02` to inspect.\n")
    assert _p6(repo, code)
    public_only = _write_card(pub_ep, "S1-04", body="Run `cns show CRM-01` and see CRM-010 and XCRM-02.\n")
    assert _p6(repo, public_only) == []


def test_not_prefix_private_card_caught(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path, private_cards=("NOT-07",), public_cards=("NOT-01", "S1-01"))
    leak = _write_card(pub_ep, "S1-02", front={"related": ["NOT-07"]})
    assert _p6(repo, leak)
    ok = _write_card(pub_ep, "S1-03", front={"related": ["NOT-01"]})
    assert _p6(repo, ok) == []


def test_id_present_in_both_public_and_private_bare_ref_passes_but_epic_qualified_fails(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path, private_cards=("CRM-01", "CRM-02"), public_cards=("CRM-01", "S1-01"))
    # A bare ID that also names a public card is indistinguishable from the public reference.
    bare = _write_card(pub_ep, "S1-02", front={"depends_on": ["CRM-01"]})
    assert _p6(repo, bare) == []
    # The private-only sibling is still caught, and so is any epic-qualified private reference.
    assert _p6(repo, _write_card(pub_ep, "S1-03", front={"depends_on": ["CRM-02"]}))
    assert _p6(repo, _write_card(pub_ep, "S1-04", front={"depends_on": [f"{PRIVATE_EPIC}/CRM-01"]}))


def test_private_epic_id_in_body_and_metadata_fails_public_epic_passes(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    assert _p6(repo, _write_card(pub_ep, "S1-02", body=f"Tracked under {PRIVATE_EPIC}.\n"))
    assert _p6(repo, _write_card(pub_ep, "S1-03", front={"parent": PRIVATE_EPIC}))
    assert _p6(repo, _write_card(pub_ep, "S1-04", front={"blocks": [PRIVATE_EPIC]}))
    ok = _write_card(pub_ep, "S1-05", front={"parent": PUBLIC_EPIC}, body=f"Tracked under {PUBLIC_EPIC}.\n")
    assert _p6(repo, ok) == []


def test_private_card_sources_are_exempt(tmp_path: Path) -> None:
    repo, priv_ep, _pub = _setup_repo(tmp_path)
    priv_card = _write_card(
        priv_ep,
        "CRM-03",
        front={"visibility": "local_private", "supersedes": ["CRM-02"], "public_ref": f"{PUBLIC_EPIC}/S1-01"},
    )
    assert _p6(repo, priv_card) == []


def test_exact_ids_come_from_front_matter_id_not_only_filename(tmp_path: Path) -> None:
    repo, priv_ep, pub_ep = _setup_repo(tmp_path, private_cards=())
    path = _write_card(priv_ep, "CRM-05", front={"visibility": "local_private"})
    path.rename(path.with_name("renamed-card.md"))
    leak = _write_card(pub_ep, "S1-02", front={"supports": ["CRM-05"]})
    assert _p6(repo, leak)


# ---------------------------------------------------------------------------
# 3. Redacted findings
# ---------------------------------------------------------------------------


def test_private_ref_token_is_stable_and_compact() -> None:
    tok = cns_privacy.private_ref_token("CRM-02")
    assert tok == cns_privacy.private_ref_token(" CRM-02 ")
    assert tok != cns_privacy.private_ref_token("CRM-03")
    assert tok.startswith("private-ref:") and len(tok) == len("private-ref:") + 8
    int(tok.split(":", 1)[1], 16)


def test_redact_findings_explicit_flag_hides_private_ids(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    card = _write_card(
        pub_ep,
        "S1-02",
        front={"refutes": ["CRM-02"], "depends_on": [f"{PRIVATE_EPIC}/CRM-02"]},
        body="First line.\nSee CRM-02 and " + PRIVATE_EPIC + " here.\n",
    )
    hits = _p6(repo, card, redact_findings=True)
    assert len(hits) == 1
    blob = json.dumps(hits[0])
    assert "CRM-02" not in blob
    assert PRIVATE_EPIC not in blob
    tok = cns_privacy.private_ref_token("CRM-02")
    assert tok in hits[0]["reason"]
    assert hits[0]["path"].endswith("S1-02.md")
    refs = hits[0]["details"]["priv06_refs"]
    assert {"field": "metadata refutes", "line": None, "ref": tok} in refs
    # Body lines are relative to the text after the closing front-matter fence (leading blank line + 2).
    assert any(r["field"] == "body" and r["line"] == 3 for r in refs)
    assert hits[0]["details"]["redacted"] is True


def test_redact_findings_false_and_default_keep_raw_ids(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    card = _write_card(pub_ep, "S1-02", front={"contradicts": ["CRM-02"]})
    for kwargs in ({}, {"redact_findings": False}):
        hits = _p6(repo, card, **kwargs)
        assert "'CRM-02'" in hits[0]["reason"]
        assert hits[0]["details"]["redacted"] is False


@pytest.mark.parametrize("ci_value, expect_redacted", [("true", True), ("1", True), ("", False), ("false", False)])
def test_ci_env_controls_automatic_redaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ci_value: str, expect_redacted: bool
) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    card = _write_card(pub_ep, "S1-02", front={"amends": ["CRM-02"]})
    monkeypatch.setenv("CI", ci_value)
    assert cns_privacy.resolve_redact_findings(None) is expect_redacted

    # Report emitters resolve CI automatically.
    rep = cns_privacy.check_privacy(repo)
    p6 = [f for f in rep["findings"] if f["code"] == "PRIV-06"]
    assert p6
    assert ("CRM-02" not in p6[0]["reason"]) is expect_redacted
    assert ("private-ref:" in p6[0]["reason"]) is expect_redacted

    # Direct library calls stay raw unless asked, so local validators keep actionable messages.
    assert "CRM-02" in _p6(repo, card)[0]["reason"]

    # An explicit flag always wins over the environment.
    monkeypatch.setenv("CI", "true")
    assert "CRM-02" in _p6(repo, card, redact_findings=False)[0]["reason"]
    assert any(
        "CRM-02" in f["reason"]
        for f in cns_privacy.check_privacy(repo, redact_findings=False)["findings"]
        if f["code"] == "PRIV-06"
    )
    monkeypatch.setenv("CI", "")
    assert "CRM-02" not in _p6(repo, card, redact_findings=True)[0]["reason"]


def test_check_privacy_report_redacts_under_ci_and_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    _write_card(pub_ep, "S1-02", front={"supersedes": ["CRM-02"]})

    raw = cns_privacy.check_privacy(repo)
    assert any(f["code"] == "PRIV-06" and "CRM-02" in f["reason"] for f in raw["findings"])

    flagged = cns_privacy.check_privacy(repo, redact_findings=True)
    p6 = [f for f in flagged["findings"] if f["code"] == "PRIV-06"]
    assert p6 and all("CRM-02" not in json.dumps(f) for f in p6)
    assert any("S1-02.md" in f["path"] for f in p6)

    monkeypatch.setenv("CI", "true")
    ci_rep = cns_privacy.check_privacy(repo)
    ci_p6 = [f for f in ci_rep["findings"] if f["code"] == "PRIV-06"]
    assert ci_p6 and all("CRM-02" not in json.dumps(f) for f in ci_p6)
    assert "CRM-02" not in cns_privacy.format_privacy_report(ci_rep)


def test_check_privacy_cli_redact_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    _write_card(pub_ep, "S1-02", front={"blocks": ["CRM-02"]})

    rc_raw = epic_mod.main(["check-privacy", "--repo", str(repo), "--json"])
    raw_out = capsys.readouterr().out
    assert rc_raw == 1
    assert "CRM-02" in raw_out

    rc_red = epic_mod.main(["check-privacy", "--repo", str(repo), "--json", "--redact-findings"])
    red_out = capsys.readouterr().out
    assert rc_red == 1
    assert "CRM-02" not in red_out
    assert cns_privacy.private_ref_token("CRM-02") in red_out


def test_clean_public_repo_valid_pass_under_both_modes(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    card = _write_card(
        pub_ep,
        "S1-02",
        front={"supersedes": ["S1-01"], "refutes": [f"{PUBLIC_EPIC}/CRM-01"], "has_private_companion": True},
        body="Public note referencing CRM-01 and S1-01.\n",
    )
    assert _p6(repo, card) == []
    assert _p6(repo, card, redact_findings=True) == []
    rep = cns_privacy.check_privacy(repo, redact_findings=True)
    assert not [f for f in rep["findings"] if f["code"] == "PRIV-06"]


# ---------------------------------------------------------------------------
# 4. Recursive front-matter leaf scanning (non-registry keys and nested values)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "front",
    [
        {"wake_on": {"card_done": "CRM-02"}},
        {"wake_on": {"epic_complete": PRIVATE_EPIC}},
        {"routed_from": "CRM-02"},
        {"owns_paths": [".cns-local/streams/crm/notes.md"]},
        {"attachments": [{"path": "internal/private/deal.pdf"}]},
        {"depends_on": [{"card": "CRM-02"}]},
        {"custom_meta": {"nested": [["CRM-02"]]}},
    ],
    ids=["wake_on_card_done", "wake_on_epic", "routed_from", "owns_paths", "attachments", "depends_on_dict", "deep"],
)
def test_non_registry_and_nested_front_matter_leaves_are_scanned(tmp_path: Path, front: dict[str, Any]) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    card = _write_card(pub_ep, "S1-02", front=front)
    hits = _p6(repo, card)
    assert hits and hits[0]["code"] == "PRIV-06"
    key = next(iter(front))
    assert any(f"metadata {key}" in h for h in hits[0]["details"]["priv06_hits"])
    red = _p6(repo, card, redact_findings=True)
    assert "CRM-02" not in json.dumps(red) and PRIVATE_EPIC not in json.dumps(red)


def test_nested_leaves_with_public_targets_and_opaque_keys_pass(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    card = _write_card(
        pub_ep,
        "S1-02",
        front={
            "wake_on": {"card_done": "S1-01"},
            "depends_on": [{"card": "S1-01"}, f"{PUBLIC_EPIC}/CRM-01"],
            "owns_paths": ["framework/x.py"],
            "attachments": [{"path": "docs/diagram.png"}],
            "has_private_companion": True,
            "evidence_hashes": {"sha256": "deadbeef"},
        },
    )
    assert _p6(repo, card) == []


def test_inbox_promoted_from_backlink_still_passes_with_leaf_scan(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    inbox = repo / ".cns-local" / "streams" / "inbox"
    _write_card(inbox, "INB-20261218-001", front={"visibility": "local_private", "kind": "triage_inbox"})
    (inbox / "_cns" / "EPIC.md").write_text(
        "---\nid: EPIC_000_INB\nkind: triage_inbox\nprivate: true\nvisibility: private\n---\n", encoding="utf-8"
    )
    card = _write_card(
        pub_ep,
        "S1-02",
        front={"promoted_from": "INB-20261218-001", "routed_from": {"inbox": "INB-20261218-001"}},
        body="Promoted from INB-20261218-001.\n",
    )
    assert _p6(repo, card) == []


def test_default_inbox_dir_without_streams_entry_is_triage_inbox(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    for rel in (".cns-local/streams/inbox", ".eos-local/streams/inbox", ".cns-local/private/inbox"):
        ep = repo / rel
        ep.mkdir(parents=True, exist_ok=True)
        assert cns_privacy._priv06_is_triage_inbox_epic(ep, repo, [])
    other = repo / ".cns-local" / "streams" / "crm"
    other.mkdir(parents=True, exist_ok=True)
    assert not cns_privacy._priv06_is_triage_inbox_epic(other, repo, [])
    scaffolded = repo / "internal" / "private" / "triage"
    (scaffolded / "_cns").mkdir(parents=True)
    (scaffolded / "_cns" / "EPIC.md").write_text("---\nid: EPIC_000_INB\nkind: triage_inbox\n---\n", encoding="utf-8")
    assert cns_privacy._priv06_is_triage_inbox_epic(scaffolded, repo, [])


# ---------------------------------------------------------------------------
# 5. Fail-closed visibility readers (upstream watches, tracked renders, backlog labels)
# ---------------------------------------------------------------------------


class _StubCard:
    def __init__(self, vis: Any) -> None:
        self._vis = vis
        self.id = "S1-99"

    def opt(self, key: str, default: Any = None) -> Any:
        return self._vis if key == "visibility" else default


@pytest.mark.parametrize(
    ("vis", "expected"),
    [
        ("secret", True),
        ("local-private", True),
        ("local_private", True),
        ("private", True),
        ("local_private_gitignored", True),
        (True, True),
        ("public", False),
        ("repo_private", False),
        (None, False),
        ("", False),
    ],
)
def test_tracked_render_card_visibility_fails_closed(vis: Any, expected: bool) -> None:
    assert epic_mod._is_private_card_visibility(_StubCard(vis)) is expected


def test_upstream_watch_unknown_visibility_and_errors_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import cns_upstream

    repo = _init_repo(tmp_path)
    assert cns_upstream._is_watch_private(repo, {"visibility": "secret"}) is True
    assert cns_upstream._is_watch_private(repo, {"visibility": "tracked"}) is True
    assert cns_upstream._is_watch_private(repo, {"visibility": "public"}) is False
    assert cns_upstream._is_watch_private(repo, {"owned_adapters": ["framework/x.py"]}) is False

    def _boom(_root: Any) -> Any:
        raise OSError("policy unreadable")

    monkeypatch.setattr(cns_privacy, "load_privacy_policy", _boom)
    assert cns_upstream._is_watch_private(repo, {"visibility": "public"}) is True


def test_backlog_unknown_visibility_label_clamps_to_local_private() -> None:
    import cns_backlog

    assert cns_backlog._normalize_item_visibility(ep_is_priv=False, raw_vis="secret") == "local_private"
    assert cns_backlog._normalize_item_visibility(ep_is_priv=False, raw_vis="public") == "public"
    assert cns_backlog._normalize_item_visibility(ep_is_priv=False, raw_vis=None) == "public"
    assert cns_backlog._normalize_item_visibility(ep_is_priv=True, raw_vis="public") == "local_private"


def test_title_may_name_runtime_state_files_but_not_private_refs(tmp_path: Path) -> None:
    repo, _priv, pub_ep = _setup_repo(tmp_path)
    ok = _write_card(
        pub_ep,
        "S1-02",
        front={"title": "Add Device Capacity Profile (.eos-local/device_profile.json) & .cns-local/usage_ledger.json guard"},
    )
    assert _p6(repo, ok) == []
    for title in (
        "Move deal notes (.cns-local/private/deals.md)",
        "Mirror .eos-local/streams/crm/notes.md",
        "Follow up CRM-02",
        f"Track {PRIVATE_EPIC}",
        "See internal/private/plan.md",
    ):
        bad = _write_card(pub_ep, "S1-03", front={"title": title})
        assert _p6(repo, bad), title
    # Non-prose keys keep blocking every local-state path, runtime files included.
    assert _p6(repo, _write_card(pub_ep, "S1-04", front={"evidence": [".cns-local/device_profile.json"]}))
    assert _p6(repo, _write_card(pub_ep, "S1-05", front={"owns_paths": [".eos-local/usage_ledger.json"]}))


# ---------------------------------------------------------------------------
# 6. Uniform CI=true PRIV-06 redaction in bulk / backlog-promote / blueprint callers
# ---------------------------------------------------------------------------


def test_priv06_message_callers_all_pass_redact_findings() -> None:
    """Ratchet: every PRIV-06 caller that surfaces findings in errors resolves CI redaction."""
    import ast

    for mod in ("cns_backlog.py", "cns_bulk.py", "cns_blueprints.py", "epic.py"):
        tree = ast.parse((FRAMEWORK / mod).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)):
                continue
            fn = node.value.func
            if isinstance(fn, ast.Attribute) and fn.attr == "check_priv06_references":
                kws = {k.arg for k in node.value.keywords}
                assert "redact_findings" in kws, f"{mod}:{node.lineno} must pass redact_findings"


def test_bulk_priv06_refusal_redacts_under_ci(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import cns_bulk

    repo, _priv, pub_ep = _setup_repo(tmp_path)
    for ci_value, expect_raw in (("true", False), ("", True)):
        monkeypatch.setenv("CI", ci_value)
        with pytest.raises(cns_privacy.PrivacyPolicyError) as exc:
            cns_bulk.run_bulk_card_operation(
                repo,
                epic_paths=[pub_ep],
                ids=["S1-01"],
                add_related=["CRM-02"],
                apply=True,
                epic_mod=epic_mod,
            )
        text = str(exc.value) + json.dumps(getattr(exc.value, "details", {}) or {}, default=str)
        assert ("CRM-02" in text) is expect_raw, text
        if not expect_raw:
            assert cns_privacy.private_ref_token("CRM-02") in text


def test_blueprint_plan_priv06_refusal_redacts_under_ci(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import cns_blueprints

    repo, _priv, pub_ep = _setup_repo(tmp_path)
    plan = [
        {
            "id": "S1-09",
            "title": "Blueprint card",
            "stage": "S1",
            "status": "todo",
            "depends_on": ["CRM-02"],
            "spec": [],
            "scope": "Scope.",
            "acceptance": "Done.",
            "key_facts": "",
            "tags": [],
            "extra_meta": {},
        }
    ]
    epic = epic_mod.load_epic(pub_ep)
    monkeypatch.setenv("CI", "true")
    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc:
        cns_blueprints._check_plan_privacy(plan, repo_root=repo, epic=epic, epic_mod=epic_mod)
    text = str(exc.value) + json.dumps(getattr(exc.value, "details", {}) or {}, default=str)
    assert "CRM-02" not in text and cns_privacy.private_ref_token("CRM-02") in text


def test_backlog_promote_passes_ci_redaction_to_priv06(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import cns_backlog

    repo, _priv, pub_ep = _setup_repo(tmp_path)
    dest = repo / "specs" / "EPIC_002_DST"
    epic_mod.init_epic(dest, "EPIC_002_DST", "Dest", light=True)
    _write_card(pub_ep, "S1-07", front={"status": "deferred"}, body="## Scope\nFollow up CRM-02.\n")
    seen: list[Any] = []
    real = cns_privacy.check_priv06_references

    def _spy(*args: Any, **kwargs: Any) -> Any:
        seen.append(kwargs.get("redact_findings"))
        return real(*args, **kwargs)

    monkeypatch.setattr(cns_privacy, "check_priv06_references", _spy)
    monkeypatch.setenv("CI", "true")
    with pytest.raises(Exception) as exc:
        cns_backlog.promote_card(
            repo, src_card_id="S1-07", from_epic=str(pub_ep), to_epic=str(dest), dry_run=True, epic_mod=epic_mod
        )
    assert seen and all(v is True for v in seen), seen
    assert "CRM-02" not in str(exc.value)
