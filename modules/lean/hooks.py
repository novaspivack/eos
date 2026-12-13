"""EOS optional module ``lean``: Large-Scale Lean 4 Proof Swarms (``EPIC_010_LEN``).

Loaded ONLY when ``modules: [lean]`` is enabled in ``eos/cns_repo_config.yaml``.
Zero external dependencies (Python 3.10+ stdlib + PyYAML via EOS core only).
Never imports sibling optional modules.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

try:
    from . import lean_audit  # noqa: E402
    from . import lean_dag  # noqa: E402
except ImportError:
    import lean_audit  # noqa: E402
    import lean_dag  # noqa: E402

MODULE_NAME = "lean"
EXTRA_STAGES: tuple[str, ...] = ("LN",)
CARD_SCHEMA: dict[str, str] = {
    "lean_file": "str",
    "lean_decls": "list[str]",
    "sorry_count": "int",
    "axioms_checked": "bool",
    "load_bearing": "bool",
    "prover_tier": "enum:fast,smart,architect",
}

_DECISION_ID_RE = re.compile(r"^D-\d{8}-\d{2,}$")


def _is_lean_card(card: Any) -> bool:
    meta = getattr(card, "meta", {}) or {}
    if getattr(card, "stage", "") == "LN" or str(getattr(card, "id", "")).startswith("LN-"):
        return True
    if meta.get("lean_file") or meta.get("lean_decls"):
        return True
    tags = meta.get("tags")
    if isinstance(tags, list) and any(str(t).strip().lower() == "lean" for t in tags):
        return True
    return False


def _has_human_decision(card: Any) -> bool:
    decs = card.lst("decisions") if hasattr(card, "lst") else []
    return any(_DECISION_ID_RE.match(str(d).strip()) for d in decs)


def validate(epic: Any, cards: dict[str, Any], rep: Any) -> None:
    """Enforce Lean 4 soundness, frozen interface locks, disjoint owns_paths, and DAG acyclicity."""
    repo_root = (epic.repo_root or epic.root).resolve()
    lean_cfg = lean_dag._load_lean_config(repo_root)
    locked_pats = lean_dag.configured_locked_patterns(repo_root)
    allow_tactic_dirs = tuple(str(x) for x in (lean_cfg.get("allow_tactic_dirs") or lean_audit.DEFAULT_ALLOW_TACTIC_DIRS))
    require_lake_axioms = bool(lean_cfg.get("require_lake_axioms", False))

    lean_root = lean_dag.detect_lean_root(repo_root)
    dag = lean_dag.build_lean_dag(repo_root, lean_root=lean_root)
    for cyc in dag.module_cycles:
        rep.errors.append(f"lean: module import cycle: {' -> '.join(cyc)}")
    for cyc in dag.decl_cycles:
        rep.errors.append(f"lean: declaration dependency cycle: {' -> '.join(cyc)}")

    stmt_sigs = lean_audit._collect_stmt_signatures(dag)

    # Track exclusive lean_file ownership among open LN-* prover cards
    prover_file_owners: dict[str, list[Any]] = {}

    for cid, c in sorted(cards.items()):
        if getattr(c, "error", None):
            continue
        if c.status in ("dropped", "moved"):
            continue

        meta = c.meta
        lean_file = str(meta.get("lean_file") or "").strip()
        prover_tier = str(meta.get("prover_tier") or "").strip().lower()
        tags = [str(t).strip().lower() for t in c.lst("tags")]
        is_prover = prover_tier == "fast" or (not prover_tier and "smart-reviewer" not in tags and c.stage == "LN")

        # 1. Frozen interface lock enforcement (*Defs.lean, *Stmt.lean, lean.locked_paths)
        #    Applies to ALL cards regardless of prover_tier (fast, smart, architect, or non-LN).
        checked_paths = list(c.lst("owns_paths"))
        if (is_prover or prover_tier == "architect") and lean_file and lean_file not in checked_paths:
            checked_paths.append(lean_file)
        for p in checked_paths:
            if lean_dag.is_locked_lean_path(p, locked_pats) and not _has_human_decision(c):
                rep.errors.append(
                    f"lean: {cid} targets frozen interface path {p!r} without an explicit human D-YYYYMMDD-NN decision"
                )

        if not _is_lean_card(c):
            continue

        if is_prover and lean_file and c.status in ("todo", "in_progress", "blocked"):
            prover_file_owners.setdefault(lean_dag._normalize_rel(lean_file), []).append(c)

        # 2. Soundness & anti-vacuity gate on done Lean cards
        if c.status == "done":
            sc = meta.get("sorry_count")
            if isinstance(sc, int) and not isinstance(sc, bool) and sc > 0:
                rep.errors.append(f"lean: {cid} is marked done but still records sorry_count={sc}")
            if not lean_file and (c.stage == "LN" or cid.startswith("LN-")) and not _has_human_decision(c):
                rep.errors.append(
                    f"lean: {cid} is marked done without a lean_file (or an explicit human D-YYYYMMDD-NN decision)"
                )
            elif lean_file:
                target_path = (repo_root / lean_file).resolve()
                if not target_path.is_relative_to(repo_root):
                    rep.errors.append(f"lean: {cid} lean_file {lean_file!r} escapes repository root")
                elif not target_path.is_file():
                    rep.errors.append(f"lean: {cid} references missing lean_file {lean_file!r}")
                else:
                    audit_res = lean_audit.audit_lean_file(
                        target_path,
                        repo_root=repo_root,
                        allow_tactic_dirs=allow_tactic_dirs,
                        stmt_signatures=stmt_sigs,
                        locked=lean_dag.is_locked_lean_path(lean_file, locked_pats),
                    )
                    for sf in audit_res["soundness_findings"]:
                        rep.errors.append(f"lean: {cid}: {sf['message']}")
                    for vf in audit_res["vacuity_findings"]:
                        rep.errors.append(f"lean: {cid}: {vf['message']}")
                    for up in audit_res["unused_premises"]:
                        rep.warnings.append(f"lean: {cid}: {up['message']}")

            if prover_tier == "smart" and meta.get("axioms_checked") is not True:
                msg = f"lean: {cid} (smart-reviewer) is done without axioms_checked: true"
                if require_lake_axioms:
                    rep.errors.append(msg)
                else:
                    rep.warnings.append(msg)

    # Disjoint prover ownership check
    for lf, owners in sorted(prover_file_owners.items()):
        if len(owners) >= 2:
            ids = ", ".join(o.id for o in owners)
            rep.errors.append(f"lean: multiple open prover cards claim lean_file {lf!r}: {ids}")

    # Direct / dirty locked-interface edits on disk without an explicit D-YYYYMMDD-NN decision
    dirty_locked = lean_audit.detect_dirty_locked_lean_paths(repo_root, locked_patterns=locked_pats)
    if dirty_locked:
        authorized_locked = lean_audit._authorized_locked_lean_paths(
            repo_root,
            epic=epic,
            locked_patterns=locked_pats,
        )
        for p in dirty_locked:
            if p not in authorized_locked:
                rep.errors.append(
                    f"lean: frozen interface path {p!r} has uncommitted/direct modifications without an explicit "
                    "human D-YYYYMMDD-NN decision (require_human)"
                )


def card_kg_edges(epic_name: str, card_id: str, meta: dict[str, Any]) -> list[dict[str, str]]:
    """Emit Knowledge Graph edges connecting Lean cards to peer cards, Lean files, and declarations."""
    src = f"card/{epic_name}/{card_id}"
    edges: list[dict[str, str]] = []
    if str(meta.get("prover_tier") or "").strip().lower() == "smart":
        for dep in meta.get("depends_on") or []:
            clean_dep = str(dep or "").strip()
            if clean_dep:
                dst = clean_dep if "/" in clean_dep else f"{epic_name}/{clean_dep}"
                edges.append({"from": src, "to": f"card/{dst}", "rel": "audits"})
    lean_file = str(meta.get("lean_file") or "").strip()
    if lean_file:
        edges.append({"from": src, "to": f"lean_file/{lean_file}", "rel": "proves_file"})
    decls = meta.get("lean_decls")
    if isinstance(decls, list):
        for d in decls:
            clean_d = str(d or "").strip()
            if clean_d:
                edges.append({"from": src, "to": f"lean_decl/{clean_d}", "rel": "proves_decl"})
    return edges


def _discover_lean_cards(repo_root: Path, *, exclude_private: bool = False) -> list[dict[str, Any]]:
    try:
        import epic as epic_mod
        import cns_privacy
    except ImportError:
        return []
    out: list[dict[str, Any]] = []
    skip = {".git", ".lake", ".cns-site", ".cns-board", ".cns-chat", ".cns-local", ".eos-site", ".eos-board", ".eos-chat", ".eos-local", "__pycache__", "examples", "node_modules"}
    seen_epics: set[Path] = set()
    policy = cns_privacy.load_privacy_policy(repo_root) if exclude_private else {}
    configured_streams = cns_privacy._load_all_configured_streams(repo_root) if exclude_private else []
    bases = (repo_root / "specs",) if exclude_private else (repo_root / "specs", repo_root / "internal" / "specs")
    for base in bases:
        if not base.is_dir() or base.is_symlink():
            continue
        for dirpath, dirnames, _ in os.walk(base, followlinks=False):
            cur = Path(dirpath)
            if any((cur / m / "EPIC.md").is_file() and (cur / m / "work").is_dir() for m in ("_cns", "_eos")):
                res = cur.resolve()
                if res not in seen_epics:
                    seen_epics.add(res)
                    if exclude_private and cns_privacy.is_epic_in_private_stream(
                        repo_root, res, policy=policy, configured_streams=configured_streams
                    ):
                        dirnames[:] = [d for d in dirnames if d not in skip and d not in ("_cns", "_eos")]
                        continue
                    try:
                        ep = epic_mod.load_epic(res)
                        cards, _ = epic_mod.load_cards(ep)
                    except Exception:
                        continue
                    for cid, c in sorted(cards.items()):
                        if getattr(c, "error", None) or not _is_lean_card(c):
                            continue
                        if exclude_private and cns_privacy.card_matches_private_policy(
                            card_meta=c.meta, policy=policy, repo_root=repo_root
                        ):
                            continue
                        tags = [str(t).strip() for t in c.lst("tags")]
                        out.append(
                            {
                                "epic": ep.name,
                                "id": cid,
                                "title": str(c.title),
                                "status": str(c.status),
                                "lean_file": str(c.meta.get("lean_file") or ""),
                                "lean_decls": list(c.meta.get("lean_decls") or []) if isinstance(c.meta.get("lean_decls"), list) else [],
                                "sorry_count": int(c.meta["sorry_count"]) if isinstance(c.meta.get("sorry_count"), int) and not isinstance(c.meta.get("sorry_count"), bool) else 0,
                                "axioms_checked": bool(c.meta.get("axioms_checked", False)),
                                "load_bearing": bool(c.meta.get("load_bearing", True)),
                                "prover_tier": str(c.meta.get("prover_tier") or "fast"),
                                "dead_branch": "dead-branch" in tags or c.meta.get("load_bearing") is False,
                            }
                        )
                dirnames[:] = [d for d in dirnames if d not in skip and d not in ("_cns", "_eos")]
                continue
            dirnames[:] = [d for d in dirnames if d not in skip]
    return out


def site_snapshot(repo_root: Any, *, exclude_private: bool = False) -> dict[str, Any]:
    """Return JSON-primitive Lean proof progress, ``sorry`` burn-down, and load-bearing graph data."""
    root = Path(repo_root).expanduser().resolve()
    dag = lean_dag.build_lean_dag(root)
    audit_res = lean_audit.audit_lean_project(root, run_lake=False)
    lb_set = set(audit_res["load_bearing_decls"])
    goal_set = set(audit_res["goals"])

    sorry_burndown: list[dict[str, Any]] = []
    locked_files = 0
    sorry_files = 0
    proved_decls = 0
    for rel_path, finfo in sorted(dag.files.items()):
        if finfo.locked:
            locked_files += 1
        if finfo.sorry_count > 0:
            sorry_files += 1
        file_proved = sum(1 for d in finfo.decls if not d.has_sorry)
        proved_decls += file_proved
        file_lb = any(d.qualname in lb_set for d in finfo.decls) if finfo.decls else finfo.locked
        sorry_burndown.append(
            {
                "file": rel_path,
                "module": finfo.module,
                "total_decls": len(finfo.decls),
                "proved_decls": file_proved,
                "sorry_count": finfo.sorry_count,
                "load_bearing": bool(file_lb),
                "locked": bool(finfo.locked),
            }
        )

    graph_nodes = [
        {
            "id": qn,
            "name": d.name,
            "kind": d.kind,
            "file": d.file,
            "line": d.line,
            "has_sorry": bool(d.has_sorry),
            "load_bearing": qn in lb_set,
            "is_goal": qn in goal_set,
        }
        for qn, d in sorted(dag.decls.items())
    ]
    graph_edges: list[dict[str, str]] = []
    for src, targets in sorted(dag.decl_deps.items()):
        for dst in targets:
            graph_edges.append({"from": src, "to": dst, "rel": "uses_decl"})

    cards_out = _discover_lean_cards(root, exclude_private=exclude_private)
    total_decls = len(dag.decls)
    completion_pct = round((proved_decls / total_decls) * 100.0, 1) if total_decls else 100.0

    return {
        "summary": {
            "total_files": len(dag.files),
            "locked_files": locked_files,
            "total_decls": total_decls,
            "proved_decls": proved_decls,
            "sorry_count": int(audit_res["total_sorry"]),
            "sorry_files": sorry_files,
            "load_bearing_decls": len(audit_res["load_bearing_decls"]),
            "dead_branch_decls": len(audit_res["dead_branch_decls"]),
            "total_cards": len(cards_out),
            "done_cards": sum(1 for c in cards_out if c["status"] == "done"),
            "axioms_checked_cards": sum(1 for c in cards_out if c["axioms_checked"]),
            "load_bearing_cards": sum(1 for c in cards_out if not c["dead_branch"]),
            "dead_branch_cards": sum(1 for c in cards_out if c["dead_branch"]),
            "completion_pct": completion_pct,
            "soundness_errors": len(audit_res["soundness_findings"]),
            "vacuity_warnings": len(audit_res["vacuity_findings"]),
            "unused_premise_warnings": len(audit_res["unused_premises"]),
            "cycle_count": len(dag.module_cycles) + len(dag.decl_cycles),
        },
        "goal_theorems": list(audit_res["goals"]),
        "sorry_burndown": sorry_burndown,
        "load_bearing_graph": {
            "nodes": graph_nodes,
            "edges": graph_edges,
        },
        "cards": cards_out,
        "audit": {
            "soundness_findings": audit_res["soundness_findings"][:100],
            "vacuity_findings": audit_res["vacuity_findings"][:100],
            "unused_premises": audit_res["unused_premises"][:100],
        },
    }


def _parse_goals_arg(raw_goals: list[str] | None) -> list[str] | None:
    if raw_goals is None:
        return None
    out: list[str] = []
    for tok in raw_goals:
        for part in str(tok).split(","):
            clean = part.strip()
            if clean and clean not in out:
                out.append(clean)
    return out


def _resolve_repo_and_epic(args: Any, epic_mod: Any) -> tuple[Path, Any | None]:
    epic_arg = getattr(args, "epic", None)
    repo_arg = getattr(args, "repo", None)
    ep = epic_mod.load_epic(epic_arg) if epic_arg is not None else None
    if repo_arg is not None:
        root = Path(repo_arg).expanduser().resolve()
    elif ep is not None:
        root = (ep.repo_root or ep.root).resolve()
    else:
        root = epic_mod._resolve_cli_repo_root(None)
    return root, ep


def _handle_lean_sync(args: Any, epic_mod: Any) -> int:
    root, ep = _resolve_repo_and_epic(args, epic_mod)
    goals = _parse_goals_arg(args.goals)
    res = lean_dag.sync_lean_cards(
        ep,
        goals=goals,
        repo_root=root,
        lean_root=args.lean_root,
        two_stage=not bool(args.single_stage),
        dry_run=bool(args.dry_run),
    )
    if args.as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        mode = "DRY-RUN " if args.dry_run else ""
        print(
            f"OK ({mode}lean sync): {res['module_count']} module(s), {res['decl_count']} decl(s), "
            f"created={len(res['created'])}, updated={len(res['updated'])}, locked={len(res['locked_files'])}"
        )
    return 0


def _handle_lean_audit(args: Any, epic_mod: Any) -> int:
    root, ep = _resolve_repo_and_epic(args, epic_mod)
    goals = _parse_goals_arg(args.goals)
    res = lean_audit.audit_lean_project(
        root,
        goals=goals,
        lean_root=args.lean_root,
        run_lake=bool(args.lake),
        epic=ep,
    )
    strict_ok = (
        bool(res["ok"])
        and res.get("audit_gate_decision") != "reject_cheat"
        and not res.get("protected_spec_touched")
        and (not args.strict or (not res["vacuity_findings"] and not res["unused_premises"]))
    )
    res["strict_ok"] = strict_ok
    if args.as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        for sf in res["soundness_findings"]:
            print(f"ERROR: {sf['message']}")
        for pf in res.get("protected_spec_findings") or []:
            print(f"ERROR: {pf['message']}")
        for vf in res["vacuity_findings"]:
            lvl = "ERROR" if vf.get("severity") == "error" or args.strict else "WARN"
            print(f"{lvl}: {vf['message']}")
        for up in res["unused_premises"]:
            lvl = "WARN" if not args.strict else "ERROR"
            print(f"{lvl}: {up['message']}")
        print(
            f"{'OK' if strict_ok else 'FAILED'}: lean audit ({res['file_count']} files, "
            f"{res['decl_count']} decls, sorry={res['total_sorry']}, "
            f"soundness_errors={len(res['soundness_findings'])}, vacuity={len(res['vacuity_findings'])}, "
            f"audit_gate_decision={res.get('audit_gate_decision')})"
        )
    return 0 if strict_ok else 1


def _handle_lean_status(args: Any, epic_mod: Any) -> int:
    root, _ep = _resolve_repo_and_epic(args, epic_mod)
    snap = site_snapshot(root)
    if args.as_json:
        print(json.dumps(snap, indent=2, ensure_ascii=False))
    else:
        s = snap["summary"]
        print(
            f"Lean Status: {s['proved_decls']}/{s['total_decls']} decls proved ({s['completion_pct']}%), "
            f"sorry={s['sorry_count']}, load_bearing={s['load_bearing_decls']}, "
            f"dead_branch={s['dead_branch_decls']}, cards={s['done_cards']}/{s['total_cards']} done"
        )
    return 0


def _handle_lean_prune(args: Any, epic_mod: Any) -> int:
    root, ep = _resolve_repo_and_epic(args, epic_mod)
    goals = _parse_goals_arg(args.goals)
    res = lean_audit.prune_dead_branches(
        root,
        epic=ep,
        goals=goals,
        lean_root=args.lean_root,
        apply=not bool(args.dry_run),
        park=not bool(args.no_park),
    )
    if args.as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(
            f"OK (lean prune): load_bearing={len(res['load_bearing_decls'])}, "
            f"dead_branch={len(res['dead_branch_decls'])}, tagged_cards={len(res['tagged_cards'])}, "
            f"parked_cards={len(res['parked_cards'])}"
        )
    return 0


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py lean sync | audit | status | prune`` CLI subcommands."""
    ln = subparsers.add_parser("lean", help="Large-scale Lean 4 proof swarm DAG sync, soundness audit, status, and pruning")
    ln_sub = ln.add_subparsers(dest="lean_cmd", required=True)

    p_sync = ln_sub.add_parser("sync", parents=[common_parent], help="sync Lean files into disjoint LN-* cards")
    p_sync.add_argument("--repo", type=Path, default=None, help="repository root")
    p_sync.add_argument("--lean-root", dest="lean_root", type=Path, default=None, help="Lean project root directory")
    p_sync.add_argument("--goals", nargs="+", default=None, help="target goal theorem name(s) (comma or space separated)")
    p_sync.add_argument("--single-stage", dest="single_stage", action="store_true", help="omit smart-reviewer LN-A-* cards")
    p_sync.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview card sync without writing")
    p_sync.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    p_sync.set_defaults(_module_handler=_handle_lean_sync)

    p_audit = ln_sub.add_parser("audit", help="run Lean 4 soundness, anti-vacuity, and #print axioms audit")
    p_audit.add_argument("--epic", type=Path, default=None, help="optional epic folder")
    p_audit.add_argument("--repo", type=Path, default=None, help="repository root")
    p_audit.add_argument("--lean-root", dest="lean_root", type=Path, default=None, help="Lean project root directory")
    p_audit.add_argument("--goals", nargs="*", default=None, help="target goal theorem name(s)")
    p_audit.add_argument("--lake", action="store_true", help="run sandboxed `lake env lean --stdin` #print axioms check")
    p_audit.add_argument("--strict", action="store_true", help="treat vacuity and unused-premise warnings as failures")
    p_audit.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    p_audit.set_defaults(_module_handler=_handle_lean_audit)

    p_status = ln_sub.add_parser("status", help="show Lean proof completion, sorry burn-down, and load-bearing status")
    p_status.add_argument("--epic", type=Path, default=None, help="optional epic folder")
    p_status.add_argument("--repo", type=Path, default=None, help="repository root")
    p_status.add_argument("--lean-root", dest="lean_root", type=Path, default=None, help="Lean project root directory")
    p_status.add_argument("--goals", nargs="*", default=None, help="target goal theorem name(s)")
    p_status.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    p_status.set_defaults(_module_handler=_handle_lean_status)

    p_prune = ln_sub.add_parser("prune", help="tag and park non-load-bearing dead-branch lemmas without deletion")
    p_prune.add_argument("--epic", type=Path, default=None, help="epic folder whose LN-* cards will be tagged")
    p_prune.add_argument("--repo", type=Path, default=None, help="repository root")
    p_prune.add_argument("--lean-root", dest="lean_root", type=Path, default=None, help="Lean project root directory")
    p_prune.add_argument("--goals", nargs="*", default=None, help="target goal theorem name(s)")
    p_prune.add_argument("--dry-run", dest="dry_run", action="store_true", help="classify without modifying cards")
    p_prune.add_argument("--no-park", dest="no_park", action="store_true", help="tag dead-branch without deferring todo cards")
    p_prune.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    p_prune.set_defaults(_module_handler=_handle_lean_prune)
