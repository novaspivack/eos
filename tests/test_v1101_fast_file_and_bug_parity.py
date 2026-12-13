"""EOS v1.10.1 BUG-04: default fast-file across streams, ``epic.py bug`` parity, ``fast_filed`` triage stamp."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import epic as epic_mod  # noqa: E402
import cns_hygiene  # noqa: E402
import streams as streams_mod  # noqa: E402

EPIC_PY = FRAMEWORK_DIR / "epic.py"
WALL_CLOCK_CEILING_S = 5.0  # interpreter start-up + import cost on loaded CI runners; the command's own budget is elapsed_ms


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)


def _install(repo: Path) -> None:
    spec = importlib.util.spec_from_file_location("cns_install_script", ROOT / "scripts" / "install.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.install(repo, with_starter=False)


def _make_repo(tmp_path: Path, name: str = "target", *, with_private: bool = True) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        "\n".join(
            [
                ".cns-site/",
                ".cns-board/",
                ".cns-chat/",
                ".cns-local/",
                ".eos-site/",
                ".eos-board/",
                ".eos-chat/",
                ".eos-local/",
                "internal/private/",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    _install(repo)
    epic_mod.init_epic(repo / "specs" / "EPIC_001_PUB", "EPIC_001_PUB", "Public Epic", light=False, scope="Public scope")
    if with_private:
        stream_rel = ".cns-local/private/EPIC_900_INB_INBOX"
        epic_mod.init_epic(repo / stream_rel, "EPIC_900_INB", "Private Inbox", light=False, scope="Private scope")
        cfg = repo / ".cns-local" / "cns_local_streams.yaml"
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text(
            "streams:\n  - id: private-inbox\n    title: Private Inbox\n    kind: cns_epics\n"
            f"    category: inbox\n    private: true\n    paths:\n      - {stream_rel}\n",
            encoding="utf-8",
        )
    _git(repo, "add", ".gitignore", "cns", "specs")
    _git(repo, "commit", "-m", "init")
    return repo


def _make_source_repo(tmp_path: Path, name: str = "srcrepo") -> Path:
    src = tmp_path / name
    src.mkdir(parents=True)
    _git(src, "init")
    return src


def _set_epic_status(epic_dir: Path, status: str) -> None:
    md = epic_dir / "_cns" / "EPIC.md"
    text = md.read_text(encoding="utf-8")
    new_text, n = re.subn(r"(?m)^status:\s*\S+\s*$", f"status: {status}", text, count=1)
    assert n == 1
    md.write_text(new_text, encoding="utf-8")


def _run(cwd: Path, *argv: str) -> tuple[subprocess.CompletedProcess[str], float]:
    t0 = time.monotonic()
    proc = subprocess.run(
        [sys.executable, str(EPIC_PY), *argv],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    return proc, time.monotonic() - t0


def _card_meta(path: Path) -> dict[str, Any]:
    return epic_mod.parse_card(path).meta


# ---------------------------------------------------------------------------
# 1. Cross-repo fast-file: speed, stamps, neutrality
# ---------------------------------------------------------------------------


def test_cross_repo_bug_and_card_fast_file_json_stamps_and_neutral_paths(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    src = _make_source_repo(tmp_path)

    proc, wall = _run(src, "bug", "--repo", str(target), "--title", "Cross bug", "--severity", "P0", "--scope", "repro", "--json")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    payload = json.loads(proc.stdout)
    assert payload["elapsed_ms"] < 1000, payload["elapsed_ms"]
    assert wall < WALL_CLOCK_CEILING_S
    rec = payload["cards"][0]
    assert rec["id"] == "BUG-01" and rec["kind"] == "bug" and rec["severity"] == "P0"
    assert rec["auto_routed"] is True and rec["fast_filed"] is True and rec["source_repo"] == "srcrepo"
    assert payload["rendered"] is True and payload["validation"]["ok"] is True

    proc2, wall2 = _run(src, "card", "--repo", str(target), "--title", "Cross card", "--json")
    assert proc2.returncode == 0, proc2.stderr + proc2.stdout
    payload2 = json.loads(proc2.stdout)
    assert payload2["elapsed_ms"] < 1000, payload2["elapsed_ms"]
    assert wall2 < WALL_CLOCK_CEILING_S
    rec2 = payload2["cards"][0]
    assert rec2["fast_filed"] is True and rec2["source_repo"] == "srcrepo"
    assert payload2["validation"]["ok"] is True

    for rec_item in (rec, rec2):
        text = Path(rec_item["abs_path"]).read_text(encoding="utf-8")
        meta = _card_meta(Path(rec_item["abs_path"]))
        assert meta["fast_filed"] is True
        assert meta["source_repo"] == "srcrepo"
        assert str(src) not in text and str(tmp_path) not in text and "/Users/" not in text
        assert not epic_mod.validate_card_schema(epic_mod.parse_card(Path(rec_item["abs_path"])), repo_root=target)


def test_same_repo_fast_file_has_no_source_repo_and_full_cards_are_not_fast_filed(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    proc, _ = _run(target, "card", "--title", "Quick drop", "--json")
    assert proc.returncode == 0, proc.stderr
    rec = json.loads(proc.stdout)["cards"][0]
    assert rec["fast_filed"] is True and rec["source_repo"] is None
    assert "source_repo" not in _card_meta(Path(rec["abs_path"]))

    proc2, _ = _run(target, "card", "--title", "Full card", "--acceptance", "Done when X is observable", "--json")
    rec2 = json.loads(proc2.stdout)["cards"][0]
    assert rec2["fast_filed"] is False
    assert "fast_filed" not in _card_meta(Path(rec2["abs_path"]))

    proc3, _ = _run(target, "card", "--title", "Spec-backed", "--spec", "SPEC_001_DEM §5", "--json")
    assert json.loads(proc3.stdout)["cards"][0]["fast_filed"] is False

    proc4, _ = _run(target, "bug", "--title", "Full bug", "--acceptance", "Fixed and regression-tested", "--json")
    assert json.loads(proc4.stdout)["cards"][0]["fast_filed"] is False


def test_bug_text_output_and_no_render_validate(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    proc, _ = _run(target, "bug", "--epic", "EPIC_001_PUB", "--title", "Text bug", "--severity", "P1")
    assert proc.returncode == 0, proc.stderr
    assert "created bug BUG-01 [P1]" in proc.stdout
    assert "rendered=True" in proc.stdout

    proc2, _ = _run(target, "bug", "--epic", "EPIC_001_PUB", "--title", "No render", "--no-render-validate", "--json")
    payload = json.loads(proc2.stdout)
    assert payload["rendered"] is False
    assert payload["validation"] == {"ok": True, "errors": [], "warnings": []}


def test_bug_batch_json_and_private(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    batch = json.dumps([{"title": "Batch A", "severity": "P2"}, {"title": "Batch B", "scope": "s", "acceptance": "ok"}])
    proc, _ = _run(target, "bug", "--epic", "EPIC_001_PUB", "--batch-json", batch, "--json")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    cards = json.loads(proc.stdout)["cards"]
    assert [c["id"] for c in cards] == ["BUG-01", "BUG-02"]
    assert [c["severity"] for c in cards] == ["P2", "P1"]
    assert [c["fast_filed"] for c in cards] == [True, False]

    proc2, _ = _run(target, "bug", "--private", "--title", "Private bug", "--json")
    assert proc2.returncode == 0, proc2.stderr + proc2.stdout
    rec = json.loads(proc2.stdout)["cards"][0]
    assert ".cns-local/private" in rec["path"]
    assert rec["visibility"] == "local_private"


# ---------------------------------------------------------------------------
# 2. Closed-epic avoidance
# ---------------------------------------------------------------------------


def test_auto_route_never_picks_complete_epic_and_prefers_active(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    epic_mod.init_epic(target / "specs" / "EPIC_002_ACT", "EPIC_002_ACT", "Active two", light=False, scope="Active scope")
    _set_epic_status(target / "specs" / "EPIC_001_PUB", "complete")

    for cmd in (("bug", "--title", "B"), ("card", "--title", "C"), ("new", "--title", "N")):
        proc, _ = _run(target, *cmd, "--json")
        assert proc.returncode == 0, proc.stderr + proc.stdout
        rec = json.loads(proc.stdout)["cards"][0]
        assert rec["epic"] == "EPIC_002_ACT", (cmd, rec)
        assert rec["auto_routed"] is True
    assert not list((target / "specs" / "EPIC_001_PUB" / "_cns" / "work").glob("*.md"))


def test_auto_route_falls_back_to_private_stream_then_errors_never_complete_epic(tmp_path: Path) -> None:
    target = _make_repo(tmp_path, with_private=True)
    _set_epic_status(target / "specs" / "EPIC_001_PUB", "complete")
    proc, _ = _run(target, "card", "--title", "To private", "--json")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    rec = json.loads(proc.stdout)["cards"][0]
    assert ".cns-local/private" in rec["path"] and rec["visibility"] == "local_private"

    bare = _make_repo(tmp_path, "bare", with_private=False)
    _set_epic_status(bare / "specs" / "EPIC_001_PUB", "complete")
    for cmd in ("bug", "card", "new"):
        proc2, _ = _run(bare, cmd, "--title", "Nowhere to go")
        assert proc2.returncode != 0
        assert "never auto-selected" in (proc2.stderr + proc2.stdout)
    assert not list((bare / "specs" / "EPIC_001_PUB" / "_cns" / "work").glob("*.md"))

    # An explicit --epic may still target a complete epic.
    proc3, _ = _run(bare, "bug", "--epic", "EPIC_001_PUB", "--title", "Explicit", "--json")
    assert proc3.returncode == 0, proc3.stderr + proc3.stdout
    assert json.loads(proc3.stdout)["cards"][0]["epic"] == "EPIC_001_PUB"


def test_auto_route_skips_non_active_statuses_and_complete_folders(tmp_path: Path) -> None:
    bare = _make_repo(tmp_path, "bare2", with_private=False)
    _set_epic_status(bare / "specs" / "EPIC_001_PUB", "superseded")
    epic_mod.init_epic(bare / "specs" / "COMPLETE" / "EPIC_003_OLD", "EPIC_003_OLD", "Old", light=False, scope="Old")
    proc, _ = _run(bare, "card", "--title", "x")
    assert proc.returncode != 0 and "never auto-selected" in (proc.stderr + proc.stdout)


def test_fast_file_default_in_custom_stream_without_stream_config(tmp_path: Path) -> None:
    bare = _make_repo(tmp_path, "bare3", with_private=False)
    _set_epic_status(bare / "specs" / "EPIC_001_PUB", "complete")
    custom = bare / "specs" / "streams" / "myideas" / "EPIC_777_CST"
    epic_mod.init_epic(custom, "EPIC_777_CST", "Custom stream epic", light=False, scope="Custom stream")
    proc, _ = _run(bare, "card", "--title", "Custom stream card", "--json")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    payload = json.loads(proc.stdout)
    assert payload["cards"][0]["epic"] == "EPIC_777_CST"
    assert payload["elapsed_ms"] < 1000
    assert payload["cards"][0]["fast_filed"] is True


# ---------------------------------------------------------------------------
# 3. Schema validation
# ---------------------------------------------------------------------------


def test_validate_accepts_fast_filed_and_source_repo_and_rejects_bad_values(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    src = _make_source_repo(tmp_path)
    proc, _ = _run(src, "card", "--repo", str(target), "--title", "Stamped", "--json")
    rec = json.loads(proc.stdout)["cards"][0]
    ep = epic_mod.load_epic(target / "specs" / "EPIC_001_PUB")
    assert epic_mod.validate(ep).errors == []

    card_path = Path(rec["abs_path"])
    text = card_path.read_text(encoding="utf-8")
    card_path.write_text(text.replace("fast_filed: true", "fast_filed: yes-please"), encoding="utf-8")
    errs = epic_mod.validate(ep).errors
    assert any("fast_filed" in e for e in errs)
    card_path.write_text(text.replace("source_repo: srcrepo", "source_repo: /Users/someone/secret-repo"), encoding="utf-8")
    errs = epic_mod.validate(ep).errors
    assert any("source_repo" in e for e in errs)
    card_path.write_text(text, encoding="utf-8")
    assert epic_mod.validate(ep).errors == []


# ---------------------------------------------------------------------------
# 4. Clearing: triage + promote
# ---------------------------------------------------------------------------


def test_triage_clears_fast_filed_via_acceptance_and_mark_triaged(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    proc, _ = _run(target, "card", "--epic", "EPIC_001_PUB", "--title", "Needs triage", "--json")
    cid = json.loads(proc.stdout)["cards"][0]["id"]
    work = target / "specs" / "EPIC_001_PUB" / "_cns" / "work" / f"{cid}.md"
    assert _card_meta(work)["fast_filed"] is True

    tri, _ = _run(
        target, "triage", cid, "--epic", "specs/EPIC_001_PUB",
        "--acceptance", "Observable outcome Y holds", "--owns-paths", "framework/foo.py", "--json",
    )
    assert tri.returncode == 0, tri.stderr + tri.stdout
    out = json.loads(tri.stdout)
    assert out["fast_filed_cleared"] is True and out["acceptance_filled"] is True
    card = epic_mod.parse_card(work)
    assert "fast_filed" not in card.meta
    assert card.lst("owns_paths") == ["framework/foo.py"]
    assert "Observable outcome Y holds" in card.body
    assert epic_mod.PLACEHOLDER_ACCEPTANCE not in card.body
    assert "triaged:" in card.body
    assert epic_mod.validate(epic_mod.load_epic(target / "specs" / "EPIC_001_PUB")).errors == []

    proc2, _ = _run(target, "card", "--epic", "EPIC_001_PUB", "--title", "Mark only", "--json")
    cid2 = json.loads(proc2.stdout)["cards"][0]["id"]
    tri2, _ = _run(target, "triage", cid2, "--epic", "specs/EPIC_001_PUB", "--mark-triaged")
    assert tri2.returncode == 0, tri2.stderr
    work2 = target / "specs" / "EPIC_001_PUB" / "_cns" / "work" / f"{cid2}.md"
    assert "fast_filed" not in _card_meta(work2)

    nothing, _ = _run(target, "triage", cid2, "--epic", "specs/EPIC_001_PUB")
    assert nothing.returncode != 0


def test_promote_clears_fast_filed_surfaces_reminder_and_carries_source_repo(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    src = _make_source_repo(tmp_path)
    epic_mod.init_epic(target / "specs" / "EPIC_002_DST", "EPIC_002_DST", "Destination", light=False, scope="Destination scope")
    proc, _ = _run(src, "card", "--repo", str(target), "--epic", "EPIC_001_PUB", "--title", "Promote me", "--json")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    cid = json.loads(proc.stdout)["cards"][0]["id"]

    dry, _ = _run(target, "promote", cid, "--from-epic", "EPIC_001_PUB", "--to-epic", "EPIC_002_DST", "--dry-run", "--json")
    assert json.loads(dry.stdout)["fast_filed_source"] is True

    text_run, _ = _run(target, "promote", cid, "--from-epic", "EPIC_001_PUB", "--to-epic", "EPIC_002_DST")
    assert text_run.returncode == 0, text_run.stderr + text_run.stdout
    assert "triage reminder:" in text_run.stdout

    src_card = epic_mod.parse_card(target / "specs" / "EPIC_001_PUB" / "_cns" / "work" / f"{cid}.md")
    assert src_card.status == "moved"
    assert "fast_filed" not in src_card.meta
    dest_cards, _ = epic_mod.load_cards(epic_mod.load_epic(target / "specs" / "EPIC_002_DST"))
    (dest_card,) = dest_cards.values()
    assert "fast_filed" not in dest_card.meta
    assert dest_card.meta.get("source_repo") == "srcrepo"


def test_promote_json_reports_cleared_stamp(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    epic_mod.init_epic(target / "specs" / "EPIC_002_DST", "EPIC_002_DST", "Destination", light=False, scope="Destination scope")
    proc, _ = _run(target, "card", "--epic", "EPIC_001_PUB", "--title", "Promote json", "--json")
    cid = json.loads(proc.stdout)["cards"][0]["id"]
    pr, _ = _run(target, "promote", cid, "--from-epic", "EPIC_001_PUB", "--to-epic", "EPIC_002_DST", "--json")
    res = json.loads(pr.stdout)
    assert res["fast_filed_cleared"] is True
    assert "Fast-filed" in res["triage_reminder"]


# ---------------------------------------------------------------------------
# 5. Surfaces: hygiene + dashboard snapshot
# ---------------------------------------------------------------------------


def test_backlog_hygiene_surfaces_fast_filed_cards(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    src = _make_source_repo(tmp_path)
    proc, _ = _run(src, "card", "--repo", str(target), "--epic", "EPIC_001_PUB", "--title", "Hygiene one", "--json")
    cid = json.loads(proc.stdout)["cards"][0]["id"]
    _run(target, "card", "--epic", "EPIC_001_PUB", "--title", "Hygiene full", "--acceptance", "Given X when Y then Z")

    rep = cns_hygiene.audit_backlog_hygiene(target)
    assert rep["summary"]["fast_filed_count"] == 1
    finding = next(f for f in rep["findings"] if f["code"] == "fast_filed_needs_triage")
    assert finding["card_id"] == cid and finding["source_repo"] == "srcrepo"
    assert "triage" in finding["recommendation"]
    row = next(r for r in rep["per_epic"] if r["epic"] == "EPIC_001_PUB")
    assert row["fast_filed_count"] == 1
    md = cns_hygiene.format_hygiene_markdown(rep)
    assert "Fast-filed · Needs Triage" in md and f"EPIC_001_PUB/{cid}" in md

    cli, _ = _run(target, "backlog", "hygiene", "--json")
    assert json.loads(cli.stdout)["summary"]["fast_filed_count"] == 1

    _run(target, "triage", cid, "--epic", "specs/EPIC_001_PUB", "--mark-triaged")
    rep2 = cns_hygiene.audit_backlog_hygiene(target)
    assert rep2["summary"]["fast_filed_count"] == 0
    assert not [f for f in rep2["findings"] if f["code"] == "fast_filed_needs_triage"]


def test_dashboard_snapshot_exposes_fast_filed_and_source_repo(tmp_path: Path) -> None:
    target = _make_repo(tmp_path)
    src = _make_source_repo(tmp_path)
    proc, _ = _run(src, "card", "--repo", str(target), "--epic", "EPIC_001_PUB", "--title", "Snap card", "--json")
    stamped = json.loads(proc.stdout)["cards"][0]["id"]
    proc2, _ = _run(target, "card", "--epic", "EPIC_001_PUB", "--title", "Snap full", "--acceptance", "done when green", "--json")
    full = json.loads(proc2.stdout)["cards"][0]["id"]

    streams_mod.clear_caches()
    state = streams_mod.collect_repo_snapshot(target, epic_mod=epic_mod)
    cards = {c["id"]: c for c in state["items"] if c.get("item_kind") == "card"}
    assert cards[stamped]["fast_filed"] is True and cards[stamped]["source_repo"] == "srcrepo"
    assert cards[full]["fast_filed"] is False and cards[full]["source_repo"] == ""


def test_dashboard_card_inspector_badge_is_localized_in_all_locales() -> None:
    assets = FRAMEWORK_DIR / "site_assets"
    app_js = (assets / "app.js").read_text(encoding="utf-8")
    assert 't("inspector.fast_filed_badge")' in app_js and "it.fast_filed" in app_js
    assert 't("inspector.source_repo_chip"' in app_js and "it.source_repo" in app_js
    locales = json.loads((assets / "i18n" / "locales.json").read_text(encoding="utf-8"))
    en = json.loads((assets / "i18n" / "en.json").read_text(encoding="utf-8"))
    assert en["inspector.fast_filed_badge"] == "Fast-filed · Needs Triage"
    for meta in locales:
        cat = json.loads((assets / "i18n" / f"{meta['code']}.json").read_text(encoding="utf-8"))
        for key in ("inspector.fast_filed_badge", "inspector.fast_filed_hint", "inspector.source_repo_chip"):
            assert cat.get(key, "").strip(), f"{meta['code']} missing {key}"
        assert "{repo}" in cat["inspector.source_repo_chip"]
        if meta["code"] != "en":
            assert cat["inspector.fast_filed_badge"] != en["inspector.fast_filed_badge"]


# ---------------------------------------------------------------------------
# 6. Docs / plugin parity for the 1-line cross-repo commands
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rel",
    [
        "plugins/antigravity-swarmcns/rules/AGENTS.md",
        "plugins/antigravity-swarmcns/skills/cns-bug/SKILL.md",
        "plugins/antigravity-swarmcns/skills/cns-card/SKILL.md",
        "instructions/CNS_AGENT_RULES.md",
    ],
)
def test_cross_repo_one_liners_documented(rel: str) -> None:
    text = (ROOT / rel).read_text(encoding="utf-8")
    assert ("cns bug --repo <path> --title" in text or "eos bug --repo <path> --title" in text), rel
    assert ("cns card --repo <path> --title" in text or "eos card --repo <path> --title" in text), rel
    assert "fast_filed" in text, rel


def test_cns_plan_skill_mentions_fast_filed_triage_and_plugin_copies_match() -> None:
    plan = (ROOT / "plugins/antigravity-swarmcns/skills/cns-plan/SKILL.md").read_text(encoding="utf-8")
    assert "fast_filed: true" in plan and "Fast-filed · Needs Triage" in plan
    for skill in ("cns-plan", "cns-bug", "cns-card"):
        a = (ROOT / "plugins/antigravity-swarmcns/skills" / skill / "SKILL.md").read_bytes()
        b = (ROOT / "plugins/agent-plugin/skills" / skill / "SKILL.md").read_bytes()
        assert a == b, f"{skill} skill copies drifted"
