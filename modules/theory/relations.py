#!/usr/bin/env python3
"""EOS optional theory module: reasoning relations between cards, claims and decisions.

Relations (written as front-matter lists on cards, as list fields on claims in
``_eos/audit/claims.yaml``; decisions use their existing ``supersedes`` field):

  supersedes    A supersedes B: A is the newer version of B (same kind of item).
  supports      A supports B: A is evidence or an argument for B.
  derives_from  A derives_from B: B is a premise A was derived from (B supports A).
  refutes       A refutes B: A is a counterexample or disproof of B.
  contradicts   A contradicts B: A and B cannot both hold (symmetric).
  governs       A governs B: A (Knowledge / SOP-* / KFL-* card) governs B (card, stream:<name>, or path:<glob>).

A reference is ``[EPIC_ID/][card:|claim:|decision:]ID``. Without a kind prefix it
names an item of the same kind as the one holding the field (a ``D-YYYYMMDD-NN``
ID is always a decision); without an epic prefix it names an item in the same epic.

A verdict describes the claim that carries it; a relation describes what that item
does to another one. The item that holds the link never takes the verdict of its
target: a refuting claim is ``established`` (or ``conditional``) and its target is
``refuted``; a superseding claim keeps its own verdict and its target is
``superseded``; ``supports``, ``derives_from`` and ``contradicts`` change no verdict
(a claim derived from an open or conditional premise is at most ``conditional``).
A new version does not inherit the old one's links. A claim whose title states a
dead idea stays ``refuted``; the card or claim that killed it holds the ``refutes`` link.

Derived states are computed, never stored, and are never scientific verdicts:
``refuted`` > ``superseded`` > ``contested`` > ``undermined`` > ``stale_premise`` > ``live``.
They are review signals. Nothing here propagates a proof or a refutation automatically.

CLI (run from inside the repo):
  relations.py validate [--epic E]          errors and warnings for all relations
  relations.py show REF --epic E            one item: state, relations in and out
  relations.py latest REF --epic E          follow supersession to the live head
  relations.py chain REF --epic E           support/derivation chain, end points, refutations on the way
  relations.py heads [--epic E]             heads of supersession chains (live and dead)
  relations.py contested [--epic E]         refuted, contested, undermined and stale-premise items
  relations.py relate CARD REL TARGET --epic E --note "..."   add a relation to a card
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

_HERE = Path(__file__).resolve().parent
for _cand in (_HERE.parent.parent, _HERE.parent.parent / "framework"):
    if (_cand / "epic.py").is_file():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import epic as epic_mod  # noqa: E402
import cns_config  # noqa: E402
import cns_privacy  # noqa: E402
import cns_v19_gates  # noqa: E402

RELATIONS = ("supersedes", "supports", "derives_from", "refutes", "contradicts", "governs")
CARD_KEYS = RELATIONS
KINDS = ("card", "claim", "decision", "stream", "path")
KNOWLEDGE_KINDS = ("skill", "domain_knowledge", "data_access")
VALID_VISIBILITIES = ("public", "tracked", "private")
STATE_ORDER = ("refuted", "superseded", "contested", "undermined", "stale_premise", "live")
REF_RE = re.compile(r"^(?:(?P<epic>[A-Za-z0-9_.-]+)/)?(?:(?P<kind>card|claim|decision):)?(?P<id>[A-Za-z0-9][A-Za-z0-9_.:-]*)$")
NODE_RE = re.compile(r"^(?P<kind>card|claim|decision|stream|path)/(?P<epic>[^/]+)/(?P<id>.+)$")
_EPIC_PREFIX_RE = re.compile(r"^EPIC_\d+")


@dataclass
class Node:
    key: str  # card/EPIC/ID, claim/EPIC/ID, decision/EPIC/ID (the knowledge-graph node id)
    kind: str
    epic: str
    id: str
    title: str
    status: str = ""  # card status, claim verdict, or "" for decisions
    verdict: str | None = None  # claims only


@dataclass
class Edge:
    src: str
    rel: str
    dst: str
    raw: str  # the reference as written


@dataclass
class Graph:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    epics: dict[str, Path] = field(default_factory=dict)
    card_meta: dict[str, dict[str, Any]] = field(default_factory=dict)

    # ---- indexes -------------------------------------------------------
    def build_index(self) -> None:
        self.superseded_by: dict[str, list[str]] = defaultdict(list)
        self.supersedes: dict[str, list[str]] = defaultdict(list)
        self.premises: dict[str, list[str]] = defaultdict(list)  # conclusion -> premises
        self.conclusions: dict[str, list[str]] = defaultdict(list)  # premise -> conclusions
        self.derived_from: dict[str, list[str]] = defaultdict(list)  # conclusion -> premises named by derives_from
        self.refuted_by: dict[str, list[str]] = defaultdict(list)
        self.refutes: dict[str, list[str]] = defaultdict(list)
        self.contra: dict[str, set[str]] = defaultdict(set)
        self.governs: dict[str, list[str]] = defaultdict(list)  # governor -> governed targets
        self.governed_by: dict[str, list[str]] = defaultdict(list)  # governed target -> governors
        for e in self.edges:
            if e.rel == "supersedes":
                _add(self.superseded_by[e.dst], e.src)
                _add(self.supersedes[e.src], e.dst)
            elif e.rel == "supports":
                _add(self.premises[e.dst], e.src)
                _add(self.conclusions[e.src], e.dst)
            elif e.rel == "derives_from":
                _add(self.premises[e.src], e.dst)
                _add(self.conclusions[e.dst], e.src)
                _add(self.derived_from[e.src], e.dst)
            elif e.rel == "refutes":
                _add(self.refuted_by[e.dst], e.src)
                _add(self.refutes[e.src], e.dst)
            elif e.rel == "contradicts":
                self.contra[e.src].add(e.dst)
                self.contra[e.dst].add(e.src)
            elif e.rel == "governs":
                _add(self.governs[e.src], e.dst)
                _add(self.governed_by[e.dst], e.src)

    # ---- derived state -------------------------------------------------
    def is_refuted(self, key: str) -> bool:
        n = self.nodes.get(key)
        if n is not None and n.verdict == "refuted":
            return True
        # A refutation counts unless the refuting item itself carries a refuted verdict.
        return any(self.nodes.get(r) is None or self.nodes[r].verdict != "refuted" for r in self.refuted_by.get(key, ()))

    def counted_refuters(self, key: str) -> list[str]:
        """Refuters of ``key`` that count: every refuter except a claim whose own verdict is ``refuted``."""
        return [r for r in self.refuted_by.get(key, ()) if self.nodes.get(r) is None or self.nodes[r].verdict != "refuted"]

    def refutation(self, key: str) -> dict[str, Any]:
        """Who refutes ``key``: ``by`` lists the refuters that count, ``ignored`` those marked ``refuted`` themselves."""
        counted = self.counted_refuters(key)
        out: dict[str, Any] = {"by": counted,
                               "verdict": bool(self.nodes.get(key) and self.nodes[key].verdict == "refuted")}
        ignored = [r for r in self.refuted_by.get(key, ()) if r not in counted]
        if ignored:
            out["ignored"] = ignored
        return out

    def is_superseded(self, key: str) -> bool:
        n = self.nodes.get(key)
        return bool(self.superseded_by.get(key)) or (n is not None and n.verdict == "superseded")

    def upstream(self, key: str) -> list[str]:
        seen: list[str] = []
        todo = deque(self.premises.get(key, ()))
        while todo:
            k = todo.popleft()
            if k in seen or k == key:
                continue
            seen.append(k)
            todo.extend(self.premises.get(k, ()))
        return seen

    def state(self, key: str) -> dict[str, Any]:
        flags: dict[str, Any] = {}
        if self.is_refuted(key):
            flags["refuted"] = self.refutation(key)
        if self.is_superseded(key):
            lat = self.latest(key)
            flags["superseded"] = {"by": list(self.superseded_by.get(key, ())), "head": lat["head"], "walk": lat["status"]}
        # A contradiction is live only while neither side is refuted or superseded (the same test as validate).
        live_contra = sorted(o for o in self.contra.get(key, ()) if not self.is_refuted(o) and not self.is_superseded(o))
        if live_contra and "refuted" not in flags and "superseded" not in flags:
            flags["contested"] = {"with": live_contra}
        ups = self.upstream(key)
        bad = [u for u in ups if self.is_refuted(u)]
        if bad:
            flags["undermined"] = {"refuted_premises": bad}
        stale = [u for u in ups if self.is_superseded(u)]
        if stale:
            flags["stale_premise"] = {"superseded_premises": stale}
        primary = next((s for s in STATE_ORDER if s in flags), "live")
        return {"state": primary, "flags": flags}

    # ---- queries -------------------------------------------------------
    def latest(self, key: str, max_hops: int = 256) -> dict[str, Any]:
        """Follow supersession forward to the head. status: ok | fork | cycle | depth_exceeded | not_found."""
        if key not in self.nodes:
            return {"status": "not_found", "seed": key, "head": None, "path": [key]}
        path = [key]
        cur = key
        for _ in range(max_hops):
            succ = self.superseded_by.get(cur, [])
            if not succ:
                return {"status": "ok", "seed": key, "head": cur, "path": path}
            if len(succ) > 1:
                return {"status": "fork", "seed": key, "head": None, "path": path, "fork_at": cur, "successors": list(succ)}
            nxt = succ[0]
            if nxt in path:
                return {"status": "cycle", "seed": key, "head": None, "path": path + [nxt]}
            path.append(nxt)
            cur = nxt
        return {"status": "depth_exceeded", "seed": key, "head": None, "path": path}

    def chain(self, key: str, direction: str = "both", max_depth: int = 64) -> dict[str, Any]:
        """Walk support/derivation links. Upstream = premises (what this rests on); downstream = conclusions."""
        out: dict[str, Any] = {"seed": key, "found": key in self.nodes}
        for side, nbrs in (("upstream", self.premises), ("downstream", self.conclusions)):
            if direction not in ("both", side):
                continue
            depth = {key: 0}
            order: list[str] = []
            edges: list[tuple[str, str]] = []
            todo = deque([key])
            while todo:
                k = todo.popleft()
                if depth[k] >= max_depth:
                    continue
                for n in nbrs.get(k, ()):
                    edges.append((n, k) if side == "upstream" else (k, n))
                    if n not in depth:
                        depth[n] = depth[k] + 1
                        order.append(n)
                        todo.append(n)
            ends = [n for n in order if not nbrs.get(n)]
            if not order:
                ends = []
            out[side] = {
                "nodes": [{"key": n, "depth": depth[n], **self.state(n)} for n in order],
                "edges": [{"premise": a, "conclusion": b} for a, b in edges],
                "ends": ends,
            }
        involved = [key] + [n["key"] for side in ("upstream", "downstream") if side in out for n in out[side]["nodes"]]
        out["seed_state"] = self.state(key)
        out["refutations"] = [{"key": k, **self.refutation(k)} for k in involved if self.is_refuted(k)]
        out["contested"] = [{"key": k, "with": st["flags"]["contested"]["with"]}
                            for k, st in ((k, self.state(k)) for k in involved) if "contested" in st["flags"]]
        out["superseded"] = [{"key": k, "head": self.latest(k)["head"]} for k in involved if self.is_superseded(k)]
        return out

    def heads(self) -> list[dict[str, Any]]:
        """Heads of every supersession chain (items that supersede something and are superseded by nothing)."""
        rows = []
        for k in sorted(set(self.supersedes) | {e.dst for e in self.edges if e.rel == "supersedes"}):
            if self.superseded_by.get(k) or not self.supersedes.get(k):
                continue
            versions = 0
            todo, seen = list(self.supersedes.get(k, ())), set()
            while todo:
                x = todo.pop()
                if x in seen:
                    continue
                seen.add(x)
                versions += 1
                todo.extend(self.supersedes.get(x, ()))
            st = self.state(k)
            rows.append({"head": k, "older_versions": versions, "live": st["state"] not in ("refuted",), **st})
        return rows

    def contested(self) -> dict[str, list[dict[str, Any]]]:
        out: dict[str, list[dict[str, Any]]] = {"refuted": [], "contested": [], "undermined": [], "stale_premise": []}
        for k in sorted(self.nodes):
            st = self.state(k)
            for flag in out:
                if flag in st["flags"] and (flag != "stale_premise" or not self.is_superseded(k)):
                    out[flag].append({"key": k, "title": self.nodes[k].title, **st["flags"][flag]})
        return out

    def neighbours(self, key: str) -> dict[str, list[dict[str, str]]]:
        return {
            "out": [{"rel": e.rel, "to": e.dst} for e in self.edges if e.src == key],
            "in": [{"rel": e.rel, "from": e.src} for e in self.edges if e.dst == key],
        }

    def impact(self, key: str, max_depth: int = 8) -> dict[str, Any]:
        """Compute bounded cycle-safe transitive downstream impact across governs, supports, derives_from, and supersedes."""
        return impact(self, key, max_depth=max_depth)


def snapshot(g: "Graph") -> dict[str, Any]:
    """Data for the dashboard's Reasoning view: linked items with derived states, edges, chains and problems."""
    involved = sorted({e.src for e in g.edges} | {e.dst for e in g.edges})
    nodes = []
    for k in involved:
        n = g.nodes[k]
        st = g.state(k)
        nodes.append({"key": k, "kind": n.kind, "epic": n.epic, "id": n.id, "title": n.title, "status": n.status,
                      "verdict": n.verdict, "state": st["state"], "flags": st["flags"]})
    heads = []
    for row in g.heads():
        order, todo, seen = [], [row["head"]], set()
        while todo:  # every older version, newest first (breadth-first back along supersedes)
            x = todo.pop(0)
            if x in seen:
                continue
            seen.add(x)
            order.append(x)
            todo.extend(g.supersedes.get(x, ()))
        heads.append({**row, "versions": order})
    errors, warnings = check(g)
    con = g.contested()
    return {
        "relations": list(RELATIONS),
        "nodes": nodes,
        "edges": [{"from": e.src, "rel": e.rel, "to": e.dst} for e in g.edges],
        "heads": heads,
        "contested": con,
        "errors": errors,
        "warnings": warnings,
        "counts": {
            "links": len(g.edges),
            "live_heads": sum(1 for h in heads if h["live"]),
            "dead_heads": sum(1 for h in heads if not h["live"]),
            **{k: len(v) for k, v in con.items()},
            "errors": len(errors),
        },
    }


def _add(lst: list[str], x: str) -> None:
    if x not in lst:
        lst.append(x)


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def find_epics(repo_root: Path) -> dict[str, Path]:
    """Every epic folder with an ``_eos/`` under the repo root, keyed by its EOS display name."""
    out: dict[str, Path] = {}
    for meta_name in ("_cns", "_eos"):
        for cns_dir in sorted(repo_root.glob(f"**/{meta_name}")):
            if any(part.startswith(".") or part in ("node_modules", "__pycache__") for part in cns_dir.relative_to(repo_root).parts[:-1]):
                continue
            if not (cns_dir / "work").is_dir():
                continue
            root = cns_dir.parent
            out.setdefault(epic_mod.Epic(root).name, root)
    return out


def _load_claims(root: Path) -> list[dict[str, Any]]:
    if not any((root / m / "audit" / "claims.yaml").is_file() for m in ("_cns", "_eos")):
        return []
    try:
        import claim_store
        data = claim_store.read_registry(root)
    except Exception:  # noqa: BLE001 — the audit validator reports registry problems
        return []
    claims = data.get("claims") if isinstance(data, dict) else None
    return [c for c in claims or [] if isinstance(c, dict) and isinstance(c.get("id"), str)]


def resolve_ref(raw: str, holder_kind: str, holder_epic: str, epics: dict[str, Path]) -> tuple[str | None, str | None]:
    """Node key for a reference, or (None, error)."""
    if isinstance(raw, str) and NODE_RE.match(raw.strip()):
        return raw.strip(), None
    m = REF_RE.match(raw.strip()) if isinstance(raw, str) else None
    if not m:
        return None, f"malformed reference {raw!r} (expected [EPIC_ID/][card:|claim:|decision:]ID)"
    ep = m.group("epic") or holder_epic
    if ep not in epics:
        return None, f"reference {raw!r}: epic {ep} not found in this repository"
    rid = m.group("id")
    kind = m.group("kind") or ("decision" if epic_mod.D_ID_RE.match(rid) else holder_kind)
    return f"{kind}/{ep}/{rid}", None


def ref_key(raw: str, holder_kind: str, holder_epic: str, rel: str = "") -> str | None:
    """Node key for a reference without checking that the target exists (for graph rendering)."""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    if NODE_RE.match(s):
        return s
    if s.startswith(("stream:", "streams:")):
        sname = s.split(":", 1)[1].strip()
        return f"stream/{sname}" if sname else None
    if s.startswith("stream/"):
        sname = s[7:].strip()
        return f"stream/{sname}" if sname else None
    if s.startswith("path:"):
        pname = s[5:].strip()
        return f"path/{pname}" if pname else None
    if s.startswith("path/"):
        pname = s[5:].strip()
        return f"path/{pname}" if pname else None
    if rel == "governs" and _looks_like_path_target(s, {}):
        return f"path/{s}"
    m = REF_RE.match(s)
    if not m:
        return None
    rid = m.group("id")
    kind = m.group("kind") or ("decision" if epic_mod.D_ID_RE.match(rid) else holder_kind)
    return f"{kind}/{m.group('epic') or holder_epic}/{rid}"


def _looks_like_path_target(raw: str, epics: Mapping[str, Path]) -> bool:
    s = raw.strip()
    if not s or s.startswith(("card:", "claim:", "decision:")):
        return False
    if NODE_RE.match(s):
        return False
    if s.startswith(("./", "/", "../")) or "*" in s or "?" in s:
        return True
    if "/" in s:
        head = s.split("/", 1)[0]
        if head in epics or _EPIC_PREFIX_RE.match(head):
            return False
        return True
    if "." in s:
        return True
    return False


def _resolve_governs_target(
    raw: str,
    holder_kind: str,
    holder_epic: str,
    g: Graph,
) -> tuple[str | None, str | None]:
    s = raw.strip() if isinstance(raw, str) else ""
    if not s:
        return None, f"malformed reference {raw!r}"
    if s.startswith(("stream:", "streams:")):
        sname = s.split(":", 1)[1].strip()
        if not sname:
            return None, f"malformed stream reference {raw!r}"
        dst = f"stream/{sname}"
        g.nodes.setdefault(dst, Node(dst, "stream", holder_epic, sname, f"stream:{sname}"))
        return dst, None
    if s.startswith("stream/"):
        sname = s[7:].strip()
        if not sname:
            return None, f"malformed stream reference {raw!r}"
        dst = f"stream/{sname}"
        g.nodes.setdefault(dst, Node(dst, "stream", holder_epic, sname, f"stream:{sname}"))
        return dst, None
    if s.startswith("path:"):
        pname = s[5:].strip()
        if not pname:
            return None, f"malformed path reference {raw!r}"
        dst = f"path/{pname}"
        g.nodes.setdefault(dst, Node(dst, "path", holder_epic, pname, pname))
        return dst, None
    if s.startswith("path/"):
        pname = s[5:].strip()
        if not pname:
            return None, f"malformed path reference {raw!r}"
        dst = f"path/{pname}"
        g.nodes.setdefault(dst, Node(dst, "path", holder_epic, pname, pname))
        return dst, None

    dst, err = resolve_ref(s, holder_kind, holder_epic, g.epics)
    if err is None and dst in g.nodes:
        return dst, None
    if _looks_like_path_target(s, g.epics):
        dst = f"path/{s}"
        g.nodes.setdefault(dst, Node(dst, "path", holder_epic, s, s))
        return dst, None
    if err:
        return None, err
    return dst, None


def load_graph(repo_root: Path | None = None, *, exclude_private: bool = False) -> Graph:
    repo_root = (repo_root or epic_mod.find_repo_root(Path.cwd().resolve()) or Path.cwd()).resolve()
    all_epics = find_epics(repo_root)
    policy = cns_privacy.load_privacy_policy(repo_root) if exclude_private else {}
    configured_streams = cns_privacy._load_all_configured_streams(repo_root) if exclude_private else []
    priv_epic_names: set[str] = set()
    priv_stream_ids: set[str] = set()
    if exclude_private:
        priv_stream_ids = {
            str(s.get("id") or "").strip().lower()
            for s in configured_streams
            if isinstance(s, dict) and bool(s.get("private", False)) and str(s.get("id") or "").strip()
        }
        filtered_epics: dict[str, Path] = {}
        for ep_name, ep_path in all_epics.items():
            if cns_privacy.is_epic_in_private_stream(
                repo_root,
                ep_path,
                policy=policy,
                configured_streams=configured_streams,
            ):
                priv_epic_names.add(ep_name)
            else:
                filtered_epics[ep_name] = ep_path
        epics_map = filtered_epics
    else:
        epics_map = all_epics

    g = Graph(epics=epics_map)
    excluded_keys: set[str] = set()
    pending: list[tuple[str, str, str, str, str]] = []  # holder key, rel, raw, holder kind, holder epic
    for ep_name, root in g.epics.items():
        ep = epic_mod.Epic(root)
        cards, _errs = epic_mod.load_cards(ep)
        for c in cards.values():
            if c.error:
                continue
            key = f"card/{ep_name}/{c.id}"
            if exclude_private and cns_privacy.card_matches_private_policy(
                card_meta=c.meta,
                policy=policy,
                repo_root=repo_root,
            ):
                excluded_keys.add(key)
                continue
            g.nodes[key] = Node(key, "card", ep_name, c.id, c.title, c.status)
            g.card_meta[key] = dict(c.meta)
            for rel in RELATIONS:
                for raw in c.lst(rel):
                    pending.append((key, rel, raw, "card", ep_name))
        for cl in _load_claims(root):
            key = f"claim/{ep_name}/{cl['id']}"
            verdict = str(cl.get("verdict") or "") or None
            g.nodes[key] = Node(key, "claim", ep_name, cl["id"], str(cl.get("title") or ""), verdict or "", verdict)
            for rel in RELATIONS:
                vals = cl.get(rel)
                if vals in (None, []):
                    continue
                if not isinstance(vals, list) or not all(isinstance(v, str) and v.strip() for v in vals):
                    g.errors.append(f"{key}: '{rel}' must be a list of non-empty strings")
                    continue
                for raw in vals:
                    pending.append((key, rel, raw, "claim", ep_name))
        decisions, _derrs = epic_mod.load_decisions(ep)
        for d in decisions:
            key = f"decision/{ep_name}/{d.id}"
            g.nodes[key] = Node(key, "decision", ep_name, d.id, d.title)
            for sup in d.supersedes():
                pending.append((key, "supersedes", sup, "decision", ep_name))
    for holder, rel, raw, hkind, hep in pending:
        if exclude_private:
            raw_clean = str(raw or "").strip()
            if raw_clean.startswith(("stream:", "streams:")):
                sname = raw_clean.split(":", 1)[1].strip().lower()
                if sname in priv_stream_ids:
                    continue
            elif raw_clean.startswith("stream/"):
                sname = raw_clean[7:].strip().lower()
                if sname in priv_stream_ids:
                    continue
            m_priv = REF_RE.match(raw_clean)
            if m_priv and (m_priv.group("epic") or hep) in priv_epic_names:
                continue
        if rel == "governs":
            dst, err = _resolve_governs_target(raw, hkind, hep, g)
        else:
            dst, err = resolve_ref(raw, hkind, hep, g.epics)
        if exclude_private and dst in excluded_keys:
            continue
        if err:
            if exclude_private and any(f"epic {pn} not found" in err for pn in priv_epic_names):
                continue
            g.errors.append(f"{holder}: {rel}: {err}")
            continue
        if dst not in g.nodes:
            g.errors.append(f"{holder}: {rel} {raw!r}: no such item ({dst})")
            continue
        if dst == holder:
            g.errors.append(f"{holder}: {rel} points at itself")
            continue
        g.edges.append(Edge(holder, rel, dst, raw))
    g.build_index()
    return g


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def _cycles(adj: dict[str, list[str]]) -> list[list[str]]:
    """Every elementary cycle found by DFS (one representative per back edge)."""
    color: dict[str, int] = {}
    found: list[list[str]] = []
    for start in sorted(adj):
        if color.get(start):
            continue
        stack = [(start, iter(adj.get(start, ())))]
        path = [start]
        color[start] = 1
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                stack.pop()
                path.pop()
                color[node] = 2
                continue
            c = color.get(nxt, 0)
            if c == 1:
                found.append(path[path.index(nxt):] + [nxt])
            elif c == 0:
                color[nxt] = 1
                path.append(nxt)
                stack.append((nxt, iter(adj.get(nxt, ()))))
    return found


def _epic_meta(root: Path) -> dict[str, Any]:
    path = root / "_cns" / "EPIC.md"
    if not path.is_file():
        path = root / "_eos" / "EPIC.md"
    try:
        fm, _body, _n = epic_mod.split_front_matter(path.read_text(encoding="utf-8"))
        meta = epic_mod.yaml.safe_load(fm) if fm else None
    except (OSError, ValueError, epic_mod.yaml.YAMLError):  # the core validator reports an unreadable EPIC.md
        return {}
    return meta if isinstance(meta, dict) else {}


def check_epics(epics: dict[str, Path]) -> list[str]:
    """Warnings where two epics of this repository disagree about which supersedes which.

    The same rule as for claims: the epic that holds ``supersedes`` keeps its own status, and the epic it
    replaces carries ``status: superseded`` and names it in ``superseded_by``. An entry may name an epic by
    its EOS name, its folder name or its ``id``. Entries that name no epic of this repository (an older plan,
    an epic kept elsewhere) are not checked, and an epic whose EPIC.md cannot be read is left to the core
    validator.
    """
    meta = {name: m for name, m in ((name, _epic_meta(root)) for name, root in epics.items()) if m}
    alias: dict[str, set[str]] = defaultdict(set)
    for name in meta:
        for a in (name, epics[name].name, meta[name].get("id")):
            if isinstance(a, str) and a.strip():
                alias[a.strip()].add(name)

    def entries(name: str, key: str) -> list[str]:
        """Epics of this repository named in ``key`` (an entry that fits two epics is left out)."""
        raw = meta[name].get(key)
        out: list[str] = []
        for x in raw if isinstance(raw, list) else ():
            hit = alias.get(x.strip(), ()) if isinstance(x, str) else ()
            if len(hit) == 1:
                _add(out, next(iter(hit)))
        return out

    def names(name: str, key: str) -> list[str]:
        return [x for x in entries(name, key) if x != name]

    successors: dict[str, list[str]] = defaultdict(list)
    for b in sorted(meta):
        for a in names(b, "supersedes"):
            successors[a].append(b)

    warns: list[str] = []
    for b in sorted(meta):
        for key in ("supersedes", "superseded_by"):
            if b in entries(b, key):
                warns.append(f"epic/{b}/EPIC.md: lists itself in {key}; remove the entry")
        for a in names(b, "supersedes"):
            if a in names(b, "superseded_by"):
                warns.append(f"epic/{b}/EPIC.md: lists {a} in both supersedes and superseded_by; an epic names the "
                             "epic it replaces in supersedes and the epic that replaces it in superseded_by")
                continue
            status = meta[a].get("status")
            wrong, fix = [], []
            if status != "superseded":
                wrong.append(f"its status is {status}")
                fix.append("set status superseded")
            if b not in names(a, "superseded_by"):
                wrong.append(f"its superseded_by does not name {b}")
                fix.append(f"add {b} to superseded_by")
            if wrong:
                warns.append(f"epic/{a}/EPIC.md: epic {b} supersedes this epic, but {' and '.join(wrong)}; "
                             f"{' and '.join(fix)} (or remove {a} from supersedes in epic/{b}/EPIC.md)")
        for c in names(b, "superseded_by"):
            if c not in names(b, "supersedes") and b not in names(c, "supersedes"):
                warns.append(f"epic/{b}/EPIC.md: superseded_by {c}, but epic/{c}/EPIC.md does not list {b} in "
                             "supersedes; record the link on the newer epic, or remove it here")
        if len(successors.get(b, ())) > 1:
            warns.append(f"epic/{b}/EPIC.md: superseded by {len(successors[b])} epics ("
                         + ", ".join(f"epic/{c}/EPIC.md" for c in successors[b])
                         + "): one epic replaces another; make one of them supersede the other")
        raw_by = meta[b].get("superseded_by")
        if (meta[b].get("status") == "superseded" and names(b, "supersedes") and not successors.get(b)
                and not names(b, "superseded_by") and not (isinstance(raw_by, list) and raw_by)):
            warns.append(f"epic/{b}/EPIC.md: status superseded but it supersedes {', '.join(names(b, 'supersedes'))} "
                         "and nothing supersedes it; the newer epic keeps its own status, and superseded is the "
                         "status of the epic it replaces")
    return warns


def _dead_premises(g: "Graph", key: str) -> tuple[list[str], list[str]]:
    """Refuted premises that undercut ``key``: its refuted ``derives_from`` premises, and every premise when all are refuted.

    A refuted supporter beside a live premise does not undercut the item (the derived state ``undermined`` still shows it).
    """
    prem = list(g.premises.get(key, ()))
    dead = [p for p in prem if g.is_refuted(p)]
    return [p for p in dead if p in g.derived_from.get(key, ())], (dead if prem and len(dead) == len(prem) else [])


def check(g: Graph) -> tuple[list[str], list[str]]:
    errors = list(g.errors)
    warnings = list(g.warnings)
    # Supersession: same kind, no cycles, one live head per chain (no forks).
    for e in g.edges:
        if e.rel == "supersedes" and e.src in g.nodes and e.dst in g.nodes and g.nodes[e.src].kind != g.nodes[e.dst].kind:
            errors.append(f"{e.src}: supersedes {e.dst}: an item can only supersede an item of the same kind")
    for cyc in _cycles(g.supersedes):
        errors.append("supersession cycle: " + " -> ".join(cyc))
    for k, succ in sorted(g.superseded_by.items()):
        if len(succ) > 1:
            errors.append(f"{k} is superseded by {len(succ)} items ({', '.join(succ)}): a chain needs one live head; "
                          "make one supersede the other, or record that they contradict")
    # Support / derivation: no circular reasoning; no item both supports and refutes the same target.
    for cyc in _cycles(g.conclusions):
        errors.append("circular support/derivation: " + " -> ".join(cyc))
    supp = {(e.src, e.dst) for e in g.edges if e.rel in ("supports",)} | {(e.dst, e.src) for e in g.edges if e.rel == "derives_from"}
    for e in g.edges:
        if e.rel in ("refutes", "contradicts") and ((e.src, e.dst) in supp or (e.dst, e.src) in supp):
            errors.append(f"{e.src} both supports and {e.rel} {e.dst}")
    # Coherence with verdicts and card status (review signals).
    for k, n in sorted(g.nodes.items()):
        has_succ = bool(g.superseded_by.get(k))
        live_refuters = g.counted_refuters(k)
        if n.kind == "claim":
            # The claim that holds a link keeps the verdict of its own content; the passive verdict goes on the target.
            if n.verdict == "superseded" and not has_succ:
                if g.supersedes.get(k):
                    warnings.append(f"{k}: verdict superseded but it supersedes {', '.join(g.supersedes[k])} and nothing "
                                    "supersedes it; the newer claim keeps its own verdict (established, conditional or "
                                    "open), and superseded is the verdict of the claim it replaces")
                else:
                    warnings.append(f"{k}: verdict superseded but no item records that it supersedes this claim")
            if has_succ and n.verdict in ("established", "conditional", "open"):
                warnings.append(f"{k}: superseded by {', '.join(g.superseded_by[k])} but verdict is {n.verdict}; set superseded (refuted stays refuted)")
            if live_refuters and n.verdict in ("established", "conditional"):
                warnings.append(f"{k}: verdict {n.verdict} but refuted by {', '.join(live_refuters)}; review both")
            if n.verdict == "refuted" and not live_refuters:
                ignored = g.refuted_by.get(k)
                none = (f"its only refuter(s) {', '.join(ignored)} are marked refuted and do not count" if ignored
                        else "nothing refutes it")
                if g.refutes.get(k):
                    # A disproof that was itself disproved (a refuter that counts exists) is a correct record: no warning.
                    warnings.append(f"{k}: verdict refuted but it refutes {', '.join(g.refutes[k])} and {none}; a "
                                    "refuting claim is established (or conditional), and a refuter marked refuted is ignored")
                else:
                    warnings.append(f"{k}: verdict refuted but "
                                    + (none if ignored else "no item records that it refutes this claim")
                                    + "; name the disproof with a refutes link, on the card that did the work or on "
                                    "the claim that states the disproof (if this claim is itself the record of a "
                                    "disproof, its verdict is established or conditional and its title should say so)")
            if n.verdict == "open" and g.refutes.get(k):
                warnings.append(f"{k}: verdict open but it refutes {', '.join(g.refutes[k])}; a claim that refutes is "
                                "established (or conditional). Until the disproof is settled, record contradicts instead")
            if n.verdict in ("established", "conditional"):
                dead_derived, all_dead = _dead_premises(g, k)
                if dead_derived:
                    warnings.append(f"{k}: verdict {n.verdict} but it derives_from {', '.join(dead_derived)}, which is "
                                    "refuted; review")
                elif all_dead:
                    warnings.append(f"{k}: verdict {n.verdict} but every premise it has ({', '.join(all_dead)}) is "
                                    "refuted; review (support from a refuted item does not count)")
            if n.verdict == "established":
                weak = [f"{p} ({g.nodes[p].verdict})" for p in g.derived_from.get(k, ())
                        if p in g.nodes and g.nodes[p].kind == "claim" and g.nodes[p].verdict in ("open", "conditional")]
                if weak:
                    warnings.append(f"{k}: verdict established but it derives_from {', '.join(weak)}; a claim that "
                                    "rests on an open or conditional premise is conditional")
        if live_refuters and k not in {x for r in live_refuters for x in g.refuted_by.get(r, ())}:
            # (mutual refutation is reported below)
            dead = [r for r in live_refuters if g.is_refuted(r)]
            stale = [r for r in live_refuters if r not in dead and g.is_superseded(r)]
            if len(dead) + len(stale) == len(live_refuters):  # no refuter is both unrefuted and the latest version
                heads = sorted({h for h in (g.latest(r)["head"] for r in stale)
                                if h and h not in stale and h not in g.refuted_by.get(k, ())})
                restate = ("a new version does not inherit links: restate the refutation on the latest version"
                           f"{' (' + ', '.join(heads) + ')' if heads else ''} if it still holds, or remove the link")
                review = ("review whether it still stands refuted (if it does, record the refutation on a live "
                          "item; if not, remove the link)")
                if not stale:
                    warnings.append(f"{k}: refuted only by {', '.join(dead)}, each of which is itself refuted; {review}")
                elif not dead:
                    warnings.append(f"{k}: refuted only by superseded item(s) {', '.join(stale)}; {restate}")
                else:
                    warnings.append(f"{k}: refuted only by items that are themselves refuted ({', '.join(dead)}) or "
                                    f"superseded ({', '.join(stale)}); {review}" + (f"; {restate}" if heads else ""))
        if n.kind == "card" and has_succ and n.status in epic_mod.OPEN_STATUSES and n.status != "deferred":
            warnings.append(f"{k}: superseded by {', '.join(g.superseded_by[k])} but still {n.status}; close it")
        marked = n.verdict == "refuted"
        mutual = [r for r in g.refuted_by.get(k, ()) if k in g.refuted_by.get(r, ())
                  and marked == bool(g.nodes.get(r) and g.nodes[r].verdict == "refuted")]
        for r in mutual:
            if k < r:
                warnings.append(f"{k} and {r} refute each other; settle which stands (give the claim that fell "
                                "the verdict refuted, or remove its link)")
    for row in g.heads():
        head = row["head"]
        if row["state"] == "refuted":
            warnings.append(f"supersession chain ends in a refuted item {head}: no live version")
        elif head in g.nodes and g.nodes[head].kind != "claim":  # a claim's premises are checked with its verdict above
            dead_derived, all_dead = _dead_premises(g, head)
            if dead_derived or all_dead:
                warnings.append(f"live head {head} rests on refuted premise(s) {', '.join(dead_derived or all_dead)}; review")
    seen_pairs = set()
    for k, others in sorted(g.contra.items()):
        for o in sorted(others):
            pair = tuple(sorted((k, o)))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            if all(not g.is_refuted(x) and not g.is_superseded(x) for x in pair):
                warnings.append(f"contested: {pair[0]} contradicts {pair[1]} and neither is refuted or superseded")
    warnings.extend(check_epics(g.epics))
    for k, meta in sorted(g.card_meta.items()):
        raw_kind = meta.get("knowledge_kind")
        if raw_kind is not None:
            norm_kind = str(raw_kind).strip().lower()
            if norm_kind not in KNOWLEDGE_KINDS:
                errors.append(
                    f"{k}: unknown knowledge_kind {raw_kind!r} (expected one of {', '.join(KNOWLEDGE_KINDS)})"
                )
            elif norm_kind == "data_access":
                vis = str(meta.get("visibility") or "").strip().lower()
                if vis and vis != "private":
                    errors.append(
                        f"{k}: knowledge_kind 'data_access' defaults strictly to visibility 'private' (got {vis!r})"
                    )
    return errors, warnings


# ---------------------------------------------------------------------------
# Knowledge Factory: 3-pillar privacy, TTL, stale governance, bounded impact
# ---------------------------------------------------------------------------

_ISO_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_EOS_DATE_TIME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})$")
_CLOSED_CARD_STATUSES = frozenset({"done", "dropped", "moved", "closed"})


def _card_mapping(card: Any) -> Mapping[str, Any]:
    if isinstance(card, Mapping):
        if "id" not in card and isinstance(card.get("meta"), Mapping):
            return card["meta"]
        return card
    meta = getattr(card, "meta", None)
    if isinstance(meta, Mapping):
        return meta
    raise TypeError(f"Expected card mapping, got {type(card).__name__}")


def _coerce_now_utc(now_utc: datetime | str | None) -> datetime:
    if now_utc is None:
        return datetime.now(timezone.utc)
    if isinstance(now_utc, datetime):
        return now_utc.replace(tzinfo=timezone.utc) if now_utc.tzinfo is None else now_utc.astimezone(timezone.utc)
    if isinstance(now_utc, date):
        return datetime(now_utc.year, now_utc.month, now_utc.day, 0, 0, 0, tzinfo=timezone.utc)
    if isinstance(now_utc, str):
        parsed = _parse_utc_dt(now_utc, end_of_day_if_date_only=False)
        if parsed is not None:
            return parsed
    raise ValueError(f"Invalid now_utc timestamp: {now_utc!r}")


def _parse_utc_dt(raw: Any, *, end_of_day_if_date_only: bool = False) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=timezone.utc) if raw.tzinfo is None else raw.astimezone(timezone.utc)
    if isinstance(raw, date):
        if end_of_day_if_date_only:
            return datetime(raw.year, raw.month, raw.day, 23, 59, 59, 999999, tzinfo=timezone.utc)
        return datetime(raw.year, raw.month, raw.day, 0, 0, 0, tzinfo=timezone.utc)
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    if _ISO_DATE_ONLY_RE.fullmatch(s):
        try:
            d = date.fromisoformat(s)
        except ValueError:
            return None
        if end_of_day_if_date_only:
            return datetime(d.year, d.month, d.day, 23, 59, 59, 999999, tzinfo=timezone.utc)
        return datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=timezone.utc)
    m_eos = _EOS_DATE_TIME_RE.fullmatch(s)
    if m_eos:
        s = f"{m_eos.group(1)}T{m_eos.group(2)}:00+00:00"
    elif s.endswith("Z") or s.endswith("z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _ttl_days_value(raw: Any) -> int | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            return int(raw.strip())
        except ValueError:
            return -1
    return -1


def ttl_expired(card: Mapping[str, Any], now_utc: datetime | str | None = None) -> bool:
    """Return True if a knowledge card's ``valid_until`` or ``ttl_days`` + ``updated``/``created`` has expired."""
    meta = _card_mapping(card)
    now_dt = _coerce_now_utc(now_utc)

    raw_until = meta.get("valid_until")
    if raw_until is not None and str(raw_until).strip() != "":
        until_dt = _parse_utc_dt(raw_until, end_of_day_if_date_only=True)
        if until_dt is None:
            return True  # fail closed on malformed valid_until
        if now_dt > until_dt:
            return True

    raw_ttl = meta.get("ttl_days")
    if raw_ttl is not None and str(raw_ttl).strip() != "":
        ttl_days = _ttl_days_value(raw_ttl)
        if ttl_days is None or ttl_days <= 0:
            return True  # fail closed on invalid or non-positive ttl_days
        anchor_raw = meta.get("updated") or meta.get("created")
        anchor_dt = _parse_utc_dt(anchor_raw, end_of_day_if_date_only=False)
        if anchor_dt is None:
            return True  # fail closed when ttl_days is set without a valid updated/created anchor
        if now_dt > (anchor_dt + timedelta(days=ttl_days)):
            return True

    return False


def _string_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, str):
        s = val.strip()
        return [s] if s else []
    if isinstance(val, (list, tuple, set)):
        out: list[str] = []
        for item in val:
            s = str(item or "").strip()
            if s and s not in out:
                out.append(s)
        return out
    return []


def _short_card_ref(raw: str) -> str:
    s = str(raw or "").strip()
    if NODE_RE.match(s):
        return s.split("/", 2)[2]
    m = REF_RE.match(s)
    if m:
        return m.group("id")
    return s


def normalize_knowledge_card_privacy(card: Mapping[str, Any]) -> dict[str, Any]:
    """Enforce Knowledge Factory 3-pillar privacy defaults (``data_access`` -> strictly ``private``)."""
    meta = dict(_card_mapping(card))
    raw_kind = str(meta.get("knowledge_kind") or "").strip().lower()
    raw_vis = str(meta.get("visibility") or "").strip().lower()

    if raw_kind == "data_access":
        if not raw_vis:
            meta["visibility"] = "private"
            eff_vis = "private"
            privacy_ok = True
        else:
            eff_vis = raw_vis
            privacy_ok = raw_vis == "private"
    else:
        eff_vis = raw_vis or "tracked"
        if "visibility" not in meta or meta.get("visibility") is None:
            meta["visibility"] = eff_vis
        privacy_ok = eff_vis in VALID_VISIBILITIES

    return {
        "card": meta,
        "knowledge_kind": raw_kind,
        "effective_visibility": eff_vis,
        "privacy_policy_ok": privacy_ok,
    }


def evaluate_knowledge_card_curation(
    card: Mapping[str, Any],
    *,
    now_utc: datetime | str | None = None,
    no_layer1_target: bool | None = None,
    repo_root: Path | str | None = None,
) -> dict[str, Any]:
    """Evaluate a Knowledge Factory card through ``cns_v19_gates.evaluate_knowledge_curation_gate``."""
    meta = _card_mapping(card)
    priv = normalize_knowledge_card_privacy(meta)
    kind = priv["knowledge_kind"]
    schema_valid = kind in KNOWLEDGE_KINDS

    raw_until = meta.get("valid_until")
    if raw_until is not None and str(raw_until).strip() != "":
        if _parse_utc_dt(raw_until, end_of_day_if_date_only=True) is None:
            schema_valid = False
    raw_ttl = meta.get("ttl_days")
    if raw_ttl is not None and str(raw_ttl).strip() != "":
        ttl_days = _ttl_days_value(raw_ttl)
        if ttl_days is None or ttl_days <= 0:
            schema_valid = False

    expired = ttl_expired(meta, now_utc=now_utc)
    ttl_valid = not expired

    if no_layer1_target is None:
        try:
            import cns_skills  # noqa: E402
            targets = _string_list(meta.get("target_paths")) + _string_list(meta.get("owns_paths")) + _string_list(meta.get("governs"))
            body_text = str(meta.get("body") or meta.get("scope") or "")
            scan = cns_skills.scan_skill_content(body_text, target_paths=targets, repo_root=repo_root)
            eff_no_l1 = not bool(scan.get("touches_layer1_or_policy"))
            scan_clean = bool(scan.get("trust_scan_clean"))
        except Exception:  # noqa: BLE001
            eff_no_l1 = True
            scan_clean = True
    else:
        eff_no_l1 = bool(no_layer1_target)
        scan_clean = True

    not_quarantined = (
        not bool(meta.get("quarantine"))
        and str(meta.get("trust_tier") or "").strip().lower() != "quarantined"
        and str(meta.get("status") or "").strip().lower() != "quarantined"
        and scan_clean
    )
    evidence_present = bool(
        _string_list(meta.get("evidence"))
        or _string_list(meta.get("supports"))
        or _string_list(meta.get("derives_from"))
        or meta.get("evidence_hashes")
        or bool(meta.get("has_evidence_citation"))
    )

    decision = cns_v19_gates.evaluate_knowledge_curation_gate(
        privacy_policy_ok=bool(priv["privacy_policy_ok"]),
        evidence_present=evidence_present,
        no_layer1_target=eff_no_l1,
        ttl_valid=ttl_valid,
        not_quarantined=not_quarantined,
        schema_valid=schema_valid,
    )
    return {
        "allowed": decision == "allow_knowledge_curation",
        "decision": decision,
        "knowledge_kind": kind,
        "effective_visibility": priv["effective_visibility"],
        "ttl_expired": expired,
        "checks": {
            "privacy_policy_ok": bool(priv["privacy_policy_ok"]),
            "evidence_present": evidence_present,
            "no_layer1_target": eff_no_l1,
            "ttl_valid": ttl_valid,
            "not_quarantined": not_quarantined,
            "schema_valid": schema_valid,
        },
    }


def stale_governance(
    cards: Iterable[Mapping[str, Any]],
    now_utc: datetime | str | None = None,
) -> list[dict[str, Any]]:
    """Detect active cards governed by expired, superseded, or refuted knowledge cards."""
    now_dt = _coerce_now_utc(now_utc)
    card_list = [dict(_card_mapping(c)) for c in cards]
    by_id: dict[str, dict[str, Any]] = {}
    for c in card_list:
        cid = str(c.get("id") or "").strip()
        if cid:
            by_id[cid] = c

    superseded_by_map: dict[str, list[str]] = defaultdict(list)
    refuted_by_map: dict[str, list[str]] = defaultdict(list)

    for c in card_list:
        cid = str(c.get("id") or "").strip()
        if not cid:
            continue
        verdict = str(c.get("verdict") or "").strip().lower()
        status = str(c.get("status") or "").strip().lower()
        for target in _string_list(c.get("supersedes")):
            _add(superseded_by_map[_short_card_ref(target)], cid)
        for sup_by in _string_list(c.get("superseded_by")):
            _add(superseded_by_map[cid], _short_card_ref(sup_by))
        if verdict != "refuted" and status != "refuted":
            for target in _string_list(c.get("refutes")):
                _add(refuted_by_map[_short_card_ref(target)], cid)

    findings: list[dict[str, Any]] = []
    for gov in card_list:
        gov_id = str(gov.get("id") or "").strip()
        if not gov_id:
            continue
        targets = _string_list(gov.get("governs"))
        if not targets:
            continue

        expired = ttl_expired(gov, now_utc=now_dt)
        gov_verdict = str(gov.get("verdict") or "").strip().lower()
        gov_status = str(gov.get("status") or "").strip().lower()
        sup_by = sorted(superseded_by_map.get(gov_id, ()))
        ref_by = sorted(refuted_by_map.get(gov_id, ()))
        superseded = bool(sup_by) or gov_verdict == "superseded" or gov_status == "superseded"
        refuted = bool(ref_by) or gov_verdict == "refuted" or gov_status == "refuted"

        reasons: list[str] = []
        if expired:
            reasons.append("expired")
        if superseded:
            reasons.append("superseded")
        if refuted:
            reasons.append("refuted")
        if not reasons:
            continue

        for raw_target in targets:
            tid = _short_card_ref(raw_target)
            target_card = by_id.get(tid)
            if target_card is not None:
                t_status = str(target_card.get("status") or "").strip().lower()
                if t_status in _CLOSED_CARD_STATUSES:
                    continue
                resolved_target = tid
            else:
                # Non-card targets (streams/paths) are standing active surfaces; dangling card refs are not active cards.
                if not (
                    raw_target.startswith(("stream:", "streams:", "stream/", "path:", "path/"))
                    or _looks_like_path_target(raw_target, {})
                ):
                    continue
                t_status = "active"
                resolved_target = raw_target
            findings.append(
                {
                    "card_id": resolved_target,
                    "card_status": t_status or "todo",
                    "governed_by": gov_id,
                    "reasons": list(reasons),
                    "expired": expired,
                    "superseded": superseded,
                    "refuted": refuted,
                    "superseded_by": sup_by,
                    "refuted_by": ref_by,
                    "valid_until": gov.get("valid_until"),
                    "ttl_days": gov.get("ttl_days"),
                }
            )

    findings.sort(key=lambda item: (item["card_id"], item["governed_by"]))
    return findings


def impact(
    cards_or_graph: Graph | Iterable[Mapping[str, Any]],
    card_id: str,
    max_depth: int = 8,
) -> dict[str, Any]:
    """Compute bounded cycle-safe transitive downstream impacted cards across governs, supports, derives_from, and supersedes."""
    eff_max_depth = max(0, int(max_depth))
    adj: dict[str, list[tuple[str, str]]] = defaultdict(list)
    known_ids: set[str] = set()

    if isinstance(cards_or_graph, Graph):
        g = cards_or_graph
        known_ids.update(g.nodes.keys())
        seed = str(card_id or "").strip()
        if seed not in g.nodes:
            matches = [k for k, n in g.nodes.items() if n.id == seed]
            if len(matches) == 1:
                seed = matches[0]
            elif matches:
                seed = sorted(matches)[0]
        for e in g.edges:
            if e.rel in ("governs", "supports"):
                adj[e.src].append((e.dst, e.rel))
            elif e.rel in ("derives_from", "supersedes"):
                adj[e.dst].append((e.src, e.rel))
    else:
        seed = _short_card_ref(str(card_id or "").strip())
        for raw_card in cards_or_graph:
            c = _card_mapping(raw_card)
            cid = str(c.get("id") or "").strip()
            if not cid:
                continue
            known_ids.add(cid)
            for tgt in _string_list(c.get("governs")):
                norm_tgt = tgt if tgt.startswith(("stream:", "streams:", "stream/", "path:", "path/")) else _short_card_ref(tgt)
                adj[cid].append((norm_tgt, "governs"))
                known_ids.add(norm_tgt)
            for tgt in _string_list(c.get("supports")):
                norm_tgt = _short_card_ref(tgt)
                adj[cid].append((norm_tgt, "supports"))
                known_ids.add(norm_tgt)
            for src in _string_list(c.get("derives_from")):
                norm_src = _short_card_ref(src)
                adj[norm_src].append((cid, "derives_from"))
                known_ids.add(norm_src)
            for src in _string_list(c.get("supersedes")):
                norm_src = _short_card_ref(src)
                adj[norm_src].append((cid, "supersedes"))
                known_ids.add(norm_src)
            for nxt in _string_list(c.get("superseded_by")):
                norm_nxt = _short_card_ref(nxt)
                adj[cid].append((norm_nxt, "supersedes"))
                known_ids.add(norm_nxt)

    # Sort neighbor lists deterministically
    for k in adj:
        adj[k] = sorted(dict.fromkeys(adj[k]), key=lambda pair: (pair[0], pair[1]))

    found = seed in known_ids
    visited: set[str] = {seed}
    depth_map: dict[str, int] = {seed: 0}
    queue: deque[str] = deque([seed])
    impacted_nodes: list[dict[str, Any]] = []
    traversed_edges: list[dict[str, Any]] = []
    cycles_detected: list[dict[str, str]] = []
    truncated = False

    while queue:
        cur = queue.popleft()
        cur_depth = depth_map[cur]
        neighbors = adj.get(cur, [])
        if cur_depth >= eff_max_depth:
            if neighbors:
                truncated = True
            continue
        for nxt, rel in neighbors:
            if nxt in visited:
                cycles_detected.append({"from": cur, "rel": rel, "to": nxt})
                continue
            visited.add(nxt)
            nxt_depth = cur_depth + 1
            depth_map[nxt] = nxt_depth
            traversed_edges.append({"from": cur, "rel": rel, "to": nxt, "depth": nxt_depth})
            impacted_nodes.append({
                "id": g.nodes[nxt].id if (isinstance(cards_or_graph, Graph) and nxt in g.nodes) else nxt,
                "key": nxt,
                "depth": nxt_depth,
                "via": rel,
                "from": cur,
            })
            queue.append(nxt)

    return {
        "seed": seed,
        "found": found,
        "max_depth": eff_max_depth,
        "impacted_ids": [item["key"] for item in impacted_nodes] if (isinstance(cards_or_graph, Graph) and "/" in str(card_id or "")) else [item["id"] for item in impacted_nodes],
        "impacted": impacted_nodes,
        "edges": traversed_edges,
        "truncated": truncated,
        "cycles_detected": cycles_detected,
    }


# ---------------------------------------------------------------------------
# Editing a card
# ---------------------------------------------------------------------------


def relate(epic_path: str, card_id: str, rel: str, target: str, note: str) -> Path:
    if rel not in RELATIONS:
        raise epic_mod.CnsError(f"unknown relation {rel!r} (use one of {', '.join(RELATIONS)})")
    ep = epic_mod.load_epic(epic_path)
    with epic_mod.epic_lock(ep):
        path = ep.work / f"{card_id}.md"
        if not path.is_file():
            raise epic_mod.CnsError(f"no card {card_id} in {ep.display(ep.work)}")
        card = epic_mod.parse_card(path)
        if card.error:
            raise epic_mod.CnsError(f"{path.name}: {card.error}")
        current = card.lst(rel)
        if target in current:
            return path
        text = path.read_text(encoding="utf-8")
        _fm, _b, fm_lines = epic_mod.split_front_matter(text)
        lines = text.split("\n")
        block = lines[1: fm_lines - 1]
        idx = next((i for i, l in enumerate(block) if re.match(rf"^{rel}\s*:", l)), None)
        new_line = f"{rel}: {epic_mod.yaml_list(current + [target])}"
        if idx is not None:
            end = idx + 1
            while end < len(block) and re.match(r"^(\s+|-\s)", block[end]):
                end += 1
            block[idx:end] = [new_line]
        else:
            at = next((i for i, l in enumerate(block) if re.match(r"^(created|updated)\s*:", l)), len(block))
            block.insert(at, new_line)
        stamp = epic_mod.now_et()
        block = [l for l in block if not l.startswith("updated:")] + [f"updated: \"{stamp.strftime('%Y-%m-%d %H:%M')}\""]
        body = lines[fm_lines:]
        entry = f"- {stamp.strftime('%Y-%m-%d %H:%M ET')} — {rel} {target}: {note.strip()}"
        hist = next((i for i, l in enumerate(body) if re.match(r"^##\s+History\s*$", l, re.IGNORECASE)), None)
        if hist is None:
            body += ["", "## History", "", entry, ""]
        else:
            end = next((i for i in range(hist + 1, len(body)) if re.match(r"^#{1,2}\s", body[i])), len(body))
            last = end - 1
            while last > hist and not body[last].strip():
                last -= 1
            body[last + 1:last + 1] = [entry] if last > hist else ["", entry]
        from _atomic import atomic_write_text
        atomic_write_text(path, "\n".join(["---", *block, "---", *body]), encoding="utf-8")
        return path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _key(g: Graph, ref: str, epic_path: str | None) -> str:
    if NODE_RE.match(ref):
        return ref
    holder_epic = epic_mod.Epic(Path(epic_path).resolve()).name if epic_path else None
    if holder_epic is None:
        m = REF_RE.match(ref)
        holder_epic = m.group("epic") if m and m.group("epic") else next(iter(g.epics), "")
    kinds = [None] if (REF_RE.match(ref) and REF_RE.match(ref).group("kind")) else ["card", "claim", "decision"]
    for k in kinds:
        key, err = resolve_ref(ref, k or "card", holder_epic, g.epics)
        if key and key in g.nodes:
            return key
    key, _ = resolve_ref(ref, "card", holder_epic, g.epics)
    return key or ref


def _label(g: Graph, key: str | None) -> str:
    if key is None:
        return "(none)"
    n = g.nodes.get(key)
    return f"{key} — {n.title}" if n and n.title else key


def _in_epic(key: str, epic_name: str | None) -> bool:
    return epic_name is None or key.split("/")[1] == epic_name


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="EOS theory module: supersession and reasoning chains.")
    p.add_argument("--repo", help="repository root (default: the repo containing the cwd)")
    p.add_argument("--format", choices=("text", "json"), default="text")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "heads", "contested", "stale-governance"):
        s = sub.add_parser(name)
        s.add_argument("--epic", help="limit the listing to this epic (all epics are still loaded to resolve links)")
        if name == "stale-governance":
            s.add_argument("--now", help="override UTC timestamp (ISO date/datetime)")
    for name in ("show", "latest", "chain", "impact"):
        s = sub.add_parser(name)
        s.add_argument("ref", help="card/claim/decision ID, [EPIC/][kind:]ID, or a node id like claim/EPIC/ID")
        s.add_argument("--epic", help="epic folder used to resolve a short reference")
        if name == "chain":
            s.add_argument("--direction", choices=("both", "upstream", "downstream"), default="both")
            s.add_argument("--depth", type=int, default=64)
        elif name == "impact":
            s.add_argument("--depth", type=int, default=8)
    s = sub.add_parser("relate")
    s.add_argument("card")
    s.add_argument("rel", choices=RELATIONS)
    s.add_argument("target")
    s.add_argument("--epic", required=True)
    s.add_argument("--note", required=True)
    a = p.parse_args(argv)

    if a.cmd == "relate":
        path = relate(a.epic, a.card, a.rel, a.target, a.note)
        print(f"updated {path}; run validate")
        return 0

    g = load_graph(Path(a.repo) if a.repo else None)
    epic_name = epic_mod.Epic(Path(a.epic).resolve()).name if getattr(a, "epic", None) and a.cmd in ("validate", "heads", "contested", "stale-governance") else None
    out: Any
    if a.cmd == "validate":
        errs, warns = check(g)
        errs = [e for e in errs if epic_name is None or f"/{epic_name}/" in e]
        warns = [w for w in warns if epic_name is None or f"/{epic_name}/" in w]
        if a.format == "json":
            print(json.dumps({"errors": errs, "warnings": warns}, indent=2))
        else:
            for w in warns:
                print("WARN:", w)
            for e in errs:
                print("ERROR:", e)
            print(f"relations: {len(g.edges)} links, {len(errs)} errors, {len(warns)} warnings")
        return 1 if errs else 0
    if a.cmd == "heads":
        out = [r for r in g.heads() if _in_epic(r["head"], epic_name)]
        if a.format == "text":
            for r in out:
                print(f"{'LIVE' if r['live'] else 'DEAD'} {_label(g, r['head'])} [{r['state']}] ({r['older_versions']} older version(s))")
            print(f"{len(out)} supersession heads")
    elif a.cmd == "stale-governance":
        cards_in_scope = [
            {"id": n.id, "status": n.status, **g.card_meta.get(k, {})}
            for k, n in sorted(g.nodes.items())
            if n.kind == "card" and _in_epic(k, epic_name)
        ]
        out = stale_governance(cards_in_scope, now_utc=getattr(a, "now", None))
        if a.format == "text":
            for item in out:
                print(f"STALE {item['card_id']} <- {item['governed_by']} ({', '.join(item['reasons'])})")
            print(f"{len(out)} stale governance finding(s)")
    elif a.cmd == "contested":
        out = {k: [r for r in v if _in_epic(r["key"], epic_name)] for k, v in g.contested().items()}
        if a.format == "text":
            for flag, rows in out.items():
                print(f"{flag}: {len(rows)}")
                for r in rows:
                    detail = {k: v for k, v in r.items() if k not in ("key", "title")}
                    print(f"  {_label(g, r['key'])} {json.dumps(detail)}")
    else:
        key = _key(g, a.ref, a.epic)
        if key not in g.nodes:
            print(f"not found: {a.ref} ({key})", file=sys.stderr)
            return 2
        if a.cmd == "show":
            out = {"key": key, "title": g.nodes[key].title, "status": g.nodes[key].status, **g.state(key), **g.neighbours(key)}
            if a.format == "text":
                print(f"{_label(g, key)}\n  state: {out['state']} {json.dumps(out['flags']) if out['flags'] else ''}")
                for r in out["out"]:
                    print(f"  -> {r['rel']} {_label(g, r['to'])}")
                for r in out["in"]:
                    print(f"  <- {r['rel']} from {_label(g, r['from'])}")
        elif a.cmd == "latest":
            out = g.latest(key)
            if out["head"]:
                out["head_state"] = g.state(out["head"])
            if a.format == "text":
                print(f"latest({key}): {out['status']}")
                print("  path: " + " -> ".join(out["path"]))
                if out["status"] == "ok":
                    print(f"  head: {_label(g, out['head'])} [{out['head_state']['state']}]")
                elif out["status"] == "fork":
                    print(f"  fork at {out['fork_at']}: {', '.join(out['successors'])} (no single head; do not pick one)")
        elif a.cmd == "impact":
            out = g.impact(key, max_depth=a.depth)
            if a.format == "text":
                print(f"impact({key}) max_depth={out['max_depth']} impacted={len(out['impacted'])}")
                for item in out["impacted"]:
                    print(f"  [d={item['depth']}] {item['key']} via {item['via']} from {item['from']}")
        else:
            out = g.chain(key, a.direction, a.depth)
            if a.format == "text":
                print(f"chain({key}) [{out['seed_state']['state']}]")
                for side in ("upstream", "downstream"):
                    if side not in out:
                        continue
                    print(f"  {side} ({'premises' if side == 'upstream' else 'conclusions'}):")
                    for n in out[side]["nodes"]:
                        print(f"    {'  ' * (n['depth'] - 1)}{_label(g, n['key'])} [{n['state']}]")
                    print(f"    end points: {', '.join(out[side]['ends']) or '(none)'}")
                for r in out["refutations"]:
                    print(f"  REFUTED on the chain: {r['key']} by {', '.join(r['by']) or '(own verdict)'}"
                          + (f" (ignored, marked refuted: {', '.join(r['ignored'])})" if r.get("ignored") else ""))
                for r in out["contested"]:
                    print(f"  CONTESTED on the chain: {r['key']} with {', '.join(r['with'])}")
                for r in out["superseded"]:
                    print(f"  SUPERSEDED on the chain: {r['key']} -> head {r['head']}")
    if a.format == "json":
        print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except epic_mod.CnsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
