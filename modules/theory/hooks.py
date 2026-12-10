"""Hooks the EOS core calls only when the repo config enables this module (``modules: [theory]``).

With the module off, the core never imports this file and its behaviour is unchanged.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

try:
    from . import relations  # noqa: E402
except ImportError:
    import relations  # noqa: E402

#: Card front-matter keys this module allows (lists of references).
CARD_KEYS = relations.RELATIONS

#: Typed card front-matter schema extensions for theory & Knowledge Factory cards.
CARD_SCHEMA: dict[str, str] = {
    **{rel: "list[str]" for rel in relations.RELATIONS},
    "knowledge_kind": "str",
    "valid_until": "date",
    "ttl_days": "int",
    "superseded_by": "list[str]",
}

KNOWLEDGE_KINDS = relations.KNOWLEDGE_KINDS
ttl_expired = relations.ttl_expired
stale_governance = relations.stale_governance
impact = relations.impact
normalize_knowledge_card_privacy = relations.normalize_knowledge_card_privacy
evaluate_knowledge_card_curation = relations.evaluate_knowledge_card_curation


def validate(epic: Any, cards: dict, rep: Any) -> None:
    """Add relation errors and warnings that involve this epic to the core validation report."""
    g = relations.load_graph(epic.repo_root or epic.root)
    errors, warnings = relations.check(g)
    tag = f"/{epic.name}/"
    rep.errors.extend(f"theory: {e}" for e in errors if tag in e)
    rep.warnings.extend(f"theory: {w}" for w in warnings if tag in w)


def card_kg_edges(epic_name: str, card_id: str, meta: dict) -> list[dict[str, str]]:
    src = f"card/{epic_name}/{card_id}"
    out = []
    for rel in relations.RELATIONS:
        vals = meta.get(rel)
        for raw in vals if isinstance(vals, list) else []:
            dst = relations.ref_key(str(raw), "card", epic_name, rel=rel)
            if dst:
                out.append({"from": src, "to": dst, "rel": rel})
    return out


def claim_kg_edges(epic_name: str, claim: dict) -> list[dict[str, str]]:
    src = f"claim/{epic_name}/{claim.get('id')}"
    out = []
    for rel in relations.RELATIONS:
        vals = claim.get(rel)
        for raw in vals if isinstance(vals, list) else []:
            dst = relations.ref_key(str(raw), "claim", epic_name, rel=rel)
            if dst:
                out.append({"from": src, "to": dst, "rel": rel})
    return out


def site_snapshot(repo_root: Any, *, exclude_private: bool = False) -> dict:
    """The ``reasoning`` section of the dashboard snapshot (present only when this module is enabled)."""
    return relations.snapshot(relations.load_graph(repo_root, exclude_private=exclude_private))


def _handle_theory_cmd(args: Any, epic_mod: Any) -> int:
    subcmd = str(getattr(args, "theory_cmd", "") or "").strip()
    if not subcmd:
        raise epic_mod.EosError("theory subcommand is required")

    argv: list[str] = []
    repo_arg = getattr(args, "repo", None)
    if repo_arg is not None:
        argv.extend(["--repo", str(repo_arg)])
    fmt = "json" if getattr(args, "as_json", False) else str(getattr(args, "format", "text") or "text")
    argv.extend(["--format", fmt, subcmd])

    if subcmd in ("show", "latest", "chain", "impact"):
        argv.append(str(args.ref))
        if getattr(args, "epic", None) is not None:
            argv.extend(["--epic", str(args.epic)])
        if subcmd == "chain":
            argv.extend(["--direction", str(args.direction), "--depth", str(args.depth)])
        elif subcmd == "impact":
            argv.extend(["--depth", str(args.depth)])
    elif subcmd == "relate":
        argv.extend([str(args.card), str(args.rel), str(args.target), "--epic", str(args.epic), "--note", str(args.note)])
    else:
        if getattr(args, "epic", None) is not None:
            argv.extend(["--epic", str(args.epic)])
        if subcmd == "stale-governance" and getattr(args, "now", None):
            argv.extend(["--now", str(args.now)])

    return int(relations.main(argv))


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py theory <validate|heads|contested|stale-governance|show|latest|chain|impact|relate>``."""
    th_p = subparsers.add_parser("theory", help="inspect reasoning chains, supersession heads, contested claims, and relations")
    th_sub = th_p.add_subparsers(dest="theory_cmd", required=True)

    for name, help_txt in (
        ("validate", "validate theory relation links across epics"),
        ("heads", "list live and dead supersession chain heads"),
        ("contested", "list refuted, contested, undermined, and stale-premise items"),
        ("stale-governance", "check Knowledge / SOP governance staleness"),
    ):
        sp = th_sub.add_parser(name, help=help_txt)
        sp.add_argument("--epic", type=Path, default=None, help="limit output to this epic")
        sp.add_argument("--repo", type=Path, default=None, help="repository root")
        sp.add_argument("--format", choices=("text", "json"), default="text", help="output format")
        sp.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
        if name == "stale-governance":
            sp.add_argument("--now", default=None, help="override UTC timestamp (ISO date/datetime)")
        sp.set_defaults(_module_handler=_handle_theory_cmd)

    for name, help_txt in (
        ("show", "show derived state and neighbors for a card, claim, or decision"),
        ("latest", "follow supersession to the live head"),
        ("chain", "inspect upstream/downstream support & derivation chain"),
        ("impact", "trace bounded transitive downstream impact"),
    ):
        sp = th_sub.add_parser(name, help=help_txt)
        sp.add_argument("ref", help="card/claim/decision ID or [EPIC/][kind:]ID")
        sp.add_argument("--epic", type=Path, default=None, help="epic folder used to resolve short reference")
        sp.add_argument("--repo", type=Path, default=None, help="repository root")
        sp.add_argument("--format", choices=("text", "json"), default="text", help="output format")
        sp.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
        if name == "chain":
            sp.add_argument("--direction", choices=("both", "upstream", "downstream"), default="both")
            sp.add_argument("--depth", type=int, default=64)
        elif name == "impact":
            sp.add_argument("--depth", type=int, default=8)
        sp.set_defaults(_module_handler=_handle_theory_cmd)

    rel_p = th_sub.add_parser("relate", parents=[common_parent], help="add a typed theory relation to a card")
    rel_p.add_argument("card", help="source card ID")
    rel_p.add_argument("rel", choices=relations.RELATIONS, help="relation type")
    rel_p.add_argument("target", help="target reference")
    rel_p.add_argument("--note", required=True, help="relation rationale appended to History")
    rel_p.set_defaults(_module_handler=_handle_theory_cmd)
