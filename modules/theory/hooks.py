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


def site_snapshot(repo_root: Any) -> dict:
    """The ``reasoning`` section of the dashboard snapshot (present only when this module is enabled)."""
    return relations.snapshot(relations.load_graph(repo_root))
