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
