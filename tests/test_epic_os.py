"""Tests for the example-project copy of the SwarmCNS tool (`framework/epic.py`).

Covers card schema validation, cycle detection, missing references, spec coverage,
ready-now, render determinism and staleness, brief assembly, status updates,
DECISIONS.md append-only checks against git, inventory id stability, migrate-check
and fact-diff, plus the reusable-and-self-maintaining additions: `init` and its
templates, the EPIC.md front-matter contract, `state` (the STATE.md auto section),
strict vs default currency checks, cross-epic `moved` cards, the safety-footer
checklist and the audit-driven warnings (prose dependencies, undefined gates,
STATE vs card status, LOG coverage, reason diversity, decision fields), and the
isolation of this copy from UPSTREAM (config, footer, environment variables, paths).
One test validates every real `_eos/` folder under `specs/IN-PROCESS/`, so an invalid
card or EPIC.md fails the suite; a stale `generated/` only warns, because agents
do not render (EOS contract §4, D-20261010-03).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1] / "framework"
PROJECT_ROOT = REPO_ROOT.parent.parent  # the example-project checkout
sys.path.insert(0, str(REPO_ROOT))

import cns_config  # noqa: E402
import epic as eos  # noqa: E402

skip_without_worktree = pytest.mark.skipif(
    not cns_config.worktree_enabled(),
    reason="worktree integration disabled in cns_repo_config.yaml",
)

DECISION = """## D-20261009-01 — Use cards for all work

- **Date/time (ET):** 2026-10-09 22:08
- **By:** Project Owner
- **Decision:** Every work item is a card.
- **Verbatim:** > "There's got to be a place that is the single canonical reference."
- **Rationale:** One home per kind of information.
- **Supersedes:** none
- **Source:** chat 22:08
"""

SPEC = """---
id: SPEC_998_TST
status: DRAFT
---

# SPEC_998_TST — demo

## 1. Background

## 2. Build the thing <!-- eos:work -->

### 2.1 Part one

## 3. Measure the thing

<!-- eos:work -->

## Phase 4: Ship
"""


EPIC_FM = """---
status: active
scope: "demo epic for the EOS tests"
supersedes: []
superseded_by: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md"]
---

"""
STATE_WITH_MARKERS = f"# state\n\nNarrative.\n\n{eos.STATE_AUTO_START}\n{eos.STATE_AUTO_END}\n"


def make_epic(tmp_path: Path, decisions: str = DECISION, with_spec: bool = True) -> eos.Epic:
    root = tmp_path / "EPIC_999_TST_DEMO"
    (root / "_eos" / "work").mkdir(parents=True)
    (root / "_eos" / "EPIC.md").write_text(
        EPIC_FM + "# charter\n\n## Standing rules\n\n- Rule one: commit early (D-20261009-01).\n\n## Specs\n", encoding="utf-8")
    (root / "_eos" / "DECISIONS.md").write_text("# decisions\n\n" + decisions, encoding="utf-8")
    (root / "_eos" / "STATE.md").write_text(STATE_WITH_MARKERS, encoding="utf-8")
    (root / "_eos" / "PLAN.md").write_text("# plan\n\n## Gates\n\n| Gate | Meaning |\n|---|---|\n| G-A | first |\n| G-B | second |\n", encoding="utf-8")
    if with_spec:
        (root / "SPEC_998_TST_DEMO.md").write_text(SPEC, encoding="utf-8")
    return eos.load_epic(root)


def make_basic_cards(epic: eos.Epic) -> None:
    eos.new_card(epic, "S1-01", "Build part one", "S1", lane="L1", gate="G-A", spec=["SPEC_998_TST §2.1"], decisions=["D-20261009-01"])
    eos.new_card(epic, "S1-02", "Measure", "S1", lane="L1", gate="G-A", depends_on=["S1-01"], spec=["SPEC_998_TST §3"])
    eos.new_card(epic, "S2-01", "Ship", "S2", lane="L2", stream="ship", gate="G-B", depends_on=["S1-02"], spec=["SPEC_998_TST §Phase 4"])
    eos.new_card(epic, "X-01", "Hygiene", "X", lane="L2", stream="ship")


def errors_matching(rep: eos.Report, needle: str) -> list[str]:
    return [e for e in rep.errors if needle in e]


def test_valid_epic_passes_after_render(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    assert errors_matching(eos.validate(epic, strict=True), "generated/LEDGER.md is missing")
    default = eos.validate(epic)  # agents do not render: missing or stale derived files only warn
    assert default.ok, default.errors
    assert [w for w in default.warnings if "generated/LEDGER.md is missing" in w]
    assert eos.main(["render", "--epic", str(epic.root)]) == 0
    rep = eos.validate(epic, strict=True)
    assert rep.ok, rep.errors
    assert not [w for w in rep.warnings if "generated/" in w or "auto section" in w]


def test_schema_validation_catches_bad_cards(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    eos.new_card(epic, "S1-01", "Fine", "S1")
    bad = epic.work / "S1-02.md"
    bad.write_text(
        "---\nid: S1-03\ntitle: \"\"\nstage: BADSTAGE\nstatus: finished\nlane: 3\ngate: null\nowner: null\n"
        "depends_on: S1-01\ndecisions: []\nspec: []\nevidence: []\ncreated: yesterday\nupdated: \"2026-10-09\"\nbogus: 1\n---\n\n# x\n\n## Scope\n",
        encoding="utf-8",
    )
    (epic.work / "Q-1.md").write_text("no front matter\n", encoding="utf-8")
    rep = eos.validate(epic)
    for needle in ("does not match the file name", "title must be", "stage 'BADSTAGE'", "status 'finished'", "'lane' must be",
                   "'depends_on' must be a list", "'created' must be", "unknown front-matter keys", "missing the '## Acceptance'",
                   "Q-1.md: no YAML front matter"):
        assert errors_matching(rep, needle), (needle, rep.errors)
    assert not [e for e in rep.errors if e.startswith("S1-01.md")]


def test_card_id_must_not_look_like_a_decision_id(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    with pytest.raises(eos.CnsError):
        eos.new_card(epic, "D-20261009-01", "Clash", "D")
    eos.new_card(epic, "D-01", "Legacy dropped row", "D")
    assert (epic.work / "D-01.md").exists()


def test_cycle_detection(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    eos.new_card(epic, "S1-01", "A", "S1", depends_on=["S1-03"])
    eos.new_card(epic, "S1-02", "B", "S1", depends_on=["S1-01"])
    eos.new_card(epic, "S1-03", "C", "S1", depends_on=["S1-02"])
    cards, _ = eos.load_cards(epic)
    cycles = eos.find_cycles(cards)
    assert len(cycles) == 1 and set(cycles[0]) == {"S1-01", "S1-02", "S1-03"}
    assert errors_matching(eos.validate(epic), "dependency cycle")
    assert "cycle present" in eos.render_dag(epic, cards)


def test_missing_references(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    eos.new_card(epic, "S1-01", "A", "S1", depends_on=["S1-99", "S1-01"], decisions=["D-20261009-07"],
                 spec=["SPEC_997_NOP §1", "SPEC_998_TST §42", "SPEC_998 §1"])
    rep = eos.validate(epic)
    assert errors_matching(rep, "depends_on 'S1-99' does not exist")
    assert errors_matching(rep, "depends on itself")
    assert errors_matching(rep, "decision 'D-20261009-07' not found")
    assert errors_matching(rep, "no spec or document named 'SPEC_997_NOP'")
    assert errors_matching(rep, "no heading for section '42'")
    assert not errors_matching(rep, "'SPEC_998 §1'")  # unambiguous prefix in the epic folder resolves


def test_spec_coverage_marks_and_front_matter(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    eos.new_card(epic, "S1-01", "Part one only", "S1", spec=["SPEC_998_TST §2.1"])
    rep = eos.validate(epic)
    assert errors_matching(rep, "section '§3' is marked as work but no card cites it")
    assert not errors_matching(rep, "section '§2'")  # a child-section citation covers the parent
    spec = epic.root / "SPEC_998_TST_DEMO.md"
    spec.write_text(SPEC.replace("status: DRAFT", "status: DRAFT\nwork_sections: [\"Phase 4\", \"§9\"]"), encoding="utf-8")
    rep = eos.validate(epic)
    assert errors_matching(rep, "section 'Phase 4: Ship' is marked as work")
    assert errors_matching(rep, "work_sections entry '§9' matches no heading")
    eos.new_card(epic, "S1-02", "Rest", "S1", spec=["SPEC_998_TST §3", "SPEC_998_TST §Phase 4"])
    assert not errors_matching(eos.validate(epic), "spec coverage")


def test_spec_coverage_order_is_deterministic_for_shared_file_names(tmp_path: Path) -> None:
    """Specs that share a file name in different folders sort by full path, whatever the hash seed."""
    epic = make_epic(tmp_path)
    for i, folder in enumerate(["round_c", "round_a", "round_b", "round_e", "round_d"]):
        (epic.root / folder).mkdir()
        (epic.root / folder / "PREREGISTRATION.md").write_text(f"# {folder}\n\n## 1. Question\n", encoding="utf-8")
        eos.new_card(epic, f"S1-{i + 1:02d}", folder, "S1", spec=[f"{folder}/PREREGISTRATION.md"])
    cards, _ = eos.load_cards(epic)
    rows, _ = eos.spec_coverage(epic, cards)
    shared = [str(r["path"]) for r in rows if r["path"].name == "PREREGISTRATION.md"]
    assert len(shared) == 5 and shared == sorted(shared)
    script = (
        "import sys; sys.path.insert(0, sys.argv[1]); import epic as eos; e = eos.load_epic(sys.argv[2]); "
        "c, _ = eos.load_cards(e); print([str(r['path']) for r in eos.spec_coverage(e, c)[0]]); "
        "print(eos.render_all(e)['LEDGER.md'])"
    )
    outs = set()
    for seed in ("0", "1", "2", "3", "4", "5", "6", "7"):
        env = {**__import__("os").environ, "PYTHONHASHSEED": seed}
        res = subprocess.run([sys.executable, "-c", script, str(REPO_ROOT), str(epic.root)],
                             capture_output=True, text=True, env=env, check=True)
        outs.add(res.stdout)
    assert len(outs) == 1


def test_done_card_with_open_dependency_needs_a_note(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    eos.new_card(epic, "S1-01", "A", "S1")
    eos.new_card(epic, "S1-02", "B", "S1", depends_on=["S1-01"])
    eos.set_status(epic, "S1-02", "done", "finished early")
    assert errors_matching(eos.validate(epic), "S1-02: is done but depends on open card S1-01")
    eos.set_status(epic, "S1-02", "done", "S1-01 is only a reporting step; not needed for this result")
    assert not errors_matching(eos.validate(epic), "is done but depends on open card")


def test_ready_now(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    cards, _ = eos.load_cards(epic)
    assert [c.id for c in eos.ready_cards(cards)] == ["S1-01", "X-01"]
    eos.set_status(epic, "S1-01", "done", "built")
    cards, _ = eos.load_cards(epic)
    assert [c.id for c in eos.ready_cards(cards)] == ["S1-02", "X-01"]
    assert [c.id for c in eos.ready_cards(cards, lane="L2")] == ["X-01"]
    assert [c.id for c in eos.ready_cards(cards, stream="ship")] == ["X-01"]
    eos.set_status(epic, "S1-02", "in_progress", "started")
    cards, _ = eos.load_cards(epic)
    assert [c.id for c in eos.ready_cards(cards)] == ["X-01"]


def test_render_is_deterministic_and_validate_catches_stale(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    first = eos.render_all(epic)
    second = eos.render_all(epic)
    assert first == second
    ledger, dag = first["LEDGER.md"], first["DAG.md"]
    assert "| [S1-01](../work/S1-01.md) | Build part one | todo |" in ledger
    assert "SPEC_998_TST: 0 of 3 done" in ledger
    assert "| ship |" in ledger  # stream counts table
    assert "### Lane L1" in dag and "#### Stream ship" in dag
    assert "Longest open chain (2 cards): S1-01 (todo) → S1-02 (todo)" in dag
    assert "S1_01 --> S1_02" in dag and "```mermaid" in dag
    assert eos.main(["render", "--epic", str(epic.root)]) == 0
    assert eos.validate(epic, strict=True).ok
    eos.set_status(epic, "S1-01", "done", "built")
    assert errors_matching(eos.validate(epic, strict=True), "generated/LEDGER.md is stale")
    assert eos.validate(epic).ok and [w for w in eos.validate(epic).warnings if "generated/LEDGER.md is stale" in w]
    assert eos.main(["validate", "--epic", str(epic.root)]) == 0
    assert eos.main(["validate", "--epic", str(epic.root), "--strict"]) == 1
    assert eos.main(["render", "--epic", str(epic.root)]) == 0
    assert eos.validate(epic, strict=True).ok


def test_status_updates_front_matter_and_history(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    eos.new_card(epic, "S1-01", "A", "S1")
    eos.set_status(epic, "S1-01", "blocked", "waiting on the 8-K")
    text = (epic.work / "S1-01.md").read_text(encoding="utf-8")
    card = eos.parse_card(epic.work / "S1-01.md")
    assert card.status == "blocked"
    history = eos.section_text(text, "History") or ""
    assert history.count("\n- ") == 1 and "status todo → blocked. waiting on the 8-K" in history
    assert text.index("waiting on the 8-K") < text.index("## Remaining")
    with pytest.raises(eos.CnsError):
        eos.set_status(epic, "S1-01", "finished", "x")
    with pytest.raises(eos.CnsError):
        eos.set_status(epic, "S1-01", "done", "  ")




def test_template_placeholders_warn(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    eos.new_card(epic, "S1-01", "A", "S1", scope="Build the widget per SPEC_998_TST §2.")
    rep = eos.validate(epic)
    assert "S1-01: '## Acceptance' still holds the template placeholder" in rep.warnings
    assert not [w for w in rep.warnings if "'## Scope'" in w]


def test_brief_warns_when_standing_rules_are_only_template(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    (epic.eos / "EPIC.md").write_text("# c\n\n## Standing rules\n\n<!-- hint -->\n\n## Specs\n", encoding="utf-8")
    eos.new_card(epic, "S1-01", "A", "S1")
    assert "WARNING: EPIC.md has no 'Standing rules' section" in eos.build_brief(epic, "S1-01")


def test_decision_format_checks(tmp_path: Path) -> None:
    bad = DECISION + "\n## D-20261009-01 — duplicate\n\n- **By:** Project Owner\n\n## D-2026-bad — malformed\n\n## D-20261009-02 — later\n" + \
        DECISION.split("\n", 1)[1].replace("Supersedes:** none", "Supersedes:** D-20261009-05")
    epic = make_epic(tmp_path, bad)
    rep = eos.validate(epic)
    assert errors_matching(rep, "duplicate decision id D-20261009-01")
    assert errors_matching(rep, "malformed decision heading")
    assert errors_matching(rep, "supersedes unknown decision D-20261009-05")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=cwd, check=True, capture_output=True)


def test_decisions_append_only_against_git_head(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    dec = epic.eos / "DECISIONS.md"
    original = dec.read_text(encoding="utf-8")
    assert not errors_matching(eos.validate(epic), "DECISIONS.md")

    dec.write_text(original.replace("Every work item is a card.", "Most work items are cards."), encoding="utf-8")
    assert errors_matching(eos.validate(epic), "D-20261009-01 was edited since HEAD")

    superseding = DECISION.replace("D-20261009-01 — Use cards for all work", "D-20261010-01 — Cards, revised").replace(
        "Supersedes:** none", "Supersedes:** D-20261009-01")
    dec.write_text(original.replace("Every work item is a card.", "Every work item is a card. (Superseded by D-20261010-01.)") + "\n" + superseding, encoding="utf-8")
    assert not errors_matching(eos.validate(epic), "DECISIONS.md")

    dec.write_text("# decisions\n\n", encoding="utf-8")
    assert errors_matching(eos.validate(epic), "was removed (append-only)")

    dec.write_text("# decisions\n\n" + superseding.replace("Supersedes:** D-20261009-01", "Supersedes:** none") + "\n" + DECISION, encoding="utf-8")
    assert errors_matching(eos.validate(epic), "new entries must be appended after all existing entries")


def test_decision_annotation_fields_may_be_added_or_changed_on_a_committed_decision(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    dec = epic.eos / "DECISIONS.md"
    original = dec.read_text(encoding="utf-8")
    # added: the three fields, in the mixed spellings the board uses, one with an indented continuation line
    added = original.replace(
        "- **Source:** chat 22:08\n",
        "- **Source:** chat 22:08\n- **standing:** true\n- **Amends:** D-20261009-01 (a limit only;\n  the rule itself stands)\n- **reviewed_by_owner:** yes\n")
    assert added != original
    dec.write_text(added, encoding="utf-8")
    assert not errors_matching(eos.validate(epic), "DECISIONS.md")
    # changed after being committed with the fields present
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "annotated")
    dec.write_text(added.replace("**standing:** true", "**standing:** false").replace("reviewed_by_owner:** yes", "reviewed_by_owner:** no")
                   .replace("(a limit only;\n  the rule itself stands)", "(a different limit)"), encoding="utf-8")
    assert not errors_matching(eos.validate(epic), "DECISIONS.md")
    # removed again
    dec.write_text(original, encoding="utf-8")
    assert not errors_matching(eos.validate(epic), "DECISIONS.md")


def test_decision_body_change_still_fails_even_with_annotation_changes(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    dec = epic.eos / "DECISIONS.md"
    original = dec.read_text(encoding="utf-8")
    annotated = original.replace("- **Source:** chat 22:08\n", "- **Source:** chat 22:08\n- **standing:** true\n")
    for old, new in (("Every work item is a card.", "Most work items are cards."),
                     ("One home per kind of information.", "Two homes."),
                     ("**Source:** chat 22:08", "**Source:** chat 22:09"),
                     ("**By:** Project Owner", "**By:** the orchestrator")):
        dec.write_text(annotated.replace(old, new), encoding="utf-8")
        assert errors_matching(eos.validate(epic), "D-20261009-01 was edited since HEAD"), old
    # a line that only looks like an annotation inside a code fence is body text
    fenced = original.replace("- **Source:** chat 22:08\n", "- **Source:** chat 22:08\n\n```\n- **standing:** true\n```\n")
    dec.write_text(fenced, encoding="utf-8")
    assert errors_matching(eos.validate(epic), "D-20261009-01 was edited since HEAD")


def test_state_line_soft_threshold_does_not_warn_at_threshold(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    (epic.eos / "STATE.md").write_text(
        "\n".join(f"line {i}" for i in range(eos.STATE_SOFT_LINE_WARNING_THRESHOLD)) + "\n",
        encoding="utf-8",
    )
    rep = eos.validate(epic)
    assert not errors_matching(rep, "STATE.md has")
    assert not [w for w in rep.warnings if "STATE.md has" in w and "(soft threshold" in w]


def test_state_line_soft_threshold_warns_above_threshold(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    line_count = eos.STATE_SOFT_LINE_WARNING_THRESHOLD + 1
    (epic.eos / "STATE.md").write_text(
        "\n".join(f"line {i}" for i in range(line_count)) + "\n",
        encoding="utf-8",
    )
    rep = eos.validate(epic)
    assert not errors_matching(rep, f"STATE.md has {line_count} lines")
    assert any(
        f"STATE.md has {line_count} lines (soft threshold {eos.STATE_SOFT_LINE_WARNING_THRESHOLD})" in warning
        and "rewrite rather than append" in warning
        and "history to LOG/" in warning
        for warning in rep.warnings
    )


def test_state_line_soft_threshold_remains_warning_in_strict_mode(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    assert eos.main(["render", "--epic", str(epic.root)]) == 0
    line_count = eos.STATE_SOFT_LINE_WARNING_THRESHOLD + 1
    (epic.eos / "STATE.md").write_text(
        "\n".join(f"line {i}" for i in range(line_count)) + "\n",
        encoding="utf-8",
    )
    rep = eos.validate(epic, strict=True)
    assert rep.ok
    assert not errors_matching(rep, f"STATE.md has {line_count} lines")
    assert any(f"STATE.md has {line_count} lines" in warning for warning in rep.warnings)


SOURCE_MD = """---
status: active
scope: "demo"
---

# Ledger

Intro prose.

| Id | Item | Status |
|---|---|---|
| S1-01 | First item, commit `abc1234def` | todo |
| S1-02 | Second item, $2,000 cap, 12 agents | done |

## Log

**22:15 E2 done** (`f5d1da5cb`): built things. Project Owner: "make it the single canonical reference please".
- detail line under the entry

**22:30 Second entry** with path `scripts/epic.py`.

```
| not | a table row |
**23:00 not an entry**
```
"""


def make_source(tmp_path: Path, text: str = SOURCE_MD) -> Path:
    src = tmp_path / "OLD_LEDGER.md"
    src.write_text(text, encoding="utf-8")
    return src


def test_inventory_is_stable_and_atomic(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    src = make_source(tmp_path)
    inv1 = eos.build_inventory(epic, [str(src)])
    inv2 = eos.build_inventory(epic, [str(src)])
    assert inv1 == inv2
    ids = [it["id"] for it in inv1["items"]]
    assert len(ids) == len(set(ids))
    by_id = {it["id"]: it for it in inv1["items"]}
    assert "OLD_LEDGER:front_matter_field:front-matter.status" in by_id
    assert "OLD_LEDGER:table_row:S1-01" in by_id and "OLD_LEDGER:table_row:S1-02" in by_id
    assert by_id["OLD_LEDGER:table_row:S1-01"]["columns"] == ["Id", "Item", "Status"]
    dated = [it for it in inv1["items"] if it["kind"] == "dated_entry"]
    assert [d["stamp"] for d in dated] == ["22:15", "22:30"]
    assert "detail line under the entry" in dated[0]["text"]
    assert dated[1]["line_end"] > dated[1]["line_start"]  # the fenced block belongs to the second entry
    assert not any("not a table row" in it["text"] for it in inv1["items"] if it["kind"] == "table_row")
    row = by_id["OLD_LEDGER:table_row:S1-02"]
    # Editing one row changes only that row's hash; every id stays the same.
    make_source(tmp_path, SOURCE_MD.replace("First item", "First item (edited)"))
    inv3 = eos.build_inventory(epic, [str(src)])
    assert [it["id"] for it in inv3["items"]] == ids
    by_id3 = {it["id"]: it for it in inv3["items"]}
    assert by_id3["OLD_LEDGER:table_row:S1-02"]["sha256"] == row["sha256"]
    assert by_id3["OLD_LEDGER:table_row:S1-01"]["sha256"] != by_id["OLD_LEDGER:table_row:S1-01"]["sha256"]
    path, count = eos.write_inventory(epic, [str(src)])
    assert count == len(ids) and json.loads(path.read_text(encoding="utf-8"))["items"][0]["id"] == ids[0]


def test_migrate_check(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    src = make_source(tmp_path)
    eos.write_inventory(epic, [str(src)])
    eos.new_card(epic, "S1-01", "First item", "S1")
    (epic.eos / "LOG").mkdir()
    (epic.eos / "LOG" / "2026-10-09.md").write_text("# Oct 9\n\n## 22:15 E2 done\n", encoding="utf-8")
    items = [it["id"] for it in eos.load_inventory(epic)["items"]]
    mapping = epic.migration / "MAPPING.csv"

    def write_rows(rows: list[tuple[str, str, str]]) -> None:
        mapping.write_text("item_id,destination,reason\n" + "".join(f"{a},{b},{c}\n" for a, b, c in rows), encoding="utf-8")

    full = []
    for iid in items:
        if iid.endswith("table_row:S1-01"):
            full.append((iid, "S1-01", ""))
        elif ":dated_entry:" in iid:
            full.append((iid, "LOG/2026-10-09.md;D-20261009-01", ""))
        elif iid.endswith(":section:Ledger"):
            full.append((iid, "PLAN.md#Gates", ""))
        else:
            full.append((iid, eos.ARCHIVED, "superseded by the cards"))
    write_rows(full)
    rep = eos.migrate_check(epic)
    assert rep.ok, rep.errors

    write_rows(full[1:])
    assert errors_matching(eos.migrate_check(epic), f"unmapped inventory item {full[0][0]}")

    broken = list(full)
    broken[0] = (full[0][0], eos.ARCHIVED, "")
    broken.append(("OLD_LEDGER:table_row:NOPE", "S1-01", ""))
    broken.append((full[1][0], "S1-77;PLAN.md#Nowhere;wiki:foo", ""))
    write_rows(broken)
    rep = eos.migrate_check(epic)
    assert errors_matching(rep, "archived-not-carried without a reason")
    assert errors_matching(rep, "unknown item id 'OLD_LEDGER:table_row:NOPE'")
    assert errors_matching(rep, "card S1-77 not in work/")
    assert errors_matching(rep, "has no heading matching 'Nowhere'")
    assert errors_matching(rep, "unrecognised destination 'wiki:foo'")

    write_rows(full)
    make_source(tmp_path, SOURCE_MD + "\nnew line\n")
    assert errors_matching(eos.migrate_check(epic), "changed since the inventory")


def test_fact_diff_catches_missing_sha(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    src = make_source(tmp_path)
    eos.write_inventory(epic, [str(src)])
    out, stats, missing = eos.fact_diff(epic, None, None)
    report = out.read_text(encoding="utf-8")
    assert missing > 0
    assert "`f5d1da5cb`" in report and "`abc1234def`" in report
    assert "make it the single canonical reference please" in report
    assert stats["money"]["missing"] == 1 and stats["count"]["missing"] == 1  # $2,000 and 12 agents
    assert "`S1-01`" in report and "`scripts/epic.py`" in report
    # Carry everything except one SHA into the destination.
    (epic.eos / "LOG").mkdir()
    (epic.eos / "LOG" / "2026-10-09.md").write_text(
        "S1-01 S1-02 `abc1234def` $2,000 12 agents scripts/epic.py "
        "Project Owner: \u201cmake it the single canonical reference please\u201d\n", encoding="utf-8")
    out, stats, missing = eos.fact_diff(epic, [str(src)], [str(epic.eos)])
    report = out.read_text(encoding="utf-8")
    assert missing == 1 and "`f5d1da5cb`" in report and stats["hex_id"]["missing"] == 1
    (epic.migration / "FACT_EXPLAINED.csv").write_text("kind,fact,reason\nhex_id,f5d1da5cb,commit superseded by a rebase\n", encoding="utf-8")
    _out, stats, missing = eos.fact_diff(epic, None, None)
    assert missing == 0 and stats["hex_id"]["explained"] == 1
    assert eos.main(["fact-diff", "--epic", str(epic.root)]) == 0


def test_fact_extraction_kinds() -> None:
    text = ("Agent 7cdf979b-698b-4aac-8e7e-e2d871b0832b and e47b226a; commit f53080060; hash " + "ab" * 32 + "; "
            "S3-10, X-60, Z-13 and D-01 but not D-20261009-01 as a card; costs $1.5k and £292m; 8,795 rows; 20.8x; "
            "file EPIC_999_TST_WORK_LEDGER.md and example/jobs/job_holds.py; date 20261009 is not a sha")
    facts = {(k, f) for k, f, _ in eos.extract_facts(text)}
    assert ("uuid", "7cdf979b-698b-4aac-8e7e-e2d871b0832b") in facts
    assert ("hex_id", "e47b226a") in facts and ("hex_id", "f53080060") in facts
    assert ("sha256", "ab" * 32) in facts and ("hex_id", "ab" * 32) not in facts
    assert {("card_id", x) for x in ("S3-10", "X-60", "Z-13", "D-01")} <= facts
    assert ("decision_id", "D-20261009-01") in facts and ("card_id", "D-20") not in facts
    assert ("money", "$1.5k") in facts and ("money", "£292m") in facts
    assert ("count", "8795 rows") in facts and ("count", "20.8 x") in facts
    assert ("filename", "EPIC_999_TST_WORK_LEDGER.md") in facts and ("path", "example/jobs/job_holds.py") in facts
    assert not any(f == "20261009" for _k, f in facts)
    assert not any(k == "hex_id" and f.startswith("7cdf979b") for k, f in facts)


def test_cli_new_status_ready(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    epic = make_epic(tmp_path)
    e = str(epic.eos)
    assert eos.main(["new", "S1-01", "--epic", e, "--title", "A", "--stage", "S1", "--lane", "L1",
                     "--spec", "SPEC_998_TST §2", "SPEC_998_TST §3"]) == 0
    assert eos.main(["new", "S1-02", "--epic", e, "--title", "B", "--stage", "S1", "--depends-on", "S1-01"]) == 0
    assert eos.main(["new", "S1-01", "--epic", e, "--title", "dup", "--stage", "S1"]) == 1
    assert eos.main(["status", "S1-01", "done", "--epic", e, "--note", "built"]) == 0
    capsys.readouterr()
    assert eos.main(["ready", "--epic", e]) == 0
    assert capsys.readouterr().out.startswith("S1-02\t")
    assert eos.main(["render", "--epic", e]) == 0
    assert eos.main(["validate", "--epic", e]) == 0
    assert eos.main(["brief", "S1-02", "--epic", e, "--out", str(tmp_path / "b.md")]) == 0
    assert (tmp_path / "b.md").read_text(encoding="utf-8").startswith("# Agent brief — S1-02")
    assert eos.main(["validate", "--epic", str(tmp_path)]) == 1  # no _eos/ here


# ---------------------------------------------------------------------------
# init and the templates
# ---------------------------------------------------------------------------


def test_init_full_bootstraps_a_clean_epic(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = tmp_path / "EPIC_912_XYZ_NEW_THING"
    root.mkdir()
    assert eos.main(["init", "--epic", str(root), "--id", "EPIC_912_XYZ", "--title", 'The "new" thing', "--scope", "Owns the new thing"]) == 0
    out = capsys.readouterr().out
    assert "(full)" in out and "STATE.md" in out
    names = sorted(p.relative_to(root / "_cns").as_posix() for p in (root / "_cns").rglob("*") if p.is_file())
    assert {"EPIC.md", "DECISIONS.md", "PLAN.md", "STATE.md", "README.md", "work/.gitkeep", "generated/LEDGER.md", "generated/DAG.md"} <= set(names)
    assert any(n.startswith("LOG/20") for n in names)
    fm, _body, _n = eos.split_front_matter((root / "_cns" / "EPIC.md").read_text(encoding="utf-8"))
    assert fm is not None
    meta = yaml.safe_load(fm)
    assert meta["id"] == "EPIC_912_XYZ" and meta["title"] == 'The "new" thing' and meta["scope"] == "Owns the new thing"
    assert meta["status"] == "active" and meta["tracked_by"] == ["_cns/STATE.md"] and meta["supersedes"] == [] and meta["superseded_by"] == []
    assert "STATE.md" in " ".join(meta["open_items"])
    for t in sorted(p.name for p in (root / "_cns").rglob("*.md")):
        assert "{{" not in (next((root / "_cns").rglob(t))).read_text(encoding="utf-8"), t
    # A fresh epic validates with no errors, and strictly clean except for the template's standing-rules hint.
    epic = eos.load_epic(root)
    rep = eos.validate(epic, strict=True)
    assert rep.ok and not rep.warnings, (rep.errors, rep.warnings)
    state = (root / "_cns" / "STATE.md").read_text(encoding="utf-8")
    assert eos.STATE_AUTO_START in state and "### Cards by status" in state
    # Cards can be added straight away, and the brief warns until the standing rules are written.
    eos.new_card(epic, "S1-01", "First", "S1")
    assert "WARNING: EPIC.md has no 'Standing rules' section" in eos.build_brief(epic, "S1-01")


def test_init_light_has_only_the_four_things(tmp_path: Path) -> None:
    root = tmp_path / "EPIC_913_LGT_SMALL"
    written = eos.init_epic(root, "EPIC_913_LGT", "Small epic", light=True)
    names = sorted(p.relative_to(root / "_cns").as_posix() for p in written)
    assert names == ["DECISIONS.md", "EPIC.md", "STATE.md", "work/.gitkeep"]
    assert not (root / "_cns" / "PLAN.md").exists() and not (root / "_cns" / "LOG").exists() and not (root / "_cns" / "generated").exists()
    rep = eos.validate(eos.load_epic(root), strict=True)
    assert rep.ok, rep.errors
    assert [w for w in rep.warnings if "PLAN.md is missing" in w]  # light epics accept the warning
    assert eos.STATE_AUTO_START in (root / "_cns" / "STATE.md").read_text(encoding="utf-8")


STATE_CONVENTION_HEADINGS = ("## Orchestrator notes", "## Running agents", "## PROD", "## Generated from the cards (`epic.py state`)",
                             "## Open questions for Project Owner", "## Next dispatches and deploys")




def _status_subparser() -> argparse.ArgumentParser:
    sub = next(a for a in eos.build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    return sub.choices["status"]


def test_init_refuses_existing_and_never_overwrites(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = tmp_path / "EPIC_914_REF_EXISTING"
    (root / "_eos").mkdir(parents=True)
    keep = root / "_eos" / "STATE.md"
    keep.write_text("precious\n", encoding="utf-8")
    with pytest.raises(eos.CnsError, match="already exists"):
        eos.init_epic(root, "EPIC_914_REF", "x")
    assert keep.read_text(encoding="utf-8") == "precious\n" and [p.name for p in (root / "_eos").iterdir()] == ["STATE.md"]
    capsys.readouterr()
    assert eos.main(["init", "--epic", str(root), "--id", "EPIC_914_REF", "--title", "x"]) == 1
    assert "never overwrites" in capsys.readouterr().err
    # Re-running init on a fresh epic is refused the second time too.
    fresh = tmp_path / "EPIC_915_TWO_TWICE"
    eos.init_epic(fresh, "EPIC_915_TWO", "Once")
    before = (fresh / "_cns" / "EPIC.md").read_text(encoding="utf-8")
    with pytest.raises(eos.CnsError):
        eos.init_epic(fresh, "EPIC_915_TWO", "Twice", light=True)
    assert (fresh / "_cns" / "EPIC.md").read_text(encoding="utf-8") == before


def test_init_validates_its_arguments(tmp_path: Path) -> None:
    with pytest.raises(eos.CnsError, match="not an epic id"):
        eos.init_epic(tmp_path / "EPIC_1_AB", "EPIC_1_AB", "x")
    with pytest.raises(eos.CnsError, match="--title"):
        eos.init_epic(tmp_path / "EPIC_916_ABC_X", "EPIC_916_ABC", "  ")
    with pytest.raises(eos.CnsError, match="named"):
        eos.init_epic(tmp_path / "SOME_OTHER_FOLDER", "EPIC_916_ABC", "x")
    assert not (tmp_path / "SOME_OTHER_FOLDER").exists() and not (tmp_path / "EPIC_916_ABC_X").exists()


# ---------------------------------------------------------------------------
# EPIC.md front matter contract
# ---------------------------------------------------------------------------


def _set_epic_md(epic: eos.Epic, text: str) -> None:
    (epic.eos / "EPIC.md").write_text(text, encoding="utf-8")


def test_epic_front_matter_contract(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    assert eos.check_epic_front_matter(epic) == []
    body = "\n# charter\n\n## Standing rules\n\n- r\n"

    def errs(front: str) -> list[str]:
        _set_epic_md(epic, front + body)
        return eos.check_epic_front_matter(epic)

    good = EPIC_FM.rstrip("\n")
    _set_epic_md(epic, "# charter only\n")
    assert any("no YAML front matter" in e for e in eos.check_epic_front_matter(epic))
    assert any("status 'draft'" in e for e in errs(good.replace("status: active", "status: draft")))
    assert any("needs a one-line 'scope'" in e for e in errs(good.replace('scope: "demo epic for the EOS tests"', 'scope: ""')))
    assert any("missing 'tracked_by'" in e for e in errs(good.replace('tracked_by: ["_eos/STATE.md"]\n', "")))
    assert any("'open_items' must be a list" in e for e in errs(good.replace('open_items: ["execution state: see _eos/STATE.md"]', "open_items: work remains")))
    # The failure that prompted this: open_items with no tracked_by is an orphaned open item in the work-tracking map.
    orphan = good.replace('tracked_by: ["_eos/STATE.md"]', "tracked_by: []")
    found = errs(orphan)
    assert any("open_items but no tracked_by" in e and "orphaned open item" in e for e in found)
    assert any("active epic needs a tracked_by" in e for e in found)
    closed = orphan.replace('open_items: ["execution state: see _eos/STATE.md"]', 'open_items: ["none"]').replace("status: active", "status: complete")
    assert errs(closed) == []
    assert any("superseded needs a non-empty superseded_by" in e for e in errs(closed.replace("status: complete", "status: superseded")))
    assert any("does not match the epic folder" in e for e in errs(good.replace("status: active", "id: EPIC_111_NOP\nstatus: active")))
    assert errs(good.replace("status: active", "id: EPIC_999_TST\nstatus: active")) == []
    # It is part of validate: a bad EPIC.md fails the epic.
    _set_epic_md(epic, "# no front matter\n")
    assert errors_matching(eos.validate(epic), "EPIC.md: no YAML front matter")


# ---------------------------------------------------------------------------
# state: the STATE.md auto section
# ---------------------------------------------------------------------------

PLAN_FIXED = """# plan

## Gates

| Gate | Meaning |
|---|---|
| G-A | first |
| G-B | second |

## Fixed times (the only times in this plan)

| Item | Time | Rule |
|---|---|---|
| Monday order | **Mon Oct 12, 09:30 ET** | first the wave, then the hotfix |
| Old push | Fri Oct 9 09:40 ET (done) | kept for the record |
| Next release | Proposed **Tue Oct 13**; must ship by about Oct 16 | tail top-up |
| ISO item | 2026-11-02 | y |
| Daily chain | 17:00 ET | recurring |

## Other
"""


def test_parse_fixed_times_and_days() -> None:
    today = date(2026, 10, 10)
    assert eos.parse_day("**Mon Oct 12, 09:30 ET**", today) == date(2026, 10, 12)
    assert eos.parse_day("Proposed **Tue Oct 13**; must ship by about Oct 16", today) == date(2026, 10, 13)
    assert eos.parse_day("12 October 2027", today) == date(2027, 10, 12)
    assert eos.parse_day("2026-11-02", today) == date(2026, 11, 2)
    assert eos.parse_day("09:30–15:30 ET on a weekday", today) is None
    assert eos.parse_day("Jan 5", date(2026, 12, 20)) == date(2027, 1, 5)  # more than half a year back means next year
    assert eos.parse_day("Feb 30", today) is None
    rows = eos.parse_fixed_times(PLAN_FIXED, today)
    assert rows is not None and [r.item for r in rows] == ["Monday order", "Old push", "Next release", "ISO item", "Daily chain"]
    assert [r.done for r in rows] == [False, True, False, False, False]
    assert [r.day for r in rows][:2] == [date(2026, 10, 12), date(2026, 10, 9)] and rows[-1].day is None
    assert eos.parse_fixed_times("# plan\n\n## Gates\n", today) is None


def test_state_auto_section_content_and_update(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    (epic.eos / "PLAN.md").write_text(PLAN_FIXED, encoding="utf-8")
    eos.new_card(epic, "S1-01", "Build the engine", "S1", lane="L1", gate="G-A", owner="E1")
    eos.new_card(epic, "S1-02", "Measure the engine", "S1", gate="G-A", depends_on=["S1-01"])
    eos.new_card(epic, "S1-03", "Wait for the vendor", "S1", gate="G-B")
    eos.new_card(epic, "S1-04", "Ask Project Owner", "S1")
    eos.new_card(epic, "X-01", "Hygiene", "X")
    eos.new_card(epic, "X-02", "Old idea", "X")
    eos.set_status(epic, "S1-01", "in_progress", "started", agent="agent-uuid-1", worktree="/wt/engine", branch="build/engine", started="2026-10-10 07:51")
    eos.set_status(epic, "S1-03", "blocked", "waiting on the vendor's 8-K")
    eos.set_status(epic, "S1-04", "todo", "needs a ruling", awaiting="project owner", question="Adopt A or B?")
    eos.set_status(epic, "X-02", "dropped", "superseded")
    cards, _ = eos.load_cards(epic)
    auto = eos.render_state_auto(epic, cards, today=date(2026, 10, 10))
    assert "todo **3** · in progress **1** · blocked **1** · done **0** · deferred **0** · dropped **1** · total **6**" in auto
    assert "moved" not in auto.split("### In progress")[0]  # the moved column only appears once something moved
    assert "| S1-01 | Build the engine | E1 | agent-uuid-1 | /wt/engine · build/engine | 2026-10-10 07:51 |" in auto
    assert "- **S1-03** — Wait for the vendor — why: waiting on the vendor's 8-K" in auto
    assert "### Awaiting Project Owner (1)" in auto and "- **S1-04** — Ask Project Owner: Adopt A or B?" in auto
    assert "### Ready now: 2 cards" in auto  # S1-04 and X-01; S1-02 waits on S1-01, S1-03 is blocked, S1-01 is in progress
    assert "- (no gate): 2 — S1-04, X-01" in auto
    assert "- 2026-10-12 — Monday order: Mon Oct 12, 09:30 ET" in auto and "- 2026-10-13 — Next release:" in auto and "- 2026-11-02 — ISO item: 2026-11-02" in auto
    assert "Old push" not in auto  # done and in the past
    assert "1 rows have no date" in auto

    state = epic.eos / "STATE.md"
    narrative = "# state\n\nMy narrative: R05 shipped; see S1-01.\n\n## Notes\n\nMore words.\n\n" + eos.STATE_AUTO_START + "\nold stuff\n" + eos.STATE_AUTO_END + "\n\n## Tail\n\nTail narrative.\n"
    state.write_text(narrative, encoding="utf-8")
    path, changed = eos.update_state(epic, today=date(2026, 10, 10))
    text = state.read_text(encoding="utf-8")
    assert changed and path == state
    assert text.startswith("# state\n\nMy narrative: R05 shipped; see S1-01.\n\n## Notes\n\nMore words.\n\n")
    assert text.endswith(eos.STATE_AUTO_END + "\n\n## Tail\n\nTail narrative.\n") and "old stuff" not in text
    assert "### In progress (1)" in text
    assert eos.update_state(epic, today=date(2026, 10, 10)) == (state, False)  # idempotent
    # The CLI: --print leaves the file alone; render writes generated/ and the auto section.
    before = state.read_text(encoding="utf-8")
    assert eos.main(["state", "--epic", str(epic.root), "--print"]) == 0
    assert "### Cards by status" in capsys.readouterr().out and state.read_text(encoding="utf-8") == before
    eos.set_status(epic, "S1-01", "done", "built")
    assert eos.main(["render", "--epic", str(epic.root)]) == 0
    assert "done **1**" in state.read_text(encoding="utf-8") and (epic.generated / "LEDGER.md").exists()
    assert eos.validate(epic, strict=True).ok


def test_state_markers_are_required_and_exact(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    state = epic.eos / "STATE.md"
    state.write_text("# state\n\nno markers\n", encoding="utf-8")
    with pytest.raises(eos.CnsError, match="no eos:auto markers"):
        eos.update_state(epic)
    assert eos.main(["state", "--epic", str(epic.root)]) == 1
    assert "eos:auto" in capsys.readouterr().err
    assert eos.main(["render", "--epic", str(epic.root)]) == 0  # render skips STATE.md rather than failing
    assert "skipped STATE.md" in capsys.readouterr().out and state.read_text(encoding="utf-8") == "# state\n\nno markers\n"
    assert [w for w in eos.validate(epic).warnings if "no 'eos:auto' markers" in w]
    for bad in (f"{eos.STATE_AUTO_START}\n", f"{eos.STATE_AUTO_END}\n{eos.STATE_AUTO_START}\n",
                f"{eos.STATE_AUTO_START}\n{eos.STATE_AUTO_END}\n{eos.STATE_AUTO_START}\n{eos.STATE_AUTO_END}\n"):
        state.write_text("# s\n" + bad, encoding="utf-8")
        with pytest.raises(eos.CnsError):
            eos.update_state(epic)
        assert errors_matching(eos.validate(epic), "STATE.md:")


def test_validate_flags_a_stale_state_auto_section(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    eos.new_card(epic, "S1-01", "A", "S1", gate="G-A")
    eos.main(["render", "--epic", str(epic.root)])
    assert eos.validate(epic, strict=True).ok
    eos.set_status(epic, "S1-01", "in_progress", "started", agent="a1")
    stale = [w for w in eos.validate(epic).warnings if "STATE.md auto section is stale" in w]
    assert stale and eos.validate(epic).ok
    assert errors_matching(eos.validate(epic, strict=True), "STATE.md auto section is stale")


def test_auto_lists_are_capped(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    for i in range(1, eos.AUTO_PROGRESS_CAP + 4):
        eos.new_card(epic, f"X-{i:02d}", f"Card {i}", "X")
        eos.set_status(epic, f"X-{i:02d}", "in_progress", "go")
    for i in range(1, eos.AUTO_LIST_CAP + 3):
        eos.new_card(epic, f"Z-{i:02d}", f"Blocked {i}", "Z")
        eos.set_status(epic, f"Z-{i:02d}", "blocked", "stuck")
    cards, _ = eos.load_cards(epic)
    auto = eos.render_state_auto(epic, cards, today=date(2026, 10, 10))
    assert f"### In progress ({eos.AUTO_PROGRESS_CAP + 3})" in auto and "+3 more in progress" in auto
    assert f"+{2} more blocked" in auto and auto.count("— why: stuck") == eos.AUTO_LIST_CAP


# ---------------------------------------------------------------------------
# status: who is working a card, who it waits on
# ---------------------------------------------------------------------------


def test_status_records_agent_and_awaiting(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    eos.new_card(epic, "S1-01", "A", "S1")
    eos.set_status(epic, "S1-01", "in_progress", "launched", agent="9e31c414", worktree="/wt/x", branch="build/x", started="2026-10-10 07:51")
    card = eos.parse_card(epic.work / "S1-01.md")
    assert (card.opt("agent"), card.opt("worktree"), card.opt("branch"), card.opt("started")) == ("9e31c414", "/wt/x", "build/x", "2026-10-10 07:51")
    assert not eos.validate_card_schema(card)
    text = (epic.work / "S1-01.md").read_text(encoding="utf-8")
    fm_keys = [ln.split(":")[0] for ln in text.split("---")[1].strip().split("\n")]
    assert fm_keys.index("status") < fm_keys.index("owner") < fm_keys.index("agent") < fm_keys.index("worktree") < fm_keys.index("branch") \
        < fm_keys.index("started") < fm_keys.index("depends_on")
    eos.set_status(epic, "S1-01", "in_progress", "needs a call", awaiting="Project Owner", question="Which vendor?")
    card = eos.parse_card(epic.work / "S1-01.md")
    assert card.opt("awaiting") == "project owner" and card.opt("question") == "Which vendor?" and not eos.validate_card_schema(card)
    eos.set_status(epic, "S1-01", "in_progress", "answered", clear_awaiting=True)
    card = eos.parse_card(epic.work / "S1-01.md")
    assert card.opt("awaiting") is None and card.opt("question") is None and card.opt("agent") == "9e31c414"
    with pytest.raises(eos.CnsError, match="--question"):
        eos.set_status(epic, "S1-01", "todo", "x", awaiting="project owner")
    with pytest.raises(eos.CnsError, match="--awaiting"):
        eos.set_status(epic, "S1-01", "todo", "x", question="Why?")
    with pytest.raises(eos.CnsError, match="--started"):
        eos.set_status(epic, "S1-01", "todo", "x", started="soon")
    with pytest.raises(eos.CnsError, match="cannot be combined"):
        eos.set_status(epic, "S1-01", "todo", "x", awaiting="project owner", question="q", clear_awaiting=True)
    # The CLI passes them through.
    assert eos.main(["status", "S1-01", "blocked", "--epic", str(epic.root), "--note", "n", "--awaiting", "owner", "--question", "Q?",
                     "--agent", "a2"]) == 0
    assert eos.parse_card(epic.work / "S1-01.md").opt("agent") == "a2"


def _fm(epic: eos.Epic, card_id: str) -> dict[str, object]:
    fm, _body, _n = eos.split_front_matter((epic.work / f"{card_id}.md").read_text(encoding="utf-8"))
    assert fm is not None
    return yaml.safe_load(fm)


def test_clear_agent_keeps_worktree_and_branch_and_clear_worktree_removes_them(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    eos.new_card(epic, "S1-01", "A", "S1")
    eos.set_status(epic, "S1-01", "in_progress", "launched", agent="9e31c414", worktree="/wt/x", branch="build/x", started="2026-10-10 07:51")
    assert "9e31c414" in eos.render_state_auto(epic, eos.load_cards(epic)[0])
    eos.set_status(epic, "S1-01", "in_progress", "agent finished", clear_agent=True)
    meta = _fm(epic, "S1-01")
    assert "agent" not in meta and "started" not in meta and meta["worktree"] == "/wt/x" and meta["branch"] == "build/x"
    assert meta["status"] == "in_progress" and not eos.validate_card_schema(eos.parse_card(epic.work / "S1-01.md"))
    auto = eos.render_state_auto(epic, eos.load_cards(epic)[0])
    assert "9e31c414" not in auto and "/wt/x · build/x" in auto  # not listed as running; the worktree is still shown
    history = (epic.work / "S1-01.md").read_text(encoding="utf-8")
    assert "status todo → in_progress; agent 9e31c414 assigned. launched" in history  # the dispatch recorded the id in History
    assert "status unchanged (in_progress); cleared agent 9e31c414 (started 2026-10-10 07:51). agent finished" in history
    # Clearing again (nothing to clear) is harmless; --clear-worktree removes both keys and the status can change in the same call.
    eos.set_status(epic, "S1-01", "in_progress", "again", clear_agent=True)
    eos.set_status(epic, "S1-01", "done", "merged and archived", clear_agent=True, clear_worktree=True)
    meta = _fm(epic, "S1-01")
    assert meta["status"] == "done" and not {"agent", "worktree", "branch", "started"} & set(meta)
    assert "cleared agent (none was recorded); cleared worktree /wt/x branch build/x. merged and archived" in (epic.work / "S1-01.md").read_text(encoding="utf-8")
    assert eos.parse_card(epic.work / "S1-01.md").error is None
    # An in_progress card whose agent finished (cleared) is not reported as a card dispatched with no agent.
    eos.new_card(epic, "S1-09", "B", "S1")
    eos.set_status(epic, "S1-09", "in_progress", "no agent given")
    assert any("S1-09" in w for w in eos.validate(epic).warnings if "record no agent" in w)
    eos.set_status(epic, "S1-09", "in_progress", "agent", agent="a1")
    eos.set_status(epic, "S1-09", "in_progress", "agent finished", clear_agent=True)
    assert not any("S1-09" in w for w in eos.validate(epic).warnings if "record no agent" in w)
    # A new agent can be recorded afterwards; --clear-worktree alone leaves the agent.
    eos.set_status(epic, "S1-01", "in_progress", "reopened work", agent="a2", worktree="/wt/y", branch="b/y")
    eos.set_status(epic, "S1-01", "in_progress", "worktree archived", clear_worktree=True)
    meta = _fm(epic, "S1-01")
    assert meta["agent"] == "a2" and "worktree" not in meta and "branch" not in meta and "started" in meta
    # Contradictory combinations are refused, and the card is untouched.
    before = (epic.work / "S1-01.md").read_text(encoding="utf-8")
    with pytest.raises(eos.CnsError, match="--clear-agent cannot be combined"):
        eos.set_status(epic, "S1-01", "in_progress", "x", agent="a3", clear_agent=True)
    with pytest.raises(eos.CnsError, match="--clear-agent cannot be combined"):
        eos.set_status(epic, "S1-01", "in_progress", "x", started="2026-10-10", clear_agent=True)
    with pytest.raises(eos.CnsError, match="--clear-worktree cannot be combined"):
        eos.set_status(epic, "S1-01", "in_progress", "x", branch="b", clear_worktree=True)
    assert (epic.work / "S1-01.md").read_text(encoding="utf-8") == before
    # The CLI flags.
    assert eos.main(["status", "S1-01", "in_progress", "--epic", str(epic.root), "--note", "done with it", "--clear-agent", "--clear-worktree"]) == 0
    assert not {"agent", "worktree", "branch", "started"} & set(_fm(epic, "S1-01"))
    capsys.readouterr()
    assert eos.main(["status", "S1-01", "in_progress", "--epic", str(epic.root), "--note", "x", "--clear-agent", "--agent", "a9"]) == 1
    assert "cannot be combined" in capsys.readouterr().err


def test_every_agent_that_worked_a_card_stays_in_history(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Project Owner 2026-10-10 09:53: agent ids are kept append-only for transcript lookup and resumes; clearing never drops one."""
    epic = make_epic(tmp_path, with_spec=False)
    eos.new_card(epic, "S1-01", "A", "S1")
    uuid2 = "d91e1653-b9b0-4387-91cf-b953333ecea7"
    eos.set_status(epic, "S1-01", "in_progress", "[AE01] dispatched", agent="9e31c414", worktree="/wt/x", branch="b/x")
    eos.set_status(epic, "S1-01", "in_progress", "agent finished", clear_agent=True)
    eos.set_status(epic, "S1-01", "in_progress", "[AE01b] relaunched", agent=uuid2)
    eos.set_status(epic, "S1-01", "in_progress", "handed over", agent="c0ffee12")  # replaced, not cleared
    eos.set_status(epic, "S1-01", "done", "merged", clear_agent=True, clear_worktree=True)
    card = eos.parse_card(epic.work / "S1-01.md")
    assert card.opt("agent") is None
    assert eos.agent_ids_in_history(card) == ["9e31c414", uuid2, "c0ffee12"]
    text = (epic.work / "S1-01.md").read_text(encoding="utf-8")
    assert f"agent {uuid2} replaced by c0ffee12" in text and f"cleared agent {uuid2}" not in text
    assert "cleared agent c0ffee12" in text
    # An id written by hand in History (the S2-45 shape) and the agent named in the front matter are included too, once each.
    p = epic.work / "S1-01.md"
    p.write_text(p.read_text(encoding="utf-8").rstrip("\n") + f"\n- 2026-10-10 09:53 ET — Agents that worked this card: [VCR1] {uuid2} (claude).\n", encoding="utf-8")
    eos.set_status(epic, "S1-01", "in_progress", "again", agent="9e31c414")
    assert eos.agent_ids_in_history(eos.parse_card(p)) == ["9e31c414", uuid2, "c0ffee12"]
    # The `agents` command prints them, marking the one working the card now.
    assert eos.main(["agents", "S1-01", "--epic", str(epic.root)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "9e31c414\tworking it now" and out[1].startswith(uuid2) and out[2].startswith("c0ffee12")
    eos.new_card(epic, "S1-02", "B", "S1")
    assert eos.main(["agents", "S1-02", "--epic", str(epic.root)]) == 0
    assert "no agent recorded" in capsys.readouterr().out
    assert eos.main(["agents", "NOPE-1", "--epic", str(epic.root)]) == 1


def test_status_on_a_moved_card_refuses_unless_reopen(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src, _tgt = make_two_epics(tmp_path)
    eos.new_card(src, "X-54", "Billing check", "X")
    eos.set_status(src, "X-54", "moved", "to EPIC_901", moved_to="EPIC_901_DPF/S2-04")
    path = src.work / "X-54.md"
    before = path.read_text(encoding="utf-8")
    # Any other status (here todo, as in a legacy moved-card record) is refused, names moved_to, and leaves the card untouched.
    for status in ("todo", "in_progress", "done", "blocked"):
        with pytest.raises(eos.CnsError, match="moved to EPIC_901_DPF/S2-04") as exc:
            eos.set_status(src, "X-54", status, "a note that must not reopen the card")
        assert "--reopen" in str(exc.value)
    assert path.read_text(encoding="utf-8") == before
    assert eos.main(["status", "X-54", "todo", "--epic", str(src.root), "--note", "n"]) == 1
    err = capsys.readouterr().err
    assert "EPIC_901_DPF/S2-04" in err and "--reopen" in err and path.read_text(encoding="utf-8") == before
    # Status moved is not a reopen: it adds a note and keeps (or retargets) moved_to.
    eos.set_status(src, "X-54", "moved", "note kept here")
    assert eos.parse_card(path).status == "moved" and eos.parse_card(path).opt("moved_to") == "EPIC_901_DPF/S2-04"
    eos.set_status(src, "X-54", "moved", "retarget", moved_to="EPIC_901_DPF/S2-05")
    assert eos.parse_card(path).opt("moved_to") == "EPIC_901_DPF/S2-05"
    # --reopen brings it back: moved_to is dropped and History records where it had moved.
    assert eos.main(["status", "X-54", "todo", "--epic", str(src.root), "--note", "Project Owner wants it back here", "--reopen"]) == 0
    card = eos.parse_card(path)
    assert card.status == "todo" and card.opt("moved_to") is None and not eos.validate_card_schema(card)
    assert "status moved → todo (reopened; it had moved to EPIC_901_DPF/S2-05). Project Owner wants it back here" in path.read_text(encoding="utf-8")
    # --reopen only makes sense on a closed/parked card transitioning to an active status, and not together with status moved.
    with pytest.raises(eos.CnsError, match="closed/parked card"):
        eos.set_status(src, "X-54", "done", "x", reopen=True)
    eos.set_status(src, "X-54", "moved", "again", moved_to="EPIC_901_DPF/S2-04")
    with pytest.raises(eos.CnsError, match="new status other than moved"):
        eos.set_status(src, "X-54", "moved", "x", reopen=True)
    # A moved card with no moved_to recorded (hand edit) is still refused, with a clear message.
    path.write_text(path.read_text(encoding="utf-8").replace('moved_to: "EPIC_901_DPF/S2-04"\n', "").replace("moved_to: EPIC_901_DPF/S2-04\n", ""), encoding="utf-8")
    with pytest.raises(eos.CnsError, match="no moved_to recorded"):
        eos.set_status(src, "X-54", "todo", "x")


def test_card_schema_for_the_new_optional_keys(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    eos.new_card(epic, "S1-01", "A", "S1")
    p = epic.work / "S1-01.md"
    text = p.read_text(encoding="utf-8")
    p.write_text(text.replace("status: todo\n", "status: todo\nstarted: yesterday\nawaiting: owner\nmoved_to: EPIC_901_DPF/S1-01\n"), encoding="utf-8")
    errs = eos.validate_card_schema(eos.parse_card(p))
    for needle in ("'started' must be", "needs a 'question' line", "'moved_to' is only for status moved"):
        assert any(needle in e for e in errs), (needle, errs)
    p.write_text(text.replace("status: todo\n", "status: todo\nquestion: stray\n"), encoding="utf-8")
    assert any("'question' without 'awaiting'" in e for e in eos.validate_card_schema(eos.parse_card(p)))
    assert errors_matching(eos.validate(epic), "'question' without 'awaiting'")


# ---------------------------------------------------------------------------
# cross-epic moves
# ---------------------------------------------------------------------------


def make_two_epics(tmp_path: Path) -> tuple[eos.Epic, eos.Epic]:
    (tmp_path / ".git").mkdir()
    base = tmp_path / "specs" / "INCOMPLETE" / "IN-PROCESS"
    base.mkdir(parents=True)
    src = make_epic(base, with_spec=False)
    eos.init_epic(base / "EPIC_901_DPF_TARGET", "EPIC_901_DPF", "Target epic", light=True)
    tgt = eos.load_epic(base / "EPIC_901_DPF_TARGET")
    eos.new_card(tgt, "S2-04", "Data card that now lives here", "S2")
    return src, tgt


def test_moved_status_needs_moved_to_and_validates_the_target(tmp_path: Path) -> None:
    src, tgt = make_two_epics(tmp_path)
    eos.new_card(src, "X-10", "Data row", "X")
    with pytest.raises(eos.CnsError, match="--moved-to"):
        eos.set_status(src, "X-10", "moved", "to 901")
    with pytest.raises(eos.CnsError, match="EPIC_ID"):
        eos.set_status(src, "X-10", "moved", "to 901", moved_to="901/S2-04")
    with pytest.raises(eos.CnsError, match="only goes with status moved"):
        eos.set_status(src, "X-10", "todo", "x", moved_to="EPIC_901_DPF/S2-04")
    eos.set_status(src, "X-10", "moved", "to EPIC_901", moved_to="EPIC_901_DPF/S2-04")
    card = eos.parse_card(src.work / "X-10.md")
    assert card.status == "moved" and card.opt("moved_to") == "EPIC_901_DPF/S2-04" and "moved" in eos.STATUSES
    assert not card.is_open and not eos.validate_card_schema(card)
    rep = eos.validate(src)
    assert not [e for e in rep.errors if "X-10" in e], rep.errors
    assert not [w for w in rep.warnings if "X-10" in w and "placeholder" not in w]
    # target card missing -> error; target epic has no _cns/_eos -> warning; target epic unknown -> warning; same epic -> error
    eos.set_status(src, "X-10", "moved", "retarget", moved_to="EPIC_901_DPF/S2-99")
    assert errors_matching(eos.validate(src), "no card S2-99 in EPIC_901_DPF's _cns/work/")
    (tmp_path / "specs" / "INCOMPLETE" / "IN-PROCESS" / "EPIC_902_OLD_PREDATES").mkdir()
    eos.set_status(src, "X-10", "moved", "retarget", moved_to="EPIC_902_OLD/S1-01")
    rep = eos.validate(src)
    assert not [e for e in rep.errors if "X-10" in e] and [w for w in rep.warnings if "EPIC_902_OLD has no _cns/" in w]
    eos.set_status(src, "X-10", "moved", "retarget", moved_to="EPIC_777_NOP/S1-01")
    rep = eos.validate(src)
    assert not [e for e in rep.errors if "X-10" in e] and [w for w in rep.warnings if "EPIC_777_NOP was not found" in w]
    eos.set_status(src, "X-10", "moved", "retarget", moved_to="EPIC_999_TST/S1-01")
    assert errors_matching(eos.validate(src), "points at this same epic")
    # Leaving status moved drops moved_to; a stray moved_to on a non-moved card is a schema error.
    eos.set_status(src, "X-10", "todo", "came back", reopen=True)
    assert eos.parse_card(src.work / "X-10.md").opt("moved_to") is None and not eos.validate_card_schema(eos.parse_card(src.work / "X-10.md"))
    p = src.work / "X-10.md"
    p.write_text(p.read_text(encoding="utf-8").replace("status: todo\n", "status: todo\nmoved_to: EPIC_901_DPF/S2-04\n"), encoding="utf-8")
    assert errors_matching(eos.validate(src), "'moved_to' is only for status moved")
    # A moved card without moved_to (hand edit) is a schema error.
    p.write_text(p.read_text(encoding="utf-8").replace("status: todo\nmoved_to: EPIC_901_DPF/S2-04\n", "status: moved\n"), encoding="utf-8")
    assert errors_matching(eos.validate(src), "status moved needs 'moved_to")


def test_depends_on_follows_moved_to(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src, tgt = make_two_epics(tmp_path)
    eos.new_card(src, "X-10", "Data row", "X")
    eos.new_card(src, "S1-01", "Needs the data row", "S1", depends_on=["X-10"])
    eos.set_status(src, "X-10", "moved", "to EPIC_901", moved_to="EPIC_901_DPF/S2-04")
    cards, _ = eos.load_cards(src)
    follow = eos.moved_follow(src, cards)
    assert follow == {"X-10": "todo"}
    assert [c.id for c in eos.ready_cards(cards, follow=follow)] == []  # the target is not done: S1-01 must wait
    assert [c.id for c in eos.ready_cards(cards)] == []  # and without a resolver a moved dependency is never satisfied
    assert eos.main(["ready", "--epic", str(src.root)]) == 0 and "(no ready cards)" in capsys.readouterr().out
    eos.set_status(tgt, "S2-04", "done", "finished over there")
    cards, _ = eos.load_cards(src)
    follow = eos.moved_follow(src, cards)
    assert follow == {"X-10": "done"}
    assert [c.id for c in eos.ready_cards(cards, follow=follow)] == ["S1-01"]
    assert eos.main(["ready", "--epic", str(src.root)]) == 0 and capsys.readouterr().out.startswith("S1-01\t")
    assert "S1-01" in eos.render_dag(src, cards).split("## In progress")[0]  # shown under Ready now
    assert "Ready now: 1 cards" in eos.render_state_auto(src, cards, today=date(2026, 10, 10))
    brief = eos.build_brief(src, "S1-01")
    assert "X-10 — Data row (moved to EPIC_901_DPF/S2-04; there: done)" in brief and "NOT DONE" not in brief.split("## The card")[0]


def test_done_card_cannot_lean_on_a_moved_dependency_that_is_still_open(tmp_path: Path) -> None:
    src, tgt = make_two_epics(tmp_path)
    eos.new_card(src, "X-10", "Data row", "X")
    eos.new_card(src, "S1-01", "Needs the data row", "S1", depends_on=["X-10"])
    eos.set_status(src, "X-10", "moved", "to EPIC_901", moved_to="EPIC_901_DPF/S2-04")
    eos.set_status(src, "S1-01", "done", "finished early")
    assert errors_matching(eos.validate(src), "S1-01: is done but depends on X-10, which moved to EPIC_901_DPF/S2-04 (todo, open)")
    eos.set_status(src, "S1-01", "done", "X-10 only feeds the report, not this result")
    assert not errors_matching(eos.validate(src), "is done but depends on X-10")
    eos.new_card(src, "S1-02", "Open and waiting", "S1", depends_on=["X-10"])
    eos.set_status(src, "X-10", "moved", "retarget", moved_to="EPIC_777_NOP/S1-01")
    assert [w for w in eos.validate(src).warnings if "S1-02: depends on moved card X-10" in w and "cannot be read" in w]


def test_moved_chain_is_followed_and_loops_are_caught(tmp_path: Path) -> None:
    src, tgt = make_two_epics(tmp_path)
    eos.new_card(src, "X-10", "Data row", "X")
    eos.set_status(src, "X-10", "moved", "to 901", moved_to="EPIC_901_DPF/S2-04")
    base = tmp_path / "specs" / "INCOMPLETE" / "IN-PROCESS"
    eos.init_epic(base / "EPIC_903_THR_THIRD", "EPIC_903_THR", "Third", light=True)
    third = eos.load_epic(base / "EPIC_903_THR_THIRD")
    eos.new_card(third, "S3-01", "Final home", "S3")
    eos.set_status(tgt, "S2-04", "moved", "on to 903", moved_to="EPIC_903_THR/S3-01")
    cards, _ = eos.load_cards(src)
    assert eos.moved_follow(src, cards) == {"X-10": "todo"}
    eos.set_status(third, "S3-01", "done", "done")
    assert eos.moved_follow(src, cards) == {"X-10": "done"}
    eos.set_status(third, "S3-01", "moved", "loop back", moved_to="EPIC_999_TST/X-10")
    assert eos.moved_follow(src, cards) == {"X-10": None}
    assert errors_matching(eos.validate(src), "longer than")


# ---------------------------------------------------------------------------
# audit-driven hardening
# ---------------------------------------------------------------------------


def test_prose_dependencies_warn_only_without_a_matching_edge(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    eos.new_card(epic, "S1-01", "Wave 2 engine release", "S1", gate="G-A")
    eos.new_card(epic, "S1-02", "Gate card", "S1", gate="G-B")
    eos.new_card(epic, "X-01", "Finished thing", "X")
    eos.set_status(epic, "X-01", "done", "done")
    eos.new_card(epic, "S2-01", "No edges", "S2", scope="Start after S1-01 and once G-A is met; wait on Wave 2; also after R06b. Not after X-01 (done).")
    eos.new_card(epic, "S2-02", "With edges", "S2", depends_on=["S1-01"], scope="Start after S1-01 and once G-A is met, after Wave 2.")
    eos.new_card(epic, "S2-03", "Transitive", "S2", depends_on=["S2-02"], scope="Run after G-A, after S1-01.")
    eos.new_card(epic, "S2-04", "Not prerequisites", "S2", scope="Before S1-01 ships, needs Project Owner's go (per S1-02); see Gate Z and S9-99; after S9-98.")
    eos.new_card(epic, "S2-05", "Closed card", "S2", scope="After G-C and after Gate E.")
    cards, _ = eos.load_cards(epic)
    warns = eos.check_prose_dependencies(cards)
    by_card = {w.split(":")[0]: w for w in warns}
    assert set(by_card) == {"S2-01"}, warns
    for phrase in ("after S1-01", "once G-A", "wait on Wave 2", "after R06b"):
        assert phrase in by_card["S2-01"], by_card["S2-01"]
    assert "X-01" not in by_card["S2-01"]
    assert [w for w in eos.validate(epic).warnings if w.startswith("S2-01: Scope names a prerequisite in prose")]
    # Closed cards are not reported.
    eos.set_status(epic, "S2-01", "done", "finished")
    assert eos.check_prose_dependencies(eos.load_cards(epic)[0]) == []


def test_undefined_gates_warn(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    eos.new_card(epic, "S1-01", "A", "S1", gate="G-A")
    eos.new_card(epic, "S1-02", "B", "S1", gate="G-Q")
    eos.new_card(epic, "S1-03", "C", "S1", gate="Gate E")
    eos.new_card(epic, "S1-04", "D", "S1", gate="G-Z")
    eos.new_card(epic, "S1-05", "E", "S1", gate="G-Q")
    cards, _ = eos.load_cards(epic)
    warns = eos.check_undefined_gates(epic, cards)
    assert [w.split("'")[1] for w in warns] == ["G-Q", "G-Z", "Gate E"]
    assert "gate 'G-Q' is used by 2 cards (S1-02, S1-05) but PLAN.md does not define it" in warns[0]
    # Defined by a heading, a bold name, or the first cell of a table row; a mere mention in prose is not a definition.
    (epic.eos / "PLAN.md").write_text(
        "# plan\n\n## Gate G-Q: the quality gate\n\n**Exit gate (Gate E).** met when done.\n\nWe may talk about G-Z in prose only.\n\n| Gate | m |\n|---|---|\n| G-A | first |\n",
        encoding="utf-8")
    assert [w.split("'")[1] for w in eos.check_undefined_gates(epic, cards)] == ["G-Z"]
    (epic.eos / "PLAN.md").unlink()
    assert eos.check_undefined_gates(epic, cards) == []  # no PLAN.md: validate already warns about that


def test_state_status_mismatch_warns(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    eos.new_card(epic, "S1-01", "A", "S1")
    eos.new_card(epic, "S1-02", "B", "S1")
    eos.new_card(epic, "S1-10", "C", "S1")
    eos.set_status(epic, "S1-02", "in_progress", "go")
    state = epic.eos / "STATE.md"
    state.write_text(
        "# state\n\n"
        "RELX: S1-01 (done) and S1-02: in progress, but **S1-10** (blocked).\n"
        "| Card | Status |\n|---|---|\n| S1-01 | done |\n| S1-02 | in progress |\n| S1-10 | todo |\n"
        "S1-01 is mentioned without a status; S1-1 is not a card; S1-100 (done) is not a card either.\n"
        f"{eos.STATE_AUTO_START}\n- S1-01 (done) inside the auto section is ignored\n{eos.STATE_AUTO_END}\n", encoding="utf-8")
    cards, _ = eos.load_cards(epic)
    warns = eos.check_state_status_mismatch(epic, cards)
    assert warns == [
        "STATE.md:3: says S1-01 is done, but the card is todo; fix STATE.md (the card is the truth)",
        "STATE.md:3: says S1-10 is blocked, but the card is todo; fix STATE.md (the card is the truth)",
        "STATE.md:6: says S1-01 is done, but the card is todo; fix STATE.md (the card is the truth)",
    ]
    assert [w for w in eos.validate(epic).warnings if w.startswith("STATE.md:3:")]
    eos.set_status(epic, "S1-01", "done", "built")
    assert not [w for w in eos.check_state_status_mismatch(epic, eos.load_cards(epic)[0]) if "S1-01" in w]


def test_log_coverage_warns_for_thin_past_files(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, with_spec=False)
    assert eos.check_log_coverage(epic) == []  # no LOG/ at all (a light epic)
    log = epic.eos / "LOG"
    log.mkdir()
    (log / "2026-01-02.md").write_text("# Jan 2\n\nSee evidence/x.md\n", encoding="utf-8")
    (log / "2026-01-03.md").write_text("# Jan 3\n\n" + "- 09:00 — a real entry with enough detail to count as history. " * 8 + "\n", encoding="utf-8")
    (log / f"{eos.today_et()}.md").write_text("# today\n", encoding="utf-8")  # a day in progress is exempt
    (log / "archive-undated.md").write_text("tiny\n", encoding="utf-8")  # only dated files are checked
    (log / ".gitkeep").write_text("", encoding="utf-8")
    warns = eos.check_log_coverage(epic)
    assert len(warns) == 1 and warns[0].startswith("LOG/2026-01-02.md is ") and f"under {eos.LOG_MIN_BYTES}" in warns[0]
    assert [w for w in eos.validate(epic).warnings if w.startswith("LOG/2026-01-02.md")]


def test_reason_diversity_threshold(tmp_path: Path) -> None:
    same = "superseded by the cards"
    ten = [same] * 3 + [f"reason number {i} is specific to the item" for i in range(7)]
    warns = eos.reason_diversity_warnings(ten, "migration/MAPPING.csv")
    assert len(warns) == 1 and "3 of 10 reasons (30%) are identical" in warns[0] and "'superseded by the cards'" in warns[0]
    exactly_20 = [same] * 2 + [f"specific {i}" for i in range(8)]
    assert eos.reason_diversity_warnings(exactly_20, "x") == []  # more than 20% warns; exactly 20% does not
    assert eos.reason_diversity_warnings([same] * 9, "x") == []  # too few reasons to judge
    assert eos.reason_diversity_warnings([" Same  Reason ", "same reason"] * 5 + [""] * 20, "x")  # case/space-insensitive; blanks ignored
    # It reads MAPPING.csv and FACT_EXPLAINED.csv under migration/.
    epic = make_epic(tmp_path, with_spec=False)
    epic.migration.mkdir()
    (epic.migration / "MAPPING.csv").write_text("item_id,destination,reason\n" + "".join(f"i{n},S1-01,{same if n % 2 else 'own reason ' + str(n)}\n" for n in range(20)), encoding="utf-8")
    (epic.migration / "FACT_EXPLAINED.csv").write_text("kind,fact,reason\n" + "".join(f"hex_id,abc{n:04d}f,superseded\n" for n in range(12)), encoding="utf-8")
    found = eos.check_reason_diversity(epic)
    assert len(found) == 2 and found[0].startswith("migration/MAPPING.csv") and found[1].startswith("migration/FACT_EXPLAINED.csv")
    assert len([w for w in eos.validate(epic).warnings if "reasons (" in w]) == 2


def test_date_only_detection() -> None:
    for s in ("2026-10-10", "Oct 9", "Oct 9, 22:08 ET", "**2026-10-09 22:08 ET**", "Friday 9th October at 22:08", "20261010", "09:30"):
        assert eos.is_date_only(s), s
    for s in ("Use cards for all work", "Oct 9 ruling on cards", "Gate P", "R05 release on 2026-10-09", "Project Owner approved"):
        assert not eos.is_date_only(s), s


def test_decision_field_validation(tmp_path: Path) -> None:
    ok = DECISION.replace("- **Decision:** Every work item is a card.", "- **Decision:**\n  - (1) Every work item is a card.\n  - (2) Cards cite specs.")
    assert eos.check_decision_fields(eos.parse_decisions("# d\n\n" + ok)[0]) == []  # a multi-line decision field counts
    date_title = DECISION.replace("Use cards for all work", "2026-10-09")
    date_decision = DECISION.replace("- **Decision:** Every work item is a card.", "- **Decision:** 2026-10-09 22:08")
    empty_decision = DECISION.replace("- **Decision:** Every work item is a card.", "- **Decision:**")
    assert [e.split(": ", 1)[1] for e in eos.check_decision_fields(eos.parse_decisions("# d\n\n" + date_title)[0])] == [
        "D-20261009-01 title '2026-10-09' is only a date; name the decision"]
    assert [e.split(": ", 1)[1] for e in eos.check_decision_fields(eos.parse_decisions("# d\n\n" + date_decision)[0])] == [
        "D-20261009-01 'decision' field '2026-10-09 22:08' is only a date; state the decision"]
    assert [e.split(": ", 1)[1] for e in eos.check_decision_fields(eos.parse_decisions("# d\n\n" + empty_decision)[0])] == [
        "D-20261009-01 has an empty 'decision' field"]
    epic = make_epic(tmp_path, decisions=date_title, with_spec=False)
    assert errors_matching(eos.validate(epic), "is only a date; name the decision")




# ---------------------------------------------------------------------------
# X-WORKTREE-HYGIENE-PREVENTION: the done-guard, the STATE.md worktree section, validate, the brief footer
# ---------------------------------------------------------------------------






@skip_without_worktree
def test_worktree_guard_mode_becomes_an_error_on_the_recorded_date(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(cns_config.WORKTREE_GUARD_ENV_VAR, raising=False)
    assert eos.WORKTREE_GUARD_ERROR_FROM == date(2026, 10, 21)
    assert eos.worktree_guard_mode(date(2026, 10, 20)) == "warn" and eos.worktree_guard_mode(date(2026, 10, 21)) == "error"
    monkeypatch.setenv(cns_config.WORKTREE_GUARD_ENV_VAR, "warn")
    assert eos.worktree_guard_mode(date(2027, 1, 1)) == "warn"
    monkeypatch.setenv(cns_config.WORKTREE_GUARD_ENV_VAR, "error")
    assert eos.worktree_guard_mode(date(2026, 10, 14)) == "error"
    monkeypatch.setenv(cns_config.WORKTREE_GUARD_ENV_VAR, "maybe")
    with pytest.raises(eos.CnsError, match="use warn or error"):
        eos.worktree_guard_mode()

















# --- Isolation from UPSTREAM and fail-loud configuration -------------------------------------------------------------

def _use_config(monkeypatch: pytest.MonkeyPatch, path: Path) -> None:
    monkeypatch.setenv(cns_config.CONFIG_ENV_VAR, str(path))
    monkeypatch.setattr(cns_config, "_CONFIG", None)




def test_missing_config_file_fails_loudly(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    missing = tmp_path / "nope.yaml"
    _use_config(monkeypatch, missing)
    with pytest.raises(cns_config.SwarmCNSConfigError) as exc:
        cns_config.load_config()
    assert str(missing) in str(exc.value) and cns_config.CONFIG_ENV_VAR in str(exc.value)
    assert str(cns_config.DEFAULT_CONFIG_PATH) in str(exc.value)


def test_non_mapping_config_fails_loudly(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cfg = tmp_path / "list.yaml"
    cfg.write_text("- a\n- b\n", encoding="utf-8")
    _use_config(monkeypatch, cfg)
    with pytest.raises(cns_config.SwarmCNSConfigError, match="must be a YAML mapping"):
        cns_config.load_config()


def test_footer_without_template_fails_loudly(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cfg = tmp_path / "no_footer.yaml"
    cfg.write_text("repo_id: example-project\nbrief: {}\n", encoding="utf-8")
    _use_config(monkeypatch, cfg)
    with pytest.raises(cns_config.SwarmCNSConfigError) as exc:
        cns_config.safety_footer()
    assert str(cfg) in str(exc.value) and "brief.footer_template" in str(exc.value) and "footer_template" in str(exc.value)




def test_brief_command_reports_footer_config_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                                   capsys: pytest.CaptureFixture[str]) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    cfg = tmp_path / "no_footer.yaml"
    cfg.write_text("repo_id: example-project\n", encoding="utf-8")
    _use_config(monkeypatch, cfg)
    assert eos.main(["brief", "S1-02", "--epic", str(epic.root)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("ERROR: ") and "brief.footer_template" in err














# ---------------------------------------------------------------------------
# Paper ledger (epic 105): papers field, paper cards, generator and validator
# ---------------------------------------------------------------------------

LEDGER_ISSUE_BODY = """## Issue block

- **Kind:** wording
- **Diagram node:** leaf (no chain node)
- **Blast radius:** P01 text
- **Fix:** reword
- **Material or minor:** {sev}

## Scope

x

## Acceptance

y

## Key facts

## History

## Remaining
"""

LEDGER_PU = """# PAPER_UPDATES_TO_MAKE — TST

## Pending Updates

### PU-105-01: first entry
**Source task:** x
**Owning issue card:** `S2-01`
**Papers:** P01
**Level framing:** Level 0
**Status:** PLANNED

### PU-105-02: second entry
**Source task:** x
**Owning issue card:** `S2-02`
**Papers:** {pu2}
**Level framing:** Level 0
**Status:** PLANNED
"""




def _issue(epic: eos.Epic, cid: str, papers: str, change: str = "provisional", sev: str = "material for x",
           extra_fm: str = "") -> None:
    fm = "\n".join([
        f"id: {cid}", f'title: "Issue {cid}"', "stage: S2", "stream: ''", "lane: ''", 'gate: ""', "status: todo",
        "owner: null", "depends_on: []", "decisions: []", "spec: []", "evidence: []", "issue: true",
        f"papers: {papers}", f"change_status: {change}", "created: 2026-10-21", "updated: 2026-10-21",
    ])
    if extra_fm:
        fm += "\n" + extra_fm
    (epic.work / f"{cid}.md").write_text(f"---\n{fm}\n---\n\n# {cid}\n\n" + LEDGER_ISSUE_BODY.format(sev=sev), encoding="utf-8")


def _setup_two_issues(env: dict, pu2: str = "P01, TUT-demo") -> None:
    epic = env["epic"]
    _issue(epic, "S2-01", "[P01]", "provisional", "material for headline claims")
    _issue(epic, "S2-02", "[P01, TUT-demo]", "definitive", "minor (wording)")
    (epic.root / "000_INF_PAPER_UPDATES.md").write_text(LEDGER_PU.format(pu2=pu2), encoding="utf-8")


def _paper_card_text(env: dict, item_id: str) -> str:
    return (env["epic"].work / f"PAP-{item_id}.md").read_text(encoding="utf-8")


























# ---------------------------------------------------------------------------
# Checkpoint, stale-card sweeper, standing rulings, size guard, brief guidelines
# ---------------------------------------------------------------------------

from datetime import datetime  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

GUARD_ET = ZoneInfo("America/New_York")
GUARD_NOW = datetime(2026, 10, 18, 20, 30, tzinfo=GUARD_ET)


def _set_history(epic: eos.Epic, card_id: str, lines: list[str]) -> None:
    path = epic.work / f"{card_id}.md"
    text = path.read_text(encoding="utf-8")
    head, rest = text.split("## History", 1)
    tail = rest.split("## Remaining", 1)[1] if "## Remaining" in rest else ""
    path.write_text(head + "## History\n\n" + "\n".join(lines) + "\n\n## Remaining" + tail, encoding="utf-8")


def _go_in_progress(epic: eos.Epic, card_id: str, agent: str | None, history: list[str]) -> None:
    eos.set_status(epic, card_id, "in_progress", "dispatched", agent=agent)
    _set_history(epic, card_id, history)


def test_stale_in_progress_card_without_an_agent_warns_and_errors_under_strict(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    _go_in_progress(epic, "S1-01", None, ["- 2026-10-15 09:00 ET — status todo → in_progress. dispatched."])
    eos.main(["render", "--epic", str(epic.root)])
    rep = eos.validate(epic, now=GUARD_NOW)
    assert rep.ok
    assert [w for w in rep.warnings if "S1-01" in w and "no History line for" in w and "limit 48 h" in w and "no agent recorded" in w], rep.warnings
    strict = eos.validate(epic, strict=True, now=GUARD_NOW)
    assert [e for e in strict.errors if "S1-01" in e and "no History line for" in e]


def test_stale_sweeper_flags_a_recorded_agent_that_is_dead_but_not_a_fresh_card(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    _go_in_progress(epic, "S1-01", None, ["- 2026-10-17 21:00 ET — dispatched."])  # 23.5 h: fresh
    _go_in_progress(epic, "S1-02", "AB01", ["- 2026-10-01 09:00 ET — dispatched."])  # old, and the agent field still names AB01
    _go_in_progress(epic, "S2-01", None, ["- 2026-10-16 20:00 ET — dispatched."])  # 48.5 h: stale
    cards, _ = eos.load_cards(epic)
    assert [c.id for c, _hours in eos.stale_in_progress_cards(cards, GUARD_NOW)] == ["S1-02", "S2-01"]
    flagged = {w.split(":", 1)[0]: w for w in eos.validate(epic, now=GUARD_NOW).warnings if "no History line for" in w}
    assert set(flagged) == {"S1-02", "S2-01"}
    # a non-empty agent field does not prove the agent is running: the finding names the agent and the clearing command
    assert "agent AB01 is still recorded" in flagged["S1-02"] and "status S1-02 <status> --clear-agent" in flagged["S1-02"]
    assert "no agent recorded" in flagged["S2-01"]
    strict = eos.validate(epic, strict=True, now=GUARD_NOW)
    assert [e for e in strict.errors if "S1-02" in e and "AB01" in e]


def test_stale_sweeper_clear_agent_then_a_history_line_clears_the_finding(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    _go_in_progress(epic, "S1-02", "AB01", ["- 2026-10-01 09:00 ET — dispatched."])
    assert [w for w in eos.validate(epic, now=GUARD_NOW).warnings if "S1-02" in w and "no History line for" in w]
    eos.set_status(epic, "S1-02", "done", "AB01 finished; work landed", clear_agent=True)
    cards, _ = eos.load_cards(epic)
    assert eos.stale_in_progress_cards(cards, GUARD_NOW) == []  # no longer in_progress
    assert not [w for w in eos.validate(epic, now=GUARD_NOW).warnings if "no History line for" in w]


def test_stale_sweeper_reads_date_only_history_lines_as_the_end_of_that_day(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    _go_in_progress(epic, "S1-01", None, ["- 2026-10-17 — dispatched (date only)."])  # end of 10-17 = 44.5 h before GUARD_NOW
    cards, _ = eos.load_cards(epic)
    assert eos.stale_in_progress_cards(cards, GUARD_NOW) == []
    _go_in_progress(epic, "S1-02", None, ["no stamped line at all"])
    cards, _ = eos.load_cards(epic)  # no dated History line: the card's `updated` field is the fallback
    assert eos.last_activity(cards["S1-02"]) is not None
    assert [c.id for c, _h in eos.stale_in_progress_cards(cards, datetime(2030, 1, 1, tzinfo=GUARD_ET))] == ["S1-01", "S1-02"]


STANDING_STATE = """# state

## STANDING RULINGS OF PROJECT OWNER (read these FIRST)

- **D-20261009-01 (2026-10-09): FREEZE the prose layer.** Nothing contradicts it without his yes.

## Rulings made under delegation, for your review

- none

""" + STATE_WITH_MARKERS


def _decision(n: int, by: str, extra: str = "", title: str = "A ruling", when: str = "2026-10-18 20:05") -> str:
    return (f"\n## D-20261018-{n:02d} — {title}\n\n- **Date/time (ET):** {when}\n- **By:** {by}\n- **Decision:** x\n- **Verbatim:** none recorded\n"
            f"- **Rationale:** y\n- **Supersedes:** none\n{extra}- **Source:** chat\n")


def test_a_standing_decision_must_be_listed_in_the_state_standing_section(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, DECISION + _decision(2, "Project Owner", "- **Standing:** true\n"))
    (epic.eos / "STATE.md").write_text(STANDING_STATE.replace("D-20261009-01", "D-20261009-99"), encoding="utf-8")
    rep = eos.validate(epic)
    assert [w for w in rep.warnings if "D-20261018-02" in w and "STANDING RULINGS" in w], rep.warnings
    (epic.eos / "STATE.md").write_text(STANDING_STATE.replace("D-20261009-01", "D-20261018-02"), encoding="utf-8")
    assert not [w for w in eos.validate(epic).warnings if "STANDING RULINGS" in w]


def test_a_standing_decision_with_no_state_section_warns_with_the_fix(tmp_path: Path) -> None:
    epic = make_epic(tmp_path, DECISION + _decision(2, "Project Owner", "- **Standing:** yes\n"))
    warn = [w for w in eos.validate(epic).warnings if "D-20261018-02" in w]
    assert warn and "has no '## STANDING RULINGS OF PROJECT OWNER' section" in warn[0]


def test_a_delegated_ruling_that_amends_a_standing_decision_needs_owner_review(tmp_path: Path) -> None:
    decisions = (DECISION + _decision(2, "Orchestrator", "- **Amends:** [D-20261009-01]\n")
                 + _decision(3, "Orchestrator", "- **Amends:** [D-20261009-01]\n- **Reviewed_by_owner:** yes\n")
                 + _decision(4, "Project Owner", "- **Amends:** [D-20261009-01]\n"))
    epic = make_epic(tmp_path, decisions)
    (epic.eos / "STATE.md").write_text(STANDING_STATE, encoding="utf-8")
    warns = [w for w in eos.validate(epic).warnings if "standing ruling" in w]
    assert len(warns) == 1 and "D-20261018-02" in warns[0] and "D-20261009-01" in warns[0]
    # surfacing it in the delegation section of STATE.md also counts: Project Owner can see it
    (epic.eos / "STATE.md").write_text(STANDING_STATE.replace("- none\n", "- D-20261018-02: the orchestrator amended the freeze; waiting for his yes\n", 1), encoding="utf-8")
    assert not [w for w in eos.validate(epic).warnings if "standing ruling" in w]


def test_supersedes_of_a_standing_decision_is_checked_too(tmp_path: Path) -> None:
    decisions = DECISION + _decision(2, "Orchestrator").replace("- **Supersedes:** none", "- **Supersedes:** D-20261009-01")
    epic = make_epic(tmp_path, decisions)
    (epic.eos / "STATE.md").write_text(STANDING_STATE, encoding="utf-8")
    assert [w for w in eos.validate(epic).warnings if "D-20261018-02" in w and "standing ruling" in w]


def test_epics_without_standing_decisions_stay_clean(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    assert not [w for w in eos.validate(epic).warnings if "standing ruling" in w.lower()]


def test_size_guard_prints_cards_per_status_and_decisions_per_utc_day(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    decisions = (DECISION + _decision(2, "Project Owner", when="2026-10-18 20:05") + _decision(3, "Project Owner", when="2026-10-18 09:00")
                 + _decision(4, "Project Owner", when="2026-10-17 23:30"))
    epic = make_epic(tmp_path, decisions)
    make_basic_cards(epic)
    text = " | ".join(eos.validate(epic).info)
    assert "cards by status" in text and "todo 4" in text and "total 4" in text
    # 20:05 ET on 10-18 is 00:05 UTC on 10-19; 23:30 ET on 10-17 is 03:30 UTC on 10-18; 09:00 ET is 13:00 UTC; the seed decision (22:08 ET on 10-09) is 02:08 UTC on 10-10
    assert "decisions per UTC day" in text and "2026-10-19 1" in text and "2026-10-18 2" in text and "2026-10-10 1" in text
    eos.main(["validate", "--epic", str(epic.root)])
    out = capsys.readouterr().out
    assert "INFO: cards by status" in out and "INFO: decisions per UTC day" in out


def test_size_guard_warns_above_the_thresholds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert eos.SIZE_WARN_CARDS == 500 and eos.SIZE_WARN_DECISIONS == 400
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    assert not [w for w in eos.validate(epic).warnings if "split the epic" in w]
    monkeypatch.setattr(eos, "SIZE_WARN_CARDS", 3)
    monkeypatch.setattr(eos, "SIZE_WARN_DECISIONS", 0)
    warns = [w for w in eos.validate(epic).warnings if "split the epic" in w]
    assert len(warns) == 2
    assert any("4 cards" in w and "archive" in w and "never delete" in w for w in warns)
    assert any("1 decisions" in w for w in warns)




def _state_with_stamp(epic: eos.Epic, stamp: str) -> None:
    (epic.eos / "STATE.md").write_text(f"# state\n\nLast checkpoint: **{stamp} ET** (the orchestrator).\n\n{eos.STATE_AUTO_START}\n{eos.STATE_AUTO_END}\n", encoding="utf-8")


def test_state_freshness_fails_only_when_old_and_an_agent_is_running(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    _state_with_stamp(epic, "2026-10-18 10:00")
    cards, _ = eos.load_cards(epic)
    ok, msg = eos.check_state_freshness(epic, cards, GUARD_NOW)  # 10.5 h old but nobody is running
    assert ok and "no agent is running" in msg
    eos.set_status(epic, "S1-01", "in_progress", "dispatched", agent="AB01")
    cards, _ = eos.load_cards(epic)
    ok, msg = eos.check_state_freshness(epic, cards, GUARD_NOW)
    assert not ok and "10.5 h" in msg and "AB01" in msg and "S1-01" in msg and "limit 4" in msg
    _state_with_stamp(epic, "2026-10-18 16:45")  # 3.75 h
    ok, msg = eos.check_state_freshness(epic, cards, GUARD_NOW)
    assert ok and "3.8 h" in msg
    _state_with_stamp(epic, "2026-10-18 16:29")  # just over 4 h
    assert not eos.check_state_freshness(epic, cards, GUARD_NOW)[0]


def test_state_freshness_falls_back_to_the_file_time(tmp_path: Path) -> None:
    import os

    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    eos.set_status(epic, "S1-01", "in_progress", "dispatched", agent="AB01")
    cards, _ = eos.load_cards(epic)
    old = datetime(2026, 10, 18, 9, 0, tzinfo=GUARD_ET).timestamp()
    os.utime(epic.eos / "STATE.md", (old, old))
    ok, msg = eos.check_state_freshness(epic, cards, GUARD_NOW)
    assert not ok and "file time" in msg


def test_checkpoint_runs_the_steps_reports_and_exits_by_the_failures(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    _state_with_stamp(epic, "2026-10-18 20:00")
    code, lines = eos.run_checkpoint(epic, now=GUARD_NOW)
    text = "\n".join(lines)
    assert code == 0, text
    for needle in ("render", "validate --strict: OK", "STATE.md freshness: OK", "worktree checkpoint: off", "stale in_progress cards: none", "INFO: cards by status"):
        assert needle in text, needle
    assert (epic.generated / "LEDGER.md").is_file()  # the render ran
    assert eos.main(["checkpoint", "--epic", str(epic.root)]) in (0, 1)  # the CLI wires the same function
    assert "checkpoint EPIC_999_TST" in capsys.readouterr().out


def test_checkpoint_exit_code_reflects_each_failure(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    _state_with_stamp(epic, "2026-10-18 20:00")
    assert eos.run_checkpoint(epic, now=GUARD_NOW)[0] == 0
    # 1: a stale STATE.md while an agent runs is refreshed by a successful checkpoint (exit 0); a failing one cannot stamp
    # (see test_checkpoint_stamps_state_only_after_render_and_strict_validation_succeed)
    eos.set_status(epic, "S1-01", "in_progress", "dispatched", agent="AB01")
    _state_with_stamp(epic, "2026-10-18 09:00")
    code, lines = eos.run_checkpoint(epic, now=GUARD_NOW)
    assert code == 0 and "STATE.md freshness: OK" in "\n".join(lines)
    # 2: a validate --strict error (a stale in_progress card with no agent)
    eos.set_status(epic, "S1-01", "in_progress", "dispatched", clear_agent=True)
    _set_history(epic, "S1-01", ["- 2026-10-01 09:00 ET — dispatched."])
    _state_with_stamp(epic, "2026-10-18 20:00")
    code, lines = eos.run_checkpoint(epic, now=GUARD_NOW)
    text = "\n".join(lines)
    assert code == 1 and "ERROR:" in text and "S1-01" in text and "stale in_progress cards: 1" in text
    # 3: a stale card that still names an agent is listed with that agent
    _go_in_progress(epic, "S1-01", "AB02", ["- 2026-10-01 09:00 ET — dispatched."])
    code, lines = eos.run_checkpoint(epic, now=GUARD_NOW)
    assert code == 1 and any("S1-01" in l and "agent AB02 still recorded" in l and "not applied" in l for l in lines)


def test_checkpoint_stamps_state_only_after_render_and_strict_validation_succeed(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    state = epic.eos / "STATE.md"
    # a stale stamp while an agent runs: the successful checkpoint refreshes it and the freshness check reads the new value
    _state_with_stamp(epic, "2026-10-18 09:00")
    eos.set_status(epic, "S1-01", "in_progress", "dispatched", agent="AB01")
    code, lines = eos.run_checkpoint(epic, now=GUARD_NOW)
    text = "\n".join(lines)
    assert code == 0, text
    assert "Last checkpoint: **2026-10-18 20:30 ET** (the orchestrator)." in state.read_text(encoding="utf-8")
    assert "STATE.md stamped: Last checkpoint 2026-10-18 20:30 ET (was 2026-10-18 09:00 ET)" in text
    assert "STATE.md freshness: OK" in text and "0.0 h old" in text
    # a failing strict validation never stamps: the old value stays and the freshness check fails on it
    _state_with_stamp(epic, "2026-10-18 09:00")
    eos.set_status(epic, "S1-01", "in_progress", "dispatched", clear_agent=True)
    _set_history(epic, "S1-01", ["- 2026-10-01 09:00 ET — dispatched."])
    _go_in_progress(epic, "S1-01", "AB02", ["- 2026-10-01 09:00 ET — dispatched."])
    before = state.read_text(encoding="utf-8")
    code, lines = eos.run_checkpoint(epic, now=GUARD_NOW)
    text = "\n".join(lines)
    assert code == 1 and "STATE.md not stamped: validate --strict failed" in text
    assert state.read_text(encoding="utf-8").split("\n", 3)[2] == before.split("\n", 3)[2]
    assert "**2026-10-18 09:00 ET**" in state.read_text(encoding="utf-8")
    assert "STATE.md freshness: FAIL" in text and "11.5 h" in text


def test_checkpoint_fails_loudly_when_state_has_no_checkpoint_line(tmp_path: Path) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    code, lines = eos.run_checkpoint(epic, now=GUARD_NOW)
    assert code == 1 and any(l.startswith("ERROR:") and "Last checkpoint" in l for l in lines)
    assert "Last checkpoint" not in (epic.eos / "STATE.md").read_text(encoding="utf-8")


def test_checkpoint_runs_native_worktree_engine_when_worktree_integration_is_enabled(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    epic = make_epic(tmp_path)
    monkeypatch.setattr(eos, "render_epic", lambda e: [])
    monkeypatch.setattr(eos, "validate", lambda *a, **k: eos.Report())
    monkeypatch.setattr(cns_config, "worktree_enabled", lambda: True)
    code, lines = eos.run_checkpoint(epic, now=GUARD_NOW)
    assert any("worktree checkpoint:" in l and "not implemented" not in l for l in lines)


def test_render_command_output_matches_render_epic(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    epic = make_epic(tmp_path)
    make_basic_cards(epic)
    assert eos.main(["render", "--epic", str(epic.root)]) == 0
    first = capsys.readouterr().out.splitlines()
    assert any(l.startswith("wrote ") and "LEDGER.md" in l for l in first) and any("(auto section)" in l for l in first)
    assert eos.render_epic(epic) == [l.replace("wrote ", "unchanged ", 1) if l.startswith("wrote ") else l for l in first]


def test_moved_to_resolves_internal_specs_and_high_stage_card_ids(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    src_root = tmp_path / "internal" / "specs" / "INCOMPLETE" / "DEFERRED" / "EPIC_049_IDE"
    dst_root = tmp_path / "internal" / "specs" / "INCOMPLETE" / "IN-PROCESS" / "EPIC_036_GOV"
    src_root.mkdir(parents=True)
    dst_root.mkdir(parents=True)
    assert eos.main(["init", "--epic", str(src_root), "--id", "EPIC_049_IDE", "--title", "Deferred Ideas"]) == 0
    assert eos.main(["init", "--epic", str(dst_root), "--id", "EPIC_036_GOV", "--title", "Governor"]) == 0
    src = eos.Epic(src_root)
    dst = eos.Epic(dst_root)
    eos.new_card(src, "S49-01", "Idea candidate", stage="D", gate="G1")
    eos.new_card(dst, "S36-02", "Promoted implementation", stage="S1", gate="G1")
    eos.set_status(dst, "S36-02", "done", "implemented")
    eos.set_status(src, "S49-01", "moved", "promoted to EPIC_036_GOV/S36-02", moved_to="EPIC_036_GOV/S36-02")

    found = eos.find_epic_folder(tmp_path, "EPIC_036_GOV")
    assert found == dst_root
    resolved = eos.resolve_moved_to(src, "EPIC_036_GOV/S36-02", "S49-01")
    assert resolved.errors == []
    assert resolved.warnings == []
    assert resolved.status == "done"


def test_standing_ledger_crm_watchlist_cards_and_ledger_query(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    subprocess.run(["git", "-C", str(tmp_path), "init"], check=True, capture_output=True)
    (tmp_path / ".gitignore").write_text("private/\ninternal/\n.eos-local/\n", encoding="utf-8")
    crm_root = tmp_path / "internal" / "founder-private" / "CRM" / "EPIC_001_CRM"
    crm_root.mkdir(parents=True)
    assert eos.main(["init", "--epic", str(crm_root), "--id", "EPIC_001_CRM", "--title", "Founder CRM"]) == 0
    assert eos.find_epic_folder(tmp_path, "EPIC_001_CRM") == crm_root

    assert eos.main([
        "new", "CRM-01", "--epic", str(crm_root),
        "--title", "Partner Alpha", "--stage", "CRM", "--status", "in_progress",
        "--entity-type", "partner", "--contact", "alice@alpha.example", "--org", "Alpha Labs",
        "--account", "founder@example.com", "--pipeline-stage", "awaiting_reply",
        "--last-touch", "2026-11-30", "--next-due", "2026-12-01",
        "--tags", "partner", "data", "--related", "EPIC_048_GRF", "WCH-01",
        "--external-refs", "https://alpha.example",
    ]) == 0
    assert eos.main([
        "new", "WCH-01", "--epic", str(crm_root),
        "--title", "Vendor Beta", "--stage", "WCH", "--status", "deferred",
        "--entity-type", "vendor", "--org", "Beta Data", "--pipeline-stage", "watching",
        "--tags", "vendor", "data", "--related", "CRM-01",
    ]) == 0
    assert eos.main([
        "new", "IDE-01", "--epic", str(crm_root),
        "--title", "Idea Gamma", "--stage", "IDE", "--status", "deferred",
        "--entity-type", "idea", "--tags", "idea",
    ]) == 0
    assert eos.main([
        "new", "NOT-01", "--epic", str(crm_root),
        "--title", "Strategy Note", "--stage", "NOT", "--status", "in_progress",
        "--entity-type", "note", "--tags", "strategy",
    ]) == 0

    epic = eos.Epic(crm_root)
    eos.set_status(epic, "CRM-01", "in_progress", "sent follow-up", awaiting="alice@alpha.example", question="USD per token?")
    assert eos.main(["checkpoint", "--epic", str(crm_root)]) == 0
    capsys.readouterr()

    # Standing ledger stages never appear in engineering ready queue
    cards, _ = eos.load_cards(epic)
    assert eos.ready_cards(cards) == []

    # Query ledger by related, entity_type, awaiting_only, and overdue highlight
    assert eos.main(["ledger", "--epic", str(crm_root), "--related", "EPIC_048_GRF"]) == 0
    out_lines = capsys.readouterr().out.splitlines()
    assert any(ln.startswith("| CRM-01 |") and "Alpha Labs" in ln for ln in out_lines)
    assert not any(ln.startswith("| WCH-01 |") for ln in out_lines)

    assert eos.main(["ledger", "--epic", str(crm_root), "--entity-type", "vendor"]) == 0
    out_v_lines = capsys.readouterr().out.splitlines()
    assert any(ln.startswith("| WCH-01 |") for ln in out_v_lines)
    assert not any(ln.startswith("| CRM-01 |") for ln in out_v_lines)

    assert eos.main(["ledger", "--epic", str(crm_root), "--awaiting-only"]) == 0
    out_aw = capsys.readouterr().out
    assert "CRM-01" in out_aw and "alice@alpha.example" in out_aw

    # Overdue detection
    table = eos.format_ledger_table(eos.query_ledger_cards(cards, stage="CRM"), today="2026-12-05")
    assert "2026-12-01 (OVERDUE)" in table

    # Bad last_touch / next_due format rejected
    bad_res = eos.main([
        "new", "CRM-99", "--epic", str(crm_root),
        "--title", "Bad Date", "--stage", "CRM", "--next-due", "tomorrow",
    ])
    assert bad_res == 1






