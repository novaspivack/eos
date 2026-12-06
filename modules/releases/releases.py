#!/usr/bin/env python3
"""EOS optional releases module: Release Cards, Auto-Changelog, Gates & Postmortems.

Adds ``REL-*`` and ``INC-*`` stages, mandatory pre-release validation gates
(unresolved dependencies, open P0/P1 bugs, open SEV0/SEV1 incidents, missing
``rollback_plan``), blameless postmortem requirements, and ``epic.py rel ...``
CLI commands (deliberately under ``rel`` so core ``epic.py release <CARD_ID>``
remains 100% intact).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
for _cand in (_HERE.parent.parent, _HERE.parent.parent / "framework"):
    if (_cand / "epic.py").is_file():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import epic as epic_mod  # noqa: E402

MODULE_NAME = "releases"
EXTRA_STAGES: tuple[str, ...] = ("REL", "INC")

CARD_SCHEMA: dict[str, str] = {
    "release_tag": "str",
    "previous_tag": "str",
    "release_gates": "list[str]",
    "rollback_plan": "str",
    "incident_severity": "enum:SEV0,SEV1,SEV2,SEV3",
    "root_cause_card": "str",
    "action_items": "list[str]",
}

_BLOCKING_BUG_SEV = frozenset({"P0", "P1"})
_BLOCKING_INC_SEV = frozenset({"SEV0", "SEV1"})
_CLOSED_STATUSES = frozenset({"done", "dropped", "moved"})


def _is_rel_card(card: Any) -> bool:
    return str(getattr(card, "stage", "") or "").upper() == "REL" or str(getattr(card, "id", "") or "").upper().startswith("REL-")


def _is_inc_card(card: Any) -> bool:
    return str(getattr(card, "stage", "") or "").upper() == "INC" or str(getattr(card, "id", "") or "").upper().startswith("INC-")


def _is_blocking_bug(card: Any) -> bool:
    if getattr(card, "error", None) or not getattr(card, "is_open", False):
        return False
    is_bug = (
        str(card.stage or "").upper() == "BUG"
        or str(card.id or "").upper().startswith("BUG-")
        or str(card.meta.get("kind") or "").lower() == "bug"
    )
    sev = str(card.meta.get("severity") or "").strip().upper()
    return is_bug and sev in _BLOCKING_BUG_SEV


def _is_blocking_incident(card: Any) -> bool:
    if getattr(card, "error", None) or not getattr(card, "is_open", False):
        return False
    if not _is_inc_card(card):
        return False
    inc_sev = str(card.meta.get("incident_severity") or "").strip().upper()
    core_sev = str(card.meta.get("severity") or "").strip().upper()
    return inc_sev in _BLOCKING_INC_SEV or core_sev in _BLOCKING_BUG_SEV


def _repo_epics(epic: Any) -> list[Any]:
    root = getattr(epic, "repo_root", None) or getattr(epic, "root", None)
    if root is None:
        return [epic]
    try:
        epics = epic_mod._iter_repo_epics_for_board(Path(root).resolve())
    except Exception:
        return [epic]
    seen = {Path(e.root).resolve() for e in epics}
    if Path(epic.root).resolve() not in seen:
        epics.insert(0, epic)
    return epics


def evaluate_release_gates(epic: Any, cards: dict[str, Any], rel_card: Any) -> dict[str, Any]:
    """Compute gate-check status and blockers for a ``REL-*`` card."""
    blockers: list[str] = []
    warnings: list[str] = []

    epic_root_resolved = Path(epic.root).resolve()
    other_epics_cards: list[tuple[Any, dict[str, Any]]] = []
    epics_by_name: dict[str, tuple[Any, dict[str, Any]]] = {epic.name: (epic, cards)}
    for other_ep in _repo_epics(epic):
        if Path(other_ep.root).resolve() == epic_root_resolved:
            continue
        other_cards, _ = epic_mod.load_cards(other_ep)
        other_epics_cards.append((other_ep, other_cards))
        epics_by_name.setdefault(other_ep.name, (other_ep, other_cards))
        epics_by_name.setdefault(Path(other_ep.root).name, (other_ep, other_cards))

    follow = epic_mod.moved_follow(epic, cards)
    for dep_id in rel_card.deps:
        if "/" in dep_id:
            target_ep_name, target_card_id = dep_id.split("/", 1)
            target_entry = epics_by_name.get(target_ep_name)
            if target_entry is None or target_card_id not in target_entry[1]:
                blockers.append(f"unresolved depends_on {dep_id!r} (missing card)")
                continue
            dep_ep, dep_cards = target_entry
            dep = dep_cards[target_card_id]
            if dep.status == "moved":
                eff = epic_mod.resolve_moved_to(dep_ep, dep.opt("moved_to"), dep.id).status
                if eff is None or eff in epic_mod.OPEN_STATUSES:
                    blockers.append(f"depends_on {dep_id} moved to {dep.opt('moved_to')} (unresolved)")
            elif dep.status not in ("done", "dropped"):
                blockers.append(f"unresolved depends_on {dep_id} (status={dep.status})")
            continue

        if dep_id not in cards:
            blockers.append(f"unresolved depends_on {dep_id!r} (missing card)")
            continue
        dep = cards[dep_id]
        if dep.status == "moved":
            eff = follow.get(dep_id)
            if eff is None or eff in epic_mod.OPEN_STATUSES:
                blockers.append(f"depends_on {dep_id} moved to {dep.opt('moved_to')} (unresolved)")
        elif dep.status not in ("done", "dropped"):
            blockers.append(f"unresolved depends_on {dep_id} (status={dep.status})")

    if not str(rel_card.meta.get("rollback_plan") or "").strip():
        blockers.append("missing rollback_plan")

    if not str(rel_card.meta.get("release_tag") or "").strip():
        warnings.append("release_tag is not set")
    if not rel_card.lst("release_gates"):
        warnings.append("release_gates list is empty")

    # Check open P0/P1 bugs and open SEV0/SEV1 incidents in this epic and across repo epics.
    open_bugs: list[str] = []
    open_incs: list[str] = []
    seen_cards: set[tuple[str, str]] = set()

    for c in cards.values():
        seen_cards.add((epic.name, c.id))
        if _is_blocking_bug(c):
            open_bugs.append(f"{c.id} ({c.meta.get('severity')}, {c.status})")
        if _is_blocking_incident(c):
            sev = c.meta.get("incident_severity") or c.meta.get("severity")
            open_incs.append(f"{c.id} ({sev}, {c.status})")

    for other_ep, other_cards in other_epics_cards:
        for c in other_cards.values():
            if (other_ep.name, c.id) in seen_cards:
                continue
            if _is_blocking_bug(c):
                open_bugs.append(f"{other_ep.name}/{c.id} ({c.meta.get('severity')}, {c.status})")
            if _is_blocking_incident(c):
                sev = c.meta.get("incident_severity") or c.meta.get("severity")
                open_incs.append(f"{other_ep.name}/{c.id} ({sev}, {c.status})")

    for bug_desc in sorted(open_bugs):
        blockers.append(f"open blocking bug: {bug_desc}")
    for inc_desc in sorted(open_incs):
        blockers.append(f"open blocking incident: {inc_desc}")

    return {
        "epic": epic.name,
        "id": rel_card.id,
        "title": rel_card.title,
        "status": rel_card.status,
        "release_tag": rel_card.opt("release_tag"),
        "previous_tag": rel_card.opt("previous_tag"),
        "release_gates": rel_card.lst("release_gates"),
        "rollback_plan": rel_card.opt("rollback_plan"),
        "ready": len(blockers) == 0,
        "blockers": blockers,
        "warnings": warnings,
    }


def validate(epic: Any, cards: dict[str, Any], rep: Any) -> None:
    """Enforce release gate invariants for ``REL-*`` and postmortem linkage for ``INC-*``."""
    for c in cards.values():
        if getattr(c, "error", None):
            continue
        if _is_rel_card(c):
            gate_res = evaluate_release_gates(epic, cards, c)
            if c.status == "done":
                for b in gate_res["blockers"]:
                    rep.errors.append(f"releases: {c.id}: cannot mark release done ({b})")
            elif c.is_open:
                for b in gate_res["blockers"]:
                    rep.warnings.append(f"releases: {c.id}: release gate blocker ({b})")
        elif _is_inc_card(c):
            if c.status == "done":
                rcc = str(c.meta.get("root_cause_card") or "").strip()
                actions = c.lst("action_items")
                if not rcc and not actions:
                    rep.errors.append(
                        f"releases: {c.id}: closed incident (done) must link root_cause_card or non-empty action_items"
                    )
                if rcc and "/" not in rcc and rcc not in cards:
                    rep.errors.append(
                        f"releases: {c.id}: root_cause_card {rcc!r} does not exist in {epic.name}"
                    )


def _validate_git_ref(ref: str) -> str:
    clean = str(ref or "").strip()
    if not clean or clean.startswith("-") or any(ch.isspace() for ch in clean) or "\x00" in clean:
        raise epic_mod.EosError(f"Invalid git ref/tag {ref!r}")
    return clean


def _git_changed_files_since(repo_root: Path, since_ref: str) -> set[str]:
    clean_ref = _validate_git_ref(since_ref)
    verify = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", "--quiet", f"{clean_ref}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if verify.returncode != 0:
        raise epic_mod.EosError(f"Git ref/tag {clean_ref!r} not found in {repo_root}")
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "diff", "--name-only", f"{clean_ref}..HEAD", "--"],
        capture_output=True,
        text=True,
        check=False,
    )
    changed: set[str] = set()
    if proc.returncode == 0:
        for line in proc.stdout.splitlines():
            clean = line.strip()
            if clean:
                changed.add(clean)
    # Include dirty/untracked local files so unreleased working-tree cards also show up cleanly.
    st = subprocess.run(
        ["git", "-C", str(repo_root), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=False,
    )
    if st.returncode == 0:
        for line in st.stdout.splitlines():
            if len(line) > 3:
                path_part = line[3:].strip().split(" -> ")[-1].strip()
                if path_part:
                    changed.add(path_part)
    return changed


def _git_tag_date(repo_root: Path, ref: str) -> str | None:
    clean_ref = _validate_git_ref(ref)
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "log", "-1", "--format=%cs", clean_ref, "--"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return None


def draft_changelog(
    repo_root: Path,
    *,
    tag: str,
    since: str | None = None,
    epic_path: str | Path | None = None,
) -> dict[str, Any]:
    """Generate a structured Markdown changelog draft from ``done`` cards and decisions since ``since``."""
    root = repo_root.resolve()
    changed_files: set[str] | None = None
    since_date: str | None = None
    if since:
        changed_files = _git_changed_files_since(root, since)
        since_date = _git_tag_date(root, since)

    epics = [epic_mod.load_epic(epic_path)] if epic_path is not None else epic_mod._iter_repo_epics_for_board(root)
    sections: dict[str, list[dict[str, str]]] = {
        "features": [],
        "fixes": [],
        "incidents": [],
        "experiments": [],
        "releases": [],
    }
    decisions_out: list[dict[str, str]] = []

    for ep in epics:
        cards, _ = epic_mod.load_cards(ep)
        for c in cards.values():
            if c.error or c.status != "done":
                continue
            try:
                rel_posix = Path(c.path).resolve().relative_to(root).as_posix()
            except ValueError:
                rel_posix = c.path.name
            if changed_files is not None and rel_posix not in changed_files:
                continue
            item = {"epic": ep.name, "id": c.id, "title": c.title, "stage": c.stage}
            st = str(c.stage or "").upper()
            if st == "BUG" or str(c.meta.get("kind") or "").lower() == "bug":
                sections["fixes"].append(item)
            elif st == "INC":
                sections["incidents"].append(item)
            elif st == "EXP":
                sections["experiments"].append(item)
            elif st == "REL":
                sections["releases"].append(item)
            else:
                sections["features"].append(item)

        decs, _ = epic_mod.load_decisions(ep)
        dec_path = ep.eos / "DECISIONS.md"
        try:
            dec_rel = dec_path.resolve().relative_to(root).as_posix()
        except ValueError:
            dec_rel = "DECISIONS.md"
        for d in decs:
            if since_date is not None:
                d_date = str(d.date or "")[:10]
                if d_date and d_date < since_date and (changed_files is None or dec_rel not in changed_files):
                    continue
            decisions_out.append({"epic": ep.name, "id": d.id, "title": d.title, "date": d.date})

    lines = [f"# Changelog — {tag}", ""]
    if since:
        lines.append(f"Changes since `{since}`:")
        lines.append("")

    labels = (
        ("features", "Features & Engineering"),
        ("fixes", "Bug Fixes"),
        ("incidents", "Incidents & Hardening"),
        ("experiments", "Experiments"),
        ("releases", "Release Tracking"),
    )
    for key, heading in labels:
        items = sections[key]
        if not items:
            continue
        lines.append(f"## {heading}")
        lines.append("")
        for it in items:
            lines.append(f"- **{it['epic']}/{it['id']}** — {it['title']}")
        lines.append("")

    if decisions_out:
        lines.append("## Decisions")
        lines.append("")
        for d in decisions_out:
            lines.append(f"- **{d['epic']}/{d['id']}** — {d['title']}")
        lines.append("")

    if not any(sections.values()) and not decisions_out:
        lines.append("_No completed cards or decisions matched this release window._")
        lines.append("")

    markdown = "\n".join(lines).rstrip() + "\n"
    return {
        "tag": tag,
        "since": since,
        "sections": sections,
        "decisions": decisions_out,
        "markdown": markdown,
    }


def generate_postmortem(epic_path: str | Path, inc_id: str) -> dict[str, Any]:
    """Generate a blameless postmortem report from an ``INC-*`` card."""
    ep = epic_mod.load_epic(epic_path)
    cards, load_errs = epic_mod.load_cards(ep)
    if load_errs:
        raise epic_mod.EosError("; ".join(load_errs))
    if inc_id not in cards:
        raise epic_mod.EosError(f"Incident card {inc_id!r} not found in {ep.name}")
    card = cards[inc_id]
    sev = card.opt("incident_severity") or card.opt("severity") or "UNSPECIFIED"
    rcc = card.opt("root_cause_card") or "(unlinked)"
    actions = card.lst("action_items")
    scope = (epic_mod.section_text(card.body, "Scope") or "").strip()
    history = (epic_mod.section_text(card.body, "History") or "").strip()
    key_facts = (epic_mod.section_text(card.body, "Key facts") or "").strip()

    lines = [
        f"# Postmortem — {card.id}: {card.title}",
        "",
        f"- **Epic:** `{ep.name}`",
        f"- **Severity:** `{sev}`",
        f"- **Status:** `{card.status}`",
        f"- **Root Cause Card:** `{rcc}`",
        f"- **Decisions:** {', '.join(card.lst('decisions')) or 'none'}",
        "",
        "## Summary & Impact",
        "",
        scope or "_No summary recorded._",
        "",
        "## Timeline",
        "",
        history or "_No timeline entries recorded._",
        "",
        "## Root Cause & Key Facts",
        "",
        key_facts or "_No key facts recorded._",
        "",
        "## Preventive Action Items",
        "",
    ]
    if actions:
        for item in actions:
            lines.append(f"- [ ] {item}")
    else:
        lines.append("- _None recorded yet._")
    lines.append("")

    return {
        "epic": ep.name,
        "id": card.id,
        "title": card.title,
        "severity": sev,
        "status": card.status,
        "root_cause_card": card.opt("root_cause_card"),
        "action_items": actions,
        "markdown": "\n".join(lines),
    }


def site_snapshot(repo_root: Any) -> dict[str, Any]:
    """Return strictly JSON-primitive Dashboard projection for ``snapshot['modules']['releases']``."""
    root = Path(repo_root).expanduser().resolve()
    epics = epic_mod._iter_repo_epics_for_board(root)
    releases: list[dict[str, Any]] = []
    incidents: list[dict[str, Any]] = []
    blocking_bugs: list[dict[str, Any]] = []

    for ep in epics:
        cards, _ = epic_mod.load_cards(ep)
        for c in cards.values():
            if c.error:
                continue
            if _is_rel_card(c):
                releases.append(evaluate_release_gates(ep, cards, c))
            elif _is_inc_card(c):
                incidents.append(
                    {
                        "epic": ep.name,
                        "id": c.id,
                        "title": c.title,
                        "status": c.status,
                        "incident_severity": c.opt("incident_severity") or c.opt("severity"),
                        "root_cause_card": c.opt("root_cause_card"),
                        "action_items": c.lst("action_items"),
                    }
                )
            elif _is_blocking_bug(c):
                blocking_bugs.append(
                    {
                        "epic": ep.name,
                        "id": c.id,
                        "title": c.title,
                        "status": c.status,
                        "severity": c.opt("severity"),
                    }
                )

    return {
        "summary": {
            "releases": len(releases),
            "ready_releases": sum(1 for r in releases if r["ready"]),
            "incidents": len(incidents),
            "open_sev0_sev1": sum(
                1 for i in incidents if i["status"] in epic_mod.OPEN_STATUSES and str(i.get("incident_severity") or "").upper() in _BLOCKING_INC_SEV
            ),
            "open_p0_p1_bugs": len(blocking_bugs),
        },
        "releases": releases,
        "incidents": incidents,
        "open_p0_p1_bugs": blocking_bugs,
    }


def _handle_rel_draft(args: argparse.Namespace, _epic_mod: Any) -> int:
    repo_root = epic_mod._resolve_cli_repo_root(getattr(args, "repo", None))
    res = draft_changelog(repo_root, tag=args.tag, since=args.since, epic_path=args.epic)
    if args.out is not None:
        out_path = args.out if args.out.is_absolute() else (repo_root / args.out)
        epic_mod.atomic_write_text(out_path, res["markdown"], encoding="utf-8")
        res["written_path"] = str(out_path)
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(res["markdown"], end="")
    return 0


def _handle_rel_gate_check(args: argparse.Namespace, _epic_mod: Any) -> int:
    ep = epic_mod.load_epic(args.epic)
    cards, load_errs = epic_mod.load_cards(ep)
    if load_errs:
        raise epic_mod.EosError("; ".join(load_errs))
    if args.rel_id not in cards:
        raise epic_mod.EosError(f"Release card {args.rel_id!r} not found in {ep.name}")
    res = evaluate_release_gates(ep, cards, cards[args.rel_id])
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        state = "READY" if res["ready"] else "BLOCKED"
        print(f"gate-check {ep.name}/{res['id']} ({res['release_tag'] or 'untagged'}): {state}")
        for b in res["blockers"]:
            print(f"  BLOCKER: {b}")
        for w in res["warnings"]:
            print(f"  WARN:    {w}")
    return 0 if res["ready"] else 1


def _handle_rel_postmortem(args: argparse.Namespace, _epic_mod: Any) -> int:
    res = generate_postmortem(args.epic, args.inc_id)
    if args.out is not None:
        ep = epic_mod.load_epic(args.epic)
        repo_root = (ep.repo_root or ep.root).resolve()
        out_path = args.out if args.out.is_absolute() else (repo_root / args.out)
        epic_mod.atomic_write_text(out_path, res["markdown"], encoding="utf-8")
        res["written_path"] = str(out_path)
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(res["markdown"], end="")
    return 0


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py rel draft | gate-check | postmortem`` (preserving core ``epic.py release``)."""
    rel_p = subparsers.add_parser("rel", help="release engineering: draft changelogs, check release gates, and generate postmortems")
    rel_sub = rel_p.add_subparsers(dest="rel_cmd", required=True)

    dr = rel_sub.add_parser("draft", help="generate a CHANGELOG.md draft from done cards and decisions")
    dr.add_argument("--tag", required=True, help="target release tag (e.g. v1.0.0)")
    dr.add_argument("--since", default=None, help="previous git tag/ref to diff against")
    dr.add_argument("--epic", type=Path, default=None, help="optional single epic folder filter")
    dr.add_argument("--repo", type=Path, default=None, help="repository root")
    dr.add_argument("--out", type=Path, default=None, help="optional output Markdown file path")
    dr.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    dr.set_defaults(_module_handler=_handle_rel_draft)

    gc = rel_sub.add_parser("gate-check", parents=[common_parent], help="run mandatory pre-release checks on a REL-* card")
    gc.add_argument("rel_id", help="REL-* card ID")
    gc.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    gc.set_defaults(_module_handler=_handle_rel_gate_check)

    pm = rel_sub.add_parser("postmortem", parents=[common_parent], help="generate a blameless postmortem report from an INC-* card")
    pm.add_argument("inc_id", help="INC-* card ID")
    pm.add_argument("--out", type=Path, default=None, help="optional output Markdown file path")
    pm.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    pm.set_defaults(_module_handler=_handle_rel_postmortem)
